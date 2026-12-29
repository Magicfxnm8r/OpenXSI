"""Per-space construction display using region snapshots, never render modifiers.

Local-view membership suppresses native geometry only in the affected viewport.
GPU snapshots contain no scene objects and therefore cannot enter a render.
"""
import bpy,json,gpu
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
import construction_modes as cm
STATES={};CACHE={};DIRTY=True;BUSY=False;DRAW=None;RENDERING=False;ERROR='';WATCH=set();RUNNING=False;EDIT_FLAGS={};SIGNATURE=None

def views(screen):return __import__('layout_state').views(screen)
def _live_window_area(win_ptr, area_ptr):
 """Safely resolve a live (window, area) pair without ever touching a freed wmWindow*."""
 if not win_ptr or not area_ptr:return None,None
 for w in bpy.context.window_manager.windows:
  if w.as_pointer()!=win_ptr:continue
  if not getattr(w,'workspace',None) or not w.screen:return None,None
  for a in w.screen.areas:
   if a.as_pointer()==area_ptr and a.type=='VIEW_3D':
    return w,a
 return None,None

def state(c):
 key=c.space_data.as_pointer()
 areas=sorted(views(c.screen),key=lambda a:(-a.y,a.x))
 slot=c.screen.name+':'+str(areas.index(c.area) if c.area in areas else 0)
 wptr=c.window.as_pointer() if c.window else 0
 aptr=c.area.as_pointer() if c.area else 0
 if key not in STATES:
  saved=json.loads(c.scene.get('ox_view_region_settings','{}')).get(slot,{})
  STATES[key]=dict(mode=saved.get('mode','RESULT'),feedback=saved.get('feedback',True),points=saved.get('points',False),slot=slot,local=None,initial=None,area_ptr=aptr,window_ptr=wptr)
 elif not c.screen.show_fullscreen:STATES[key]['slot']=slot
 STATES[key]['area_ptr']=aptr;STATES[key]['window_ptr']=wptr
 return STATES[key]
def save(c,s):
 data=json.loads(c.scene.get('ox_view_region_settings','{}'));data[s['slot']]={k:s[k] for k in ['mode','feedback','points']};c.scene['ox_view_region_settings']=json.dumps(data)
def label(c):
 s=state(c)
 if not s['feedback']:return ''
 mode=cm.LABELS[c.scene.openxsi_construction_mode]
 text=mode if s['mode']=='SYNC' else 'Result ['+mode+']'
 return text+(' - '+ERROR if ERROR and s['mode']=='SYNC' else '')
def eligible(o):return o.type=='MESH' and not o.get('ox_shape_helper') and (cm.managed(o) or bool(o.get('ox_region_uids')))
def sample(o,kind):
 """Sample active regional drafts without committing or changing the source."""
 if o.mode=='EDIT':o.update_from_editmode()
 is_draft=cm.draft(o)
 if not is_draft and o.mode!='EDIT':return cm.capture(o,kind)
 original=o['ox_region_original'] if is_draft else o.data;reference=o.get('ox_region_reference')
 if is_draft and not cm.same_topology(o.data,reference):raise ValueError('Finish or cancel the topology-changing regional draft')
 clone=o.copy();clone.data=original.copy();clone.name='_OpenXSI_RegionSample';clone['ox_shape_helper']=True;clone.hide_render=True
 for key in ['ox_region_original','ox_region_reference','ox_region_kind','ox_region_modifier_states','ox_edit_replace','ox_edit_weight_before']:clone.pop(key,None)
 bpy.context.scene.collection.objects.link(clone);created=None
 try:
  flags=json.loads(o.get('ox_region_modifier_states','{}'))
  for m in clone.modifiers:
   if m.name in flags:m.show_viewport,m.show_render=flags[m.name]
  if is_draft:
   offsets=[v.co-reference.vertices[i].co for i,v in enumerate(o.data.vertices)]
   created=cm.add_layer(clone,o['ox_region_kind'],offsets,'Display Working Edit',True)
  return cm.capture(clone,kind)
 finally:
  if created:cm.remove_layer(clone,created)
  data=clone.data;bpy.data.objects.remove(clone,do_unlink=True)
  if not data.users:bpy.data.meshes.remove(data)

def free_cache():
 for entry in CACHE.values():
  try:
   mesh=entry['mesh']
   if mesh.users==0:bpy.data.meshes.remove(mesh)
  except ReferenceError:pass
 CACHE.clear()

def rebuild(scene):
 global BUSY,DIRTY,ERROR
 if BUSY or RENDERING:return
 BUSY=True;ERROR='';new={}
 try:
  kinds={scene.openxsi_construction_mode,'SECONDARY'}
  for o in list(scene.objects):
   if not eligible(o):continue
   for kind in kinds:
    mesh=sample(o,kind);mesh.calc_loop_triangles()
    new[(o.as_pointer(),kind)]=dict(mesh=mesh,object=o)
  free_cache();CACHE.update(new);DIRTY=False
 except (ValueError,RuntimeError) as error:
  for entry in new.values():
   if not entry['mesh'].users:bpy.data.meshes.remove(entry['mesh'])
  ERROR=str(error)
 finally:BUSY=False

def release(c,s):
 if s['local'] is None:return
 space=c.space_data
 if space.local_view:
  if s['local']=='OWNED':bpy.ops.view3d.localview(frame_selected=False)
  else:
   members=s['initial']
   for o in c.scene.objects:o.local_view_set(space,o.as_pointer() in members)
 s['local']=None;s['initial']=None

def reconcile(c,s):
 if ERROR:release(c,s);return
 targets=[o for o in c.scene.objects if eligible(o) and (s['mode']=='SYNC' or cm.draft(o) or o.mode=='EDIT') and not o.hide_get() and not o.hide_viewport]
 if not targets:release(c,s);return
 if s['local'] is None:
  if c.space_data.local_view:
   s['local']='EXISTING';s['initial']={o.as_pointer() for o in c.scene.objects if o.local_view_get(c.space_data)}
  else:
   # The operator uses selection only to initialize its own per-space bitmask.
   selected=list(c.selected_objects);active=c.view_layer.objects.active
   objects=[o for o in c.view_layer.objects if not o.hide_get() and not o.hide_viewport]
   for o in objects:o.select_set(True)
   bpy.ops.view3d.localview(frame_selected=False)
   for o in objects:o.select_set(o in selected)
   c.view_layer.objects.active=active;s['local']='OWNED'
 if not c.space_data.local_view:s['local']=None;return
 initial=s['initial']
 for o in c.scene.objects:
  included=initial is None or o.as_pointer() in initial
  editing=o.mode=='EDIT' and s['mode']=='SYNC'
  value=included and (o not in targets or editing)
  if o.local_view_get(c.space_data)!=value:o.local_view_set(c.space_data,value)

def draw():
 c=bpy.context
 if RENDERING or not c.area or c.area.type!='VIEW_3D' or not c.screen or c.screen.get('openxsi_ppg_title') or c.screen.get('openxsi_material_manager') or c.screen.get('openxsi_floating_menu') or __import__('layout_state').is_toolbar(c.area):return
 s=state(c);kind=c.scene.openxsi_construction_mode if s['mode']=='SYNC' else 'SECONDARY'
 shader=gpu.shader.from_builtin('UNIFORM_COLOR');gpu.state.depth_test_set('LESS_EQUAL')
 try:
  for (ptr,stage),entry in CACHE.items():
   if stage!=kind:continue
   o=entry['object']
   if o.name not in c.scene.objects or o.hide_get() or o.hide_viewport:continue
   if s['mode']=='RESULT' and not cm.draft(o) and o.mode!='EDIT':continue
   if s['mode']=='SYNC' and o.mode=='EDIT':continue
   if s['local']=='EXISTING' and ptr not in s['initial']:continue
   mesh=entry['mesh'];coords=[tuple(o.matrix_world@v.co) for v in mesh.vertices]
   selected=o.select_get();wire=c.space_data.shading.type=='WIREFRAME'
   shader.bind()
   if not wire:
    shader.uniform_float('color',tuple(o.color[:3])+(1,))
    batch_for_shader(shader,'TRIS',{'pos':coords},indices=[tuple(t.vertices) for t in mesh.loop_triangles]).draw(shader)
   if wire or selected or c.space_data.overlay.show_wireframes:
    shader.uniform_float('color',(1,.55,.15,1) if selected else (.12,.12,.12,1))
    batch_for_shader(shader,'LINES',{'pos':coords},indices=[tuple(e.vertices) for e in mesh.edges]).draw(shader)
 finally:gpu.state.depth_test_set('NONE')

@persistent
def changed(*_):
 global DIRTY
 if not BUSY and not RENDERING:DIRTY=True

def tick():
 global DIRTY,BUSY,SIGNATURE
 if RENDERING:return .2
 signature=(bpy.context.scene.as_pointer(),bpy.context.scene.openxsi_construction_mode,bpy.context.scene.frame_current)
 if signature!=SIGNATURE:DIRTY=True;SIGNATURE=signature
 windows=list(bpy.context.window_manager.windows)
 contexts=[]
 for w in windows:
  if not getattr(w,'workspace',None) or not w.screen:continue
  for a in views(w.screen):
   r=next((r for r in a.regions if r.type=='WINDOW'),None)
   if r:contexts.append((w,a,r))
 needed=any(s['mode']=='SYNC' for s in STATES.values()) or any(cm.draft(o) or o.mode=='EDIT' for o in bpy.context.scene.objects if eligible(o))
 if needed and DIRTY:rebuild(bpy.context.scene)
 BUSY=True
 try:
  for o in bpy.context.scene.objects:
   if not eligible(o):continue
   for m in o.modifiers:
    key=(o.as_pointer(),m.persistent_uid)
    if o.mode=='EDIT' and not cm.draft(o) and cm.ORDER.index(cm.region(o,m))>cm.ORDER.index(bpy.context.scene.openxsi_construction_mode):
     if key not in EDIT_FLAGS:EDIT_FLAGS[key]=(m,m.show_in_editmode)
     m.show_in_editmode=False
    elif key in EDIT_FLAGS:
     _,flag=EDIT_FLAGS.pop(key);m.show_in_editmode=flag
  any_local=any(s.get('local') is not None for s in STATES.values())
  if needed or any_local or DIRTY:
   for w,a,r in contexts:
    with bpy.context.temp_override(window=w,area=a,region=r):
     c=bpy.context;s=state(c);prev_local=s.get('local');reconcile(c,s)
     if needed or s.get('local')!=prev_local:a.tag_redraw()
     if w.as_pointer() not in WATCH and needed:
      bpy.ops.openxsi.region_display_pick('INVOKE_DEFAULT');WATCH.add(w.as_pointer())
 finally:BUSY=False
 if not needed and CACHE:free_cache()
 return .15 if (needed or any(s.get('local') is not None for s in STATES.values())) else .6

class Pick(bpy.types.Operator):
 bl_idname='openxsi.region_display_pick';bl_label='Construction Display Selection'
 def invoke(self,c,e):self.release=False;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,e):
  if not RUNNING:return {'CANCELLED'}
  if self.release and e.type=='LEFTMOUSE' and e.value=='RELEASE':self.release=False;return {'RUNNING_MODAL'}
  if e.type!='LEFTMOUSE' or e.value!='PRESS' or e.alt or e.ctrl or c.mode!='OBJECT' or not c.area or c.area.type!='VIEW_3D' or not c.region or c.region.type!='WINDOW':return {'PASS_THROUGH'}
  if state(c)['mode']!='SYNC':return {'PASS_THROUGH'}
  tool=c.workspace.tools.from_space_view3d_mode('OBJECT',create=False)
  if tool and not tool.idname.startswith('builtin.select'):return {'PASS_THROUGH'}
  from bpy_extras import view3d_utils as vu
  from mathutils.bvhtree import BVHTree
  xy=(e.mouse_region_x,e.mouse_region_y);origin=vu.region_2d_to_origin_3d(c.region,c.region_data,xy);direction=vu.region_2d_to_vector_3d(c.region,c.region_data,xy)
  hit=None;distance=float('inf')
  for (ptr,kind),entry in CACHE.items():
   if kind!=c.scene.openxsi_construction_mode:continue
   o=entry['object'];s=state(c)
   if o.hide_get() or o.hide_viewport or o.hide_select or (s['initial'] is not None and ptr not in s['initial']):continue
   mesh=entry['mesh'];inv=o.matrix_world.inverted_safe();tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons])
   point,normal,index,dist=tree.ray_cast(inv@origin,(inv.to_3x3()@direction).normalized())
   if point is not None:
    length=(o.matrix_world@point-origin).length
    if length<distance:hit=o;distance=length
  if hit:
   chosen=list(c.selected_objects) if e.shift else []
   if hit in chosen:chosen.remove(hit)
   else:chosen.append(hit)
   __import__('viewport_behavior').select_logical(c,chosen,hit);self.release=True;return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}

class Display(bpy.types.Operator):
 bl_idname='openxsi.construction_display';bl_label='Construction Mode Display'
 mode:bpy.props.EnumProperty(items=[('RESULT','Result (top)','Final result of all construction regions'),('SYNC','Sync with construction mode','Current region and all regions below it')],default='RESULT')
 feedback:bpy.props.BoolProperty(name='Show Construction Level',default=True)
 all_views:bpy.props.BoolProperty(name='All open views',default=False)
 def invoke(self,c,e):
  a=c.area if c.area.type=='VIEW_3D' else __import__('xsi_layout').target_view(c)
  if not a:return {'CANCELLED'}
  with c.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
   s=state(bpy.context);self.mode=s['mode'];self.feedback=s['feedback']
  return __import__('generic_ppg').open_operator_ppg(c,self,width=420)
 def draw(self,c):
  self.layout.prop(self,'mode',text='Construction Level Viewing Mode');self.layout.prop(self,'feedback');self.layout.prop(self,'all_views')
  if ERROR:self.layout.label(text=ERROR,icon='ERROR')
 def execute(self,c):
  global DIRTY
  targets=[(w,a) for w in c.window_manager.windows if w.scene==c.scene for a in views(w.screen)] if self.all_views else [(c.window,c.area)]
  for w,a in targets:
   with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
    s=state(bpy.context);s.update(mode=self.mode,feedback=self.feedback);save(bpy.context,s)
  DIRTY=True;tick();return {'FINISHED'}

class Menu(bpy.types.Menu):
 bl_idname='OPENXSI_MT_construction_display';bl_label='Construction Mode Display'
 def draw(self,c):
  for mode,text in [('RESULT','Result (top)'),('SYNC','Sync with construction mode')]:
   op=self.layout.operator(Display.bl_idname,text=text,icon='CHECKMARK' if state(c)['mode']==mode else 'NONE');op.mode=mode;op.feedback=state(c)['feedback']
  self.layout.separator();self.layout.operator(Display.bl_idname,text='Display / Visibility Options...')

@persistent
def reset(*_):
 global DIRTY
 STATES.clear();free_cache();DIRTY=True

@persistent
def suspend(*_):
 global BUSY
 BUSY=True
 try:
  for m,flag in EDIT_FLAGS.values():
   try:m.show_in_editmode=flag
   except ReferenceError:pass
  EDIT_FLAGS.clear()
  for key,s in list(STATES.items()):
   try:
    w,a=_live_window_area(s.get('window_ptr',0),s.get('area_ptr',0))
    if w is None or a is None:
     STATES.pop(key,None);continue
    reg=next((r for r in a.regions if r.type=='WINDOW'),None)
    if reg is None:continue
    with bpy.context.temp_override(window=w,area=a,region=reg):release(bpy.context,s)
   except (ReferenceError,StopIteration,RuntimeError):pass
 finally:free_cache();BUSY=False
@persistent
def render_pre(*_):
 global RENDERING
 RENDERING=True
@persistent
def render_end(*_):
 global RENDERING,DIRTY
 RENDERING=False;DIRTY=True

def register():
 global DRAW,RUNNING
 RUNNING=True;bpy.utils.register_class(Pick);bpy.utils.register_class(Display);bpy.utils.register_class(Menu)
 menus=__import__('menu_system')
 for path in ['Display/Display Options (All Cameras)','Display/Visibility Options (All Cameras)']:
  menus.COMMANDS[path]=(Display.bl_idname,{'all_views':True});menus.NOTES[path]='Construction level display and feedback settings for all open views; other native camera options remain separate.'
 if not bpy.app.background:
  DRAW=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW');bpy.app.timers.register(tick,first_interval=.3,persistent=True)
 for handlers,fn in handler_pairs():handlers.append(fn)

def handler_pairs():return [(bpy.app.handlers.depsgraph_update_post,changed),(bpy.app.handlers.load_pre,suspend),(bpy.app.handlers.load_post,reset),(bpy.app.handlers.undo_pre,suspend),(bpy.app.handlers.redo_pre,suspend),(bpy.app.handlers.save_pre,suspend),(bpy.app.handlers.save_post,changed),(bpy.app.handlers.undo_post,reset),(bpy.app.handlers.redo_post,reset),(bpy.app.handlers.render_pre,render_pre),(bpy.app.handlers.render_complete,render_end),(bpy.app.handlers.render_cancel,render_end)]

def unregister():
 global DRAW,RUNNING
 RUNNING=False;WATCH.clear()
 for path in ['Display/Display Options (All Cameras)','Display/Visibility Options (All Cameras)']:__import__('menu_system').COMMANDS.pop(path,None)
 if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
 for handlers,fn in handler_pairs():
  if fn in handlers:handlers.remove(fn)
 for key,s in list(STATES.items()):
  try:
   w,a=_live_window_area(s.get('window_ptr',0),s.get('area_ptr',0))
   if w is None or a is None:continue
   reg=next((r for r in a.regions if r.type=='WINDOW'),None)
   if reg is None:continue
   with bpy.context.temp_override(window=w,area=a,region=reg):release(bpy.context,s)
  except (ReferenceError,StopIteration,RuntimeError):pass
 if DRAW:bpy.types.SpaceView3D.draw_handler_remove(DRAW,'WINDOW');DRAW=None
 suspend()
 reset();bpy.utils.unregister_class(Menu);bpy.utils.unregister_class(Display);bpy.utils.unregister_class(Pick)


