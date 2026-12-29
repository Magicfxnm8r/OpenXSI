"""Compact modal forms for typed user-data workflows; all writes wait for OK."""
import bpy,blf,json,math,sys
import userdata_tools as ud
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None;PENDING=[]
TITLES={'TEMPLATE':'New Template','PARAMETER':'New Custom Parameter','MAP':'New Templated Data Map','SET':'Set User Data Value','EDIT':'Edit User Data Value'}
def rows(op):
 result=[];y=35
 if op.data['action'] in {'SET','EDIT'}:
  result.append(('map_picker','',y,20));y+=27
 for field in op.fields:
  key=field['key']
  if op.data['action']=='PARAMETER':
   numeric=op.values['type'] in {'Float','Integer'}
   if key in {'min','max','ui_enabled','ui_min','ui_max'} and not numeric:continue
   if key in {'min','ui_enabled'}:result.append(('group','Value Range' if key=='min' else 'UI Range',y,17));y+=22
  result.append(('field',key,y,20));y+=25
 return result
def height(op):return max(185,max((y+h for _,_,y,h in rows(op)),default=40)+ (66 if op.data['action'] in {'SET','EDIT'} else 48))
def scale(c,op):return max(.5,min(c.region.width/326,c.region.height/height(op)))
def spec(op,key):return next(f for f in op.fields if f['key']==key)
def enabled(op,key):return key not in {'ui_min','ui_max'} or bool(op.values.get('ui_enabled'))
def kind(op,key):return ('bool' if op.values['type']=='Boolean' else 'number' if op.values['type'] in {'Float','Integer'} else 'text') if op.data['action']=='PARAMETER' and key=='default' else spec(op,key)['kind']
def slider_range(op,key):
 if op.data['action'] in {'SET','EDIT'}:
  field=next(f for f in op.data['field_definitions'] if f['name']==key)
  if field['type'] not in {'Float','Integer'}:return None
  return (field['ui_min'],field['ui_max'],field['type']) if field['ui_enabled'] else (field['min'],field['max'],field['type'])
 if op.data['action']=='PARAMETER' and key=='default' and op.values['type'] in {'Float','Integer'}:
  try:return (float(op.values['ui_min']),float(op.values['ui_max']),op.values['type']) if op.values['ui_enabled'] else (float(op.values['min']),float(op.values['max']),op.values['type'])
  except ValueError:return None
 return None

def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_userdata_window') or c.region.type!='WINDOW':return
 import xsi_layout as ui
 rect,rounded,polygon=ui.gpu_shapes();s=scale(c,op);h=c.region.height
 def r(x,y,w,hh,color):rect(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,color)
 def text(x,y,value,size=11,color=None,bold=False,width=None):
  font=ui.FONT_BOLD if bold else ui.FONT;blf.size(font,size*s);blf.color(font,*(color or COLORS['ink']));blf.position(font,x*s,h-(y+size)*s,0);value=str(value)
  if width:
   if len(value)>256:value=value[:253]+'...'
   while value and blf.dimensions(font,value)[0]>width*s:value=value[:-4]+'...' if len(value)>4 else ''
  blf.draw(font,value)
 def border(x,y,w,hh,fill):
  rounded(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,4*s,COLORS['line']);rounded((x+1)*s,h-(y+hh-1)*s,(x+w-1)*s,h-(y+1)*s,3*s,fill)
 r(0,0,c.region.width/s,c.region.height/s,COLORS['background']);text(8,7,TITLES[op.data['action']],bold=True);r(4,26,316,1,COLORS['line'])
 for row,key,y,hh in rows(op):
  if row=='group':r(8,y+8,310,1,(.5,.5,.5,1));r(12,y,len(key)*6+7,17,COLORS['background']);text(14,y,key,bold=True);continue
  if row=='map_picker':
   text(9,y+3,'Data Map');border(106,y,211,20,COLORS['entry']);text(111,y+3,op.data['map_name'],width=188);text(305,y+3,'v',9);continue
  f=spec(op,key);value=op.values[key];typ=kind(op,key);on=enabled(op,key);color=COLORS['ink'] if on else (.42,.42,.42,1);text(9,y+3,f['label'],10 if len(f['label'])>14 else 11,color)
  if typ=='bool':
   border(107,y+3,14,14,COLORS['entry'])
   if value is True or str(value).casefold() in {'true','1'}:r(110,y+6,8,8,COLORS['ink'])
  else:
   border(106,y,211,20,COLORS['entry']);bounds=slider_range(op,key)
   if bounds:
    r(163,y+1,153,18,COLORS['slider']);r(162,y+1,1,18,COLORS['line'])
    try:fraction=max(0,min(1,(float(value)-bounds[0])/(bounds[1]-bounds[0]))) if bounds[1]>bounds[0] else 0;r(164+fraction*148,y+1,3,18,COLORS['line'])
    except (ValueError,TypeError):pass
   display=op.buffer if op.edit==key else dict(f['options']).get(value,value) if typ=='enum' else value
   text(111,y+3,display,color=color,width=45 if bounds else 190 if typ=='enum' else 201)
   if typ=='enum':text(305,y+3,'v',9)
 y=height(op)-30
 if op.data['action'] in {'SET','EDIT'}:text(9,y-21,'OK returns to Object mode for safe Undo.',9)
 for x,label in [(158,'OK'),(240,'Cancel')]:border(x,y,77,21,COLORS['background']);text(x+16,y+4,label)
 if op.menu:
  field,yy,options=op.menu
  for i,(value,label) in enumerate(options[op.menu_offset:op.menu_offset+6]):border(106,yy+i*21,211,21,(.79,.79,.79,1));text(111,yy+i*21+3,label,width=196)
 if op.error:text(7,height(op)-47,op.error,9,(.45,.10,.10,1),width=312)

class OPENXSI_OT_userdata_form(bpy.types.Operator):
 bl_idname='openxsi.userdata_form';bl_label='User Data'
 payload:bpy.props.StringProperty()
 def invoke(self,c,event):
  p=json.loads(self.payload);self.data=p['data'];self.fields=p['fields'];self.values=p['values'];self.owner=int(p['owner']);self.window=c.window;self.area=c.area;self.edit=None;self.buffer='';self.selected=False;self.drag=None;self.menu=None;self.menu_offset=0;self.error='';self.done=False;ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def accept_text(self):
  if self.edit:self.values[self.edit]=self.buffer;self.edit=None
 def close(self,c,commit=False):
  self.accept_text()
  # Pending forms never initialize or mutate component records until the separate Undo operator executes.
  payload=json.dumps({'data':self.data,'values':self.values});owner=self.owner;editor=c.window.as_pointer();self.done=True
  def finish():
   main=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==owner),None);window=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==editor),None)
   if commit and main:
    area=next((a for a in main.screen.areas if a.type=='VIEW_3D' and a.width>260),None)
    if not area:return None
    with bpy.context.temp_override(window=main,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
     result=bpy.ops.openxsi.user_data_commit('EXEC_DEFAULT',True,payload=payload)
    if result!={'FINISHED'}:
     if window:
      op=ACTIVE.get(editor)
      if op:op.done=False;op.error=ud.LAST_ERROR or 'Values were not applied'
     return None
   if window:
    ACTIVE.pop(editor,None)
    with bpy.context.temp_override(window=window):bpy.ops.wm.window_close()
   return None
  bpy.app.timers.register(finish,first_interval=.01)
 def modal(self,c,event):
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  if self.done:return {'RUNNING_MODAL'}
  s=scale(c,self);x=event.mouse_region_x/s;y=(c.region.height-event.mouse_region_y)/s;self.area.tag_redraw()
  if self.menu and event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
   self.menu_offset=max(0,min(max(0,len(self.menu[2])-6),self.menu_offset+(1 if event.type=='WHEELDOWNMOUSE' else -1)));return {'RUNNING_MODAL'}
  if event.type=='ESC' and event.value=='PRESS':self.close(c);return {'RUNNING_MODAL'}
  if event.type in {'RET','NUMPAD_ENTER'} and event.value=='PRESS':self.close(c,True);return {'RUNNING_MODAL'}
  if event.type=='TAB' and event.value=='PRESS':
   old=self.edit;self.accept_text();keys=[k for row,k,yy,hh in rows(self) if row=='field' and kind(self,k) not in {'enum','bool'} and enabled(self,k)];self.edit=keys[(keys.index(old)+(-1 if event.shift else 1))%len(keys)] if old in keys else keys[0] if keys else None
   if self.edit:self.buffer=str(self.values[self.edit]);self.selected=True
   return {'RUNNING_MODAL'}
  if self.edit and event.value=='PRESS':
   if event.ctrl and event.type=='A':self.selected=True
   elif event.type=='BACK_SPACE':self.buffer='' if self.selected else self.buffer[:-1];self.selected=False
   elif event.type=='DEL':self.buffer='';self.selected=False
   elif event.unicode:self.buffer=('' if self.selected else self.buffer)+event.unicode;self.selected=False
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}:return {'RUNNING_MODAL'}
  if self.drag:
   if event.type=='MOUSEMOVE':
    bounds=slider_range(self,self.drag)
    if bounds:
     value=bounds[0]+max(0,min(1,(x-164)/148))*(bounds[1]-bounds[0]);self.values[self.drag]=round(value) if bounds[2]=='Integer' else value
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':self.drag=None;return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   self.accept_text()
   if self.menu:
    field,yy,options=self.menu;i=int((y-yy)/21)+self.menu_offset
    if 106<=x<317 and 0<=i<len(options):
     value=options[i][0]
     if field=='$map':
      obj=bpy.data.objects.get(self.data['object_name']);self.data,self.fields,self.values=ud.form(obj,self.data['action'],value)
     else:
      self.values[field]=value
      if field=='type':self.values['default']='' if value=='String' else False if value=='Boolean' else '0'
    self.menu=None;return {'RUNNING_MODAL'}
   if height(self)-30<=y<height(self)-9:
    if 158<=x<235:self.close(c,True)
    elif 240<=x<317:self.close(c)
    return {'RUNNING_MODAL'}
   hit=next(((row,k,yy) for row,k,yy,hh in rows(self) if yy<=y<yy+hh),None)
   if hit:
    row,key,yy=hit
    if row=='map_picker':
     options=self.data['map_choices'];self.menu=('$map',max(30,min(yy+21,height(self)-8-21*min(6,len(options)))),options);self.menu_offset=0
    elif row=='field' and x>=106 and enabled(self,key):
     typ=kind(self,key)
     if typ=='enum':
      options=spec(self,key)['options'];self.menu=(key,max(30,min(yy+21,height(self)-8-21*min(6,len(options)))),options);self.menu_offset=0
     elif typ=='bool':self.values[key]=not (self.values[key] is True or str(self.values[key]).casefold() in {'true','1'})
     elif slider_range(self,key) and x>=163:self.drag=key
     else:self.edit=key;self.buffer=str(self.values[key]);self.selected=True
   return {'RUNNING_MODAL'}
  return {'RUNNING_MODAL'}

def open_editor(c,data,fields,values):
 from sphere_window import native_windows
 before={w.as_pointer() for w in c.window_manager.windows};native_before=native_windows();owner=c.window.as_pointer();bpy.ops.screen.area_dupli('INVOKE_DEFAULT');window=next(w for w in c.window_manager.windows if w.as_pointer() not in before);screen=window.screen
 for key in ['openxsi_left_toolbar','openxsi_right_panel','openxsi_layout_building','openxsi_sphere_window','openxsi_primitive_window']:
  if key in screen:del screen[key]
 screen['openxsi_userdata_window']=True;area=screen.areas[0];area.type='VIEW_3D';space=area.spaces.active;space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_header=False;space.show_gizmo=False;space.overlay.show_overlays=False
 with c.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.userdata_form('INVOKE_DEFAULT',payload=json.dumps(dict(data=data,fields=fields,values=values,owner=owner)))
 op=ACTIVE[window.as_pointer()];handles=native_windows()-native_before
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,TITLES[data['action']]);user.SetWindowPos(hwnd,None,rc.left,rc.top,334,height(op)+40,0x0004|0x0010);quit_guard.watch_editor(hwnd)
 area.tag_redraw();return window

def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for k in list(ACTIVE):
  if k not in live:ACTIVE.pop(k,None)
 return .5
def register():
 global HANDLE
 bpy.utils.register_class(OPENXSI_OT_userdata_form);HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(cleanup,first_interval=.5)
def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 ACTIVE.clear();bpy.utils.unregister_class(OPENXSI_OT_userdata_form)

