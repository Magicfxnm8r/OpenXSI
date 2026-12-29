"""Viewport render borders and bounded Cycles preview refresh policies."""
import bpy,json,time
import layout_state
MAPPINGS={}
def add(tail,command,**props):MAPPINGS['Render/Render/'+tail]=('openxsi.region_workflow',dict(command=command,**props))
add('Regions/Hide/Unhide','HIDE')
for label,mode in [('Camera, Time and Region State','STATE'),('Interactive','INTERACTIVE'),('Manual','MANUAL')]:add('Regions/Refresh Mode/'+label,'REFRESH',mode=mode)
for label,mode in [('Active Viewport to All Viewports','ALL'),('Active Viewport to Current Pass','PASS'),('Active Viewport to Global Renderer','GLOBAL'),('Current Pass to Active Viewport','FROM_PASS')]:add('Regions/Region Copy/'+label,'COPY',mode=mode)
add('Regions/Track Selection','TRACK')
MAPPINGS['Render/Render/Render/Copy Render Options...']=('openxsi.region_workflow',dict(command='OPTIONS'))
MAPPINGS['View/Rendering/Texturing/Copy Render Options']=('openxsi.region_workflow',dict(command='OPTIONS'))
def view(c):
 return c.area if c.area and c.area in layout_state.views(c.screen) else __import__('xsi_layout').target_view(c)
def bounds(space):return [space.render_border_min_x,space.render_border_min_y,space.render_border_max_x,space.render_border_max_y]
def set_bounds(space,values):
 space.render_border_min_x,space.render_border_min_y,space.render_border_max_x,space.render_border_max_y=values
def render_bounds(render):return [render.border_min_x,render.border_min_y,render.border_max_x,render.border_max_y]
def available(path,c):return bool(c.screen and view(c) and (MAPPINGS[path][1]['command']!='REFRESH' or c.scene.render.engine=='CYCLES'))
def copy_options(source,target):
 if source==target:raise ValueError('Choose a different source scene')
 # Shared, engine-independent image/render settings only; no shader/world/engine replacement.
 for key in ['resolution_x','resolution_y','resolution_percentage','pixel_aspect_x','pixel_aspect_y','fps','fps_base','film_transparent','use_border','use_crop_to_border','border_min_x','border_min_y','border_max_x','border_max_y']:
  setattr(target.render,key,getattr(source.render,key))
 for key in ['file_format','color_mode','color_depth','compression']:
  try:setattr(target.render.image_settings,key,getattr(source.render.image_settings,key))
  except (TypeError,ValueError):pass
def track(c,area):
 from bpy_extras.view3d_utils import location_3d_to_region_2d
 from mathutils import Vector
 region=next((r for r in area.regions if r.type=='WINDOW'),None)
 if not region:return False
 projected=[]
 for obj in c.selected_objects:
  if obj.type=='EMPTY':verts=[obj.matrix_world.translation]
  else:verts=[obj.matrix_world@Vector(p) for p in obj.bound_box]
  for point in verts:
   xy=location_3d_to_region_2d(region,area.spaces.active.region_3d,point)
   if xy is not None:projected.append(xy)
 if not projected:return False
 xs=[p.x/region.width for p in projected];ys=[p.y/region.height for p in projected];x0=max(0,min(xs)-.02);y0=max(0,min(ys)-.02);x1=min(1,max(xs)+.02);y1=min(1,max(ys)+.02)
 if x0>=x1 or y0>=y1:return False
 set_bounds(area.spaces.active,[x0,y0,x1,y1]);area.spaces.active.use_render_border=True;return True
STATE={}
def set_pause(scene,value):
 if bpy.context.area:scene.cycles.preview_pause=value;return
 for window in bpy.context.window_manager.windows:
  if window.scene!=scene:continue
  area=next(iter(layout_state.views(window.screen)),None)
  if area:
   with bpy.context.temp_override(window=window,area=area):scene.cycles.preview_pause=value
   return
def update_pause(scene,stamp,now=None):
 now=time.monotonic() if now is None else now;old=STATE.get(scene.as_pointer())
 if not old or old[0]!=stamp:STATE[scene.as_pointer()]=(stamp,now);set_pause(scene,False)
 elif now-old[1]>2:set_pause(scene,True)
def tick():
 for window in bpy.context.window_manager.windows:
  sc=window.scene;mode=sc.get('openxsi_region_refresh')
  if sc.render.engine=='CYCLES' and mode=='STATE':
   camera=sc.camera;stamp=(sc.frame_current,repr(camera.matrix_world[:] if camera else None),camera.data.lens if camera else None,tuple(tuple(bounds(a.spaces.active)) for a in layout_state.views(window.screen)))
   update_pause(sc,stamp)
  if window.screen.get('openxsi_region_track'):
   area=next((a for a in layout_state.views(window.screen) if str(a.as_pointer())==window.screen.get('openxsi_region_track')),None)
   if area:
    with bpy.context.temp_override(window=window,area=area):track(bpy.context,area)
 return .25
class RegionWorkflow(bpy.types.Operator):
 bl_idname='openxsi.region_workflow';bl_label='Render Region';bl_options={'REGISTER','UNDO'}
 command:bpy.props.StringProperty();mode:bpy.props.StringProperty();source:bpy.props.StringProperty(name='Source Scene')
 def invoke(self,c,event):
  if self.command=='OPTIONS':return c.window_manager.invoke_props_dialog(self,width=350)
  return self.execute(c)
 def draw(self,c):
  self.layout.prop_search(self,'source',bpy.data,'scenes');self.layout.label(text='Image size, format, timing and border settings only')
 def execute(self,c):
  try:
   area=view(c)
   if not area:raise ValueError('Open an OpenXSI viewport first')
   space=area.spaces.active;cmd=self.command
   if cmd=='HIDE':space.use_render_border=not space.use_render_border
   elif cmd=='REFRESH':
    if c.scene.render.engine!='CYCLES':raise ValueError('Refresh policies currently require the Cycles viewport renderer')
    c.scene['openxsi_region_refresh']=self.mode;space.shading.type='RENDERED';c.scene.cycles.preview_pause=self.mode=='MANUAL';STATE.pop(c.scene.as_pointer(),None)
   elif cmd=='COPY':
    values=bounds(space)
    if self.mode=='ALL':
     for a in layout_state.views(c.screen):set_bounds(a.spaces.active,values);a.spaces.active.use_render_border=space.use_render_border
    elif self.mode in {'PASS','GLOBAL'}:
     render=c.scene.render;render.border_min_x,render.border_min_y,render.border_max_x,render.border_max_y=values;render.use_border=space.use_render_border
     if self.mode=='PASS':c.view_layer['openxsi_render_border']=values
    elif self.mode=='FROM_PASS':set_bounds(space,list(c.view_layer.get('openxsi_render_border',render_bounds(c.scene.render))));space.use_render_border=c.scene.render.use_border
   elif cmd=='TRACK':c.screen['openxsi_region_track']='' if c.screen.get('openxsi_region_track') else str(area.as_pointer());track(c,area)
   elif cmd=='OPTIONS':
    source=bpy.data.scenes.get(self.source)
    if not source:raise ValueError('Choose an existing source scene')
    copy_options(source,c.scene)
   else:raise ValueError('Unknown render region command')
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]='Host render-border counterpart. Refresh policies require Cycles; STATE uses a two-second camera/time/border settle period. Selection tracks projected bounds. Per-pass settings share the scene renderer; native update triggers and render regions remain different.'
def register():
 bpy.utils.register_class(RegionWorkflow)
 if not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=.25,persistent=True)
def unregister():
 if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
 STATE.clear();bpy.utils.unregister_class(RegionWorkflow)
