"""Shared compact primitive inspector using the reviewed Sphere palette and icons."""
import bpy,blf,json,math,sys
from pathlib import Path
import lattice_tools as pp
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None
WIDTH=326

def rows(op):
 result=[('toolbar','',0,24),('tabs','',29,18),('name','',53,19),('section','Lattice',83,18)];y=108
 if 'Lattice' in op.collapsed:return result
 for group in ['Subdivision','Interpolation','Pre-Deformed Size']:
  result.append(('group',group,y,16));y+=22
  for spec in pp.SCHEMAS['Lattice']:
   if spec['group']!=group:continue
   result.append(('enum' if group=='Interpolation' else 'number',spec['name'],y,18));y+=22
  y+=8
 return result

def dimensions(op):return WIDTH,max(235,max(y+hh for _,_,y,hh in rows(op))+12)
def scale(c,op):w,h=dimensions(op);return max(.5,min(c.region.width/w,c.region.height/h))
def object_for(op):return bpy.data.objects.get(op.object_name)
def values(op):return dict(object_for(op)['openxsi_lattice'])
def snapshot(op):
 obj=object_for(op);return (obj.name,values(op),[tuple(p.co_deform) for p in obj.data.points],tuple(obj.scale))
def apply(op,key,value,remember=True):
 obj=object_for(op)
 if not pp.editable(obj):raise ValueError('Linked, shared or shape-key lattice data is preserved')
 before=snapshot(op)
 if key=='name':
  if not str(value).strip():raise ValueError('Name must not be empty')
  obj.name=str(value);op.object_name=obj.name
 else:
  p=values(op);spec=next(s for s in pp.SCHEMAS[op.kind] if s['name']==key)
  v=bool(value) if isinstance(spec['value'],bool) else int(round(float(value))) if isinstance(spec['value'],int) else float(value)
  p[key]=v;pp.rebuild(obj,p)
 if remember:op.history.append(before)
 op.error=''
def restore(op,snap):
 obj=object_for(op);pp.rebuild(obj,snap[1]);obj.name=snap[0];op.object_name=obj.name;obj.scale=snap[3]
 for pt,co in zip(obj.data.points,snap[2]):pt.co_deform=co
def undo(op):
 if op.history:restore(op,op.history.pop())
def key_parameter(op,key):
 if not key.startswith('size'):raise ValueError('Only Pre-Deformed Size is animatable')
 obj=object_for(op);obj.keyframe_insert(data_path='["openxsi_lattice"]["'+key+'"]',group=op.kind)
def action(op,name):
 obj=object_for(op)
 if name=='key':
  for spec in pp.SCHEMAS[op.kind]:
   if spec['name'].startswith('size'):key_parameter(op,spec['name'])
 elif name in {'previous','next'}:
  curves=__import__('sphere_window').curves(obj);times=sorted({round(k.co.x) for f in curves for k in f.keyframe_points});frame=bpy.context.scene.frame_current
  choices=[t for t in times if t<frame] if name=='previous' else [t for t in times if t>frame]
  if choices:bpy.context.scene.frame_set(choices[-1] if name=='previous' else choices[0])
 elif name=='revert':undo(op)
 elif name=='presets':bpy.ops.wm.call_menu(name='OPENXSI_MT_lattice_presets')
 elif name in {'up','forward'}:op.root=True
 elif name=='back':op.root=False
 elif name=='help':op.error='Product Help is deferred'

def indicator(obj,key,frame):
 path='["openxsi_lattice"]["'+key+'"]';channels=[f for f in __import__('sphere_window').curves(obj) if f.data_path==path]
 if any(abs(k.co.x-frame)<1e-4 for f in channels for k in f.keyframe_points):return (.76,.52,.48,1)
 return (.59,.73,.53,1)

def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_lattice_window') or c.region.type!='WINDOW':return
 obj=object_for(op)
 if not obj:return
 import xsi_layout as ui,ppg_icons
 s=scale(c,op);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes();p=values(op)
 def r(x,y,w,hh,col):rect(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,col)
 def text(x,y,t,size=11,col=None,bold=False):
  f=ui.FONT_BOLD if bold else ui.FONT;blf.size(f,size*s);blf.color(f,*(col or COLORS['ink']));blf.position(f,x*s,h-(y+size)*s,0);blf.draw(f,str(t))
 def border(x,y,w,hh,col):
  rounded(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,4*s,COLORS['line']);rounded((x+1)*s,h-(y+hh-1)*s,(x+w-1)*s,h-(y+1)*s,3*s,col)
 r(0,0,c.region.width/s,c.region.height/s,COLORS['background'])
 for kind,key,y,hh in rows(op):
  if kind=='toolbar':ppg_icons.draw(r,polygon,s,h,border,COLORS);continue
  if op.root:
   if kind=='name':text(5,83,'Scene_Root',bold=True);text(12,110,'Name: '+c.scene.name)
   continue
  if kind=='tabs':
   xx=4
   for label in ['Lattice']:
    if op.tab==label:r(xx-1,y-1,len(label)*6+6,18,(.75,.75,.75,1))
    text(xx,y,label,bold=True);xx+=len(label)*6+12
   r(4,y+18,316,1,COLORS['line'])
  elif kind=='name':
   text(4,y+2,'Name');border(45,y,275,19,(55/255,52/255,52/255,1));text(49,y+2,op.buffer if op.edit=='name' else obj.name,col=(.9,.9,.9,1))
  elif kind=='section':
   r(4,y-2,316,1,(.45,.45,.45,1));xx=7;yy=y+5
   points=[(xx-3,yy-2),(xx+3,yy-2),(xx,yy+3)] if key not in op.collapsed else [(xx-2,yy-3),(xx-2,yy+3),(xx+3,yy)]
   polygon([(a*s,h-b*s) for a,b in points],COLORS['ink']);text(13,y-1,key,bold=True);text(309,y-1,'?',col=(.28,.28,.28,1))
  elif kind=='rule_label':text(14,y,'Subdivision Rule',bold=True)
  elif kind=='rule':
   border(13,y,125,18,COLORS['background']);text(18,y+2,'Linear' if obj.get('openxsi_lattice_rule')=='LINEAR' else 'Catmull-Clark',10);text(125,y+2,'v',9);text(144,y+3,'Use Loop for Triangles',9,(.4,.4,.4,1));border(303,y+2,14,14,(.73,.73,.73,1))
  elif kind=='group':
   count=sum(1 for spec in pp.SCHEMAS[op.kind] if spec['group']==key);hh=22*count+12
   r(10,y+8,310,1,(.52,.52,.52,1));r(10,y+8,1,hh,(.52,.52,.52,1));r(319,y+8,1,hh,(.52,.52,.52,1));r(10,y+8+hh,310,1,(.52,.52,.52,1));r(13,y,len(key)*6+6,16,COLORS['background']);text(14,y,key,bold=True)
  elif kind=='enum':
   spec=next(f for f in pp.SCHEMAS['Lattice'] if f['name']==key);text(14,y+2,spec['label']);border(70,y,249,18,(.24,.24,.24,1));text(75,y+2,'Curve' if p[key] else 'Linear',col=(.92,.92,.92,1));text(306,y+2,'v',col=(.92,.92,.92,1))
  elif kind=='method':
   text(16,y+2,'Subdivision Method',10);border(146,y,172,18,COLORS['background']);text(151,y+2,'Linear');text(305,y+2,'v',9)
  elif kind=='bool':
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key);border(16,y+3,12,12,COLORS['entry'])
   if p[key]:r(19,y+6,6,6,COLORS['ink'])
   text(34,y+2,spec['label'])
  elif kind=='number':
   field_x=146 if key=='freq' else 100
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key)
   if key.startswith('size'):r(14,y+5,8,8,COLORS['line']);r(15,y+6,6,6,indicator(obj,key,c.scene.frame_current))
   text(30 if key.startswith('size') else 14,y+2,spec['label'])
   border(field_x,y,319-field_x,18,COLORS['slider']);r(field_x+1,y+1,57,16,COLORS['entry']);r(field_x+58,y+1,1,16,COLORS['line'])
   lo=float(spec['suggested_min']);hi=float(spec['suggested_max']);fraction=max(0,min(1,(p[key]-lo)/(hi-lo))) if hi>lo else 0;r(field_x+59+fraction*(314-field_x-59),y+1,3,16,(.29,.29,.29,1))
   text(field_x+5,y+2,op.buffer if op.edit==key else format(p[key],'.7g'))
 if op.menu_y:
  for i,label in enumerate(['Linear','Curve']):border(13,op.menu_y+i*18,145,18,(.79,.79,.79,1));text(18,op.menu_y+i*18+2,label,col=(.45,.45,.45,1) if i==1 else None)
 if op.error:text(5,dimensions(op)[1]-12,op.error[:55],9,(.45,.1,.1,1))

class OPENXSI_MT_lattice_presets(bpy.types.Menu):
 bl_label='Lattice Presets'
 def draw(self,c):
  self.layout.operator('openxsi.lattice_preset',text='Save Preset...').save=True
  self.layout.operator('openxsi.lattice_preset',text='Load Preset...').save=False
class OPENXSI_OT_lattice_preset(bpy.types.Operator):
 bl_idname='openxsi.lattice_preset';bl_label='Lattice Preset'
 filepath:bpy.props.StringProperty(subtype='FILE_PATH');save:bpy.props.BoolProperty();filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
 def invoke(self,c,event):
  op=ACTIVE.get(c.window.as_pointer())
  if not op:return {'CANCELLED'}
  self.owner=c.window.as_pointer();self.filepath=op.kind+'.json';c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
 def execute(self,c):
  op=ACTIVE.get(self.owner)
  if not op or not object_for(op):return {'CANCELLED'}
  try:
   path=Path(self.filepath)
   if self.save:path.write_text(json.dumps({'kind':op.kind,'parameters':values(op)},indent=2))
   else:
    d=json.loads(path.read_text());assert d['kind']==op.kind,'Preset primitive type differs';pp.validate(op.kind,d['parameters']);before=snapshot(op);pp.rebuild(object_for(op),d['parameters']);op.history.append(before)
  except (OSError,ValueError,KeyError,AssertionError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class OPENXSI_OT_lattice_canvas(bpy.types.Operator):
 bl_idname='openxsi.lattice_canvas';bl_label='Lattice Properties'
 object_name:bpy.props.StringProperty()
 def invoke(self,c,event):
  self.kind='Lattice';self.collapsed=set();self.edit=None;self.buffer='';self.selected=False;self.drag=None;self.history=[];self.menu_y=0;self.tab=self.kind;self.root=False;self.error='';self.window=c.window;self.area=c.area
  ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def commit(self):
  if self.edit:
   try:apply(self,self.edit,self.buffer if self.edit=='name' else float(self.buffer));self.edit=None
   except (ValueError,OverflowError) as e:self.error=str(e);return False
  return True
 def modal(self,c,event):
  if ACTIVE.get(self.window.as_pointer()) is not self:return {'CANCELLED'}
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  if not object_for(self):ACTIVE.pop(c.window.as_pointer(),None);return {'CANCELLED'}
  s=scale(c,self);x=event.mouse_region_x/s;y=(c.region.height-event.mouse_region_y)/s
  self.area.tag_redraw()
  if event.type=='ESC' and event.value=='PRESS':
   if self.drag:restore(self,self.drag[1]);self.history=self.history[:self.drag[2]]
   self.drag=None;self.edit=None;self.menu_y=0;self.error='';return {'RUNNING_MODAL'}
  if event.ctrl and event.type=='Z' and event.value=='PRESS' and not self.edit:
   try:undo(self)
   except ValueError as e:self.error=str(e)
   return {'RUNNING_MODAL'}
  if self.edit and event.value=='PRESS':
   if event.type in {'RET','NUMPAD_ENTER','TAB'}:
    key=self.edit
    if self.commit() and event.type=='TAB':
     keys=['name']+[p['name'] for p in pp.SCHEMAS[self.kind] if not isinstance(p['value'],bool)];self.edit=keys[(keys.index(key)+(-1 if event.shift else 1))%len(keys)];self.buffer=str(object_for(self).name if self.edit=='name' else values(self)[self.edit]);self.selected=True
   elif event.ctrl and event.type=='A':self.selected=True
   elif event.type=='BACK_SPACE':self.buffer='' if self.selected else self.buffer[:-1];self.selected=False
   elif event.type=='DEL':self.buffer='';self.selected=False
   elif event.unicode:self.buffer=('' if self.selected else self.buffer)+event.unicode;self.selected=False
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}:return {'RUNNING_MODAL'}
  if self.drag:
   if event.type=='MOUSEMOVE':
    key=self.drag[0];spec=next(p for p in pp.SCHEMAS[self.kind] if p['name']==key);lo=float(spec['suggested_min']);hi=float(spec['suggested_max'])
    try:apply(self,key,lo+max(0,min(1,(x-(205 if key=='freq' else 159))/(112 if key=='freq' else 158)))*(hi-lo),remember=False)
    except ValueError as e:self.error=str(e)
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':self.drag=None;return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if not self.commit():return {'RUNNING_MODAL'}
   if self.menu_y:
    i=int((y-self.menu_y)/18)
    if 13<=x<=158 and 0<=i<2:
     try:apply(self,self.menu_key,i)
     except ValueError as e:self.error=str(e)
    self.menu_y=0;return {'RUNNING_MODAL'}
   hit=next(((kind,key,yy) for kind,key,yy,hh in rows(self) if yy<=y<yy+hh),None)
   if not hit:return {'RUNNING_MODAL'}
   kind,key,yy=hit
   if kind=='toolbar':
    import ppg_icons
    for xx,name in ppg_icons.BUTTONS:
     if xx<=x<xx+16:
      try:action(self,name)
      except (ValueError,RuntimeError) as e:self.error=str(e)
      break
   elif not self.root:
    if kind=='section' and x<300:
     if key in self.collapsed:self.collapsed.remove(key)
     else:self.collapsed.add(key)
    elif kind=='tabs':
     xx=4
     for label in ['Lattice']:
      if xx<=x<xx+len(label)*6+12:self.tab=label;self.collapsed.discard(label)
      xx+=len(label)*6+12
    elif kind=='name' and x>=45:self.edit='name';self.buffer=object_for(self).name;self.selected=True
    elif kind=='enum':self.menu_key=key;self.menu_y=yy+18
    elif kind=='method':self.error='Angular subdivision is not implemented'
    elif kind=='rule':
     if x<140:self.menu_y=yy+18
     else:self.error='Loop triangle subdivision is not implemented'
    elif kind in {'number','bool'}:
     try:
      if kind=='bool':apply(self,key,not values(self)[key])
      elif x<25:key_parameter(self,key)
      elif x>=(205 if key=='freq' else 159):self.drag=(key,snapshot(self),len(self.history));self.history.append(snapshot(self))
      elif x>=(146 if key=='freq' else 100):self.edit=key;self.buffer=format(values(self)[key],'.7g');self.selected=True
     except (ValueError,RuntimeError) as e:self.error=str(e)
   return {'RUNNING_MODAL'}
  return {'RUNNING_MODAL'}

def open_editor(c,obj):
 from sphere_window import native_windows
 window=__import__('inspector_windows').reuse(c);native_before=native_windows()
 if window is None:
  before={w.as_pointer() for w in c.window_manager.windows};bpy.ops.screen.area_dupli('INVOKE_DEFAULT');window=next(w for w in c.window_manager.windows if w.as_pointer() not in before)
 screen=window.screen
 for key in ['openxsi_left_toolbar','openxsi_right_panel','openxsi_layout_building','openxsi_sphere_window']:
  if key in screen:del screen[key]
 screen['openxsi_lattice_window']=True;area=screen.areas[0];area.type='VIEW_3D';space=area.spaces.active
 space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_header=False;space.show_region_hud=False;space.show_gizmo=False;space.overlay.show_overlays=False
 with c.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.lattice_canvas('INVOKE_DEFAULT',object_name=obj.name)
 with c.temp_override(window=window,area=area):
  if any(r.type=='HUD' and r.width>0 for r in area.regions):bpy.ops.screen.region_toggle(region_type='HUD')
 op=ACTIVE[window.as_pointer()];handles=native_windows()-native_before
 if screen.get('openxsi_settings_hwnd'):handles={screen['openxsi_settings_hwnd']}
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,'Scene_Root : '+obj.name+' (General)');user.SetWindowPos(hwnd,None,rc.left,rc.top,334,dimensions(op)[1]+40,0x0004|0x0010);quit_guard.watch_editor(hwnd);op.native_handle=hwnd
 area.tag_redraw();__import__('inspector_windows').opened(c,window,'openxsi_lattice_window');return window

def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr in list(ACTIVE):
  if ptr not in live:ACTIVE.pop(ptr,None)
  else:
   op=ACTIVE[ptr];obj=object_for(op)
   if obj and getattr(op,'native_handle',None):
    import window_chrome
    ct,wt,user,dwm,callback=window_chrome._api();user.SetWindowTextW(op.native_handle,'Scene_Root : '+obj.name+' (General)')
 return .5
CLASSES=[OPENXSI_MT_lattice_presets,OPENXSI_OT_lattice_preset,OPENXSI_OT_lattice_canvas]
def register():
 global HANDLE
 for cls in CLASSES:bpy.utils.register_class(cls)
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(cleanup,first_interval=.5)
def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 ACTIVE.clear()
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
