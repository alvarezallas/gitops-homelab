"""Windows publisher: reads selected Markdown and stages a private snapshot. Never edits the source."""
import pathlib,json,hashlib,urllib.request,ctypes,ctypes.wintypes,re,sys,datetime
from corpus_policy import collect,collect_history
PRIVATE=pathlib.Path('C:/Users/aalva/Documents/Codex/ia-workspace-runtime/knowledge-stack/private')
class BLOB(ctypes.Structure):_fields_=[('size',ctypes.wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
def dpapi(data,protect=False):
 buffer=ctypes.create_string_buffer(data);src=BLOB(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));dst=BLOB()
 fn=ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
 args=(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst))
 if not fn(*args):raise ctypes.WinError()
 try:return ctypes.string_at(dst.data,dst.size)
 finally:ctypes.windll.kernel32.LocalFree(dst.data)
def retain_unreadable(docs,excluded,previous):
 pending={item['path'] for item in excluded if item['reason']=='project_pending'}
 if not pending:return docs
 if not previous.exists():raise RuntimeError('No verified snapshot for unreadable project')
 cache=json.loads(dpapi(previous.read_bytes()))
 docs.extend(d for d in cache if d['path'].split('/')[0] in pending)
 return sorted(docs,key=lambda d:(0 if d['path'].rsplit('/',1)[-1].lower()=='readme.md' else 1,d['path']))

def save_verified(docs,previous):
 tmp=previous.with_suffix('.tmp')
 tmp.write_bytes(dpapi(json.dumps(docs,ensure_ascii=False).encode(),True))
 tmp.replace(previous)

def main():
 cfg=json.loads(dpapi((PRIVATE/'access.dpapi').read_bytes()))
 if '--show-access' in sys.argv:
  print('Wiki: https://wiki.bearsfamily.es\nChat: https://conocimiento.bearsfamily.es\nUsuario:',cfg['admin_email'],'\nContraseña inicial:',cfg['admin_password']);return
 if '--show-mcp' in sys.argv:
  print(json.dumps({'mcpServers':{'bearsfamily-knowledge':{'url':'https://kb-api.bearsfamily.es/mcp','headers':{'Authorization':'Bearer '+cfg['read_token']}}}},indent=2));return
 history_docs,history_excluded=collect_history('D:/ia-workspace/knowledge-history')
 history_revision=None

 history_error=None
 try:
  if history_docs and '--audit' not in sys.argv:
   history_revision=hashlib.sha256(json.dumps(history_docs,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
   history_state=PRIVATE/'history-publisher-state.json'
   if not history_state.exists() or json.loads(history_state.read_text()).get('revision')!=history_revision or '--force' in sys.argv:
    history_payload={'scope':'historical','revision':'archive:'+history_revision,'documents':history_docs}
    req=urllib.request.Request('https://kb-api.bearsfamily.es/admin/history/publish',json.dumps(history_payload,ensure_ascii=False).encode(),{'Authorization':'Bearer '+cfg['ingest_token'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=120) as response:history_result=json.load(response)
    history_state.write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'revision':history_revision,'result':history_result}),encoding='utf-8')
    print('Historical sources indexed separately:',len(history_docs))
 except Exception as exc:
  history_revision=None
  history_error=type(exc).__name__
  print('Archive upload pending, continuing current publication:',history_error)
 def sync_history_wiki():
  if not history_revision:return
  state=PRIVATE/'history-wiki-state.json'
  if state.exists() and json.loads(state.read_text()).get('revision')==history_revision and '--force' not in sys.argv:return
  try:
   req=urllib.request.Request('https://kb-api.bearsfamily.es/admin/wiki-sync?scope=historical',b'{}',{'Authorization':'Bearer '+cfg['ingest_token'],'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=900) as response:result=json.load(response)
   if result.get('conflicts'):raise RuntimeError('Historical wiki publication conflict')
   state.write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'revision':history_revision,'result':result}),encoding='utf-8')
   print('Historical wiki synchronized separately')
  except Exception as error:
   (PRIVATE/'history-wiki-error.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'error_type':type(error).__name__}),encoding='utf-8')
   print('Historical wiki update pending; current publication preserved; retry on next run')
 docs,excluded=collect('D:/ia-workspace/knowledge')
 previous=PRIVATE/'last-staged-current.dpapi'
 docs=retain_unreadable(docs,excluded,previous)
 report={'history_error':history_error,'history_excluded':history_excluded,'documents':len(docs),'projects':sorted({d['path'].split('/')[0] for d in docs}),'excluded':excluded,'sessions_included':False,'history_documents_separate':len(history_docs),'history_in_current':False}
 (PRIVATE/'publication-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if '--audit' in sys.argv:print(json.dumps(report,ensure_ascii=False));return
 revision=hashlib.sha256(json.dumps(docs,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
 state=PRIVATE/'publisher-state.json'
 if state.exists() and json.loads(state.read_text()).get('revision')==revision and '--force' not in sys.argv:
  if not previous.exists():save_verified(docs,previous)
  sync_history_wiki();print('No document changes');return
 payload={'revision':'working-tree:'+revision,'documents':docs}
 request=urllib.request.Request('https://kb-api.bearsfamily.es/admin/publish',json.dumps(payload,ensure_ascii=False).encode(),{'Authorization':'Bearer '+cfg['ingest_token'],'Content-Type':'application/json'})
 with urllib.request.urlopen(request,timeout=60) as response:result=json.load(response)
 state.write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'revision':revision,'result':result}))
 save_verified(docs,previous)
 print('Staged',len(docs),'documents',revision[:12])
 sync_history_wiki()
if __name__=='__main__':
 try:main()
 except Exception as error:
  if '--show-access' not in sys.argv and '--show-mcp' not in sys.argv:
   (PRIVATE/'publisher-error.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'error_type':type(error).__name__}))
  raise
