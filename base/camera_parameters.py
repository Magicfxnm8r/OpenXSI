"""Retained camera optics and four native-derived preset rigs.

Scene format is shared by Blender cameras; native per-camera output formats,
lens shader graphs and arbitrary shutter offsets are not reproduced here.
"""
import bpy,json,math
from pathlib import Path
from bpy.app.handlers import persistent
from mathutils import Vector
R=Path(__file__).with_name('reference')
NATIVE=json.loads((R/'native-camera-light-440.json').read_text())
PRESETS={c['preset']:c for c in NATIVE['cases'] if c['preset'] in {'Camera','Telephoto','Wide_Angle','Orthographic'} and not c.get('error')}
FORMATS=json.loads((R/'native-camera-formats-440.json').read_text())
FORMAT_VALUES={int(c['label'][6:]):c['parameters'] for c in json.loads((R/'native-camera-optics-440.json').read_text())['cases'] if c['label'].startswith('format') and not c.get('error')}
TABS=['Primitive','Projection Plane','Lens Shaders','Display']
LAYOUT=[('Primitive','AutoKey',[('autokey','AutoKey')]),('Primitive','Format',[('std','Standard'),('aspect','Aspect Ratio'),('pixelratio','Pixel Ratio')]),('Primitive','Field Of View',[('fov','Angle'),('fovtype','Field Of View')]),('Primitive','Projection',[('proj','Projection'),('orthoheight','Height')]),('Primitive','Center Of Interest',[('autoupdatecoidist','Auto Update Interest Distance'),('interestdist','Interest Distance')]),('Primitive','Clipping Planes',[('near','Near'),('far','Far')]),('Primitive','Motion Blur',[('motionblurenable','Per-camera Motion Blur'),('motionblurspeed','Speed'),('motionbluroffset','Offset')]),('Projection Plane','',[('projplane','Enable Projection Plane')]),('Projection Plane','Focal Length (mm)',[('projplanedist','Focal Length')]),('Projection Plane','Film Aperture (inches)',[('projplanewidth','Width'),('projplaneheight','Height'),('projplanelockaspect','Lock Aspect Ratio')]),('Projection Plane','Optical Center Shift (inches)',[('projplaneoffx','X'),('projplaneoffy','Y')]),('Display','',[('viewvolume','View Volume'),('zeroparallaxplane','Stereo Zero Parallax Plane')])]
HANDLER=None;RENDER_STATE={};UPDATING=False

def defaults(preset='Camera'):return {p['name']:p['value'] for p in PRESETS[preset]['parameters']}

def install(pp):
 pp.OPERATOR_KINDS.add('Camera');native={p['name']:p for p in PRESETS['Camera']['parameters']};specs=[]
 choices={'std':FORMATS,'fovtype':[(0,'Vertical'),(1,'Horizontal')],'proj':[(0,'Orthographic'),(1,'Perspective')]}
 for tab,group,fields in LAYOUT:
  for key,label in fields:
   spec=dict(native[key],group='Camera',tab=tab,subgroup=group,label=label)
   if key in choices:spec.update(choices=choices[key],min=min(v for v,l in choices[key]),max=max(v for v,l in choices[key]))
   if key in {'fovtype','proj'}:spec['control']='radio'
   if key in {'motionblurspeed','motionbluroffset'}:spec.update(suggested_min=0,suggested_max=1)
   specs.append(spec)
 pp.SCHEMAS['Camera']=specs

def interest(obj):return next((c.target for c in obj.constraints if c.type in {'TRACK_TO','DAMPED_TRACK','LOCKED_TRACK'} and not c.mute and c.influence>0 and c.target),None)

def scene_for(obj):return bpy.context.scene if bpy.context.scene and obj.name in bpy.context.scene.objects else next((s for s in bpy.data.scenes if obj.name in s.objects),bpy.context.scene)

def format_state(scene):
 r=scene.render
 return [r.resolution_x,r.resolution_y,r.pixel_aspect_x,r.pixel_aspect_y,scene.get('openxsi_camera_standard',18)]

def aspect(scene):
 r=scene.render;return r.resolution_x*r.pixel_aspect_x/(r.resolution_y*r.pixel_aspect_y)

def values(obj):
 p=dict(obj['openxsi_primitive']);scene=scene_for(obj);p['_format']=format_state(scene);p['_master']=obj.get('openxsi_camera_master','fov');p['aspect']=aspect(scene);p['std']=scene.get('openxsi_camera_standard',p['std'])
 if '_ortho_shift' in p:p['_ortho_shift']=list(p['_ortho_shift'])
 target=interest(obj)
 if target:
  dg=bpy.context.evaluated_depsgraph_get();p['interestdist']=(target.evaluated_get(dg).matrix_world.translation-obj.evaluated_get(dg).matrix_world.translation).length
 return p

def editable(obj):
 if not obj or obj.type!='CAMERA' or obj.data.type not in {'PERSP','ORTHO'} or obj.library or obj.data.library or obj.override_library or obj.data.override_library:return False
 paths={'lens','sensor_width','sensor_height','sensor_fit','type','ortho_scale','clip_start','clip_end','shift_x','shift_y','show_limits'}
 for owner,prefix in [(obj.data,''),(obj,'data.')]:
  ad=owner.animation_data;curves=__import__('sphere_window').curves(owner)+list(ad.drivers if ad else [])
  if any(f.data_path in {prefix+p for p in paths} for f in curves):return False
 return True

def enabled(obj,key):
 if not editable(obj) or key in {'pixelratio','motionbluroffset','projplanelockaspect','zeroparallaxplane'}:return False
 p=values(obj)
 if key in {'autoupdatecoidist','interestdist'} and interest(obj):return False
 if key=='interestdist' and p['autoupdatecoidist']:return False
 if key in {'fov','fovtype','projplane','projplanedist'}:return p['proj']==1
 if key=='orthoheight':return p['proj']==0
 if key in {'projplanewidth','projplaneheight','projplaneoffx','projplaneoffy'}:return p['proj']==1 and p['projplane']
 if key=='motionblurspeed':return p['motionblurenable']
 return True

def canonical(p,master='fov'):
 p=dict(p)
 for key in ['_format','_ortho_shift']:
  if key in p:p[key]=list(p[key])
 a=p['aspect'];p['projplaneheight']=p['projplanewidth']/a
 if p['proj']==0:p['projplane']=False
 aperture=(p['projplanewidth'] if p['fovtype']==1 else p['projplaneheight'])*25.4
 if master=='fov':p['projplanedist']=aperture/(2*math.tan(math.radians(p['fov'])/2))
 else:p['fov']=math.degrees(2*math.atan(aperture/(2*p['projplanedist'])))
 p['planewidth']=70*math.tan(math.radians(p['fov'])/2)*(1 if p['fovtype']==1 else a) if p['proj'] else p['orthoheight']*a
 return p

def validate(p):
 __import__('primitive_parameters').validate('Camera',p)
 for key in ['aspect','near','far','orthoheight','fov','projplanedist','projplanewidth','projplaneheight','projplaneoffx','projplaneoffy','motionblurspeed']:
  if not math.isfinite(p[key]) or abs(p[key])>1e12:raise ValueError('Camera value exceeds supported storage range')
 if not 0<p['fov']<179.999:raise ValueError('Perspective field of view must be between 0 and 179.999 degrees')
 if p['near']<1e-6 or p['far']<=p['near']:raise ValueError('Far clipping must exceed positive Near clipping')
 if min(p['aspect'],p['orthoheight'],p['projplanedist'],p['projplanewidth'],p['projplaneheight'])<=0:raise ValueError('Camera dimensions must be positive')
 if not 0<=p['motionblurspeed']<=1:raise ValueError('Supported shutter speed is 0 to 1 frame')
 if p['motionbluroffset']!=0:raise ValueError('Arbitrary camera shutter offsets are not implemented')
 if p['fovtype'] not in {0,1} or p['proj'] not in {0,1}:raise ValueError('Unsupported camera projection')

def set_format(scene,state):
 x,y,px,py,std=state
 if not 4<=x<=65536 or not 4<=y<=65536 or not .01<=px<=200 or not .01<=py<=200:raise ValueError('Output format exceeds supported image dimensions or pixel aspect')
 r=scene.render;r.resolution_x=int(x);r.resolution_y=int(y);r.pixel_aspect_x=px;r.pixel_aspect_y=py;scene['openxsi_camera_standard']=int(std)

def output_format(p,std=None):
 state=list(p['_format'])
 if std is not None:
  resolutions={9:(720,486),10:(720,576),11:(1920,1035),12:(720,486),13:(720,576),14:(640,480),15:(704,480),16:(704,480),17:(1280,720),18:(1920,1080),22:(720,480)}
  if std in resolutions:state[:2]=resolutions[std]
 ratio=p['aspect']*state[1]/state[0];state[2]=max(1.,ratio);state[3]=max(1.,1/ratio);state[4]=p['std'];return state

def rebuild(obj,p,restore_format=False,master=None):
 if not editable(obj):raise ValueError('Linked cameras and existing host optics animation are preserved')
 master=master or p.get('_master',obj.get('openxsi_camera_master','fov'));p=canonical(p,master);p['_master']=master;validate(p);scene=scene_for(obj)
 if restore_format and '_format' in p:set_format(scene,p['_format'])
 # Keep data shared with other authored objects until this explicit edit.
 if obj.data.users>1:obj.data=obj.data.copy()
 data=obj.data;data.type='PERSP' if p['proj'] else 'ORTHO';data.sensor_fit='HORIZONTAL' if p['fovtype']==1 and p['proj'] else 'VERTICAL'
 if p['projplane']:
  lens=p['projplanedist'];w=p['projplanewidth']*25.4;h=p['projplaneheight']*25.4
 else:lens=35.;w=p['planewidth'];h=w/p['aspect']
 # Equivalent scaling preserves the gate below Blender's 1 mm physical minima.
 factor=max(1.,1/lens,1/w,1/h);data.lens=lens*factor;data.sensor_width=w*factor;data.sensor_height=h*factor
 basis=w if data.sensor_fit=='HORIZONTAL' else h
 data.shift_x=p['projplaneoffx']*25.4/basis if p['projplane'] else 0.;data.shift_y=p['projplaneoffy']*25.4/basis if p['projplane'] else 0.
 if not p['proj']:data.shift_x,data.shift_y=p.get('_ortho_shift',(0.,0.))
 data.ortho_scale=p['orthoheight'];data.clip_start=p['near'];data.clip_end=p['far'];data.show_limits=p['viewvolume']
 obj['openxsi_primitive']=p;obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True);obj['openxsi_camera_master']=master;obj.update_tag()

def apply(obj,key,value):
 p=values(obj);p[key]=value;master=obj.get('openxsi_camera_master','fov');change_format=False
 if key=='std':
  template=FORMAT_VALUES[int(value)]
  if value:
   for field in ['aspect','pixelratio','projplanewidth','projplaneheight']:p[field]=template[field]
  master='fov';p['_format']=output_format(p,int(value));change_format=True
 elif key=='aspect':
  p['std']=0;p['_format']=output_format(p);master='fov';change_format=True
 elif key=='fov' or key=='fovtype':master='fov'
 elif key in {'projplanedist','projplanewidth','projplaneheight'}:
  if key=='projplaneheight':p['projplanewidth']=value*p['aspect']
  master='distance'
 rebuild(obj,p,restore_format=change_format,master=master)

def set_master(obj,master):
 obj['openxsi_camera_master']=master;obj['openxsi_primitive']['_master']=master

def adopt(obj,preset=None):
 if obj.type!='CAMERA' or obj.data.type not in {'PERSP','ORTHO'} or obj.library or obj.data.library or obj.override_library or obj.data.override_library:raise ValueError('Choose a local perspective or orthographic camera')
 if obj.get('openxsi_primitive_kind')=='Camera':return obj
 p=defaults(preset or 'Camera');scene=scene_for(obj);p['_format']=format_state(scene);p['aspect']=aspect(scene)
 if preset is None:
  d=obj.data;frame=d.view_frame(scene=scene);depth=abs(frame[0].z);width=max(v.x for v in frame)-min(v.x for v in frame);height=max(v.y for v in frame)-min(v.y for v in frame)
  # Reconstruct the actual gate, including AUTO sensor fit, without moving it.
  physical_w=width*d.lens/depth if d.type!='ORTHO' else d.sensor_width;physical_h=physical_w/p['aspect'];vertical=d.sensor_fit=='VERTICAL'
  p.update(fov=math.degrees(2*math.atan((height if vertical else width)/(2*depth))),fovtype=0 if vertical else 1,proj=int(d.type!='ORTHO'),orthoheight=height if d.type=='ORTHO' else d.ortho_scale,near=d.clip_start,far=d.clip_end,projplane=True,projplanewidth=physical_w/25.4,projplaneheight=physical_h/25.4,projplanedist=d.lens)
  if d.type=='ORTHO':p['_ortho_shift']=[(max(v.x for v in frame)+min(v.x for v in frame))*.5/height,(max(v.y for v in frame)+min(v.y for v in frame))*.5/height]
  p['projplaneoffx']=(max(v.x for v in frame)+min(v.x for v in frame))*.5*d.lens/depth/25.4;p['projplaneoffy']=(max(v.y for v in frame)+min(v.y for v in frame))*.5*d.lens/depth/25.4;p['viewvolume']=d.show_limits
 obj['openxsi_primitive_kind']='Camera';obj['openxsi_primitive']=p;obj['openxsi_camera_existing']=preset is None;obj['openxsi_camera_preset']=preset or 'Existing Camera';obj['openxsi_camera_master']='fov' if preset else 'distance'
 return obj

def rows(op):
 result=[('toolbar','',0,24),('tabs','',29,18),('name','',53,19)];y=83;group=None
 if op.tab=='Lens Shaders':return result+[('info','Lens shader connections are not available yet.',y,18)]
 if not editable(__import__('primitive_canvas').object_for(op)):
  result.append(('info','Existing optics animation is read-only here.',y,18));y+=23
 for spec in __import__('primitive_parameters').SCHEMAS['Camera']:
  if spec['tab']!=op.tab:continue
  if spec['subgroup']!=group:
   group=spec['subgroup']
   if group:result.append(('group',group,y,16));y+=22
  result.append(('radio' if spec.get('control')=='radio' else 'enum' if spec.get('choices') else 'bool' if isinstance(spec['value'],bool) else 'number',spec['name'],y,18));y+=22
  if spec['name']=='autokey':result.append(('camera_buttons','keys',y,20));y+=26
  if spec['name']=='far':result.append(('camera_buttons','clips',y,20));y+=26
 if op.tab=='Primitive':
  for text in ['Format changes apply to the whole scene.','Pixel ratio and shutter offset are read-only.','AutoKey applies to Open XSI camera navigation.','Motion blur must be enabled for rendering.']:
   result.append(('info',text,y,16));y+=17
 if op.tab=='Projection Plane':
  result.append(('camera_buttons','reset',y,20));y+=25;result.append(('info','Film aperture aspect currently stays locked.',y,16))
 if op.tab=='Display':result.append(('info','Stereo plane display is not available yet.',y,16))
 return result

def button(obj,group,index,context):
 if not editable(obj):raise ValueError('This camera is read-only')
 if group=='keys':save_keys(obj,remove=bool(index));return
 if group=='reset':
  p=values(obj);d=defaults(obj.get('openxsi_camera_preset','Camera') if obj.get('openxsi_camera_preset') in PRESETS else 'Camera')
  if not p['proj']:raise ValueError('Projection plane reset requires perspective projection')
  p.update({key:d[key] for key in ['fov','projplaneoffx','projplaneoffy','projplane']});p['projplanewidth']=FORMAT_VALUES[p['std']]['projplanewidth'];rebuild(obj,p,master='fov');return
 p=values(obj)
 if index==2:p['near']=.1;p['far']=32768.
 else:
  objects=context.selected_objects if index==0 else context.visible_objects;inverse=obj.evaluated_get(context.evaluated_depsgraph_get()).matrix_world.normalized().inverted();depths=[-(inverse@(o.matrix_world@Vector(v))).z for o in objects if o.type in {'MESH','CURVE','SURFACE','FONT','VOLUME'} for v in o.bound_box]
  positive=[d for d in depths if d>0]
  if not positive:raise ValueError('Select geometry in front of the camera')
  lo=min(positive);hi=max(positive);margin=max(.01,(hi-lo)*.05);p['near']=max(.000001,lo-margin);p['far']=max(p['near']+.01,hi+margin)
 rebuild(obj,p)

def create(c,preset):
 import camera_rig
 root,obj,target=camera_rig.create(c);adopt(obj,preset);p=values(obj)
 # New presets use the current scene format, without altering scene output.
 p['projplaneheight']=p['projplanewidth']/p['aspect'];rebuild(obj,p)
 for old in c.selected_objects:old.select_set(False)
 root.select_set(True);c.view_layer.objects.active=root
 return obj

def save_keys(obj,remove=False):
 scene=scene_for(obj);p=values(obj)
 for target in [obj,interest(obj)]:
  if not target:continue
  rotation='rotation_quaternion' if target.rotation_mode=='QUATERNION' else 'rotation_axis_angle' if target.rotation_mode=='AXIS_ANGLE' else 'rotation_euler'
  for path in ['location',rotation]:
   if remove:
    try:target.keyframe_delete(data_path=path,frame=scene.frame_current)
    except RuntimeError:pass
   else:target.keyframe_insert(data_path=path,frame=scene.frame_current,group='Camera')
 key='fov' if p['proj'] else 'orthoheight';path='["openxsi_primitive"]["'+key+'"]'
 if not remove and p['proj']:set_master(obj,'fov')
 if remove:
  try:obj.keyframe_delete(data_path=path,frame=scene.frame_current)
  except RuntimeError:pass
 else:obj.keyframe_insert(data_path=path,frame=scene.frame_current,group='Camera')

@persistent
def animate(scene,depsgraph=None):
 global UPDATING
 if UPDATING:return
 UPDATING=True
 try:
  for obj in scene.objects:
   if obj.get('openxsi_primitive_kind')!='Camera' or not editable(obj) or not obj.animation_data:continue
   source=obj.evaluated_get(depsgraph) if depsgraph else obj;p=dict(source['openxsi_primitive']);p['aspect']=aspect(scene)
   try:rebuild(obj,p)
   except ValueError:pass
 finally:UPDATING=False

@persistent
def render_pre(scene,*_):
 camera=scene.camera
 if not camera or camera.get('openxsi_primitive_kind')!='Camera':return
 p=values(camera)
 if p['motionblurenable']:
  RENDER_STATE.setdefault(scene.as_pointer(),(scene.render.motion_blur_shutter,scene.render.motion_blur_position))
  scene.render.motion_blur_shutter=p['motionblurspeed'];scene.render.motion_blur_position='CENTER'

@persistent
def render_end(scene,*_):
 old=RENDER_STATE.pop(scene.as_pointer(),None)
 if old:scene.render.motion_blur_shutter,scene.render.motion_blur_position=old

def draw_volume():
 c=bpy.context
 if not c.area or c.area.type!='VIEW_3D' or not c.space_data.overlay.show_overlays or not c.space_data.overlay.show_extras:return
 import gpu
 from gpu_extras.batch import batch_for_shader
 shader=gpu.shader.from_builtin('UNIFORM_COLOR');gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL')
 try:
  for obj in c.visible_objects:
   if obj.get('openxsi_primitive_kind')!='Camera' or not obj['openxsi_primitive'].get('viewvolume') or not obj.visible_get(view_layer=c.view_layer,viewport=c.space_data):continue
   source=obj.evaluated_get(c.evaluated_depsgraph_get());frame=source.data.view_frame(scene=c.scene);matrix=source.matrix_world.normalized();corners=[]
   for distance in [source.data.clip_start,source.data.clip_end]:
    corners.append([matrix@(v*(distance/abs(v.z)) if source.data.type=='PERSP' else Vector((v.x,v.y,-distance))) for v in frame])
   segments=[(group[i],group[(i+1)%4]) for group in corners for i in range(4)]+list(zip(*corners));points=[v for pair in segments for v in pair]
   shader.bind();shader.uniform_float('color',(1,.83,0,1) if obj.select_get() else (.12,.12,.12,1));batch_for_shader(shader,'LINES',{'pos':points}).draw(shader)
 finally:gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')

class OPENXSI_OT_camera_parameters(bpy.types.Operator):
 bl_idname='openxsi.camera_parameters';bl_label='Camera';bl_options={'REGISTER','UNDO'}
 preset:bpy.props.EnumProperty(items=[(k,k.replace('_',' '),'Create retained native-derived camera rig') for k in PRESETS])
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 def execute(self,c):self.created_name=create(c,self.preset).name;return {'FINISHED'}
 def invoke(self,c,event):
  self.execute(c);window=c.window;area=c.area;name=self.created_name
  def show():
   obj=window.scene.objects.get(name)
   if obj and area in list(window.screen.areas):
    with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):__import__('primitive_canvas').open_editor(bpy.context,obj)
   return None
  bpy.app.timers.register(show,first_interval=.01);return {'FINISHED'}

def register():
 global HANDLER
 bpy.utils.register_class(OPENXSI_OT_camera_parameters)
 HANDLER=bpy.types.SpaceView3D.draw_handler_add(draw_volume,(),'WINDOW','POST_VIEW')
 for handlers,callback in [(bpy.app.handlers.frame_change_post,animate),(bpy.app.handlers.render_pre,render_pre),(bpy.app.handlers.render_post,render_end),(bpy.app.handlers.render_cancel,render_end)]:
  if callback not in handlers:handlers.append(callback)

def unregister():
 global HANDLER
 if HANDLER:bpy.types.SpaceView3D.draw_handler_remove(HANDLER,'WINDOW');HANDLER=None
 for handlers,callback in [(bpy.app.handlers.frame_change_post,animate),(bpy.app.handlers.render_pre,render_pre),(bpy.app.handlers.render_post,render_end),(bpy.app.handlers.render_cancel,render_end)]:
  if callback in handlers:handlers.remove(callback)
 bpy.utils.unregister_class(OPENXSI_OT_camera_parameters)
