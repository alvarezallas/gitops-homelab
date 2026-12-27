#!/usr/bin/python3
"""Private API onboarding on pi5; never put credentials in argv or output."""
import argparse
import base64
import copy
import fcntl
import getpass
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from dondominio_hook import Provider

K = ['kubectl', '--kubeconfig=/etc/kubernetes/admin.conf']
STATE = Path('/var/lib/homelab-apps/certificates/production/automation/onboarding.json')

def kube(args, obj=None):
    p = subprocess.run(K + args, input=json.dumps(obj) if obj is not None else None,
                       capture_output=True, text=True, timeout=45)
    if p.returncode:
        raise RuntimeError('Operacion Kubernetes fallida; no se muestran datos privados.')
    return p.stdout

def secret(cfg):
    return {'apiVersion': 'v1', 'kind': 'Secret',
            'metadata': {'name': 'dondominio-dns-api', 'namespace': 'certificates'},
            'type': 'Opaque', 'data': {'credentials.json': base64.b64encode(json.dumps(cfg).encode()).decode()}}

def save_state(data):
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = STATE.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(data, f)
    tmp.chmod(0o600)
    tmp.replace(STATE)

def status():
    if not STATE.exists():
        print('No hay prueba iniciada por este asistente.')
        return
    name = json.loads(STATE.read_text())['job']
    j = json.loads(kube(['-n','certificates','get','job',name,'-o','json']))
    print(json.dumps({'job': name, 'succeeded': j.get('status',{}).get('succeeded',0),
                      'failed': j.get('status',{}).get('failed',0),
                      'active': j.get('status',{}).get('active',0)}))

def main():
    if os.geteuid() != 0:
        raise RuntimeError('Ejecuta con sudo en pi5.')
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--retry', action='store_true', help='Reutilizar credenciales guardadas sin mostrarlas')
    parser.add_argument('--status', action='store_true')
    parser.add_argument('--public-ip', action='store_true', help='Consultar IP de salida sin credenciales')
    args = parser.parse_args()
    if args.status:
        return status()
    if args.public_ip:
        ip = ipaddress.ip_address(Provider({'apiuser':'','apipasswd':''}).call('tool/hello')['ip'])
        if not ip.is_global:
            raise RuntimeError('IP de salida no publica.')
        print(str(ip))
        return
    with open('/run/lock/homelab-certificate-onboarding.lock','w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cron = json.loads(kube(['-n','certificates','get','cronjob','certbot-renew','-o','json']))
        if not cron['spec'].get('suspend',False):
            raise RuntimeError('Renovacion ya activa: no reemplazar credenciales con este asistente.')
        jobs = json.loads(kube(['-n','certificates','get','jobs','-o','json']))['items']
        if any(j.get('status',{}).get('active',0) for j in jobs):
            raise RuntimeError('Ya hay una tarea activa. Consulta --status antes de repetir.')
        if args.retry:
            s = json.loads(kube(['-n','certificates','get','secret','dondominio-dns-api','-o','json']))
            cfg = json.loads(base64.b64decode(s['data']['credentials.json']))
        else:
            if not sys.stdin.isatty() or not sys.stderr.isatty():
                raise RuntimeError('Usa tu terminal PuTTY interactivo; la clave debe introducirse oculta.')
            print('API general DonDominio. No uses DonDNS ni la contrasena de tu cuenta.')
            user = input('Usuario API [304864-AAAU]: ').strip() or '304864-AAAU'
            password = getpass.getpass('API Password (oculta): ')
            if not re.fullmatch(r'[A-Za-z0-9-]{3,80}',user) or not password:
                raise RuntimeError('Usuario o clave vacios/invalidos.')
            cfg = {'apiuser':user,'apipasswd':password,'serviceName':'bearsfamily.es'}
            # Server-side apply avoids a last-applied annotation duplicating the secret.
            kube(['apply','--server-side','--field-manager=certificates-private-onboarding','-f','-'],secret(cfg))
            print('Credenciales guardadas en el Secret Kubernetes; no se imprimen ni se guardan en Git.')
        provider = Provider(cfg)
        hello = provider.call('tool/hello')
        if hello.get('ip'):
            address = ipaddress.ip_address(hello['ip'])
            if address.is_global:
                print('IP publica observada por DonDominio: '+str(address))
        records = provider.records()
        if not records or not all(r.get('name','').rstrip('.').lower() == 'bearsfamily.es' or r.get('name','').rstrip('.').lower().endswith('.bearsfamily.es') for r in records):
            raise RuntimeError('Respuesta de zona inesperada. No se inicia DNS-01.')
        spec = copy.deepcopy(cron['spec']['jobTemplate']['spec'])
        spec['template']['spec']['containers'][0]['command'] = ['python','/opt/renew/runner.py','--dry-run']
        name = 'certbot-dns-test-'+str(int(time.time()))
        job = {'apiVersion':'batch/v1','kind':'Job',
               'metadata':{'name':name,'namespace':'certificates','labels':{'purpose':'dns01-onboarding'}},'spec':spec}
        kube(['create','-f','-'],job)
        save_state({'job':name,'started_at':int(time.time()),'dry_run':True})
        print('API validada. Prueba DNS-01 de staging iniciada: '+name)
        print('El certificado activo y el horario de produccion se conservan. Avisa para verificar y activar GitOps.')
        print('Consultar: sudo python3 /home/alvarense/gitops-homelab/automation/certificates/configure-api.py --status')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # Provider errors contain only numeric codes; never print exception repr or HTTP bodies.
        message = str(exc) if isinstance(exc,RuntimeError) else 'Fallo local; revisar estado antes de repetir.'
        print('No se activa la renovacion: '+message, file=sys.stderr)
        print('Si falta autorizar la IP, hazlo en DonDominio y repite con --retry; no hace falta volver a pegar la clave.',file=sys.stderr)
        sys.exit(1)
