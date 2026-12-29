import bpy,math,json
from mathutils import Vector,Matrix
import animate_expansion as a

def clean():
 c=bpy.context
 if c.object and c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
 for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
 c.scene.frame_set(1);c.scene.frame_start=1;c.scene.frame_end=3

def select(o):
 for x in bpy.context.selected_objects:x.select_set(False)
 o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.context.view_layer.update()

def cube():bpy.ops.mesh.primitive_cube_add();return bpy.context.object

def animation(o):
 o.location.x=2.;o.keyframe_insert(data_path='location',index=0,frame=1);o.location.x=6.;o.keyframe_insert(data_path='location',index=0,frame=3)
 for f in a.curves(o):
  for k in f.keyframe_points:k.interpolation='LINEAR'
 bpy.context.scene.frame_set(1)

def curve():
 data=bpy.data.curves.new('Path','CURVE');data.dimensions='3D';s=data.splines.new('POLY');s.points.add(2)
 for q,co in zip(s.points,[(0,0,0,1),(0,0,2,1),(0,0,4,1)]):q.co=co
 o=bpy.data.objects.new('Path',data);bpy.context.collection.objects.link(o);return o

def armature():
 bpy.ops.object.armature_add(enter_editmode=True);o=bpy.context.object;b=o.data.edit_bones[0];b.name='Root';b.tail=(0,0,2);child=o.data.edit_bones.new('Tip');child.head=b.tail;child.tail=(0,0,4);child.parent=b;child.use_connect=True;bpy.ops.object.mode_set(mode='OBJECT');return o

def params(s):return dict(a.DEFAULTS,name='Test',start=1,end=3,paths='location[0]',keyable='location[0],scale[0]',source_path='location[0]',destination='location[1]',count=2)

def fixture(s):
 clean();p=params(s);action=s['action'];o=cube()
 if action in {'PROXY_NEW','EXPR_NEW','EXPR_EDIT'}:
  source=cube();source.name='Source';source.location.x=3;select(o);p['source']=source.name
  if action=='EXPR_EDIT':a.execute(bpy.context,dict(action='EXPR_NEW'),p)
 if action=='PROXY_REMOVE':
  source=cube();source.name='Source';select(o);p['source']=source.name;a.execute(bpy.context,dict(action='PROXY_NEW'),p)
 if action=='SET_EDIT':a.execute(bpy.context,dict(action='SET_NEW'),p);p['value']=.25
 if action in {'STORE','BRACKET','PATH_CONVERT','PLOT'}:animation(o)
 if action in {'TRAJECTORY','CHAIN_CURVE'}:
  path=curve();p['source']=path.name
  if action=='CHAIN_CURVE':select(path);o=path
  else:select(o)
 if action in {'PATH_KEY','PATH_LOCKED','PATH_RETIME'}:
  path=curve();select(o);q=o.constraints.new('FOLLOW_PATH');q.target=path;q.use_fixed_location=True
  if action=='PATH_RETIME':
   q.offset_factor=.1;q.keyframe_insert(data_path='offset_factor',frame=1);q.offset_factor=.9;q.keyframe_insert(data_path='offset_factor',frame=3);p.update(time_scale=2.,time_offset=1.)
 if action in {'POSE_STORE','POSE_APPLY','LIMIT_MIN','LIMIT_MAX','CHAIN_REPORT','CONTROL_SPLINES','SYMMETRY'}:
  clean();o=armature();o.pose.bones['Root'].rotation_mode='XYZ';o.pose.bones['Root'].rotation_euler.x=.4
  if action=='POSE_APPLY':a.execute(bpy.context,dict(action='POSE_STORE'),p);o.pose.bones['Root'].rotation_euler.x=.8
  if action.startswith('LIMIT_'):
   bpy.ops.object.mode_set(mode='POSE')
   for b in o.pose.bones:b.select=True
   p['angle']=-.4 if action=='LIMIT_MIN' else .7
 if action=='NEUTRAL_REMOVE':o.location=(2,3,4);bpy.context.view_layer.update();a.execute(bpy.context,dict(action='NEUTRAL_SET'),p);bpy.context.view_layer.update()
 if action.startswith('WEIGHT_') or action=='SHAPE_MASK':
  g=o.vertex_groups.new(name='Group');g.add([0],1.,'REPLACE');p['group']=g.name
  for v in o.data.vertices:v.select=True
 if action=='DEFORMER_SELECT':
  mesh=o;arm=armature();select(mesh);o=mesh;mod=mesh.modifiers.new('Armature','ARMATURE');mod.object=arm
 if action=='SHAPE_MASK' or action=='PLOT' and s['scope']=='SHAPE':
  o.shape_key_add(name='Basis');key=o.shape_key_add(name='Smile');o.active_shape_key_index=1
  if action=='PLOT':key.value=0;key.keyframe_insert(data_path='value',frame=1);key.value=1;key.keyframe_insert(data_path='value',frame=3);bpy.context.scene.frame_set(1)
 bpy.context.view_layer.update();return o,p

