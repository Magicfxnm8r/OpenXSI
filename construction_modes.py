"""Four-stage, fixed-topology mesh construction with pre/post-envelope shapes.

Authored legacy stacks are not silently migrated. Shape data is stored as
point-indexed additive offsets in hidden helper meshes and applied by GN.
"""
import bpy,json,uuid
from bpy.app.handlers import persistent
from mathutils import Vector,Matrix
ORDER=['MODELING','SHAPE','ANIMATION','SECONDARY']
LABELS={'MODELING':'Modeling','SHAPE':'Shape Modeling','ANIMATION':'Animation','SECONDARY':'Secondary Shape Modeling'}
BUSY=False

def managed(o):return bool(o and o.type=='MESH' and o.get('openxsi_regions_v1'))
def draft(o):return bool(o and o.get('ox_region_original'))
def records(o):return json.loads(o.get('ox_region_layers','[]'))
def write(o,items):o['ox_region_layers']=json.dumps(items)
def layer_matches(m,item):return m.persistent_uid==item.get('uid') if 'uid' in item else m.name==item['modifier']
def layer_modifier(o,item):return next((m for m in o.modifiers if layer_matches(m,item)),None)
def layer_helper(o,item):
 mod=layer_modifier(o,item)
 if mod and mod.type=='NODES' and mod.node_group:
  return next((n.inputs['Object'].default_value for n in mod.node_group.nodes if n.bl_idname=='GeometryNodeObjectInfo'),None)
 return bpy.data.objects.get(item['helper'])

def region(o,m):return json.loads(o.get('ox_region_uids','{}')).get(str(m.persistent_uid),json.loads(o.get('openxsi_construction_regions','{}')).get(m.name,'ANIMATION' if m.type=='ARMATURE' else 'MODELING'))
def mark(o,m,kind):
 d=json.loads(o.get('openxsi_construction_regions','{}'));d[m.name]=kind;o['openxsi_construction_regions']=json.dumps(d)
 uids=json.loads(o.get('ox_region_uids','{}'));uids[str(m.persistent_uid)]=kind;o['ox_region_uids']=json.dumps(uids)
def eligible(o):
 if not o or o.type!='MESH' or o.library or o.data.library:raise ValueError('Construction regions require an editable polygon mesh')
 if o.data.shape_keys:raise ValueError('Legacy Blender shape keys are preserved. Use a mesh without legacy shape keys for region editing.')

def adopt(o):
 if managed(o):
  make_unique(o);return
 eligible(o)
 kinds=[region(o,m) for m in o.modifiers]
 if [ORDER.index(k) for k in kinds]!=sorted(ORDER.index(k) for k in kinds):raise ValueError('Existing modifier order conflicts with construction regions; it has been preserved. Reorder or remove the conflicting modifiers explicitly first.')
 if o.data.users>1:o.data=o.data.copy()
 for m,k in zip(o.modifiers,kinds):mark(o,m,k)
 o['openxsi_regions_v1']=1

def order(o):
 if not managed(o) or draft(o):return
 items=records(o)
 desired=sorted(list(o.modifiers),key=lambda m:(ORDER.index(region(o,m)),0 if region(o,m)=='SHAPE' and any(layer_matches(m,i) and not i['working'] for i in items) else 1))
 for i,m in enumerate(desired):
  pos=list(o.modifiers).index(m)
  if pos!=i:o.modifiers.move(pos,i)

def capture(o,kind):
 if draft(o):raise ValueError('Finish the active regional edit before sampling history')
 o.update_tag()
 states=[(m,m.show_viewport) for m in o.modifiers]
 try:
  for m,_ in states:
   if ORDER.index(region(o,m))>ORDER.index(kind):m.show_viewport=False
  bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();dg.update()
  evaluated=o.evaluated_get(dg)
  return bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=dg)
 finally:
  for m,visible in states:m.show_viewport=visible
  bpy.context.view_layer.update()

def object_mode(o):
 if o.mode!='OBJECT':
  previous=bpy.context.view_layer.objects.active;bpy.context.view_layer.objects.active=o
  bpy.ops.object.mode_set(mode='OBJECT')
  if previous and previous!=o:bpy.context.view_layer.objects.active=previous

def begin(o,c):
 kind=c.scene.openxsi_construction_mode
 if kind=='MODELING' or draft(o):return
 if len([x for x in c.selected_objects if x.type=='MESH'])>1:raise ValueError('Select one mesh for regional point editing')
 adopt(o);object_mode(o);order(o)
 mesh=capture(o,kind)
 for key in o.data.keys():mesh[key]=o.data[key]
 if same_topology(mesh,o.data):
  for source,target in [(o.data.vertices,mesh.vertices),(o.data.edges,mesh.edges),(o.data.polygons,mesh.polygons)]:
   for a,b in zip(source,target):b.hide=a.hide;b.select=a.select
 reference=mesh.copy();mesh.name=o.name+' Regional Edit';reference.name=o.name+' Edit Reference'
 o['ox_region_original']=o.data;o['ox_region_reference']=reference;o['ox_region_kind']=kind
 o['ox_region_modifier_states']=json.dumps({m.name:[m.show_viewport,m.show_render] for m in o.modifiers})
 for m in o.modifiers:m.show_viewport=False;m.show_render=False
 o.data=mesh

def _add_layer(o,kind,offsets,name,working=False):
 token=uuid.uuid4().hex;mesh=bpy.data.meshes.new(name+' Offsets');mesh.from_pydata(offsets,[],[])
 helper=bpy.data.objects.new('_OpenXSI_'+token,mesh);bpy.context.scene.collection.objects.link(helper)
 helper.hide_set(True);helper.hide_render=True;helper.hide_select=True;helper['ox_shape_helper']=True
 group=bpy.data.node_groups.new('OpenXSI '+LABELS[kind]+' Offset','GeometryNodeTree')
 group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.is_modifier=True
 group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=group.nodes;links=group.links
 inp=nodes.new('NodeGroupInput');out=nodes.new('NodeGroupOutput');info=nodes.new('GeometryNodeObjectInfo');info.inputs['Object'].default_value=helper;info.transform_space='ORIGINAL'
 position=nodes.new('GeometryNodeInputPosition');index=nodes.new('GeometryNodeInputIndex');sample=nodes.new('GeometryNodeSampleIndex');sample.data_type='FLOAT_VECTOR';sample.domain='POINT';sample.clamp=False
 links.new(info.outputs['Geometry'],sample.inputs['Geometry']);links.new(position.outputs['Position'],sample.inputs['Value']);links.new(index.outputs['Index'],sample.inputs['Index'])
 weight_node=nodes.new('ShaderNodeValue');weight_node.label='Shape Weight'
 scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';links.new(sample.outputs['Value'],scale.inputs[0]);links.new(weight_node.outputs[0],scale.inputs['Scale'])
 # Changing topology disables the entire layer instead of applying partial/wrong offsets.
 size=nodes.new('GeometryNodeAttributeDomainSize');size.component='MESH';links.new(inp.outputs['Geometry'],size.inputs['Geometry'])
 compare=nodes.new('FunctionNodeCompare');compare.data_type='INT';compare.operation='EQUAL';links.new(size.outputs['Point Count'],compare.inputs[0]);compare.inputs[1].default_value=len(offsets)
 switch=nodes.new('GeometryNodeSwitch');switch.input_type='VECTOR';links.new(compare.outputs['Result'],switch.inputs['Switch']);links.new(scale.outputs['Vector'],switch.inputs['True'])
 setpos=nodes.new('GeometryNodeSetPosition');links.new(inp.outputs['Geometry'],setpos.inputs['Geometry']);links.new(switch.outputs['Output'],setpos.inputs['Offset']);links.new(setpos.outputs['Geometry'],out.inputs['Geometry'])
 mod=o.modifiers.new(name,'NODES');mod.node_group=group;group['ox_fixed_region']=kind;mark(o,mod,kind)
 prop='ox_shape_'+token;o[prop]=1.
 o.id_properties_ui(prop).update(min=0.,max=1.,soft_min=0.,soft_max=1.,description=LABELS[kind]+' shape weight')
 driver=weight_node.outputs[0].driver_add('default_value').driver;driver.type='SCRIPTED';driver.expression='weight';var=driver.variables.new();var.name='weight';var.type='SINGLE_PROP';var.targets[0].id=o;var.targets[0].data_path='["'+prop+'"]'
 item=dict(id=token,name=name,region=kind,helper=helper.name,modifier=mod.name,uid=mod.persistent_uid,property=prop,working=working,count=len(offsets))
 items=records(o);items.append(item);write(o,items);order(o);return item

def add_layer(o,kind,offsets,name,working=False):
 mods={m.persistent_uid for m in o.modifiers};objects=set(bpy.data.objects);meshes=set(bpy.data.meshes);groups=set(bpy.data.node_groups);props=set(o.keys())
 saved={k:o.get(k) for k in ['ox_region_layers','openxsi_construction_regions','ox_region_uids']}
 try:return _add_layer(o,kind,offsets,name,working)
 except Exception:
  for m in list(o.modifiers):
   if m.persistent_uid not in mods:o.modifiers.remove(m)
  for obj in set(bpy.data.objects)-objects:bpy.data.objects.remove(obj,do_unlink=True)
  for group in set(bpy.data.node_groups)-groups:
   if not group.users:bpy.data.node_groups.remove(group)
  for mesh in set(bpy.data.meshes)-meshes:
   if not mesh.users:bpy.data.meshes.remove(mesh)
  for key in set(o.keys())-props:o.pop(key,None)
  for key,value in saved.items():
   if value is None:o.pop(key,None)
   else:o[key]=value
  raise

def make_unique(o):
 if o.data.users>1:o.data=o.data.copy()
 items=records(o);changed=False
 for item in items:
  mod=layer_modifier(o,item)
  if not mod or mod.type!='NODES' or not mod.node_group:continue
  group=mod.node_group
  targets=[t for f in (group.animation_data.drivers if group.animation_data else []) for v in f.driver.variables for t in v.targets]
  if not any(t.id and t.id!=o for t in targets):continue
  old=layer_helper(o,item)
  if not old:raise ValueError('Stored shape helper is missing')
  helper=old.copy();helper.data=old.data.copy();bpy.context.scene.collection.objects.link(helper);helper.hide_set(True)
  group=group.copy();mod.node_group=group
  for node in group.nodes:
   if node.bl_idname=='GeometryNodeObjectInfo' and node.inputs['Object'].default_value==old:node.inputs['Object'].default_value=helper
  for f in group.animation_data.drivers:
   for variable in f.driver.variables:
    for target in variable.targets:
     if target.id:target.id=o
  item['helper']=helper.name;changed=True
 if changed:write(o,items)

def same_topology(a,b):
 return len(a.vertices)==len(b.vertices) and len(a.edges)==len(b.edges) and len(a.polygons)==len(b.polygons) and all(tuple(x.vertices)==tuple(y.vertices) for x,y in zip(a.edges,b.edges)) and all(tuple(x.vertices)==tuple(y.vertices) for x,y in zip(a.polygons,b.polygons))

def commit(o,c):
 if not draft(o):return
 object_mode(o);mesh=o.data;reference=o['ox_region_reference'];original=o['ox_region_original'];kind=o['ox_region_kind']
 if not same_topology(mesh,reference):raise ValueError('Regional edits must keep topology. Cancel this edit or restore the original topology before finishing.')
 offsets=[v.co-reference.vertices[i].co for i,v in enumerate(mesh.vertices)]
 if o.get('ox_edit_replace'):
  item=next((i for i in records(o) if i['id']==o['ox_edit_replace']),None)
  helper=layer_helper(o,item) if item else None
  if not helper or len(helper.data.vertices)!=len(offsets):raise ValueError('Stored shape data no longer matches the edited mesh')
  if item.get('authored_region')=='SECONDARY':offsets=inverse_offsets(o,offsets)
  for p,value in zip(helper.data.vertices,offsets):p.co=value
  helper.data.update();o[item['property']]=o.get('ox_edit_weight_before',0.)
 elif any(v.length_squared>1e-14 for v in offsets):add_layer(o,kind,offsets,'Working '+LABELS[kind],True)
 if same_topology(mesh,original):
  for source,target in [(mesh.vertices,original.vertices),(mesh.edges,original.edges),(mesh.polygons,original.polygons)]:
   for a,b in zip(source,target):b.hide=a.hide;b.select=a.select
  if 'openxsi_active_cluster' in mesh:original['openxsi_active_cluster']=mesh['openxsi_active_cluster']
 states=json.loads(o['ox_region_modifier_states']);o.data=original
 for m in o.modifiers:
  if m.name in states:m.show_viewport,m.show_render=states[m.name]
 for key in ['ox_region_original','ox_region_reference','ox_region_kind','ox_region_modifier_states','ox_edit_replace','ox_edit_weight_before']:o.pop(key,None)
 if mesh.users==0:bpy.data.meshes.remove(mesh)
 if reference.users==0:bpy.data.meshes.remove(reference)
 order(o);o.update_tag()

def cancel(o,c):
 if not draft(o):return
 o.pop('ox_edit_replace',None);o.pop('ox_edit_weight_before',None)
 object_mode(o);mesh=o.data;reference=o['ox_region_reference'];o.data=o['ox_region_original'];states=json.loads(o['ox_region_modifier_states'])
 for m in o.modifiers:
  if m.name in states:m.show_viewport,m.show_render=states[m.name]
 for key in ['ox_region_original','ox_region_reference','ox_region_kind','ox_region_modifier_states']:del o[key]
 if mesh.users==0:bpy.data.meshes.remove(mesh)
 if reference.users==0:bpy.data.meshes.remove(reference)

def remove_layer(o,item):
 helper=layer_helper(o,item)
 mod=layer_modifier(o,item)
 if mod:
  group=mod.node_group if mod.type=='NODES' else None;o.modifiers.remove(mod)
  if group and group.users==0:bpy.data.node_groups.remove(group)
 if helper:
  mesh=helper.data;bpy.data.objects.remove(helper,do_unlink=True)
  if mesh.users==0:bpy.data.meshes.remove(mesh)
 o.pop(item['property'],None)

def envelope_matrices(o,count):
 source=o.get('ox_region_original') if draft(o) else o.data
 if len(source.vertices)!=count:raise ValueError('Secondary shape storage currently requires unchanged modeling topology')
 result=[Matrix.Identity(3) for _ in range(count)]
 for mod in o.modifiers:
  stage=region(o,mod)
  if stage not in {'SHAPE','ANIMATION'}:continue
  if stage=='SHAPE' and any(layer_matches(mod,i) and not i['working'] for i in records(o)):continue
  if mod.type=='NODES' and any(layer_matches(mod,i) for i in records(o)):continue # additive point offsets
  visible=mod.show_viewport
  if draft(o):visible=json.loads(o['ox_region_modifier_states']).get(mod.name,[visible])[0]
  if not visible:continue
  if mod.type!='ARMATURE' or stage!='ANIMATION':raise ValueError('Secondary key inversion supports linear armature envelopes and additive regional edits; other deforms are retained for explicit review')
  rig=mod.object
  if not rig:continue
  if mod.use_deform_preserve_volume or mod.use_bone_envelopes or not mod.use_vertex_groups:raise ValueError('Secondary key inversion currently requires linear vertex-group skinning')
  pre=rig.matrix_world.inverted_safe()@o.matrix_world;post=o.matrix_world.inverted_safe()@rig.matrix_world
  bones={g.index:rig.pose.bones.get(g.name) for g in o.vertex_groups}
  mask=o.vertex_groups.get(mod.vertex_group) if mod.vertex_group else None
  for vertex in source.vertices:
   influences=[(bones[g.group],g.weight) for g in vertex.groups if bones.get(g.group) and bones[g.group].bone.use_deform and g.weight>0]
   total=sum(w for _,w in influences)
   if total<1e-12:continue
   blend=Matrix(((0.,0.,0.),(0.,0.,0.),(0.,0.,0.)))
   for bone,weight in influences:
    matrix=(post@bone.matrix@bone.bone.matrix_local.inverted_safe()@pre).to_3x3()
    for i in range(3):
     for j in range(3):blend[i][j]+=matrix[i][j]*weight/total
   factor=1.
   if mask:
    factor=next((g.weight for g in vertex.groups if g.group==mask.index),0.)
    if mod.invert_vertex_group:factor=1.-factor
   blend=blend*factor+Matrix.Identity(3)*(1.-factor)
   result[vertex.index]=blend@result[vertex.index]
 return result

def inverse_offsets(o,offsets):
 matrices=envelope_matrices(o,len(offsets));result=[]
 for matrix,offset in zip(matrices,offsets):
  if abs(matrix.determinant())<1e-8:raise ValueError('Cannot store a secondary key through a singular envelope transform')
  result.append(matrix.inverted()@offset)
 return result

def store(o,c,name,apply=False):
 kind={'MODELING':'SHAPE','ANIMATION':'SECONDARY'}.get(c.scene.openxsi_construction_mode,c.scene.openxsi_construction_mode)
 if c.scene.openxsi_construction_auto_update:
  target={'MODELING':'SHAPE','ANIMATION':'SECONDARY'}.get(c.scene.openxsi_construction_mode)
  if target:c.scene.openxsi_construction_mode=target
 commit(o,c);adopt(o)
 if kind not in {'SHAPE','SECONDARY'}:raise ValueError('Choose Shape Modeling or Secondary Shape Modeling before storing a shape')
 items=records(o);pending=[m for m in o.modifiers if region(o,m)==kind and not any(layer_matches(m,i) and not i['working'] for i in items)]
 if not name.strip():raise ValueError('Use a nonempty shape name')
 if any(i['name']==name and not i['working'] for i in items):raise ValueError('A stored shape already has that name')
 weights={i['property']:o.get(i['property'],0.) for i in items if i['region']==kind and not i['working']}
 before=None;after=None
 try:
  for prop in weights:o[prop]=0.
  after=capture(o,kind)
  visible=[(m,m.show_viewport) for m in pending]
  for m,_ in visible:m.show_viewport=False
  try:before=capture(o,kind)
  finally:
   for m,v in visible:m.show_viewport=v
  if len(before.vertices)!=len(after.vertices):raise ValueError('Shape storage requires a point-preserving deformation; topology-changing operators are retained')
  offsets=[v.co-before.vertices[i].co for i,v in enumerate(after.vertices)]
 finally:
  for prop,value in weights.items():o[prop]=value
  if before and before.users==0:bpy.data.meshes.remove(before)
  if after and after.users==0:bpy.data.meshes.remove(after)
 if kind=='SECONDARY':offsets=inverse_offsets(o,offsets)
 item=add_layer(o,'SHAPE',offsets,name,False)
 items_now=records(o)
 for record in items_now:
  if record['id']==item['id']:record['authored_region']=kind;item=record
 write(o,items_now)
 for m in pending:
  old=next((i for i in items if layer_matches(m,i)),None)
  if old:remove_layer(o,old)
  elif o.modifiers.get(m.name):o.modifiers.remove(m)
 write(o,[i for i in records(o) if not (i['region']==kind and i['working'])]);o[item['property']]=1. if apply else 0.
 if apply:o.keyframe_insert(data_path='["'+item['property']+'"]',frame=c.scene.frame_current)
 order(o);o.update_tag();return item

def mode_changed(scene,c):
 global BUSY
 if BUSY:return
 BUSY=True;previous=scene.get('ox_last_scene_mode','MODELING')
 try:
  o=c.object if c else None
  for other in list(scene.objects):
   if other!=o and draft(other):commit(other,c)
  if o and o.type=='MESH':
   was_edit=o.mode=='EDIT'
   if draft(o):commit(o,c)
   if scene.openxsi_construction_mode!='MODELING':adopt(o)
   if was_edit:
    if scene.openxsi_construction_mode!='MODELING':begin(o,c)
    if o.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')
   o['ox_last_region']=scene.openxsi_construction_mode
  elif o and o.type in {'CURVE','SURFACE','LATTICE'} and scene.openxsi_construction_mode!='MODELING':raise ValueError('Regional construction currently supports polygon meshes only')
  scene['ox_last_scene_mode']=scene.openxsi_construction_mode;scene.openxsi_construction_notice=''
 except (ValueError,RuntimeError) as error:
  scene.openxsi_construction_mode=previous;scene.openxsi_construction_notice=str(error)
 finally:BUSY=False

TOPOLOGY={'ARRAY','BEVEL','BOOLEAN','BUILD','DECIMATE','EDGE_SPLIT','EXPLODE','MASK','MIRROR','MULTIRES','REMESH','SCREW','SKIN','SOLIDIFY','SUBSURF','TRIANGULATE','WELD','WIREFRAME'}

def tag_new(o,m,kind,scene=None):
 if m.type=='NODES' and m.node_group and m.node_group.get('ox_fixed_region'):kind=m.node_group['ox_fixed_region']
 elif m.type=='ARMATURE':kind='ANIMATION'
 elif m.type in TOPOLOGY:kind='MODELING'
 mark(o,m,kind)
 if managed(o):order(o)
 elif o.type=='MESH':
  others=[x for x in o.modifiers if x!=m];levels=[ORDER.index(region(o,x)) for x in others]
  if levels==sorted(levels):
   target=next((i for i,x in enumerate(others) if ORDER.index(region(o,x))>ORDER.index(kind)),len(others))
   o.modifiers.move(list(o.modifiers).index(m),target)
 __import__('history_tools').insert_new(o,m)
 topology_warning=bool(records(o) and m.type in TOPOLOGY-{'TRIANGULATE'})
 if scene and topology_warning:scene.openxsi_construction_notice='Topology may invalidate indexed shapes. Use Construction History > Validate Topology Compatibility.'
 if scene and scene.openxsi_construction_auto_update and m.type in TOPOLOGY:
  expected=scene.openxsi_construction_mode;target='MODELING'
  def switch():
   try:
    if scene.openxsi_construction_auto_update and scene.openxsi_construction_mode==expected:
     scene.openxsi_construction_mode=target
     if topology_warning:scene.openxsi_construction_notice='Topology may invalidate indexed shapes. Use Construction History > Validate Topology Compatibility.'
   except ReferenceError:pass
   return None
  if expected!=target:bpy.app.timers.register(switch,first_interval=.01)

class RegionToggle(bpy.types.Operator):
 bl_idname='openxsi.region_toggle';bl_label='Regional Component Selection';bl_options={'REGISTER','UNDO'}
 @classmethod
 def poll(cls,c):
  return bool(c.area and c.area.type=='VIEW_3D' and c.object and c.object.type=='MESH' and c.scene.openxsi_construction_mode!='MODELING' and not __import__('layout_state').is_toolbar(c.area))
 def execute(self,c):
  return bpy.ops.openxsi.selection(mode='OBJECT' if c.mode=='EDIT_MESH' else {'POINT':'VERT','VERT':'VERT','EDGE':'EDGE','FACE':'FACE'}.get(c.scene.openxsi_selection_intent,'VERT'))
REGION_KEYS=[]

class RegionEdit(bpy.types.Operator):
 bl_idname='openxsi.region_edit';bl_label='Regional Edit';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['BEGIN','FINISH','CANCEL']])
 def execute(self,c):
  try:{'BEGIN':begin,'FINISH':commit,'CANCEL':cancel}[self.action](c.object,c)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}

@persistent
def before_save(*_):
 for o in list(bpy.context.scene.objects):
  if draft(o):commit(o,bpy.context)

@persistent
def loaded(*_):
 for o in list(bpy.context.scene.objects):
  if draft(o):
   try:commit(o,bpy.context)
   except (ValueError,RuntimeError):pass

def register():
 bpy.types.Scene.openxsi_construction_auto_update=bpy.props.BoolProperty(name='Update Construction Mode Automatically',default=True)
 bpy.types.Scene.openxsi_construction_notice=bpy.props.StringProperty(options={'SKIP_SAVE'})
 bpy.utils.register_class(RegionEdit);bpy.utils.register_class(RegionToggle)
 kc=bpy.context.window_manager.keyconfigs.addon
 if kc:
  for name in ['Object Mode','Mesh']:
   km=kc.keymaps.new(name=name,space_type='EMPTY');k=km.keymap_items.new('openxsi.region_toggle','TAB','PRESS',head=True);REGION_KEYS.append((km,k))
 bpy.app.handlers.save_pre.append(before_save);bpy.app.handlers.render_pre.append(before_save);bpy.app.handlers.load_post.append(loaded)
def unregister():
 for o in list(bpy.context.scene.objects):
  if draft(o):commit(o,bpy.context)
 for handlers,fn in [(bpy.app.handlers.save_pre,before_save),(bpy.app.handlers.render_pre,before_save),(bpy.app.handlers.load_post,loaded)]:
  if fn in handlers:handlers.remove(fn)
 for km,k in REGION_KEYS:km.keymap_items.remove(k)
 REGION_KEYS.clear();bpy.utils.unregister_class(RegionToggle)
 bpy.utils.unregister_class(RegionEdit);del bpy.types.Scene.openxsi_construction_notice;del bpy.types.Scene.openxsi_construction_auto_update
CACHE={}
def shape_choices(self,c):
 o=c.object;items=[i for i in records(o) if not i['working']] if o and managed(o) else []
 key=tuple((i['id'],i['name'],i['region']) for i in items)
 if key not in CACHE:CACHE[key]=[(i['id'],i['name'],LABELS[i['region']]) for i in items] or [('NONE','No stored shapes','')]
 return CACHE[key]

def draw_shapes(l,c,o):
 for kind in ['SHAPE','SECONDARY']:
  l.label(text=LABELS[kind])
  for item in records(o):
   if item.get('authored_region',item['region'])==kind:l.prop(o,'["'+item['property']+'"]',text=item['name']+(' (working)' if item['working'] else ''))
 row=l.row(align=True)
 for value,label in [(0,'Store Shape Key'),(1,'Store and Apply')]:
  op=row.operator('openxsi.animate',text=label);op.command='SHAPE_STORE';op.label=label;op.value=value
 if draft(o):l.operator('openxsi.region_edit',text='Cancel Regional Edit').action='CANCEL'

def shape_action(c,o,command,name):
 item=next((i for i in records(o) if not i['working'] and name in {i['name'],i['id']}),None)
 if not item:raise ValueError('Choose a stored regional shape')
 if command=='SHAPE_APPLY':
  commit(o,c);o[item['property']]=1.;o.keyframe_insert(data_path='["'+item['property']+'"]',frame=c.scene.frame_current)
 elif command=='SHAPE_SELECT':
  commit(o,c);c.scene.openxsi_construction_mode=item.get('authored_region',item['region']);old=o[item['property']];o[item['property']]=0.
  try:begin(o,c)
  finally:o[item['property']]=old
  helper=layer_helper(o,item)
  if not helper or len(helper.data.vertices)!=len(o.data.vertices):
   cancel(o,c);raise ValueError('Shape topology differs from its current input')
  matrices=envelope_matrices(o,len(o.data.vertices)) if item.get('authored_region')=='SECONDARY' else None
  for i,(p,delta) in enumerate(zip(o.data.vertices,helper.data.vertices)):p.co+=(matrices[i]@delta.co if matrices else delta.co)
  o['ox_edit_replace']=item['id'];o['ox_edit_weight_before']=old
 elif command=='SHAPE_REPLACE':
  if not draft(o) or o.get('ox_edit_replace')!=item['id']:raise ValueError('Select this shape for editing before replacing it')
  commit(o,c)
 return {'FINISHED'}

