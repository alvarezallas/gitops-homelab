import subprocess,json,pathlib,shutil,urllib.request
K=['kubectl','--kubeconfig=/etc/kubernetes/admin.conf']
def run(a):
 p=subprocess.run(a,text=True,capture_output=True,timeout=45)
 return p.stdout if p.returncode==0 else p.stderr[-500:]
print('TOOLS',json.dumps({x:shutil.which(x) for x in ['helm','openssl','gpg','curl','ctr','nft']}))
print('NODES',run(K+['get','nodes','-o','wide']))
print('PODS_REQUESTS',run(K+['describe','node','rycen5']).split('Allocated resources:')[-1][:1400])
print('PG',run(K+['exec','-n','databases','homelab-postgres-1','-c','postgres','--','psql','-X','-At','-d','postgres','-c',"BEGIN READ ONLY;SHOW server_version;SHOW max_connections;SELECT count(*) FROM pg_stat_activity;COMMIT;"]))
print('PORTS',run(K+['get','services','-A','-o','custom-columns=NS:.metadata.namespace,NAME:.metadata.name,NODEPORT:.spec.ports[*].nodePort']))
print('GIT',run(['runuser','-u','alvarense','--','git','-C','/home/alvarense/gitops-homelab','status','--porcelain']))
print('APPROOT',run(['ls','/home/alvarense/gitops-homelab/apps']))
print('NGINX',run(['readlink','-f','/etc/nginx/conf.d/homelab.conf']))
print('DNSFILES',run(['ls','/etc/dnsmasq.d']))
for repo in ['Infisical/infisical','Infisical/infisical-operator']:
 try:
  req=urllib.request.Request('https://api.github.com/repos/'+repo+'/releases/latest',headers={'User-Agent':'Bearsfamily-install'})
  with urllib.request.urlopen(req,timeout=20) as r:d=json.load(r)
  print('RELEASE',repo,json.dumps({k:d.get(k) for k in ['tag_name','published_at','prerelease']}))
 except Exception as e:print('RELEASE_ERROR',repo,str(e)[:100])
print('POLICY',run(K+['get','daemonsets','-A','-o','custom-columns=NS:.metadata.namespace,NAME:.metadata.name']))
