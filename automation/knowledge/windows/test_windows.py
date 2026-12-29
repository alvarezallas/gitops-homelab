from pathlib import Path
import tempfile,hashlib,importlib.util
import publisher as p
from corpus_policy import collect,collect_history
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 for project in ['bad','ok']:
  (root/project).mkdir()
  (root/project/'README.md').write_text('old')
 cache=root/'private.dpapi'
 p.save_verified(collect(root)[0],cache)
 (root/'bad'/'README.md').write_bytes(b'\xff')
 (root/'ok'/'README.md').write_text('new')
 docs,excluded=collect(root)
 assert len(excluded)==1 and excluded[0]['reason']=='project_pending'
 assert {d['path']:d['content'] for d in p.retain_unreadable(docs,excluded,cache)}=={'bad/README.md':'old','ok/README.md':'new'}
 (root/'bad'/'README.md').write_text('fixed')
 (root/'ok'/'private.md').write_text('visibility: private')
 docs,excluded=collect(root)
 assert len(docs)==2 and docs[0]['content']=='fixed'
 (root/'bad'/'manifest.json').write_text('{')
 assert collect_history(root)[1][0]['reason']=='manifest_pending'
print('OK: invalid UTF8, last staged version, healthy update, recovery, privacy, invalid manifest')
src=p.PRIVATE.parent/'corpus_policy.py'
spec=importlib.util.spec_from_file_location('reference',src)
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
for func,path in [(collect,'knowledge'),(collect_history,'knowledge-history')]:
 docs,excluded=func('D:/ia-workspace/'+path)
 assert (docs,excluded)==getattr(old,func.__name__)('D:/ia-workspace/'+path)
 print(path,len(docs),'verified')
