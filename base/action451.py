"""Typed action capture and OpenXSI JSON action/mixer interchange, not XSI formats."""
import bpy,json,math
from pathlib import Path
import animate_expansion as a
from bpy_extras.anim_utils import action_ensure_channelbag_for_slot

def curves(action,slot=None):
 if not action:return []
 result=[]
 for layer in action.layers:
  for strip in layer.strips:
   if strip.type!='KEYFRAME':continue
   for bag in strip.channelbags:
    if slot is None or bag.slot_handle==slot.handle:result.extend(bag.fcurves)
 return result

def selected_channels(obj,label,op):
 rotation='rotation_quaternion' if obj.rotation_mode=='QUATERNION' else 'rotation_axis_angle' if obj.rotation_mode=='AXIS_ANGLE' else 'rotation_euler'
 if label.startswith('Transformations'):text='location,'+rotation+',scale'
 elif label.startswith('Character Key Set'):
  stored=obj.get('openxsi_character_channels451');text=op.channels or stored
  if not text:
   if obj.type!='ARMATURE':raise ValueError('Choose an armature or specify a character channel set')
   bones=list(bpy.context.selected_pose_bones or []) or [obj.pose.bones[0]]
   text=','.join(b.path_from_id(k) for b in bones for k in ['location','rotation_quaternion' if b.rotation_mode=='QUATERNION' else 'rotation_euler','scale'])
 elif label.startswith('Marked'):text=op.channels or obj.get('openxsi_marked_channels451')
 elif label.startswith('Keyable'):text=op.channels or obj.get('openxsi_keyable_channels451') or 'location,'+rotation+',scale'
 else:
  channels={(f.data_path,f.array_index) for f in a.curves(obj)}
  if obj.animation_data:channels.update((f.data_path,f.array_index) for f in obj.animation_data.drivers)
  if not channels or len(channels)>256:raise ValueError('Use 1 to 256 animated or driven numeric components')
  for ch in channels:a.channel(ch[0]+'['+str(ch[1])+']' if not isinstance(obj.path_resolve(ch[0]),(int,float)) else ch[0],obj)
  return sorted(channels)
 if not text:raise ValueError('Specify marked numeric channel paths')
 return a.channels(obj,text)

def capture(c,obj,label,op):
 selected=selected_channels(obj,label,op);source={(f.data_path,f.array_index):f for f in a.curves(obj)};onlycurves=label.endswith(' - Fcurves');current=label.endswith(' - Current Values');mixed=label.endswith(' - Animation or Current Values')
 if onlycurves:
  selected=[ch for ch in selected if ch in source]
  if not selected:raise ValueError('The chosen set has no F-curves')
 frames=list(range(op.start,op.end+1,op.step))
 if op.start>op.end or op.step<1 or not frames or len(frames)>512 or len(frames)*len(selected)>100000:raise ValueError('Use an increasing range with at most 512 frames and 100000 component samples')
 sampled=[];oldframe=c.scene.frame_current;sub=c.scene.frame_subframe
 try:
  if not (current or onlycurves or mixed):
   for f in frames:c.scene.frame_set(f);sampled.append([a.read(obj,ch) for ch in selected])
 finally:c.scene.frame_set(oldframe,subframe=sub)
 values={ch:a.read(obj,ch) for ch in selected};action,slot,bag=a.new_action(obj,op.name)
 try:
  for i,ch in enumerate(selected):
   if (onlycurves or mixed) and ch in source:bag.fcurves.new_from_fcurve(source[ch]);continue
   fc=bag.fcurves.new(ch[0],index=ch[1])
   if current or mixed:fc.keyframe_points.insert(oldframe,values[ch]).interpolation='CONSTANT'
   else:
    for f,row in zip(frames,sampled):fc.keyframe_points.insert(f,row[i]).interpolation='LINEAR'
   fc.update()
  action['openxsi_capture451']=json.dumps(dict(channels=selected,source=obj.name,mode=label));obj['last_stored_action451']=action
  if label.startswith('Character'):obj['openxsi_character_channels451']=op.channels or ','.join(path+'['+str(index)+']' for path,index in selected)
  return action
 except Exception:bpy.data.actions.remove(action);raise

def compatible(obj,action):
 if not action or action.library:raise ValueError('Choose a local stored action')
 slot=next((s for s in action.slots if s.target_id_type==obj.id_type),None)
 if not slot:raise ValueError('Action has no compatible slot')
 selected=curves(action,slot)
 if not selected:raise ValueError('Action has no numeric F-curves')
 for f in selected:
  value=obj.path_resolve(f.data_path)
  if not isinstance(value,(int,float)) and not 0<=f.array_index<len(value):raise ValueError('Action component does not exist on target')
 return slot

def paste(c,obj,op,reconnect=False):
 action=bpy.data.actions.get(op.action_name) if op.action_name else obj.get('mixer_action451') or obj.get('last_stored_action451');slot=compatible(obj,action);anim=obj.animation_data_create()
 if reconnect:
  owned=next((t for t in anim.nla_tracks if t.name==obj.get('mixer_track451')),None)
  if owned and owned.strips:
   owned.strips[0].action=action;owned.strips[0].action_slot=slot;return owned
 track=anim.nla_tracks.new();track.name='OpenXSI Action Clip';strip=track.strips.new(action.name,op.start,action);strip.action_slot=slot;strip.scale=op.time_scale;strip.blend_type='REPLACE';obj['mixer_action451']=action;obj['mixer_track451']=track.name;return track

def serialize_action(action,slot):
 result=dict(name=action.name,curves=[])
 for fc in curves(action,slot):
  if fc.modifiers or any(k.interpolation not in {'CONSTANT','LINEAR','BEZIER'} for k in fc.keyframe_points):raise ValueError('Bake modifiers/easing before export; supported interpolation is Constant, Linear and Bezier')
  result['curves'].append(dict(path=fc.data_path,index=fc.array_index,extrapolation=fc.extrapolation,keys=[dict(co=list(k.co),left=list(k.handle_left),right=list(k.handle_right),left_type=k.handle_left_type,right_type=k.handle_right_type,interpolation=k.interpolation,easing=k.easing) for k in fc.keyframe_points]))
 return result

def validate_record(obj,record):
 if not isinstance(record,dict) or not isinstance(record.get('name'),str) or not isinstance(record.get('curves'),list) or not 1<=len(record['curves'])<=256:raise ValueError('Invalid action record')
 total=0;seen=set()
 for fc in record['curves']:
  if not isinstance(fc.get('path'),str) or len(fc['path'])>512 or not isinstance(fc.get('index'),int) or fc['index']<0:raise ValueError('Invalid channel')
  ch=(fc['path'],fc['index'])
  resolved=a.channel(fc['path'] if isinstance(obj.path_resolve(fc['path']),(int,float)) else fc['path']+'['+str(fc['index'])+']',obj)
  if ch not in resolved:raise ValueError('Channel is not a numeric target component')
  if ch in seen:raise ValueError('Duplicate channel')
  seen.add(ch);value=obj.path_resolve(fc['path'])
  if not isinstance(value,(int,float)) and fc['index']>=len(value):raise ValueError('Invalid target component')
  if isinstance(value,(int,float)) and fc['index']!=0:raise ValueError('Invalid scalar component')
  if fc.get('extrapolation') not in {'CONSTANT','LINEAR'}:raise ValueError('Invalid extrapolation')
  keys=fc.get('keys');total+=len(keys) if isinstance(keys,list) else 100001
  if total>100000:raise ValueError('Too many action keys')
  last=-float('inf')
  for key in keys:
   for field in ['co','left','right']:
    v=key.get(field)
    if not isinstance(v,list) or len(v)!=2 or not all(isinstance(n,(int,float)) and math.isfinite(n) and abs(n)<=1e12 for n in v):raise ValueError('Invalid key coordinates')
   if key['co'][0]<=last:raise ValueError('Key times must increase')
   last=key['co'][0]
   if key.get('interpolation') not in {'CONSTANT','LINEAR','BEZIER'} or key.get('easing') not in {'AUTO','EASE_IN','EASE_OUT','EASE_IN_OUT'} or any(key.get(k) not in {'FREE','VECTOR','ALIGNED','AUTO','AUTO_CLAMPED'} for k in ['left_type','right_type']):raise ValueError('Unsupported key enum')
 return True

def deserialize_action(obj,record):
 validate_record(obj,record);action,slot,bag=a.new_action(obj,record['name'])
 try:
  for data in record['curves']:
   fc=bag.fcurves.new(data['path'],index=data['index']);fc.extrapolation=data['extrapolation'];fc.keyframe_points.add(len(data['keys']))
   for key,item in zip(fc.keyframe_points,data['keys']):
    key.co=item['co'];key.interpolation=item['interpolation'];key.easing=item['easing'];key.handle_left_type=item['left_type'];key.handle_right_type=item['right_type'];key.handle_left=item['left'];key.handle_right=item['right']
   fc.update()
  return action,slot
 except Exception:bpy.data.actions.remove(action);raise

def exchange(c,obj,label,op):
 path=Path(bpy.path.abspath(op.filepath))
 if path.suffix.lower()!='.json':raise ValueError('Use OpenXSI .json; native .eani/.emixer formats are unsupported')
 mixer='Mixer' in label
 if label.startswith('Export'):
  if path.exists():raise ValueError('Choose a new filename; existing exports are preserved')
  anim=obj.animation_data
  if not anim:raise ValueError('Object has no animation')
  data=dict(schema='openxsi-mixer-1' if mixer else 'openxsi-action-1')
  if mixer:
   data['tracks']=[]
   for track in anim.nla_tracks:
    strips=[]
    for strip in track.strips:
     if strip.type!='CLIP' or strip.modifiers or strip.use_animated_influence or strip.use_animated_time:raise ValueError('Mixer export supports ordinary action clips only')
     strips.append(dict(start=strip.frame_start,end=strip.frame_end,action_start=strip.action_frame_start,action_end=strip.action_frame_end,scale=strip.scale,repeat=strip.repeat,influence=strip.influence,blend=strip.blend_type,extrapolation=strip.extrapolation,action=serialize_action(strip.action,strip.action_slot)))
    data['tracks'].append(dict(name=track.name,mute=track.mute,solo=track.is_solo,strips=strips))
   if not data['tracks']:raise ValueError('No NLA tracks to export')
  else:
   action=anim.action or obj.get('last_stored_action451')
   if not action:raise ValueError('Choose an active or stored action')
   slot=anim.action_slot if anim.action else compatible(obj,action);data['action']=serialize_action(action,slot)
  serialized=json.dumps(data,allow_nan=False)
  if len(serialized)>8*1024*1024:raise ValueError('Export exceeds 8 MiB')
  with path.open('x',encoding='utf-8') as f:f.write(serialized)
  return data
 if path.stat().st_size>8*1024*1024:raise ValueError('Input exceeds 8 MiB')
 data=json.loads(path.read_text(encoding='utf-8'));expected='openxsi-mixer-1' if mixer else 'openxsi-action-1'
 if data.get('schema')!=expected:raise ValueError('Unsupported OpenXSI schema')
 if not mixer:
  validate_record(obj,data.get('action'));action,slot=deserialize_action(obj,data['action']);obj['last_stored_action451']=action;return action
 tracks=data.get('tracks')
 if not isinstance(tracks,list) or not 1<=len(tracks)<=32:raise ValueError('Use 1 to 32 tracks')
 total=0
 for track in tracks:
  if not isinstance(track.get('name'),str) or not isinstance(track.get('strips'),list):raise ValueError('Invalid track')
  total+=len(track['strips'])
  if total>128:raise ValueError('Use at most 128 strips')
  last=-float('inf')
  for strip in track['strips']:
   validate_record(obj,strip.get('action'))
   for k in ['start','end','action_start','action_end','scale','repeat','influence']:
    if not isinstance(strip.get(k),(int,float)) or not math.isfinite(strip[k]):raise ValueError('Invalid strip scalar')
   if strip['end']<=strip['start'] or strip['start']<last or strip['action_end']<strip['action_start'] or strip['scale']<=0 or strip['repeat']<=0 or not 0<=strip['influence']<=1:raise ValueError('Invalid clip interval')
   last=strip['end']
   if strip.get('blend') not in {'REPLACE','COMBINE','ADD','SUBTRACT','MULTIPLY'} or strip.get('extrapolation') not in {'NOTHING','HOLD','HOLD_FORWARD'}:raise ValueError('Invalid clip mode')
 anim=obj.animation_data_create();old=list(anim.nla_tracks);created=[];actions=[]
 try:
  for record in tracks:
   track=anim.nla_tracks.new();created.append(track);track.name=record['name'];track.mute=bool(record.get('mute'));track.is_solo=bool(record.get('solo'))
   for item in record['strips']:
    action,slot=deserialize_action(obj,item['action']);actions.append(action);strip=track.strips.new(action.name,int(item['start']),action);strip.action_slot=slot;strip.action_frame_start=item['action_start'];strip.action_frame_end=item['action_end'];strip.scale=item['scale'];strip.repeat=item['repeat'];strip.frame_start=item['start'];strip.frame_end=item['end'];strip.influence=item['influence'];strip.blend_type=item['blend'];strip.extrapolation=item['extrapolation']
  for track in old:anim.nla_tracks.remove(track)
 except Exception:
  for track in created:anim.nla_tracks.remove(track)
  for action in actions:bpy.data.actions.remove(action)
  raise
 return created
