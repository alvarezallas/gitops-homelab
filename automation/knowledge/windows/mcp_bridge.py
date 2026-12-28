"""Local stdio MCP transport. Only the read capability is decrypted, never logged."""
import sys,json,pathlib,ctypes,ctypes.wintypes,urllib.request,urllib.error,concurrent.futures,threading
PRIVATE=pathlib.Path('C:/Users/aalva/Documents/Codex/ia-workspace-runtime/knowledge-stack/private')
URL='https://kb-api.bearsfamily.es/mcp'
ALLOWED={'knowledge_projects','knowledge_search','knowledge_read','knowledge_history_search','knowledge_history_read'}
class BLOB(ctypes.Structure):_fields_=[('size',ctypes.wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
def read_token():
 raw=(PRIVATE/'mcp-read.dpapi').read_bytes();buffer=ctypes.create_string_buffer(raw);src=BLOB(len(raw),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));dst=BLOB()
 if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):raise RuntimeError('Private read credential unavailable')
 try:return json.loads(ctypes.string_at(dst.data,dst.size))['read_token']
 finally:ctypes.windll.kernel32.LocalFree(dst.data)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
def forward(message,token):
 method=message.get('method');ident=message.get('id');params=message.get('params',{})
 if ident is None:return None
 def error(code,text):return {'jsonrpc':'2.0','id':ident,'error':{'code':code,'message':text}}
 if method not in {'initialize','ping','tools/list','tools/call'}:return error(-32601,'Read-only MCP method not available')
 if method=='tools/call' and params.get('name') not in ALLOWED:return error(-32602,'Only current/history knowledge readonly tools are allowed')
 if method=='tools/call' and params.get('name') in {'knowledge_search','knowledge_history_search'}:
  query=params.get('arguments',{}).get('query')
  if not isinstance(query,str) or not 2<=len(query)<=500:return error(-32602,'Query must contain 2–500 characters')
 request=urllib.request.Request(URL,json.dumps(message).encode('utf-8'),{'Authorization':'Bearer '+token,'Content-Type':'application/json','Accept':'application/json, text/event-stream'})
 try:
  with urllib.request.build_opener(NoRedirect).open(request,timeout=90) as response:
   body=response.read(4_000_001)
  if len(body)>4_000_000:return error(-32000,'Knowledge response too large')
  result=json.loads(body)
  if method=='tools/list' and 'result' in result:
   result['result']['tools']=[t for t in result['result'].get('tools',[]) if t['name'] in ALLOWED]
  return result
 except urllib.error.HTTPError as e:return error(-32000,'Knowledge service HTTP '+str(e.code))
 except Exception:return error(-32000,'Private knowledge service unavailable; connect to LAN or VPN')
def main():
 sys.stdin.reconfigure(encoding='utf-8');sys.stdout.reconfigure(encoding='utf-8',newline='\n');token=read_token();lock=threading.Lock()
 def handle(message):
  result=forward(message,token)
  if result is not None:
   with lock:sys.stdout.write(json.dumps(result,ensure_ascii=False)+'\n');sys.stdout.flush()
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for line in sys.stdin:
   if len(line)>1_000_000:continue
   try:message=json.loads(line)
   except ValueError:continue
   if isinstance(message,dict):pool.submit(handle,message)
if __name__=='__main__':
 try:main()
 except Exception:
  print('Knowledge MCP could not start: private read credential or configuration unavailable',file=sys.stderr);sys.exit(1)
