import bpy,sys,json
from pathlib import Path
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R));import openxsi_blender as app
app.register();import hair_workflows as h,region_workflows as r,batch_views as v,batch_utilities as u,menu_system as m
maps={**h.MAPPINGS,**r.MAPPINGS,**v.MAPPINGS,**u.MAPPINGS};old=json.loads((R/'MENU-PARITY-AUDIT.json').read_text());unmapped={x['path'] for x in old['routes'] if not x['mapped']}
print('BATCH ROUTES',len(maps),'new',len(set(maps)&unmapped),'unexpected',list(set(maps)-unmapped));print('GROUPS',[(mod.__name__,len(mod.MAPPINGS)) for mod in [h,r,v,u]])
for label,(kind,strength) in u.FORCES.items():
 try:
  ret=bpy.ops.openxsi.batch_force(kind=kind,label=label,strength=strength);print('FORCE',label,ret,bpy.context.object.field.type,bpy.context.object.field.shape)
 except Exception as e:print('FORCE ERROR',label,str(e))
bpy.ops.mesh.primitive_cube_add();ret=bpy.ops.openxsi.hair_workflow(command='CREATE_MESH');print('HAIR',ret,len(h.points(bpy.context.object)));app.unregister()
