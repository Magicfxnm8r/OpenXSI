"""Session-only movable menu windows sharing the existing command catalog."""
import bpy,blf,sys
from bpy.app.handlers import persistent
STATE={};HANDLE=None;PENDING=[]

def items(key):return __import__('left_menu').entries(key)
def enabled(c,item):
 import main_menu_bar as bar
 if item[0]=='branch':return item[2] in __import__('menu_system').CATALOG
 w,a=bar.main_context(c)
 if not a:return False
 with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):return __import__('left_menu').available(bpy.context,item[2])

def draw():
 c=bpy.context;s=STATE.get(c.window.as_pointer())
 if not s or not c.screen.get('openxsi_floating_menu') or c.region.type!='WINDOW':return
 import xsi_layout as ui
 rect,rounded,poly=ui.gpu_shapes();scale=c.preferences.system.ui_scale or 1;h=c.region.height;width=c.region.width
 def box(x,y,w,hh,col):rect(x*scale,h-(y+hh)*scale,(x+w)*scale,h-y*scale,col)
 def text(x,y,value,color=(.07,.07,.07,1),size=11):
  blf.size(0,size*scale);blf.color(0,*color);blf.position(0,x*scale,h-(y+size)*scale,0);blf.draw(0,str(value))
 box(0,0,width/scale,h/scale,(.68,.67,.66,1));box(0,0,width/scale,25,(.74,.74,.74,1));text(6,6,'< Back' if s['history'] else s['key']);text(width/scale-24,5,'×')
 rows=items(s['key']);s['hits']=[];y=29
 for i,item in enumerate(rows[s['offset']:],s['offset']):
  kind,label,path=item;hh=8 if kind=='separator' else 22
  if y+hh>h/scale:break
  if kind=='separator':box(5,y+3,width/scale-10,1,(.47,.47,.47,1))
  elif kind=='section':text(6,y+3,label)
  else:
   ok=enabled(c,item)
   if i==s['hover']:box(2,y,width/scale-4,hh,(.79,.79,.79,1))
   text(8,y+4,label,(.05,.05,.05,1) if ok else (.44,.44,.44,1))
   if kind=='branch':text(width/scale-20,y+4,'>')
   s['hits'].append((y,y+hh,item,ok,i))
  y+=hh

class TearOff(bpy.types.Operator):
 bl_idname='openxsi.tearoff_menu';bl_label='Tear Off Menu'
 key:bpy.props.StringProperty()
 def execute(self,c):
  import main_menu_bar as bar
  if self.key not in __import__('menu_system').CATALOG:return {'CANCELLED'}
  w,a=bar.main_context(c)
  if not a:return {'CANCELLED'}
  before={w.as_pointer() for w in c.window_manager.windows};native=__import__('sphere_window').native_windows()
  with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
  new=next(w for w in c.window_manager.windows if w.as_pointer() not in before);screen=new.screen
  for k in list(screen.keys()):
   if k.startswith('openxsi_'):del screen[k]
  screen['openxsi_floating_menu']=True;screen['openxsi_menu_owner']=str(w.as_pointer());area=screen.areas[0];sp=area.spaces.active
  sp.show_region_header=False;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_hud=False;sp.show_gizmo=False;sp.overlay.show_overlays=False
  STATE[new.as_pointer()]=dict(key=self.key,history=[],offset=0,hover=-1,hits=[])
  with c.temp_override(window=new,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.floating_menu_events('INVOKE_DEFAULT')
  bar.size_window(native,self.key,320,min(720,70+22*len(items(self.key))))
  return {'FINISHED'}

class Events(bpy.types.Operator):
 bl_idname='openxsi.floating_menu_events';bl_label='Floating Menu'
 def invoke(self,c,e):self.window=c.window;self.area=c.area;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,e):
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  s=STATE.get(c.window.as_pointer())
  if not s:return {'CANCELLED'}
  self.area.tag_redraw();scale=c.preferences.system.ui_scale or 1;x=e.mouse_region_x/scale;y=(c.region.height-e.mouse_region_y)/scale
  hit=next((v for v in s['hits'] if v[0]<=y<v[1]),None)
  if e.type=='MOUSEMOVE':s['hover']=hit[4] if hit else -1
  elif e.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:s['offset']=max(0,min(max(0,len(items(s['key']))-1),s['offset']+(3 if e.type=='WHEELDOWNMOUSE' else -3)))
  elif e.type=='LEFTMOUSE' and e.value=='PRESS':
   if y<25:
    if x>c.region.width/scale-30:
     STATE.pop(c.window.as_pointer(),None);bpy.ops.wm.window_close();return {'FINISHED'}
    if s['history']:s['key']=s['history'].pop();s['offset']=0
   elif hit and hit[3]:
    kind,label,path=hit[2]
    if kind=='branch':s['history'].append(s['key']);s['key']=path;s['offset']=0
    else:
     import main_menu_bar as bar
     w,a=bar.main_context(c)
     if a:
      with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
       catalog=__import__('menu_system')
       if path in catalog.TOGGLES:
        prop=catalog.TOGGLES[path];setattr(a.spaces.active,prop,not getattr(a.spaces.active,prop));a.tag_redraw()
       else:bpy.ops.openxsi.toolbar_command('INVOKE_DEFAULT',path=path)
  return {'RUNNING_MODAL'}

def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr in list(STATE):
  if ptr not in live:STATE.pop(ptr,None)
 return 1

@persistent
def before_load(*_):
 PENDING.clear();live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr,s in STATE.items():
  if ptr in live:PENDING.append(dict(key=s['key'],history=list(s['history']),offset=s['offset']))

@persistent
def loaded(*_):
 STATE.clear()
 def close():
  for w in list(bpy.context.window_manager.windows):
   if w.screen.get('openxsi_floating_menu'):
    with bpy.context.temp_override(window=w):bpy.ops.wm.window_close()
  owner=next((w for w in bpy.context.window_manager.windows if not w.screen.get('openxsi_scene_search')),None)
  if owner:
   with bpy.context.temp_override(window=owner):
    area=__import__('xsi_layout').target_view(bpy.context)
   if area:
    with bpy.context.temp_override(window=owner,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
     for spec in PENDING:
      old=set(STATE);bpy.ops.openxsi.tearoff_menu(key=spec['key']);ptr=next(iter(set(STATE)-old));STATE[ptr]['history']=spec['history'];STATE[ptr]['offset']=spec['offset']
  PENDING.clear()
  return None
 if not bpy.app.background:bpy.app.timers.register(close,first_interval=.1)

def register():
 global HANDLE
 for cls in [TearOff,Events]:bpy.utils.register_class(cls)
 if not bpy.app.background:HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(cleanup,first_interval=1,persistent=True)
 bpy.app.handlers.load_post.append(loaded)
 bpy.app.handlers.load_pre.append(before_load)
def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 if before_load in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(before_load)
 STATE.clear();PENDING.clear()
 for cls in [Events,TearOff]:bpy.utils.unregister_class(cls)
