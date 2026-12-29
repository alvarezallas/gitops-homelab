import app as a,os,json,hashlib,httpx
from types import SimpleNamespace
from unittest.mock import MagicMock
os.environ.update(INGEST_TOKEN='test',WIKI_SITE_ID='local',WIKI_API_KEY='test')
req=SimpleNamespace(headers={'authorization':'Bearer test'})
def put(file,obj): (a.ROOT/file).write_text(json.dumps(obj))
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
docs={'broken/README.md':'# broken','good/README.md':'# good','conflict/README.md':'# conflict','badindex/README.md':'# badindex','badindex/z.md':'# lost','last/README.md':'# last','knowledge/inventario.md':'- [good](good/README.md)\n- [missing](missing/README.md)\n- [escape](../README.md)'}
put('publication.json',{'documents':[dict(path=p,content=x) for p,x in docs.items()]})
put('history-publication.json',{'documents':[{'path':'good/20261229T000000Z/README.md'}]})
assert a.wiki_projects(req)==dict(current=['good'],history=['good'])
put('wiki-map.json',{'conflict/README.md':{'id':'prev','sha':sha('old')}})
def response(r):
 if r.method=='GET':return httpx.Response(200,json={'page':{'content':'manual'}})
 body=json.loads(r.content)
 if body['path'].startswith('broken/'):return httpx.Response(403)
 return httpx.Response(200,json={'ok':True,'page':{'id':body['path']}})
real=httpx.Client
a.httpx.Client=lambda **kw:real(transport=httpx.MockTransport(response),**kw)
result=a.wiki_sync(req)
assert result['failed']=={'broken':'403'} and result['conflicts']==['conflict/README.md'] and result['updated']==5,result
indexed={'conflict/README.md':'old','broken/README.md':'old'}
class DB:
 def __enter__(self):self.tmp=indexed.copy();return self
 def __exit__(self,exc,*args):
  if not exc:indexed.update(self.tmp)
 def execute(self,q,params=None):
  if q.startswith('insert into documents'):self.tmp[params[0]]=params[2]
  return self
 def fetchall(self):return [(p,sha(x)) for p,x in indexed.items()]
 def fetchone(self):return (len(indexed),)
a.db=DB
a.refresh_metrics=lambda:None
def emb(xs):
 if 'lost' in str(xs):raise ValueError('injected')
 return [[0.0]*1024 for x in xs]
a.embeddings=emb
r=a.reindex(req)
assert r['pending']==['badindex','broken','conflict'],r
assert indexed['broken/README.md']==indexed['conflict/README.md']=='old'
assert 'badindex/README.md' not in indexed and indexed['last/README.md']=='# last' and indexed['good/README.md']=='# good'
assert a.reindex(req)['changed']==0
print('OK: registry filtering, 403, manual edit, embedding rollback, healthy projects, retry')
