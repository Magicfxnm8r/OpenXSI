"""Compact native-reference material inspector, backed by actual shader sockets."""
import bpy,blf,sys,json,math
from pathlib import Path
import phong_material as shader
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None
def target(op):
 mat=next((m for m in bpy.data.materials if str(m.as_pointer())==op.material_pointer),None)
 node=next((n for n in mat.node_tree.nodes if str(n.as_pointer())==op.node_pointer),None) if mat and mat.node_tree else None
 return mat,node
def rows(op):
 out=[('toolbar','',0,24),('section','',26,18),('tabs','',45,36),('name','',85,19)];y=108
 if op.collapsed:return out
 for title,keys in shader.PAGES[op.page][1]:
  start=y;y+=18
  for key in keys:
   kind=shader.FIELDS[key][1];height=52 if kind=='COLOR' else 18 if kind=='BOOL' else 22;out.append((kind,key,y,height));y+=height
  out.append(('group',title,start,y-start+6));y+=16
 return out
def dimensions(op):return 326,max(390,max(y+h for kind,key,y,h in rows(op))+10)
def scale(c,op):w,h=dimensions(op);return max(.5,min(c.region.width/w,c.region.height/h))
def editable(mat,node,key):
 s=shader.socket(node,key) if node else None
 return bool(mat and not mat.library and not mat.node_tree.library and s and not s.is_linked)
def snapshot(op):
 mat,node=target(op);return (node.name,node.label,{k:shader.value(node,k) for k in shader.FIELDS if editable(mat,node,k)},mat.name)
def restore(op,snap):
 mat,node=target(op);node.name=snap[0];node.label=snap[1];mat.name=snap[3]
 for key,value in snap[2].items():shader.set_value(mat,node,key,value)
def apply(op,key,value,channel=-1,remember=True):
 mat,node=target(op)
 if not mat or not node or mat.library or mat.node_tree.library:raise ValueError('Shader is missing or read-only')
 before=snapshot(op)
 if key=='name':
  if not str(value).strip():raise ValueError('Name must not be empty')
  node.name=str(value)
  if node.get('openxsi_phong'):node.label=node.name
 else:
  if not editable(mat,node,key):raise ValueError('This control is connected or unavailable on this shader')
  if channel>=0:
   color=shader.value(node,key);color[channel]=float(value);value=color
  shader.set_value(mat,node,key,value)
 if remember:op.history.append(before)
 op.error=''
 for w in bpy.context.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()
def keyframe(op,key):
 mat,node=target(op);s=shader.socket(node,key)
 if not editable(mat,node,key):raise ValueError('Cannot key a connected or unavailable control')
 s.keyframe_insert(data_path='default_value',group=node.name)
def indicator(mat,node,key,frame):
 s=shader.socket(node,key)
 if not s:return (.65,.65,.65,1)
 path=s.path_from_id('default_value');curves=[f for f in __import__('sphere_window').curves(mat.node_tree) if f.data_path==path]
 if any(abs(k.co.x-frame)<1e-4 for f in curves for k in f.keyframe_points):return (.76,.52,.48,1)
 return (.60,.74,.55,1)
def action(op,name):
 mat,node=target(op)
 if name=='key':
  for kind,key,y,h in rows(op):
   if kind in {'BOOL','FLOAT','COLOR'} and editable(mat,node,key):keyframe(op,key)
 elif name in {'previous','next'}:
  curves=__import__('sphere_window').curves(mat.node_tree);times=sorted({round(k.co.x) for f in curves for k in f.keyframe_points});frame=bpy.context.scene.frame_current;choices=[t for t in times if t<frame] if name=='previous' else [t for t in times if t>frame]
  if choices:bpy.context.scene.frame_set(choices[-1] if name=='previous' else choices[0])
 elif name=='revert':
  if op.history:restore(op,op.history.pop())
 elif name=='presets':bpy.ops.wm.call_menu(name='OPENXSI_MT_material_presets')
 elif name in {'up','back','forward'}:op.overview=not op.overview
 elif name=='help':op.error='Product Help is deferred'
def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_material_window') or c.region.type!='WINDOW':return
 mat,node=target(op)
 if not node:return
 import xsi_layout as ui,ppg_icons
 s=scale(c,op);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes()
 def r(x,y,w,hh,col):rect(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,col)
 def text(x,y,t,size=11,col=None,bold=False):
  f=ui.FONT_BOLD if bold else ui.FONT;blf.size(f,size*s);blf.color(f,*(col or COLORS['ink']));blf.position(f,x*s,h-(y+size)*s,0);blf.draw(f,str(t))
 def border(x,y,w,hh,col):
  rounded(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,4*s,COLORS['line']);rounded((x+1)*s,h-(y+hh-1)*s,(x+w-1)*s,h-(y+1)*s,3*s,col)
 r(0,0,c.region.width/s,c.region.height/s,COLORS['background'])
 # Draw group borders before their contents.
 for kind,key,y,hh in rows(op):
  if kind!='group':continue
  for x,yy,w,ht in [(8,y+7,310,1),(8,y+7,1,hh-7),(317,y+7,1,hh-7),(8,y+hh,310,1)]:r(x,yy,w,ht,(.48,.48,.48,1))
  r(12,y,len(key)*6+6,15,COLORS['background']);text(13,y,key,bold=True)
 for kind,key,y,hh in rows(op):
  if kind=='toolbar':ppg_icons.draw(r,polygon,s,h,border,COLORS);continue
  if kind=='section':
   r(3,y-2,318,1,COLORS['line']);pts=[(4,y+2),(10,y+2),(7,y+6)] if not op.collapsed else [(4,y),(4,y+7),(9,y+3)];polygon([(a*s,h-b*s) for a,b in pts],COLORS['ink']);text(14,y-1,mat.name if op.overview else node.name,bold=True);text(309,y,'?',col=(.4,.4,.4,1));continue
  if kind=='tabs':
   for i,(x,yy,w,label) in enumerate([(4,y,79,'Illumination'),(84,y,235,'Transparency / Reflection'),(4,y+18,315,'Indirect Illumination')]):
    r(x-1,yy-1,w,18,(.76,.76,.76,1) if op.page==i else (.69,.69,.69,1));text(x,yy,label,bold=True)
   continue
  if kind=='name':
   text(5,y+2,'Name');border(73,y,246,19,(.21,.20,.20,1));text(78,y+2,op.buffer if op.edit==('name',-1) else mat.name if op.overview else node.name,col=(.92,.92,.92,1));continue
  if op.overview:
   if kind=='BOOL' and key in {'diffuse_inuse','refract_inuse','translucent_inuse'}:text(15,y,'Shader: '+node.name)
   continue
  if kind not in {'BOOL','FLOAT','COLOR'}:continue
  enabled=editable(mat,node,key);value=shader.value(node,key);ink=COLORS['ink'] if enabled else (.43,.43,.43,1)
  r(18,y+6,8,8,COLORS['line']);r(19,y+7,6,6,indicator(mat,node,key,c.scene.frame_current) if enabled else (.65,.65,.65,1))
  if key=='shiny':text(31,y-1,'Specular',10,col=ink);text(31,y+9,'Decay',10,col=ink)
  else:text(31,y+3,shader.FIELDS[key][0],col=ink)
  if kind=='BOOL':
   for x in range(82,273,6):r(x,y+12,2,1,(.49,.49,.49,1))
   border(277,y+3,13,13,(.77,.77,.77,1))
   if value:polygon([((277+a)*s,h-(y+3+b)*s) for a,b in [(2,6),(4,8),(10,2),(11,3),(4,10),(1,7)]],COLORS['ink'])
  elif kind=='FLOAT':
   border(101,y+1,187,18,COLORS['slider']);r(102,y+2,57,16,COLORS['entry']);r(160,y+2,1,16,COLORS['line']);v=float(value or 0);fraction=min(1,max(0,v/(100 if key=='shiny' else 2 if key=='index_of_refraction' else 1)));r(161+fraction*121,y+2,3,16,(.3,.3,.3,1));text(106,y+2,op.buffer if op.edit==(key,-1) else format(v,'.6g') if value is not None else '—',col=ink)
  else:
   color=list(value) if value is not None else [.5,.5,.5,1];border(104,y+5,22,23,tuple(color));text(106,y+30,'RGB',9,col=ink)
   for channel,label in enumerate('RGB'):
    yy=y+channel*14;r(141,yy,147,14,(.2,.19,.19,1));text(130,yy,label,10,col=ink);text(145,yy,op.buffer if op.edit==(key,channel) else format(color[channel],'.3f') if value is not None else '—',10,col=(.94,.94,.94,1))
    for i in range(54):
     col=color.copy();col[channel]=i/53;r(183+i*1.94,yy+1,2,12,tuple(col))
    xx=183+max(0,min(1,color[channel]))*103;polygon([(xx*s,h-(yy+9)*s),((xx-3)*s,h-(yy+13)*s),((xx+3)*s,h-(yy+13)*s)],COLORS['ink'])
   if not enabled:text(105,y+43,'connected' if shader.socket(node,key) else 'unavailable',8,col=ink)
  border(300,y+3,12,13,(.73,.73,.73,1));polygon([((306+math.cos(i*math.pi/8)*4)*s,h-(y+9+math.sin(i*math.pi/8)*4)*s) for i in range(16)],(.40,.40,.40,1));r(303,y+8,6,2,(.82,.82,.82,1));r(305,y+6,2,6,(.82,.82,.82,1))
 if op.error:text(5,dimensions(op)[1]-12,op.error[:59],9,(.5,.1,.1,1))
 import material_color_popup
 material_color_popup.draw(op,r,text,border,polygon,s,h)
class MaterialCanvas(bpy.types.Operator):
 bl_idname='openxsi.material_canvas';bl_label='Material Properties'
 material_pointer:bpy.props.StringProperty();node_pointer:bpy.props.StringProperty();object_name:bpy.props.StringProperty()
 def invoke(self,c,event):
  self.page=0;self.edit=None;self.buffer='';self.selected=False;self.drag=None;self.history=[];self.collapsed=False;self.overview=False;self.error='';self.color_key='diffuse';self.picker=None;self.window=c.window;self.area=c.area;ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def commit(self):
  if self.edit:
   try:
    key,channel=self.edit
    if self.overview and key=='name':
     mat,node=target(self)
     if not self.buffer.strip():raise ValueError('Name must not be empty')
     if mat.library:raise ValueError('Material is read-only')
     self.history.append(snapshot(self));mat.name=self.buffer
    else:apply(self,key,self.buffer if key=='name' else float(self.buffer),channel)
    self.edit=None
   except (ValueError,OverflowError) as e:self.error=str(e);return False
  return True
 def modal(self,c,event):
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  mat,node=target(self)
  if not node:ACTIVE.pop(c.window.as_pointer(),None);return {'CANCELLED'}
  s=scale(c,self);x=event.mouse_region_x/s;y=(c.region.height-event.mouse_region_y)/s;self.area.tag_redraw()
  import material_color_popup
  try:
   if material_color_popup.event(self,c,event,x,y):return {'RUNNING_MODAL'}
  except (ValueError,RuntimeError) as e:
   self.error=str(e);material_color_popup.close(self);return {'RUNNING_MODAL'}
  if event.type=='ESC' and event.value=='PRESS':
   if self.drag:restore(self,self.drag[3]);self.history=self.history[:self.drag[4]]
   self.drag=None;self.edit=None;self.error='';return {'RUNNING_MODAL'}
  if event.ctrl and event.type=='Z' and event.value=='PRESS' and not self.edit:
   if self.history:restore(self,self.history.pop())
   return {'RUNNING_MODAL'}
  if self.edit and event.value=='PRESS':
   if event.type in {'RET','NUMPAD_ENTER','TAB'}:self.commit();return {'RUNNING_MODAL'}
   if event.ctrl and event.type=='A':self.selected=True
   elif event.type=='BACK_SPACE':self.buffer='' if self.selected else self.buffer[:-1];self.selected=False
   elif event.type=='DEL':self.buffer='';self.selected=False
   elif event.unicode:self.buffer=('' if self.selected else self.buffer)+event.unicode;self.selected=False
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}:return {'RUNNING_MODAL'}
  if self.drag:
   key,channel,row_y,before,count=self.drag
   if event.type=='MOUSEMOVE':
    v=max(0,min(1,(x-(183 if channel>=0 else 161))/(104 if channel>=0 else 125)))*(1 if channel>=0 else 100 if key=='shiny' else 2 if key=='index_of_refraction' else 1)
    try:apply(self,key,v,channel,False)
    except ValueError as e:self.error=str(e)
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':self.drag=None;return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if not self.commit():return {'RUNNING_MODAL'}
   hit=next(((kind,key,yy) for kind,key,yy,hh in rows(self) if kind!='group' and yy<=y<yy+hh),None)
   if not hit:return {'RUNNING_MODAL'}
   kind,key,yy=hit
   try:
    if kind=='toolbar':
     import ppg_icons
     for xx,name in ppg_icons.BUTTONS:
      if xx<=x<xx+16:action(self,name);break
    elif kind=='section' and x<300:self.collapsed=not self.collapsed
    elif kind=='tabs':self.page=2 if y>=63 else 0 if x<84 else 1;self.overview=False
    elif kind=='name' and x>=73:self.edit=('name',-1);self.buffer=mat.name if self.overview else node.name;self.selected=True
    elif not self.overview and kind in {'BOOL','FLOAT','COLOR'}:
     if not editable(mat,node,key):raise ValueError('Control is connected, read-only or unavailable')
     if x<28:keyframe(self,key)
     elif x>=298:
      before={w.as_pointer() for w in c.window_manager.windows};bpy.ops.screen.area_dupli('INVOKE_DEFAULT');w=next(w for w in c.window_manager.windows if w.as_pointer() not in before);a=w.screen.areas[0];a.type='NODE_EDITOR';a.spaces.active.tree_type='ShaderNodeTree';a.spaces.active.shader_type='OBJECT';a.spaces.active.pin=True;a.spaces.active.node_tree=mat.node_tree
     elif kind=='BOOL' and x>=270:apply(self,key,not shader.value(node,key))
     elif kind=='COLOR' and x>=141:
      ch=min(2,int((y-yy)/14))
      if x>=183:
       self.drag=(key,ch,yy,snapshot(self),len(self.history));self.history.append(snapshot(self));apply(self,key,max(0,min(1,(x-183)/104)),ch,False)
      else:self.edit=(key,ch);self.buffer=format(shader.value(node,key)[ch],'.6g');self.selected=True
     elif kind=='COLOR' and 104<=x<=128:
      self.color_key=key;material_color_popup.open_popup(self,104,yy+28)
     elif kind=='FLOAT' and x>=101:
      if x>=161:
       self.drag=(key,-1,yy,snapshot(self),len(self.history));self.history.append(snapshot(self));apply(self,key,max(0,min(1,(x-161)/125))*(100 if key=='shiny' else 2 if key=='index_of_refraction' else 1),remember=False)
      else:self.edit=(key,-1);self.buffer=format(shader.value(node,key),'.6g');self.selected=True
   except (ValueError,RuntimeError) as e:self.error=str(e)
   return {'RUNNING_MODAL'}
  return {'RUNNING_MODAL'}
class ColorPanel(bpy.types.Panel):
 bl_idname='OPENXSI_PT_material_color';bl_label='Color';bl_space_type='VIEW_3D';bl_region_type='WINDOW'
 def draw(self,c):
  op=ACTIVE.get(c.window.as_pointer())
  if not op:return
  mat,node=target(op);socket=shader.socket(node,op.color_key) if node else None
  if socket and editable(mat,node,op.color_key):self.layout.template_color_picker(socket,'default_value',value_slider=True);self.layout.prop(socket,'default_value',text='')
class Presets(bpy.types.Menu):
 bl_idname='OPENXSI_MT_material_presets';bl_label='Material Presets'
 def draw(self,c):
  self.layout.operator('openxsi.material_preset',text='Save Preset…').save=True;self.layout.operator('openxsi.material_preset',text='Load Preset…').save=False
class Preset(bpy.types.Operator):
 bl_idname='openxsi.material_preset';bl_label='Material Preset'
 save:bpy.props.BoolProperty();filepath:bpy.props.StringProperty(subtype='FILE_PATH');filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
 def invoke(self,c,event):self.owner=c.window.as_pointer();self.filepath='Phong.json';c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
 def execute(self,c):
  op=ACTIVE.get(self.owner)
  if not op:return {'CANCELLED'}
  before=snapshot(op)
  try:
   if self.save:Path(self.filepath).write_text(json.dumps(dict(format='OpenXSI material 1',values=before[2]),indent=2))
   else:
    data=json.loads(Path(self.filepath).read_text());assert data['format']=='OpenXSI material 1'
    for key,value in data['values'].items():apply(op,key,value,remember=False)
    op.history.append(before)
  except (OSError,ValueError,KeyError,TypeError,OverflowError,AssertionError) as e:
   if not self.save:restore(op,before)
   self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
def open_editor(c,obj,mat,node):
 from sphere_window import native_windows
 before={w.as_pointer() for w in c.window_manager.windows};native_before=native_windows();bpy.ops.screen.area_dupli('INVOKE_DEFAULT');w=next(w for w in c.window_manager.windows if w.as_pointer() not in before);screen=w.screen
 for k in list(screen.keys()):
  if k.startswith('openxsi_'):del screen[k]
 screen['openxsi_material_window']=True;area=screen.areas[0];area.type='VIEW_3D';sp=area.spaces.active;sp.show_region_ui=False;sp.show_region_toolbar=False;sp.show_region_header=False;sp.show_region_hud=False;sp.show_gizmo=False;sp.overlay.show_overlays=False
 with c.temp_override(window=w,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.material_canvas('INVOKE_DEFAULT',object_name=obj.name if obj else '',material_pointer=str(mat.as_pointer()),node_pointer=str(node.as_pointer()))
 op=ACTIVE[w.as_pointer()];handles=native_windows()-native_before
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,(obj.name if obj else 'Material')+' : '+mat.name+' : '+node.name);user.SetWindowPos(hwnd,None,rc.left,rc.top,334,dimensions(op)[1]+40,0x0004|0x0010);quit_guard.watch_editor(hwnd);op.native_handle=hwnd
 __import__('inspector_windows').opened(c,w,'openxsi_material_window');return w
def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr in list(ACTIVE):
  if ptr not in live:
   ACTIVE.pop(ptr,None)
   import material_color_popup
   material_color_popup.cleanup(ptr)
   continue
  op=ACTIVE[ptr];mat,node=target(op);obj=bpy.context.scene.objects.get(op.object_name)
  if mat and node and getattr(op,'native_handle',None):
   import window_chrome
   ct,wt,user,dwm,callback=window_chrome._api();user.SetWindowTextW(op.native_handle,(obj.name if obj else 'Material')+' : '+mat.name+' : '+node.name)
 return .5
CLASSES=[MaterialCanvas,ColorPanel,Presets,Preset]
def register():
 global HANDLE
 for cls in CLASSES:bpy.utils.register_class(cls)
 if not bpy.app.background:HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(cleanup,first_interval=.5,persistent=True)
def unregister():
 global HANDLE
 import material_color_popup
 for ptr in list(material_color_popup.TIMERS):material_color_popup.cleanup(ptr)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 ACTIVE.clear()
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
