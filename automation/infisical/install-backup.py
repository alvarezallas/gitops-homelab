import pathlib,subprocess,shutil
private=pathlib.Path('/var/lib/homelab-apps/infisical/private');mount=pathlib.Path('/mnt/infisical-backups')
def run(a):
 p=subprocess.run(a,text=True,capture_output=True,timeout=60)
 if p.returncode:raise RuntimeError(a[0]+': '+p.stderr[-450:])
 return p.stdout
mount.mkdir(exist_ok=True);mount.chmod(0o700)
fstab=pathlib.Path('/etc/fstab');line='10.19.19.164:/mnt/d08tb/infisical-backups /mnt/infisical-backups nfs4 rw,vers=4.2,nodev,nosuid,noexec,nofail,x-systemd.automount,x-systemd.idle-timeout=60,x-systemd.mount-timeout=30 0 0'
text=fstab.read_text()
if '/mnt/infisical-backups ' not in text:
 shutil.copyfile(fstab,private/'fstab-before');(private/'fstab-before').chmod(0o600);fstab.write_text(text.rstrip()+'\n'+line+'\n')
run(['systemctl','daemon-reload']);run(['mount',str(mount)])
assert run(['findmnt','-n','-o','SOURCE','--target',str(mount)]).strip()=='10.19.19.164:/mnt/d08tb/infisical-backups'
stage=pathlib.Path('/home/alvarense/.cache/infisical-install')
target=pathlib.Path('/usr/local/sbin/homelab-infisical-backup');shutil.copyfile(stage/'backup.py',target);target.chmod(0o700)
service='''[Unit]
Description=BearsFamily Infisical encrypted backup
Wants=network-online.target
After=network-online.target
RequiresMountsFor=/mnt/infisical-backups
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/homelab-infisical-backup
TimeoutStartSec=600
UMask=0077
PrivateTmp=true
'''
timer='''[Unit]
Description=BearsFamily daily Infisical encrypted backup
[Timer]
OnCalendar=*-*-* 04:07:00 Europe/Madrid
Persistent=true
RandomizedDelaySec=0
[Install]
WantedBy=timers.target
'''
pathlib.Path('/etc/systemd/system/homelab-infisical-backup.service').write_text(service)
pathlib.Path('/etc/systemd/system/homelab-infisical-backup.timer').write_text(timer)
run(['systemctl','daemon-reload']);run(['systemctl','enable','--now','homelab-infisical-backup.timer'])
print('Independent encrypted backup installed: daily 04:07 Europe/Madrid; no automatic retention deletion')
