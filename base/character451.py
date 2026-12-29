"""Procedural host guides/armatures. Native XSI rigs, solvers and asset fidelity differ."""
import bpy,json,math
from mathutils import Vector,Matrix
from pathlib import Path
ANCHORS=json.loads(Path(__file__).with_name("biped-anchors451.json").read_text(encoding="utf-8"))

def local(obj):
 if not obj or obj.library or obj.override_library or obj.data and (obj.data.library or obj.data.override_library):raise ValueError('Choose local editable objects')

def select(c,obj):
 for other in c.selected_objects:other.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj

def definition(kind='BIPED',complete=False,female=False):
 # Coordinates are host X right, Y forward, Z up, normalized to a two-unit figure.
 joints={'Root':((0,0,1),None),'Spine':((0,0,1.25),'Root'),'Chest':((0,0,1.55),'Spine'),'Neck':((0,0,1.72),'Chest'),'Head':((0,0,1.9),'Neck')}
 if kind=='QUAD':joints={'Root':((0,-.5,.9),None),'Spine':((0,0,.95),'Root'),'Chest':((0,.65,1.05),'Spine'),'Neck':((0,.9,1.25),'Chest'),'Head':((0,1.15,1.3),'Neck'),'Tail':((0,-.9,1.),'Root')}
 for side,sign in [('L',1),('R',-1)]:
  width=.19 if female else .23
  joints.update({f'Hip.{side}':((sign*width,0,1),'Root'),f'Knee.{side}':((sign*width,.06,.56),f'Hip.{side}'),f'Ankle.{side}':((sign*width,0,.12),f'Knee.{side}'),f'Toe.{side}':((sign*width,.23,.08),f'Ankle.{side}')})
  if kind=='DOG':joints[f'Hock.{side}']=((sign*width,-.12,.28),f'Knee.{side}');joints[f'Ankle.{side}']=((sign*width,0,.12),f'Hock.{side}')
  if kind=='QUAD':
   for prefix,y,parent in [('Back',-.5,'Root'),('Front',.65,'Chest')]:
    joints[f'{prefix}Hip.{side}']=((sign*.25,y,.9),parent);joints[f'{prefix}Knee.{side}']=((sign*.25,y+.1,.5),f'{prefix}Hip.{side}');joints[f'{prefix}Foot.{side}']=((sign*.25,y,.08),f'{prefix}Knee.{side}')
   for name in [f'Hip.{side}',f'Knee.{side}',f'Ankle.{side}',f'Toe.{side}']:joints.pop(name,None)
  else:
   joints.update({f'Shoulder.{side}':((sign*.25,0,1.55),'Chest'),f'Elbow.{side}':((sign*.6,-.04,1.5),f'Shoulder.{side}'),f'Wrist.{side}':((sign*.9,0,1.48),f'Elbow.{side}')})
   if complete:
    for finger in range(5):
     parent=f'Wrist.{side}'
     for segment in range(3):
      name=f'Finger{finger+1}_{segment+1}.{side}';joints[name]=((sign*(.95+.045*segment),(finger-2)*.035,1.48),parent);parent=name
 if kind=='BIPED':
  for name,(position,parent) in list(joints.items()):
   anchor=ANCHORS['anchors'].get(name)
   if anchor:
    x,y,z=anchor['native_position'];point=Vector((x,-z,y))*.1
    if female:point.x*=.85
    joints[name]=(tuple(point),parent)
 return joints

def create_guide(c,kind='BIPED',height=2,complete=False,female=False):
 if c.mode!='OBJECT' or not math.isfinite(height) or not .1<=height<=100:raise ValueError('Use Object mode and a height from .1 to 100')
 root=bpy.data.objects.new(kind+' Guide',None);c.collection.objects.link(root);root.location=c.scene.cursor.location;root.empty_display_type='PLAIN_AXES';root['openxsi_guide451']=kind;root['guide_height']=height
 joints=definition(kind,complete,female);objects={}
 for name,(position,parent) in joints.items():
  obj=bpy.data.objects.new(name,None);c.collection.objects.link(obj);obj.parent=root;obj.location=Vector(position)*(height/2);obj.empty_display_type='SPHERE';obj.empty_display_size=height*.025;obj['guide_owner451']=root;obj['guide_joint451']=name;obj['guide_parent451']=parent or '';objects[name]=obj
 root['guide_joints451']=json.dumps(list(joints));select(c,root);c.view_layer.update();return root

def guide_data(root):
 bpy.context.view_layer.update();local(root)
 if not root.get('openxsi_guide451'):raise ValueError('Choose a managed character guide root')
 nodes={o['guide_joint451']:o for o in bpy.data.objects if o.get('guide_owner451')==root and o.get('guide_joint451')};names=json.loads(root['guide_joints451'])
 if set(nodes)!=set(names) or len(nodes)>256:raise ValueError('Guide joint membership changed or exceeds 256')
 result={}
 for name in names:
  obj=nodes[name];local(obj);point=obj.matrix_world.translation
  if not all(math.isfinite(v) for v in point):raise ValueError('Guide contains nonfinite positions')
  parent=obj.get('guide_parent451','') or None
  if parent and parent not in nodes:raise ValueError('Guide parent is missing')
  result[name]=(point.copy(),parent)
 for name in result:
  seen=set();current=name
  while current:
   if current in seen:raise ValueError('Guide parent cycle is unsupported')
   seen.add(current);current=result[current][1]
 return result

def create_rig(c,root,controls=True):
 if c.mode!='OBJECT':raise ValueError('Use Object mode')
 joints=guide_data(root)
 for name,(point,parent) in joints.items():
  children=[p for p,par in joints.values() if par==name]
  if children and (children[0]-point).length<1e-6:raise ValueError('Collapsed guide segment '+name)
 origin=root.matrix_world.translation;data=bpy.data.armatures.new('Character Skeleton');rig=bpy.data.objects.new(root.name.replace('Guide','Rig' if controls else 'Skeleton'),data);c.collection.objects.link(rig);rig.location=origin;select(c,rig);bpy.ops.object.mode_set(mode='EDIT');bones={}
 try:
  for name,(point,parent) in joints.items():
   children=[p for p,par in joints.values() if par==name];tail=children[0] if children else point+Vector((0,0,max(.02,root['guide_height']*.04)))
   if (tail-point).length<1e-6:raise ValueError('Guide contains collapsed bone '+name)
   b=data.edit_bones.new(name);b.head=point-origin;b.tail=tail-origin;bones[name]=b
  for name,(point,parent) in joints.items():
   if parent:bones[name].parent=bones[parent]
 finally:bpy.ops.object.mode_set(mode='OBJECT')
 rig.show_in_front=True;rig['openxsi_character451']=root['openxsi_guide451'];rig['character_guide451']=root
 if controls:
  for bone in rig.pose.bones:
   name=bone.name
   if not (name.startswith('Ankle.') or 'Foot.' in name or name.startswith('Wrist.')):continue
   parent=bone.parent
   if not parent:continue
   control=bpy.data.objects.new('CTRL '+name,None);c.collection.objects.link(control);control.empty_display_type='CUBE';control.empty_display_size=root['guide_height']*.055;control.location=rig.matrix_world@parent.tail;control['character_owner451']=rig
   pole=bpy.data.objects.new('POLE '+name,None);c.collection.objects.link(pole);pole.empty_display_type='CIRCLE';pole.empty_display_size=root['guide_height']*.04;pole.location=rig.matrix_world@parent.head+Vector((0,root['guide_height']*.35,0));pole['character_owner451']=rig
   ik=parent.constraints.new('IK');ik.name='OpenXSI Limb IK';ik.target=control;ik.pole_target=pole;ik.chain_count=2;ik.use_stretch=False
 select(c,rig);return rig

def hierarchy(c,root):
 joints=guide_data(root);objects={}
 for name,(position,parent) in joints.items():
  obj=bpy.data.objects.new(name+' Hierarchy',None);c.collection.objects.link(obj);obj.matrix_world.translation=position;objects[name]=obj
 for name,(position,parent) in joints.items():
  if parent:matrix=objects[name].matrix_world.copy();objects[name].parent=objects[parent];objects[name].matrix_world=matrix
 select(c,objects[next(iter(joints))]);return list(objects.values())

def external_constraints(root):
 scope={root,*root.children_recursive};out=[]
 for obj in scope:
  for constraint in obj.constraints:
   ref=getattr(constraint,'target',None)
   if ref and ref not in scope:out.append((obj,constraint))
  if obj.type=='ARMATURE':
   for bone in obj.pose.bones:
    for constraint in bone.constraints:
     ref=getattr(constraint,'target',None)
     if ref and ref not in scope and ref.get('character_owner451')!=obj:out.append((bone,constraint))
 return out

def character(c,label,op):
 if c.mode!='OBJECT':raise ValueError('Use Object mode')
 if label in {'Biped Guide','Biped Dog Leg Guide','Quadruped Guide'}:return create_guide(c,{'Biped Guide':'BIPED','Biped Dog Leg Guide':'DOG','Quadruped Guide':'QUAD'}[label],op.height)
 if label.startswith('Rig from '):
  root=c.object;expected='DOG' if 'Dog Leg' in label else 'QUAD' if 'Quadruped' in label else 'BIPED'
  if not root or root.get('openxsi_guide451')!=expected:raise ValueError('Choose the matching managed guide root')
  return create_rig(c,root,True)
 if label=='Hierarchy from Guide':return hierarchy(c,c.object)
 obj=c.object;local(obj)
 if label in {'Center of Gravity','Left Foot','Right Foot'}:
  if obj.type!='ARMATURE':raise ValueError('Choose an armature')
  bone=op.bone or ('Root' if label=='Center of Gravity' else 'Ankle.L' if label=='Left Foot' else 'Ankle.R')
  if bone not in obj.pose.bones:raise ValueError('Choose an existing pose bone')
  obj['character_tag_'+label]=bone;return obj
 if label in {'Activate','Deactivate','Remove','Select'}:
  found=external_constraints(obj)
  if not found:raise ValueError('No constraints target objects outside this hierarchy')
  if label=='Select':
   targets={con.target for _,con in found}
   if any(o.name not in c.view_layer.objects or o.hide_select or o.hide_get() for o in targets):raise ValueError('External constraint targets must be selectable in the current view layer')
   for other in c.selected_objects:other.select_set(False)
   for other in targets:other.select_set(True)
   c.view_layer.objects.active=next(iter(targets))
  else:
   for owner,con in found:local(owner.id_data)
   for owner,con in found:
    if label=='Remove':owner.constraints.remove(con)
    else:con.mute=label=='Deactivate'
  return obj
 if label=='Biped - Define Step Marks':
  if obj.type!='ARMATURE':raise ValueError('Choose an armature with tagged feet')
  tags=[obj.get('character_tag_'+n) for n in ['Left Foot','Right Foot']]
  if any(not name or name not in obj.pose.bones for name in tags):raise ValueError('Tag Left Foot and Right Foot before sampling steps')
  if op.end<op.start or op.end-op.start>256:raise ValueError('Use at most 257 frames')
  frame=c.scene.frame_current;created=[]
  try:
   for f in range(op.start,op.end+1,op.step):
    c.scene.frame_set(f)
    for name in tags:
     point=obj.matrix_world@obj.pose.bones[name].head
     marker=bpy.data.objects.new('Step '+name+' '+str(f),None);c.collection.objects.link(marker);marker.location=point;marker.empty_display_type='CIRCLE';marker.empty_display_size=.1;marker['step_frame451']=f;marker['step_rig451']=obj;created.append(marker)
  finally:c.scene.frame_set(frame)
  return created
 if label=='Biped - Deform Motion':
  if obj.type!='ARMATURE' or not obj.animation_data or not obj.animation_data.action:raise ValueError('Choose an armature with an object action')
  rootname=obj.get('character_tag_Center of Gravity','Root');bone=obj.pose.bones.get(rootname)
  if not bone:raise ValueError('Tag a center-of-gravity bone')
  import action451
  slot=obj.animation_data.action_slot
  if not any(fc.data_path==bone.path_from_id('location') for fc in action451.curves(obj.animation_data.action,slot)):raise ValueError('Tagged root has no location F-curves')
  copied=obj.animation_data.action.copy();copied.name+=' Motion Offset'
  curves=action451.curves(copied,slot)
  path=bone.path_from_id('location');found=[fc for fc in curves if fc.data_path==path]
  if not found:raise ValueError('Tagged root has no location F-curves')
  for fc in found:
   offset=op.offset[fc.array_index]
   for key in fc.keyframe_points:key.co.y+=offset;key.handle_left.y+=offset;key.handle_right.y+=offset
  obj.animation_data.action=copied
  if slot:obj.animation_data.action_slot=next(s for s in copied.slots if s.identifier==slot.identifier)
  return copied
 raise ValueError('Unknown character operation')
