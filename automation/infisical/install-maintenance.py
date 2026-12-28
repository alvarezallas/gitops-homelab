import pathlib,subprocess,shutil
stage=pathlib.Path('/home/alvarense/.cache/infisical-install')
target=pathlib.Path('/usr/local/sbin/homelab-infisical-tls');shutil.copyfile(stage/'renew-internal-tls.py',target);target.chmod(0o700)
pathlib.Path('/etc/systemd/system/homelab-infisical-tls.service').write_text('''[Unit]
Description=BearsFamily Infisical dedicated internal TLS renewal
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/homelab-infisical-tls
TimeoutStartSec=900
UMask=0077
PrivateTmp=true
''')
pathlib.Path('/etc/systemd/system/homelab-infisical-tls.timer').write_text('''[Unit]
Description=BearsFamily Infisical internal TLS expiry check
[Timer]
OnCalendar=*-*-* 10:47:00 Europe/Madrid
Persistent=true
[Install]
WantedBy=timers.target
''')
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','enable','--now','homelab-infisical-tls.timer'],check=True,capture_output=True)
subprocess.run(['python3',str(target)],check=True)
print('Internal TLS maintenance installed; existing public wildcard renewal untouched')
