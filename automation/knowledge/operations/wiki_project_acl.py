import json,pathlib,urllib.request,urllib.error,http.cookies,uuid
private=pathlib.Path('/var/lib/homelab-apps/knowledge/private');cfg=json.loads((private/'bootstrap.json').read_text());stored=json.loads((private/'wiki-auth.json').read_text());site=stored['site'];cookie=''
def req(path,data=None,method=None):
 global cookie
 r=urllib.request.Request('http://127.0.0.1:31011/_api'+path,json.dumps(data).encode() if data is not None else None,{'Content-Type':'application/json','Host':'wiki.bearsfamily.es','Cookie':cookie},method=method)
 try:
  with urllib.request.urlopen(r,timeout=60) as response:
   body=json.load(response);jar=http.cookies.SimpleCookie();jar.load(response.headers.get('Set-Cookie',''))
   if jar:cookie='; '.join(k+'='+v.value for k,v in jar.items())
   return body
 except urllib.error.HTTPError as error:raise RuntimeError('Wiki API HTTP '+str(error.code)) from None

import re,os
os.umask(0o077)
def required(items):
 out=set()
 for p in items['current']:
  if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,99}',p) or p in {'knowledge','history','private','privado','privados','sesiones','runtime','logs','secrets','credentials','archives','archive','historico','node_modules','transcripts','secretos','credenciales','transcripciones'}:
   continue
  out.add(p)
  if p in items['history']:out.add('history/'+p)
 return out

def extend(group,paths,roles):
 if group['permissions']:raise RuntimeError('Unexpected group permissions')
 rules=list(group['rules'])
 for path in sorted(paths):
  if any(r['path']==path for r in rules):continue
  if any(r['mode']=='DENY' and (not r['path'] or path.startswith(r['path']+'/')) for r in rules):
   print('Explicit deny preserved',path);continue
  rules.append(dict(id=str(uuid.uuid4()),name='Registered project '+path,roles=roles,match='SUBTREE',mode='ALLOW',path=path,tags=[],locales=[],sites=[site]))
 return rules

def main():
 state=private/'managed-wiki-projects.json'
 known=set(json.loads(state.read_text())) if state.exists() else set()
 request=urllib.request.Request('http://127.0.0.1:31010/admin/wiki-projects',headers={'Authorization':'Bearer '+cfg['ingest_token']})
 with urllib.request.urlopen(request,timeout=20) as response:paths=required(json.load(response))-known
 if not paths:return
 strategies=req('/sites/'+site+'/auth/strategies');login=req('/sites/'+site+'/auth/login',{'strategyId':strategies[0]['id'],'username':cfg['admin_email'],'password':cfg['admin_password']},'PUT');assert login.get('authenticated'),'Wiki admin authentication requires review'
 groups=req('/groups')
 reader=['read:pages','read:source']
 errors=[]
 for summary,roles in [(next(g for g in groups if g['name']=='Homelab publisher'),reader+['write:pages','manage:pages']),(next(g for g in groups if g['id']=='20000000-0000-4000-8000-000000000002' and g['name']=='Users'),reader)]:
  url='/groups/'+summary['id']
  for path in sorted(paths):
   try:
    group=req(url)
    rules=extend(group,{path},roles)
    if rules==group['rules']:continue
    dest=private/('wiki-before-auto-'+str(uuid.uuid4())+'.json')
    with dest.open('x') as out:json.dump(group,out)
    fresh=req(url)
    if fresh['permissions'] or fresh['rules']!=group['rules']:raise RuntimeError('Concurrent edit')
    req(url,{'permissions':[],'rules':rules},'PUT')
    fresh=req(url)
    if fresh['permissions'] or not all(r in fresh['rules'] for r in rules):raise RuntimeError('Verification failed')
    print('Added',summary['name'],path)
   except Exception as exc:
    errors.append(path);print('Pending',summary['name'],path,type(exc).__name__)
 tmp=state.with_suffix('.tmp')
 tmp.write_text(json.dumps(sorted(known | (paths-set(errors)))))
 tmp.replace(state)
 if errors:raise RuntimeError('Pending Wiki rules')
 print('Checked paths',len(paths))
if __name__=='__main__':main()
