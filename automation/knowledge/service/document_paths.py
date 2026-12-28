"""Validated logical document paths, independent of host filesystem paths."""
import re,posixpath
from urllib.parse import urlsplit,unquote,quote
BLOCKED={'sesiones','private','privado','privados','secrets','secretos','credentials','credenciales','transcripts','transcripciones','logs','runtime','node_modules'}
def document_path(value):
 if not isinstance(value,str) or len(value)>512:raise ValueError('Invalid document path')
 parts=value.split('/')
 if not 2<=len(parts)<=8 or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*',parts[0]):raise ValueError('Expected project/document.md')
 if any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',part) or part.lower() in BLOCKED for part in parts):raise ValueError('Private, transcript or traversal paths are excluded')
 if not parts[-1].endswith('.md'):raise ValueError('Only indexed Markdown is allowed')
 return value
def project_name(value):
 if value is not None and (not isinstance(value,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*',value) or value in BLOCKED):raise ValueError('Invalid project')
 return value
def wiki_link(source,href):
 parsed=urlsplit(href)
 if parsed.scheme or parsed.netloc or not parsed.path.endswith('.md'):return href
 parent='' if source.startswith('knowledge/') else posixpath.dirname(source)
 target=posixpath.normpath(posixpath.join(parent,unquote(parsed.path)))
 if target in {'README.md','inventario.md','AGENTS.md'}:target='knowledge/'+target
 try:document_path(target)
 except ValueError:return href
 return '/'+quote(target.removesuffix('.md').lower())+('#'+parsed.fragment if parsed.fragment else '')
