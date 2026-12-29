"""Native-referenced non-overlap and bounded single-mesh cluster-center commands."""
import bpy,bmesh,math,uuid,json
from mathutils import Vector,Matrix
import selection_sets as sets
MAPPINGS={
 'Edit/Create Non-Overlapping Cluster':('openxsi.cluster_create',{'kind':'NON_OVERLAP'}),
 'Edit/Create Cluster with Center':('openxsi.cluster_create',{'kind':'CENTER'})}

def edited(c):return list(c.objects_in_mode_unique_data) if c.mode=='EDIT_MESH' else []

def validate(c,kind):
 objects=edited(c)
 if not objects:raise ValueError('Select mesh points, edges or polygons first')
 if kind=='CENTER' and len(objects)!=1:raise ValueError('Cluster Center currently supports one edited mesh')
 for obj in objects:
  if obj.library or obj.override_library or obj.data.library or obj.data.override_library:raise ValueError('Linked and overridden meshes are preserved')
  if __import__('construction_modes').draft(obj):raise ValueError('Finish the regional edit first')
  if kind=='CENTER':
   if obj.data.users!=1 or obj.modifiers or obj.data.shape_keys:raise ValueError('Cluster Center requires unshared mesh data without modifiers or shape keys')
   if obj.get('openxsi_primitive_kind') or obj.get('openxsi_mesh_subdivision'):raise ValueError('Cluster Center currently requires an ordinary mesh without retained generator history')
   if abs(obj.matrix_world.determinant())<1e-12:raise ValueError('Collapsed object transforms are unsupported')
   if not all(math.isfinite(v) for row in obj.matrix_world for v in row) or not all(math.isfinite(v) for p in bmesh.from_edit_mesh(obj.data).verts for v in p.co):raise ValueError('Nonfinite mesh coordinates or transforms are unsupported')
 d=sets.domain(c)
 if not any(any(e.select and not e.hide for e in sets.elements(bmesh.from_edit_mesh(o.data),d)) for o in objects):raise ValueError('Select components of the current type first')
 return objects

def available(path,c):
 try:validate(c,MAPPINGS[path][1]['kind']);return True
 except (ValueError,RuntimeError,ReferenceError):return False

def unique_name(c):
 names={x['name'] for o in edited(c) for x in sets.clusters(o)};base={'POINT':'Point','EDGE':'Edge','FACE':'Polygon'}[sets.domain(c)];name=base;i=1
 while name in names:name=base+str(i);i+=1
 return name

def create_center(c,name,target=None):
 obj=validate(c,'CENTER')[0];d=sets.domain(c);bm=bmesh.from_edit_mesh(obj.data)
 for elements in [bm.verts,bm.edges,bm.faces]:elements.index_update()
 seq=sets.elements(bm,d)
 chosen=[e for e in seq if e.select and not e.hide]
 centers=[e.co.copy() if d=='POINT' else (e.verts[0].co+e.verts[1].co)*.5 if d=='EDGE' else e.calc_center_median() for e in chosen]
 center=sum(centers,Vector())/len(centers)
 if not all(math.isfinite(v) for v in center):raise ValueError('Cluster center exceeds supported coordinates')
 indices=sorted({v.index for e in chosen for v in ([e] if d=='POINT' else e.verts)})
 member_indices=[e.index for e in chosen];items=sets.clusters(obj);name=name.strip()
 if not name or any(e['name']==name for e in items):raise ValueError('Use a nonempty unique cluster name')
 old_meta=obj.data.get('openxsi_clusters');old_active=obj.data.get('openxsi_active_cluster');old_bindings=dict(obj.get('openxsi_cluster_center_bindings',{}));null=None;modifier=None;entry=None
 try:
  bpy.ops.object.mode_set(mode='OBJECT')
  bpy.ops.ed.undo_push(message='Cluster Center input')
  # Commit the pre-command Edit mesh before changing ID properties. Otherwise
  # crossing Edit/Object undo can retain newly created cluster metadata.
  entry=dict(name=name,domain=d,attribute='openxsi_cluster_'+uuid.uuid4().hex)
  attr=obj.data.attributes.new(entry['attribute'],'INT',d)
  for index in member_indices:attr.data[index].value=1
  obj.data['openxsi_clusters']=json.dumps(items+[entry]);obj.data['openxsi_active_cluster']=entry['attribute']
  if target:null=target
  else:
   null=bpy.data.objects.new(obj.name+'_'+name+'_ClsCtr',None);c.collection.objects.link(null)
   null.empty_display_type='PLAIN_AXES';null.empty_display_size=1;null.parent=obj;null.matrix_parent_inverse=Matrix.Identity(4);null.location=center
  c.view_layer.update()
  modifier=obj.modifiers.new('Cluster Center','HOOK');modifier.object=null;modifier.strength=1;modifier.falloff_type='NONE';modifier.vertex_indices_set(indices)
  modifier.matrix_inverse=null.matrix_world.inverted()@obj.matrix_world
  if not target:null['openxsi_cluster_attribute']=entry['attribute'];null['openxsi_cluster_center']=True
  obj['openxsi_cluster_center_bindings']={**old_bindings,entry['attribute']:modifier.name}
  for other in c.selected_objects:other.select_set(False)
  null.select_set(True);c.view_layer.objects.active=null
  return null
 except Exception:
  if obj.mode=='EDIT':bpy.ops.object.mode_set(mode='OBJECT')
  if modifier:obj.modifiers.remove(modifier)
  if null and not target:bpy.data.objects.remove(null,do_unlink=True)
  obj['openxsi_cluster_center_bindings']=old_bindings
  if entry and obj.data.attributes.get(entry['attribute']):obj.data.attributes.remove(obj.data.attributes[entry['attribute']])
  for key,value in [('openxsi_clusters',old_meta),('openxsi_active_cluster',old_active)]:
   if value is None:obj.data.pop(key,None)
   else:obj.data[key]=value
  obj.select_set(True);c.view_layer.objects.active=obj;bpy.ops.object.mode_set(mode='EDIT')
  raise

class CreateCluster(bpy.types.Operator):
 bl_idname='openxsi.cluster_create';bl_label='Create Cluster';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[('NON_OVERLAP','Non-Overlapping Cluster',''),('CENTER','Cluster with Center','')])
 name:bpy.props.StringProperty(name='Name',default='Cluster')
 def invoke(self,c,event):return self.execute(c)
 def execute(self,c):
  try:
   validate(c,self.kind);name=self.name if self.properties.is_property_set('name') else unique_name(c)
   if self.kind=='CENTER':create_center(c,name)
   else:
    count=sets.create_clusters(c,name,non_overlapping=True)
    if not count:self.report({'INFO'},'Selected components already belong to clusters; no new cluster created')
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}

def install(menus):
 for path,entry in MAPPINGS.items():
  menus.COMMANDS[path]=entry
  menus.NOTES[path]='Native-referenced mesh component command. Non-overlap omits existing same-domain cluster members. Cluster Center uses a real Hook and parented null on one unshared, unmodified mesh; native history, picking, full transforms and UI remain incomplete.'
def register():bpy.utils.register_class(CreateCluster)
def unregister():bpy.utils.unregister_class(CreateCluster)
