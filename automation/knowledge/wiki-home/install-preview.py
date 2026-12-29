import json,pathlib,urllib.request,urllib.error,http.cookiejar,hashlib,uuid
private=pathlib.Path('/var/lib/homelab-apps/knowledge/private');cfg=json.loads((private/'bootstrap.json').read_text());site=json.loads((private/'wiki-auth.json').read_text())['site'];base='http://127.0.0.1:31011/_api';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));backup=private/'wiki-home';backup.mkdir(exist_ok=True,mode=0o700)
def req(path,data=None,method=None,raw=False):
 body=data if raw else json.dumps(data).encode() if data is not None else None
 r=urllib.request.Request(base+path,body,{'Content-Type':'application/octet-stream' if raw else 'application/json','Host':'wiki.bearsfamily.es'},method=method)
 try:
  with opener.open(r,timeout=90) as response:return json.load(response)
 except urllib.error.HTTPError as error:raise RuntimeError('Wiki API HTTP '+str(error.code)+' '+error.read().decode()[:250]) from None
strategies=req('/sites/'+site+'/auth/strategies');assert req('/sites/'+site+'/auth/login',{'strategyId':strategies[0]['id'],'username':cfg['admin_email'],'password':cfg['admin_password']},'PUT').get('authenticated')
home=req('/sites/'+site+'/pages/1867eaf483ceab?path=home&locale=en&withContent=true');assert home['editor']=='redirect' and json.loads(home['content'])['target']=='/homelab/readme','Homepage changed; review first'
if not (backup/'home-before.json').exists():(backup/'home-before.json').write_text(json.dumps(home));(backup/'home-before.json').chmod(0o600)
package=pathlib.Path('/home/alvarense/.cache/wiki-home/block-bearsfamily-graph.wkblock').read_bytes();result=req('/sites/'+site+'/blocks/import',package,'POST',True);assert result.get('ok',True)
blocks=req('/sites/'+site+'/blocks');block=next(b for b in blocks if b['block']=='bearsfamily-graph');assert block['isEnabled'] and block['isCustom']
content='# Conocimiento BearsFamily\n\n::block-bearsfamily-graph\n::\n';render='<block-bearsfamily-graph></block-bearsfamily-graph>'
values={'path':'mapa','locale':'en','title':'Conocimiento BearsFamily','description':'Mapa interactivo de proyectos y documentos','editor':'markdown','content':content,'render':render,'publishState':'published','isBrowsable':False,'isSearchable':False,'showSidebar':False,'showToc':False,'allowComments':False,'allowRatings':False,'reasonForChange':'Portada con grafo de conocimiento vigente'}
try:existing=req('/sites/'+site+'/pages/177f30e3d62f8e?path=mapa&locale=en&withContent=true')
except RuntimeError as error:
 if 'HTTP 404' not in str(error):raise
 existing=None
if existing:
 assert 'block-bearsfamily-graph' in existing.get('content',''),'Existing mapa page is not owned by this task'
 saved=req('/sites/'+site+'/pages/'+existing['id'],values,'PATCH')
else:saved=req('/sites/'+site+'/pages',values,'POST')
assert saved.get('ok');page=saved['page'];page=req('/sites/'+site+'/pages/'+page['id']+'?withContent=true');assert '<block-bearsfamily-graph' in page['render']
group=req('/groups/20000000-0000-4000-8000-000000000002');original=json.loads(json.dumps(group))
if not (backup/'reader-before.json').exists():(backup/'reader-before.json').write_text(json.dumps(group));(backup/'reader-before.json').chmod(0o600)
rules=group['rules']
for path in ['home','mapa']:
 if not any(r['path']==path and r['match']=='EXACT' and r['mode']=='ALLOW' for r in rules):rules.append({'id':str(uuid.uuid4()),'name':'Read knowledge homepage','roles':['read:pages'],'match':'EXACT','mode':'ALLOW','path':path,'tags':[],'locales':['en'],'sites':[site]})
req('/groups/'+group['id'],{'permissions':group['permissions'],'rules':rules},'PUT');fresh=req('/groups/'+group['id']);assert all(r in fresh['rules'] for r in original['rules']) and fresh['permissions']==original['permissions']
guest=req('/groups/10000000-0000-4000-8000-000000000001');assert not guest['rules'] and not guest['permissions']
state={'site':site,'page_id':page['id'],'home_id':home['id'],'block_id':block['id'],'package_sha256':hashlib.sha256(package).hexdigest(),'homepage_activated':False};(backup/'deployment.json').write_text(json.dumps(state));(backup/'deployment.json').chmod(0o600)
print('Custom block installed/enabled; /mapa preview published; exact reader access added; old homepage preserved pending browser verification')
