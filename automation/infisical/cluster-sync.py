#!/usr/bin/python3
"""Guarded, private Secret synchronization. No values are emitted to logs."""
import pathlib,json,subprocess,ssl,urllib.request,urllib.error,urllib.parse,datetime,base64,hashlib,re,os,fcntl,sys,collections
PRIVATE=pathlib.Path('/var/lib/homelab-apps/infisical/private')
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf','--cache-dir=/run/homelab-infisical-sync/kube-cache']
WRITABLE={
 ('certificates','dondominio-dns-api'):{'credentials.json'},
 ('knowledge','knowledge-api'):{'READ_TOKEN','INGEST_TOKEN'},
 ('knowledge','knowledge-llm'):{'LLM_TOKEN'},
 ('knowledge','knowledge-webui'):{'OPENAI_API_KEY'},
 ('knowledge','knowledge-wiki-publisher'):{'WIKI_API_KEY','WIKI_SITE_ID'},
 ('n8n','n8n-config'):{'N8N_RUNNERS_AUTH_TOKEN'},
 ('onthemanga','onthemanga-knowledge-api'):{'ai','import'},
 ('openclaw','openclaw-knowledge-read'):{'READ_TOKEN'},
 ('openclaw','openclaw-secrets'):{'gateway-token','ollama-token'},
 ('semaphore','semaphore-nginx-ssh'):{'id_ed25519'},
 ('speakr','speakr-config'):{'EMBEDDING_API_KEY','TEXT_MODEL_API_KEY','TRANSCRIPTION_API_KEY'},
 ('whatsapp','whatsapp-web-config'):{'config.json'},
 ('wireguard','dondns-credentials'):{'apikey','username'},
 ('infisical-pilot','infisical-sync-validation'):{'TEST_VALUE'},
}
RESERVED={'__K8S_RESOURCE_JSON','__SYNC_POLICY','__SYNC_STATUS'}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def store(path,value):
 temp=path.with_suffix('.next');fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
 with os.fdopen(fd,'w') as f:json.dump(value,f);f.flush();os.fsync(f.fileno())
 os.replace(temp,path)
def command(args,data=None,timeout=60):
 p=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 if p.returncode:raise RuntimeError('Command failed (private details withheld)')
 return p.stdout
def kube(*args):return json.loads(command(K+list(args)+['-o','json']))
def target_name(key,used):
 name=re.sub('[^A-Za-z0-9_]','_',key).upper()[:100]
 if not name or name in used:name='KEY_'+hashlib.sha256(key.encode()).hexdigest()[:20]
 used.add(name);return name
def display(b64):
 b=base64.b64decode(b64,validate=True)
 try:
  value=b.decode('utf-8');assert '\x00' not in value;return value,'utf-8'
 except (UnicodeDecodeError,AssertionError):return b64,'base64'
def encode(value,encoding):
 if encoding=='base64':return base64.b64encode(base64.b64decode(value,validate=True)).decode()
 return base64.b64encode(value.encode('utf-8')).decode()
def decide(base,cluster,vault,writable):
 if not writable:return 'mirror' if cluster!=vault else 'same'
 if cluster==vault:return 'same'
 if cluster==base:return 'apply'
 if vault==base:return 'mirror'
 return 'conflict'
def protected_edit(base,current,vault_value):
 return vault_value!=display(current)[0] and vault_value!=display(base)[0]
def validate(value,previous,key):
 if not value or len(value)>1024*1024:raise ValueError('Invalid secret length')
 b=base64.b64decode(value,validate=True);old=base64.b64decode(previous,validate=True)
 if not b or b'\x00' in b:raise ValueError('Empty/control credential rejected')
 if old.lstrip().startswith((b'{',b'[')):
  obj=json.loads(b);before=json.loads(old)
  if type(obj)!=type(before):raise ValueError('JSON type changed')
  if isinstance(before,dict) and set(before)!=set(obj):raise ValueError('JSON key set changed')
 if key=='id_ed25519' and not b.startswith(b'-----BEGIN OPENSSH PRIVATE KEY-----'):raise ValueError('Invalid SSH private key format')
def refs(v):
 out=set()
 if isinstance(v,dict):
  for k,x in v.items():
   if k in ['secretKeyRef','secretRef'] and isinstance(x,dict) and x.get('name'):out.add(x['name'])
   if k=='secret' and isinstance(x,dict) and x.get('secretName'):out.add(x['secretName'])
   out.update(refs(x))
 elif isinstance(v,list):
  for x in v:out.update(refs(x))
 return out
class Vault:
 def __init__(self):
  self.authpath=PRIVATE/'cluster-sync-auth.json';self.auth=json.loads(self.authpath.read_text());self.project=self.auth['project_id'];self.token=None
  self.ctx=ssl.create_default_context(cafile=str(PRIVATE/'tls/ca.crt'));self.ctx.load_cert_chain(str(PRIVATE/'tls/nginx-client.crt'),str(PRIVATE/'tls/nginx-client.key'))
  self.login()
  if datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(self.auth['created_at'].replace('Z','+00:00'))>datetime.timedelta(days=23):self.renew()
 def api(self,path,body=None,method=None,auth=True):
  headers={'Host':'infisical.bearsfamily.es','Content-Type':'application/json'}
  if auth:headers['Authorization']='Bearer '+self.token
  req=urllib.request.Request('https://127.0.0.1:31013'+path,json.dumps(body).encode() if body is not None else None,headers,method=method)
  try:
   with urllib.request.urlopen(req,context=self.ctx,timeout=30) as r:
    raw=r.read();return json.loads(raw) if raw else {}
  except urllib.error.HTTPError as e:e.read();raise RuntimeError('Vault HTTP '+str(e.code)+' (response withheld)') from None
 def login(self):self.token=self.api('/api/v1/auth/universal-auth/login',{'clientId':self.auth['client_id'],'clientSecret':self.auth['client_secret']},auth=False)['accessToken']
 def renew(self):
  a=self.auth;d=self.api('/api/v1/auth/universal-auth/identities/'+a['identity_id']+'/client-secrets',{'description':'Project-only automatic synchronization identity renewal','ttl':2592000});old=a['client_secret_id']
  a.update({'client_secret':d['clientSecret'],'client_secret_id':d['clientSecretData']['id'],'created_at':d['clientSecretData']['createdAt']});self.login();store(self.authpath,a)
  self.api('/api/v1/auth/universal-auth/identities/'+a['identity_id']+'/client-secrets/'+old+'/revoke',{})
 def query(self,path,**extra):return urllib.parse.urlencode({'workspaceId':self.project,'environment':'prod','secretPath':path,'expandSecretReferences':'false',**extra})
 def all(self):return self.api('/api/v3/secrets/raw?'+self.query('/',recursive='true'))['secrets']
 def get(self,path,name):return self.api('/api/v3/secrets/raw/'+urllib.parse.quote(name,safe='')+'?'+self.query(path))['secret']
 def put(self,path,name,value,comment,existing):
  old=existing.get(name);body={'workspaceId':self.project,'environment':'prod','secretPath':path,'secretValue':value,'secretComment':comment,'skipMultilineEncoding':True}
  if old and old['secretValue']==value and old.get('secretComment','')==comment:return
  if old:
   fresh=self.get(path,name)
   if fresh.get('version')!=old.get('version') and fresh['secretValue']!=value:raise RuntimeError('Concurrent vault edit; retry required')
  d=self.api('/api/v3/secrets/raw/'+urllib.parse.quote(name,safe=''),body,method='PATCH' if old else 'POST')
  existing[name]=d.get('secret',{'secretValue':value,'secretComment':comment})
 def ensure_folder(self,path,cache):
  parent='/'
  for name in path.strip('/').split('/'):
   if parent not in cache:
    q=urllib.parse.urlencode({'workspaceId':self.project,'environment':'prod','path':parent});cache[parent]={x['name'] for x in self.api('/api/v1/folders?'+q)['folders']}
   if name not in cache[parent]:self.api('/api/v1/folders',{'workspaceId':self.project,'environment':'prod','path':parent,'name':name});cache[parent].add(name)
   parent=parent.rstrip('/')+'/'+name
def capture_reload(deployments,ns,name):
 result=[]
 for d in deployments:
  if d['metadata']['namespace']!=ns or name not in refs(d['spec']['template']['spec']):continue
  m=d['metadata'];selector=d['spec']['selector'];assert not selector.get('matchExpressions'),'Complex deployment selector requires explicit review'
  labels=','.join(k+'='+v for k,v in selector['matchLabels'].items());pods=kube('get','pods','-n',ns,'-l',labels)['items']
  rs=kube('get','replicasets','-n',ns)['items'];allowed={r['metadata']['uid'] for r in rs if any(o.get('uid')==m['uid'] and o.get('kind')=='Deployment' for o in r['metadata'].get('ownerReferences',[]))}
  chosen=[{'name':p['metadata']['name'],'uid':p['metadata']['uid']} for p in pods if any(o.get('uid') in allowed for o in p['metadata'].get('ownerReferences',[]))]
  if chosen:result.append({'namespace':ns,'name':m['name'],'uid':m['uid'],'pods':chosen})
 return result
def queue_reloads(state,items):
 for item in items:
  key=item['namespace']+'/'+item['name'];old=state['reloads'].get(key)
  if old and old['uid']==item['uid']:
   known={p['uid'] for p in old['pods']};old['pods'].extend(p for p in item['pods'] if p['uid'] not in known)
  else:state['reloads'][key]=item
def reload_one(state,save):
 for key,item in list(state['reloads'].items()):
  ns=item['namespace'];d=kube('get','deployment',item['name'],'-n',ns)
  if d['metadata']['uid']!=item['uid']:raise RuntimeError('Deployment replaced during queued reload')
  labels=','.join(k+'='+v for k,v in d['spec']['selector']['matchLabels'].items());pods=kube('get','pods','-n',ns,'-l',labels)['items'];byuid={p['metadata']['uid']:p for p in pods}
  item['pods']=[p for p in item['pods'] if p['uid'] in byuid]
  ready=d.get('status',{}).get('readyReplicas',0);desired=d['spec'].get('replicas',1)
  if not item['pods']:
   if ready>=desired:del state['reloads'][key];save()
   continue
  if ready<desired:return 0
  old=item['pods'][0];pod=byuid[old['uid']]
  if pod['metadata'].get('deletionTimestamp'):return 0
  eviction={'apiVersion':'policy/v1','kind':'Eviction','metadata':{'name':old['name'],'namespace':ns},'deleteOptions':{'preconditions':{'uid':old['uid']}}}
  # Graceful eviction respects PodDisruptionBudgets and leaves Deployment/GitOps untouched.
  command(K+['create','--raw','/api/v1/namespaces/'+ns+'/pods/'+old['name']+'/eviction','-f','-'],json.dumps(eviction).encode())
  save();return 1
 return 0
def main():
 lock=open(PRIVATE/'cluster-sync.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 statepath=PRIVATE/'cluster-sync-state.json';state=json.loads(statepath.read_text()) if statepath.exists() else {'records':{},'reloads':{},'pending':{}}
 def save():store(statepath,state)
 report={'checked_at':now(),'resources':0,'write_enabled_resources':0,'write_enabled_keys':0,'applied_resources':0,'mirrored_fields':0,'conflicts':0,'blocked_edits':0,'errors':0,'pods_evicted':0}
 vault=Vault();items=kube('get','secrets','-A')['items'];deployments=kube('get','deployments','-A')['items'];indexed={(v['metadata']['namespace'],v['metadata']['name']):v for v in items}
 grouped=collections.defaultdict(dict)
 for value in vault.all():grouped[value['secretPath']][value['secretKey']]=value
 folder_cache={};initial={}
 for obj in sorted(items,key=lambda x:(x['metadata']['namespace'],x['metadata']['name'])):
  m=obj['metadata'];ns=m['namespace'];name=m['name'];identifier=ns+'/'+name;path='/'+identifier;report['resources']+=1
  try:
   vault.ensure_folder(path,folder_cache);existing=grouped[path];data=obj.get('data',{});record=state['records'].setdefault(identifier,{'uid':m['uid'],'base':initial.get((ns,name),obj).get('data',{})})
   allowed=set(WRITABLE.get((ns,name),set()))&set(data)
   if m.get('ownerReferences') or record['uid']!=m['uid'] or obj.get('immutable'):allowed=set()
   report['write_enabled_resources']+=bool(allowed);report['write_enabled_keys']+=len(allowed)
   if identifier in state['pending']:
    pending=state['pending'][identifier]
    if data==pending['desired']:
     queue_reloads(state,pending['reloads']);record['base']=data.copy();del state['pending'][identifier];save()
   used=set(RESERVED);mapping={}
   for key,b64 in sorted(data.items()):
    target=target_name(key,used);current,encoding=display(b64);mapping[key]={'target':target,'encoding':encoding,'current':current}
   desired=data.copy();actions={};issues=[];wrote=False
   for key,mapping_item in mapping.items():
    target=mapping_item['target'];v=existing.get(target)
    if not v:actions[key]='mirror';continue
    base=record['base'].get(key,data[key])
    if key not in allowed:
     actions[key]='mirror' if v['secretValue']!=mapping_item['current'] else 'same'
     if protected_edit(base,data[key],v['secretValue']):report['blocked_edits']+=1;issues.append('Protected field edit restored: '+target)
     continue
    val=encode(v['secretValue'],mapping_item['encoding']);action=decide(base,data[key],val,True);actions[key]=action
    if action=='conflict':report['conflicts']+=1;issues.append('Concurrent changes: '+target)
    if action=='apply':
     validate(val,data[key],key);fresh=vault.get(path,target)
     if fresh['secretValue']!=v['secretValue']:raise RuntimeError('Concurrent vault edit')
     desired[key]=val
   if not issues and desired!=data:
    reloads=capture_reload(deployments,ns,name);state['pending'][identifier]={'desired':desired,'reloads':reloads};save()
    patch=[{'op':'test','path':'/metadata/uid','value':m['uid']},{'op':'test','path':'/metadata/resourceVersion','value':m['resourceVersion']},{'op':'add','path':'/data','value':desired}]
    command(K+['patch','secret',name,'-n',ns,'--type=json','--patch-file=/dev/stdin'],json.dumps(patch).encode());obj=kube('get','secret',name,'-n',ns);assert obj.get('data',{})==desired,'Secret update was not retained';data=desired
    queue_reloads(state,reloads);del state['pending'][identifier];report['applied_resources']+=1;wrote=True;save()
   if not wrote and not issues and any(data[k]!=record['base'].get(k,data[k]) for k in allowed):
    queue_reloads(state,capture_reload(deployments,ns,name));save()
   for key,item in mapping.items():
    target=item['target'];value,encoding=display(data[key]);comment=json.dumps({'namespace':ns,'secret':name,'kubernetesKey':key,'encoding':encoding,'mode':'editable-three-way-sync' if key in allowed else 'cluster-owned-read-only-copy'})
    if actions.get(key) in ['mirror','same'] or key not in allowed or desired==data:
     if actions.get(key)!='conflict':vault.put(path,target,value,comment,existing);record['base'][key]=data[key];report['mirrored_fields']+=actions.get(key)=='mirror'
   snapshot=json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'));vault.put(path,'__K8S_RESOURCE_JSON',snapshot,'Current Kubernetes object snapshot. Managed by sync; editing this entry never applies metadata, keys or values.',existing)
   policy={'editable_keys':[mapping[k]['target'] for k in sorted(allowed)],'cluster_owned_keys':[mapping[k]['target'] for k in sorted(set(data)-allowed)],'interval_seconds':60,'conflicts':'Both sides changed differently: no overwrite. Set the editable entry to the actual value shown in __K8S_RESOURCE_JSON to acknowledge; then edit again.','deletion':'Deleting a vault field is not a request to delete Kubernetes data.','reload':'Affected Deployment pods are evicted gracefully one at a time; CronJobs use new values on next run.'}
   vault.put(path,'__SYNC_POLICY',json.dumps(policy,ensure_ascii=True,sort_keys=True),'Read policy before editing. Encryption keys, bootstrap, DB passwords and operator certificates require their own rotation procedure.',existing)
   status={'state':'attention' if issues else 'synchronized','issues':issues};vault.put(path,'__SYNC_STATUS',json.dumps(status,sort_keys=True),'Read-only synchronization result; no credential values.',existing)
   save()
  except Exception as e:
   report['errors']+=1
   try:vault.put(path,'__SYNC_STATUS',json.dumps({'state':'error','error_type':type(e).__name__,'message':'Synchronization stopped for this resource; no values logged. Validate input, encoding, identity and conflicts.'}),'Read-only synchronization status',existing)
   except Exception:pass
 for identifier in set(state['records'])-set(ns+'/'+name for ns,name in indexed):
  path='/'+identifier
  try:vault.put(path,'__SYNC_STATUS',json.dumps({'state':'source-missing','message':'Kubernetes Secret absent. Vault copy retained; it will not be recreated automatically.'}),'Read-only synchronization status',grouped[path])
  except Exception:report['errors']+=1
 try:report['pods_evicted']=reload_one(state,save)
 except Exception:report['errors']+=1
 report['pending_reloads']=len(state['reloads']);report['completed_at']=now();report['healthy']=report['errors']==0 and report['conflicts']==0
 store(PRIVATE/'cluster-sync-last.json',report);save();print(json.dumps(report));return 0 if report['healthy'] else 1
if __name__=='__main__':
 try:sys.exit(main())
 except BlockingIOError:print('Synchronization already running');sys.exit(0)
 except Exception as e:
  store(PRIVATE/'cluster-sync-last.json',{'checked_at':now(),'healthy':False,'errors':1,'error_type':type(e).__name__});print('Synchronization stopped; private values withheld');sys.exit(1)
