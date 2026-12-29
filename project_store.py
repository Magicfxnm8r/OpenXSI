"""OpenXSI-owned project registry and filesystem operations. No Autodesk writes."""
import json,os,tempfile,uuid,hashlib
from pathlib import Path,PureWindowsPath

FOLDERS=('Actions','Audio','Backup','Cache','Composites','dotXSI','Expressions','FCurves','MatLib','Models','Pictures','Queries','Render_Archives','Render_Pictures','Scenes','Scripts','Simulation','Synoptic','system','Thumbnails')

def empty():return {'version':2,'projects':[],'active':'','default':'','labels':{},'origins':{}}
def canonical(path):return str(Path(path).resolve())
def validate(data):
 if not isinstance(data,dict):raise ValueError('Invalid project registry')
 d=empty();d.update(data)
 if not isinstance(d['projects'],list) or any(not isinstance(p,str) or not Path(p).is_absolute() for p in d['projects']):raise ValueError('Invalid project paths')
 if len(d['projects'])!=len(set(p.casefold() for p in d['projects'])):raise ValueError('Duplicate project paths')
 for key in ['active','default']:
  if not isinstance(d[key],str) or d[key] and d[key] not in d['projects']:raise ValueError('Invalid '+key+' project')
 for key in ['labels','origins']:
  if not isinstance(d[key],dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in d[key].items()):raise ValueError('Invalid project metadata')
 return d
class Registry(dict):pass
def read(path):
 if not path.exists():return Registry(empty())
 raw=path.read_bytes();data=Registry(validate(json.loads(raw.decode('utf-8'))));data.source_hash=hashlib.sha256(raw).hexdigest();return data
def atomic(path,text):
 path.parent.mkdir(parents=True,exist_ok=True);temp=None
 try:
  with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:temp=Path(f.name);f.write(text)
  temp.replace(path)
 finally:
  if temp:temp.unlink(missing_ok=True)
def write(path,data):
 previous=getattr(data,'source_hash',None)
 if previous is not None and (not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=previous):raise ValueError('Project list changed in another session; reopen Project Manager before trying again')
 text=json.dumps(validate(data),indent=2,ensure_ascii=False);atomic(path,text)
 if isinstance(data,Registry):data.source_hash=hashlib.sha256(text.encode('utf-8')).hexdigest()
def valid(root):
 try:return ((Path(root)/'Scenes').is_dir() and (Path(root)/'system').is_dir()) or (Path(root)/'.blender_project').is_dir()
 except OSError:return False
def add(data,path,label=None,origin='U',require_exists=True):
 root=canonical(path)
 if require_exists and not valid(root):raise ValueError('Choose a project folder containing Scenes and system')
 found=next((p for p in data['projects'] if p.casefold()==root.casefold()),None)
 data['source_exclusions']=[p for p in data.get('source_exclusions',[]) if p.casefold()!=root.casefold()]
 if found:return found
 data['projects'].append(root);data['labels'][root]=label or Path(root).name;data['origins'][root]=origin;return root
def forget(data,path):
 if path not in data['projects']:raise ValueError('Choose a listed project')
 data['projects'].remove(path)
 data['source_exclusions']=list(dict.fromkeys(data.get('source_exclusions',[])+[path]))
 for k in ['active','default']:
  if data[k]==path:data[k]=''
 for k in ['labels','origins']:data[k].pop(path,None)
def create(registry,parent,name):
 if not name or name in {'.','..'} or name.endswith((' ','.')) or PureWindowsPath(name).is_reserved() or any(c in '<>:"/\\|?*' or ord(c)<32 for c in name):raise ValueError('Enter a valid project folder name')
 parent=Path(parent).resolve();data=read(registry)
 if not parent.is_dir():raise ValueError('Choose an existing parent folder')
 root=parent/name
 if root.exists():raise ValueError('Project folder already exists')
 root.mkdir();created=[root]
 try:
  for n in FOLDERS:p=root/n;p.mkdir();created.append(p)
  marker=root/'system/openxsi-project.json';marker.write_text(json.dumps({'format':'OpenXSI project','version':1}),encoding='utf-8')
  key=add(data,root);data['active']=key
  if not data['default']:data['default']=key
  write(registry,data)
 except Exception:
  (root/'system/openxsi-project.json').unlink(missing_ok=True)
  for p in reversed(created):
   try:p.rmdir()
   except OSError:pass
  raise
 return root
def parse_list(path):
 raw=Path(path).read_bytes()
 if len(raw)>8*1024*1024:raise ValueError('Project list exceeds 8 MiB')
 try:text=raw.decode('utf-8-sig')
 except UnicodeDecodeError:text=raw.decode('mbcs' if os.name=='nt' else 'cp1252')
 if Path(path).suffix.lower()=='.json':
  d=validate(json.loads(text));return [(p,d['labels'].get(p,Path(p).name),d['origins'].get(p,'U')) for p in d['projects']]
 result=[]
 for line in text.splitlines():
  line=line.strip()
  if not line or line.startswith('//') or line.startswith('#'):continue
  p,sep,label=line.rpartition(', ')
  if not sep:p,sep,label=line.rpartition(',')
  if not sep:p,label=line,Path(line).name
  p=os.path.expandvars(p.strip().replace('$XSI_HOME',r'C:\Program Files\Autodesk\Softimage 2015 SP2'));label=label.strip()
  if not Path(p).is_absolute():raise ValueError('Project list contains a relative path: '+p)
  result.append((p,label or Path(p).name,'U'))
 return result
def merge(registry,path,origin=None):
 items=parse_list(path);data=read(registry);before=len(data['projects'])
 for p,label,source in items:add(data,p,label,origin or source,require_exists=False)
 write(registry,data);return len(data['projects'])-before
def export(registry,path):
 data=read(registry);path=Path(path)
 if path.resolve()==registry.resolve():raise ValueError('Choose an export file separate from the live registry')
 if path.suffix.lower()=='.json':text=json.dumps(data,indent=2,ensure_ascii=False)
 else:
  lines=['// OpenXSI project list; native path, label format']
  for p in data['projects']:
   label=data['labels'].get(p,Path(p).name)
   if any(c in p+label for c in '\r\n') or ',' in label:raise ValueError('Use JSON export for labels containing commas or newlines')
   lines.append(p+', '+label)
  text='\n'.join(lines)+'\n'
 atomic(path,text)
def scan(registry,folder,max_dirs=10000,max_depth=8):
 root=Path(folder).resolve()
 if not root.is_dir():raise ValueError('Choose an existing scan folder')
 data=read(registry);before=len(data['projects']);visited=0;truncated=False
 for current,dirs,files in os.walk(root,followlinks=False):
  visited+=1
  if visited>max_dirs:truncated=True;break
  path=Path(current);dirs[:]=[d for d in dirs if d not in {'.OpenXSI-Trash','.git'} and not (path/d).is_symlink()]
  if len(path.relative_to(root).parts)>=max_depth:truncated=truncated or bool(dirs);dirs[:]=[]
  if valid(path):add(data,path);dirs[:]=[]
 write(registry,data);return len(data['projects'])-before,truncated
def scenes(project):
 if not project:return []
 root=Path(project)/'Scenes' if (Path(project)/'Scenes').is_dir() else Path(project)
 try:
  if not root.is_dir():return []
  return sorted([p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {'.scn','.blend'}],key=lambda p:p.name.casefold())
 except OSError:return []
def trash_project(registry,project,current_file=''):
 data=read(registry);root=Path(project).resolve()
 if project not in data['projects'] or not valid(root):raise ValueError('Choose an available listed project')
 if Path(project).is_symlink() or registry.resolve().is_relative_to(root):raise ValueError('Cannot delete a linked project or the registry owner')
 if project in {data['active'],data['default']}:raise ValueError('Set another active/default project before deleting this project')
 if current_file and Path(current_file).resolve().is_relative_to(root):raise ValueError('Open another scene before deleting its project')
 if root==Path(root.anchor) or root.is_symlink() or any(Path(p).resolve().is_relative_to(root) for p in data['projects'] if p!=project):raise ValueError('Cannot delete a drive root or a parent of another listed project')
 parent=root.parent.resolve();trash=parent/'.OpenXSI-Trash';target=trash/(root.name+'-'+uuid.uuid4().hex[:10])
 if not target.resolve().is_relative_to(parent) or target.exists():raise ValueError('Invalid recovery destination')
 trash.mkdir(exist_ok=True);root.rename(target)
 try:
  forget(data,project);write(registry,data)
 except Exception:target.rename(root);raise
 return target
def trash_scene(project,scene,current_file=''):
 folder=(Path(project)/'Scenes').resolve();source=Path(scene).resolve()
 if source.parent!=folder or source.suffix.lower() not in {'.blend','.scn'} or not source.is_file():raise ValueError('Choose an existing scene directly in this project')
 if current_file and source==Path(current_file).resolve():raise ValueError('Open another scene before deleting the current scene')
 target=folder/'.OpenXSI-Trash'/uuid.uuid4().hex[:10]
 if not target.resolve().is_relative_to(folder):raise ValueError('Invalid recovery destination')
 paths=[source]
 if source.suffix.lower()=='.scn' and source.with_suffix('.scntoc').is_file():paths.append(source.with_suffix('.scntoc'))
 target.mkdir(parents=True);moved=[]
 try:
  for p in paths:p.rename(target/p.name);moved.append(p)
 except Exception:
  for p in reversed(moved):(target/p.name).rename(p)
  raise
 return target
