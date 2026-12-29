"""Lattice-only component wire feedback and Space object-selection shortcut."""
import bpy
HANDLE=None
CACHE={}
KEYS=[]
YELLOW=(1.,1.,0.,1.)
def viewport(c):
 return bool(c.area and c.area.type=='VIEW_3D' and not __import__('layout_state').is_toolbar(c.area) and (c.screen.get('openxsi_left_toolbar') or c.workspace.name.startswith('OpenXSI')) and not any(c.screen.get(k) for k in ['openxsi_sphere_window','openxsi_primitive_window','openxsi_lattice_window','openxsi_material_window','openxsi_userdata_window','openxsi_texture_window']))
def segments(nu,nv,nw):
 result=[]
 for w in range(nw):
  for v in range(nv):
   for u in range(nu):
    i=u+nu*(v+nv*w)
    for valid,offset in [(u+1<nu,1),(v+1<nv,nu),(w+1<nw,nu*nv)]:
     if valid:result.append((i,i+offset))
 return result
def refresh():
 live=set();changed=False
 for o in bpy.data.objects:
  if o.type!='LATTICE' or o.mode!='EDIT':continue
  # Synchronize Blender's edit-lattice copy outside drawing, including live transforms.
  o.update_from_editmode();live.add(o.as_pointer());d=o.data
  value=dict(coords=[tuple(o.matrix_world@p.co_deform) for p in d.points],selected=[p.select for p in d.points],edges=segments(d.points_u,d.points_v,d.points_w))
  if CACHE.get(o.as_pointer())!=value:changed=True;CACHE[o.as_pointer()]=value
 for ptr in list(CACHE):
  if ptr not in live:CACHE.pop(ptr,None);changed=True
 if changed:
  for window in bpy.context.window_manager.windows:
   for area in window.screen.areas:
    if area.type=='VIEW_3D':area.tag_redraw()
 return .05
def draw():
 c=bpy.context;o=c.active_object
 if not viewport(c) or not o or o.type!='LATTICE' or o.mode!='EDIT' or not c.space_data.overlay.show_overlays or not o.visible_get(view_layer=c.view_layer,viewport=c.space_data):return
 data=CACHE.get(o.as_pointer())
 if not data:return
 import gpu
 from gpu_extras.batch import batch_for_shader
 depth=gpu.state.depth_test_get();blend=gpu.state.blend_get()
 try:
  gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('NONE' if c.space_data.shading.type=='WIREFRAME' or o.show_in_front else 'LESS_EQUAL')
  shader=gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR');shader.bind();shader.uniform_float('viewportSize',(c.region.width,c.region.height));shader.uniform_float('lineWidth',1.25);shader.uniform_float('color',YELLOW)
  batch_for_shader(shader,'LINES',{'pos':data['coords']},indices=data['edges']).draw(shader)
  point=gpu.shader.from_builtin('UNIFORM_COLOR');point.bind();theme=c.preferences.themes[0].view_3d
  for selected,color in [(False,tuple(theme.vertex)+(1.,)),(True,tuple(theme.vertex_select)+(1.,))]:
   coords=[p for p,s in zip(data['coords'],data['selected']) if s==selected]
   if coords:
    gpu.state.point_size_set(theme.vertex_size);point.uniform_float('color',color);batch_for_shader(point,'POINTS',{'pos':coords}).draw(point)
 finally:gpu.state.point_size_set(1);gpu.state.depth_test_set(depth);gpu.state.blend_set(blend)
class OPENXSI_OT_lattice_object_select(bpy.types.Operator):
 bl_idname='openxsi.lattice_object_select';bl_label='Object Selection';bl_description='Leave lattice point editing and return to Object selection'
 @classmethod
 def poll(cls,c):return viewport(c) and bool(c.active_object and c.active_object.type=='LATTICE')
 def execute(self,c):
  o=c.active_object
  __import__('right_panel').choose_selection_mode(c,'OBJECT');o.select_set(True)
  bpy.ops.openxsi.right_action(action='SELECT_TOOL');CACHE.pop(o.as_pointer(),None)
  for w in c.window_manager.windows:
   for a in w.screen.areas:a.tag_redraw()
  return {'FINISHED'}
def register():
 global HANDLE
 bpy.utils.register_class(OPENXSI_OT_lattice_object_select)
 if not bpy.app.background:
  HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW');bpy.app.timers.register(refresh,first_interval=.05,persistent=True)
 kc=bpy.context.window_manager.keyconfigs.addon
 if kc:
  for name,space in [('Lattice','EMPTY'),('Object Mode','EMPTY'),('3D View','VIEW_3D')]:
   km=kc.keymaps.new(name=name,space_type=space,region_type='WINDOW');k=km.keymap_items.new('openxsi.lattice_object_select','SPACE','PRESS',head=True);KEYS.append((km,k))
def unregister():
 global HANDLE
 for km,k in KEYS:km.keymap_items.remove(k)
 KEYS.clear()
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(refresh):bpy.app.timers.unregister(refresh)
 CACHE.clear();bpy.utils.unregister_class(OPENXSI_OT_lattice_object_select)
