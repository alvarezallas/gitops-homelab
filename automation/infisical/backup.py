#!/usr/bin/python3
"""Private Infisical backup. Never prints payloads, database strings or keys."""
import pathlib,subprocess,json,tarfile,io,os,datetime,hashlib
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');destination=pathlib.Path('/mnt/infisical-backups')
def run(a,data=None,timeout=180):
 p=subprocess.run(a,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 if p.returncode:raise RuntimeError('Backup command failed: '+a[0])
 return p.stdout
source=run(['findmnt','-n','-o','SOURCE','--target',str(destination)]).decode().strip()
assert source=='10.19.19.164:/mnt/d08tb/infisical-backups','Wrong backup mount'
assert (destination/'.volume-id').read_text().strip()=='8E30F9E330F9D1E7','Wrong disk marker'
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w:gz') as tar:
 def add(name,data):
  info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o600;tar.addfile(info,io.BytesIO(data))
 dump=run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','pg_dump','-Fc','-d','infisical'])
 add('database/infisical.dump',dump)
 # Redis is dedicated to this app; SAVE creates a coherent RDB without printing credentials.
 script='export REDISCLI_AUTH="$(sed -n "s/^requirepass //p" /config/redis.conf)"; redis-cli --tls --cacert /tls/ca.crt -h infisical-redis.infisical.svc SAVE >/dev/null'
 run(K+['exec','-n','infisical','deploy/infisical-redis','--','sh','-c',script])
 add('redis/dump.rdb',run(K+['exec','-n','infisical','deploy/infisical-redis','--','cat','/data/dump.rdb']))
 for file in private.rglob('*'):
  if file.is_file() and (file.parent==private/'tls' or (file.parent==private and file.suffix=='.json' and file.name not in ['api-spec.json'])):
   add('private/'+file.relative_to(private).as_posix(),file.read_bytes())
 repo=pathlib.Path('/home/alvarense/gitops-homelab')
 for folder in ['platform/infisical','platform/infisical-operator','automation/infisical']:
  for file in (repo/folder).rglob('*'):
   if file.is_file():add('gitops/'+file.relative_to(repo).as_posix(),file.read_bytes())
 add('manifest.json',json.dumps({'created_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'database':'infisical','format':1,'recovery_key_inside':False}).encode())
raw=buf.getvalue();stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
target=destination/('infisical-'+stamp+'.tar.gpg');tmp=private/('backup-'+stamp+'.tmp.gpg')
run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--symmetric','--cipher-algo','AES256','--output',str(tmp)],raw)
decoded=run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--decrypt',str(tmp)])
assert hashlib.sha256(decoded).digest()==hashlib.sha256(raw).digest()
tmp.chmod(0o600)
with tmp.open('rb') as src,target.open('xb') as dst:
 while chunk:=src.read(1048576):dst.write(chunk)
 dst.flush();os.fsync(dst.fileno())
assert hashlib.sha256(target.read_bytes()).digest()==hashlib.sha256(tmp.read_bytes()).digest()
result={'finished_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'file':target.name,'bytes':target.stat().st_size,'decrypt_verified':True,'copy_verified':True,'retention':'preserve; no automatic deletion yet'}
(private/'backup-last.json').write_text(json.dumps(result));(private/'backup-last.json').chmod(0o600)
tmp.unlink();print(json.dumps(result))
