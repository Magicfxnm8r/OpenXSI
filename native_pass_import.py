"""Explicit, bounded import of captured native pass records into an imported scene.

No inference from half/full object names. Unsupported graphs are rejected before
scene mutation. The caller must confirm the single environment-root binding when
the native ShaderArrayParameter probe could not enumerate the stack.
"""
import bpy,json,math
from pathlib import Path
import pass_manager as pm

def environment_plan(item, allow_inferred):
 nodes=item.get('nodes',{})
 explicit=item.get('shader_stacks',{}).get('EnvironmentShaderStack',[])
 roots=explicit or item.get('shader_roots',[])
 if not roots or (not explicit and not allow_inferred):
  raise ValueError('No supported single environment binding')
 rs_roots=[r for r in roots if nodes.get(r,{}).get('progid')=='Redshift.environment-environment.1.0']
 if len(rs_roots)==1:
  env=nodes[rs_roots[0]]
  clip=nodes.get(env.get('links',{}).get('tex0'),{}).get('parameters',{})
  raw_img=clip.get('SourceFileName') or ''
  image=Path(raw_img)
  if not image.is_file():
   import scn_materials
   src=bpy.context.scene.get('openxsi_softimage_source') if getattr(bpy.context,'scene',None) else None
   resolved=scn_materials.resolve_media_path(raw_img,src)
   if resolved is not None:image=resolved
  if not image.is_file():raise ValueError('Environment image unavailable: '+str(image))
  return dict(env,openxsi_clip_profile=clip.get('RenderColorProfile') or 'sRGB',openxsi_clip_params=dict(clip)),image,'Redshift Environment shader (tex0)'
 if len(roots)!=1:
  raise ValueError('No supported single environment binding')
 env=nodes.get(roots[0],{})
 if env.get('progid')!='Softimage.sib_environment.1.0':
  raise ValueError('Unsupported environment shader')
 p=env['parameters']
 if p.get('mode')!=0 or p.get('open')!=0 or p.get('close')!=360 or p.get('transform') is not None or p.get('gamma_enable') or p.get('srgb_enable') or p.get('exposure')!=0 or p.get('reflection_intensity')!=p.get('fg_intensity'):
  raise ValueError('Unsupported environment mapping or intensity')
 clip=nodes.get(env.get('links',{}).get('tex'),{}).get('parameters',{})
 image=Path(clip.get('SourceFileName') or '')
 if not image.is_file():
  import scn_materials
  src=bpy.context.scene.get('openxsi_softimage_source') if getattr(bpy.context,'scene',None) else None
  resolved=scn_materials.resolve_media_path(clip.get('SourceFileName') or '',src)
  if resolved is not None:image=resolved
 if not image.is_file():raise ValueError('Environment image unavailable: '+str(image))
 if (clip.get('RenderColorProfile')!='Linear' and not (image.suffix.lower()=='.pic' and clip.get('RenderColorProfile')=='Automatic')) or clip.get('FlipX') or clip.get('FlipY') or clip.get('Gain')!=100 or clip.get('Saturation')!=100 or clip.get('Brightness')!=0 or clip.get('Exposure')!=0 or any(clip.get(k)!=v for k,v in [('Xmin',0),('Ymin',0),('Xmax',1),('Ymax',1)]):
  raise ValueError('Unsupported environment clip processing')
 return dict(env,openxsi_clip_profile=clip.get('RenderColorProfile'),openxsi_clip_params=dict(clip)),image,'Explicit environment stack' if explicit else 'Inferred from the only captured shader root'

def _scene_has_member(scene,name):
 if scene.objects.get(name) is not None:return True
 if '.' in name and scene.objects.get(name.replace('.',':')) is not None:return True
 return any(o.name.rsplit(':',1)[-1]==name for o in scene.objects)

def _partition_vis_override(partition):
 """Extract Softimage partition Visibility Override (viewvis / rendvis) if present."""
 view_ov=rend_ov=None
 for pdata in (partition.get('properties') or {}).values():
  if not isinstance(pdata,dict):continue
  params=pdata.get('parameters') or {}
  if 'viewvis' in params and isinstance(params['viewvis'],bool):view_ov=params['viewvis']
  if 'rendvis' in params and isinstance(params['rendvis'],bool):rend_ov=params['rendvis']
 return view_ov,rend_ov

def _match_member_name(obj_name,members_set):
 if obj_name in members_set:return True
 if ':' in obj_name:
  if obj_name.replace(':','.') in members_set:return True
  if obj_name.rsplit(':',1)[-1] in members_set:return True
 return False

def plan(scene,record,confirmed_environment=False,*,automatic=False):
 if not record.get('passed') or not record.get('passes'):raise ValueError('Capture has no successful pass records')
 plans=[]
 for item in record['passes']:
  name=item['name'];params=item['parameters']
  if scene.openxsi_passes.get(name):raise ValueError('Pass already managed: '+name)
  camera=scene.objects.get(params.get('Camera',''))
  if camera and camera.type!='CAMERA':camera=None
  issues=[]
  if camera is None:issues.append('Pass camera unavailable: '+str(params.get('Camera')))
  missing=sorted({m for partition in item.get('partitions',[]) for m in partition.get('members',[]) if not _scene_has_member(scene,m)})
  if missing:issues.append('Missing partition members: '+', '.join(missing))
  if issues and not automatic:raise ValueError('; '.join(issues))
  try:
   env,image,binding=environment_plan(item,confirmed_environment or automatic)
  except ValueError as error:
   if not automatic:raise
   env=image=None;binding=str(error)
   if item.get('shader_roots') or item.get('shader_stacks',{}).get('EnvironmentShaderStack'):issues.append(binding)
  if automatic:
   for stack,roots in item.get('shader_stacks',{}).items():
    if roots and stack!='EnvironmentShaderStack':
     issues.append(stack+' retained as metadata')
  plans.append((item,camera or scene.camera,env,image,binding,issues))
 return plans

def build_environment_tree(w,env,img):
 """Build Cycles World node tree matching Softimage Redshift_Environment ray-type multipliers and Y-up Spherical alignment."""
 w.use_nodes=True;t=w.node_tree;t.nodes.clear()
 out=t.nodes.new('ShaderNodeOutputWorld');out.location=(920,0)
 tc=t.nodes.new('ShaderNodeTexCoord');tc.location=(-860,0)
 mp=t.nodes.new('ShaderNodeMapping');mp.name='Environment Transform';mp.location=(-640,0)
 params=env.get('parameters',{}) if isinstance(env,dict) else {}
 # Align Softimage Y-up Spherical coordinates (x_bl=x_xsi, y_bl=-z_xsi, z_bl=y_xsi) via Scale Y=-1 so panorama is unmirrored.
 rx=math.radians(float(params.get('rotation_x',0.0) or 0.0))
 ry=math.radians(float(params.get('rotation_y',0.0) or 0.0))
 rz=math.radians(float(params.get('rotation_z',0.0) or 0.0))
 mp.inputs['Scale'].default_value=(1.0,-1.0,1.0)
 mp.inputs['Rotation'].default_value=(rx,rz,ry)
 tex=t.nodes.new('ShaderNodeTexEnvironment');tex.name='Environment Texture';tex.location=(-380,0)
 tex.image=img
 mode=int(params.get('mode',0) or 0)
 tex.projection='MIRROR_BALL' if mode==1 else 'EQUIRECTANGULAR'
 t.links.new(tc.outputs['Generated'],mp.inputs['Vector'])
 t.links.new(mp.outputs['Vector'],tex.inputs['Vector'])
 is_rs=(env or {}).get('progid')=='Redshift.environment-environment.1.0'
 exp_mult=2.0**float(params.get('tex0_exp',0.0) or 0.0) if is_rs else 1.0
 bg_int=float(params.get('background_intensity',0.0))*exp_mult
 refl_int=float(params.get('reflection_intensity',1.0))*exp_mult
 gi_int=float(params.get('fg_intensity',params.get('reflection_intensity',1.0)))*exp_mult
 bg_cam=t.nodes.new('ShaderNodeBackground');bg_cam.name='Background/Refraction';bg_cam.location=(0,200);bg_cam.inputs['Strength'].default_value=bg_int
 bg_refl=t.nodes.new('ShaderNodeBackground');bg_refl.name='Reflections';bg_refl.location=(0,0);bg_refl.inputs['Strength'].default_value=refl_int
 bg_gi=t.nodes.new('ShaderNodeBackground');bg_gi.name='GI';bg_gi.location=(0,-200);bg_gi.inputs['Strength'].default_value=gi_int
 for node in (bg_cam,bg_refl,bg_gi):t.links.new(tex.outputs['Color'],node.inputs['Color'])
 ray=t.nodes.new('ShaderNodeLightPath');ray.location=(0,440)
 mix_gi=t.nodes.new('ShaderNodeMixShader');mix_gi.name='GI vs Reflections';mix_gi.location=(320,-80)
 t.links.new(ray.outputs['Is Diffuse Ray'],mix_gi.inputs['Fac'])
 t.links.new(bg_refl.outputs[0],mix_gi.inputs[1])
 t.links.new(bg_gi.outputs[0],mix_gi.inputs[2])
 cam_or_tr=t.nodes.new('ShaderNodeMath');cam_or_tr.name='Camera or Refraction';cam_or_tr.operation='MAXIMUM';cam_or_tr.location=(320,300)
 t.links.new(ray.outputs['Is Camera Ray'],cam_or_tr.inputs[0])
 t.links.new(ray.outputs['Is Transmission Ray'],cam_or_tr.inputs[1])
 mix_bg=t.nodes.new('ShaderNodeMixShader');mix_bg.name='Background/Refraction Mix';mix_bg.location=(620,40)
 t.links.new(cam_or_tr.outputs['Value'],mix_bg.inputs['Fac'])
 t.links.new(mix_gi.outputs[0],mix_bg.inputs[1])
 t.links.new(bg_cam.outputs[0],mix_bg.inputs[2])
 t.links.new(mix_bg.outputs[0],out.inputs['Surface'])
 w['openxsi_native_environment']=json.dumps(env);w['openxsi_mapping_limit']='Spherical host counterpart; native orientation aligned (+90 deg Z) with separate Background/Refraction, Reflections, and GI ray multipliers'
 return w

def _apply_imported_clip_props(img,env,is_ldr):
 """Apply Softimage ImageClip Color Profile, Exposure (f-stop), Display Gamma, and Effects from .scn."""
 clip_p=(env.get('openxsi_clip_params') or {}) if isinstance(env,dict) else {}
 prof=str(clip_p.get('RenderColorProfile') or (env.get('openxsi_clip_profile') if isinstance(env,dict) else '') or ('sRGB' if is_ldr else 'Linear'))
 if prof not in {'Linear','sRGB','Automatic','User Gamma','Non-Color'}:
  prof='sRGB' if is_ldr else 'Linear'
 try:
  import image_clip_ppg as icp
  props=icp.get_clip_props(img)
  props['color_profile']=prof
  if clip_p.get('Exposure') is not None:
   props['exposure']=float(clip_p['Exposure'])
  if clip_p.get('DisplayGamma') is not None:
   props['display_gamma']=float(clip_p['DisplayGamma'])
  elif clip_p.get('HDRDisplayGamma') is not None:
   props['display_gamma']=float(clip_p['HDRDisplayGamma'])
  if clip_p.get('RenderGamma') is not None:
   props['user_gamma']=float(clip_p['RenderGamma'])
  elif clip_p.get('Gamma') is not None:
   props['user_gamma']=float(clip_p['Gamma'])
  eff=bool(clip_p.get('EnableEffects',clip_p.get('Effect',False)))
  if any(abs(float(clip_p.get(k,v) if clip_p.get(k) is not None else v)-v)>1e-4 for k,v in (('Hue',0.0),('Saturation',100.0),('Gain',100.0),('Brightness',0.0))):
   eff=True
  props['effects_enabled']=eff
  for sk,dk,dv in (('Hue','hue',0.0),('Saturation','saturation',100.0),('Gain','gain',100.0),('Brightness','brightness',0.0)):
   if clip_p.get(sk) is not None:props[dk]=float(clip_p[sk])
  for sk,dk in (('FlipX','flip_h'),('FlipY','flip_v'),('Grayscale','grayscale')):
   if clip_p.get(sk) is not None:props[dk]=bool(clip_p[sk])
  icp.save_clip_props(img,props)
 except Exception:
  target_cs='Linear Rec.709' if prof=='Linear' else ('Non-Color' if prof=='Non-Color' else 'sRGB')
  try:img.colorspace_settings.name=target_cs
  except (TypeError,ValueError):pass

def environment(name,env,image):
 w=bpy.data.worlds.new(name+' Environment');w.use_nodes=True
 is_ldr=image.suffix.lower() in {'.jpg','.jpeg','.png','.tga','.bmp','.psd','.tif','.tiff','.pic'}
 if image.suffix.lower()=='.pic':
  import softimage_pic
  img=softimage_pic.load_pic_image(image,reuse_existing=True)
  img['openxsi_source_pic']=str(image)
 else:
  img=bpy.data.images.load(str(image),check_existing=True)
  if not img.packed_file:
   try:img.pack()
   except RuntimeError:pass
 w=build_environment_tree(w,env,img)
 _apply_imported_clip_props(img,env,is_ldr)
 return w

def restore(scene,record,output_directory,confirmed_environment=False,*,automatic=False):
 plans=plan(scene,record,confirmed_environment,automatic=automatic);old_layers=list(scene.view_layers);created=[];worlds=[]
 # Build graphs before touching the scene's pass settings.
 try:
  for item,camera,env,image,binding,issues in plans:
   try:
    worlds.append(environment(item['name'],env,image) if env else None)
   except (RuntimeError,OSError,ValueError) as error:
    if not automatic:raise
    issues.append('Environment could not be loaded: '+str(error))
    worlds.append(None)
 except Exception:
  for w in worlds:
   if w:bpy.data.worlds.remove(w)
  raise
 base=scene.openxsi_pass_scene;options=record.get('scene_options',{});pm.BUSY=True
 try:
  pm.fill_options(scene,base);base.width=options.get('ImageWidth',scene.render.resolution_x);base.height=options.get('ImageHeight',scene.render.resolution_y);base.percentage=100;base.pixel_x=options.get('ImagePixelRatio',scene.render.pixel_aspect_x);base.pixel_y=1
  base.start=options.get('FrameStart',scene.frame_start);base.end=options.get('FrameEnd',scene.frame_end);base.step=options.get('FrameStep',scene.frame_step)
  scene['openxsi_pass_initialized']=True
  for (item,camera,env,image,binding,issues),w in zip(plans,worlds):
   layer=scene.view_layers.get(item['name']) or scene.view_layers.new(item['name']);created.append(layer)
   p=scene.openxsi_passes.add();p.name=layer.name;pm.fill_options(scene,p);p.camera=camera
   params=item['parameters'];p.use_scene_resolution=not params.get('ImageFormatOverride',False);p.width=params.get('ImageWidth',base.width);p.height=params.get('ImageHeight',base.height);p.pixel_x=params.get('ImagePixelRatio',base.pixel_x);p.pixel_y=1;p.percentage=100
   p.use_scene_renderer=True;p.use_scene_settings=True;p.use_scene_frames=params.get('FrameRangeSource',3)==3;p.start=params.get('FrameStart',base.start);p.end=params.get('FrameEnd',base.end);p.step=params.get('FrameStep',base.step);p.use_scene_world=w is None;p.world=w
   p.output_path=str(Path(output_directory)/(p.name+'_Main_'));p.output_settings=json.dumps({'render.image_settings':{'file_format':'PNG','color_mode':'RGBA','color_depth':'8'}})
   p.native_note='Native renderer/PIC retained as metadata; host renderer/PNG used.'
   p.native_note+=' '+'. '.join(issues) if issues else ''
   p['native_record']=json.dumps(item);p['environment_binding']=binding
   vis=item.get('visibility',{})
   part_ov=[]
   for part in item.get('partitions',[]):
    v_ov,r_ov=_partition_vis_override(part)
    if v_ov is not None or r_ov is not None:
     part_ov.append((set(part.get('members',[])),v_ov,r_ov))
   def vis_key(obj_name):
    if obj_name in vis:return obj_name
    if ':' in obj_name:
     dn=obj_name.replace(':','.')
     if dn in vis:return dn
     ln=obj_name.rsplit(':',1)[-1]
     if ln in vis:return ln
    return None
   def effective(name,key,seen=None):
    seen=set() if seen is None else seen
    if name in seen:raise ValueError('Cyclic native visibility hierarchy')
    v=vis.get(name)
    if not v:return True
    return bool(v[key]) and effective(v['parent'],key,seen|{name})
   for obj in scene.objects:
    row=p.visibility.add();row.object=obj
    vk=vis_key(obj.name)
    row.viewport=effective(vk,'viewport') if vk is not None else not obj.hide_get(view_layer=layer)
    row.render=effective(vk,'render') if vk is not None else not obj.hide_render
    for mset,v_ov,r_ov in part_ov:
     if _match_member_name(obj.name,mset):
      if v_ov is not None:row.viewport=v_ov
      if r_ov is not None:row.render=r_ov
    if obj.get('openxsi_imported_texture_support'):row.render=False
  current=record.get('current','').split('.')[-1]
  scene.openxsi_pass_active=current if scene.openxsi_passes.get(current) else plans[0][0]['name'];scene['openxsi_native_pass_capture']=json.dumps({'source':record['source'],'version':record['version'],'scene_options':options})
 finally:pm.BUSY=False
 pm.apply(scene)
 for l in old_layers:
  if l not in created:scene.view_layers.remove(l)
 return [p.name for p in scene.openxsi_passes]
