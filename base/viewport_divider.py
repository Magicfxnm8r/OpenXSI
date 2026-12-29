"""Coupled four-view divider gesture; uses Blender's screen layout operators."""
import bpy
ENABLED=False
WATCHERS=set()
DRAGS=set()

def grid(screen):
 import layout_state
 if screen.get('openxsi_primitive_window') or screen.get('openxsi_layout_building'):return None
 areas=layout_state.views(screen)
 if len(areas)!=4:return None
 top=sorted(areas,key=lambda a:(-a.y,a.x))[:2];bottom=[a for a in areas if a not in top]
 tl,tr=sorted(top,key=lambda a:a.x);bl,br=sorted(bottom,key=lambda a:a.x)
 if abs(tl.y-tr.y)>4 or abs(bl.y-br.y)>4 or abs(tl.x-bl.x)>4 or abs(tr.x-br.x)>4:return None
 if abs(tl.width-bl.width)>4 or abs(tl.y-(bl.y+bl.height))>8:return None
 return tl,tr,bl,br

def center(g):
 tl,tr,bl,br=g
 return round((tl.x+tl.width+tr.x)/2),round((bl.y+bl.height+tl.y)/2)

def hit(g,x,y):
 if not g:return False
 tl,tr,bl,br=g;cx,cy=center(g)
 return ((abs(x-cx)<=8 and bl.y+12<y<tl.y+tl.height-12) or
         (abs(y-cy)<=8 and tl.x+12<x<tr.x+tr.width-12))

def owns(window,event):
 return ENABLED and (window.as_pointer() in DRAGS or
  (event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE','LEFTMOUSE'} and hit(grid(window.screen),event.mouse_x,event.mouse_y)))

def move(window,x,y):
 g=grid(window.screen)
 if not g:return False
 tl,tr,bl,br=g;cx,cy=center(g)
 x=max(tl.x+120,min(tr.x+tr.width-120,round(x)))
 y=max(bl.y+100,min(tl.y+tl.height-100,round(y)))
 with bpy.context.temp_override(window=window,area=None,region=None):
  if x!=cx:bpy.ops.screen.area_move(x=tl.x+tl.width,y=tl.y+tl.height//2,delta=x-cx)
  g=grid(window.screen)
  if not g:return False
  tl,tr,bl,br=g;cx,cy=center(g)
  if y!=cy:bpy.ops.screen.area_move(x=bl.x+bl.width//2,y=bl.y+bl.height,delta=y-cy)
 for area in window.screen.areas:area.tag_redraw()
 return True

class OPENXSI_OT_center_divider(bpy.types.Operator):
 bl_idname='openxsi.center_divider'
 bl_label='Resize four OpenXSI views'
 bl_options={'INTERNAL'}
 def invoke(self,c,e):
  self.window=c.window;self.token=c.window.as_pointer();self.drag=None;self.hover=False
  if self.token in WATCHERS:return {'CANCELLED'}
  WATCHERS.add(self.token);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def cursor(self,on):
  if on and not self.hover:self.window.cursor_modal_set('SCROLL_XY')
  elif self.hover and not on:self.window.cursor_modal_restore()
  self.hover=on
 def modal(self,c,e):
  if not ENABLED:
   self.cursor(False);WATCHERS.discard(self.token);DRAGS.discard(self.token);return {'CANCELLED'}
  if self.drag:
   if self.window.screen.as_pointer()!=self.drag[0] or not grid(self.window.screen):self.drag=None;DRAGS.discard(self.token);self.cursor(False);return {'PASS_THROUGH'}
   if e.type in {'ESC','RIGHTMOUSE'} and e.value=='PRESS':
    move(self.window,*self.drag[1]);self.drag=None;DRAGS.discard(self.token);self.cursor(False);return {'RUNNING_MODAL'}
   if e.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:move(self.window,e.mouse_x-self.drag[2][0],e.mouse_y-self.drag[2][1]);return {'RUNNING_MODAL'}
   if e.type=='LEFTMOUSE' and e.value=='RELEASE':
    move(self.window,e.mouse_x-self.drag[2][0],e.mouse_y-self.drag[2][1]);self.drag=None;DRAGS.discard(self.token);self.cursor(False);return {'RUNNING_MODAL'}
   return {'RUNNING_MODAL'}
  g=grid(self.window.screen)
  xy=center(g) if g else (0,0)
  inside=hit(g,e.mouse_x,e.mouse_y)
  if e.type=='MOUSEMOVE':
   self.cursor(inside)
   if inside:return {'RUNNING_MODAL'}
  if inside and e.type=='LEFTMOUSE' and e.value=='PRESS':
   self.cursor(True);DRAGS.add(self.token);self.drag=(self.window.screen.as_pointer(),xy,(e.mouse_x-xy[0],e.mouse_y-xy[1]));return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}

def ensure():
 if not ENABLED:return None
 WATCHERS.intersection_update(w.as_pointer() for w in bpy.context.window_manager.windows)
 DRAGS.intersection_update(WATCHERS)
 for w in bpy.context.window_manager.windows:
  if grid(w.screen) and w.as_pointer() not in WATCHERS:
   with bpy.context.temp_override(window=w):bpy.ops.openxsi.center_divider('INVOKE_DEFAULT')
 return .5

def register():
 global ENABLED
 ENABLED=True;bpy.utils.register_class(OPENXSI_OT_center_divider)
 if not bpy.app.background:bpy.app.timers.register(ensure,first_interval=1)

def unregister():
 global ENABLED
 ENABLED=False
 if bpy.app.timers.is_registered(ensure):bpy.app.timers.unregister(ensure)
 bpy.utils.unregister_class(OPENXSI_OT_center_divider)
