#!/usr/bin/python3
"""Renew scoped pilot credentials using only its project maintenance identity."""
import pathlib,runpy,json,datetime,subprocess,sys
root=pathlib.Path('/usr/local/lib/homelab-infisical')
if not (root/'api-client.py').exists():root=pathlib.Path('/home/alvarense/.cache/infisical-install')
client=runpy.run_path(str(root/'api-client.py'));api=client['api'];private=client['private'];p=private/'pilot.json';s=json.loads(p.read_text());m=s['maintenance']
def save():p.write_text(json.dumps(s));p.chmod(0o600)
def login(c):return api('/api/v1/auth/universal-auth/login',{'clientId':c['client_id'],'clientSecret':c['client_secret']},token=False)['accessToken']
def due(created):return datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(created.replace('Z','+00:00'))>datetime.timedelta(days=23)
token=login(m);changed=[]
if due(m['created_at']):
 d=api('/api/v1/auth/universal-auth/identities/'+m['identity_id']+'/client-secrets',{'description':'Project-only automatic self-renewal','ttl':2592000},token=token)
 old=m['client_secret_id'];test={**m,'client_secret':d['clientSecret']};newtoken=login(test)
 m.update({'client_secret':d['clientSecret'],'client_secret_id':d['clientSecretData']['id'],'created_at':d['clientSecretData']['createdAt']});save()
 api('/api/v1/auth/universal-auth/identities/'+m['identity_id']+'/client-secrets/'+old+'/revoke',{},token=newtoken);token=newtoken;changed.append('maintenance')
if due(s['client_secret_created']) or '--verify-rotation' in sys.argv:
 d=api('/api/v1/auth/universal-auth/identities/'+s['identity_id']+'/client-secrets',{'description':'Automatic read-only Kubernetes credential renewal','ttl':2592000},token=token)
 new={**s,'client_secret':d['clientSecret']};newtoken=login(new)
 q='?workspaceId='+s['project_id']+'&environment=prod&secretPath=%2F'
 assert api('/api/v3/secrets/raw/PILOT_VALUE'+q,token=newtoken)['secret']['secretValue']==s['synthetic_value']
 old=s['client_secret_id'];s.update({'client_secret':d['clientSecret'],'client_secret_id':d['clientSecretData']['id'],'client_secret_created':d['clientSecretData']['createdAt']});save()
 # Preserve the old viewer credential until natural expiry: controller may cache its prior access token.
 s.setdefault('superseded_credential_ids',[]).append(old);save();changed.append('reader')
# Retry Kubernetes delivery on every run, including a prior partial rotation.
secret={'apiVersion':'v1','kind':'Secret','metadata':{'name':'infisical-pilot-universal','namespace':'infisical-pilot'},'type':'Opaque','stringData':{'clientId':s['client_id'],'clientSecret':s['client_secret']}}
result=subprocess.run(['kubectl','--kubeconfig=/etc/kubernetes/admin.conf','apply','-f','-'],input=json.dumps(secret).encode(),capture_output=True,timeout=30);assert result.returncode==0,'Credential Secret update failed'
proof={'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'rotated' if changed else 'not_due','changed':changed,'scope':'BearsFamily Pilot only','bootstrap_token_used':False}
(private/'credential-maintenance-last.json').write_text(json.dumps(proof));(private/'credential-maintenance-last.json').chmod(0o600)
print(json.dumps(proof))
