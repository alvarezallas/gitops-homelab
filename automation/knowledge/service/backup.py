"""Encrypted application backup; key is mounted privately, never stored with ciphertext."""
import os,pathlib,subprocess,json,tarfile,io,hashlib,datetime,base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
root=pathlib.Path('/backups');root.mkdir(exist_ok=True)
key=base64.b64decode(os.environ['BACKUP_KEY']);stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
manifest={'at':stamp,'files':{},'databases':[]};archive=io.BytesIO()
with tarfile.open(fileobj=archive,mode='w:gz') as tar:
 for name,var in [('knowledge','KNOWLEDGE_DATABASE_URL'),('wikijs','WIKI_DATABASE_URL'),('knowledge_webui','WEBUI_DATABASE_URL')]:
  p=subprocess.run(['pg_dump','--format=custom','--no-owner','--no-acl','--dbname='+os.environ[var]],capture_output=True,timeout=300)
  if p.returncode:raise RuntimeError('Database backup failed: '+name)
  data=p.stdout;entry=tarfile.TarInfo(name+'.dump');entry.size=len(data);tar.addfile(entry,io.BytesIO(data));manifest['files'][entry.name]=hashlib.sha256(data).hexdigest();manifest['databases'].append(name)
 for source,name in [(pathlib.Path('/data/sources'),'sources'),(pathlib.Path('/data/history'),'history'),(pathlib.Path('/data/wiki-map.json'),'wiki-map.json'),(pathlib.Path('/private-export'),'private-export'),(pathlib.Path('/attachments'),'attachments'),(pathlib.Path('/webui-data'),'webui-data')]:
  if source.exists():tar.add(source,arcname=name)
 meta=json.dumps(manifest,indent=2).encode();entry=tarfile.TarInfo('manifest.json');entry.size=len(meta);tar.addfile(entry,io.BytesIO(meta))
plain=archive.getvalue();nonce=os.urandom(12);encrypted=b'BFKB1'+nonce+AESGCM(key).encrypt(nonce,plain,b'BearsFamily-Knowledge-v1')
target=root/('knowledge-'+stamp+'.kbk');target.write_bytes(encrypted)
decoded=AESGCM(key).decrypt(encrypted[5:17],encrypted[17:],b'BearsFamily-Knowledge-v1');assert decoded==plain
with tarfile.open(fileobj=io.BytesIO(decoded)) as tar:
 for name,digest in manifest['files'].items():
  data=tar.extractfile(name).read();assert hashlib.sha256(data).hexdigest()==digest
  p=subprocess.run(['pg_restore','--list'],input=data,capture_output=True,timeout=60);assert p.returncode==0
print(json.dumps({'file':target.name,'bytes':len(encrypted),'sha256':hashlib.sha256(encrypted).hexdigest(),'databases':manifest['databases'],'encryption_roundtrip_verified':True,'dump_archives_readable':True}))
