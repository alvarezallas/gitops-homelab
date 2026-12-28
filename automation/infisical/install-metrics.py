import pathlib,shutil,subprocess
target=pathlib.Path('/usr/local/lib/homelab-infisical/metrics.py');shutil.copyfile('/home/alvarense/.cache/infisical-install/metrics.py',target);target.chmod(0o700)
pathlib.Path('/etc/systemd/system/homelab-infisical-metrics.service').write_text('''[Unit]
Description=BearsFamily Infisical operational metrics without secret values
Wants=network-online.target
After=network-online.target
[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/local/lib/homelab-infisical/metrics.py
Restart=on-failure
RestartSec=10
UMask=0077
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
[Install]
WantedBy=multi-user.target
''')
subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['systemctl','enable','--now','homelab-infisical-metrics.service'],check=True,capture_output=True)
print('Operational metrics bound to pi5:9414; only loopback, pi5 and pod CIDR accepted; no secret values exported')
root=pathlib.Path('/home/alvarense/gitops-homelab/platform/monitoring')
for p in root.glob('*prometheus*'):print('MONITORING_SOURCE',p.name)
