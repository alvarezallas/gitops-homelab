import pathlib,json,runpy,subprocess,secrets,os
root=pathlib.Path('/home/alvarense/.cache/infisical-install');client=runpy.run_path(str(root/'api-client.py'));api=client['api'];private=client['private']
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
state=private/'pilot.json';s=json.loads(state.read_text()) if state.exists() else {}
def save():state.write_text(json.dumps(s));state.chmod(0o600)
def apply(d):
 p=subprocess.run(K+['apply','-f','-'],input=json.dumps(d).encode(),capture_output=True,timeout=30)
 assert p.returncode==0,p.stderr.decode()[-350:]
if 'project_id' not in s:
 d=api('/api/v1/projects',{'projectName':'BearsFamily Pilot','projectDescription':'Synthetic Kubernetes synchronization and recovery validation; no production credentials','slug':'bearsfamily-pilot','template':'default','type':'secret-manager'})
 project=d.get('project',d.get('workspace',d));s['project_id']=project['id'];s['project_slug']=project['slug'];save();print('Pilot project created')
if 'identity_id' not in s:
 d=api('/api/v1/projects/'+s['project_id']+'/identities',{'name':'kubernetes-infisical-pilot','roles':[{'role':'viewer'}]})
 identity=d.get('identity',d);s['identity_id']=identity['id'];save();print('Project-scoped read-only machine identity created')
def find(d,key):
 if isinstance(d,dict):
  if key in d:return d[key]
  for v in d.values():
   x=find(v,key)
   if x is not None:return x
 if isinstance(d,list):
  for v in d:
   x=find(v,key)
   if x is not None:return x
 return None
if 'client_id' not in s:
 d=api('/api/v1/auth/universal-auth/identities/'+s['identity_id'],{'accessTokenTTL':600,'accessTokenMaxTTL':1200})
 s['client_id']=find(d,'clientId');assert s['client_id'];save();print('Universal Auth configured: 10-minute access tokens, read-only project identity')
if 'client_secret' not in s:
 d=api('/api/v1/auth/universal-auth/identities/'+s['identity_id']+'/client-secrets',{'description':'Kubernetes pilot; expires after 30 days; managed renewal','ttl':2592000})
 s['client_secret']=d['clientSecret'];s['client_secret_id']=d['clientSecretData']['id'];s['client_secret_created']=d['clientSecretData']['createdAt'];save();print('Expiring client credential stored privately')
if 'synthetic_value' not in s:
 s['synthetic_value']=secrets.token_urlsafe(24);save()
 api('/api/v3/secrets/raw/PILOT_VALUE',{'workspaceId':s['project_id'],'environment':'prod','secretPath':'/','secretValue':s['synthetic_value'],'secretComment':'Synthetic validation only'})
 s['secret_created']=True;save();print('Synthetic secret stored')
apply({'apiVersion':'v1','kind':'Secret','metadata':{'name':'infisical-pilot-universal','namespace':'infisical-pilot'},'type':'Opaque','stringData':{'clientId':s['client_id'],'clientSecret':s['client_secret']}})
public=[]
def add(apiVersion,kind,name,spec=None,**extra):
 d={'apiVersion':apiVersion,'kind':kind,'metadata':{'name':name,'namespace':'infisical-pilot','annotations':{'argocd.argoproj.io/sync-options':'Prune=false,Delete=false'}},**extra}
 if spec is not None:d['spec']=spec
 public.append(d);return d
add('secrets.infisical.com/v1beta1','InfisicalConnection','infisical-pilot',{'address':'http://127.0.0.1:8085'})
add('secrets.infisical.com/v1beta1','InfisicalAuth','infisical-pilot',{'infisicalConnectionRef':{'name':'infisical-pilot','namespace':'infisical-pilot'},'method':'universal','universal':{'clientIdRef':{'name':'infisical-pilot-universal','namespace':'infisical-pilot','key':'clientId'},'clientSecretRef':{'name':'infisical-pilot-universal','namespace':'infisical-pilot','key':'clientSecret'}}})
add('secrets.infisical.com/v1beta1','InfisicalStaticSecret','infisical-pilot',{'infisicalAuthRef':{'name':'infisical-pilot','namespace':'infisical-pilot'},'syncOptions':{'refreshInterval':'60s','instantUpdates':False},'sources':[{'projectId':s['project_id'],'environmentSlug':'prod','secretPath':'/'}],'targets':[{'name':'infisical-pilot-synced','namespace':'infisical-pilot','kind':'Secret','creationPolicy':'Orphan'}]})
dest=root/'gitops/platform/infisical-operator/pilot.json';dest.write_text(json.dumps({'apiVersion':'v1','kind':'List','items':public},indent=2));os.chown(dest,1000,1000)
idx=dest.parent/'kustomization.yaml';text=idx.read_text()
if '- pilot.json' not in text:idx.write_text(text.rstrip()+'\n- pilot.json\n');os.chown(idx,1000,1000)
print('Pilot GitOps sources prepared privately with references only; existing Secrets untouched')
