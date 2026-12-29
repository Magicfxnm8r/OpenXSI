"""Explicit, bounded import of captured native pass records into an imported scene.

No inference from half/full object names. Unsupported graphs are rejected before
scene mutation. The caller must confirm the single environment-root binding when
the native ShaderArrayParameter probe could not enumerate the stack.
"""
import bpy,json
from pathlib import Path
import pass_manager as pm

def plan(scene,record,confirmed_environment=False):
 if not record.get('passed') or not record.get('passes'):raise ValueError('Capture has no successful pass records')
 plans=[]
 for item in record['passes']:
  name=item['name'];params=item['parameters'];nodes=item['nodes']
  if scene.openxsi_passes.get(name):raise ValueError('Pass already managed: '+name)
  camera=scene.objects.get(params['Camera'])
  if not camera or camera.type!='CAMERA':raise ValueError('Missing pass camera: '+params['Camera'])
  missing=[m for partition in item['partitions'] for m in partition.get('members',[]) if not scene.objects.get(m)]
  if missing:raise ValueError('Missing partition members: '+', '.join(missing))
  envs=[nodes[k] for k in item.get('shader_roots',[]) if k in nodes and nodes[k].get('progid')=='Softimage.sib_environment.1.0']
  if len(envs)!=1 or not confirmed_environment:raise ValueError('A confirmed single environment shader binding is required')
  env=envs[0];p=env['parameters']
  if p.get('mode')!=0 or p.get('open')!=0 or p.get('close')!=360 or p.get('transform') is not None or p.get('gamma_enable') or p.get('srgb_enable') or p.get('exposure')!=0 or p.get('reflection_intensity')!=p.get('fg_intensity'):raise ValueError('Unsupported environment mapping/intensity controls')
  clip=nodes.get(env.get('links',{}).get('tex'),{}).get('parameters',{})
  image=Path(clip.get('SourceFileName',''))
  if not image.is_file():raise ValueError('Missing environment image: '+str(image))
  if clip.get('RenderColorProfile')!='Linear' or clip.get('FlipX') or clip.get('FlipY') or clip.get('Gain')!=100 or clip.get('Saturation')!=100 or clip.get('Brightness')!=0 or clip.get('Exposure')!=0 or any(clip.get(k)!=v for k,v in [('Xmin',0),('Ymin',0),('Xmax',1),('Ymax',1)]):raise ValueError('Unsupported environment clip processing')
  if params.get('FrameRangeSource')!=3:raise ValueError('Only captured scene-inherited render frame ranges are supported')
  plans.append((item,camera,env,image))
 return plans

def environment(name,env,image):
 w=bpy.data.worlds.new(name+' Environment');w.use_nodes=True;t=w.node_tree;t.nodes.clear()
 out=t.nodes.new('ShaderNodeOutputWorld');out.location=(620,0)
 tex=t.nodes.new('ShaderNodeTexEnvironment');tex.location=(-400,0)
 # Separate image datablock: changing its color management cannot alter materials.
 tex.image=bpy.data.images.load(str(image),check_existing=False);tex.image.colorspace_settings.name='Non-Color';tex.image.pack()
 lighting=t.nodes.new('ShaderNodeBackground');lighting.name='Reflection and Lighting';lighting.location=(0,80);lighting.inputs['Strength'].default_value=env['parameters']['reflection_intensity']
 background=t.nodes.new('ShaderNodeBackground');background.name='Camera Background';background.location=(0,-120);background.inputs['Strength'].default_value=env['parameters']['background_intensity']
 ray=t.nodes.new('ShaderNodeLightPath');ray.location=(0,300);mix=t.nodes.new('ShaderNodeMixShader');mix.location=(400,0)
 for node in [lighting,background]:t.links.new(tex.outputs['Color'],node.inputs['Color'])
 t.links.new(ray.outputs['Is Camera Ray'],mix.inputs[0]);t.links.new(lighting.outputs[0],mix.inputs[1]);t.links.new(background.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],out.inputs['Surface'])
 w['openxsi_native_environment']=json.dumps(env);w['openxsi_mapping_limit']='Spherical host counterpart; native orientation, filtering and renderer pixel parity unverified'
 return w

def restore(scene,record,output_directory,confirmed_environment=False):
 plans=plan(scene,record,confirmed_environment);old_layers=list(scene.view_layers);created=[];worlds=[]
 # Build graphs before touching the scene's pass settings.
 try:
  for item,camera,env,image in plans:worlds.append(environment(item['name'],env,image))
 except Exception:
  for w in worlds:bpy.data.worlds.remove(w)
  raise
 base=scene.openxsi_pass_scene;options=record['scene_options'];pm.BUSY=True
 try:
  pm.fill_options(scene,base);base.width=options['ImageWidth'];base.height=options['ImageHeight'];base.percentage=100;base.pixel_x=options['ImagePixelRatio'];base.pixel_y=1
  base.start=options['FrameStart'];base.end=options['FrameEnd'];base.step=options['FrameStep']
  scene['openxsi_pass_initialized']=True
  for (item,camera,env,image),w in zip(plans,worlds):
   layer=scene.view_layers.get(item['name']) or scene.view_layers.new(item['name']);created.append(layer)
   p=scene.openxsi_passes.add();p.name=layer.name;pm.fill_options(scene,p);p.camera=camera
   params=item['parameters'];p.use_scene_resolution=not params['ImageFormatOverride'];p.width=params['ImageWidth'];p.height=params['ImageHeight'];p.pixel_x=params['ImagePixelRatio'];p.pixel_y=1;p.percentage=100
   p.use_scene_renderer=True;p.use_scene_settings=True;p.use_scene_frames=True;p.start=params['FrameStart'];p.end=params['FrameEnd'];p.step=params['FrameStep'];p.use_scene_world=False;p.world=w
   p.output_path=str(Path(output_directory)/(p.name+'_Main_'));p.output_settings=json.dumps({'render.image_settings':{'file_format':'PNG','color_mode':'RGBA','color_depth':'8'}})
   p.native_note='Native renderer/PIC retained as metadata; host renderer/PNG used.'
   p['native_record']=json.dumps(item);p['environment_binding']='Unique native environment root plus Steve\'s screenshot/confirmation; stack probe unavailable'
   vis=item['visibility']
   def effective(name,key,seen=None):
    seen=set() if seen is None else seen
    if name in seen:raise ValueError('Cyclic native visibility hierarchy')
    v=vis.get(name)
    if not v:return True
    return bool(v[key]) and effective(v['parent'],key,seen|{name})
   for obj in scene.objects:
    row=p.visibility.add();row.object=obj
    row.viewport=effective(obj.name,'viewport') if obj.name in vis else not obj.hide_get(view_layer=layer)
    row.render=effective(obj.name,'render') if obj.name in vis else not obj.hide_render
    if obj.get('openxsi_imported_texture_support'):row.render=False
  scene.openxsi_pass_active=record['current'].split('.')[-1];scene['openxsi_native_pass_capture']=json.dumps({'source':record['source'],'version':record['version'],'scene_options':options})
 finally:pm.BUSY=False
 pm.apply(scene)
 for l in old_layers:
  if l not in created:scene.view_layers.remove(l)
 return [p.name for p in scene.openxsi_passes]
