"""Compact Softimage text/converter inspector shared by all three Text routes."""
import bpy,blf,math,sys
from pathlib import Path
import text_geometry as tg
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None;WIDTH=326

def obj(op):return bpy.data.objects.get(op.object_name)
def height(op):return 1090 if obj(op) and obj(op)['openxsi_text_style']!='CURVE' else 665
def scale(c):return max(.5,min(1.,c.region.width/WIDTH))
def redraw():
 for w in bpy.context.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()

def rows(op):
 mesh=obj(op)['openxsi_text_style']!='CURVE';solid=obj(op)['openxsi_text_style']=='SOLID';r=[]
 def add(kind,key,label,y,x=12,w=300):r.append((kind,key,label,y,x,w))
 add('toolbar','','',0);add('tabs','','',27)
 y=80
 if mesh:
  add('section','','Curve To Mesh Converter',69);add('subtabs','','',89)
  if op.tab=='General':
   add('group','','Inputs',113,12,125);add('group',"mode","Inputs' construction mode",113,145,165);add('button','hide','Hide/Unhide',132,15,90);add('button','delete','Delete',154,15,66);add('check','update_transforms','Update with input transforms',178)
   add('readonly','','Secondary Shape (Result)',132,145,165)
   add('group','','Stats',227);add('stats','','',247);add('group','','Step',273)
   add('number','contour','Contour',294);add('number','holes','Holes',316)
   add('group','','Options',342);add('check','create_holes','Create Holes',364);add('check','filter','Filter Colinear/Spike Points',386)
   add('number','min_angle','Min Angle Colinear',408);add('disabled','','Max Angle Spike       5',430);add('disabled','','Curves can intersect',452);add('number','offset','Offset',474)
  elif op.tab=='Tessellation':
   add('group','','Stats',116);add('stats','','',138);add('group','','Method',169);add('enum','tessellation','Method',192)
   for yy,label in [(234,'Delaunay Options'),(357,'Medial Axis Options')]:add('group','',label,yy)
   for yy,label in [(258,'Minimum Angle'),(280,'Maximum Area (x0.01)'),(302,'Added Vertices Limit'),(380,'Loops / Adaptive'),(402,'Edge Tessellation'),(424,'Emboss Height / Type')]:add('disabled','',label,yy)
  elif op.tab=='Extrude':
   add('group','','Extrusion',119);add('number','length','Length',144);add('check','backward','Backward',168);add('number','subdivisions','Subdivisions',194)
   add('group','','Parts',226)
   for yy,key,label in [(249,'front','Front'),(273,'back','Back'),(297,'tube','Tube')]:add('check',key,label,yy)
   if not solid:add('static','','Length 0 creates a planar result.',344)
  else:
   add('group','','Bevel',118);add('number','bevel','Width',141);add('number','bevel_steps','Sampling Step',165)
   add('static','','Round profile (both ends)',194);add('group','','Sides / Options',229)
   for yy,label in [(254,'Independent Front / Back Bevel'),(278,'Interior / Hole Proportions'),(302,'Height Scaling'),(342,'Corner Mitering'),(366,'Create Hard Edges'),(390,'Editable Profile Curve')]:add('disabled','',label,yy)
  add('group','','Create Polygon Clusters',501);add('button','islands','Per Island/Character',521,12,150);add('button','depth','Per Section Along Depth',521,166,148)
  add('button','explode','Explode Mesh',547,12,110);add('disabled','','Add Curve',547,137,100)
  y=576
 add('section','','Text To Curve Converter',y);add('group','','Text vs Font Size',y+24);add('enum','method','Method',y+46);add('number','ratio','Ratio',y+69);add('number','fit_size','Fit Size',y+92)
 add('group','','Spacing',y+119);add('number','character','Character',y+141);add('number','line','Line',y+164)
 add('disabled','','Create Partition Clusters / Explode Curves',y+188)
 y+=217;add('section','','Text',y);add('button','file','File',y+22,12,65);add('button','edit','Edit',y+22,80,65)
 add('enum','font','',y+46,12,165);add('number','font_size','',y+46,181,55);add('button','bold','B',y+46,241,30);add('button','italic','I',y+46,274,30)
 for x,key,label in [(12,'LEFT','L'),(38,'CENTER','C'),(64,'RIGHT','R'),(94,'auto','Auto'),(153,'apply','Apply')]:add('button',key,label,y+70,x,25 if x<90 else 55)
 add('body','','',y+96,12,300);add('group','','Lines',y+228);add('check','single','Single Line',y+250);add('number','width','Width (in points)',y+274)
 return r

def limits(key):
 return {'contour':(1,64,1),'holes':(1,64,1),'subdivisions':(1,32,1),'bevel_steps':(0,16,1),'fit_size':(.01,1000,.03),'font_size':(1,1000,1),'ratio':(1,1000,1),'length':(0,1000,.03),'bevel':(0,100,.005),'offset':(-100,100,.01),'min_angle':(0,180,1),'width':(1,10000,1)}.get(key,(-10,100,.01))

def set_value(op,key,value,remember=True):
 target=obj(op);p=tg.params(target)
 if not tg.editable(target):op.error='Output has authored edits or is frozen; retained geometry is preserved.';redraw();return
 if key in p and isinstance(p[key],(int,float)) and not isinstance(p[key],bool):
  low,high,_=limits(key);value=max(low,min(high,float(value)));value=int(round(value)) if key in {'contour','holes','subdivisions','bevel_steps'} else value
 if p.get(key)==value:return
 if remember:op.history.append(p);op.future.clear()
 p[key]=value
 try:tg.rebuild(target,p);op.error=''
 except (ValueError,RuntimeError) as e:op.error=str(e)
 redraw()


def queue_drag(op,drag,value):
 # Keep only the newest pointer value. Rebuilding once for every queued mouse
 # event made longer text feel locked while the UI drained the event backlog.
 drag['pending']=value
 if drag.get('scheduled'):return
 drag['scheduled']=True
 def update():
  if op.drag is drag:
   drag['scheduled']=False;value=drag.pop('pending',None)
   if value is not None:set_value(op,drag['key'],value,False)
  return None
 bpy.app.timers.register(update,first_interval=.05)


# Text geometry uses the same font, size and BLF widths for drawing and picking.
BODY_SIZE=11;BODY_LINE=13;BODY_ROWS=9

def body_width(value,s=1.):
 import xsi_layout as ui
 blf.size(ui.FONT,BODY_SIZE*s)
 return blf.dimensions(ui.FONT,value)[0]/s

def body_lines(op):
 result=[];start=0
 for value in op.draft.split('\n'):
  result.append((start,value));start+=len(value)+1
 return result

def selection_range(op):return tuple(sorted((op.anchor,op.cursor)))

def body_position(op,index):
 before=op.draft[:index];return before.count('\n'),before.rsplit('\n',1)[-1]

def body_reveal(op,s=1.):
 line,prefix=body_position(op,op.cursor);cx=body_width(prefix,s)
 op.body_top=max(0,min(op.body_top,line))
 if line>=op.body_top+BODY_ROWS:op.body_top=line-BODY_ROWS+1
 if cx<op.body_left:op.body_left=cx
 if cx>op.body_left+290:op.body_left=cx-290
 op.body_left=max(0,op.body_left)

def body_pick(op,x,y,row,s=1.):
 _,_,_,yy,xx,ww=row;lines=body_lines(op)
 line=max(0,min(len(lines)-1,op.body_top+int((y-yy-3)//BODY_LINE)))
 start,value=lines[line];px=max(0,x-xx-3+op.body_left)
 # Prefix widths also account for proportional glyph spacing and kerning.
 widths=[body_width(value[:i],s) for i in range(len(value)+1)]
 return start+min(range(len(widths)),key=lambda i:abs(widths[i]-px))

def body_select_all(op):op.field='body';op.anchor=0;op.cursor=len(op.draft)

def body_replace(op,value):
 lo,hi=selection_range(op);op.draft=op.draft[:lo]+value+op.draft[hi:];op.cursor=lo+len(value);op.anchor=op.cursor

def body_key(op,c,e,s=1.):
 changed=False;lo,hi=selection_range(op)
 if e.ctrl and e.type=='A':body_select_all(op)
 elif e.ctrl and e.type in {'C','X'}:
  if hi>lo:
   c.window_manager.clipboard=op.draft[lo:hi]
   if e.type=='X':body_replace(op,'');changed=True
 elif e.ctrl and e.type=='V':body_replace(op,c.window_manager.clipboard);changed=True
 elif e.type in {'LEFT_ARROW','RIGHT_ARROW','HOME','END','UP_ARROW','DOWN_ARROW'}:
  line,prefix=body_position(op,op.cursor);lines=body_lines(op);target=op.cursor
  if e.type=='LEFT_ARROW':target=lo if hi>lo and not e.shift else max(0,op.cursor-1)
  elif e.type=='RIGHT_ARROW':target=hi if hi>lo and not e.shift else min(len(op.draft),op.cursor+1)
  elif e.type=='HOME':target=0 if e.ctrl else lines[line][0]
  elif e.type=='END':target=len(op.draft) if e.ctrl else lines[line][0]+len(lines[line][1])
  else:
   target_line=max(0,min(len(lines)-1,line+(-1 if e.type=='UP_ARROW' else 1)));start,value=lines[target_line];px=body_width(prefix,s)
   target=start+min(range(len(value)+1),key=lambda i:abs(body_width(value[:i],s)-px))
  op.cursor=target
  if not e.shift:op.anchor=target
 elif e.type in {'BACK_SPACE','DEL'}:
  if hi==lo:
   if e.type=='BACK_SPACE':op.anchor=max(0,op.cursor-1)
   else:op.anchor=min(len(op.draft),op.cursor+1)
  body_replace(op,'');changed=True
 else:
  insert='\n' if e.type in {'RET','NUMPAD_ENTER'} else e.unicode if not e.ctrl and not e.alt else ''
  if insert:body_replace(op,insert);changed=True
 body_reveal(op,s)
 return changed

def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_text_window') or not obj(op) or c.region.type!='WINDOW':return
 import xsi_layout as ui,ppg_icons
 s=scale(c);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes();p=tg.params(obj(op));frozen=not tg.editable(obj(op))
 def r(x,y,w,hh,col):y-=op.scroll;rect(x*s,h-(y+hh)*s,(x+w)*s,h-y*s,col)
 def text(x,y,label,size=10,col=None,bold=False):
  font=ui.FONT_BOLD if bold else ui.FONT;blf.size(font,size*s);blf.color(font,*(col or COLORS['ink']));blf.position(font,x*s,h-(y-op.scroll+size)*s,0);blf.draw(font,str(label))
 def border(x,y,w,hh,col):r(x,y,w,hh,COLORS['line']);r(x+1,y+1,w-2,hh-2,col)
 r(0,op.scroll,c.region.width/s,c.region.height/s,COLORS['background'])
 for kind,key,label,y,x,w in rows(op):
  if kind=='toolbar':ppg_icons.draw(r,polygon,s,h,border,COLORS);continue
  if kind=='tabs':
   for xx,t in ([(5,'Curve To Mesh Converter'),(170,'Text To Curve Converter'),(5,'Text')] if obj(op)['openxsi_text_style']!='CURVE' else [(5,'Text To Curve Converter'),(5,'Text')]):text(xx,28 if t!='Text' else 46,t,10,bold=True)
  elif kind=='section':r(5,y,316,17,COLORS['light']);text(7,y+1,'v '+label,10,bold=True);text(307,y+1,'?',11)
  elif kind=='subtabs':
   for xx,t in [(7,'General'),(64,'Tessellation'),(146,'Extrude'),(204,'Bevel')]:
    if t==op.tab:r(xx-2,y,76 if t=='Tessellation' else 54,17,COLORS['light'])
    text(xx,y+1,t,10,bold=True)
  elif kind=='group':
   next_y=min([rr[3] for rr in rows(op) if rr[0] in {'group','section'} and rr[3]>y] or [height(op)-3])
   bottom=174 if key=='mode' else next_y-9;gx=x-3;gw=w+6
   r(gx,y+7,gw,1,COLORS['line']);r(gx,y+7,1,max(0,bottom-y-7),COLORS['line']);r(gx+gw-1,y+7,1,max(0,bottom-y-7),COLORS['line']);r(gx,bottom,gw,1,COLORS['line']);r(x+2,y,min(w-4,len(label)*5.1+7),15,COLORS['background']);text(x+3,y,label,10,bold=True)
  elif kind=='readonly':border(x,y,w,18,COLORS['slider']);text(x+4,y+2,label,9,(.42,.42,.42,1))
  elif kind=='stats':
   d=obj(op).data;text(15,y,'Points ... '+str(len(d.vertices))+'        Polygons ... '+str(len(d.polygons)),10)
  elif kind in {'static','disabled'}:text(x,y+2,label,9,(.42,.42,.42,1) if kind=='disabled' or frozen else None)
  elif kind=='button':
   selected=(key in {'bold','italic','auto'} and p.get(key)) or key==p['align'];border(x,y,w,20,COLORS['light'] if selected else COLORS['slider']);text(x+5,y+3,label,10,bold=key in {'bold','italic'})
  elif kind=='check':
   bx=121 if key=='update_transforms' else 295;tx=x+3 if key=='update_transforms' else x+24
   border(bx,y+4,11,11,COLORS['light'])
   if key=='update_transforms':text(tx,y,'Update with input',9);text(tx,y+12,'transforms',9)
   else:text(tx,y+2,label,10)
   if p[key]:r(bx+3,y+7,5,5,(.25,.25,.25,1))
  elif kind=='number':
   special=key=='font_size';disabled=frozen or key=='ratio' and p['method']=='FIT' or key=='fit_size' and p['method']=='RATIO' or key=='width' and p['single'] or obj(op)['openxsi_text_style']=='CURVE' and key in {'length','subdivisions','bevel','bevel_steps'}
   if not special:
    path='["openxsi_text_params"]["'+key+'"]';curves=__import__('sphere_window').curves(obj(op));curve=next((f for f in curves if f.data_path==path),None)
    color=(1.,.8,.15,1) if curve and any(abs(k.co.x-c.scene.frame_current)<.001 for k in curve.keyframe_points) else (.7,.45,.65,1) if curve else (.58,.72,.53,1)
    border(x+1,y+6,8,8,color if not disabled else COLORS['slider']);text(x+22,y+2,label,10,(.43,.43,.43,1) if disabled else None)
   xx=x if special else 132;ww=w if special else 175;border(xx,y,ww,18,COLORS['slider']);r(xx+1,y+1,min(ww-2,57),16,COLORS['entry'])
   value=op.buffer if op.field==key else format(p[key],'.5g');text(xx+4,y+2,value,10,(.45,.45,.45,1) if disabled else None)
   if not special:r(xx+61,y+1,1,16,COLORS['line'])
  elif kind=='enum':
   xx=x if key=='font' else 132;ww=w if key=='font' else 175;border(xx,y,ww,18,(.30,.30,.30,1));v=p[key];v={'FIT':'Fit : Text Height Defined in Softimage','RATIO':'Ratio : Points per Softimage Unit','NGON':'Minimum Polygon Count','TRIANGLES':'Triangles'}.get(v,v);text(xx+5,y+2,v[:30],9,(.9,.9,.9,1));text(xx+ww-11,y+2,'v',10,(.9,.9,.9,1))
  elif kind=='body':
   border(x,y,w,123,(1,1,1,1))
   import gpu
   previous=gpu.state.scissor_get();gpu.state.scissor_test_set(True)
   gpu.state.scissor_set(c.region.x+int((x+1)*s),c.region.y+int(h-(y-op.scroll+122)*s),int((w-2)*s),int(121*s))
   try:
    lo,hi=selection_range(op);lines=body_lines(op)
    for i,(start,line) in enumerate(lines):
     if not op.body_top<=i<op.body_top+BODY_ROWS:continue
     yy=y+3+(i-op.body_top)*BODY_LINE;left=x+3-op.body_left
     if op.field=='body' and hi>lo and hi>start and lo<=start+len(line):
      aa=max(0,lo-start);bb=min(len(line),hi-start)
      sx=body_width(line[:aa],s);ex=body_width(line[:bb],s)
      if hi>start+len(line):ex+=4
      r(left+sx,yy,max(1,ex-sx),BODY_LINE,(.30,.52,.80,1))
     text(left,yy,line,BODY_SIZE,(.05,.05,.05,1))
    if op.field=='body':
     ln,prefix=body_position(op,op.cursor)
     r(x+3-op.body_left+body_width(prefix,s),y+3+(ln-op.body_top)*BODY_LINE,1,12,(.1,.1,.1,1))
   finally:gpu.state.scissor_set(*previous);gpu.state.scissor_test_set(False)

 if op.error:text(7,height(op)-14,op.error[:58],9,(.5,.1,.1,1))

class Key(bpy.types.Operator):
 bl_idname='openxsi.text_key';bl_label='Text Parameter Key';bl_options={'UNDO'}
 object_name:bpy.props.StringProperty();key:bpy.props.StringProperty();remove:bpy.props.BoolProperty(default=False)
 def execute(self,c):
  o=bpy.data.objects.get(self.object_name)
  if not o or not tg.editable(o) or self.key not in tg.DEFAULT or not isinstance(tg.DEFAULT[self.key],(int,float)):return {'CANCELLED'}
  path='["openxsi_text_params"]["'+self.key+'"]'
  try:o.keyframe_delete(data_path=path) if self.remove else o.keyframe_insert(data_path=path,group='Text Converter')
  except (RuntimeError,TypeError):return {'CANCELLED'}
  redraw();return {'FINISHED'}

class File(bpy.types.Operator):
 bl_idname='openxsi.text_file';bl_label='Text File'
 filepath:bpy.props.StringProperty(subtype='FILE_PATH');action:bpy.props.StringProperty();owner:bpy.props.StringProperty()
 def invoke(self,c,e):
  self.owner=str(c.window.as_pointer());c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
 def execute(self,c):
  op=ACTIVE.get(int(self.owner))
  if not op:return {'CANCELLED'}
  try:
   if self.action=='SAVE':Path(self.filepath).write_text(op.draft,encoding='utf-8')
   elif self.action=='FONT':set_value(op,'font',self.filepath)
   else:op.draft=Path(self.filepath).read_text(encoding='utf-8-sig');op.cursor=len(op.draft);op.anchor=op.cursor;body_reveal(op);set_value(op,'body',op.draft)
  except (OSError,ValueError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class Choice(bpy.types.Operator):
 bl_idname='openxsi.text_choice';bl_label='Text Setting'
 key:bpy.props.StringProperty();value:bpy.props.StringProperty()
 def execute(self,c):
  op=ACTIVE.get(c.window.as_pointer())
  if not op:return {'CANCELLED'}
  if self.key=='edit':
   lo,hi=selection_range(op)
   if self.value in {'COPY','CUT'}:
    if hi>lo:
     c.window_manager.clipboard=op.draft[lo:hi]
     if self.value=='CUT':body_replace(op,'');set_value(op,'body',op.draft) if tg.params(obj(op))['auto'] else None
   elif self.value=='PASTE':body_replace(op,c.window_manager.clipboard);set_value(op,'body',op.draft) if tg.params(obj(op))['auto'] else None
   else:body_select_all(op)
   body_reveal(op,scale(c))
  else:set_value(op,self.key,self.value)
  redraw();return {'FINISHED'}

class Font(bpy.types.Operator):
 bl_idname='openxsi.text_font';bl_label='Installed Windows Fonts';bl_property='font'
 def items(self,c):return __import__('windows_fonts').ENUM
 font:bpy.props.EnumProperty(items=items)
 def invoke(self,c,e):
  __import__('windows_fonts').installed(refresh=True);c.window_manager.invoke_search_popup(self);return {'RUNNING_MODAL'}
 def execute(self,c):
  op=ACTIVE.get(c.window.as_pointer())
  if not op:return {'CANCELLED'}
  set_value(op,'font',self.font);return {'FINISHED'}


class Canvas(bpy.types.Operator):
 bl_idname='openxsi.text_canvas';bl_label='Text Properties'
 object_name:bpy.props.StringProperty()
 def invoke(self,c,e):
  self.tab='General';self.scroll=0.;self.field=None;self.buffer='';self.drag=None;self.history=[];self.future=[];self.error='';self.draft=tg.params(obj(self))['body'];self.cursor=len(self.draft);self.anchor=self.cursor;self.body_drag=False;self.body_top=0;self.body_left=0.
  ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def commit(self):
  if self.field and self.field!='body':
   try:set_value(self,self.field,float(self.buffer))
   except ValueError:pass
  self.field=None;redraw();return True
 def modal(self,c,e):
  if ACTIVE.get(c.window.as_pointer()) is not self:return {'CANCELLED'}
  if not c.screen.get('openxsi_text_window') or not obj(self):return {'CANCELLED'}
  x=e.mouse_region_x/scale(c);y=(c.region.height-e.mouse_region_y)/scale(c)+self.scroll;p=tg.params(obj(self))
  if self.drag:
   drag=self.drag
   if e.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
    if not drag['moved'] and abs(x-drag['x'])>=3:
     drag['moved']=True;self.history.append(drag['params']);self.future.clear()
    if drag['moved']:queue_drag(self,drag,drag['value']+(x-drag['x'])*limits(drag['key'])[2])
   elif e.type=='ESC' and e.value=='PRESS':
    if drag['moved']:
     tg.rebuild(obj(self),drag['params']);self.history.pop();self.future[:]=drag['future']
    self.drag=None;redraw()
   elif e.type=='LEFTMOUSE' and e.value=='RELEASE':
    if drag['moved']:set_value(self,drag['key'],drag['value']+(x-drag['x'])*limits(drag['key'])[2],False)
    if not drag['moved']:self.field=drag['key'];self.buffer=''
    self.drag=None;redraw()
   return {'RUNNING_MODAL'}
  if e.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:self.scroll=max(0,min(max(0,height(self)-c.region.height/scale(c)),self.scroll+(45 if e.type=='WHEELDOWNMOUSE' else -45)));redraw();return {'RUNNING_MODAL'}
  if e.type=='RIGHTMOUSE' and e.value=='PRESS' and x<28:
   self.commit()
   for kind,key,label,yy,xx,ww in rows(self):
    if kind=='number' and yy<=y<=yy+20:
     def menu(menu,c):
      for remove,label in [(False,'Set Animation Key'),(True,'Remove Animation Key')]:
       item=menu.layout.operator('openxsi.text_key',text=label);item.object_name=obj(self).name;item.key=key;item.remove=remove
     c.window_manager.popup_menu(menu,title='Animation');return {'RUNNING_MODAL'}
  if e.ctrl and e.value=='PRESS' and e.type in {'Z','Y'}:
   self.commit();undo=e.type=='Z' and not e.shift;src=self.history if undo else self.future;dst=self.future if undo else self.history
   if src:
    dst.append(p);value=src.pop()
    try:tg.rebuild(obj(self),value);self.draft=value['body'];self.cursor=len(self.draft);self.anchor=self.cursor;body_reveal(self,scale(c))
    except ValueError as err:self.error=str(err)
   redraw();return {'RUNNING_MODAL'}
  if self.body_drag:
   if e.type=='MOUSEMOVE':
    row=next(rr for rr in rows(self) if rr[0]=='body');self.cursor=body_pick(self,x,y,row,scale(c));body_reveal(self,scale(c));redraw()
   if e.type=='LEFTMOUSE' and e.value=='RELEASE':self.body_drag=False
   return {'RUNNING_MODAL'}
  if self.field and e.value=='PRESS' and e.type not in {'LEFTMOUSE','RIGHTMOUSE','MIDDLEMOUSE','MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
   if self.field=='body':
    if body_key(self,c,e,scale(c)) and p['auto']:set_value(self,'body',self.draft)
    if e.type=='ESC':self.field=None
    redraw();return {'RUNNING_MODAL'}
   if e.type in {'RET','NUMPAD_ENTER','TAB'}:self.commit();return {'RUNNING_MODAL'}
   if e.type=='ESC':self.field=None;return {'RUNNING_MODAL'}
   if e.type=='BACK_SPACE':self.buffer=self.buffer[:-1]
   elif e.unicode in '0123456789.eE+-' and e.unicode:self.buffer+=e.unicode
   redraw();return {'RUNNING_MODAL'}
  if e.type=='LEFTMOUSE' and e.value=='PRESS':
   self.commit()
   if 89<=y<=108 and obj(self)['openxsi_text_style']!='CURVE':self.tab='General' if x<64 else 'Tessellation' if x<145 else 'Extrude' if x<204 else 'Bevel';redraw();return {'RUNNING_MODAL'}
   for kind,key,label,yy,xx,ww in rows(self):
    hh=123 if kind=='body' else 20
    if not (yy<=y<=yy+hh and xx<=x<=xx+ww):continue
    if kind=='body':
     self.field='body';self.cursor=body_pick(self,x,y,(kind,key,label,yy,xx,ww),scale(c))
     if not e.shift:self.anchor=self.cursor
     self.body_drag=True;body_reveal(self,scale(c))
    elif kind=='number':
     if key=='ratio' and p['method']=='FIT' or key=='fit_size' and p['method']=='RATIO' or key=='width' and p['single'] or obj(self)['openxsi_text_style']=='CURVE' and key in {'length','subdivisions','bevel','bevel_steps'}:break
     if x<28:
      bpy.ops.openxsi.text_key(object_name=obj(self).name,key=key)
     elif x>=132 or key=='font_size':
      if not tg.editable(obj(self)):self.error='Output has authored edits or is frozen; retained geometry is preserved.'
      else:self.drag=dict(key=key,value=p[key],x=x,params=p,moved=False,future=list(self.future))
    elif kind=='check':set_value(self,key,not p[key])
    elif kind=='enum':
     if key=='font':bpy.ops.openxsi.text_font('INVOKE_DEFAULT');return {'RUNNING_MODAL'}
     values=['FIT','RATIO'] if key=='method' else ['NGON','TRIANGLES'] if key=='tessellation' else []
     def menu(menu,c):
      for v in values:
       item=menu.layout.operator('openxsi.text_choice',text={'FIT':'Fit : Text Height Defined in Softimage Units','RATIO':'Ratio : Points per Softimage Unit','NGON':'Minimum Polygon Count'}.get(v,v));item.key=key;item.value=v
     c.window_manager.popup_menu(menu,title='Font' if key=='font' else 'Method')
    elif kind=='button':
     try:
      if key in {'bold','italic','auto'}:set_value(self,key,not p[key])
      elif key in {'LEFT','CENTER','RIGHT'}:set_value(self,'align',key)
      elif key=='apply':set_value(self,'body',self.draft)
      elif key=='hide':src=tg.source(obj(self));src.hide_set(not src.hide_get())
      elif key=='delete':src=tg.source(obj(self));obj(self)['openxsi_text_frozen']=True;bpy.data.objects.remove(src,do_unlink=True);self.error='Text input deleted; output frozen.'
      elif key in {'islands','depth'}:tg.polygon_clusters(obj(self),key=='depth');self.error='Polygon island clusters created; output frozen.'
      elif key=='explode':tg.explode(c,obj(self));self.error='Text islands separated; outputs frozen.'
      elif key=='file':
       def menu(menu,c):
        for action,label in [('OPEN','Open Text...'),('SAVE','Save Text...'),('FONT','Load Font...')]:menu.layout.operator('openxsi.text_file',text=label).action=action
       c.window_manager.popup_menu(menu,title='Text')
      elif key=='edit':
       def menu(menu,c):
        for value,label in [('ALL','Select All'),('COPY','Copy'),('CUT','Cut'),('PASTE','Paste')]:
         item=menu.layout.operator('openxsi.text_choice',text=label);item.key='edit';item.value=value
       c.window_manager.popup_menu(menu,title='Edit Text')
     except (ValueError,RuntimeError,AttributeError) as err:self.error=str(err)
    redraw();break
  if e.type=='ESC' and e.value=='PRESS':self.commit();bpy.ops.wm.window_close();return {'FINISHED'}
  return {'RUNNING_MODAL'}

def open_editor(c,target):
 from sphere_window import native_windows
 w=__import__('inspector_windows').reuse(c);native_before=native_windows()
 if w is None:
  before={window.as_pointer() for window in c.window_manager.windows};bpy.ops.screen.area_dupli('INVOKE_DEFAULT');w=next(window for window in c.window_manager.windows if window.as_pointer() not in before)
 for key in list(w.screen.keys()):
  if key.startswith('openxsi_') and key not in {'openxsi_follow_settings','openxsi_settings_hwnd'}:del w.screen[key]
 w.screen['openxsi_text_window']=True;a=w.screen.areas[0];a.type='VIEW_3D';s=a.spaces.active;s.show_region_ui=False;s.show_region_toolbar=False;s.show_region_header=False;s.show_gizmo=False;s.overlay.show_overlays=False
 with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.openxsi.text_canvas('INVOKE_DEFAULT',object_name=target.name)
 handles=native_windows()-native_before
 if w.screen.get('openxsi_settings_hwnd'):handles={w.screen['openxsi_settings_hwnd']}
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,'Scene_Root : '+target.name+' : Text');user.SetWindowPos(hwnd,None,rc.left,rc.top,334,min(height(ACTIVE[w.as_pointer()])+40,user.GetSystemMetrics(1)-65),0x0004);quit_guard.watch_editor(hwnd)
 __import__('inspector_windows').opened(c,w,'openxsi_text_window');return w

def register():
 global HANDLE
 for cls in [Key,File,Choice,Font,Canvas]:bpy.utils.register_class(cls)
 if not bpy.app.background:HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
def unregister():
 global HANDLE
 if HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 ACTIVE.clear()
 for cls in [Canvas,Font,Choice,File,Key]:bpy.utils.unregister_class(cls)
