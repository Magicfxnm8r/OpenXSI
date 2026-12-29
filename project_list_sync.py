"""Opt-in native-documented project-list sharing; OpenXSI-owned preferences."""
import json,sys
from pathlib import Path
import project_store as store
LAST_EXPORT={}
def path(registry):return Path(registry).with_name('project-list-sync.json')
def read(registry):
 p=path(registry)
 if not p.exists():return {'auto_import':False,'auto_export':False,'file':''}
 data=json.loads(p.read_text(encoding='utf-8'))
 if not isinstance(data,dict) or any(not isinstance(data.get(k),bool) for k in ['auto_import','auto_export']) or not isinstance(data.get('file'),str):raise ValueError('Invalid project list preferences')
 sources=data.get('source_dirs',{})
 if not isinstance(sources,dict) or any(k not in {'U','W','F'} or not isinstance(v,str) for k,v in sources.items()) or not isinstance(data.get('auto_sources',False),bool):raise ValueError('Invalid project-list directory preferences')
 return data

def write(registry,data):
 if (data['auto_import'] or data['auto_export']) and not data['file'].strip():raise ValueError('Choose the shared project-list file')
 target=Path(data['file']).expanduser() if data['file'].strip() else None
 if target:
  if not target.is_absolute():raise ValueError('Choose an absolute project-list path')
  if target.resolve()==Path(registry).resolve():raise ValueError('Shared list must be separate from the internal registry')
 store.atomic(path(registry),json.dumps(data,indent=2));LAST_EXPORT.pop(str(registry),None)

def export_if_changed(registry):
 cfg=read(registry)
 if not cfg['auto_export']:return False
 data=store.read(registry);signature=json.dumps({k:data[k] for k in ['projects','labels','origins','default']},sort_keys=True)
 key=str(registry)
 if LAST_EXPORT.get(key)==signature:return False
 store.export(Path(registry),Path(cfg['file']));LAST_EXPORT[key]=signature;return True

def startup(registry,args=None):
 cfg=read(registry);warnings=[];files=[]
 if cfg['auto_import']:files.append(cfg['file'])
 args=list(sys.argv if args is None else args)
 # Arguments after Blender's separator belong to OpenXSI, not the host executable.
 args=args[args.index('--')+1:] if '--' in args else []
 for i,arg in enumerate(args):
  if arg in {'-projlist','--projlist'}:
   if i+1<len(args):files.append(args[i+1])
   else:warnings.append('Project list argument needs a filename')
 if cfg.get('auto_sources',False):
  for origin,directory in cfg.get('source_dirs',{}).items():
   if not directory:continue
   folder=Path(directory)
   if not folder.is_dir():warnings.append('Project-list directory unavailable: '+str(folder));continue
   for source in sorted(folder.glob('*.xsiprojects'))[:1000]:
    try:
     data=store.read(Path(registry));excluded={p.casefold() for p in data.get('source_exclusions',[])}
     for project,label,_ in store.parse_list(source):
      if store.canonical(project).casefold() not in excluded:store.add(data,project,label,origin,require_exists=False)
     store.write(Path(registry),data)
    except (OSError,ValueError) as exc:warnings.append('Project list not imported: '+str(exc))
 for name in dict.fromkeys(files):
  try:store.merge(Path(registry),Path(name))
  except (OSError,ValueError) as exc:warnings.append('Project list not imported: '+str(exc))
 return warnings
