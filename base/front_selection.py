"""Facing-aware mouse selection for OpenXSI wireframe polygon editing."""
import bpy,bmesh,math
from bpy.app.handlers import persistent
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras import view3d_utils as vu
WATCHERS=set();RUNNING=True;GENERATION=0;KEYS=[]

def active(c):
 return bool(c.area and c.area.type=='VIEW_3D' and c.region and c.region.type=='WINDOW' and c.region_data and c.active_object and c.active_object.type=='MESH' and c.active_object.mode=='EDIT' and tuple(c.scene.tool_settings.mesh_select_mode)==(False,False,True) and c.space_data.shading.type=='WIREFRAME' and not __import__('layout_state').is_toolbar(c.area) and not __import__('xsi_explorer').state(c.area) and (c.screen.get('openxsi_left_toolbar') or c.workspace.name.startswith('OpenXSI')) and not __import__('inspector_windows').automatic(c.window))

def facing(normal,center,eye=None,direction=None):
 toward=eye-center if eye is not None else direction
 return normal.length_squared>0 and toward is not None and toward.length_squared>0 and normal.dot(toward)>1e-6*normal.length*toward.length

def meshes(c):
 return [o for o in c.objects_in_mode_unique_data if o.type=='MESH' and o.mode=='EDIT' and not o.hide_get()]

def faces(c):
 inv=c.region_data.view_matrix.inverted();eye=inv.translation if c.region_data.is_perspective else None;direction=inv.to_3x3()@Vector((0,0,1));result=[]
 for o in meshes(c):
  bm=bmesh.from_edit_mesh(o.data);bm.faces.ensure_lookup_table();bm.faces.index_update();bm.normal_update()
  try:normals=o.matrix_world.to_3x3().inverted().transposed()
  except ValueError:continue
  for f in bm.faces:
   if f.hide:continue
   center=o.matrix_world@f.calc_center_median();normal=normals@f.normal
   if facing(normal,center,eye,direction):result.append((o.name,f.index,center,tuple(o.matrix_world@v.co for v in f.verts)))
 return result

def click(c,point):
 origin=vu.region_2d_to_origin_3d(c.region,c.region_data,point);direction=vu.region_2d_to_vector_3d(c.region,c.region_data,point);vertices=[];polygons=[];owners=[]
 for name,index,center,coords in faces(c):
  start=len(vertices);vertices.extend(coords);polygons.append(tuple(range(start,len(vertices))));owners.append((name,index))
 if not polygons:return set()
 hit,normal,index,distance=BVHTree.FromPolygons(vertices,polygons,all_triangles=False).ray_cast(origin,direction)
 return {owners[index]} if index is not None else set()

def inside(point,polygon):
 x,y=point;value=False
 for a,b in zip(polygon,polygon[1:]+polygon[:1]):
  if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:value=not value
 return value

def region_hits(c,path,shape='BOX',radius=25):
 result=set();a=path[0];b=path[-1]
 for name,index,center,coords in faces(c):
  p=vu.location_3d_to_region_2d(c.region,c.region_data,center)
  if p is None:continue
  hit=(min(a[0],b[0])<=p.x<=max(a[0],b[0]) and min(a[1],b[1])<=p.y<=max(a[1],b[1])) if shape=='BOX' else inside(p,path) if shape=='LASSO' else (p-Vector(b)).length<=radius
  if hit:result.add((name,index))
 return result

def selected(c):
 result=set()
 for o in meshes(c):
  bm=bmesh.from_edit_mesh(o.data);bm.faces.index_update();result|={(o.name,f.index) for f in bm.faces if f.select}
 return result

def apply(c,hits,before,mode):
 wanted=hits if mode=='SET' else before|hits if mode=='ADD' else before-hits if mode=='SUB' else before^hits
 for o in meshes(c):
  bm=bmesh.from_edit_mesh(o.data);bm.faces.ensure_lookup_table();bm.faces.index_update();bm.select_mode={'FACE'}
  for sequence in [bm.faces,bm.edges,bm.verts]:
   for e in sequence:e.select_set(False)
  for f in bm.faces:
   if (o.name,f.index) in wanted:f.select_set(True)
  bm.select_flush_mode();bm.faces.active=next((f for f in bm.faces if f.select and (o.name,f.index) in hits),None);bmesh.update_edit_mesh(o.data,loop_triangles=False,destructive=False)
 for area in c.screen.areas:area.tag_redraw()

class Gesture(bpy.types.Operator):
 bl_idname='openxsi.front_face_gesture';bl_label='Select Front-facing Polygons';bl_options={'REGISTER','UNDO'}
 start_x:bpy.props.IntProperty();start_y:bpy.props.IntProperty();wait:bpy.props.BoolProperty(default=False)
 shape:bpy.props.EnumProperty(items=[(v,v.title(),'') for v in ['BOX','LASSO','CIRCLE']]);mode:bpy.props.EnumProperty(items=[(v,v.title(),'') for v in ['SET','ADD','SUB','XOR']]);radius:bpy.props.IntProperty(default=25,min=1,max=500)
 @classmethod
 def poll(cls,c):return active(c)
 def invoke(self,c,e):
  self.before=selected(c);self.path=[(self.start_x,self.start_y)];self.started=not self.wait;self.accumulated=set();self.owner=c.window.as_pointer();self.area=c.area.as_pointer();self.handle=bpy.types.SpaceView3D.draw_handler_add(self.draw_overlay,(),'WINDOW','POST_PIXEL');c.window.cursor_modal_set('CROSSHAIR');c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def finish(self,c):
  if self.handle:bpy.types.SpaceView3D.draw_handler_remove(self.handle,'WINDOW');self.handle=None
  c.window.cursor_modal_restore();c.area.tag_redraw()
 def modal(self,c,e):
  if e.type in {'ESC','RIGHTMOUSE','WINDOW_DEACTIVATE'}:
   if self.shape=='CIRCLE':apply(c,set(),self.before,'ADD')
   self.finish(c);return {'CANCELLED'}
  point=(e.mouse_region_x,e.mouse_region_y)
  if not self.started:
   if e.type=='LEFTMOUSE' and e.value=='PRESS':
    self.started=True;self.path=[point];self.mode='SUB' if e.ctrl and e.shift else 'XOR' if e.ctrl else 'ADD' if e.shift else 'SET'
   return {'RUNNING_MODAL'}
  if e.type=='MOUSEMOVE':
   if self.shape=='LASSO':self.path.append(point)
   elif len(self.path)==1:self.path.append(point)
   else:self.path[-1]=point
   if self.shape=='CIRCLE':self.accumulated|=region_hits(c,self.path,'CIRCLE',self.radius);apply(c,self.accumulated,self.before,self.mode)
  if self.shape=='CIRCLE' and e.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:self.radius=max(1,min(500,self.radius+(5 if e.type=='WHEELUPMOUSE' else -5)))
  if e.type=='LEFTMOUSE' and e.value=='RELEASE':
   if len(self.path)==1:self.path.append(point)
   moved=max((Vector(point)-Vector(self.path[0])).length for point in self.path)
   hits=click(c,point) if moved<4 and self.shape!='CIRCLE' else region_hits(c,self.path,self.shape,self.radius)
   hits|=self.accumulated;apply(c,hits,self.before,self.mode);self.finish(c);return {'FINISHED'}
  c.area.tag_redraw();return {'RUNNING_MODAL'}
 def draw_overlay(self):
  c=bpy.context
  if c.window.as_pointer()!=self.owner or c.area.as_pointer()!=self.area or not self.started:return
  import gpu
  from gpu_extras.batch import batch_for_shader
  a=self.path[0];b=self.path[-1]
  coords=[a,(b[0],a[1]),b,(a[0],b[1]),a] if self.shape=='BOX' else self.path+[self.path[0]] if self.shape=='LASSO' else [(b[0]+self.radius*math.cos(i*math.tau/64),b[1]+self.radius*math.sin(i*math.tau/64)) for i in range(65)]
  shader=gpu.shader.from_builtin('UNIFORM_COLOR');shader.bind();shader.uniform_float('color',(.9,.9,.9,1));batch_for_shader(shader,'LINE_STRIP',{'pos':coords}).draw(shader)

class Watch(bpy.types.Operator):
 bl_idname='openxsi.front_selection_watch';bl_label='Polygon selection routing';bl_options={'INTERNAL'}
 def invoke(self,c,e):self.generation=GENERATION;WATCHERS.add(c.window.as_pointer());c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,e):
  if not RUNNING or self.generation!=GENERATION:return {'CANCELLED'}
  if e.type!='LEFTMOUSE' or e.value!='PRESS' or e.alt or c.window.as_pointer() in __import__('space_select').ACTIVE:return {'PASS_THROUGH'}
  if any(o.bl_idname.startswith('TRANSFORM_OT_') or o.bl_idname=='OPENXSI_OT_profile_transform' for o in c.window.modal_operators):return {'PASS_THROUGH'}
  transforming=c.scene.openxsi_transform_tool!='NONE'
  if transforming and not e.shift:return {'PASS_THROUGH'}
  for a in __import__('layout_state').views(c.window.screen):
   r=next((r for r in a.regions if r.type=='WINDOW'),None)
   if not r or not(r.x<=e.mouse_x<r.x+r.width and r.y<=e.mouse_y<r.y+r.height):continue
   with c.temp_override(area=a,region=r):
    if not active(bpy.context):return {'PASS_THROUGH'}
    tool=c.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False);name=tool.idname if tool else 'builtin.select_box'
    if name not in {'builtin.select','builtin.select_box','builtin.select_lasso','builtin.select_circle'} and not (transforming and e.shift and name in {'openxsi.translate','openxsi.rotate','openxsi.scale'}):return {'PASS_THROUGH'}
    mode='SUB' if e.ctrl and e.shift else 'XOR' if e.ctrl else 'ADD' if e.shift else 'SET';shape='LASSO' if name=='builtin.select_lasso' else 'CIRCLE' if name=='builtin.select_circle' else 'BOX'
    bpy.ops.openxsi.front_face_gesture('INVOKE_DEFAULT',True,start_x=e.mouse_x-r.x,start_y=e.mouse_y-r.y,shape=shape,mode=mode);return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}

@persistent
def loaded(*_):
 global GENERATION
 GENERATION+=1;WATCHERS.clear()

def watch_windows():
 WATCHERS.intersection_update({w.as_pointer() for w in bpy.context.window_manager.windows})
 for w in bpy.context.window_manager.windows:
  if w.as_pointer() in WATCHERS or not w.screen.get('openxsi_left_toolbar'):continue
  a=next(iter(__import__('layout_state').views(w.screen)),None)
  if a:
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.openxsi.front_selection_watch('INVOKE_DEFAULT')
 return 1.

def activate(c):
 c.scene.openxsi_transform_tool='NONE'
 if c.area and c.area.type=='VIEW_3D':
  tool=c.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
  if not tool or not tool.idname.startswith('builtin.select'):bpy.ops.wm.tool_set_by_id(name='builtin.select_box')

def register():
 global RUNNING
 RUNNING=True
 __import__('polygon_highlight').register()
 for cls in [Gesture,Watch]:bpy.utils.register_class(cls)
 bpy.app.handlers.load_post.append(loaded)
 if not bpy.app.background:bpy.app.timers.register(watch_windows,first_interval=2,persistent=True)
def unregister():
 global RUNNING
 RUNNING=False
 __import__('polygon_highlight').unregister()
 if bpy.app.timers.is_registered(watch_windows):bpy.app.timers.unregister(watch_windows)
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 for km,key in KEYS:km.keymap_items.remove(key)
 KEYS.clear();WATCHERS.clear()
 for cls in [Watch,Gesture]:bpy.utils.unregister_class(cls)
