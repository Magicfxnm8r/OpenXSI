"""Retained, indexed subdivision outputs. Native renderer/history transfer is not emulated."""
import bpy,hashlib,json
from bpy.app.handlers import persistent
import mesh_subdivision as algorithm
BUSY=False

def signature(obj):
 mesh=obj.data
 payload=[[(tuple(v.co)) for v in mesh.vertices],[(tuple(e.vertices),e.use_seam,e.use_edge_sharp) for e in mesh.edges],[(tuple(f.vertices),f.material_index,f.use_smooth) for f in mesh.polygons],[(a.name,a.domain,a.data_type) for a in mesh.attributes],[(m.name if m else None) for m in mesh.materials]]
 return hashlib.sha256(repr(payload).encode()).hexdigest()

def validate_source(obj):
 if not obj or obj.type!='MESH' or obj.mode!='OBJECT':raise ValueError('Select an object-mode polygon mesh')
 if obj.data.shape_keys or obj.vertex_groups or obj.data.uv_layers or obj.modifiers:raise ValueError('Shape, weight, UV and modifier transfer are not implemented; the input is preserved')
 if obj.library or obj.override_library or obj.data.library:raise ValueError('Linked input subdivision is not yet supported')
 allowed={'position','.edge_verts','.corner_vert','.corner_edge','.select_vert','.select_edge','.select_poly','.uv_select_vert','.uv_select_edge','.uv_select_face','material_index','sharp_face'}
 if any(a.name not in allowed for a in obj.data.attributes):raise ValueError('Custom input attributes require native transfer support')
 if any(e.use_seam or e.use_edge_sharp or e.is_loose for e in obj.data.edges):raise ValueError('Seam, hard-edge and loose-edge transfer remains unavailable')


def generated(obj):return bool(obj and obj.type=='MESH' and obj.get('openxsi_mesh_subdivision'))
def editable(obj):
 return generated(obj) and not (obj.data.shape_keys or obj.vertex_groups or obj.data.uv_layers or obj.modifiers or obj.library or obj.override_library or obj.data.library) and obj.get('openxsi_subdivision_signature')==signature(obj)

def mesh_data(source,levels,rule,loop):
 validate_source(source)
 points,faces=algorithm.evaluate([tuple(v.co) for v in source.data.vertices],[tuple(f.vertices) for f in source.data.polygons],levels,rule,loop)
 mesh=bpy.data.meshes.new('Subdivision')
 try:
  mesh.from_pydata(points,__import__('sphere_native').edges(faces),faces);mesh.update()
  for mat in source.data.materials:mesh.materials.append(mat)
  # Every child belongs to the same original polygon; native ordering remains grouped by parent.
  index=0
  for parent in source.data.polygons:
   count=4*len(parent.vertices) if rule=='DOO_SABIN' else ((4 if loop and len(parent.vertices)==3 else len(parent.vertices)) if levels==1 else (4**(levels-1))*len(parent.vertices))
   for child in mesh.polygons[index:index+count]:child.material_index=parent.material_index;child.use_smooth=parent.use_smooth
   index+=count
  if index!=len(mesh.polygons):raise ValueError('Unexpected material transfer topology')
  return mesh
 except Exception:
  bpy.data.meshes.remove(mesh);raise

def store(obj,source,levels,rule,loop):
 obj['openxsi_subdivision_input']=source;obj['openxsi_mesh_subdivision']=dict(schema=1,levels=levels,rule=rule,loop=loop)
 obj['openxsi_subdivision_signature']=signature(obj);obj['openxsi_subdivision_source_signature']=signature(source);obj.pop('openxsi_subdivision_error',None)

def rebuild(obj,levels=None,rule=None,loop=None):
 if not editable(obj):raise ValueError('Authored output data is preserved; retained regeneration is paused')
 source=obj.get('openxsi_subdivision_input')
 if not source:raise ValueError('Missing subdivision input; the last generated output is preserved')
 p=obj['openxsi_mesh_subdivision'];levels=p['levels'] if levels is None else levels;rule=p['rule'] if rule is None else rule;loop=p['loop'] if loop is None else loop
 new=mesh_data(source,levels,rule,loop);old=obj.data;obj.data=new;store(obj,source,levels,rule,loop)
 if not old.users:bpy.data.meshes.remove(old)

def create(context,source,levels,rule,loop):
 mesh=mesh_data(source,levels,rule,loop);obj=None
 try:
  obj=bpy.data.objects.new('polymsh',mesh);context.collection.objects.link(obj);obj.matrix_world=source.matrix_world.copy();store(obj,source,levels,rule,loop)
  for other in context.selected_objects:other.select_set(False)
  obj.select_set(True);context.view_layer.objects.active=obj
  return obj
 except Exception:
  if obj:bpy.data.objects.remove(obj,do_unlink=True)
  if not mesh.users:bpy.data.meshes.remove(mesh)
  raise

def tick():
 global BUSY
 if BUSY:return .3
 BUSY=True
 try:
  for obj in list(bpy.data.objects):
   if not generated(obj):continue
   try:
    source=obj.get('openxsi_subdivision_input')
    if not source:raise ValueError('Missing subdivision input; the last generated output is preserved')
    # Validate even unchanged topology so new UVs/shapes never silently disappear.
    validate_source(source)
    if not editable(obj):raise ValueError('Authored output data is preserved; retained regeneration is paused')
    if obj.get('openxsi_subdivision_source_signature')!=signature(source):rebuild(obj)
    else:obj.pop('openxsi_subdivision_error',None)
   except (ValueError,ReferenceError,RuntimeError) as error:obj['openxsi_subdivision_error']=str(error)
 finally:BUSY=False
 return .3

@persistent
def loaded(_):
 if not bpy.app.background and not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=.3,persistent=True)

def register():
 if loaded not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(loaded)
 loaded(None)
def unregister():
 if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
