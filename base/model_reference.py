"""Blender collection-library counterparts for XSI model reference operations."""
import bpy,json
from pathlib import Path
from bpy_extras.io_utils import ImportHelper,ExportHelper

MAPPINGS={
 'Model/Create/Model/New Referenced Model':('LINK','Link a collection from a Blender .blend file; not XSI .emdl referencing.'),
 'Model/Create/Model/New Empty Referenced Model':('EMPTY','Create an unloaded Blender collection-instance placeholder with a .blend source path.'),
 'Model/Modify/Model/Convert To Reference...':('EXPORT','Write selected objects to a new .blend collection library and instance it. Refuses to overwrite existing files.'),
 'Model/Modify/Model/Update Referenced Model':('RELOAD','Reload the selected instance collection\'s Blender library; affects all users of that library.'),
 'Model/Modify/Model/Make Referenced Model Local':('LOCAL','Append a local copy of the selected instance collection from its Blender source library.'),
 'Model/Modify/Model/Add Empty Delta':('DELTA_NEW','Store an instance transform snapshot as an OpenXSI JSON record; not an XSI model delta.'),
 'Model/Modify/Model/Import Delta':('DELTA_IMPORT','Apply an OpenXSI instance-transform JSON snapshot; does not read XSI .delta files.'),
 'Model/Modify/Model/Export Delta':('DELTA_EXPORT','Export an OpenXSI instance-transform JSON snapshot to a new JSON file; not native XSI delta data.'),
 'Model/Modify/Model/Set Resolution/OffLoaded':('OFFLOAD','Unload the selected Blender collection instance while retaining its source library path.'),
 'Model/Modify/Model/Set Resolution/First Resolution':('RESTORE','Restore the offloaded Blender collection instance; native multiple-resolution semantics differ.'),
 'Model/Modify/Model/Set Resolution/Second Resolution':('RESOLUTION_2','Choose and instance a Blender collection as resolution two; not an XSI external model resolution.'),
 'Model/Modify/Model/Set Resolution/Third Resolution':('RESOLUTION_3','Choose and instance a Blender collection as resolution three; not an XSI external model resolution.')}
MAPPINGS['Property/Point Oven Morph Property']=('CACHE_IMPORT','Read an MDD vertex cache through Blender Mesh Cache; point count and order must match. This does not load the Point Oven plug-in.')

def instance(c):return c.object if c.object and c.object.type=='EMPTY' and c.object.instance_type=='COLLECTION' and c.object.library is None else None
def available(action,c):
 o=instance(c)
 if action=='CACHE_IMPORT':return c.mode=='OBJECT' and bool(c.object and c.object.type=='MESH' and c.object.library is None and c.object.data.library is None)
 if action in {'LINK','EMPTY'}:return c.mode=='OBJECT'
 if action=='EXPORT':return c.mode=='OBJECT' and bool(c.selected_objects) and all(x.library is None for x in c.selected_objects)
 if not o or c.mode!='OBJECT':return False
 if action=='RELOAD':return bool((o.instance_collection and o.instance_collection.library) or (o.get('openxsi_library_path') and o.get('openxsi_collection_name')))
 if action=='LOCAL':return bool(o.instance_collection and o.instance_collection.library)
 if action=='RESTORE':return bool(o.get('openxsi_library_path') and o.get('openxsi_collection_name'))
 return True

def load_collection(filepath,name='',link=True):
 path=Path(bpy.path.abspath(filepath)).resolve()
 if path.suffix.lower()!='.blend' or not path.is_file():raise ValueError('Choose an existing .blend collection library')
 with bpy.data.libraries.load(str(path),link=link) as (source,target):
  if not source.collections:raise ValueError('The .blend file contains no collections')
  chosen=name or source.collections[0]
  if chosen not in source.collections:raise ValueError('Collection not found in the source library')
  target.collections=[chosen]
 return target.collections[0]

def apply(action,c,filepath='',name='Model'):
 from mathutils import Matrix
 if not available(action,c):return {'CANCELLED'}
 o=instance(c)
 if action=='CACHE_IMPORT':
  import struct
  path=Path(filepath)
  if path.suffix.lower()!='.mdd' or not path.is_file():raise ValueError('Choose an MDD vertex-cache file')
  with path.open('rb') as stream:
   header=stream.read(8)
  if len(header)!=8:raise ValueError('Incomplete MDD header')
  frames,points=struct.unpack('>2i',header)
  if frames<1 or points!=len(c.object.data.vertices) or path.stat().st_size<8+4*frames+12*frames*points:raise ValueError('Invalid MDD data or point count does not match the selected mesh')
  modifier=c.object.modifiers.new('Point Oven - MDD Cache','MESH_CACHE');modifier.cache_format='MDD';modifier.filepath=str(path.resolve());modifier.frame_start=1
 elif action in {'LINK','EMPTY'}:
  collection=load_collection(filepath,name if name!='Model' else '',True) if action=='LINK' else None
  o=bpy.data.objects.new(collection.name if collection else name,None);c.collection.objects.link(o);o.instance_type='COLLECTION';o.instance_collection=collection
  o['openxsi_library_path']=str(Path(filepath).resolve())
  o['openxsi_collection_name']=collection.name if collection else name
  for x in c.selected_objects:x.select_set(False)
  o.select_set(True);c.view_layer.objects.active=o
 elif action=='EXPORT':
  path=Path(filepath).resolve()
  if path.suffix.lower()!='.blend':raise ValueError('Choose a new .blend output file')
  if path.exists():raise ValueError('Choose a new filename; existing libraries are preserved')
  originals=list(c.selected_objects);collection=bpy.data.collections.new(name)
  for obj in originals:collection.objects.link(obj)
  try:bpy.data.libraries.write(str(path),{collection},fake_user=True)
  except Exception:
   bpy.data.collections.remove(collection);raise
  linked=load_collection(str(path),collection.name,True)
  bpy.data.collections.remove(collection)
  inst=bpy.data.objects.new(name+' Reference',None);c.collection.objects.link(inst);inst.instance_type='COLLECTION';inst.instance_collection=linked
  inst['openxsi_library_path']=str(path);inst['openxsi_collection_name']=linked.name
  # Keep original local objects recoverable, but remove duplicate scene display.
  for obj in originals:obj.hide_set(True);obj.select_set(False)
  inst.select_set(True);c.view_layer.objects.active=inst
 elif action=='RELOAD':
  if o.instance_collection:o.instance_collection.library.reload()
  else:o.instance_collection=load_collection(o['openxsi_library_path'],o['openxsi_collection_name'],True)
 elif action=='LOCAL':
  collection=o.instance_collection;path=bpy.path.abspath(collection.library.filepath)
  o.instance_collection=load_collection(path,collection.name,False)
 elif action=='OFFLOAD':
  if o.instance_collection:
   collection=o.instance_collection
   if not collection.library:raise ValueError('Only linked collection instances can be offloaded')
   o['openxsi_library_path']=bpy.path.abspath(collection.library.filepath);o['openxsi_collection_name']=collection.name;o.instance_collection=None
 elif action=='RESTORE':o.instance_collection=load_collection(o['openxsi_library_path'],o['openxsi_collection_name'],True)
 elif action in {'RESOLUTION_2','RESOLUTION_3'}:
  collection=bpy.data.collections.get(name)
  if collection is None:raise ValueError('Choose an existing collection for this resolution')
  if o.name in collection.all_objects:raise ValueError('A collection cannot instance itself')
  o['openxsi_'+action.lower()]=collection.name;o.instance_collection=collection
 elif action=='DELTA_NEW':o['openxsi_delta']=json.dumps(dict(format='openxsi-instance-transform-1',matrix=[list(row) for row in o.matrix_world]))
 elif action=='DELTA_EXPORT':
  path=Path(filepath)
  if path.exists():raise ValueError('Choose a new filename; existing delta files are preserved')
  path.write_text(json.dumps(dict(format='openxsi-instance-transform-1',matrix=[list(row) for row in o.matrix_world]),indent=2))
 elif action=='DELTA_IMPORT':
  data=json.loads(Path(filepath).read_text())
  if data.get('format')!='openxsi-instance-transform-1':raise ValueError('Not an OpenXSI instance transform snapshot')
  matrix=data['matrix']
  if len(matrix)!=4 or any(len(row)!=4 for row in matrix):raise ValueError('Invalid transform matrix')
  values=[[float(v) for v in row] for row in matrix]
  import math
  if not all(math.isfinite(v) for row in values for v in row):raise ValueError('Nonfinite transform matrix')
  o.matrix_world=Matrix(values)
 return {'FINISHED'}

class OPENXSI_OT_model_reference(bpy.types.Operator):
 bl_idname='openxsi.model_reference';bl_label='Model Reference';bl_options={'REGISTER','UNDO'}
 action:bpy.props.StringProperty()
 filepath:bpy.props.StringProperty(name='File',subtype='FILE_PATH')
 filter_glob:bpy.props.StringProperty(default='*.blend;*.json;*.mdd',options={'HIDDEN'})
 name:bpy.props.StringProperty(name='Collection',default='Model')
 def invoke(self,c,event):
  if not available(self.action,c):return {'CANCELLED'}
  if self.action in {'LINK','EMPTY','EXPORT','DELTA_IMPORT','DELTA_EXPORT','CACHE_IMPORT'}:
   self.filter_glob='*.mdd' if self.action=='CACHE_IMPORT' else '*.json' if self.action.startswith('DELTA_') else '*.blend'
   c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  if self.action in {'RESOLUTION_2','RESOLUTION_3'}:return c.window_manager.invoke_props_dialog(self,width=440)
  return self.execute(c)
 def draw(self,c):
  if self.action=='CACHE_IMPORT':self.layout.label(text='Choose an MDD cache matching the selected mesh')
  elif self.action in {'RESOLUTION_2','RESOLUTION_3'}:self.layout.prop_search(self,'name',bpy.data,'collections',text='Resolution collection')
  else:self.layout.prop(self,'name')
  for action,note in MAPPINGS.values():
   if action==self.action:
    import textwrap
    for line in textwrap.wrap(note,62):self.layout.label(text=line)
    break
 def execute(self,c):
  try:return apply(self.action,c,self.filepath,self.name)
  except (ValueError,RuntimeError,OSError,KeyError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():bpy.utils.register_class(OPENXSI_OT_model_reference)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_model_reference)
