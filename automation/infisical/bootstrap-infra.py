import subprocess,pathlib,json,secrets,base64,os,datetime,hashlib
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
private=pathlib.Path('/var/lib/homelab-apps/infisical/private')
private.mkdir(parents=True,exist_ok=True);private.chmod(0o700)
def run(a,data=None,timeout=180):
 p=subprocess.run(a,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 if p.returncode:raise RuntimeError('Command failed: '+a[0]+': '+p.stderr.decode(errors='replace')[-350:])
 return p.stdout
def save(p,raw):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb') as f:f.write(raw)
def encrypt(name,raw):
 key=private/'backup-passphrase'
 if not key.exists():save(key,secrets.token_urlsafe(48).encode())
 out=private/name
 if out.exists():return
 run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(key),'--symmetric','--cipher-algo','AES256','--output',str(out)],raw)
 out.chmod(0o600)
 assert run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(key),'--decrypt',str(out)])==raw
def apply(d):return run(K+['apply','-f','-'],json.dumps(d).encode())
def pg(sql,db='postgres'):
 return run(K+['exec','-i','-n','databases','homelab-postgres-1','-c','postgres','--','psql','-X','-v','ON_ERROR_STOP=1','-At','-d',db],sql.encode()).decode()
before=private/'secrets-before.json.gpg'
if not before.exists():
 raw=run(K+['get','secrets','-A','-o','json']);doc=json.loads(raw)
 encrypt(before.name,raw)
 baseline=[{'namespace':d['metadata']['namespace'],'name':d['metadata']['name'],'uid':d['metadata']['uid'],'owners':d['metadata'].get('ownerReferences',[]),'data_sha256':hashlib.sha256(json.dumps(d.get('data',{}),sort_keys=True).encode()).hexdigest()} for d in doc['items']]
 save(private/'secrets-baseline.json',json.dumps(baseline).encode())
 encrypt('postgres-before.sql.gpg',run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','pg_dumpall']))
 print('Encrypted initial Secrets and PostgreSQL backup verified; baseline objects',len(baseline))
state=private/'bootstrap.json'
if not state.exists():
 cfg={k:secrets.token_urlsafe(36) for k in ['db_password','redis_password','admin_password']}
 cfg.update({k:base64.b64encode(secrets.token_bytes(32)).decode() for k in ['encryption_key','auth_secret']})
 cfg['setup_token']=secrets.token_hex(16);cfg['admin_email']='thebear@bearsfamily.es'
 save(state,json.dumps(cfg).encode())
cfg=json.loads(state.read_text())
if not pg("SELECT 1 FROM pg_roles WHERE rolname='infisical_app';").strip():
 pg("CREATE ROLE infisical_app LOGIN PASSWORD '%s' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION CONNECTION LIMIT 15;"%cfg['db_password'])
if not pg("SELECT 1 FROM pg_database WHERE datname='infisical';").strip():pg('CREATE DATABASE infisical OWNER infisical_app ENCODING \'UTF8\';')
pg('REVOKE CONNECT ON DATABASE infisical FROM PUBLIC; GRANT CONNECT ON DATABASE infisical TO infisical_app; REVOKE CREATE ON SCHEMA public FROM PUBLIC;','infisical')
tls=private/'tls';tls.mkdir(exist_ok=True);tls.chmod(0o700)
def openssl(*args):run(['openssl',*args])
if not (tls/'ca.key').exists():
 openssl('req','-x509','-newkey','rsa:3072','-nodes','-keyout',str(tls/'ca.key'),'-out',str(tls/'ca.crt'),'-days','1825','-subj','/CN=BearsFamily Infisical Internal CA','-addext','basicConstraints=critical,CA:TRUE','-addext','keyUsage=critical,keyCertSign,cRLSign')
for name,usage,sans in [('server','serverAuth','DNS:infisical.infisical.svc,DNS:infisical.infisical.svc.cluster.local,DNS:infisical.bearsfamily.es,IP:127.0.0.1'),('redis','serverAuth','DNS:infisical-redis.infisical.svc,DNS:infisical-redis'),('nginx-client','clientAuth',None),('operator-client','clientAuth',None)]:
 if (tls/(name+'.crt')).exists():continue
 ext=tls/(name+'.ext');ext.write_text('basicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage='+usage+'\n'+('subjectAltName='+sans+'\n' if sans else ''))
 openssl('req','-new','-newkey','rsa:2048','-nodes','-keyout',str(tls/(name+'.key')),'-out',str(tls/(name+'.csr')),'-subj','/CN='+name+'.infisical.bearsfamily')
 openssl('x509','-req','-in',str(tls/(name+'.csr')),'-CA',str(tls/'ca.crt'),'-CAkey',str(tls/'ca.key'),'-CAcreateserial','-out',str(tls/(name+'.crt')),'-days','90','-extfile',str(ext))
for p in tls.iterdir():p.chmod(0o600)
for ns in ['infisical','infisical-operator','infisical-pilot']:
 apply({'apiVersion':'v1','kind':'Namespace','metadata':{'name':ns}})
ca=json.loads(run(K+['get','secret','homelab-postgres-ca','-n','databases','-o','json']))['data']['ca.crt']
pgca=base64.b64decode(ca).decode()
def secret(ns,name,values):
 apply({'apiVersion':'v1','kind':'Secret','metadata':{'name':name,'namespace':ns},'type':'Opaque','stringData':values})
env={'ENCRYPTION_KEY':cfg['encryption_key'],'AUTH_SECRET':cfg['auth_secret'],'INSTANCE_SETUP_TOKEN':cfg['setup_token'],'DB_CONNECTION_URI':f"postgresql://infisical_app:{cfg['db_password']}@homelab-postgres-rw.databases.svc:5432/infisical?sslmode=verify-full",'DB_ROOT_CERT':ca,'REDIS_URL':f"rediss://:{cfg['redis_password']}@infisical-redis.infisical.svc:6379",'SITE_URL':'https://infisical.bearsfamily.es','HOST':'127.0.0.1','HTTPS_ENABLED':'true','DB_POOL_MIN':'0','DB_POOL_MAX':'5','TELEMETRY_ENABLED':'false','TRUSTED_PROXY_CIDRS':'127.0.0.1/32','NODE_EXTRA_CA_CERTS':'/certs/roots.pem'}
secret('infisical','infisical-secrets',env)
secret('infisical','infisical-server-tls',{'tls.crt':(tls/'server.crt').read_text(),'tls.key':(tls/'server.key').read_text(),'ca.crt':(tls/'ca.crt').read_text()})
secret('infisical','infisical-roots',{'roots.pem':pgca+(tls/'ca.crt').read_text()})
redisconf='bind 0.0.0.0\nport 0\ntls-port 6379\ntls-cert-file /tls/tls.crt\ntls-key-file /tls/tls.key\ntls-ca-cert-file /tls/ca.crt\ntls-auth-clients no\nrequirepass '+cfg['redis_password']+'\nappendonly yes\nappendfsync everysec\ndir /data\nmaxmemory 256mb\nmaxmemory-policy noeviction\n'
secret('infisical','infisical-redis-config',{'redis.conf':redisconf})
secret('infisical','infisical-redis-tls',{'tls.crt':(tls/'redis.crt').read_text(),'tls.key':(tls/'redis.key').read_text(),'ca.crt':(tls/'ca.crt').read_text()})
secret('infisical-operator','infisical-operator-tls',{'tls.crt':(tls/'operator-client.crt').read_text(),'tls.key':(tls/'operator-client.key').read_text(),'ca.crt':(tls/'ca.crt').read_text()})
print('Created isolated DB/role/bootstrap and dedicated internal certificates; original Secrets preserved')
