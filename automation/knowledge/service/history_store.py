"""Explicit historical retrieval. Never part of current search or automatic RAG."""
import json,hashlib,re,posixpath,threading,datetime
from pathlib import Path
from urllib.parse import quote,urlsplit,unquote
from fastapi import APIRouter,Request,HTTPException
from document_paths import document_path,project_name
from corpus_policy import findings
router=APIRouter();ROOT=Path('/data/sources');LOCK=threading.Lock();_db=None;_auth=None;_chunks=None
def configure(db,auth,chunks):
 global _db,_auth,_chunks
 _db=db;_auth=auth;_chunks=chunks
def schema(connection):
 connection.execute('''CREATE TABLE IF NOT EXISTS history_documents(path text PRIMARY KEY,original_path text NOT NULL,title text NOT NULL,content text NOT NULL,sha256 text NOT NULL,revision text NOT NULL,archived_at timestamptz NOT NULL);
 CREATE TABLE IF NOT EXISTS history_chunks(id bigserial PRIMARY KEY,path text REFERENCES history_documents(path) ON DELETE CASCADE,position int NOT NULL,heading text,content text NOT NULL,search tsvector,UNIQUE(path,position));
 CREATE INDEX IF NOT EXISTS history_chunks_search_idx ON history_chunks USING gin(search);''')
def archive_path(path):
 try:document_path(path)
 except ValueError as e:raise HTTPException(400,str(e)) from None
 parts=path.split('/')
 if len(parts)<3 or not re.fullmatch(r'\d{8}T\d{6}Z',parts[1]):raise HTTPException(400,'Expected project/snapshot/document.md')
 return path
def result_meta(row):
 path,original,title,revision,archived,sha=row
 return {'path':path,'original_path':original,'title':title,'revision':revision,'archived_at':archived.isoformat(),'updated_at':archived.isoformat(),'sha256':sha,'scope':'historical','warning':'Historical evidence; consult current documentation before describing or changing present configuration.','url':'https://wiki.bearsfamily.es/history/'+quote(path.removesuffix('.md').lower())}
def search_history(query,limit=6,project=None):
 try:project_name(project)
 except ValueError as e:raise HTTPException(400,str(e)) from None
 if not isinstance(query,str) or not 2<=len(query)<=500:raise HTTPException(400,'Query must contain 2–500 characters')
 with _db() as c:
  rows=c.execute("SELECT d.path,d.original_path,d.title,d.revision,d.archived_at,d.sha256,h.heading,h.content,ts_rank_cd(h.search,websearch_to_tsquery('spanish',%s)) rank FROM history_chunks h JOIN history_documents d ON d.path=h.path WHERE h.search@@websearch_to_tsquery('spanish',%s) AND (%s::text IS NULL OR split_part(d.path,'/',1)=%s) ORDER BY rank DESC,d.archived_at DESC LIMIT 25",(query,query,project,project)).fetchall()
 result=[];seen={}
 for row in rows:
  if seen.get(row[0],0)>=2:continue
  seen[row[0]]=seen.get(row[0],0)+1;item=result_meta(row[:6]);item.update({'heading':row[6],'excerpt':row[7],'score':float(row[8])});result.append(item)
  if len(result)>=max(1,min(10,int(limit))):break
 return result
def read_history(path):
 archive_path(path)
 with _db() as c:row=c.execute('SELECT path,original_path,title,revision,archived_at,sha256,content FROM history_documents WHERE path=%s',(path,)).fetchone()
 if not row:raise HTTPException(404,'Historical source not found')
 item=result_meta(row[:6]);item['content']=row[6];return item
def status_history():
 with _db() as c:
  n=c.execute('SELECT count(*) FROM history_documents').fetchone()[0];m=c.execute('SELECT count(*) FROM history_chunks').fetchone()[0]
 return {'scope':'historical','documents':n,'chunks':m,'included_in_default_search':False}
def history_link(source,original,href,documents):
 parsed=urlsplit(href)
 if parsed.scheme or parsed.netloc or not parsed.path.endswith('.md'):return href
 target=posixpath.normpath(posixpath.join(posixpath.dirname(original),unquote(parsed.path)))
 prefix='/'.join(source.split('/')[:2])+'/'
 match=next((d['path'] for d in documents if d['original_path']==target and d['path'].startswith(prefix)),None)
 fragment=('#'+parsed.fragment) if parsed.fragment else ''
 if match:return '/history/'+quote(match.removesuffix('.md').lower())+fragment
 try:document_path(target)
 except ValueError:return '#referencia-privada-no-publicada'
 return '/'+quote(target.removesuffix('.md').lower())+fragment
@router.get('/history/search')
def http_search(request:Request,q:str,project:str|None=None,limit:int=6):_auth(request);return {'scope':'historical','results':search_history(q,limit,project)}
@router.get('/history/source')
def http_source(request:Request,path:str):_auth(request);return read_history(path)
@router.get('/history/status')
def http_status(request:Request):_auth(request);return status_history()
@router.post('/admin/history/publish')
async def publish_history(request:Request):
 _auth(request,True);raw=await request.body()
 if len(raw)>20_000_000:raise HTTPException(413,'Historical publication too large')
 data=json.loads(raw);docs=data.get('documents',[])
 if data.get('scope')!='historical' or not isinstance(docs,list) or not 1<=len(docs)<=5000:raise HTTPException(400,'Explicit historical publication required')
 incoming=set()
 for d in docs:
  path=archive_path(d.get('path'))
  try:original=document_path(d.get('original_path'))
  except ValueError as e:raise HTTPException(400,str(e)) from None
  if original.split('/')[0]!=path.split('/')[0] or original.rsplit('/',1)[1]!=path.rsplit('/',1)[1] or path in incoming:raise HTTPException(400,'Invalid historical provenance')
  content=d.get('content')
  if not isinstance(content,str) or len(content.encode())>1_000_000 or findings(content):raise HTTPException(400,'Unsafe historical document')
  if hashlib.sha256(content.encode()).hexdigest()!=d.get('source_sha256'):raise HTTPException(400,'Historical source hash mismatch')
  try:datetime.datetime.fromisoformat(d['archived_at'].replace('Z','+00:00'))
  except (ValueError,TypeError,KeyError):raise HTTPException(400,'Invalid archive timestamp') from None
  incoming.add(path)
 if not LOCK.acquire(False):raise HTTPException(409,'Historical publication in progress')
 try:
  revision=str(data.get('revision','archive'))[:160];changed=0
  with _db() as c:
   for d in docs:
    old=c.execute('SELECT sha256 FROM history_documents WHERE path=%s',(d['path'],)).fetchone()
    if old:
     if old[0]!=d['source_sha256']:raise HTTPException(409,'Immutable historical snapshot differs')
     continue
    title=next((x[2:].strip() for x in d['content'].splitlines() if x.startswith('# ')),d['path'])
    c.execute('INSERT INTO history_documents(path,original_path,title,content,sha256,revision,archived_at) VALUES(%s,%s,%s,%s,%s,%s,%s)',(d['path'],d['original_path'],title,d['content'],d['source_sha256'],revision,d['archived_at']))
    for i,(heading,body) in enumerate(_chunks(d['content'])):c.execute("INSERT INTO history_chunks(path,position,heading,content,search) VALUES(%s,%s,%s,%s,to_tsvector('spanish',%s))",(d['path'],i,heading,body,d['original_path']+' '+heading+' '+body))
    changed+=1
  # Cumulative append-only archive: a temporary omission never deletes a prior snapshot.
  with _db() as c:rows=c.execute('SELECT path,original_path,content,sha256,archived_at FROM history_documents ORDER BY path').fetchall()
  publication={'scope':'historical','revision':revision,'documents':[{'path':r[0],'original_path':r[1],'content':r[2],'source_sha256':r[3],'archived_at':r[4].isoformat()} for r in rows]}
  temporary=ROOT/'history-publication.tmp';temporary.write_text(json.dumps(publication,ensure_ascii=False),encoding='utf-8');temporary.replace(ROOT/'history-publication.json')
  return {'scope':'historical','changed':changed,**status_history()}
 finally:LOCK.release()
