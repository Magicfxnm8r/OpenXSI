"""Managed active passes: per-pass visibility, render settings and World graph.

One active pass per scene; shared object data is never copied or rebuilt.
"""
import bpy,json
from bpy.app.handlers import persistent
BUSY=False
MENU_BACKUP={}
ENGINES=[('CYCLES','Cycles',''),('BLENDER_EEVEE','EEVEE','')]

def settings(scene):
 result={}
 for name in ['render','cycles','eevee','view_settings','render.image_settings']:
  owner=scene
  try:
   for key in name.split('.'):owner=getattr(owner,key)
  except AttributeError:continue
  values={}
  for prop in owner.bl_rna.properties:
   key=prop.identifier
   if key in {'rna_type','engine','resolution_x','resolution_y','resolution_percentage','pixel_aspect_x','pixel_aspect_y'} or prop.is_readonly or prop.type not in {'BOOLEAN','INT','FLOAT','STRING','ENUM'}:continue
   try:
    val=getattr(owner,key)
    if getattr(prop,'is_array',False):val=list(val)
    json.dumps(val,allow_nan=False);values[key]=val
   except (TypeError,ValueError,AttributeError):continue
  result[name]=values
 return json.dumps(result,sort_keys=True)

def set_settings(scene,encoded):
 if not encoded:return
 content=json.loads(encoded)
 if not isinstance(content,dict):raise ValueError('Invalid stored render settings')
 for name,values in content.items():
  if name not in {'render','cycles','eevee','view_settings','render.image_settings'} or not isinstance(values,dict):raise ValueError('Invalid stored renderer group')
  owner=scene
  try:
   for key in name.split('.'):owner=getattr(owner,key)
  except AttributeError:continue
  order={'file_format':0,'view_transform':0,'color_mode':1,'color_depth':2,'look':3}
  for key,value in sorted(values.items(),key=lambda pair:(order.get(pair[0],10),pair[0])):
   prop=owner.bl_rna.properties.get(key)
   if not prop or prop.is_readonly:continue
   if getattr(owner,key)!=value:setattr(owner,key,value)

def scene_of(value):return value.id_data
def active(scene):return scene.openxsi_passes.get(scene.openxsi_pass_active)
def updated(field):return lambda self,c:changed(self,c,field)
def changed(self,c,field=''):
 global BUSY
 scene=scene_of(self)
 if BUSY or not scene.openxsi_pass_active or bpy.app.is_job_running('RENDER'):return
 desired=getattr(self,field)
 flags=json.loads(scene.get('openxsi_pass_applied_flags','{}'))
 if isinstance(self,Pass) and self.name==scene.openxsi_pass_active and field.startswith('use_scene_'):
  BUSY=True
  try:setattr(self,field,flags.get(field,True))
  finally:BUSY=False
 try:capture(scene)
 finally:
  BUSY=True
  try:setattr(self,field,desired)
  finally:BUSY=False
 apply(scene)

class Visibility(bpy.types.PropertyGroup):
 object:bpy.props.PointerProperty(type=bpy.types.Object)
 viewport:bpy.props.BoolProperty(name='Viewport',default=True,update=updated('viewport'))
 render:bpy.props.BoolProperty(name='Render',default=True,update=updated('render'))

class Pass(bpy.types.PropertyGroup):
 camera:bpy.props.PointerProperty(name='Pass Camera',type=bpy.types.Object,poll=lambda self,o:o.type=='CAMERA',update=updated('camera'))
 use_scene_resolution:bpy.props.BoolProperty(name='Use Scene Render Options',default=True,update=updated('use_scene_resolution'))
 width:bpy.props.IntProperty(name='Width',default=1920,min=4,max=65536,update=updated('width'))
 height:bpy.props.IntProperty(name='Height',default=1080,min=4,max=65536,update=updated('height'))
 percentage:bpy.props.IntProperty(name='Scale %',default=100,min=1,max=100,update=updated('percentage'))
 pixel_x:bpy.props.FloatProperty(name='Pixel Aspect X',default=1,min=.01,max=100,update=updated('pixel_x'))
 pixel_y:bpy.props.FloatProperty(name='Pixel Aspect Y',default=1,min=.01,max=100,update=updated('pixel_y'))
 use_scene_renderer:bpy.props.BoolProperty(name='Use Scene Renderer',default=True,update=updated('use_scene_renderer'))
 engine:bpy.props.EnumProperty(name='Pass Renderer',items=ENGINES,default='CYCLES',update=updated('engine'))
 use_scene_settings:bpy.props.BoolProperty(name='Use Scene Renderer Options',default=True,update=updated('use_scene_settings'))
 renderer_settings:bpy.props.StringProperty()
 output_path:bpy.props.StringProperty(name='Output File Prefix',subtype='FILE_PATH',update=updated('output_path'))
 output_settings:bpy.props.StringProperty()
 use_scene_frames:bpy.props.BoolProperty(name='Use Scene Frame Range',default=True,update=updated('use_scene_frames'))
 start:bpy.props.IntProperty(name='Start',default=1,update=updated('start'))
 end:bpy.props.IntProperty(name='End',default=100,update=updated('end'))
 step:bpy.props.IntProperty(name='Step',default=1,min=1,max=100,update=updated('step'))
 use_scene_world:bpy.props.BoolProperty(name='Use Scene Environment',default=True,update=updated('use_scene_world'))
 world:bpy.props.PointerProperty(name='Environment Shader',type=bpy.types.World,update=updated('world'))
 visibility:bpy.props.CollectionProperty(type=Visibility)
 visibility_index:bpy.props.IntProperty()
 native_note:bpy.props.StringProperty()

class SceneOptions(bpy.types.PropertyGroup):
 width:bpy.props.IntProperty(name='Width',default=1920,min=4,max=65536,update=updated('width'))
 height:bpy.props.IntProperty(name='Height',default=1080,min=4,max=65536,update=updated('height'))
 percentage:bpy.props.IntProperty(name='Scale %',default=100,min=1,max=100,update=updated('percentage'))
 pixel_x:bpy.props.FloatProperty(name='Pixel Aspect X',default=1,min=.01,max=100,update=updated('pixel_x'))
 pixel_y:bpy.props.FloatProperty(name='Pixel Aspect Y',default=1,min=.01,max=100,update=updated('pixel_y'))
 engine:bpy.props.EnumProperty(name='Scene Renderer',items=ENGINES,default='CYCLES',update=updated('engine'))
 start:bpy.props.IntProperty(name='Start',default=1,update=updated('start'))
 end:bpy.props.IntProperty(name='End',default=100,update=updated('end'))
 step:bpy.props.IntProperty(name='Step',default=1,min=1,max=100,update=updated('step'))
 world:bpy.props.PointerProperty(name='Scene Environment',type=bpy.types.World,update=updated('world'))
 renderer_settings:bpy.props.StringProperty()

def fill_options(scene,target):
 r=scene.render
 for key,val in [('width',r.resolution_x),('height',r.resolution_y),('percentage',r.resolution_percentage),('pixel_x',r.pixel_aspect_x),('pixel_y',r.pixel_aspect_y),('start',scene.frame_start),('end',scene.frame_end),('step',scene.frame_step)]:setattr(target,key,val)
 if r.engine in {e[0] for e in ENGINES}:target.engine=r.engine
 target.world=scene.world
 target.renderer_settings=settings(scene)
 if hasattr(target,'output_path'):
  target.output_path=scene.render.filepath
  target.output_settings=json.dumps({'render.image_settings':json.loads(settings(scene)).get('render.image_settings',{})})

def complete_visibility(scene,p,layer):
 present={row.object for row in p.visibility if row.object}
 for obj in scene.objects:
  if obj in present:continue
  row=p.visibility.add();row.object=obj;row.viewport=not obj.hide_get(view_layer=layer);row.render=not obj.hide_render

def ensure(scene,layer=None):
 global BUSY
 if BUSY:return active(scene)
 layer=layer or scene.view_layers[0]
 BUSY=True
 try:
  if not scene.get('openxsi_pass_initialized'):
   fill_options(scene,scene.openxsi_pass_scene);scene['openxsi_pass_initialized']=True
  p=scene.openxsi_passes.get(layer.name)
  if p is None:
   p=scene.openxsi_passes.add();p.name=layer.name;p.camera=scene.camera;fill_options(scene,p);complete_visibility(scene,p,layer)
  if not scene.openxsi_pass_active:scene.openxsi_pass_active=layer.name
 finally:BUSY=False
 return p

def capture(scene):
 global BUSY
 p=active(scene)
 if not p:return
 layer=scene.view_layers.get(p.name)
 if not layer:return
 BUSY=True
 try:
  complete_visibility(scene,p,layer)
  for row in p.visibility:
   if row.object and row.object.name in scene.objects:row.viewport=not row.object.hide_get(view_layer=layer);row.render=not row.object.hide_render
  p.camera=scene.camera
  base=scene.openxsi_pass_scene;r=scene.render
  res=base if p.use_scene_resolution else p
  for key,val in [('width',r.resolution_x),('height',r.resolution_y),('percentage',r.resolution_percentage),('pixel_x',r.pixel_aspect_x),('pixel_y',r.pixel_aspect_y)]:setattr(res,key,val)
  renderer=base if p.use_scene_renderer else p
  if r.engine in {e[0] for e in ENGINES}:renderer.engine=r.engine
  p.output_path=r.filepath;p.output_settings=json.dumps({'render.image_settings':json.loads(settings(scene)).get('render.image_settings',{})})
  if p.use_scene_world:base.world=scene.world
  else:p.world=scene.world
  (base if p.use_scene_settings else p).renderer_settings=settings(scene)
 finally:BUSY=False

def apply(scene):
 global BUSY
 if BUSY:return
 p=active(scene)
 if not p:return
 layer=scene.view_layers.get(p.name)
 if not layer:return
 base=scene.openxsi_pass_scene;BUSY=True
 try:
  complete_visibility(scene,p,layer)
  for row in p.visibility:
   obj=row.object
   if obj and obj.hide_render!=(not row.render) and (obj.library or len(obj.users_scene)>1):raise ValueError('Render visibility requires a local object belonging to one scene: '+obj.name)
  scene.render.engine=(base if p.use_scene_renderer else p).engine
  set_settings(scene,(base if p.use_scene_settings else p).renderer_settings)
  for row in p.visibility:
   obj=row.object
   if obj and obj.name in scene.objects:
    obj.hide_set(not row.viewport,view_layer=layer);obj.hide_render=not row.render
  res=base if p.use_scene_resolution else p;r=scene.render
  r.resolution_x=res.width;r.resolution_y=res.height;r.resolution_percentage=res.percentage;r.pixel_aspect_x=res.pixel_x;r.pixel_aspect_y=res.pixel_y
  set_settings(scene,p.output_settings);r.filepath=p.output_path
  r.engine=(base if p.use_scene_renderer else p).engine
  previous_camera=scene.camera
  if p.camera and p.camera.name in scene.objects:scene.camera=p.camera
  scene.world=base.world if p.use_scene_world else p.world
  for w in bpy.context.window_manager.windows:
   if w.scene==scene and not w.screen.get('openxsi_pass_switch_exempt'):
    w.view_layer=layer
    if scene.openxsi_pass_follow_camera and scene.camera!=previous_camera:
     for area in __import__('layout_state').views(w.screen):
      space=area.spaces.active
      if space.region_3d.view_perspective=='CAMERA' and space.camera==previous_camera:
       space.camera=scene.camera
       with bpy.context.temp_override(window=w,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):__import__('layout_state').sync_camera_view(bpy.context)
  if hasattr(scene,'openxsi_render_layer'):scene.openxsi_render_layer=layer.name
  for render_layer in scene.view_layers:
   enabled=render_layer.name==p.name
   if render_layer.use!=enabled:render_layer.use=enabled
  scene['openxsi_pass_applied_flags']=json.dumps({key:getattr(p,key) for key in ['use_scene_resolution','use_scene_renderer','use_scene_settings','use_scene_frames','use_scene_world']})
  __import__('scn_materials').configure_lights(scene)
 finally:BUSY=False

def activate(c,name):
 if bpy.app.is_job_running('RENDER'):raise ValueError('Wait for the current render before switching passes')
 if c.mode!='OBJECT':raise ValueError('Switch to Object mode before changing passes')
 scene=c.scene;layer=scene.view_layers.get(name)
 if not layer:raise ValueError('Render pass no longer exists')
 ensure(scene,c.view_layer);capture(scene);previous=scene.openxsi_pass_active;ensure(scene,layer);scene.openxsi_pass_active=name
 try:apply(scene)
 except Exception:
  scene.openxsi_pass_active=previous;apply(scene);raise
 return active(scene)

def duplicate(c,name):
 global BUSY
 if bpy.app.is_job_running('RENDER'):raise ValueError('Wait for the current render before creating a pass')
 if not name.strip():raise ValueError('Enter a pass name')
 ensure(c.scene,c.view_layer);capture(c.scene);old=active(c.scene);layer=c.scene.view_layers.new(name.strip());p=ensure(c.scene,layer);BUSY=True
 try:
  for prop in ['camera','use_scene_resolution','width','height','percentage','pixel_x','pixel_y','use_scene_renderer','engine','use_scene_settings','renderer_settings','output_path','output_settings','use_scene_frames','start','end','step','use_scene_world','world']:setattr(p,prop,getattr(old,prop))
  if not old.use_scene_world and old.world:p.world=old.world.copy();p.world.name=p.name+' Environment'
  p.visibility.clear()
  for row in old.visibility:
   other=p.visibility.add();other.object=row.object;other.viewport=row.viewport;other.render=row.render
 finally:BUSY=False
 activate(c,layer.name);return p

def prepare_render(c,engine=None):
 ensure(c.scene,c.view_layer);capture(c.scene)
 if engine in {v[0] for v in ENGINES}:
  p=active(c.scene)
  if p.use_scene_renderer:c.scene.openxsi_pass_scene.engine=engine
  else:p.engine=engine
 apply(c.scene)

def begin_animation(scene):
 p=active(scene);frames=scene.openxsi_pass_scene if p.use_scene_frames else p
 if frames.end<frames.start:raise ValueError('Pass end frame must not precede start')
 before=(scene.frame_start,scene.frame_end,scene.frame_step,scene.frame_current)
 scene.frame_start=frames.start;scene.frame_end=frames.end;scene.frame_step=frames.step
 return before

def end_animation(scene,before):
 if before is not None:
  scene.frame_start,scene.frame_end,scene.frame_step=before[:3];scene.frame_set(before[3])

@persistent
def render_pre(scene):
 return
@persistent
def render_done(scene):
 return
@persistent
def restore_state(_):
 for scene in bpy.data.scenes:
  if active(scene):apply(scene)

class ObjectRows(bpy.types.UIList):
 def draw_item(self,c,layout,data,item,icon,active_data,active_propname,index):
  if not item.object:return
  layout.label(text=item.object.name,icon='OBJECT_DATA');layout.prop(item,'viewport',text='',icon='HIDE_OFF' if item.viewport else 'HIDE_ON');render=layout.row();render.enabled=not item.object.library and len(item.object.users_scene)==1;render.prop(item,'render',text='',icon='RESTRICT_RENDER_OFF' if item.render else 'RESTRICT_RENDER_ON')

class Settings(bpy.types.Operator):
 bl_idname='openxsi.pass_settings';bl_label='Pass Properties'
 tab:bpy.props.EnumProperty(items=[('OUTPUT','Output',''),('VISIBILITY','Visibility',''),('SHADERS','Pass Shaders',''),('SCENE','Scene Render Options','')],default='OUTPUT')
 def invoke(self,c,e):ensure(c.scene,c.view_layer);capture(c.scene);return c.window_manager.invoke_popup(self,width=470)
 def execute(self,c):return {'FINISHED'}
 def draw(self,c):
  l=self.layout;p=active(c.scene)
  if not p:l.label(text='Choose a render pass');return
  l.enabled=not bpy.app.is_job_running('RENDER');header=l.row();header.label(text='Scene Render Options' if self.tab=='SCENE' else 'Passes: '+p.name,icon='RENDERLAYERS');header.operator('openxsi.pass_rename',text='',icon='GREASEPENCIL');l.prop(self,'tab',expand=True)
  if self.tab in {'OUTPUT','SCENE'}:
   target=c.scene.openxsi_pass_scene if self.tab=='SCENE' else p
   if self.tab=='OUTPUT':
    l.prop(p,'camera');l.prop(c.scene,'openxsi_pass_follow_camera');l.prop(p,'use_scene_renderer');row=l.column();row.enabled=not p.use_scene_renderer;row.prop(p,'engine');l.prop(p,'use_scene_settings');l.operator('openxsi.pass_renderer_options',text='Edit Renderer Options...');l.prop(p,'use_scene_resolution')
   else:l.prop(target,'engine');l.prop(target,'world')
   box=l.box();box.label(text='Pass Output Resolution' if self.tab=='OUTPUT' else 'Scene Output Resolution');box.enabled=self.tab=='SCENE' or not p.use_scene_resolution
   row=box.row(align=True);row.prop(target,'width');row.prop(target,'height');box.prop(target,'percentage');row=box.row(align=True);row.prop(target,'pixel_x');row.prop(target,'pixel_y')
   if self.tab=='OUTPUT':l.prop(p,'use_scene_frames')
   box=l.box();box.enabled=self.tab=='SCENE' or not p.use_scene_frames;row=box.row(align=True)
   for key in ['start','end','step']:row.prop(target,key)
   if self.tab=='OUTPUT':
    l.prop(p,'output_path');l.prop(c.scene.render.image_settings,'file_format',text='Output Format');row=l.row();row.operator('openxsi.pass_render',text='Preview Pass').animation=False;row.operator('openxsi.pass_render',text='Render Pass Frames').animation=True
   if p.native_note:l.label(text=p.native_note,icon='INFO')
  elif self.tab=='VISIBILITY':
   l.label(text='Object                 Viewport / Render');l.template_list('OPENXSI_UL_pass_objects','',p,'visibility',p,'visibility_index',rows=12)
  else:
   l.prop(p,'use_scene_world');col=l.column();col.enabled=not p.use_scene_world;col.prop(p,'world');col.operator('openxsi.pass_environment',text='New Environment').action='NEW';col.operator('openxsi.pass_environment',text='Load Environment Image...').action='IMAGE';col.operator('openxsi.pass_environment',text='Edit Environment Nodes').action='EDIT'
   world=c.scene.openxsi_pass_scene.world if p.use_scene_world else p.world
   if world and world.use_nodes:
    node=next((n for n in world.node_tree.nodes if n.type=='BACKGROUND'),None)
    if node:
     if not node.inputs['Color'].is_linked:l.prop(node.inputs['Color'],'default_value',text='Environment Color')
     l.prop(node.inputs['Strength'],'default_value',text='Environment Strength')

ObjectRows.bl_idname='OPENXSI_UL_pass_objects'
class New(bpy.types.Operator):
 bl_idname='openxsi.pass_new';bl_label='Duplicate Current Pass';bl_options={'REGISTER','UNDO'}
 name:bpy.props.StringProperty(default='New_Pass',name='Pass Name')
 def invoke(self,c,e):return c.window_manager.invoke_props_dialog(self)
 def execute(self,c):
  try:duplicate(c,self.name)
  except ValueError as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class Environment(bpy.types.Operator):
 bl_idname='openxsi.pass_environment';bl_label='Pass Environment';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[('NEW','New',''),('IMAGE','Image',''),('EDIT','Edit','')])
 filepath:bpy.props.StringProperty(subtype='FILE_PATH')
 def invoke(self,c,e):
  if self.action=='IMAGE':c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  return self.execute(c)
 def execute(self,c):
  ensure(c.scene,c.view_layer);p=active(c.scene)
  if self.action=='EDIT':
   if not p.world:self.report({'ERROR'},'Choose an environment first');return {'CANCELLED'}
   new=editor_window(c)
   if new:
    area=new.screen.areas[0];area.type='NODE_EDITOR';area.ui_type='ShaderNodeTree';area.spaces.active.shader_type='WORLD'
   return {'FINISHED'}
  image=None
  if self.action=='IMAGE':
   try:image=bpy.data.images.load(self.filepath,check_existing=True)
   except RuntimeError as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  source=p.world or c.scene.world;world=source.copy() if source else bpy.data.worlds.new(p.name+' Environment');world.name=p.name+' Environment';world.use_nodes=True
  if image:
   tree=world.node_tree;tree.nodes.clear();output=tree.nodes.new('ShaderNodeOutputWorld');background=tree.nodes.new('ShaderNodeBackground');texture=tree.nodes.new('ShaderNodeTexEnvironment');texture.image=image;tree.links.new(texture.outputs['Color'],background.inputs['Color']);tree.links.new(background.outputs[0],output.inputs['Surface'])
  p.world=world;p.use_scene_world=False;apply(c.scene);return {'FINISHED'}

class RendererOptions(bpy.types.Operator):
 bl_idname='openxsi.pass_renderer_options';bl_label='Renderer Options'
 def execute(self,c):
  ensure(c.scene,c.view_layer);apply(c.scene);new=editor_window(c)
  if new:
   area=new.screen.areas[0];area.type='PROPERTIES';area.spaces.active.context='RENDER'
  return {'FINISHED'}

def editor_window(c):
 before=set(c.window_manager.windows);area=__import__('xsi_layout').target_view(c)
 if not area:raise ValueError('Open a viewport before opening renderer or environment properties')
 with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
 return next((w for w in c.window_manager.windows if w not in before),None)

class Rename(bpy.types.Operator):
 bl_idname='openxsi.pass_rename';bl_label='Rename Pass';bl_options={'REGISTER','UNDO'}
 name:bpy.props.StringProperty(name='Pass Name')
 def invoke(self,c,e):ensure(c.scene,c.view_layer);self.name=active(c.scene).name;return c.window_manager.invoke_props_dialog(self)
 def execute(self,c):
  if bpy.app.is_job_running('RENDER') or not self.name.strip():return {'CANCELLED'}
  ensure(c.scene,c.view_layer);capture(c.scene);p=active(c.scene);layer=c.scene.view_layers[p.name];layer.name=self.name.strip();p.name=layer.name;c.scene.openxsi_pass_active=layer.name;apply(c.scene);return {'FINISHED'}

class Delete(bpy.types.Operator):
 bl_idname='openxsi.pass_delete';bl_label='Delete Current Pass';bl_options={'REGISTER','UNDO'}
 def execute(self,c):
  if bpy.app.is_job_running('RENDER'):self.report({'ERROR'},'A render is running');return {'CANCELLED'}
  if len(c.scene.view_layers)<2:self.report({'ERROR'},'Keep at least one render pass');return {'CANCELLED'}
  old=c.view_layer;name=old.name;target=next(l for l in c.scene.view_layers if l!=old);activate(c,target.name);c.scene.view_layers.remove(old)
  index=c.scene.openxsi_passes.find(name)
  if index>=0:c.scene.openxsi_passes.remove(index)
  return {'FINISHED'}

class Render(bpy.types.Operator):
 bl_idname='openxsi.pass_render';bl_label='Render Active Pass'
 animation:bpy.props.BoolProperty(default=False)
 def execute(self,c):
  try:return __import__('render_preview').render_window(c,c.scene.render.engine,animation=self.animation)
  except (ValueError,RuntimeError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}

CLASSES=[Visibility,Pass,SceneOptions,ObjectRows,Settings,New,Environment,RendererOptions,Rename,Delete,Render]
def register():
 for cls in CLASSES:bpy.utils.register_class(cls)
 bpy.types.Scene.openxsi_passes=bpy.props.CollectionProperty(type=Pass);bpy.types.Scene.openxsi_pass_scene=bpy.props.PointerProperty(type=SceneOptions);bpy.types.Scene.openxsi_pass_active=bpy.props.StringProperty()
 bpy.types.Scene.openxsi_pass_follow_camera=bpy.props.BoolProperty(name='Camera Views Follow Pass',default=True)
 for sequence,fn in [(bpy.app.handlers.load_post,restore_state),(bpy.app.handlers.undo_post,restore_state),(bpy.app.handlers.redo_post,restore_state)]:sequence.append(fn)
 menus=__import__('menu_system')
 for path,entry in {'Render/Render/Render/Scene Options...':('openxsi.pass_settings',{'tab':'SCENE'}),'Render/Render/Render/Pass Options...':('openxsi.pass_settings',{'tab':'OUTPUT'}),'Render/Render/Render/Renderer Options...':('openxsi.pass_renderer_options',{}),'Render/Pass/Edit/Edit Current Pass':('openxsi.pass_settings',{}),'Render/Pass/Edit/Duplicate Current Pass':('openxsi.pass_new',{}),'Render/Pass/Edit/Delete Current Pass':('openxsi.pass_delete',{})}.items():
  MENU_BACKUP[path]=menus.COMMANDS.get(path);menus.COMMANDS[path]=entry
def unregister():
 menus=__import__('menu_system')
 for path,entry in MENU_BACKUP.items():
  if entry is None:menus.COMMANDS.pop(path,None)
  else:menus.COMMANDS[path]=entry
 MENU_BACKUP.clear()
 for sequence,fn in [(bpy.app.handlers.load_post,restore_state),(bpy.app.handlers.undo_post,restore_state),(bpy.app.handlers.redo_post,restore_state)]:
  if fn in sequence:sequence.remove(fn)
 for name in ['openxsi_passes','openxsi_pass_scene','openxsi_pass_active','openxsi_pass_follow_camera']:delattr(bpy.types.Scene,name)
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

