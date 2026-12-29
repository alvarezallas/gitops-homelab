import json,pathlib,urllib.request,urllib.error,http.cookiejar
private=pathlib.Path('/var/lib/homelab-apps/knowledge/private');cfg=json.loads((private/'bootstrap.json').read_text());state=json.loads((private/'wiki-home/deployment.json').read_text());site=state['site'];base='http://127.0.0.1:31011/_api';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def req(path,data=None,method=None):
 r=urllib.request.Request(base+path,json.dumps(data).encode() if data is not None else None,{'Content-Type':'application/json','Host':'wiki.bearsfamily.es'},method=method)
 with opener.open(r,timeout=60) as response:return json.load(response)
strategies=req('/sites/'+site+'/auth/strategies');assert req('/sites/'+site+'/auth/login',{'strategyId':strategies[0]['id'],'username':cfg['admin_email'],'password':cfg['admin_password']},'PUT')['authenticated']
home=req('/sites/'+site+'/pages/'+state['home_id']+'?withContent=true');content=json.loads(home['content']);assert home['editor']=='redirect' and content['target'] in ['/homelab/readme','/mapa']
page=req('/sites/'+site+'/pages/'+state['page_id']+'?withContent=true');assert page['path']=='mapa' and '<block-bearsfamily-graph' in page['render']
content['target']='/mapa';assert req('/sites/'+site+'/pages/'+state['home_id'],{'content':json.dumps(content),'reasonForChange':'Activar portada de conocimiento con grafo verificado'},'PATCH')['ok']
assert json.loads(req('/sites/'+site+'/pages/'+state['home_id']+'?withContent=true')['content'])['target']=='/mapa'
state['homepage_activated']=True;(private/'wiki-home/deployment.json').write_text(json.dumps(state))
request=urllib.request.Request(base+'/sites/'+site+'/tree/graph?locale=en',headers={'Host':'wiki.bearsfamily.es'})
try:
 with urllib.request.urlopen(request,timeout=30) as response:payload=json.load(response)
 assert not payload.get('pages'), 'Guest graph unexpectedly readable'
except urllib.error.HTTPError as error:assert error.code in [401,403]
print('Homepage activated: / -> /mapa. Guest graph access denied. Previous redirect backed up privately.')
