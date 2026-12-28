#!/usr/bin/python3
"""Renew only Infisical's dedicated internal leaves before expiry; never changes wildcard."""
import pathlib,subprocess,json,shutil,os,datetime
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');tls=private/'tls';K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
def run(a,data=None,timeout=240):
 p=subprocess.run(a,input=data,text=True,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Internal TLS command failed: '+a[0])
 return p.stdout
names=['server','redis','nginx-client','operator-client']
due=any(subprocess.run(['openssl','x509','-checkend','1814400','-noout','-in',str(tls/(n+'.crt'))],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode for n in names)
if not due:print(json.dumps({'status':'not_due','renew_before_days':21}));raise SystemExit(0)
run(['/usr/bin/python3','/usr/local/sbin/homelab-infisical-backup'])
for n in names:
 run(['openssl','req','-new','-newkey','rsa:2048','-nodes','-keyout',str(tls/(n+'.next.key')),'-out',str(tls/(n+'.next.csr')),'-subj','/CN='+n+'.infisical.bearsfamily'])
 run(['openssl','x509','-req','-in',str(tls/(n+'.next.csr')),'-CA',str(tls/'ca.crt'),'-CAkey',str(tls/'ca.key'),'-CAcreateserial','-out',str(tls/(n+'.next.crt')),'-days','90','-extfile',str(tls/(n+'.ext'))])
 run(['openssl','verify','-CAfile',str(tls/'ca.crt'),str(tls/(n+'.next.crt'))])
for n in names:
 for ext in ['key','crt']:
  p=tls/(n+'.next.'+ext);p.chmod(0o600);os.replace(p,tls/(n+'.'+ext))
for ns,secret,n in [('infisical','infisical-server-tls','server'),('infisical','infisical-redis-tls','redis'),('infisical-operator','infisical-operator-tls','operator-client')]:
 d={'apiVersion':'v1','kind':'Secret','metadata':{'name':secret,'namespace':ns},'type':'Opaque','stringData':{'tls.crt':(tls/(n+'.crt')).read_text(),'tls.key':(tls/(n+'.key')).read_text(),'ca.crt':(tls/'ca.crt').read_text()}}
 run(K+['apply','-f','-'],json.dumps(d))
for ext in ['crt','key']:
 target=pathlib.Path('/etc/nginx/tls/infisical-internal')/('nginx-client.'+ext);shutil.copyfile(tls/('nginx-client.'+ext),target);target.chmod(0o600)
run(['nginx','-t']);run(['systemctl','reload','nginx'])
for ns,dep in [('infisical','infisical-redis'),('infisical','infisical'),('infisical-operator','infisical-opera-controller-manager')]:
 run(K+['rollout','restart','deployment/'+dep,'-n',ns]);run(K+['rollout','status','deployment/'+dep,'-n',ns,'--timeout=180s'])
print(json.dumps({'status':'renewed','finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}))
