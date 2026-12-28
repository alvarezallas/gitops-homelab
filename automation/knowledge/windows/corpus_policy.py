"""Conservative publication policy. Never edits the authoritative source."""
import os,re,hashlib
from pathlib import Path
SKIP_DIRS={'.git','.codex','.claude','.github','.obsidian','sesiones','private','privado','privados','secrets','secretos','credentials','credenciales','transcripts','transcripciones','logs','runtime','node_modules','__pycache__'}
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
 for project in projects:
  for directory,dirs,files in os.walk(project,followlinks=False):
   folder=Path(directory);dirs[:]=sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith('.') and safe_path(root,folder/d))
   for name in sorted(files):
    path=folder/name
    if path.suffix.lower()!='.md':continue
    rel=path.relative_to(root).as_posix()
    if SKIP_NAME.search(name) or not safe_path(root,path):excluded.append({'path':rel,'reason':'excluded_name_or_link'});continue
    text=path.read_text(encoding='utf-8-sig')
    if re.search(r'(?im)^\s*(?:visibility:\s*(?:private|secret)|publish:\s*false|confidential:\s*true)\s*$',text[:2000]):excluded.append({'path':rel,'reason':'private_marker'});continue
    if len(text.encode())>1_000_000:excluded.append({'path':rel,'reason':'oversized'});continue
    flags=findings(text)
    if flags:excluded.append({'path':rel,'reason':'potential_secret','findings':flags});continue
    documents.append({'path':rel,'content':text})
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
