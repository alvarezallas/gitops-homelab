import pathlib,subprocess,json,tarfile,io,base64,time,datetime,os,urllib.parse,hashlib,re
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf'];proof={};stamp=str(int(time.time()));db='infisical_restore_'+stamp;ns='infisical-restore'
if (private/'restore-proof.json').exists():
 old=json.loads((private/'restore-proof.json').read_text())
 if old.get('status')=='failed' and re.fullmatch(r'infisical_restore_\d+',old.get('database','')):db=old['database']
def stage(name):
 proof['stage']=name;proof['updated_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();(private/'restore-proof.json').write_text(json.dumps(proof));(private/'restore-proof.json').chmod(0o600);print(name,flush=True)
def run(a,data=None,timeout=240):
 p=subprocess.run(a,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 if p.returncode:raise RuntimeError('Restore command failed: '+a[0]+': '+p.stderr.decode(errors='replace')[-250:])
 return p.stdout
def apply(d):return run(K+['apply','-f','-'],json.dumps(d).encode())
def get(*a):return json.loads(run(K+list(a)+['-o','json']))
def sql(s,target='postgres'):return run(K+['exec','-i','-n','databases','homelab-postgres-1','-c','postgres','--','psql','-X','-v','ON_ERROR_STOP=1','-At','-d',target],s.encode()).decode()
try:
 stage('decrypt-backup')
 backup=json.loads((private/'backup-last.json').read_text());archive=pathlib.Path('/mnt/infisical-backups')/backup['file']
 raw=run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--decrypt',str(archive)])
 with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
  dump=tar.extractfile('database/infisical.dump').read();rdb=tar.extractfile('redis/dump.rdb').read();s=json.load(tar.extractfile('private/pilot.json'));recovered_cfg=json.load(tar.extractfile('private/bootstrap.json'))
 proof.update({'backup_file':archive.name,'database':db,'namespace':ns})
 stage('restore-isolated-database')
 if sql("SELECT 1 FROM pg_database WHERE datname='%s';"%db).strip():
  assert sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public';",db).strip()=='0','Prior restore database is not empty'
 else:sql('CREATE DATABASE '+db+' OWNER infisical_app;')
 sql('REVOKE CONNECT ON DATABASE '+db+' FROM PUBLIC;',db)
 run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','sh','-c','test -w /controller'])
 temp='/controller/'+db+'.dump'
 run(K+['exec','-i','-n','databases','homelab-postgres-1','-c','postgres','--','sh','-c','umask 077; head -c '+str(len(dump))+' > '+temp],dump)
 checksum=run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','sha256sum',temp]).decode().split()[0]
 assert checksum==hashlib.sha256(dump).hexdigest(),'Restore transfer integrity mismatch'
 run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','pg_restore','-j','4','--no-owner','--role=infisical_app','-d',db,temp],timeout=1800)
 run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','rm',temp])
 proof['table_count']=int(sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public';",db).strip())
 assert proof['table_count']>100
 stage('start-isolated-application-and-redis')
 apply({'apiVersion':'v1','kind':'Namespace','metadata':{'name':ns}})
 source=get('get','secret','infisical-secrets','-n','infisical')
 values={k:base64.b64decode(v).decode() for k,v in source['data'].items()};uri=urllib.parse.urlsplit(values['DB_CONNECTION_URI']);values['DB_CONNECTION_URI']=urllib.parse.urlunsplit(uri._replace(path='/'+db));cfg=json.loads((private/'bootstrap.json').read_text());values['REDIS_URL']='redis://:'+cfg['redis_password']+'@127.0.0.1:6380';values['INFISICAL_RUN_MODES']='api';values['AGENT_VAULT_MANAGED_MCP_GATEWAY_ENABLED']='false'
 # Prove decryption with the encryption material recovered from the archive.
 values['ENCRYPTION_KEY']=recovered_cfg['encryption_key'];values['AUTH_SECRET']=recovered_cfg['auth_secret']
 apply({'apiVersion':'v1','kind':'Secret','metadata':{'name':'restore-env','namespace':ns},'stringData':values})
 for src,name in [('infisical-roots','roots'),('infisical-redis-config','redis-config'),('infisical-redis-tls','redis-tls')]:
  d=get('get','secret',src,'-n','infisical');apply({'apiVersion':'v1','kind':'Secret','metadata':{'name':name,'namespace':ns},'type':'Opaque','data':d['data']})
 apply({'apiVersion':'v1','kind':'Secret','metadata':{'name':'snapshot','namespace':ns},'data':{'dump.rdb':base64.b64encode(rdb).decode()}})
 deploy=get('get','deploy','infisical','-n','infisical');appimage=deploy['spec']['template']['spec']['containers'][0]['image'];redisimage=get('get','deploy','infisical-redis','-n','infisical')['spec']['template']['spec']['containers'][0]['image']
 sc={'allowPrivilegeEscalation':False,'capabilities':{'drop':['ALL']},'runAsNonRoot':True}
 volumes=[{'name':'data','emptyDir':{}},{'name':'roots','secret':{'secretName':'roots'}},{'name':'redis-config','secret':{'secretName':'redis-config'}},{'name':'redis-tls','secret':{'secretName':'redis-tls'}},{'name':'snapshot','secret':{'secretName':'snapshot'}}]
 mounts=[{'name':'data','mountPath':'/data'},{'name':'redis-config','mountPath':'/config','readOnly':True},{'name':'redis-tls','mountPath':'/tls','readOnly':True}]
 readiness={'exec':{'command':['node','-e',"require('http').get('http://127.0.0.1:8080/api/status',r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"]},'periodSeconds':5,'timeoutSeconds':5}
 pod={'apiVersion':'v1','kind':'Pod','metadata':{'name':'restore-check','namespace':ns},'spec':{'restartPolicy':'Never','nodeSelector':{'kubernetes.io/hostname':'rycen5'},'automountServiceAccountToken':False,'securityContext':{'fsGroup':1001,'seccompProfile':{'type':'RuntimeDefault'}},'initContainers':[{'name':'restore-rdb','image':redisimage,'command':['sh','-c','cp /snapshot/dump.rdb /data/dump.rdb'],'securityContext':{**sc,'runAsUser':999},'volumeMounts':[{'name':'data','mountPath':'/data'},{'name':'snapshot','mountPath':'/snapshot','readOnly':True}]}],'containers':[{'name':'app','image':appimage,'securityContext':{**sc,'runAsUser':1001},'envFrom':[{'secretRef':{'name':'restore-env'}}],'readinessProbe':readiness,'resources':{'requests':{'cpu':'100m','memory':'512Mi'},'limits':{'cpu':'2','memory':'1536Mi'}},'volumeMounts':[{'name':'roots','mountPath':'/certs','readOnly':True}]},{'name':'redis','image':redisimage,'securityContext':{**sc,'runAsUser':999},'command':['redis-server','/config/redis.conf','--port','6380','--tls-port','0','--bind','127.0.0.1','--appendonly','no'],'resources':{'requests':{'cpu':'50m','memory':'64Mi'},'limits':{'cpu':'250m','memory':'256Mi'}},'volumeMounts':mounts}],'volumes':volumes}}
 apply(pod);run(K+['wait','--for=condition=Ready','pod/restore-check','-n',ns,'--timeout=240s'],timeout=250)
 stage('verify-decryption-with-restored-application')
 js="""let input=''; process.stdin.on('data',x=>input+=x); process.stdin.on('end',async()=>{try{const p=JSON.parse(input);const base='http://127.0.0.1:8080';const r=await fetch(base+'/api/v1/auth/universal-auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({clientId:p.client_id,clientSecret:p.client_secret})});if(!r.ok)throw Error('auth');const a=await r.json();const q='?workspaceId='+p.project_id+'&environment=prod&secretPath=%2F';const v=await fetch(base+'/api/v3/secrets/raw/PILOT_VALUE'+q,{headers:{Authorization:'Bearer '+a.accessToken}});const d=await v.json();if(!v.ok||d.secret.secretValue!==p.synthetic_value)throw Error('mismatch');console.log('RESTORE_DECRYPTION_OK');}catch(e){console.error('RESTORE_CHECK_FAILED');process.exit(1)}});"""
 payload={k:s[k] for k in ['client_id','client_secret','project_id','synthetic_value']}
 output=run(K+['exec','-i','-n',ns,'restore-check','-c','app','--','node','-e',js],json.dumps(payload).encode())
 assert b'RESTORE_DECRYPTION_OK' in output;proof['decryption_verified']=True
 stage('cleanup-disposable-restore')
 run(K+['delete','namespace',ns,'--wait=true','--timeout=60s'],timeout=70)
 assert sql("SELECT count(*) FROM pg_stat_activity WHERE datname='%s';"%db).strip()=='0'
 sql('DROP DATABASE '+db+';');proof['isolated_resources_removed']=True;proof['status']='complete';stage('complete')
except Exception as e:
 proof['status']='failed';proof['error']=str(e)[:350];stage('failed');raise
