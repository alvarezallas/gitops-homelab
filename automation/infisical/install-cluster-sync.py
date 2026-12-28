import pathlib,json,subprocess,shutil,os,datetime
p=pathlib.Path('/var/lib/homelab-apps/infisical/private');stage=pathlib.Path('/home/alvarense/.cache/infisical-install');lib=pathlib.Path('/usr/local/lib/homelab-infisical')
runtime=pathlib.Path('/run/homelab-infisical-sync');runtime.mkdir(exist_ok=True,mode=0o700)
dest=lib/'cluster-sync.py';shutil.copyfile(stage/'cluster-sync.py',dest);dest.chmod(0o700)
state=p/'cluster-sync-state.json'
if not state.exists():
 result=subprocess.run(['gpg','--batch','--pinentry-mode','loopback','--passphrase-file',str(p/'backup-passphrase'),'--decrypt',str(p/'cluster-import-snapshot.json.gpg')],capture_output=True,timeout=60);assert result.returncode==0
 snap=json.loads(result.stdout);records={s['metadata']['namespace']+'/'+s['metadata']['name']:{'uid':s['metadata']['uid'],'base':s.get('data',{})} for s in snap['items']}
 fd=os.open(state,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as f:json.dump({'records':records,'reloads':{},'pending':{}},f)
pathlib.Path('/etc/systemd/system/homelab-infisical-sync.service').write_text('''[Unit]
Description=BearsFamily guarded Kubernetes and Infisical synchronization
Wants=network-online.target
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/lib/homelab-infisical/cluster-sync.py
TimeoutStartSec=300
UMask=0077
RuntimeDirectory=homelab-infisical-sync
RuntimeDirectoryMode=0700
RuntimeDirectoryPreserve=yes
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/homelab-apps/infisical/private /run/homelab-infisical-sync
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
''')
pathlib.Path('/etc/systemd/system/homelab-infisical-sync.timer').write_text('''[Unit]
Description=BearsFamily per-minute private Secret synchronization
[Timer]
OnBootSec=90s
OnUnitInactiveSec=60s
AccuracySec=5s
Unit=homelab-infisical-sync.service
[Install]
WantedBy=timers.target
''')
subprocess.run(['systemctl','daemon-reload'],check=True,capture_output=True)
subprocess.run(['systemctl','start','--no-block','homelab-infisical-sync.service'],check=True,capture_output=True)
print('Guarded synchronization installed; first run started; recurring timer not yet enabled')
