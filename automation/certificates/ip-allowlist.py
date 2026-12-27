#!/usr/bin/python3
"""Read-only IP check and verified baseline recording; browser performs the UI change."""
import argparse
import base64
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

STATE=Path('/var/lib/homelab-apps/certificates/production/automation/ip-allowlist.json')
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
PANEL='https://www.dondominio.com/admin/account/api/304864-AAAU/'
SOURCES=('https://api.ipify.org?format=json','https://checkip.amazonaws.com/')

class StopRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def global_ipv4(value):
    ip=ipaddress.ip_address(value.strip())
    if ip.version!=4 or not ip.is_global or ip.is_multicast:
        raise RuntimeError('IP de salida no es una IPv4 publica valida.')
    return str(ip)

def public_ip():
    values=[]
    for url in SOURCES:
        req=urllib.request.Request(url,headers={'User-Agent':'Homelab-IP-Guard/1.0'})
        with urllib.request.build_opener(StopRedirect).open(req,timeout=15) as response:
            data=response.read(1024).decode('utf-8')
        values.append(global_ipv4(json.loads(data)['ip'] if url==SOURCES[0] else data))
    if len(set(values))!=1:
        raise RuntimeError('Fuentes de IP publica no coinciden; no modificar panel.')
    return values[0]

def api_ip():
    # Secret remains inside pi5; never logged, exported or added to arguments.
    result=subprocess.run(K+['-n','certificates','get','secret','dondominio-dns-api','-o','json'],capture_output=True,text=True,timeout=30)
    if result.returncode:
        raise RuntimeError('No se pudo acceder al Secret privado en pi5.')
    credentials=json.loads(base64.b64decode(json.loads(result.stdout)['data']['credentials.json']))
    from dondominio_hook import Provider
    hello=Provider(credentials).call('tool/hello')
    return global_ipv4(hello['ip'])

def load_state():
    state=json.loads(STATE.read_text())
    if state.get('schema')!=1 or state.get('managed_slot')!=1:
        raise RuntimeError('Estado de IP administrada invalido; no modificar panel.')
    state['allowed_ip']=global_ipv4(state['allowed_ip'])
    return state

def save_state(ip):
    STATE.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    tmp=STATE.with_suffix('.next')
    tmp.write_text(json.dumps({'schema':1,'managed_slot':1,'allowed_ip':ip,'verified_at':int(time.time()),'panel':PANEL})+'\n')
    tmp.chmod(0o600)
    tmp.replace(STATE)

def check():
    state=load_state();desired=public_ip()
    result={'status':'update_required' if desired!=state['allowed_ip'] else 'unchanged',
            'desired_ip':desired,'recorded_allowed_ip':state['allowed_ip'],
            'managed_slot':1,'panel':PANEL,'api_checked':False}
    if result['status']=='unchanged':
        if api_ip()!=desired:
            raise RuntimeError('La API observa una IP distinta de las fuentes HTTPS; revisar ruta.')
        result['api_checked']=True
    return result

def confirm():
    old=load_state()['allowed_ip'];desired=public_ip()
    if api_ip()!=desired:
        raise RuntimeError('La API no confirma la IP actual; conservar estado anterior.')
    save_state(desired)
    return {'status':'confirmed','previous_ip':old,'allowed_ip':desired,'api_checked':True}

def main(argv=None):
    if os.geteuid()!=0:
        raise RuntimeError('Ejecutar como root en pi5.')
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','confirm','initialize'])
    parser.add_argument('--expected-ip')
    args=parser.parse_args(argv)
    with open('/run/lock/homelab-certificate-ip-guard.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='initialize':
            if STATE.exists():
                raise RuntimeError('Estado ya inicializado; no reemplazar.')
            desired=public_ip()
            if not args.expected_ip or desired!=global_ipv4(args.expected_ip) or api_ip()!=desired:
                raise RuntimeError('La IP inicial no coincide con panel/origen/API.')
            save_state(desired);result={'status':'initialized','allowed_ip':desired,'api_checked':True}
        elif args.action=='confirm':
            result=confirm()
        else:
            result=check()
        print(json.dumps(result))

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        message=str(exc) if isinstance(exc,RuntimeError) else 'Fallo local o de red; no cambiar la IP autorizada.'
        print(json.dumps({'status':'error','reason':message}),file=sys.stderr)
        sys.exit(1)
