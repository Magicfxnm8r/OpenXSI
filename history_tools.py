"""Guarded regional history operations and explicit base-point remapping."""
import bpy,json,bmesh
from bpy.app.handlers import persistent
import construction_modes as cm
KEY='ox_disabled_history';CHOICES={}
def editable(o):
 cm.eligible(o)
 if o.override_library or cm.draft(o) or o.mode!='OBJECT':raise ValueError('Finish editing and select a local mesh in Object mode')
def batches(o):return json.loads(o.get(KEY,'[]'))
def restore(o,group):
 for uid,viewport,render in group['flags']:
  m=next((m for m in o.modifiers if m.persistent_uid==uid),None)
  if m:m.show_viewport=viewport;m.show_render=render
def disable(o,m):
 editable(o);index=list(o.modifiers).index(m);groups=batches(o)
 if any(g['uid']==m.persistent_uid for g in groups):raise ValueError('This disable boundary already exists')
 if groups and index>=min(list(o.modifiers).index(x) for x in o.modifiers if any(x.persistent_uid==g['uid'] for g in groups)):raise ValueError('Disable below the existing disabled range')
 group={'uid':m.persistent_uid,'flags':[(x.persistent_uid,x.show_viewport,x.show_render) for x in list(o.modifiers)[index:]]}
 for x in list(o.modifiers)[index:]:x.show_viewport=False;x.show_render=False
 groups.append(group);o[KEY]=json.dumps(groups)
def enable(o,m):
 editable(o);groups=batches(o)
 if not groups or groups[-1]['uid']!=m.persistent_uid:raise ValueError('Enable from the lowest disabled boundary first')
 restore(o,groups.pop());o[KEY]=json.dumps(groups)
def enable_all(o):
 editable(o)
 for group in reversed(batches(o)):restore(o,group)
 o.pop(KEY,None)
@persistent
def loaded(*_):
 for o in bpy.context.scene.objects:
  if o.library or o.override_library:continue
  for group in reversed(batches(o)):restore(o,group)
  o.pop(KEY,None)
def insert_new(o,m):
 groups=batches(o)
 if not groups:return
 boundary=next((x for x in o.modifiers if x.persistent_uid==groups[-1]['uid']),None)
 if not boundary:return
 a=list(o.modifiers).index(m);b=list(o.modifiers).index(boundary)
 if a>=b:
  if m.type not in cm.TOPOLOGY:cm.mark(o,m,cm.region(o,boundary))
  o.modifiers.move(a,b)
def move(o,m,delta):
 editable(o)
 if batches(o):raise ValueError('Re-enable the stack before reordering')
 if any(x.type in cm.TOPOLOGY for x in o.modifiers):raise ValueError('Reordering across topology requires a dedicated dependency/remapping check')
 if any(x.type not in {'ARMATURE','SIMPLE_DEFORM','DISPLACE'} and not any(cm.layer_matches(x,i) for i in cm.records(o)) for x in o.modifiers):raise ValueError('Opaque operators need a dedicated dependency check before reordering')
 items=list(o.modifiers);a=items.index(m);b=a+delta
 if not 0<=b<len(items):return
 items[a],items[b]=items[b],items[a];regions=[cm.ORDER.index(cm.region(o,x)) for x in items]
 if regions!=sorted(regions):raise ValueError('Construction region markers cannot be crossed by this move')
 saved={i['uid'] for i in cm.records(o) if not i['working']}
 shape=[x for x in items if cm.region(o,x)=='SHAPE'];seen=False
 for x in shape:
  if x.persistent_uid not in saved:seen=True
  elif seen:raise ValueError('Stored shapes must remain at the bottom of Shape Modeling')
 o.modifiers.move(a,b)
def delete(o,m):
 editable(o)
 if batches(o):raise ValueError('Re-enable the stack before deleting history')
 if m.type in cm.TOPOLOGY and cm.records(o):raise ValueError('Topology deletion with shapes requires explicit remapping')
 item=next((i for i in cm.records(o) if cm.layer_matches(m,i)),None)
 if item:
  helper=cm.layer_helper(o,item)
  for other in list(bpy.data.objects):
   if other!=o and cm.managed(other) and any(cm.layer_helper(other,i)==helper for i in cm.records(other)):cm.make_unique(other)
  cm.make_unique(o);item=next(i for i in cm.records(o) if i['id']==item['id'])
  cm.remove_layer(o,item);cm.write(o,[i for i in cm.records(o) if i['id']!=item['id']])
 else:o.modifiers.remove(m)

def remap_points(o,remove=(),reverse=False):
 editable(o)
 if batches(o):raise ValueError('Re-enable the stack before changing topology')
 supported={'ARMATURE','SIMPLE_DEFORM','DISPLACE'}
 items=cm.records(o)
 if any(m.type not in supported and not any(cm.layer_matches(m,i) for i in items) for m in o.modifiers):raise ValueError('Point remapping currently supports regional offsets, envelopes, simple deform and displacement only')
 count=len(o.data.vertices);remove=set(remove)
 if o.data.animation_data or any(cm.layer_helper(o,i) and cm.layer_helper(o,i).data.animation_data for i in items):raise ValueError('Mesh-coordinate animation needs a separate index remapping path')
 if any(type(i) is not int or i<0 or i>=count for i in remove):raise ValueError('Point indices are out of range')
 if len(remove)>=count:raise ValueError('Point removal must leave at least one point')
 if any(cm.layer_helper(o,i) is None or len(cm.layer_helper(o,i).data.vertices)!=count for i in items):raise ValueError('Stored shapes must match the base point topology')
 cm.make_unique(o);items=cm.records(o);mesh=o.data.copy();bm=bmesh.new();prepared=[]
 try:
  bm.from_mesh(mesh);bm.verts.ensure_lookup_table();ids=bm.verts.layers.int.new('_OpenXSI_remap')
  for i,v in enumerate(bm.verts):v[ids]=i
  bmesh.ops.delete(bm,geom=[bm.verts[i] for i in remove],context='VERTS')
  bm.verts.sort(key=lambda v:-v[ids] if reverse else v[ids]);bm.verts.index_update();mapping=[v[ids] for v in bm.verts]
  bm.verts.layers.int.remove(ids);bm.to_mesh(mesh)
  for item in items:
   helper=cm.layer_helper(o,item);data=bpy.data.meshes.new(helper.data.name+' Remapped');data.from_pydata([helper.data.vertices[i].co[:] for i in mapping],[],[]);prepared.append((helper,data,item))
  o.data=mesh
  for helper,data,item in prepared:
   helper.data=data;item['count']=len(mapping)
   mod=cm.layer_modifier(o,item)
   for node in mod.node_group.nodes:
    if node.bl_idname=='FunctionNodeCompare' and node.data_type=='INT':node.inputs[1].default_value=len(mapping)
  cm.write(o,items);o.update_tag();return mapping
 except Exception:
  if mesh.users==0:bpy.data.meshes.remove(mesh)
  for _,data,_ in prepared:
   if data.users==0:bpy.data.meshes.remove(data)
  raise
 finally:bm.free()

def compatibility(o):
 editable(o);mesh=cm.capture(o,'MODELING')
 try:
  warnings=[];count=len(mesh.vertices)
  for item in cm.records(o):
   helper=cm.layer_helper(o,item)
   if helper is None or len(helper.data.vertices)!=count:warnings.append(item['name']+': point count no longer matches Modeling output')
  if cm.records(o) and any(m.type in cm.TOPOLOGY-{'TRIANGULATE'} for m in o.modifiers):warnings.append('Topology modifier point correspondence is not certified; use controlled remapping or preserve the existing topology')
  return warnings
 finally:bpy.data.meshes.remove(mesh)

def choices(self,c):
 key=tuple((m.name,cm.region(c.object,m),m.show_viewport) for m in c.object.modifiers) if c.object else ()
 if key not in CHOICES:CHOICES[key]=[(name,name+(' [disabled]' if not visible else ''),cm.LABELS[region]) for name,region,visible in key] or [('NONE','No operators','')]
 return CHOICES[key]
class History(bpy.types.Operator):
 bl_idname='openxsi.history';bl_label='Construction History';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(k,v,'') for k,v in [('DISABLE','Disable from Here'),('ENABLE','Enable from Here'),('ENABLE_ALL','Enable All History'),('EARLIER','Move Earlier'),('LATER','Move Later'),('DELETE','Delete Operator'),('REVERSE','Reindex Points (Reverse)'),('REMOVE','Remove Selected Points (Preserve Shapes)'),('VALIDATE','Validate Topology Compatibility')]])
 modifier:bpy.props.EnumProperty(name='Operator',items=choices)
 @classmethod
 def poll(cls,c):return bool(c.object and c.object.type=='MESH' and c.mode=='OBJECT')
 def invoke(self,c,e):return __import__('generic_ppg').open_operator_ppg(c,self,width=460)
 def draw(self,c):
  self.layout.prop(self,'action',text='Action')
  if self.action not in {'REMOVE','REVERSE','VALIDATE','ENABLE_ALL'}:self.layout.prop(self,'modifier')
  elif self.action in {'REMOVE','REVERSE'}:self.layout.label(text='Remap base points, stored shapes and envelope weights together.')
  elif self.action=='ENABLE_ALL':self.layout.label(text='Restore the original enabled states of all temporary ranges.')
  else:self.layout.label(text='Check stored shape point counts and unsupported correspondence.')
 def execute(self,c):
  o=c.object;m=o.modifiers.get(self.modifier)
  try:
   if self.action=='ENABLE_ALL':enable_all(o)
   elif self.action=='VALIDATE':
    warnings=compatibility(o);self.report({'WARNING'} if warnings else {'INFO'},'; '.join(warnings) if warnings else 'Stored shape point counts match Modeling output')
   elif self.action in {'REMOVE','REVERSE'}:remap_points(o,[i for i,v in enumerate(o.data.vertices) if v.select] if self.action=='REMOVE' else (),self.action=='REVERSE')
   elif not m:raise ValueError('Choose an operator')
   elif self.action=='DISABLE':disable(o,m)
   elif self.action=='ENABLE':enable(o,m)
   elif self.action=='DELETE':delete(o,m)
   else:move(o,m,-1 if self.action=='EARLIER' else 1)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
def register():
 bpy.utils.register_class(History);menus=__import__('menu_system');menus.COMMANDS['Edit/Operator/Construction History...']=(History.bl_idname,{})
 if 'Construction History...' not in menus.CATALOG['Edit/Operator']:menus.CATALOG['Edit/Operator'].append('Construction History...')
 bpy.app.handlers.load_post.append(loaded)
def unregister():
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 menus=__import__('menu_system');menus.COMMANDS.pop('Edit/Operator/Construction History...',None)
 if 'Construction History...' in menus.CATALOG['Edit/Operator']:menus.CATALOG['Edit/Operator'].remove('Construction History...')
 bpy.utils.unregister_class(History)

