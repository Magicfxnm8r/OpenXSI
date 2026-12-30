"""Resizable, independent Project Manager editor. Project data stays in its store."""
import bpy,blf,json,math,sys,time
from pathlib import Path
ACTIVE={}
BG=(.671,.663,.659,1);INK=(.06,.06,.06,1);FIELD=(.216,.208,.208,1);WHITE=(.95,.95,.95,1)

def geometry(width,height,dpi=1):
 scale=max(.05,min(dpi,width/810,height/491));w=width/scale;h=height/scale;extra=w-810
 pw=204+extra*.45;sw=239+extra*.55;ph=h-199
 return dict(scale=scale,w=w,h=h,projects=(10,116,pw,ph),controls=(236+extra*.45,116,166,ph),scenes=(426+extra*.45,116,sw,ph),buttons=(w-135,116,125,ph),rows=max(1,int((ph-4)/18)),project_rows=max(1,int((ph-4)/15)))


def prefs_path():return __import__('project_manager').registry_path().with_name('project-manager-window.json')
def preferences():
 try:
  data=json.loads(prefs_path().read_text())
  if data.get('appearance')!=2:return 826,530
  return max(500,min(2400,int(data['width']))),max(360,min(1600,int(data['height'])))
 except (OSError,ValueError,TypeError,KeyError):return 826,530


def native_size(op,width,height):
 """Configure only the native window created for this editor."""
 if not op.hwnd:return False
 import window_chrome
 ct,wt,user,dwm,callback=window_chrome._api();user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT]
 return bool(user.SetWindowPos(op.hwnd,None,0,0,int(width),int(height),0x0002|0x0004|0x0010))

def persist(op):
 if not op.hwnd:return
 try:
  import window_chrome,project_store
  ct,wt,user,dwm,callback=window_chrome._api();rect=wt.RECT()
  if user.GetWindowRect(op.hwnd,ct.byref(rect)):
   size=(rect.right-rect.left,rect.bottom-rect.top)
   if min(size)>100 and size!=op.saved_size:project_store.atomic(prefs_path(),json.dumps(dict(width=size[0],height=size[1],appearance=2)));op.saved_size=size
 except (OSError,ValueError,ReferenceError):pass

def elements(op,g):
 pm=__import__('project_manager');m=pm.MANAGER
 if m is None:return []
 data=pm.read_projects();p=pm.selected(m);good=bool(p and pm.store.valid(p));out=[];px,py,pw,ph=g['projects'];sx,sy,sw,sh=g['scenes'];mx,my,mw,mh=g['controls'];bx,by,bw,bh=g['buttons']
 for pane,rows,start,x,y,w,h in [('project',m.projects,op.project_scroll,px,py,pw,ph),('scene',m.scenes,op.scene_scroll,sx,sy,sw,sh)]:
  count=g['project_rows'] if pane=='project' else g['rows'];step=15 if pane=='project' else 18
  for offset,row in enumerate(list(rows)[start:start+count]):out.append(('row',pane,start+offset,(x+2,y+2+offset*step,w-14,step),True,row.name+(' (Invalid)' if pane=='project' and not row.available else '')))
 def button(action,label,x,y,w,enabled=True,h=24):out.append(('button',action,0,(x,y,w,h),enabled,label))
 for i,(action,label) in enumerate([('NEW_PROJECT','New Project...'),('DEFAULT','Set as Default'),('ACTIVATE','Set Active Project')]):button(action,label,mx,my+i*30,mw,True if i==0 else good)
 for i,(action,label) in enumerate([('ADD','Add Project...'),('FORGET','Remove from List'),('SCAN','Scan Disk'),('CLEAR','Clear List'),('IMPORT','Import List...'),('EXPORT','Export List...')]):button(action,label,mx+5,my+108+i*30,mw-10,bool(p) if action=='FORGET' else True)
 button('DELETE','Delete Project',mx,g['h']-75,mw,good and p not in {data['active'],data['default']})
 scene=m.scenes[m.scene_index].path if 0<=m.scene_index<len(m.scenes) else ''
 for i,(action,label) in enumerate([('OPEN','Open' if scene else 'New Scene'),('DELETE_SCENE','Delete'),('HELP','Help')]):button(action,label,bx,by+i*32,bw,True if action=='HELP' else good and (bool(scene) if action=='DELETE_SCENE' else True))
 button('OPTIONS','...',g['w']-35,92,25,h=18)
 button('SORT',{'NONE':'(none)','NAME':'Name','ORIGIN':'Origin'}[m.sort],px+88,g['h']-77,pw-88,h=18)
 button('CLOSE','Close',g['w']-135,g['h']-27,125)
 return out

FONT=None;BOLD=None
def fonts():
 global FONT,BOLD
 if FONT is None:
  regular=Path('C:/Windows/Fonts/tahoma.ttf');bold=Path('C:/Windows/Fonts/tahomabd.ttf')
  FONT=blf.load(str(regular)) if regular.exists() else 0;BOLD=blf.load(str(bold)) if bold.exists() else FONT
 return FONT,BOLD

def button_pressed(op,key):return getattr(op,'pressed_button',None)==key and time.monotonic()<getattr(op,'pressed_until',0)


def draw():
 c=bpy.context
 try:op=ACTIVE.get(c.window.as_pointer())
 except AttributeError:return
 if not op or c.area!=op.area or c.region.type!='WINDOW':return
 import xsi_layout as ui,project_manager as pm
 m=pm.MANAGER
 if m is None:return
 g=geometry(c.region.width,c.region.height,c.preferences.system.ui_scale or 1);op.layout_geometry=g;s=g['scale'];height=c.region.height;rect,rounded,polygon=ui.gpu_shapes();font,bold=fonts()
 op.project_scroll=max(0,min(op.project_scroll,max(0,len(m.projects)-g['project_rows'])));op.scene_scroll=max(0,min(op.scene_scroll,max(0,len(m.scenes)-g['rows'])));op.hitboxes=elements(op,g)
 def box(x,y,w,h,color):rect(x*s,height-(y+h)*s,(x+w)*s,height-y*s,color)
 def roundbox(x,y,w,h,r,color):rounded(x*s,height-(y+h)*s,(x+w)*s,height-y*s,r*s,color)
 def text(x,y,label,size=11,color=INK,maxwidth=None,heavy=False):
  f=bold if heavy else font;blf.size(f,size*s)
  if maxwidth:
   while label and blf.dimensions(f,label)[0]>maxwidth*s:label=label[:-2]+'.' if len(label)>2 else ''
  blf.color(f,*color);blf.position(f,x*s,height-(y+size)*s,0);blf.draw(f,label)
 box(0,0,g['w'],g['h'],BG)
 # Original OpenXSI artwork; native banner proportions without Autodesk branding.
 left=55;top=5;bw=g['w']-110;box(left,top,bw,70,(.98,.99,.99,1))
 for i in range(16):
  points=[]
  for j in range(31):
   t=j/30;points.append(((left+bw*(.26+.74*t))*s,height-(top+15+i*2+13*math.sin(t*math.pi*2+i*.14))*s))
  for a,b in zip(points,points[1:]):polygon([a,b,(b[0],b[1]+.7*s),(a[0],a[1]+.7*s)],(.84,.92,.93,1))
 text(left+22,top+22,'OpenXSI',23,heavy=True);text(left+156,top+28,'Project Manager',17)
 px,py,pw,ph=g['projects'];sx,sy,sw,sh=g['scenes'];mx,my,mw,mh=g['controls']
 text(px,96,'Select a Project:');text(sx,96,'Select scene');
 # Native-style recessed group and list borders.
 roundbox(mx-2,my+89,mw+4,207,5,(.77,.76,.75,1));roundbox(mx,my+91,mw,203,4,BG);box(mx+2,my+83,68,16,BG);text(mx+5,my+85,'Project List')
 for pane,rows,start,(x,y,w,h) in [('project',m.projects,op.project_scroll,g['projects']),('scene',m.scenes,op.scene_scroll,g['scenes'])]:
  box(x,y,w,h,(.15,.15,.15,1));box(x+1,y+1,w-2,h-2,FIELD);box(x+w-17,y+1,16,h-2,(.94,.94,.94,1))
  visible=g['project_rows'] if pane=='project' else g['rows'];total=len(rows);thumb=max(16,(h-8)*min(1,visible/max(1,total)));pos=(h-8-thumb)*start/max(1,total-visible)
  box(x+w-10,y+4+pos,2,thumb,(.49,.48,.47,1))
 for kind,action,index,(x,y,w,h),enabled,label in op.hitboxes:
  if kind=='row':
   current=m.project_index if action=='project' else m.scene_index
   if index==current and (action=='project' or op.focus=='scene'):box(x,y,w-4,h,(0,.47,.80,1))
   text(x+1,y+1,label,11,WHITE,w-7,heavy=action=='scene')
  elif action=='SORT':
   text(px,g['h']-77,'Sort By:');roundbox(x,y,w,h,8,(.92,.92,.92,1));roundbox(x+1,y+1,w-2,h-2,7,(.28,.28,.28,1));text(x+7,y+2,label,10,WHITE,w-24)
   cx=x+w-9;cy=y+h/2;polygon([((cx-4)*s,height-(cy-2)*s),((cx+4)*s,height-(cy-2)*s),(cx*s,height-(cy+3)*s)],(.8,.8,.8,1))
  else:
   pressed=button_pressed(op,action)
   roundbox(x,y+1,w,h,5,(.43,.42,.41,1));roundbox(x,y,w,h-1,5,(.82,.81,.80,1));roundbox(x+1,y+1,w-2,h-3,4,(.78,.77,.76,1) if pressed else BG)
   f=bold if action!='OPTIONS' else font;blf.size(f,11*s);tw=blf.dimensions(f,label)[0]/s;text(x+max(3,(w-tw)/2),y+5,label,11,INK if enabled else (.48,.47,.46,1),w-6,heavy=action!='OPTIONS')
 data=pm.read_projects();project=pm.selected(m)
 text(10,g['h']-46,'Project Path:');path_width=sx-25;roundbox(10,g['h']-25,path_width,20,8,(.84,.83,.82,1));roundbox(11,g['h']-24,path_width-2,18,7,(.47,.46,.45,1));text(14,g['h']-22,project,10,WHITE,path_width-10)
 message=op.error or getattr(op,'notice','') or pm.LIST_WARNING or ('Active: '+(Path(data['active']).name if data['active'] else '(none)'))
 text(sx-1,g['h']-44,message,10,(.55,.06,.04,1) if op.error else INK,max(10,g['w']-sx-10))


def shutdown(op):
 if op.closed:return
 __import__('project_manager_gate').release_owner(op)
 op.closed=True;persist(op);ACTIVE.pop(op.pointer,None)
 if op.handle:
  bpy.types.SpaceImageEditor.draw_handler_remove(op.handle,'WINDOW');op.handle=None
 try:bpy.context.window_manager.event_timer_remove(op.timer)
 except (ReferenceError,ValueError):pass
 if not ACTIVE:__import__('project_manager').MANAGER=None

def close(op):
 window=op.window
 shutdown(op)
 def finish():
  live=list(bpy.context.window_manager.windows)
  if window in live:
   with bpy.context.temp_override(window=window):
    if len(live)>1:bpy.ops.wm.window_close()
    else:bpy.ops.wm.quit_blender('INVOKE_DEFAULT')
  return None
 bpy.app.timers.register(finish,first_interval=.01)

def action(op,command):
 import project_manager as pm
 op.pressed_button=command;op.pressed_until=time.monotonic()+.3;op.area.tag_redraw()
 if command=='CLOSE':close(op);return
 if command=='OPTIONS':
  def menu(self,c):
   for key,label in [('NEW','New Scene'),('SAVE','Save Scene As...'),('PREFERENCES','Data Management...'),('BLENDER_SETTINGS','Blender Settings...'),('BLENDER_ENABLE','Enable Blender Project...'),('RESET_SIZE','Reset Window Size')]:
    self.layout.operator('openxsi.project_manager_option',text=label).action=key
  window=op.window;area=op.area
  def show():
   if window in list(bpy.context.window_manager.windows):
    with bpy.context.temp_override(window=window,area=area):bpy.context.window_manager.popup_menu(menu,title='Project Manager Options')
   return None
  bpy.app.timers.register(show,first_interval=.08);return
 if command=='RESET_SIZE':native_size(op,826,530);return
 m=pm.MANAGER
 if m is None:return
 project=pm.selected(m);scene=m.scenes[m.scene_index].path if 0<=m.scene_index<len(m.scenes) else ''
 if command=='SORT':
  def choices(menu,c):
   if pm.MANAGER is not None:
    for value in ['NONE','NAME','ORIGIN']:menu.layout.prop_enum(pm.MANAGER,'sort',value)
  bpy.context.window_manager.popup_menu(choices,title='Sort By');return
 # Opening/new scenes changes the main document, so dismiss this auxiliary
 # editor first and invoke in the original scene window after cleanup.
 if command in {'OPEN','NEW','SAVE'}:
  owner=op.owner
  if owner not in list(bpy.context.window_manager.windows):op.error='The original scene window is no longer open';return
  close(op)
  def load():
   if owner not in list(bpy.context.window_manager.windows):return None
   area=next((a for a in owner.screen.areas if a.type=='VIEW_3D'),owner.screen.areas[0])
   with bpy.context.temp_override(window=owner,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.project_action('INVOKE_DEFAULT',action=command,project=project,scene=scene)
   return None
  bpy.app.timers.register(load,first_interval=.1);return
 try:
  area=op.area
  with bpy.context.temp_override(window=op.window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
   if command=='PREFERENCES':result=bpy.ops.openxsi.project_data_preferences('INVOKE_DEFAULT')
   elif command in {'NEW_PROJECT','ADD'}:result=bpy.ops.openxsi.project_folder('INVOKE_DEFAULT',create=command=='NEW_PROJECT')
   elif command in {'SCAN','IMPORT','EXPORT'}:result=bpy.ops.openxsi.project_list_file('INVOKE_DEFAULT',action=command)
   else:result=bpy.ops.openxsi.project_action('INVOKE_DEFAULT',action=command,project=project,scene=scene)
  op.error='' if result!={'CANCELLED'} else 'Action cancelled or unavailable'
 except (ValueError,RuntimeError,OSError) as e:op.error=str(e)

class Canvas(bpy.types.Operator):
 bl_idname='openxsi.project_manager_canvas';bl_label='Project Manager'
 def invoke(self,c,e):
  self.window=c.window;self.area=c.area;self.pointer=c.window.as_pointer();self.owner=OWNER;self.hwnd=None;self.saved_size=None;self.closed=False;self.project_scroll=0;self.scene_scroll=0;self.focus='project';self.error='';self.hitboxes=[];self.last_click=None;self.scroll_drag=None;self.pressed_button=None;self.pressed_until=0
  ACTIVE[self.pointer]=self;self.handle=bpy.types.SpaceImageEditor.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');self.timer=c.window_manager.event_timer_add(.25,window=c.window);c.window_manager.modal_handler_add(self);c.area.tag_redraw();return {'RUNNING_MODAL'}
 def cancel(self,c):shutdown(self)
 def modal(self,c,e):
  if self.closed:return {'FINISHED'}
  if c.window!=self.window:return {'PASS_THROUGH'}
  if e.type=='TIMER':
   persist(self);self.area.tag_redraw();return {'PASS_THROUGH'}
  if e.ctrl and e.type=='Q' and e.value=='PRESS':__import__('quit_guard').request_exit(c);return {'RUNNING_MODAL'}
  if e.ctrl and e.type in {'S','O','N'} and e.value=='PRESS':__import__('project_manager_gate').request_close(c);return {'RUNNING_MODAL'}
  if e.type=='ESC' and e.value=='PRESS':close(self);return {'FINISHED'}
  import project_manager as pm,time
  m=pm.MANAGER
  if m is None:return {'PASS_THROUGH'}
  region=next(r for r in self.area.regions if r.type=='WINDOW');g=geometry(region.width,region.height,c.preferences.system.ui_scale or 1);self.layout_geometry=g;self.hitboxes=elements(self,g)
  x=e.mouse_x-region.x;y=region.height-(e.mouse_y-region.y);x/=g['scale'];y/=g['scale']
  if self.scroll_drag:
   pane,start_y,start_index=self.scroll_drag;rows=m.projects if pane=='projects' else m.scenes;key='project_scroll' if pane=='projects' else 'scene_scroll';xx,yy,ww,hh=g[pane]
   if e.type=='MOUSEMOVE':setattr(self,key,max(0,min(max(0,len(rows)-(g['project_rows'] if pane=='projects' else g['rows'])),round(start_index+(y-start_y)*len(rows)/hh))));self.area.tag_redraw();return {'RUNNING_MODAL'}
   if e.type=='LEFTMOUSE' and e.value=='RELEASE':self.scroll_drag=None;return {'RUNNING_MODAL'}
  if e.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
   for pane,rows,key in [('projects',m.projects,'project_scroll'),('scenes',m.scenes,'scene_scroll')]:
    xx,yy,ww,hh=g[pane]
    if xx<=x<=xx+ww and yy<=y<=yy+hh:setattr(self,key,max(0,min(max(0,len(rows)-(g['project_rows'] if pane=='projects' else g['rows'])),getattr(self,key)+(3 if e.type=='WHEELDOWNMOUSE' else -3))));self.area.tag_redraw();return {'RUNNING_MODAL'}
  if e.type in {'UP_ARROW','DOWN_ARROW','HOME','END','PAGE_UP','PAGE_DOWN'} and e.value=='PRESS':
   visible=g['project_rows'] if self.focus=='project' else g['rows']
   rows=m.projects if self.focus=='project' else m.scenes;key='project_index' if self.focus=='project' else 'scene_index';index=getattr(m,key)
   index=0 if e.type=='HOME' else len(rows)-1 if e.type=='END' else index+{'UP_ARROW':-1,'DOWN_ARROW':1,'PAGE_UP':-visible,'PAGE_DOWN':visible}[e.type]
   index=max(0,min(len(rows)-1,index));setattr(m,key,index);scroll='project_scroll' if self.focus=='project' else 'scene_scroll';start=getattr(self,scroll)
   if self.focus=='project':self.scene_scroll=0;self.last_click=None
   if index<start:start=index
   elif index>=start+visible:start=index-visible+1
   setattr(self,scroll,max(0,start));self.area.tag_redraw();return {'RUNNING_MODAL'}
  if e.type=='TAB' and e.value=='PRESS':self.focus='scene' if self.focus=='project' else 'project';return {'RUNNING_MODAL'}
  if e.type in {'RET','NUMPAD_ENTER'} and e.value=='PRESS':action(self,'OPEN' if self.focus=='scene' else 'ACTIVATE');return {'RUNNING_MODAL'}
  if e.type=='LEFTMOUSE' and e.value in {'PRESS','DOUBLE_CLICK'}:
   for pane,rows,key in [('projects',m.projects,'project_scroll'),('scenes',m.scenes,'scene_scroll')]:
    xx,yy,ww,hh=g[pane]
    if xx+ww-17<=x<=xx+ww and yy<=y<=yy+hh:
     self.scroll_drag=(pane,y,getattr(self,key));return {'RUNNING_MODAL'}
   for kind,key,index,(xx,yy,ww,hh),enabled,label in self.hitboxes:
    if enabled and xx<=x<=xx+ww and yy<=y<=yy+hh:
     if kind=='button':action(self,key)
     else:
      self.focus=key;self.pressed_button=None;self.pressed_until=0
      if key=='project':m.project_index=index;self.scene_scroll=0;self.last_click=None
      else:
       m.scene_index=index;now=time.monotonic();double=e.value=='DOUBLE_CLICK' or self.last_click and self.last_click[0]==index and now-self.last_click[1]<.5;self.last_click=(index,now)
       if double:action(self,'OPEN')
     self.area.tag_redraw();return {'FINISHED'} if self.closed else {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}

OWNER=None
def open_window(c):
 global OWNER
 for op in ACTIVE.values():
  if not op.closed:
   if op.hwnd:
    import window_chrome
    ct,wt,user,dwm,callback=window_chrome._api();user.SetForegroundWindow.argtypes=[wt.HWND];user.SetForegroundWindow(op.hwnd)
   op.area.tag_redraw();return op.window
 from sphere_window import native_windows
 OWNER=c.window;before=set(c.window_manager.windows);native_before=native_windows();area=c.area if c.area and c.area.type=='VIEW_3D' else next((a for a in c.screen.areas if a.type=='VIEW_3D'),c.screen.areas[0])
 with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
 w=next(w for w in c.window_manager.windows if w not in before);a=w.screen.areas[0]
 for key in list(w.screen.keys()):
  if key.startswith('openxsi_'):del w.screen[key]
 w.screen['openxsi_project_manager_window']=True;w.screen['openxsi_pass_switch_exempt']=True;w.screen.show_statusbar=False;a.type='IMAGE_EDITOR';a.spaces.active.show_region_ui=False;a.spaces.active.show_region_toolbar=False;a.spaces.active.show_region_header=False
 with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.openxsi.project_manager_canvas('INVOKE_DEFAULT')
 op=ACTIVE[w.as_pointer()];handles=native_windows()-native_before
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome
  ct,wt,user,dwm,callback=window_chrome._api();op.hwnd=next(iter(handles));user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];user.SetWindowTextW(op.hwnd,'Project Manager - OpenXSI')
  try:
   import window_geometry as wg
   pw,ph=preferences()
   wg.apply_and_track('ProjectManager',op.hwnd,default_w=pw,default_h=ph)
  except Exception:
   native_size(op,*preferences())
  __import__('quit_guard').watch_editor(op.hwnd)
 __import__('project_manager_gate').install(c)
 return w

def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for pointer,op in list(ACTIVE.items()):
  if pointer not in live:shutdown(op)
 return .5
def register():
 __import__('project_manager_gate').register()
 if not bpy.app.background and not bpy.app.timers.is_registered(cleanup):bpy.app.timers.register(cleanup,first_interval=.5,persistent=True)
def unregister():
 __import__('project_manager_gate').unregister()
 for op in list(ACTIVE.values()):shutdown(op)
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
class Option(bpy.types.Operator):
 bl_idname='openxsi.project_manager_option';bl_label='Project Manager Option'
 bl_description='Open the selected Project Manager command'
 action:bpy.props.StringProperty()
 def execute(self,c):
  op=ACTIVE.get(c.window.as_pointer()) or next(iter(ACTIVE.values()),None)
  if not op:return {'CANCELLED'}
  action(op,self.action);op.area.tag_redraw();return {'FINISHED'}
CLASSES=(Canvas,Option)+__import__('project_manager_gate').CLASSES





