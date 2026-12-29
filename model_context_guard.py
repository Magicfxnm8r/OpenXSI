"""Context gates for newly completed Modeling routes."""
ORIGINAL=None
def allowed(path,c):
 o=c.object;local=bool(o and not o.library and not o.override_library)
 if path.startswith('Model/Modify/Surf. Mesh/') and path.rsplit('/',1)[1] in __import__('surface_finish').MAP:
  if c.mode!='OBJECT' or not local:return False
  action=__import__('surface_finish').MAP[path.rsplit('/',1)[1]]
  if action=='DELETE':return bool(o.get('ox_trim_source'))
  if action in {'SNIP','EXTEND'}:return __import__('construction_refine').patch_ok(o)
  return o.type in {'MESH','SURFACE'}
 if path=='Model/Modify/Deform/Footprints (ICE)':return c.mode=='OBJECT' and local and o.type=='MESH' and not o.data.library
 if path in {'Model/Get/Primitive/Geometry Shader Primitive','Model/Get/Primitive/Light/Light Rig from Image'}:return c.mode=='OBJECT'
 if path=='Property/Synoptic':return local and c.mode=='OBJECT'
 if path=='View/Synoptic Controls...':return local and bool(o.get('openxsi_synoptic'))
 if path=='Model/Modify/Model/Advanced/Commit To Reference':return bool(c.mode=='OBJECT' and local and o.type=='EMPTY' and o.instance_collection and not o.instance_collection.library and o.get('openxsi_library_path'))
 return ORIGINAL(path,c)
def register():
 global ORIGINAL
 m=__import__('menu_system');ORIGINAL=m.allowed;m.allowed=allowed
def unregister():
 if ORIGINAL:__import__('menu_system').allowed=ORIGINAL
