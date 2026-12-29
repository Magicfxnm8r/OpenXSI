import bpy,os,sys,tempfile,json,collections
from pathlib import Path
R=Path(__file__).resolve().parent;base=R.parents[2]/'open-xsi-blender-0.483-project-manager-2026-11-12/Open-XSI-Blender-0.483';sys.path.insert(0,str(base));sys.path.insert(0,str(R));tmp=tempfile.TemporaryDirectory(prefix='model-audit-',dir=R/'validation');os.environ['OPENXSI_PROJECT_REGISTRY']=str(Path(tmp.name)/'projects.json')
import openxsi_blender,menu_system as m
openxsi_blender.register();rows=[];seen=set()
def visit(key):
 if key in seen:return
 seen.add(key)
 for kind,label,path in m.entries(key):
  if kind=='branch':visit(path)
  elif kind=='command':rows.append({'path':path,'operator':m.COMMANDS.get(path,('',{}))[0],'toggle':path in m.TOGGLES,'note':m.NOTES.get(path,'')})
visit('Model');missing=[r for r in rows if not r['operator'] and not r['toggle']]
invalid=[];context_errors=[]
for row in rows:
 if row['operator']:
  try:
   namespace,name=row['operator'].split('.');getattr(getattr(bpy.ops,namespace),name).get_rna_type();row['registered']=True
  except (AttributeError,RuntimeError) as e:row['registered']=False;invalid.append({'path':row['path'],'error':str(e)})
 try:row['enabled_in_factory_context']=m.allowed(row['path'],bpy.context)
 except Exception as e:context_errors.append({'path':row['path'],'error':str(e)})
(R/'validation/model-inventory.json').write_text(json.dumps({'commands':len(rows),'missing':missing,'invalid_operators':invalid,'context_errors':context_errors,'rows':rows,'parity_certification':False},indent=2));print('MODEL_INVENTORY',len(rows),'MISSING',len(missing),'INVALID',len(invalid),'CONTEXT_ERRORS',len(context_errors));print(json.dumps({'missing':missing,'invalid':invalid,'context_errors':context_errors}))
