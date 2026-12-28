import pathlib,shutil,subprocess
stage=pathlib.Path('/home/alvarense/.cache/infisical-install');lib=pathlib.Path('/usr/local/lib/homelab-infisical');lib.mkdir(exist_ok=True);lib.chmod(0o700)
for name in ['api-client.py','credential-maintenance.py']:
 target=lib/name;shutil.copyfile(stage/name,target);target.chmod(0o700)
pathlib.Path('/etc/systemd/system/homelab-infisical-credentials.service').write_text('''[Unit]
Description=BearsFamily scoped Infisical credential maintenance
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/lib/homelab-infisical/credential-maintenance.py
TimeoutStartSec=180
UMask=0077
PrivateTmp=true
''')
pathlib.Path('/etc/systemd/system/homelab-infisical-credentials.timer').write_text('''[Unit]
Description=BearsFamily daily scoped Infisical credential renewal check
[Timer]
OnCalendar=*-*-* 05:07:00 Europe/Madrid
Persistent=true
[Install]
WantedBy=timers.target
''')
subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now','homelab-infisical-credentials.timer'],check=True,capture_output=True)
subprocess.run(['python3',str(lib/'credential-maintenance.py'),'--verify-rotation'],check=True)
print('Scoped self-renewal and reader credential rotation verified; daily check installed')
