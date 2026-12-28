import pathlib,ssl,json,urllib.request,urllib.error
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');tls=private/'tls'
ctx=ssl.create_default_context(cafile=str(tls/'ca.crt'));ctx.load_cert_chain(str(tls/'nginx-client.crt'),str(tls/'nginx-client.key'))
bootstrap=json.loads((private/'api-bootstrap.json').read_text())
def api(path,body=None,method=None,token=None):
 headers={'Host':'infisical.bearsfamily.es','Content-Type':'application/json'}
 if token is not False:headers['Authorization']='Bearer '+(token or bootstrap['identity']['credentials']['token'])
 req=urllib.request.Request('https://127.0.0.1:31013'+path,json.dumps(body).encode() if body is not None else None,headers,method=method)
 try:
  with urllib.request.urlopen(req,context=ctx,timeout=60) as r:
   raw=r.read();return json.loads(raw) if raw else {}
 except urllib.error.HTTPError as e:
  text=e.read().decode(errors='replace')
  try:
   d=json.loads(text);message=str(d.get('message',d.get('error','')))
  except Exception:message=''
  cfg=json.loads((private/'bootstrap.json').read_text())
  for v in cfg.values():
   if isinstance(v,str) and len(v)>12:message=message.replace(v,'[redacted]')
  raise RuntimeError('API '+path+' HTTP '+str(e.code)+': '+message[:400]) from None
