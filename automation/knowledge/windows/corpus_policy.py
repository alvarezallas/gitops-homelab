"""Conservative publication policy. Never edits the authoritative source."""
import os,re,hashlib
from pathlib import Path
SKIP_DIRS={'.git','.codex','.claude','.github','.obsidian','sesiones','private','privado','privados','secrets','secretos','credentials','credenciales','transcripts','transcripciones','logs','runtime','node_modules','__pycache__','history','historico','histórico','archive','archives','knowledge-history'}
SKIP_NAME=re.compile(r'(?i)(?:^|[._-])(?:secret|secrets|credentials|passwords|transcript|transcripcion|transcripción)(?:[._-]|$)')
PATTERNS={
 'private_key':re.compile(r'-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----'),
 'provider_token':re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|hf_[A-Za-z0-9]{24,}|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}|xox[baprs]-[A-Za-z0-9-]{20,}|AKIA[A-Z0-9]{16})\b'),
 'jwt':re.compile(r'\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{16,}\b'),
 'credential_assignment':re.compile(r'''(?im)(?:["']?(?:password|passwd|contrase[ñn]a|api[_ -]?key|api[_-]?secret|access[_-]?token|refresh[_-]?token|client[_-]?secret|dondns[_ -]?key|authorization|cookie)["']?\s*[:=]\s*["']?)([^\s"'<>`]{8,})'''),
 'basic_url':re.compile(r'(?i)\b(?:postgres(?:ql)?|mysql|https?|ftp|smb)://[^\s/:<>]+:([^\s/@<>]+)@'),
 'bearer':re.compile(r'(?i)\bBearer\s+([A-Za-z0-9_.-]{24,})'),
}
PLACEHOLDER=re.compile(r'(?i)(?:redact|placeholder|example|ejemplo|your[_-]|replace|changeme|contrase[nñ]a|password|token_|\$\{|\.\.\.|_{3,}|x{6,}|test-secret|test-token|not-a-real)')
def findings(text):
 result=[]
 for kind,pattern in PATTERNS.items():
  for match in pattern.finditer(text):
   value=match.group(1) if match.lastindex else match.group()
   if kind!='private_key' and PLACEHOLDER.search(value):continue
   result.append({'kind':kind,'line':text.count('\n',0,match.start())+1})
 return result
def safe_path(root,path):
 return not path.is_symlink() and not path.is_junction() and path.resolve().is_relative_to(root.resolve())
def collect(root):
 root=Path(root);documents=[];excluded=[]
 projects=sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith('.') and p.name.lower() not in SKIP_DIRS and safe_path(root,p))
 def walk_error(exc):raise exc
 for project in projects:
  start=len(documents)
  try:
   for directory,dirs,files in os.walk(project,followlinks=False,onerror=walk_error):
    folder=Path(directory);dirs[:]=sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith('.') and safe_path(root,folder/d))
    for name in sorted(files):
     path=folder/name
     if path.suffix.lower()!='.md':continue
     rel=path.relative_to(root).as_posix()
     if SKIP_NAME.search(name) or not safe_path(root,path):excluded.append({'path':rel,'reason':'excluded_name_or_link'});continue
     if len(rel)>512 or len(path.relative_to(root).parts)>8 or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*/(?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*\.md',rel):
      raise ValueError('Invalid document path')
     text=path.read_text(encoding='utf-8-sig')
     if re.search(r'(?im)^\s*(?:visibility:\s*(?:private|secret)|publish:\s*false|confidential:\s*true|knowledge_scope:\s*(?:history|historical))\s*$',text[:2000]):excluded.append({'path':rel,'reason':'private_marker'});continue
     if len(text.encode())>1_000_000:excluded.append({'path':rel,'reason':'oversized'});continue
     flags=findings(text)
     if flags:excluded.append({'path':rel,'reason':'potential_secret','findings':flags});continue
     documents.append({'path':rel,'content':text})
  except (OSError,ValueError) as exc:
   del documents[start:]
   excluded.append({'path':project.name,'reason':'project_pending','error':type(exc).__name__})
 # Project inventory only: no session catalogue, transcripts or session context.
 for name in ['README.md','inventario.md']:
  p=root/name
  if p.exists():
   text=p.read_text(encoding='utf-8-sig')
   if name=='inventario.md':text=text.split('## Sesiones',1)[0].split('<!-- sesiones:inicio -->',1)[0].rstrip()+'\n'
   flags=findings(text)
   if flags:excluded.append({'path':name,'reason':'potential_secret','findings':flags})
   else:documents.append({'path':'knowledge/'+name,'content':text})
 return sorted(documents,key=lambda x:(0 if x['path'].rsplit('/',1)[-1].lower()=='readme.md' else 1,x['path'])),excluded
if __name__=='__main__':
 import json,collections
 docs,excluded=collect('D:/ia-workspace/knowledge')
 report={'documents':len(docs),'bytes':sum(len(d['content'].encode()) for d in docs),'projects':dict(collections.Counter(d['path'].split('/')[0] for d in docs)),'excluded':excluded,'sessions_included':False}
 Path(__file__).with_name('corpus-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(report,ensure_ascii=False,indent=2))



def collect_history(root):
 import json,datetime
 root=Path(root);documents=[];excluded=[];seen=set()
 if not root.exists():return documents,excluded
 pattern=re.compile(r'^[a-z0-9][a-z0-9_-]*/\d{8}T\d{6}Z/(?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*\.md$')
 for directory,dirs,files in os.walk(root,followlinks=False):
  folder=Path(directory);dirs[:]=sorted(d for d in dirs if not d.startswith('.') and d.lower() not in SKIP_DIRS and safe_path(root,folder/d))
  if 'manifest.json' not in files:continue
  manifest_path=folder/'manifest.json'
  if not safe_path(root,manifest_path):continue
  start=len(documents)
  try:
   manifest=json.loads(manifest_path.read_text(encoding='utf-8-sig'))
   stamp=manifest['snapshot_utc'];archived=datetime.datetime.strptime(stamp,'%Y%m%dT%H%M%SZ').replace(tzinfo=datetime.timezone.utc).isoformat()
   for item in manifest['documents']:
    rel=item['archive_path'];original=item['original_path']
    if not pattern.fullmatch(rel) or rel in seen or len(rel.split('/'))>8:raise ValueError('Invalid historical manifest path')
    if any(x.lower() in SKIP_DIRS for x in rel.split('/')) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*/[A-Za-z0-9][A-Za-z0-9._/-]*\.md',original) or any(x in original.split('/') for x in ['..','.','private','sesiones']):raise ValueError('Private historical source excluded')
    path=root/rel
    if not safe_path(root,path) or path.parent!=folder:raise ValueError('Historical path is outside its manifest folder')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=item['sha256']:raise ValueError('Historical snapshot was modified')
    text=raw.decode('utf-8');flags=findings(text)
    if SKIP_NAME.search(path.name) or flags or len(raw)>1_000_000 or re.search(r'(?im)^\s*(?:visibility:\s*(?:private|secret)|publish:\s*false|confidential:\s*true)\s*$',text[:2000]):
     excluded.append({'path':rel,'reason':'unsafe_or_private_history','findings':flags});continue
    seen.add(rel);documents.append({'path':rel,'original_path':original,'content':text,'source_sha256':item['sha256'],'archived_at':archived})
  except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
   del documents[start:]
   excluded.append({'path':folder.relative_to(root).as_posix(),'reason':'manifest_pending','error':type(exc).__name__})
 return sorted(documents,key=lambda x:x['path']),excluded
