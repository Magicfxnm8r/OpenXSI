"""Bounded Animate counterparts for Blender 5.2. Native parity is not implied."""
import bpy,json,math,re,random
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.anim_utils import action_ensure_channelbag_for_slot
SPECS=json.loads(Path(__file__).with_name('animate-expansion.json').read_text())
ROUTES={s['path']:s for s in SPECS}
DEFAULTS=dict(name='Animation',parameter='Value',value=0.,paths='location[0]',keyable='location,rotation_euler,scale',source='',source_path='location[0]',destination='location[1]',factor=1.,offset=0.,seed=0,low=0.,high=1.,start=1,end=20,step=1,count=8,axis='X',angle=0.,iterations=1,strength=.5,group='',weight=.5,time_scale=1.,time_offset=0.)
REPORT='openxsi_animate_report';SETS='openxsi_parameter_sets';PROXIES='openxsi_parameter_proxies';POSES='openxsi_skeleton_poses';TEMPLATES='openxsi_animation_templates'

def install(m):
 for path,s in ROUTES.items():m.COMMANDS[path]=('openxsi.animate_expand',dict(command=path));m.NOTES[path]=s['note']

def editable(o):return bool(o and not o.library and not o.override_library and (not o.data or not o.data.library))
def available(action,c):
 o=c.object
 if not editable(o) or c.mode not in {'OBJECT','POSE'}:return False
 if action in {'POSE_STORE','POSE_APPLY','LIMIT_MIN','LIMIT_MAX','CHAIN_REPORT','CONTROL_SPLINES','SYMMETRY'}:
  return o.type=='ARMATURE' and (action not in {'LIMIT_MIN','LIMIT_MAX'} or c.mode=='POSE' and bool(c.selected_pose_bones))
 if c.mode!='OBJECT':return False
 if action=='CHAIN_CURVE':return o.type=='CURVE'
 if action.startswith('WEIGHT_') or action in {'DEFORMER_SELECT','SHAPE_MASK'}:return o.type=='MESH'
 return True

def load(owner,key,default):
 raw=owner.get(key)
 if raw is None:return default
 try:
  result=json.loads(raw)
  if not isinstance(result,type(default)):raise ValueError('Unexpected metadata type')
  return result
 except (ValueError,TypeError):raise ValueError('Invalid stored '+key+' data; preserve it for inspection')
def put(owner,key,value):owner[key]=json.dumps(value,allow_nan=False)
def valid_name(name):
 if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_ ]{0,62}',name) or name.startswith('openxsi_'):raise ValueError('Use a name starting with a letter, at most 63 characters; openxsi_ is reserved')
 return name

def channel(token,o):
 token=token.strip();match=re.fullmatch(r'(.+)\[(\d+)\]',token);path=match[1] if match else token;index=int(match[2]) if match else None
 try:v=o.path_resolve(path)
 except (ValueError,TypeError):raise ValueError('Parameter path not found: '+token)
 if isinstance(v,bool):raise ValueError('Use numeric float/int parameters, not booleans')
 if isinstance(v,(int,float)):
  if index is not None:raise ValueError('Scalar parameters do not take an array index')
  out=[(path,0)]
 else:
  try:out=[(path,i) for i in (range(len(v)) if index is None else [index]) if 0<=i<len(v) and isinstance(v[i],(int,float)) and not isinstance(v[i],bool)]
  except (TypeError,IndexError):out=[]
  if not out or (index is not None and len(out)!=1):raise ValueError('Use a numeric scalar or a valid array component: '+token)
 for ch in out:
  if not math.isfinite(read(o,ch)):raise ValueError('Parameter is not finite')
 return out

def channels(o,text):
 result=[]
 for token in text.split(','):
  if not token.strip():continue
  for ch in channel(token,o):
   if ch not in result:result.append(ch)
 if not result or len(result)>256:raise ValueError('Specify 1–256 numeric parameter components')
 return result

def read(o,ch):
 v=o.path_resolve(ch[0]);return float(v if isinstance(v,(float,int)) else v[ch[1]])
def access(o,path):
 m=re.fullmatch(r'(.*)\["([^"\\]+)"\]',path)
 if m:return (o.path_resolve(m[1]) if m[1] else o),'["'+m[2]+'"]',m[2],True
 owner,sep,key=path.rpartition('.');return (o.path_resolve(owner) if sep else o),key,key,False

def writable(o,ch):
 owner,prop,key,custom=access(o,ch[0]);v=o.path_resolve(ch[0])
 if not custom and owner.is_property_readonly(prop):raise ValueError('Read-only parameter: '+ch[0])
 if isinstance(v,int) and not isinstance(v,bool):raise ValueError('This edit requires float parameters')
 if o.animation_data and any(d.data_path==ch[0] and d.array_index==ch[1] for d in o.animation_data.drivers):raise ValueError('Driven parameter cannot be edited directly')

def write(o,ch,value):
 v=o.path_resolve(ch[0])
 if isinstance(v,(int,float)):
  owner,prop,key,custom=access(o,ch[0])
  if custom:owner[key]=value
  else:setattr(owner,key,value)
 else:v[ch[1]]=value

def curves(o):
 a=o.animation_data
 if not a or not a.action or not a.action_slot:return []
 result=[]
 for layer in a.action.layers:
  for strip in layer.strips:
   if strip.type=='KEYFRAME':
    bag=strip.channelbag(a.action_slot)
    if bag:result.extend(bag.fcurves)
 return result

def new_action(o,name):
 a=bpy.data.actions.new(name);slot=a.slots.new(o.id_type,o.name);bag=action_ensure_channelbag_for_slot(a,slot);a.use_fake_user=True;return a,slot,bag

def sample_frames(p):
 if p['start']>p['end'] or p['step']<1:raise ValueError('Choose an increasing frame range and positive step')
 frames=list(range(p['start'],p['end']+1,p['step']))
 if frames[-1]!=p['end']:frames.append(p['end'])
 if len(frames)>2000:raise ValueError('At most 2,000 samples per operation')
 return frames

def action_store(o,s,p):
 scope=s['scope'];mode=s['mode'];selected=channels(o,p['paths'] if scope=='MARKED' else (p['keyable'] if scope=='KEYABLE' else 'location,'+('rotation_quaternion' if o.rotation_mode=='QUATERNION' else 'rotation_axis_angle' if o.rotation_mode=='AXIS_ANGLE' else 'rotation_euler')+',scale')) if scope!='ANIMATED' else [(f.data_path,f.array_index) for f in curves(o)]
 source={(f.data_path,f.array_index):f for f in curves(o)}
 if mode=='CURVES':selected=[ch for ch in selected if ch in source]
 if not selected:raise ValueError('No matching animated channels')
 values={ch:read(o,ch) for ch in selected};a,slot,bag=new_action(o,p['name'])
 try:
  for ch in selected:
   if mode!='CURRENT' and ch in source:bag.fcurves.new_from_fcurve(source[ch]);continue
   f=bag.fcurves.new(ch[0],index=ch[1]);k=f.keyframe_points.insert(bpy.context.scene.frame_current,values[ch]);k.interpolation='CONSTANT';f.update()
  put(a,'openxsi_stored_channels',[list(ch) for ch in selected]);return a
 except Exception:
  bpy.data.actions.remove(a);raise

def motion_curve(c,o,p):
 frames=sample_frames(p);frame=c.scene.frame_current;sub=c.scene.frame_subframe;points=[]
 if len(frames)<2:raise ValueError('A motion curve requires at least two samples')
 try:
  for f in frames:c.scene.frame_set(f);points.append(tuple(o.evaluated_get(c.evaluated_depsgraph_get()).matrix_world.translation))
 finally:c.scene.frame_set(frame,subframe=sub)
 data=bpy.data.curves.new(p['name'],'CURVE');data.dimensions='3D';s=data.splines.new('POLY');s.points.add(len(points)-1)
 for q,co in zip(s.points,points):q.co=(*co,1)
 out=bpy.data.objects.new(p['name'],data);c.collection.objects.link(out);out['openxsi_motion_source']=o;put(out,'openxsi_sample_frames',frames);return out

def plot(c,o,s,p):
 if s['scope']=='CURVE':return motion_curve(c,o,p)
 target=o
 if s['scope']=='SHAPE':
  if o.type!='MESH' or not o.data.shape_keys or not o.data.shape_keys.use_relative:raise ValueError('Select a mesh with relative shape keys')
  target=o.data.shape_keys;selected=[(k.path_from_id('value'),0) for k in target.key_blocks if k!=target.reference_key]
 else:selected=channels(o,p['paths'] if s['scope']=='MARKED' else p['keyable'])
 if not selected:raise ValueError('No channels to plot')
 frames=sample_frames(p)
 if len(frames)*len(selected)>100000:raise ValueError('Plot is limited to 100,000 channel samples')
 frame=c.scene.frame_current;sub=c.scene.frame_subframe;values=[]
 try:
  for f in frames:
   c.scene.frame_set(f);values.append([read(target,ch) for ch in selected])
 finally:c.scene.frame_set(frame,subframe=sub)
 a,slot,bag=new_action(target,p['name'])
 try:
  for i,ch in enumerate(selected):
   fc=bag.fcurves.new(ch[0],index=ch[1]);fc.keyframe_points.add(len(frames))
   for k,f,row in zip(fc.keyframe_points,frames,values):k.co=(f,row[i]);k.interpolation='LINEAR'
   fc.update()
  a['openxsi_plotted_for']=target.name;return a
 except Exception:bpy.data.actions.remove(a);raise

def path_constraint(o):
 items=[x for x in o.constraints if x.type=='FOLLOW_PATH']
 if len(items)!=1 or not items[0].target or items[0].target.type!='CURVE' or not items[0].use_fixed_location:raise ValueError('Use exactly one fixed-position Follow Path constraint')
 return items[0]

def pose_bones(c):
 bones=list(c.selected_pose_bones or [])
 if not bones:raise ValueError('Select pose bones in Pose mode')
 return bones

def weights(o):return [{g.group:g.weight for g in v.groups} for v in o.data.vertices]
def apply_weights(o,values):
 for g in o.vertex_groups:
  if g.lock_weight:continue
  ids=[v.index for v in o.data.vertices if any(q.group==g.index for q in v.groups)]
  if ids:g.remove(ids)
  for i,row in enumerate(values):
   if row.get(g.index,0)>1e-8:g.add([i],min(1.,max(0.,row[g.index])),'REPLACE')

def execute(c,s,p):
 o=c.object;action=s['action']
 if not available(action,c):raise ValueError('Select a supported editable object and mode')
 if any(isinstance(v,float) and not math.isfinite(v) for v in p.values()):raise ValueError('Settings must be finite')
 if action=='SET_NEW':
  name=valid_name(p['name']);param=valid_name(p['parameter']);sets=load(o,SETS,[])
  if name in o:raise ValueError('Property name already exists')
  o[name]={param:p['value']};sets.append(name);put(o,SETS,sets);return name
 if action=='SET_EDIT':
  sets=load(o,SETS,[]);proxies=load(o,PROXIES,{})
  if p['name'] in sets:
   name=p['name'];param=p['parameter']
   if name not in o or param not in o[name]:raise ValueError('Choose an existing set and parameter')
   target=o;ch=channels(o,json.dumps(name).join(['[',']'])+'['+json.dumps(param)+']')
  elif p['name'] in proxies:
   ref=proxies[p['name']];target=o.get(ref['ref'])
   if not editable(target):raise ValueError('Proxy source is missing or read-only')
   ch=[(ref['path'],ref['index'])];read(target,ch[0])
  else:raise ValueError('Choose a recorded set or proxy name')
  if len(ch)!=1:raise ValueError('Choose one numeric component')
  writable(target,ch[0]);write(target,ch[0],p['value']);target.update_tag();return p['value']
 if action in {'PROXY_NEW','EXPR_NEW','EXPR_EDIT'}:
  source=c.scene.objects.get(p['source'])
  if not source or not editable(source):raise ValueError('Choose an editable source object in this scene')
  src=channels(source,p['source_path'])
  if len(src)!=1:raise ValueError('Choose one source component')
  if action=='PROXY_NEW':
   name=valid_name(p['name']);proxies=load(o,PROXIES,{})
   if name in proxies:raise ValueError('Proxy already exists')
   # An ID property holds the source itself so object renames remain safe.
   ref='openxsi_proxy_'+name.replace(' ','_')
   if ref in o:raise ValueError('Proxy reference name is already used')
   proxies[name]=dict(ref=ref,path=src[0][0],index=src[0][1]);o[ref]=source;put(o,PROXIES,proxies);return name
  dest=channels(o,p['destination'])
  if len(dest)!=1:raise ValueError('Choose one destination component')
  ch=dest[0];writable_dest=not o.animation_data or not any(f.data_path==ch[0] and f.array_index==ch[1] for f in curves(o))
  if not writable_dest:raise ValueError('Destination has keyed animation; preserve it first')
  if source==o:raise ValueError('Use another source object to avoid self dependency')
  # Refuse dependency chains involving either object, including indirect parents/drivers/constraints.
  def depends(node,target,seen):
   if node==target:return True
   if node in seen:return False
   seen.add(node);refs=[node.parent] if node.parent else []
   refs.extend(x.target for x in node.constraints if hasattr(x,'target') and x.target)
   if node.animation_data:
    refs.extend(t.id for f in node.animation_data.drivers for v in f.driver.variables for t in v.targets if isinstance(t.id,bpy.types.Object))
   return any(depends(x,target,seen) for x in refs)
  if depends(source,o,set()):raise ValueError('Source dependency would create a cycle')
  existing=next((f for f in (o.animation_data.drivers if o.animation_data else []) if f.data_path==ch[0] and f.array_index==ch[1]),None)
  owned=load(o,'openxsi_affine_drivers',[]);key=[ch[0],ch[1]]
  if existing and (action=='EXPR_NEW' or key not in owned):raise ValueError('Existing driver is protected')
  if action=='EXPR_EDIT' and not existing:raise ValueError('Choose an existing OpenXSI affine destination')
  owner,prop,k,custom=access(o,ch[0])
  if not custom and owner.is_property_readonly(prop):raise ValueError('Read-only destination')
  v=o.path_resolve(ch[0]);fc=o.driver_add(ch[0],ch[1]) if not isinstance(v,(int,float)) else o.driver_add(ch[0]);driver=fc.driver;driver.type='SCRIPTED'
  while driver.variables:driver.variables.remove(driver.variables[0])
  variable=driver.variables.new();variable.name='source';variable.type='SINGLE_PROP';variable.targets[0].id=source;sv=source.path_resolve(src[0][0]);variable.targets[0].data_path=src[0][0]+('['+str(src[0][1])+']' if not isinstance(sv,(int,float)) else '')
  driver.expression=repr(p['factor'])+' * source + '+repr(p['offset'])
  if key not in owned:owned.append(key)
  put(o,'openxsi_affine_drivers',owned);o.update_tag();return driver.expression
 if action=='PROXY_REMOVE':
  proxies=load(o,PROXIES,{})
  if p['name'] not in proxies:raise ValueError('Proxy not found')
  ref=proxies.pop(p['name'])['ref'];put(o,PROXIES,proxies)
  if ref in o:del o[ref]
  return p['name']
 if action=='RANDOM':
  selected=channels(o,p['paths'])
  for ch in selected:writable(o,ch)
  if p['low']>p['high']:raise ValueError('Minimum must not exceed maximum')
  rng=random.Random(p['seed']);old={ch:read(o,ch) for ch in selected};values={}
  for ch,v in old.items():
   amount=s['amount'];lo,hi=(v-abs(v)*amount,v+abs(v)*amount) if s['relative'] else (p['low'],p['low']+(p['high']-p['low'])*amount)
   values[ch]=rng.uniform(lo,hi)
  try:
   for ch,v in values.items():write(o,ch,v)
  except Exception:
   for ch,v in old.items():write(o,ch,v)
   raise
  return list(values.values())
 if action=='BRACKET':
  selected=channels(o,p['paths']);frames=sample_frames(p);frame=c.scene.frame_current;sub=c.scene.frame_subframe;rows=[]
  if len(frames)*len(selected)>100000:raise ValueError('At most 100,000 samples')
  try:
   for f in frames:c.scene.frame_set(f);rows.append([read(o,ch) for ch in selected])
  finally:c.scene.frame_set(frame,subframe=sub)
  return [dict(path=ch[0],index=ch[1],minimum=min(row[i] for row in rows),maximum=max(row[i] for row in rows),samples=len(rows)) for i,ch in enumerate(selected)]
 if action=='STORE':return action_store(o,s,p)
 if action=='TEMPLATE':
  name=valid_name(p['name']);templates=load(o,TEMPLATES,{})
  if name in templates:raise ValueError('Template already exists')
  empty=s['kind'].endswith('EMPTY');chs=[] if empty else channels(o,p['paths']);record=dict(kind=s['kind'],channels=[dict(path=ch[0],index=ch[1],**({'value':read(o,ch)} if s['kind']=='VALUE' else {})) for ch in chs]);templates[name]=record;put(o,TEMPLATES,templates);return record
 if action=='TRAJECTORY':
  target=c.scene.objects.get(p['source'])
  if not target or target.type!='CURVE' or target==o or target.parent==o:raise ValueError('Choose a different curve not parented to the object')
  q=o.constraints.new('FOLLOW_PATH');q.target=target;q.use_fixed_location=True;q.use_curve_follow=False;q.name='OpenXSI Trajectory';return q.name
 if action in {'PATH_KEY','PATH_LOCKED','PATH_RETIME'}:
  q=path_constraint(o);path=q.path_from_id('offset_factor')
  if action=='PATH_RETIME':
   if p['time_scale']<=0:raise ValueError('Time scale must be positive')
   f=next((f for f in curves(o) if f.data_path==path),None)
   if not f or not f.keyframe_points:raise ValueError('Path has no active-slot Offset Factor keys')
   # Copy-on-write protects shared actions/slots.
   ad=o.animation_data;oldslot=ad.action_slot;copied=ad.action.copy();ad.action=copied;ad.action_slot=next(x for x in copied.slots if x.identifier==oldslot.identifier)
   f=next(f for f in curves(o) if f.data_path==path)
   for k in f.keyframe_points:
    for co in [k.co,k.handle_left,k.handle_right]:co.x=(co.x-p['start'])*p['time_scale']+p['start']+p['time_offset']
   f.update();return copied
  # Copy an existing action to prevent edits to other users.
  ad=o.animation_data_create()
  if ad.action:
   oldslot=ad.action_slot;copied=ad.action.copy();ad.action=copied
   if oldslot:ad.action_slot=next(x for x in copied.slots if x.identifier==oldslot.identifier)
  q.keyframe_insert(data_path='offset_factor',frame=c.scene.frame_current)
  f=next(f for f in curves(o) if f.data_path==path)
  if action=='PATH_LOCKED':
   k=next(k for k in f.keyframe_points if abs(k.co.x-c.scene.frame_current)<1e-5);k.interpolation='CONSTANT';f.update()
  return path
 if action=='PATH_CONVERT':return motion_curve(c,o,p)
 if action=='CHAIN_CURVE':
  import modeling_workbench as w
  if not 2<=p['count']<=64:raise ValueError('Choose 2–64 bones')
  if not w.profile(o) or o.data.splines[0].use_cyclic_u:raise ValueError('Use one open, un-beveled 3D spline')
  from modeling_completion import sample_curve
  points=sample_curve(o,p['count']+1);data=bpy.data.armatures.new(p['name']);out=bpy.data.objects.new(p['name'],data);c.collection.objects.link(out)
  oldselected=list(c.selected_objects);active=o
  try:
   for item in oldselected:item.select_set(False)
   out.select_set(True);c.view_layer.objects.active=out;bpy.ops.object.mode_set(mode='EDIT');previous=None
   for i in range(len(points)-1):
    if (points[i+1]-points[i]).length<1e-6:raise ValueError('Curve samples contain a zero-length bone')
    bone=data.edit_bones.new('Bone');bone.head=points[i];bone.tail=points[i+1];bone.parent=previous;bone.use_connect=bool(previous);previous=bone
   bpy.ops.object.mode_set(mode='OBJECT');out.show_in_front=True;out['openxsi_curve_source']=o;return out
  except Exception:
   if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
   bpy.data.objects.remove(out,do_unlink=True);bpy.data.armatures.remove(data)
   for item in oldselected:item.select_set(True)
   c.view_layer.objects.active=active;raise
 if action in {'POSE_STORE','POSE_APPLY'}:
  name=valid_name(p['name']);poses=load(o,POSES,{})
  if action=='POSE_STORE':
   if name in poses:raise ValueError('Pose name already exists')
   poses[name]={b.name:[list(row) for row in b.matrix_basis] for b in o.pose.bones};put(o,POSES,poses);return name
  if name not in poses:raise ValueError('Stored pose not found')
  pose=poses[name]
  if set(pose)!=set(b.name for b in o.pose.bones):raise ValueError('Stored pose bone names differ from the armature')
  matrices={name:Matrix(rows) for name,rows in pose.items()}
  if any(len(m)!=4 or any(len(row)!=4 for row in m) or any(not math.isfinite(v) for row in m for v in row) for m in matrices.values()):raise ValueError('Invalid stored pose matrices')
  for name,m in matrices.items():o.pose.bones[name].matrix_basis=m
  return name
 if action=='NEUTRAL_SET':
  if o.animation_data or o.constraints or o.get('openxsi_neutral_helper') or o.parent_type!='OBJECT':raise ValueError('Use an unanimated, unconstrained object with ordinary object parenting')
  if abs(o.matrix_world.determinant())<1e-8:raise ValueError('Singular object transform')
  parent=o.parent;world=o.matrix_world.copy();oldinverse=o.matrix_parent_inverse.copy();helper=bpy.data.objects.new(o.name+' Neutral',None);c.collection.objects.link(helper);helper.matrix_world=world;helper['openxsi_neutral_owner']=o
  if parent:helper['openxsi_previous_parent']=parent
  put(helper,'openxsi_previous_parent_inverse',[list(row) for row in oldinverse]);o['openxsi_neutral_helper']=helper;o.parent=helper;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=Matrix.Identity(4);return helper
 if action=='NEUTRAL_REMOVE':
  helper=o.get('openxsi_neutral_helper')
  if not isinstance(helper,bpy.types.Object) or o.parent!=helper or helper.get('openxsi_neutral_owner')!=o or len(helper.children)!=1:raise ValueError('Owned neutral helper is missing, changed or has additional children')
  parent=helper.get('openxsi_previous_parent');world=o.matrix_world.copy();inverse=Matrix(load(helper,'openxsi_previous_parent_inverse',[]))
  if len(inverse)!=4 or any(len(row)!=4 or any(not math.isfinite(v) for v in row) for row in inverse):raise ValueError('Invalid stored parent inverse')
  if parent and abs(parent.matrix_world.determinant())<1e-8:raise ValueError('Previous parent transform is singular')
  o.parent=parent;o.matrix_parent_inverse=inverse;o.matrix_world=world;del o['openxsi_neutral_helper'];bpy.data.objects.remove(helper,do_unlink=True);return o
 if action in {'LIMIT_MIN','LIMIT_MAX'}:
  bones=pose_bones(c);axis=p['axis'].lower();angle=p['angle']
  if axis not in {'x','y','z'}:raise ValueError('Choose X, Y or Z')
  for b in bones:
   q=b.constraints.get('OpenXSI Rotation Limits')
   if q and q.type!='LIMIT_ROTATION':raise ValueError('Limit name is already in use')
   if q and getattr(q,'use_limit_'+axis) and ((action=='LIMIT_MIN' and angle>getattr(q,'max_'+axis)) or (action=='LIMIT_MAX' and angle<getattr(q,'min_'+axis))):raise ValueError('Minimum must not exceed maximum')
  for b in bones:
   q=b.constraints.get('OpenXSI Rotation Limits')
   if not q:
    q=b.constraints.new('LIMIT_ROTATION');q.name='OpenXSI Rotation Limits';q.owner_space='LOCAL'
    for ax in 'xyz':setattr(q,'min_'+ax,-math.pi);setattr(q,'max_'+ax,math.pi)
   setattr(q,'use_limit_'+axis,True);setattr(q,('min_' if action=='LIMIT_MIN' else 'max_')+axis,angle)
  return len(bones)
 if action=='SYMMETRY':
  if c.mode!='OBJECT':raise ValueError('Use Object mode to duplicate an armature')
  out=o.copy();out.data=o.data.copy();out.name=p['name'];c.collection.objects.link(out);out.parent=None;out.matrix_world=Matrix.Diagonal((-1,1,1,1))@o.matrix_world;return out
 if action=='CHAIN_REPORT':return [dict(name=b.name,length=b.length,parent=b.parent.name if b.parent else None,connected=b.use_connect,limits=[q.name for q in o.pose.bones[b.name].constraints if q.type=='LIMIT_ROTATION']) for b in o.data.bones]
 if action=='CONTROL_SPLINES':
  data=bpy.data.curves.new(p['name'],'CURVE');data.dimensions='3D'
  for bone in o.data.bones:
   spline=data.splines.new('POLY');spline.points.add(1)
   for point,co in zip(spline.points,[bone.head_local,bone.tail_local]):point.co=(*(o.matrix_world@co),1)
  out=bpy.data.objects.new(p['name'],data);c.collection.objects.link(out);out['openxsi_armature_source']=o;return out
 if action.startswith('WEIGHT_'):
  if o.data.users>1:raise ValueError('Make the mesh data single-user before editing weights')
  if not o.vertex_groups:raise ValueError('Mesh has no vertex groups')
  if not 0<=p['weight']<=1 or not 0<=p['strength']<=1 or not 1<=p['iterations']<=20:raise ValueError('Weight/strength must be 0–1; iterations 1–20')
  selected=[v.index for v in o.data.vertices if v.select]
  if not selected:raise ValueError('Select mesh vertices before returning to Object mode')
  old=weights(o);values=[dict(row) for row in old]
  if action=='WEIGHT_EDIT':
   g=o.vertex_groups.get(p['group'])
   if not g or g.lock_weight:raise ValueError('Choose an existing unlocked group')
   for i in selected:values[i][g.index]=p['weight']
  elif action=='WEIGHT_CLEAR':
   unlocked={g.index for g in o.vertex_groups if not g.lock_weight}
   for i in selected:
    for j in unlocked:values[i].pop(j,None)
  else:
   if len(o.data.vertices)>100000:raise ValueError('Smoothing is limited to 100,000 vertices')
   neighbors=[set() for v in o.data.vertices]
   for e in o.data.edges:a,b=e.vertices;neighbors[a].add(b);neighbors[b].add(a)
   for repeat in range(p['iterations']):
    previous=values;values=[dict(row) for row in previous]
    for i in selected:
     if not neighbors[i]:continue
     for g in o.vertex_groups:
      if not g.lock_weight:values[i][g.index]=(1-p['strength'])*previous[i].get(g.index,0)+p['strength']*sum(previous[j].get(g.index,0) for j in neighbors[i])/len(neighbors[i])
  try:apply_weights(o,values)
  except Exception:apply_weights(o,old);raise
  return len(selected)
 if action=='DEFORMER_SELECT':
  targets={m.object for m in o.modifiers if m.type=='ARMATURE' and m.object and m.object.name in c.view_layer.objects and not m.object.hide_get() and not m.object.hide_select}
  if not targets:raise ValueError('No selectable armature deformers in this view layer')
  for item in c.selected_objects:item.select_set(False)
  for item in targets:item.select_set(True)
  c.view_layer.objects.active=sorted(targets,key=lambda x:x.name)[0];return len(targets)
 if action in {'BOUND_BOX','BOUND_SPHERE'}:
  evaluated=o.evaluated_get(c.evaluated_depsgraph_get());points=[evaluated.matrix_world@Vector(q) for q in evaluated.bound_box]
  if all(tuple(q)==(-1.,-1.,-1.) for q in evaluated.bound_box):raise ValueError('Object has no usable evaluated bounds')
  lo=Vector(tuple(min(q[i] for q in points) for i in range(3)));hi=Vector(tuple(max(q[i] for q in points) for i in range(3)));size=hi-lo
  if min(size)<1e-7:raise ValueError('Use a non-flat object for a volume helper')
  if action=='BOUND_BOX':bpy.ops.mesh.primitive_cube_add(size=2,location=(lo+hi)/2);out=c.object;out.scale=size/2
  else:bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=size.length/2,location=(lo+hi)/2);out=c.object
  out.name=p['name'];out.display_type='WIRE';out.hide_render=True;out['openxsi_bounds_source']=o;return out
 if action=='SHAPE_MASK':
  if o.data.users>1:raise ValueError('Make the mesh data single-user before editing a shape mask')
  key=o.active_shape_key;group=o.vertex_groups.get(p['group'])
  if not key or key==o.data.shape_keys.reference_key or not o.data.shape_keys.use_relative or not group:raise ValueError('Choose a non-Basis relative shape and existing vertex group')
  key.vertex_group=group.name;return key.name
 if action=='PLOT':return plot(c,o,s,p)
 raise ValueError('Unknown Animate command')

class OPENXSI_OT_animate_expand(bpy.types.Operator):
 bl_idname='openxsi.animate_expand';bl_label='Animate';bl_options={'REGISTER','UNDO'}
 command:bpy.props.StringProperty()
 name:bpy.props.StringProperty(name='Name',default='Animation')
 parameter:bpy.props.StringProperty(name='Initial parameter',default='Value')
 value:bpy.props.FloatProperty(name='Initial value',default=0.)
 paths:bpy.props.StringProperty(name='Marked paths',default='location[0]')
 keyable:bpy.props.StringProperty(name='Keyable paths',default='location,rotation_euler,scale')
 source:bpy.props.StringProperty(name='Source object')
 source_path:bpy.props.StringProperty(name='Source parameter',default='location[0]')
 destination:bpy.props.StringProperty(name='Destination parameter',default='location[1]')
 factor:bpy.props.FloatProperty(name='Scale',default=1.)
 offset:bpy.props.FloatProperty(name='Offset',default=0.)
 seed:bpy.props.IntProperty(name='Random seed',default=0)
 low:bpy.props.FloatProperty(name='Absolute minimum',default=0.)
 high:bpy.props.FloatProperty(name='Absolute maximum',default=1.)
 start:bpy.props.IntProperty(name='Start / time pivot',default=1,min=-100000,max=100000)
 end:bpy.props.IntProperty(name='End',default=20,min=-100000,max=100000)
 step:bpy.props.IntProperty(name='Step',default=1,min=1,max=1000)
 count:bpy.props.IntProperty(name='Bones',default=8,min=2,max=64)
 axis:bpy.props.EnumProperty(name='Axis',items=[(a,a,'') for a in 'XYZ'],default='X')
 angle:bpy.props.FloatProperty(name='Angle',subtype='ANGLE',default=0.,min=-math.pi,max=math.pi)
 iterations:bpy.props.IntProperty(name='Iterations',default=1,min=1,max=20)
 strength:bpy.props.FloatProperty(name='Strength',default=.5,min=0,max=1)
 group:bpy.props.StringProperty(name='Vertex group')
 weight:bpy.props.FloatProperty(name='Weight',default=.5,min=0,max=1)
 time_scale:bpy.props.FloatProperty(name='Time scale',default=1.,min=.001,max=1000)
 time_offset:bpy.props.FloatProperty(name='Time offset',default=0.)
 @classmethod
 def description(cls,c,props):return ROUTES.get(props.command,{}).get('note','Bounded Animate counterpart')
 def invoke(self,c,event):
  s=ROUTES.get(self.command)
  if not s or not available(s['action'],c):self.report({'WARNING'},'Select a supported editable object and mode');return {'CANCELLED'}
  self.name=s['path'].rsplit('/',1)[-1].replace('...','').replace(' - ',' ')[:63]
  if s['action']=='PROXY_REMOVE':self.name=next(iter(load(c.object,PROXIES,{})),self.name)
  if s['action']=='POSE_APPLY':self.name=next(iter(load(c.object,POSES,{})),self.name)
  self.start=c.scene.frame_start;self.end=c.scene.frame_end
  if s['action']=='LIMIT_MIN':self.angle=-math.pi/2
  if s['action']=='LIMIT_MAX':self.angle=math.pi/2
  if s['action']=='SET_EDIT':
   sets=load(c.object,SETS,[]);proxies=load(c.object,PROXIES,{})
   if sets and sets[0] in c.object:
    self.name=sets[0];self.parameter=next(iter(c.object[self.name]),'Value');self.value=float(c.object[self.name].get(self.parameter,0.))
   elif proxies:
    self.name=next(iter(proxies));ref=proxies[self.name];target=c.object.get(ref['ref'])
    if target:self.value=read(target,(ref['path'],ref['index']))
  if not bpy.app.background:
   return __import__('extra_animate_ppg').open_expand(c,self.command)
  return c.window_manager.invoke_props_dialog(self,width=580)
 def draw(self,c):
  l=self.layout;s=ROUTES[self.command];a=s['action'];l.label(text=s['path'].rsplit('/',1)[-1]);l.label(text='Bounded Blender counterpart — see ANIMATE-BUILDS.md for limits.')
  fields=[]
  if a in {'SET_NEW','PROXY_NEW','PROXY_REMOVE','STORE','TEMPLATE','CHAIN_CURVE','POSE_STORE','POSE_APPLY','SYMMETRY','CONTROL_SPLINES','BOUND_BOX','BOUND_SPHERE','PATH_CONVERT','PLOT'}:fields.append('name')
  if a=='SET_NEW':fields+=['parameter','value']
  if a in {'EXPR_NEW','EXPR_EDIT','PROXY_NEW'}:
   l.prop_search(self,'source',c.scene,'objects');fields+=['source_path']
   if a!='PROXY_NEW':fields+=['destination','factor','offset']
  if a in {'RANDOM','BRACKET','TEMPLATE'} or a in {'STORE','PLOT'} and s.get('scope')=='MARKED':fields+=['paths']
  if a in {'STORE','PLOT'} and s.get('scope')=='KEYABLE':fields+=['keyable']
  if a=='RANDOM':fields+=['seed']+([] if s['relative'] else ['low','high'])
  if a in {'BRACKET','PATH_CONVERT','PLOT'}:fields+=['start','end','step']
  if a=='TRAJECTORY':l.prop_search(self,'source',c.scene,'objects')
  if a=='PATH_RETIME':fields+=['start','time_scale','time_offset']
  if a=='CHAIN_CURVE':fields+=['count']
  if a in {'LIMIT_MIN','LIMIT_MAX'}:fields+=['axis','angle']
  if a=='WEIGHT_SMOOTH':fields+=['iterations','strength']
  if a in {'WEIGHT_EDIT','SHAPE_MASK'}:l.prop_search(self,'group',c.object,'vertex_groups')
  if a=='WEIGHT_EDIT':fields+=['weight']
  for key in fields:l.prop(self,key)
  if a=='SET_EDIT':
   l.prop(self,'name',text='Set or proxy name');l.prop(self,'parameter',text='Parameter in set');l.prop(self,'value',text='New value')
   l.label(text='Proxy edits change the real source parameter on confirmation.')
   try:
    for name in load(c.object,SETS,[]):
     if name in c.object:
      for key,value in c.object[name].items():l.label(text=name+' / '+key+' = '+str(value))
    for name,ref in load(c.object,PROXIES,{}).items():l.label(text='Proxy: '+name+' → '+ref['path'])
   except (ValueError,TypeError,KeyError):l.label(text='Stored parameter reference needs repair')
  if a in {'BRACKET','CHAIN_REPORT','TEMPLATE'}:l.label(text='Results are reported after confirmation and retained in the scene.')
  if a in {'PATH_KEY','PATH_LOCKED','PATH_RETIME'}:l.label(text='Requires one fixed-position Follow Path constraint.')
 def execute(self,c):
  s=ROUTES.get(self.command)
  if not s:return {'CANCELLED'}
  try:
   result=execute(c,s,{key:getattr(self,key) for key in DEFAULTS})
   if isinstance(result,(str,int,float,list,dict)):
    text=json.dumps(result,allow_nan=False);c.scene[REPORT]=text;self.report({'INFO'},text[:180])
   else:self.report({'INFO'},'Created '+result.name)
  except (ValueError,RuntimeError,TypeError,KeyError,AttributeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
CLASSES=[OPENXSI_OT_animate_expand]
def register():
 for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
