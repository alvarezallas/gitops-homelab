#!/usr/bin/python3
"""Private, fixed-field operational metrics. Never serves files or secret values."""
import http.server,ssl,urllib.request,pathlib,json,datetime,subprocess,ipaddress,time
private=pathlib.Path('/var/lib/homelab-apps/infisical/private')
def load(name):
 try:return json.loads((private/name).read_text())
 except Exception:return {}
def epoch(value):
 try:return datetime.datetime.fromisoformat(value.replace('Z','+00:00')).timestamp()
 except Exception:return 0
def collect():
 values={};start=time.monotonic()
 try:
  ctx=ssl.create_default_context(cafile=str(private/'tls/ca.crt'));ctx.load_cert_chain(str(private/'tls/nginx-client.crt'),str(private/'tls/nginx-client.key'))
  with urllib.request.urlopen('https://127.0.0.1:31013/api/status',context=ctx,timeout=3) as r:values['infisical_instance_up']=int(r.status==200)
 except Exception:values['infisical_instance_up']=0
 values['infisical_health_probe_seconds']=time.monotonic()-start
 backup=load('backup-last.json');values['infisical_backup_last_success_timestamp_seconds']=epoch(backup.get('finished_at','')) if backup.get('decrypt_verified') and backup.get('copy_verified') else 0
 renewal=load('credential-maintenance-last.json');values['infisical_credentials_last_success_timestamp_seconds']=epoch(renewal.get('checked_at',''))
 restore=load('restore-proof.json');values['infisical_restore_verified']=int(restore.get('status')=='complete' and restore.get('decryption_verified',False));values['infisical_restore_verification_timestamp_seconds']=epoch(restore.get('updated_at',''))
 sync=load('cluster-sync-last.json');values['infisical_cluster_sync_healthy']=int(sync.get('healthy',False));values['infisical_cluster_sync_last_check_timestamp_seconds']=epoch(sync.get('completed_at',sync.get('checked_at','')))
 for key in ['resources','write_enabled_resources','write_enabled_keys','conflicts','blocked_edits','errors','pending_reloads']:
  values['infisical_cluster_sync_'+key]=sync.get(key,0)
 certs=[]
 for name in ['server','redis','nginx-client','operator-client']:
  try:
   text=subprocess.check_output(['openssl','x509','-enddate','-noout','-in',str(private/'tls'/(name+'.crt'))],text=True,timeout=3).strip().split('=',1)[1]
   certs.append(datetime.datetime.strptime(text,'%b %d %H:%M:%S %Y %Z').replace(tzinfo=datetime.timezone.utc).timestamp())
  except Exception:certs.append(0)
 values['infisical_internal_tls_min_expiry_timestamp_seconds']=min(certs)
 return ''.join('# TYPE '+k+' gauge\n'+k+' '+str(v)+'\n' for k,v in values.items()).encode()
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  address=ipaddress.ip_address(self.client_address[0]);allowed=any(address in ipaddress.ip_network(n) for n in ['127.0.0.0/8','10.244.0.0/16','10.19.19.163/32'])
  if not allowed:self.send_error(403);return
  if self.path!='/metrics':self.send_error(404);return
  data=collect();self.send_response(200);self.send_header('Content-Type','text/plain; version=0.0.4');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
http.server.ThreadingHTTPServer(('10.19.19.163',9414),Handler).serve_forever()
