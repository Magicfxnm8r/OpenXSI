"""Native-derived object-relative texture projections on new, non-destructive layers."""
import bpy,math,json
from mathutils import Vector
ROOT='Property/Texture Projection/'
MODES=['Planar XY','Planar YZ','Planar XZ','Cylindrical','Spherical','Spatial','Cubic','UV']
MAPPINGS={ROOT+mode:('openxsi.texture_projection',{'mode':mode}) for mode in MODES}

def coordinates(points,faces,mode,bounds=None):
 if mode not in MODES:raise ValueError('Unsupported projection')
 if not points or not faces:raise ValueError('Select polygon geometry')
 if any(not math.isfinite(v) for p in points for v in p):raise ValueError('Projection coordinates must be finite')
 lo=list(bounds[0]) if bounds else [min(p[i] for p in points) for i in range(3)];hi=list(bounds[1]) if bounds else [max(p[i] for p in points) for i in range(3)];center=[(a+b)*.5 for a,b in zip(lo,hi)];span=[b-a for a,b in zip(lo,hi)]
 relative=[tuple(p[i]-center[i] for i in range(3)) for p in points]
 normalized=[tuple((p[i]-lo[i])/span[i] if span[i]>1e-12 else .5 for i in range(3)) for p in points]
 result=[]
 for face in faces:
  normal=Vector((0,0,0))
  for a,b in zip(face,face[1:]+face[:1]):normal+=Vector(points[a]).cross(Vector(points[b]))
  axis=max(range(3),key=lambda i:abs(normal[i]));sign=normal[axis]>=0;values=[]
  for index in face:
   x,y,z=relative[index];nx,ny,nz=normalized[index]
   if mode=='Planar XY':uvw=(nx,ny,0)
   elif mode=='Planar XZ':uvw=(nx,1-nz,0)
   elif mode=='Planar YZ':uvw=(1-nz,ny,0)
   elif mode=='Spatial':uvw=(x,y,z)
   elif mode=='Cubic':
    if axis==0:uvw=((1-nz if sign else nz),ny,0)
    elif axis==1:uvw=(nx,(1-nz if sign else nz),0)
    else:uvw=((nx if sign else 1-nx),ny,0)
   else:
    pole=math.hypot(x,z)<1e-10;u=0 if pole else .5+math.atan2(x,z)/(2*math.pi)
    if mode=='Cylindrical':v=ny
    else:
     radius=math.sqrt(x*x+y*y+z*z);v=.5+math.asin(max(-1,min(1,y/radius)))/math.pi if radius>1e-10 else .5
    uvw=(u,v,0)
   values.append(uvw)
  if mode in {'Spherical','Cylindrical','UV'}:
   # Unwrap the branch cut only on faces that do not straddle the projection axis.
   # Axis-touching caps retain the native pole U=0 convention.
   special=[j for j,i in enumerate(face) if math.hypot(relative[i][0],relative[i][2])<1e-10 or (abs(relative[i][0])<1e-10 and relative[i][2]<0)]
   ordinary=[values[j][0] for j in range(len(face)) if j not in special]
   if ordinary:
    branch=1 if sum(ordinary)/len(ordinary)>.5 else 0
    values=[(branch,v,w) if j in special else (u,v,w) for j,(u,v,w) in enumerate(values)]
   xs=[relative[i][0] for i in face];zs=[relative[i][2] for i in face]
   touches_axis=min(xs)<=1e-10 and max(xs)>=-1e-10 and min(zs)<=1e-10 and max(zs)>=-1e-10
   if not touches_axis and max(v[0] for v in values)-min(v[0] for v in values)>.5:
    values=[(u-1 if u>.5 else u,v,w) for u,v,w in values]
  result.extend(values)
 return result

def targets(c):return [o for o in c.selected_objects if o.type=='MESH']
def has_projection(obj):
 try:return any(name in obj.data.uv_layers or record.get('uvw_attribute','') in obj.data.attributes for name,record in json.loads(obj.get('openxsi_texture_projections','{}')).items())
 except (ValueError,TypeError,AttributeError):return False
def animated_primitive(obj):
 channels=__import__('sphere_window').curves(obj)+list(obj.animation_data.drivers if obj.animation_data else [])
 return any(f.data_path.startswith(('["openxsi_sphere"]','["openxsi_primitive"]')) for f in channels)
def available(c):
 objects=targets(c)
 return c.mode=='OBJECT' and bool(objects) and all(not o.library and not o.data.library and o.data.users==1 and bool(o.data.polygons) and len(o.data.uv_layers)<8 and not animated_primitive(o) for o in objects)
def project(obj,mode):
 # Blender Z-up -> native Y-up is the inverse of the project's agreed conversion.
 points=[(v.co.x,v.co.z,-v.co.y) for v in obj.data.vertices];faces=[list(p.vertices) for p in obj.data.polygons];return coordinates(points,faces,mode)
def add_layers(obj,mode,coords):
 mesh=obj.data;old_active=mesh.uv_layers.active_index;old_render=next((u.name for u in mesh.uv_layers if u.active_render),None);layer=None;attribute=None;layer_name=None;attr_name=None
 try:
  layer=mesh.uv_layers.new(name='Texture_Projection');layer_name=layer.name;attribute=mesh.attributes.new(name=layer_name+'::UVW',type='FLOAT_VECTOR',domain='CORNER')
  # Creating mesh attributes can invalidate earlier RNA element wrappers; reacquire by name.
  attr_name=attribute.name;layer=mesh.uv_layers[layer_name];attribute=mesh.attributes[attr_name]
  for sample,uvw,full in zip(layer.data,coords,attribute.data):sample.uv=uvw[:2];full.vector=uvw
  mesh.uv_layers.active_index=next(i for i,u in enumerate(mesh.uv_layers) if u.name==layer_name)
  if old_render:
   for uv in mesh.uv_layers:uv.active_render=uv.name==old_render
  records=json.loads(obj.get('openxsi_texture_projections','{}'));records[layer_name]={'mode':mode,'uvw_attribute':attr_name,'fit':'object-relative frozen bounds','native_up_axis':'Y','source':'Softimage 2015 SP2 numeric fixtures; static projection'};obj['openxsi_texture_projections']=json.dumps(records,sort_keys=True)
  return layer_name,attr_name
 except Exception:
  if attr_name and attr_name in mesh.attributes:mesh.attributes.remove(mesh.attributes[attr_name])
  if layer_name and layer_name in mesh.uv_layers:mesh.uv_layers.remove(mesh.uv_layers[layer_name])
  if mesh.uv_layers:mesh.uv_layers.active_index=min(old_active,len(mesh.uv_layers)-1)
  raise
class OPENXSI_OT_texture_projection(bpy.types.Operator):
 bl_idname='openxsi.texture_projection';bl_label='Texture Projection';bl_options={'REGISTER','UNDO'}
 mode:bpy.props.EnumProperty(items=[(m,m,'') for m in MODES])
 @classmethod
 def poll(cls,c):return available(c)
 @classmethod
 def description(cls,c,p):return 'Add a new native-derived '+p.mode+' coordinate layer, preserving existing maps. Object-relative static fit; native support/history and property editor are not reconstructed.'
 def execute(self,c):
  if not available(c):self.report({'WARNING'},'Select single-user editable meshes with polygons and room for another UV map');return {'CANCELLED'}
  objects=targets(c);created=[];records={o.name:o.get('openxsi_texture_projections') for o in objects};active={o.name:o.data.uv_layers.active_index for o in objects}
  try:
   # Compute every result before changing any mesh.
   pending=[(obj,project(obj,self.mode)) for obj in objects]
   for obj,coords in pending:created.append((obj,*add_layers(obj,self.mode,coords)))
  except (ValueError,RuntimeError,TypeError,OverflowError) as e:
   for obj,layer_name,attr_name in reversed(created):
    if attr_name in obj.data.attributes:obj.data.attributes.remove(obj.data.attributes[attr_name])
    if layer_name in obj.data.uv_layers:obj.data.uv_layers.remove(obj.data.uv_layers[layer_name])
    if obj.data.uv_layers:obj.data.uv_layers.active_index=min(active[obj.name],len(obj.data.uv_layers)-1)
    if records[obj.name] is None:
     if 'openxsi_texture_projections' in obj:del obj['openxsi_texture_projections']
    else:obj['openxsi_texture_projections']=records[obj.name]
   self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
def install(menus):
 for path,pair in MAPPINGS.items():
  assert path not in menus.COMMANDS,path;menus.COMMANDS[path]=pair;menus.NOTES[path]='Native-derived static object-relative projection on a new UV/UVW layer. Preserves existing maps; no native support, history or property editor.'
def register():bpy.utils.register_class(OPENXSI_OT_texture_projection)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_texture_projection)
