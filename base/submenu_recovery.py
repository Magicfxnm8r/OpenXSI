"""Bounded operations for newly recovered native submenu entries.
Only independently checked operations are enabled. Catalog recovery is separate.
"""
import bpy,json
from pathlib import Path
CLOUD_ROOT='Model/Get/Primitive/Point Cloud/'
PAINT_ROOT='Property/Map Paint Tools/'
CLOUDS=json.loads(Path(__file__).with_name('reference').joinpath('native-pointclouds-390.json').read_text())['pointclouds']
PAINT={'Paint Tool':'WEIGHT_PAINT','Paint Push Tool':'SCULPT','Paint Vertex Color Tool':'VERTEX_PAINT'}
MAPPINGS={CLOUD_ROOT+k:('openxsi.recovered_cloud',{'shape':k}) for k in list(CLOUDS)+['Empty']}
MAPPINGS.update({PAINT_ROOT+k:('openxsi.recovered_paint',{'mode':v}) for k,v in PAINT.items()})
NOTES={p:'Create a Blender Point Cloud with the recorded native default point positions. Native implicit parameters, ICE trees and construction history are not reconstructed.' for p in MAPPINGS if p.startswith(CLOUD_ROOT)}
NOTES.update({PAINT_ROOT+'Paint Tool':'Enter Blender Weight Paint for the active vertex group. XSI weight-map paint semantics and brush settings differ.',PAINT_ROOT+'Paint Push Tool':'Enter Blender Sculpt mode using the current Blender brush. Native push-paint maps and brush properties differ.',PAINT_ROOT+'Paint Vertex Color Tool':'Enter Blender Vertex Paint for the active corner color attribute. Native CAV/brush semantics differ.'})

def available(path,c):
 if path.startswith(CLOUD_ROOT):return c.mode=='OBJECT'
 obj=c.object
 if not obj or obj.type!='MESH' or c.mode!='OBJECT' or obj.library or obj.data.library:return False
 mode=MAPPINGS[path][1]['mode']
 if mode=='WEIGHT_PAINT':return obj.vertex_groups.active is not None
 if mode=='VERTEX_PAINT':return bool(obj.data.color_attributes.active_color)
 return True
class OPENXSI_OT_recovered_cloud(bpy.types.Operator):
 bl_idname='openxsi.recovered_cloud';bl_label='Point Cloud';bl_options={'REGISTER','UNDO'}
 shape:bpy.props.EnumProperty(items=[(k,k,'') for k in list(CLOUDS)+['Empty']])
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 @classmethod
 def description(cls,c,p):return NOTES.get(CLOUD_ROOT+p.shape,'Native-default point positions in a Blender Point Cloud')
 def execute(self,c):
  selected=list(c.selected_objects);active=c.view_layer.objects.active;obj=None;mesh=None
  try:
   for old in selected:old.select_set(False)
   if self.shape=='Empty':data=bpy.data.pointclouds.new('PointCloud');obj=bpy.data.objects.new('pointcloud',data);c.collection.objects.link(obj);obj.select_set(True);c.view_layer.objects.active=obj
   else:
    points=[(x,-z,y) for x,y,z in CLOUDS[self.shape]['points']];mesh=bpy.data.meshes.new(self.shape+'PointSource');mesh.from_pydata(points,[],[]);mesh.update();obj=bpy.data.objects.new(self.shape.lower()+'PointCloud',mesh);c.collection.objects.link(obj);obj.select_set(True);c.view_layer.objects.active=obj
    bpy.ops.object.convert(target='POINTCLOUD');obj=c.view_layer.objects.active
   obj.location=c.scene.cursor.location;obj['openxsi_pointcloud_shape']=self.shape;obj['openxsi_pointcloud_source']='Softimage 2015 SP2 default point sample; no ICE history'
   # Native radius is not imported: this small display radius is an OpenXSI choice.
   radius=obj.data.attributes.get('radius') or obj.data.attributes.new('radius','FLOAT','POINT')
   for point in radius.data:point.value=.025
   if mesh and mesh.name in bpy.data.meshes and mesh.users==0:bpy.data.meshes.remove(mesh)
   return {'FINISHED'}
  except (RuntimeError,ValueError,ReferenceError) as e:
   if obj and obj.name in bpy.data.objects:bpy.data.objects.remove(obj,do_unlink=True)
   for old in selected:
    if old.name in c.view_layer.objects:old.select_set(True)
   if active and active.name in c.view_layer.objects:c.view_layer.objects.active=active
   self.report({'WARNING'},str(e));return {'CANCELLED'}
class OPENXSI_OT_recovered_paint(bpy.types.Operator):
 bl_idname='openxsi.recovered_paint';bl_label='Paint';bl_options={'REGISTER','UNDO'}
 mode:bpy.props.EnumProperty(items=[(v,k,'') for k,v in PAINT.items()])
 @classmethod
 def description(cls,c,p):return next((NOTES[PAINT_ROOT+k] for k,v in PAINT.items() if v==p.mode),'Paint')
 def execute(self,c):
  path=PAINT_ROOT+next(k for k,v in PAINT.items() if v==self.mode)
  if not available(path,c):self.report({'WARNING'},'Select an editable mesh with the required active paint map in Object mode');return {'CANCELLED'}
  return bpy.ops.object.mode_set(mode=self.mode)
def install(menus):
 for path,pair in MAPPINGS.items():
  assert path not in menus.COMMANDS,path
  menus.COMMANDS[path]=pair;menus.NOTES[path]=NOTES[path]
def register():
 for cls in [OPENXSI_OT_recovered_cloud,OPENXSI_OT_recovered_paint]:bpy.utils.register_class(cls)
def unregister():
 for cls in [OPENXSI_OT_recovered_paint,OPENXSI_OT_recovered_cloud]:bpy.utils.unregister_class(cls)
