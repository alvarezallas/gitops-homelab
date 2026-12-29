import json,pathlib,urllib.request,http.cookiejar,hashlib,shutil
private=pathlib.Path('/var/lib/homelab-apps/knowledge/private');cfg=json.loads((private/'bootstrap.json').read_text());state=json.loads((private/'wiki-home/deployment.json').read_text());site=state['site'];base='http://127.0.0.1:31011/_api';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def req(path,data=None,method=None,raw=False):
 body=data if raw else json.dumps(data).encode() if data is not None else None
 r=urllib.request.Request(base+path,body,{'Content-Type':'application/octet-stream' if raw else 'application/json','Host':'wiki.bearsfamily.es'},method=method)
 with opener.open(r,timeout=90) as response:return json.load(response)
strategies=req('/sites/'+site+'/auth/strategies');assert req('/sites/'+site+'/auth/login',{'strategyId':strategies[0]['id'],'username':cfg['admin_email'],'password':cfg['admin_password']},'PUT')['authenticated']
home=req('/sites/'+site+'/pages/'+state['home_id']+'?withContent=true');assert json.loads(home['content'])['target']=='/mapa'
groups=[req('/groups/'+id) for id in ['10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000002']]
cache=pathlib.Path('/home/alvarense/.cache/wiki-home');old=cache/'block-bearsfamily-graph.wkblock';backup=private/'wiki-home/block-bearsfamily-graph-1.0.0.wkblock'
if old.exists() and not backup.exists():shutil.copyfile(old,backup);backup.chmod(0o600)
package=(cache/'neural-graph.wkblock').read_bytes();assert req('/sites/'+site+'/blocks/import',package,'POST',True).get('ok',True)
block=next(b for b in req('/sites/'+site+'/blocks') if b['block']=='bearsfamily-graph');assert block['isEnabled'] and block['isCustom'] and block['version']=='1.1.0'
for group in groups:
 fresh=req('/groups/'+group['id']);assert fresh['rules']==group['rules'] and fresh['permissions']==group['permissions']
assert req('/sites/'+site+'/pages/'+state['home_id']+'?withContent=true')['content']==home['content']
state.update(block_version=block['version'],package_sha256=hashlib.sha256(package).hexdigest());(private/'wiki-home/deployment.json').write_text(json.dumps(state));shutil.copyfile(cache/'neural-graph.wkblock',old)
print('Neural graph 1.1.0 imported/enabled. Home redirect and reader/guest permissions unchanged. Previous package backed up privately.')
