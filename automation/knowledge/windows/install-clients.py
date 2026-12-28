"""Merge only this server entry; preserve every existing MCP, hook and setting."""
import pathlib,json,shutil,tomllib,sys,subprocess,datetime,importlib.util
work=pathlib.Path(__file__).parent;home=pathlib.Path('C:/Users/aalva')
runtime=home/'Documents/Codex/ia-workspace-runtime/knowledge-stack';private=runtime/'private'
publisher_source=work/'publisher.py' if (work/'publisher.py').exists() else work.parent/'knowledge-stack/publisher.py'
spec=importlib.util.spec_from_file_location('publisher',publisher_source);pub=importlib.util.module_from_spec(spec)
sys.path.insert(0,str(work));spec.loader.exec_module(pub)
cfg=json.loads(pub.dpapi((private/'access.dpapi').read_bytes()))
assert cfg['read_token'] and 'ingest_token' in cfg
(private/'mcp-read.dpapi').write_bytes(pub.dpapi(json.dumps({'read_token':cfg['read_token']}).encode(),True))
assert set(json.loads(pub.dpapi((private/'mcp-read.dpapi').read_bytes())))=={'read_token'}
shutil.copyfile(work/'mcp_bridge.py',runtime/'mcp_bridge.py')
who=subprocess.check_output(['whoami'],text=True).strip()
subprocess.run(['icacls',str(private),'/inheritance:r','/grant:r',who+':(OI)(CI)F','SYSTEM:(OI)(CI)F'],check=True,capture_output=True)
stamp=datetime.datetime.now().strftime('%Y%m%dT%H%M%S');backups=private/'client-config-backups'/stamp;backups.mkdir(parents=True,exist_ok=True)
command=sys.executable;args=['-X','utf8',str(runtime/'mcp_bridge.py')]
server={'command':command,'args':args}
changes=[]
def install_json(path,entry,label):
 original=path.read_text(encoding='utf-8-sig') if path.exists() else None
 data=json.loads(original) if original is not None else {}
 if original is not None:(backups/(label+'.json')).write_text(original,encoding='utf-8')
 data.setdefault('mcpServers',{})['bearsfamily-knowledge']=entry
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+'.knowledge.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n');tmp.replace(path)
 assert json.loads(path.read_text(encoding='utf-8'))['mcpServers']['bearsfamily-knowledge']==entry
 changes.append({'client':label,'path':str(path)})
# Claude MSIX virtualizes Roaming; install in its real per-package location.
claude=home/'AppData/Local/Packages/Claude_pzs8sxrjxfjjc/LocalCache/Roaming/Claude/claude_desktop_config.json'
assert claude.parent.exists()
install_json(claude,server,'claude-desktop')
# Copilot app consumes the same local MCP config as Copilot CLI (official docs).
install_json(home/'.copilot/mcp-config.json',dict(server,type='stdio',tools=['*']),'github-copilot')
path=home/'.codex/config.toml';original=path.read_text(encoding='utf-8-sig');data=tomllib.loads(original)
assert 'bearsfamily-knowledge' not in data.get('mcp_servers',{}),'Server already exists; review instead of overwrite'
(backups/'codex-config.toml').write_text(original,encoding='utf-8')
addition='\n[mcp_servers.bearsfamily-knowledge]\ncommand = '+json.dumps(command)+'\nargs = '+json.dumps(args)+'\nenabled_tools = ["knowledge_projects", "knowledge_search", "knowledge_read"]\nstartup_timeout_sec = 30\ntool_timeout_sec = 120\n'
updated=original.rstrip()+'\n'+addition
parsed=tomllib.loads(updated);assert {k:v for k,v in parsed.items() if k!='mcp_servers'}=={k:v for k,v in data.items() if k!='mcp_servers'}
for name,value in data.get('mcp_servers',{}).items():assert parsed['mcp_servers'][name]==value
tmp=path.with_suffix('.knowledge.tmp');tmp.write_text(updated,encoding='utf-8',newline='\n');tmp.replace(path)
changes.append({'client':'chatgpt-codex','path':str(path)})
(private/'client-installation.json').write_text(json.dumps({'installed':stamp,'configs':changes,'backup_dir':str(backups),'secret_values_in_configs':False},indent=2),encoding='utf-8')
print(json.dumps({'configured':changes,'read_only':True,'existing_settings_preserved':True,'credentials':'DPAPI current user, read capability only'},ensure_ascii=False))
