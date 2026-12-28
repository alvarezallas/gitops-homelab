"""One-time private Kubernetes Secret inventory copy. Never logs values."""
import pathlib,json,subprocess,runpy,datetime,base64,hashlib,urllib.request,urllib.error,urllib.parse,re,os
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');root=pathlib.Path('/home/alvarense/.cache/infisical-install')
client=runpy.run_path(str(root/'api-client.py'));ctx=client['ctx'];bootstrap=client['bootstrap'];K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
statefile=private/'cluster-import.json';snapshotfile=private/'cluster-import-snapshot.json.gpg'
state=json.loads(statefile.read_text()) if statefile.exists() else {'started_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'verified_resources':0}
def save():
 state['updated_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();statefile.write_text(json.dumps(state));statefile.chmod(0o600)
def api(path,body=None):
 headers={'Host':'infisical.bearsfamily.es','Content-Type':'application/json','Authorization':'Bearer '+bootstrap['identity']['credentials']['token']}
 req=urllib.request.Request('https://127.0.0.1:31013'+path,json.dumps(body).encode() if body is not None else None,headers)
 try:
  with urllib.request.urlopen(req,context=ctx,timeout=60) as r:return json.load(r)
 except urllib.error.HTTPError as e:
  e.read();raise RuntimeError('Infisical request failed HTTP '+str(e.code)+' (response withheld)') from None
def run(cmd,data=None):
 p=subprocess.run(cmd,input=data,capture_output=True,timeout=180)
 if p.returncode:raise RuntimeError('Private import command failed: '+cmd[0]+'; details withheld')
 return p.stdout
def params(path):return urllib.parse.urlencode({'workspaceId':state['project_id'],'environment':'prod','secretPath':path,'expandSecretReferences':'false','viewSecretValue':'true'})
try:
 state['status']='running';state.pop('error_type',None)
 state['stage']='encrypted-source-snapshot';save()
 if not snapshotfile.exists():
  raw=run(K+['get','secrets','-A','-o','json']);doc=json.loads(raw);assert doc.get('kind') in ['List','SecretList']
  fd=os.open(snapshotfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
  run(['gpg','--batch','--yes','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--symmetric','--cipher-algo','AES256','--output',str(snapshotfile)],raw)
  assert run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--decrypt',str(snapshotfile)])==raw
 else:doc=json.loads(run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(private/'backup-passphrase'),'--decrypt',str(snapshotfile)]))
 items=doc['items'];state['source_resources']=len(items);state['source_data_keys']=sum(len(s.get('data',{})) for s in items);state['namespaces']=len({s['metadata']['namespace'] for s in items});state['source_list_resource_version']=doc['metadata']['resourceVersion'];save()
 if 'project_id' not in state:
  d=api('/api/v1/projects',{'projectName':'BearsFamily Kubernetes','projectDescription':'Manual inventory snapshot of all Kubernetes Secrets. Original Kubernetes objects and their controllers remain authoritative. No automatic synchronization or rotation. Includes bootstrap and operator-managed copies; preserve independent recovery.','slug':'bearsfamily-kubernetes','template':'default','type':'secret-manager','hasDeleteProtection':True})
  project=d.get('project',d.get('workspace',d));state['project_id']=project['id'];state['project_slug']=project['slug'];save()
 cfg=json.loads((private/'bootstrap.json').read_text());email=cfg['admin_email'];members=api('/api/v1/projects/'+state['project_id']+'/memberships')['memberships']
 if not any(m.get('user',{}).get('email')==email for m in members):api('/api/v1/projects/'+state['project_id']+'/memberships',{'emails':[email],'roleSlugs':['admin']})
 members=api('/api/v1/projects/'+state['project_id']+'/memberships')['memberships'];assert sum(m.get('user',{}).get('email')==email for m in members)==1
 state['human_membership_verified']=True;state['stage']='copy-and-verify';save()
 folders={};binary=0;verified=0;fields=0
 def folder(parent,name):
  if parent not in folders:
   q=urllib.parse.urlencode({'workspaceId':state['project_id'],'environment':'prod','path':parent});d=api('/api/v1/folders?'+q);folders[parent]={x['name'] for x in d['folders']}
  if name not in folders[parent]:
   api('/api/v1/folders',{'workspaceId':state['project_id'],'environment':'prod','path':parent,'name':name});folders[parent].add(name)
  return parent.rstrip('/')+'/'+name
 def put(name,value,path,comment,existing):
  if name not in existing:
   api('/api/v3/secrets/raw/'+urllib.parse.quote(name,safe=''),{'workspaceId':state['project_id'],'environment':'prod','secretPath':path,'secretValue':value,'secretComment':comment,'skipMultilineEncoding':True})
  elif existing[name]['secretValue']!=value:raise RuntimeError('Existing imported content differs; refused overwrite')
 for obj in sorted(items,key=lambda x:(x['metadata']['namespace'],x['metadata']['name'])):
  meta=obj['metadata'];ns=meta['namespace'];name=meta['name'];path=folder(folder('/',ns),name)
  existing={v['secretKey']:v for v in api('/api/v3/secrets/raw?'+params(path))['secrets']}
  expected={'__K8S_RESOURCE_JSON':json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'))};encoded={};used=set(expected)
  for key,b64 in sorted(obj.get('data',{}).items()):
   candidate=re.sub('[^A-Za-z0-9_]','_',key).upper()[:100]
   if not candidate or candidate in used:candidate='KEY_'+hashlib.sha256(key.encode()).hexdigest()[:20]
   used.add(candidate);raw=base64.b64decode(b64,validate=True)
   try:
    value=raw.decode('utf-8');assert '\x00' not in value;encoding='utf-8'
   except (UnicodeDecodeError,AssertionError):value=b64;encoding='base64';binary+=1
   expected[candidate]=value;encoded[candidate]=(key,encoding)
  put('__K8S_RESOURCE_JSON',expected['__K8S_RESOURCE_JSON'],path,'Exact source Kubernetes Secret JSON, including original base64 data/type/metadata. Snapshot only; not a synchronization source. Keep bootstrap outside the vault.',existing)
  for target,(key,encoding) in encoded.items():
   comment=json.dumps({'namespace':ns,'secret':name,'kubernetesKey':key,'encoding':encoding,'kubernetesType':obj.get('type','Opaque'),'mode':'snapshot-only; edits do not update Kubernetes'},ensure_ascii=True)
   put(target,expected[target],path,comment,existing)
  actual={v['secretKey']:v['secretValue'] for v in api('/api/v3/secrets/raw?'+params(path))['secrets']}
  assert actual==expected,'Round-trip content mismatch (values withheld)'
  restored=json.loads(actual['__K8S_RESOURCE_JSON']);assert restored.get('data',{})==obj.get('data',{}) and restored.get('type','Opaque')==obj.get('type','Opaque')
  for target,(key,encoding) in encoded.items():
   raw=actual[target].encode('utf-8') if encoding=='utf-8' else base64.b64decode(actual[target],validate=True)
   assert raw==base64.b64decode(obj['data'][key],validate=True),'Binary round-trip mismatch'
  verified+=1;fields+=len(expected);state.update({'verified_resources':verified,'verified_entries':fields,'binary_values':binary});save()
 current=json.loads(run(K+['get','secrets','-A','-o','json']))['items'];indexed={(v['metadata']['namespace'],v['metadata']['name']):v for v in current};changed=[]
 for obj in items:
  m=obj['metadata'];now=indexed.get((m['namespace'],m['name']))
  if not now or any(now['metadata'].get(k)!=m.get(k) for k in ['uid','ownerReferences']) or now.get('data',{})!=obj.get('data',{}) or now.get('type','Opaque')!=obj.get('type','Opaque'):changed.append(m['namespace']+'/'+m['name'])
 state['source_changed_during_copy']=changed;state['current_resources']=len(current);state['stage']='complete';state['status']='complete';state['completed_at']=datetime.datetime.now(datetime.timezone.utc).isoformat();save()
 print(json.dumps({k:state[k] for k in ['status','source_resources','source_data_keys','namespaces','verified_resources','verified_entries','binary_values','human_membership_verified','current_resources','source_changed_during_copy','completed_at']}))
except Exception as e:
 state['stage']='failed';state['status']='failed';state['error_type']=type(e).__name__;save();print('Private import failed; error type '+type(e).__name__+'; no values logged');raise SystemExit(1)
