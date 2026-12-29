"""Compact MoveProportional inspector sharing the reviewed PPG palette/icons."""
import bpy,blf,math,sys
from bpy.app.handlers import persistent
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None;PENDING=False
WATCHERS=set();WATCHING=True
GENERATION=0
@persistent
def loaded(*_):
 global GENERATION
 GENERATION+=1;WATCHERS.clear()
WIDTH=326;HEIGHT=618
PROFILES=['SMOOTH','LINEAR','SPHERE','ROOT','SHARP','CONSTANT','INVERSE_SQUARE']

def redraw():
 for w in bpy.context.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()

def enabled(c):return bool(getattr(c.scene.tool_settings,__import__('right_panel').proportional_property(c)))

class Toggle(bpy.types.Operator):
 bl_idname='openxsi.prop_toggle';bl_label='Prop';bl_description='Toggle proportional influence; right-click for MoveProportional settings'
 def execute(self,c):
  ts=c.scene.tool_settings;key=__import__('right_panel').proportional_property(c)
  setattr(ts,key,not getattr(ts,key));redraw();return {'FINISHED'}

def is_prop_button(button):
 return bool(button and (button.bl_rna.identifier in {'Toggle','OPENXSI_OT_prop_toggle'} or getattr(button,'bl_idname','') in {'openxsi.prop_toggle','OPENXSI_OT_prop_toggle'}))

def prop_hit(c,area,event):
 # The dedicated, fixed-row Transform panel uses native View2D coordinates.
 # Converting the pointer keeps this target aligned when the panel scrolls
 # or zooms; normalize the content row for the UI scale.
 region=next(r for r in area.regions if r.type=='WINDOW');x,y=region.view2d.region_to_view(event.mouse_x-region.x,event.mouse_y-region.y)
 left,_=region.view2d.region_to_view(0,0);right,_=region.view2d.region_to_view(region.width,0);factor=c.preferences.system.ui_scale or 1
 return left+(right-left)/3<x<left+2*(right-left)/3 and -620<y/factor<-599

class MouseWatch(bpy.types.Operator):
 bl_idname='openxsi.prop_mouse_watch';bl_label='Prop context routing';bl_options={'INTERNAL'}
 def invoke(self,c,e):
  self.owner=c.window.as_pointer();self.generation=GENERATION;WATCHERS.add(self.owner);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,e):
  if self.generation!=GENERATION:return {'CANCELLED'}
  if not WATCHING:WATCHERS.discard(self.owner);return {'CANCELLED'}
  if e.type=='RIGHTMOUSE' and e.value=='PRESS':
   area=next((a for a in c.window.screen.areas if a.type=='PROPERTIES' and a.x<=e.mouse_x<a.x+a.width and a.y<=e.mouse_y<a.y+a.height),None)
   if area:
    with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
     if __import__('right_panel').is_right(bpy.context) and (is_prop_button(getattr(bpy.context,'button_operator',None)) or prop_hit(bpy.context,area,e)):
      open_editor(bpy.context);return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}

def watch_windows():
 live={w.as_pointer() for w in bpy.context.window_manager.windows};WATCHERS.intersection_update(live)
 for pointer in list(ACTIVE):
  if pointer not in live:ACTIVE.pop(pointer,None)
 for w in bpy.context.window_manager.windows:
  if w.as_pointer() in WATCHERS or not w.screen.get('openxsi_right_panel'):continue
  a=next((a for a in w.screen.areas if a.type=='PROPERTIES'),None)
  if a:
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.openxsi.prop_mouse_watch('INVOKE_DEFAULT')
 return 1.

def scale(c):return max(.5,min(c.region.width/WIDTH,c.region.height/HEIGHT))

def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_proportional_window') or c.region.type!='WINDOW':return
 import xsi_layout as ui,ppg_icons,proportional_preview as preview
 s=scale(c);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes();ts=c.scene.tool_settings
 def r(x,y,w,hh,col):rect(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,col)
 def text(x,y,label,size=11,col=None,bold=False):
  f=ui.FONT_BOLD if bold else ui.FONT;blf.size(f,size*s);blf.color(f,*(col or COLORS['ink']));blf.position(f,x*s,h-(y+size)*s,0);blf.draw(f,str(label))
 def border(x,y,w,hh,col):
  rounded(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,4*s,COLORS['line']);rounded((x+1)*s,h-(y+hh-1)*s,(x+w-1)*s,h-(y+1)*s,3*s,col)
 def check(x,y,label,value,disabled=False):
  border(x,y,13,13,COLORS['light']);
  if value:r(x+3,y+3,7,7,(.35,.35,.35,1))
  text(x+20,y,label,10,(.42,.42,.42,1) if disabled else None)
 def group(y,label,bottom):
  r(8,y+7,310,1,COLORS['line']);r(8,y+7,1,bottom-y-7,COLORS['line']);r(317,y+7,1,bottom-y-7,COLORS['line']);r(8,bottom,310,1,COLORS['line']);r(14,y,len(label)*6+8,15,COLORS['background']);text(15,y,label,11,bold=True)
 r(0,0,c.region.width/s,c.region.height/s,COLORS['background']);ppg_icons.draw(r,polygon,s,h,border,COLORS)
 text(13,29,'MoveProportional',11,bold=True);r(4,46,318,1,COLORS['line'])
 for x,label in [(4,'General'),(67,'Move Point Tool')]:
  if op.tab==label:r(x-1,49,len(label)*6+8,18,COLORS['light'])
  text(x,50,label,11,bold=True)
 if op.tab!='General':
  check(14,86,'Tagged Points Only',False,True);text(14,112,'Move Point Tool options pending',10,(.42,.42,.42,1));return
 check(14,80,'Slide On Surface',False,True)
 group(103,'Proportional Options',266)
 text(29,126,'Reference',10);border(100,124,211,18,(.30,.30,.30,1));text(107,126,'View' if ts.use_proportional_projected and not ts.use_proportional_connected else 'Global',10,(.9,.9,.9,1));text(298,126,'v',10,(.9,.9,.9,1))
 text(29,150,'Distance',10);text(29,163,'Limit',10)
 border(100,148,211,18,COLORS['slider']);r(101,149,57,16,COLORS['entry']);r(158,149,1,16,COLORS['line']);fraction=min(1,ts.proportional_size/20);r(160+fraction*147,149,3,16,(.3,.3,.3,1));text(104,150,op.buffer if op.edit else format(ts.proportional_size,'.5g'),10)
 text(29,182,'Falloff (Bias)',10,(.42,.42,.42,1));border(100,180,211,18,COLORS['light']);text(105,182,'0.5',10,(.48,.48,.48,1))
 check(29,209,'Consider Neighborhood',ts.use_proportional_connected)
 check(48,235,'Calculate Distance using Neighboring Edges',ts.use_proportional_connected,True)
 group(276,'Surface Options',365);check(29,301,'Use U/V Limits for Surfaces',False,True)
 text(29,325,'Shape',10,(.42,.42,.42,1));border(100,323,211,18,COLORS['light']);text(105,325,'Rectangular',10,(.45,.45,.45,1));text(29,347,'U Limit        1          V Limit        1',10,(.45,.45,.45,1))
 group(376,'Falloff Profile',592)
 __import__('proportional_curve_ui').draw(op,c,r,text,border)
 if op.profile_menu:
  for i,label in enumerate(PROFILES):border(16,418+i*18,294,18,COLORS['light']);text(22,420+i*18,label.replace('_',' ').title(),10)

class Canvas(bpy.types.Operator):
 bl_idname='openxsi.proportional_canvas';bl_label='MoveProportional'
 def invoke(self,c,event):
  self.tab='General';self.edit=False;self.buffer='';self.drag=False;self.native_handle=None;self.profile_menu=False
  __import__('proportional_curve_ui').init(self)
  ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def commit(self):
  __import__('proportional_curve_ui').commit(self,bpy.context.scene)
  if self.edit:
   try:
    value=float(self.buffer)
    if math.isfinite(value):bpy.context.scene.tool_settings.proportional_size=max(.0001,value)
   except ValueError:pass
   self.edit=False
  redraw();return True
 def modal(self,c,e):
  if not c.screen.get('openxsi_proportional_window'):return {'CANCELLED'}
  c.area.tag_redraw();s=scale(c);x=e.mouse_region_x/s;y=(c.region.height-e.mouse_region_y)/s;ts=c.scene.tool_settings
  if not self.profile_menu and self.tab=='General' and __import__('proportional_curve_ui').event(self,c,e,x,y):redraw();return {'RUNNING_MODAL'}
  if self.edit and e.value=='PRESS':
   if e.type in {'RET','NUMPAD_ENTER','TAB'}:self.commit();return {'RUNNING_MODAL'}
   if e.type=='ESC':self.edit=False;return {'RUNNING_MODAL'}
   if e.type=='BACK_SPACE':self.buffer=self.buffer[:-1];return {'RUNNING_MODAL'}
   if e.unicode and e.unicode in '0123456789.eE+-':self.buffer+=e.unicode;return {'RUNNING_MODAL'}
  if self.drag:
   if e.type=='MOUSEMOVE':ts.proportional_size=max(.0001,self.start+(x-self.start_x)*.08);redraw()
   if e.type=='LEFTMOUSE' and e.value=='RELEASE':self.drag=False
   return {'RUNNING_MODAL'}
  if e.type=='LEFTMOUSE' and e.value=='PRESS':
   self.commit()
   if self.profile_menu:
    index=int((y-418)//18)
    if 16<=x<=310 and 0<=index<len(PROFILES):__import__('proportional_curve_ui').remember(self,c.scene);__import__('proportional_profile').preset(c.scene,PROFILES[index]);self.curve_selected=0
    self.profile_menu=False;redraw();return {'RUNNING_MODAL'}
   if 49<=y<=69:self.tab='General' if x<65 else 'Move Point Tool'
   elif self.tab=='General':
    if 124<=y<=144 and x>=100 and not ts.use_proportional_connected:ts.use_proportional_projected=not ts.use_proportional_projected
    elif 148<=y<=169 and x>=100:
     if x<160:self.edit=True;self.buffer=''
     else:self.drag=True;self.start=ts.proportional_size;self.start_x=x
    elif 207<=y<=226:ts.use_proportional_connected=not ts.use_proportional_connected
    elif 398<=y<=420:
     self.profile_menu=True
   redraw()
  if e.type=='ESC' and e.value=='PRESS':self.commit();bpy.ops.wm.window_close();return {'FINISHED'}
  return {'RUNNING_MODAL'}

def open_editor(c):
 # Reuse an existing inspector for this scene instead of accumulating windows.
 for w in c.window_manager.windows:
  if w.scene==c.scene and w.screen.get('openxsi_proportional_window'):
   op=ACTIVE.get(w.as_pointer())
   if op and op.native_handle:
    import window_chrome
    ct,wt,user,dwm,callback=window_chrome._api();user.SetForegroundWindow.argtypes=[wt.HWND];user.SetForegroundWindow(op.native_handle)
   redraw();return w
 from sphere_window import native_windows
 before={w.as_pointer() for w in c.window_manager.windows};native_before=native_windows()
 bpy.ops.screen.area_dupli('INVOKE_DEFAULT');w=next(w for w in c.window_manager.windows if w.as_pointer() not in before)
 for key in list(w.screen.keys()):
  if key.startswith('openxsi_'):del w.screen[key]
 w.screen['openxsi_proportional_window']=True;a=w.screen.areas[0];a.type='VIEW_3D';space=a.spaces.active
 space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_header=False;space.show_region_hud=False;space.show_gizmo=False;space.overlay.show_overlays=False
 with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.openxsi.proportional_canvas('INVOKE_DEFAULT')
 handles=native_windows()-native_before
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,'MoveProportional');user.SetWindowPos(hwnd,None,rc.left,rc.top,334,HEIGHT+40,0x0004);user.SetForegroundWindow.argtypes=[wt.HWND];user.SetFocus.argtypes=[wt.HWND];user.SetForegroundWindow(hwnd);user.SetFocus(hwnd);quit_guard.watch_editor(hwnd);ACTIVE[w.as_pointer()].native_handle=hwnd
 __import__('inspector_windows').opened(c,w,'openxsi_proportional_window');return w

def request(c):
 global PENDING
 if PENDING:return
 PENDING=True;window=c.window;area=c.area
 def run():
  global PENDING
  PENDING=False
  if window in list(bpy.context.window_manager.windows):
   with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):open_editor(bpy.context)
 bpy.app.timers.register(run,first_interval=.01)

def register():
 global HANDLE,WATCHING
 WATCHING=True
 __import__('proportional_profile').register()
 bpy.app.handlers.load_post.append(loaded)
 for cls in [Toggle,Canvas,MouseWatch]:bpy.utils.register_class(cls)
 if not bpy.app.background:
  HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
  bpy.app.timers.register(watch_windows,first_interval=2,persistent=True)
def unregister():
 global HANDLE,WATCHING
 WATCHING=False
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 if bpy.app.timers.is_registered(watch_windows):bpy.app.timers.unregister(watch_windows)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 ACTIVE.clear()
 __import__('proportional_profile').unregister()
 for cls in [MouseWatch,Canvas,Toggle]:bpy.utils.unregister_class(cls)
