"""Shared compact primitive inspector using the reviewed Sphere palette and icons."""
import bpy,blf,json,math,sys
from pathlib import Path
import primitive_parameters as pp
import primitive_review as review
from ppg_canvas import COLORS
ACTIVE={};HANDLE=None
WIDTH=326

def title(kind):return kind.removeprefix('Shader ').removeprefix('Surface ').removeprefix('Implicit ')

def sections(op):
 if op.kind=='Light':return __import__('light_parameters').SHADER_TABS if op.tab.startswith('Shader ') else __import__('light_parameters').TABS
 return __import__('camera_parameters').TABS if op.kind=='Camera' else [op.kind] if op.kind in pp.IMPLICIT_KINDS|pp.OPERATOR_KINDS else [op.kind,'Geometry'] if op.kind in pp.CURVE_KINDS|pp.SURFACE_KINDS else [op.kind,'Polygon Mesh','Geometry']

def tab_width(op,label):
 if review.enabled(op):
  import xsi_layout
  blf.size(xsi_layout.FONT_BOLD,12);return blf.dimensions(xsi_layout.FONT_BOLD,title(label))[0]+14
 return len(title(label))*6+(22 if op.kind=='Light' else 12)

def rows(op):
 if review.enabled(op):return review.rows(op)
 if op.kind in __import__('axis_generators').KINDS:return __import__('axis_generators').rows(op)
 if op.kind=='Light':return __import__('light_parameters').rows(op)
 if op.kind=='Camera':return __import__('camera_parameters').rows(op)
 result=[('toolbar','',0,24),('tabs','',29,18),('name','',53,19)];y=83
 if op.kind=='Null':
  p=values(op);group=None
  for spec in pp.SCHEMAS['Null']:
   if not p['shadow_icon'] and spec['subgroup'] not in {'Primary Display','Shadow Display'}:continue
   if not p['shadow_icon'] and spec['name']=='shadow_usedisplaymode':continue
   if group!=spec['subgroup']:
    group=spec['subgroup'];result.append(('group',group,y,16));y+=22
   if spec['name']=='R':result.append(('swatch','color',y,18));y+=22
   result.append(('radio' if spec['name']=='shadow_colour_custom' else 'enum' if spec.get('choices') else 'bool' if isinstance(spec['value'],bool) else 'number',spec['name'],y,18));y+=22
  return result
 for section in sections(op):
  result.append(('section',section,y,18));y+=24
  if section in op.collapsed:continue
  if op.kind=='Geometry':result.append(('stats','',y,36));y+=44;continue
  if section=='Polygon Mesh':result.extend([('rule_label','',y,15),('rule','',y+20,18)]);y+=46;continue
  group=None
  for spec in pp.SCHEMAS[op.kind]:
   if (spec['group']==op.kind)!=(section==op.kind):continue
   if section=='Geometry' and op.kind not in pp.CURVE_KINDS and spec['group']!=group:
    group=spec['group'];result.append(('group',group,y,16));y+=22
   result.append(('method' if spec['name']=='method' else 'bool' if isinstance(spec['value'],bool) else 'number',spec['name'],y,18));y+=22
  y+=5
 return result

def dimensions(op):return WIDTH,max(190 if op.kind in pp.CURVE_KINDS else 235,max(y+hh for _,_,y,hh in rows(op))+12)
def scale(c,op):
 if review.enabled(op):return max(.5,min(1,c.region.width/WIDTH))
 w,h=dimensions(op);return max(.5,min(c.region.width/w,c.region.height/h))
def object_for(op):
 if review.enabled(op) and getattr(op,'object_uid',None):
  matches=[obj for obj in bpy.data.objects if obj.session_uid==op.object_uid]
  if len(matches)==1:op.object_name=matches[0].name;return matches[0]
  return None
 obj=bpy.data.objects.get(op.object_name)
 return __import__('model_operator_parameters').proxy(obj,op.operation_id) if getattr(op,'operation_id','') else obj
def values(op):return __import__('light_parameters').values(object_for(op)) if op.kind=='Light' else __import__('camera_parameters').values(object_for(op)) if op.kind=='Camera' else dict(object_for(op)['openxsi_primitive'])
def snapshot(op):obj=object_for(op);return (obj.name,values(op),obj.get('openxsi_primitive_rule','CATMULL_CLARK'))
def apply(op,key,value,remember=True):
 obj=object_for(op)
 if op.kind in __import__('axis_generators').KINDS and key!='name' and not enabled(op,key):raise ValueError('This construction parameter is read-only in the current mode')
 if not pp.editable(obj) and not (op.kind in __import__('axis_generators').KINDS and key in {'name','_hide_input'}):raise ValueError('Authored geometry, UV projections, shapes and weights are preserved')
 before=snapshot(op)
 if remember and review.enabled(op):review.preflight()
 if key=='name':
  if not str(value).strip():raise ValueError('Name must not be empty')
  obj.name=str(value);op.object_name=__import__('model_operator_parameters').owner_name(obj)
 else:
  p=values(op);spec=next(s for s in pp.SCHEMAS[op.kind] if s['name']==key)
  v=bool(value) if isinstance(spec['value'],bool) else int(round(float(value))) if isinstance(spec['value'],int) else float(value)
  if op.kind in __import__('axis_generators').KINDS and p[key]==v:return
  if op.kind=='Light':__import__('light_parameters').apply(obj,key,v)
  elif op.kind=='Camera':__import__('camera_parameters').apply(obj,key,v)
  else:p[key]=v;pp.rebuild(obj,p)
 if snapshot(op)==before:return
 if remember:
  if review.enabled(op):review.commit(op.kind+' '+key)
  else:op.history.append(before);op.future.clear();__import__('model_operator_parameters').checkpoint(op)
 resize(op)
 op.error=''
def restore(op,snap):
 obj=object_for(op)
 if op.kind=='Camera':__import__('camera_parameters').rebuild(obj,snap[1],restore_format=True)
 else:pp.rebuild(obj,snap[1])
 obj.name=snap[0];op.object_name=__import__('model_operator_parameters').owner_name(obj);obj['openxsi_primitive_rule']=snap[2]
 resize(op)

def resize(op):
 if getattr(op,'keep_window_size',False):return
 try:
  if __import__('window_geometry').get_saved('PrimitiveCanvas') is not None:return
 except Exception:pass
 if getattr(op,'kind','') not in ({'Null','Camera','Light'}|__import__('axis_generators').KINDS) or not getattr(op,'native_handle',None):return
 import window_chrome
 ct,wt,user,dwm,callback=window_chrome._api();rc=wt.RECT();user.GetWindowRect(op.native_handle,ct.byref(rc));height=dimensions(op)[1]+40
 if rc.right-rc.left!=334 or rc.bottom-rc.top!=height:user.SetWindowPos(op.native_handle,None,rc.left,rc.top,334,height,0x0004|0x0010)

def enabled(op,key):
 if op.kind in __import__('axis_generators').KINDS:return __import__('axis_generators').enabled(object_for(op),key)
 return __import__('light_parameters').enabled(object_for(op),key) if op.kind=='Light' else __import__('camera_parameters').enabled(object_for(op),key) if op.kind=='Camera' else not (op.kind=='Null' and key in 'RGB' and not values(op)['shadow_colour_custom'])

def field_start(op,key):
 spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key)
 return 146 if op.kind in __import__('axis_generators').KINDS and len(spec['label'])>11 or key=='freq' or op.kind in {'Camera','Light'} and len(spec['label'])>13 else 100
def undo(op):
 if review.enabled(op):
  if bpy.ops.ed.undo.poll():bpy.ops.ed.undo()
  return
 if op.history:
  before=snapshot(op);restore(op,op.history[-1]);op.history.pop();op.future.append(before);__import__('model_operator_parameters').checkpoint(op)

def redo(op):
 if review.enabled(op):
  if bpy.ops.ed.redo.poll():bpy.ops.ed.redo()
  return
 if op.future:
  before=snapshot(op);restore(op,op.future[-1]);op.future.pop();op.history.append(before);__import__('model_operator_parameters').checkpoint(op)
def key_parameter(op,key,remember=True):
 if review.enabled(op) and remember:review.preflight()
 if op.kind in ({'Camera','Light'}|__import__('axis_generators').KINDS) and not enabled(op,key):raise ValueError('This parameter is read-only in the current mode')
 spec=next(s for s in pp.SCHEMAS[op.kind] if s['name']==key)
 if spec.get('animatable') is False:raise ValueError('This display option is not animatable')
 obj=object_for(op);path='["openxsi_primitive"]["'+key+'"]';obj.keyframe_insert(data_path=path,group=op.kind)
 if op.kind=='Camera' and key in {'fov','projplanedist','projplanewidth','projplaneheight'}:__import__('camera_parameters').set_master(obj,'fov' if key=='fov' else 'distance')
 if isinstance(spec['value'],bool) or spec.get('choices'):
  if getattr(obj,'_openxsi_operation_proxy',False):path=obj.resolve_path(path)
  for curve in __import__('sphere_window').curves(obj):
   if curve.data_path==path:
    for point in curve.keyframe_points:point.interpolation='CONSTANT'
 if review.enabled(op):
  if remember:review.commit(op.kind+' key '+key)
 else:__import__('model_operator_parameters').checkpoint(op)

def action(op,name):
 obj=object_for(op)
 if name=='key' and op.kind=='Camera':__import__('camera_parameters').save_keys(obj);__import__('model_operator_parameters').checkpoint(op);return
 if name=='key':
  if review.enabled(op):review.preflight()
  for spec in pp.SCHEMAS[op.kind]:
   if spec.get('animatable',not isinstance(spec['value'],bool)) and (op.kind!='Light' or enabled(op,spec['name']) and spec['tab'].startswith('Shader ')==op.tab.startswith('Shader ')):key_parameter(op,spec['name'],remember=not review.enabled(op))
  if review.enabled(op):review.commit(op.kind+' key parameters')
 elif name in {'previous','next'}:
  curves=__import__('sphere_window').curves(obj);times=sorted({round(k.co.x) for f in curves for k in f.keyframe_points});frame=bpy.context.scene.frame_current
  choices=[t for t in times if t<frame] if name=='previous' else [t for t in times if t>frame]
  if choices:bpy.context.scene.frame_set(choices[-1] if name=='previous' else choices[0])
 elif name=='revert':undo(op)
 elif name=='presets':bpy.ops.wm.call_menu(name='OPENXSI_MT_primitive_presets')
 elif name in {'up','forward'}:op.root=True
 elif name=='back':op.root=False
 elif name=='help':__import__('openxsi_docs').open_help(op.kind or 'modeling-workflow',context=bpy.context)

def drag_value(op,drag,x):
 spec=next(p for p in pp.SCHEMAS[op.kind] if p['name']==drag['key']);lo=float(spec['suggested_min']);hi=float(spec['suggested_max']);speed=(hi-lo)/200
 return max(float(spec['min']),min(float(spec['max']),drag['snapshot'][1][drag['key']]+(x-drag['x'])*speed))

def queue_drag(op,drag,value):
 drag['pending']=value
 if drag.get('scheduled'):return
 drag['scheduled']=True
 def update():
  if op.drag is not drag or not object_for(op) or op.window not in list(bpy.context.window_manager.windows):return None
  drag['scheduled']=False;value=drag.pop('pending',None)
  if value is not None:
   with bpy.context.temp_override(window=op.window,area=op.area,region=next(r for r in op.area.regions if r.type=='WINDOW')):
    try:apply(op,drag['key'],value,False)
    except (ValueError,RuntimeError) as error:op.error=str(error)
   op.area.tag_redraw()
  return None
 bpy.app.timers.register(update,first_interval=.05)


def indicator(obj,key,frame):
 path='["openxsi_primitive"]["'+key+'"]'
 if getattr(obj,'_openxsi_operation_proxy',False):path=obj.resolve_path(path)
 channels=[f for f in __import__('sphere_window').curves(obj) if f.data_path==path]
 if any(abs(k.co.x-frame)<1e-4 for f in channels for k in f.keyframe_points):return (.76,.52,.48,1)
 return (.59,.73,.53,1)

def draw():
 c=bpy.context;op=ACTIVE.get(c.window.as_pointer())
 if not op or not c.screen.get('openxsi_primitive_window') or c.region.type!='WINDOW':return
 obj=object_for(op)
 if not obj:
  if review.enabled(op):
   import xsi_layout
   rect,rounded,polygon=xsi_layout.gpu_shapes();rect(0,0,c.region.width,c.region.height,COLORS['background']);blf.size(xsi_layout.FONT,12);blf.color(xsi_layout.FONT,0,0,0,1);blf.position(xsi_layout.FONT,12,c.region.height-28,0);blf.draw(xsi_layout.FONT,'Object removed; Redo to restore')
  return
 import xsi_layout as ui,ppg_icons
 s=scale(c,op);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes();p=values(op)
 kind='';key='';width=c.region.width/s
 def hx(x):return __import__('ppg_canvas').horizontal(review.mapped_kind(kind,key,op),x,width) if review.enabled(op) else x
 def r(x,y,w,hh,col):rect(hx(x)*s,h-(y+hh)*s,hx(x+w)*s,h-y*s,col)
 def text(x,y,t,size=11,col=None,bold=False):
  f=ui.FONT_BOLD if bold else ui.FONT;size=12 if review.enabled(op) and size==11 else size;blf.size(f,size*s);blf.color(f,*(col or COLORS['ink']));blf.position(f,hx(x)*s,h-(y+size)*s,0);blf.draw(f,str(t))
 def border(x,y,w,hh,col):
  rounded(hx(x)*s,h-(y+hh)*s,hx(x+w)*s,h-y*s,4*s,COLORS['line']);rounded(hx(x+1)*s,h-(y+hh-1)*s,hx(x+w-1)*s,h-(y+1)*s,3*s,col)
 r(0,0,c.region.width/s,c.region.height/s,COLORS['background'])
 for kind,key,y,hh in rows(op):
  if kind=='toolbar':ppg_icons.draw(r,lambda pts,col:polygon([(hx(xx/s)*s,yy) for xx,yy in pts],col),s,h,border,COLORS);continue
  if op.root:
   if kind=='name':text(5,83,'Scene_Root',bold=True);text(12,110,'Name: '+c.scene.name)
   continue
  if kind=='tabs':
   xx=4
   for label in sections(op):
    if op.tab==label:r(xx-1,y-1,tab_width(op,label)-6 if review.enabled(op) else len(title(label))*6+6,18,(.75,.75,.75,1))
    text(xx,y,title(label),bold=True);xx+=tab_width(op,label)
   r(4,y+18,316,1,COLORS['line'])
  elif kind=='name':
   text(4,y+2,'Name');border(45,y,275,19,(55/255,52/255,52/255,1));text(49,y+2,op.buffer if op.edit=='name' else obj.name,col=(.9,.9,.9,1))
  elif kind=='section':
   r(4,y-2,316,1,(.45,.45,.45,1));xx=7;yy=y+5
   points=[(xx-3,yy-2),(xx+3,yy-2),(xx,yy+3)] if key not in op.collapsed else [(xx-2,yy-3),(xx-2,yy+3),(xx+3,yy)]
   polygon([(a*s,h-b*s) for a,b in points],COLORS['ink']);text(13,y-1,title(key),bold=True);text(309,y-1,'?',col=(.28,.28,.28,1))
  elif kind=='stats':
   text(16,y,'Points: '+str(len(obj.data.vertices)));text(170,y,'Polygons: '+str(len(obj.data.polygons)))
  elif kind=='rule_label':text(14,y,'Subdivision Rule',bold=True)
  elif kind=='rule':
   if review.enabled(op):
    border(13,y,135,18,(.20,.19,.19,1));text(18,y+2,'Linear' if obj.get('openxsi_primitive_rule')=='LINEAR' else 'Catmull-Clark',11,(.9,.9,.9,1));text(134,y+1,'v',11,(.9,.9,.9,1));text(153,y+3,'Use Loop for Triangles',10);border(303,y+2,14,14,(.73,.73,.73,1));continue
   border(13,y,125,18,COLORS['background']);text(18,y+2,'Linear' if obj.get('openxsi_primitive_rule')=='LINEAR' else 'Catmull-Clark',10);text(125,y+2,'v',9);text(144,y+3,'Use Loop for Triangles',9,(.4,.4,.4,1));border(303,y+2,14,14,(.73,.73,.73,1))
  elif kind=='group':
   count=sum(1 for spec in pp.SCHEMAS[op.kind] if spec['group']==key);hh=22*count+(2 if review.enabled(op) else 12)
   if op.kind in {'Null','Camera','Light'}:
    after=next((yy for kk,k,yy,hh in rows(op) if kk=='group' and yy>y),None)
    hh=(after if after is not None else max(yy+height for kk,k,yy,height in rows(op) if kk not in {'info','group'}))-y-15
   r(10,y+8,310,1,(.52,.52,.52,1));r(10,y+8,1,hh,(.52,.52,.52,1));r(319,y+8,1,hh,(.52,.52,.52,1));r(10,y+8+hh,310,1,(.52,.52,.52,1));rect(13*s,h-(y+16)*s,(13+len(key)*6+6)*s,h-y*s,COLORS['background']);text(14,y,key,bold=True)
  elif kind=='info':text(14,y,key,9,(.34,.34,.34,1))
  elif kind=='light_buttons':
   border(14,y,304,18,COLORS['background']);text(20,y+2,'Light Primitive' if key=='primitive' else 'Light Shader (soft_light)',10)
  elif kind=='camera_buttons':
   labels={'keys':['Save Key','Remove Key'],'clips':['Selected','Scene','Default'],'reset':['Reset']}[key];width=304/len(labels)
   for i,label in enumerate(labels):border(14+i*width,y,width-4,18,COLORS['background']);text(19+i*width,y+2,label,10)
  elif kind=='radio':
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key);choices=spec.get('choices',[(False,'Wireframe'),(True,'Custom')])
   for i,(value,label) in enumerate(choices):
    border(30+i*140,y,135,18,(.78,.78,.78,1) if value==p[key] else COLORS['background']);text(38+i*140,y+2,label,10,col=None if enabled(op,key) else (.45,.45,.45,1))
  elif kind=='enum':
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key)
   if spec.get('animatable'):r(14,y+5,8,8,COLORS['line']);r(15,y+6,6,6,indicator(obj,key,c.scene.frame_current))
   field_x=(185 if key=='inputreadregion' else field_start(op,key)) if op.kind in __import__('axis_generators').KINDS else 100
   text(30,y+2,spec['label'],9 if key=='inputreadregion' else 10);border(field_x,y,318-field_x,18,COLORS['entry']);text(field_x+5,y+2,dict(spec['choices']).get(p[key],str(p[key])),9 if key=='inputreadregion' else 10,col=None if enabled(op,key) else (.45,.45,.45,1));text(305,y+2,'v',9)
  elif kind in {'axis_input','axis_select'}:border(16,y,140,18,COLORS['background']);text(24,y+2,key)
  elif kind=='swatch':
   text(30,y+2,'Color' if op.kind=='Light' else 'Custom Color');border(148,y,80,18,tuple(p['color'+k if op.kind=='Light' else k] for k in 'RGB')+(1.,))
  elif kind=='method':
   text(16,y+2,'Subdivision Method',10);border(146,y,172,18,COLORS['background']);text(151,y+2,'Angular' if p[key] else 'Geodesic');text(305,y+2,'v',9)
  elif kind=='bool':
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key);xx=302 if spec.get('animatable') else 16;border(xx,y+3,12,12,COLORS['entry'])
   if p[key]:r(xx+3,y+6,6,6,COLORS['ink'])
   if spec.get('animatable'):r(14,y+5,8,8,COLORS['line']);r(15,y+6,6,6,indicator(obj,key,c.scene.frame_current))
   text(30 if spec.get('animatable') else 34,y+2,spec['label'],col=None if enabled(op,key) else (.45,.45,.45,1))
  elif kind=='number':
   spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key);field_x=field_start(op,key)
   if spec.get('animatable') is not False:r(14,y+5,8,8,COLORS['line']);r(15,y+6,6,6,indicator(obj,key,c.scene.frame_current))
   text(30 if spec.get('animatable') is not False else 16,y+2,spec['label'],10 if len(spec['label'])>10 else 11)
   if review.enabled(op):
    review.numeric(op,key,y,hx,rect,polygon,text,s,h,COLORS);continue
   border(field_x,y,319-field_x,18,COLORS['slider']);r(field_x+1,y+1,57,16,COLORS['entry']);r(field_x+58,y+1,1,16,COLORS['line'])
   lo=float(spec['suggested_min']);hi=float(spec['suggested_max']);fraction=max(0,min(1,(p[key]-lo)/(hi-lo))) if hi>lo else 0;r(field_x+59+fraction*(314-field_x-59),y+1,3,16,(.29,.29,.29,1))
   text(field_x+5,y+2,op.buffer if op.edit==key else format(p[key],'.7g'),col=None if enabled(op,key) else (.45,.45,.45,1))
 if op.menu_y:
  for i,label in enumerate(['Catmull-Clark','XSI-Doo-Sabin','Linear']):border(13,op.menu_y+i*18,145,18,(.79,.79,.79,1));text(18,op.menu_y+i*18+2,label,col=(.45,.45,.45,1) if i==1 else None)
 if op.enum_popup:
  key,yy=op.enum_popup;spec=next(f for f in pp.SCHEMAS[op.kind] if f['name']==key)
  for i,(value,label) in enumerate(spec['choices']):border(100,yy+i*18,218,18,(.79,.79,.79,1));text(105,yy+i*18+2,label)
 if op.picker:__import__('material_color_popup').draw(op,r,text,border,polygon,s,h)
 if review.enabled(op) and op.hover_hint and not (op.edit or op.drag or op.menu_y):
  kind='tabs';blf.size(ui.FONT,11*s);tw=blf.dimensions(ui.FONT,op.hover_hint)[0]/s+12;tx=max(3,min(width-tw-3,__import__('ppg_canvas').horizontal('toolbar',op.hover_x,width)-tw/2));r(tx,26,tw,22,(.22,.22,.22,1));r(tx+1,27,tw-2,20,(1,.98,.79,1));text(tx+6,30,op.hover_hint,10)
 if op.error:text(5,dimensions(op)[1]-12,op.error[:55],9,(.45,.1,.1,1))

class OPENXSI_MT_primitive_presets(bpy.types.Menu):
 bl_label='Primitive Presets'
 def draw(self,c):
  self.layout.operator('openxsi.primitive_preset',text='Save Preset...').save=True
  self.layout.operator('openxsi.primitive_preset',text='Load Preset...').save=False
class OPENXSI_OT_primitive_preset(bpy.types.Operator):
 bl_idname='openxsi.primitive_preset';bl_label='Primitive Preset'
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
    d=json.loads(path.read_text());assert d['kind']==op.kind,'Preset primitive type differs';pp.validate(op.kind,d['parameters'])
    if review.enabled(op):review.load_preset(op,d['parameters'])
    else:
     before=snapshot(op);restore(op,(object_for(op).name,d['parameters'],object_for(op).get('openxsi_primitive_rule','CATMULL_CLARK')));op.history.append(before);op.future.clear();__import__('model_operator_parameters').checkpoint(op)
  except (OSError,ValueError,KeyError,AssertionError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class OPENXSI_OT_primitive_canvas(bpy.types.Operator):
 bl_idname='openxsi.primitive_canvas';bl_label='Primitive Properties'
 object_name:bpy.props.StringProperty()
 operation_id:bpy.props.StringProperty()
 def invoke(self,c,event):
  self.kind=object_for(self)['openxsi_primitive_kind'];self.collapsed=set();self.edit=None;self.buffer='';self.selected=False;self.drag=None;self.history=[];self.future=[];self.menu_y=0;self.tab=self.kind;self.root=False;self.error='';self.window=c.window;self.area=c.area
  self.enum_popup=None;self.picker=None;self.color_key='color';self.hover_hint='';self.hover_x=0
  if review.enabled(self):self.object_uid=object_for(self).session_uid
  if self.kind=='Camera':self.tab='Primitive'
  if self.kind=='Light':self.tab='General'
  ACTIVE[c.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def commit(self):
  if self.edit:
   try:apply(self,self.edit,self.buffer if self.edit=='name' else float(self.buffer));self.edit=None
   except (ValueError,OverflowError) as e:self.error=str(e);return False
  return True
 def modal(self,c,event):
  if ACTIVE.get(self.window.as_pointer()) is not self:return {'CANCELLED'}
  if not c.screen.get('openxsi_primitive_window'):ACTIVE.pop(self.window.as_pointer(),None);return {'CANCELLED'}
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  if not object_for(self):
   if review.enabled(self):
    if event.ctrl and event.type in {'Z','Y'} and event.value=='PRESS':
     redo(self) if event.type=='Y' or event.shift else undo(self)
    return {'RUNNING_MODAL'}
   ACTIVE.pop(c.window.as_pointer(),None);return {'CANCELLED'}
  s=scale(c,self);x=event.mouse_region_x/s;y=(c.region.height-event.mouse_region_y)/s
  if review.enabled(self):
   hit=next(((kind,key) for kind,key,yy,hh in rows(self) if yy<=y<yy+hh),('', ''))
   kind,key=hit
   if self.drag:kind,key='number',self.drag['key']
   if self.menu_y:kind='rule'
   x=__import__('ppg_canvas').horizontal(review.mapped_kind(kind,key,self),x,c.region.width/s,True)
  if review.enabled(self) and event.type=='MOUSEMOVE':self.hover_hint='Revert changes (Undo last scene action)' if y<24 and 253<=x<273 else 'Presets: save or load primitive parameters' if y<24 and 273<=x<296 else '';self.hover_x=x
  self.area.tag_redraw()
  if self.picker:
   try:__import__('material_color_popup').event(self,c,event,x,y)
   except (ValueError,RuntimeError) as error:self.error=str(error);__import__('material_color_popup').close(self)
   return {'RUNNING_MODAL'}
  if self.enum_popup:
   if event.type=='ESC' and event.value=='PRESS':self.enum_popup=None
   elif event.type=='LEFTMOUSE' and event.value=='PRESS':
    key,yy=self.enum_popup;choices=next(spec['choices'] for spec in pp.SCHEMAS[self.kind] if spec['name']==key);i=int((y-yy)//18)
    if 100<=x<=318 and 0<=i<len(choices) and enabled(self,key):
     try:apply(self,key,choices[i][0])
     except (ValueError,RuntimeError) as error:self.error=str(error)
    self.enum_popup=None
   return {'RUNNING_MODAL'}
  if self.drag:
   drag=self.drag
   if review.enabled(self) and event.ctrl and event.type in {'Z','Y'} and event.value=='PRESS':restore(self,drag['snapshot']);self.drag=None;self.error='';return {'RUNNING_MODAL'}
   if event.type in {'MOUSEMOVE','INBETWEEN_MOUSEMOVE'}:
    if not drag['moved'] and abs(x-drag['x'])>=3:
     if not review.enabled(self):self.history.append(drag['snapshot']);self.future.clear()
     drag['moved']=True
    if drag['moved']:queue_drag(self,drag,drag_value(self,drag,x))
   elif event.type=='LEFTMOUSE' and event.value=='RELEASE':
    if drag['moved']:
     try:apply(self,drag['key'],drag_value(self,drag,x),False)
     except ValueError as error:self.error=str(error)
     if review.enabled(self):
      if snapshot(self)!=drag['snapshot']:review.commit(self.kind+' '+drag['key'])
     else:__import__('model_operator_parameters').checkpoint(self)
    else:self.edit=drag['key'];self.buffer=format(values(self)[drag['key']],'.7g');self.selected=True
    self.drag=None
   elif event.type=='ESC' and event.value=='PRESS':
    if drag['moved']:
     restore(self,drag['snapshot'])
     if not review.enabled(self):self.history.pop();self.future[:]=drag['future']
    self.drag=None;self.error=''
   return {'RUNNING_MODAL'}
  if event.type=='ESC' and event.value=='PRESS':
   self.edit=None;self.menu_y=0;self.error='';return {'RUNNING_MODAL'}
  if event.ctrl and event.type in {'Z','Y'} and event.value=='PRESS' and not self.edit:
   try:redo(self) if event.type=='Y' or event.shift else undo(self)
   except ValueError as e:self.error=str(e)
   return {'RUNNING_MODAL'}
  if self.edit and event.value=='PRESS':
   if event.type in {'RET','NUMPAD_ENTER','TAB'}:
    key=self.edit
    if self.commit() and event.type=='TAB':
     keys=['name']+([k for kind,k,y,h in rows(self) if kind=='number' and enabled(self,k)] if self.kind in {'Null','Camera','Light'} else [p['name'] for p in pp.SCHEMAS[self.kind] if not isinstance(p['value'],bool)]);self.edit=keys[(keys.index(key)+(-1 if event.shift else 1))%len(keys)];self.buffer=str(object_for(self).name if self.edit=='name' else values(self)[self.edit]);self.selected=True
   elif event.ctrl and event.type=='A':self.selected=True
   elif event.type=='BACK_SPACE':self.buffer='' if self.selected else self.buffer[:-1];self.selected=False
   elif event.type=='DEL':self.buffer='';self.selected=False
   elif event.unicode:self.buffer=('' if self.selected else self.buffer)+event.unicode;self.selected=False
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}:return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if not self.commit():return {'RUNNING_MODAL'}
   if self.menu_y:
    i=int((y-self.menu_y)/18)
    if 13<=x<=158 and 0<=i<3:
     if i==1:self.error='XSI-Doo-Sabin is not implemented'
     else:
      if review.enabled(self):review.preflight()
      else:self.history.append(snapshot(self))
      old=object_for(self).get('openxsi_primitive_rule','CATMULL_CLARK');new='LINEAR' if i==2 else 'CATMULL_CLARK';object_for(self)['openxsi_primitive_rule']=new
      if review.enabled(self) and old!=new:review.commit(self.kind+' subdivision rule')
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
    if kind=='section':
     if x>=298:
      hint=self.kind if self.kind in {'Camera','Light'} else (title(key) or self.kind or 'modeling-workflow')
      __import__('openxsi_docs').open_help(hint,context=c)
     elif key in self.collapsed:self.collapsed.remove(key)
     else:self.collapsed.add(key)
    elif kind=='tabs':
     xx=4
     for label in sections(self):
      if xx<=x<xx+tab_width(self,label):self.tab=label;self.collapsed.discard(label)
      xx+=tab_width(self,label)
    elif kind=='name' and x>=45:self.edit='name';self.buffer=object_for(self).name;self.selected=True
    elif kind=='radio':
     if enabled(self,key):apply(self,key,x>=165)
    elif kind=='enum':
     if not enabled(self,key):return {'RUNNING_MODAL'}
     spec=next(f for f in pp.SCHEMAS[self.kind] if f['name']==key)
     if x<25 and spec.get('animatable'):key_parameter(self,key)
     elif x>=100:self.enum_popup=(key,min(yy+18,dimensions(self)[1]-len(spec['choices'])*18-4))
    elif kind=='axis_select':
     if 16<=x<=156:
      try:__import__('axis_safety').select_input(object_for(self));self.error=''
      except ValueError as error:self.error=str(error)
    elif kind=='axis_input':
     if 16<=x<=156:apply(self,'_hide_input',not bool(values(self).get('_hide_input',False)))
    elif kind=='light_buttons':self.tab='General' if key=='primitive' else 'Shader General';resize(self)
    elif kind=='camera_buttons':
     try:
      before=snapshot(self);index=min(2,max(0,int((x-14)/(304/(2 if key=='keys' else 3 if key=='clips' else 1)))));__import__('camera_parameters').button(object_for(self),key,index,c)
      if key!='keys':self.history.append(before);self.future.clear()
      __import__('model_operator_parameters').checkpoint(self)
     except (ValueError,RuntimeError) as error:self.error=str(error)
    elif kind=='swatch':
     if enabled(self,'colorR' if self.kind=='Light' else 'R') and x>=148:__import__('material_color_popup').open_popup(self,148,yy+20)
    elif kind=='method':apply(self,key,not values(self)[key])
    elif kind=='rule':
     if x<140:self.menu_y=yy+18
     else:self.error='Loop triangle subdivision is not implemented'
    elif kind in {'number','bool'}:
     if not enabled(self,key):return {'RUNNING_MODAL'}
     try:
      if kind=='bool':
       if x<25 and next(spec for spec in pp.SCHEMAS[self.kind] if spec['name']==key).get('animatable'):key_parameter(self,key)
       else:apply(self,key,not values(self)[key])
      elif x<25:key_parameter(self,key)
      elif x>=field_start(self,key):
       if review.enabled(self):review.preflight()
       self.drag=dict(key=key,snapshot=snapshot(self),x=x,moved=False,future=list(self.future))
     except (ValueError,RuntimeError) as e:self.error=str(e)
   return {'RUNNING_MODAL'}
  return {'RUNNING_MODAL'}

def open_editor(c,obj,operation_id=""):
 if obj is not None and obj.type=='LIGHT' and __import__('redshift_light_ppg').is_redshift_light(obj):
  __import__('redshift_light_ppg').open_rs_light_ppg(c,obj);return None
 from sphere_window import native_windows
 window=__import__('inspector_windows').reuse(c);native_before=native_windows()
 if window is None:
  before={w.as_pointer() for w in c.window_manager.windows};bpy.ops.screen.area_dupli('INVOKE_DEFAULT');window=next(w for w in c.window_manager.windows if w.as_pointer() not in before)
 screen=window.screen
 for key in ['openxsi_left_toolbar','openxsi_right_panel','openxsi_layout_building','openxsi_sphere_window']:
  if key in screen:del screen[key]
 screen['openxsi_primitive_window']=True;area=screen.areas[0];area.type='VIEW_3D';space=area.spaces.active
 space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_header=False;space.show_region_hud=False;space.show_gizmo=False;space.overlay.show_overlays=False
 with c.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.primitive_canvas('INVOKE_DEFAULT',object_name=obj.name,operation_id=operation_id)
 op=ACTIVE[window.as_pointer()];handles=native_windows()-native_before
 if screen.get('openxsi_settings_hwnd'):handles={screen['openxsi_settings_hwnd']}
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome,quit_guard
  ct,wt,user,dwm,callback=window_chrome._api();hwnd=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(hwnd,ct.byref(rc));user.SetWindowTextW(hwnd,'Scene_Root : '+obj.name+' (General)');
  if review.enabled(op):
   user.GetClientRect.argtypes=[wt.HWND,ct.POINTER(wt.RECT)];client=wt.RECT();user.GetClientRect(hwnd,ct.byref(client));outer_width=WIDTH+(rc.right-rc.left)-(client.right-client.left);outer_height=dimensions(op)[1]+(rc.bottom-rc.top)-(client.bottom-client.top)
  else:outer_width=334;outer_height=dimensions(op)[1]+40
  try:
   import window_geometry as wg
   wg.apply_and_track('PrimitiveCanvas',hwnd,default_w=outer_width,default_h=outer_height)
  except Exception:
   user.SetWindowPos(hwnd,None,rc.left,rc.top,outer_width,outer_height,0x0004|0x0010)
  quit_guard.watch_editor(hwnd);op.native_handle=hwnd
 area.tag_redraw();__import__('inspector_windows').opened(c,window,'openxsi_primitive_window');return window

def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 for ptr in list(ACTIVE):
  if ptr not in live:__import__('material_color_popup').cleanup(ptr);ACTIVE.pop(ptr,None)
  else:
   op=ACTIVE[ptr];obj=object_for(op)
   resize(op)
   if obj and getattr(op,'native_handle',None):
    import window_chrome
    ct,wt,user,dwm,callback=window_chrome._api();user.SetWindowTextW(op.native_handle,'Scene_Root : '+obj.name+' (General)')
 return .5
CLASSES=[OPENXSI_MT_primitive_presets,OPENXSI_OT_primitive_preset,OPENXSI_OT_primitive_canvas]
def register():
 global HANDLE
 for cls in CLASSES:bpy.utils.register_class(cls)
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(cleanup,first_interval=.5)
def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 for ptr in list(ACTIVE):__import__('material_color_popup').cleanup(ptr)
 ACTIVE.clear()
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)


