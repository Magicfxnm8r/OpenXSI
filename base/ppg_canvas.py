"""Compact PPG numeric widgets: one editable value followed by an unlabelled slider."""
import bpy,blf,math
BASE_WIDTH=326;BASE_HEIGHT=426

def content_height(state):
 return 154+31*bool(state.sphere_open)+54*bool(state.mesh_open)+187*bool(state.geometry_open)
ACTIVE={};HANDLE=None
RANGES={'radius':(.01,50),'u':(1,24),'v':(1,24),'start_u':(0,360),'end_u':(0,360),'start_v':(0,180),'end_v':(0,180)}
COLORS=dict(background=(173/255,170/255,167/255,1),ink=(0,0,0,1),line=(86/255,86/255,86/255,1),light=(201/255,201/255,201/255,1),entry=(201/255,201/255,201/255,1),slider=(138/255,138/255,138/255,1),title=(.59,.59,.59,1))

def rows(state):
 # Native lossless default reference: origin is the client area below OS chrome.
 result=[('toolbar','',0,24),('tabs','',31,18),('name','sphere_name',55,19)];y=90
 result.append(('section','sphere_open',y,16))
 if state.sphere_open:result.append(('number','radius',y+16,18));y+=53
 else:y+=22
 result.append(('section','mesh_open',y,16))
 if state.mesh_open:result.extend([('rule_label','',y+21,15),('rule','subdivision_rule',y+33,18)]);y+=76
 else:y+=22
 result.append(('section','geometry_open',y,16))
 if state.geometry_open:
  result.append(('group','Subdivisions',y+22,15))
  for key,offset in [('u',31),('v',53)]:result.append(('number',key,y+offset,18))
  result.append(('group','Extent (Angles)',y+87,15))
  for key,offset in [('start_u',98),('end_u',120),('start_v',142),('end_v',164)]:result.append(('number',key,y+offset,18))
 return result

def focus_fields(st):
 return [key for kind,key,y,h in rows(st) if kind in {'name','number'}]

def next_field(st,key,backward=False):
 keys=focus_fields(st)
 if key not in keys:return keys[-1] if backward else keys[0]
 return keys[(keys.index(key)+(-1 if backward else 1))%len(keys)]

def format_value(value):return value if isinstance(value,str) else str(int(value)) if isinstance(value,int) else format(value,'.7g')
def state(c):return c.screen.openxsi_sphere_editor

def set_value(c,key,value,record_global=True):
 import sphere_parameters as sp
 st=state(c);obj=c.scene.objects.get(st.object_name)
 if record_global:__import__('sphere_global_history').preflight(c)
 before=sp.parameter_signature(sw_values(obj)) if obj else ''
 if not sp.can_edit(obj) or obj.mode!='OBJECT':raise ValueError('Authored geometry, UV projections, shapes or weights are preserved; rebuild is unavailable')
 if key=='sphere_name':
  if not str(value).strip():raise ValueError('Name must not be empty')
  st.sphere_name=str(value)
  if record_global and before!=sp.parameter_signature(sw_values(obj)):__import__('sphere_global_history').commit(c,'Sphere Name')
  return
 if not math.isfinite(float(value)):raise ValueError('Value must be finite')
 if key=='radius' and obj.get('openxsi_sphere_schema',1)>=2 and float(value)<.01:raise ValueError('Native radius minimum is 0.01')
 prop=st.bl_rna.properties[key];value=int(round(float(value))) if key in {'u','v'} else float(value)
 maximum=__import__('sphere_radius_limits').DOUBLE_MAX if key=='radius' else prop.hard_max
 if not prop.hard_min<=value<=maximum:raise ValueError('Value outside the supported range')
 values={k:getattr(st,k) for k in sp.PARAMETERS};values[key]=value
 if obj.get('openxsi_sphere_schema',1)<3 and (values['start_u']>=values['end_u'] or values['start_v']>=values['end_v']):raise ValueError('End angle must exceed start angle')
 if max(3,values['u'])*max(2,values['v'])>262144:raise ValueError('This build supports at most 262,144 sphere cells')
 if __import__('json').loads(obj.data.get('openxsi_clusters','[]')) and key in {'u','v'} and value!=obj['openxsi_sphere'][key]:raise ValueError('Subdivision change would discard clusters; remove clusters first')
 if st.locked[sp.ANIMATABLE.index(key)]:raise ValueError('Parameter is locked')
 if key=='radius':__import__('sphere_radius_limits').set_radius(c,st,obj,value)
 else:setattr(st,key,value)
 if record_global and before!=sp.parameter_signature(sw_values(obj)):__import__('sphere_global_history').commit(c,'Sphere '+key)

def sw_values(obj):
 return __import__('sphere_window').edit_snapshot(obj)

def geometry(c):
 scale=min(1,c.region.width/BASE_WIDTH);return max(.5,scale)

def horizontal(kind,x,width,inverse=False):
 # Anchors estimated from Steve's default and widened native PPG captures.
 extra=max(0,width-BASE_WIDTH)
 if not extra and kind!='number_nested':return x
 if kind=='number_nested':a=[0,30,100,156,159,314,319,326];b=[0,34,104+.235*extra,161+.235*extra,164+.235*extra,308+extra,311+extra,326+extra]
 elif kind=='number':a=[0,30,100,158,319,326];b=[0,30,100+.235*extra,158+.235*extra,319+extra,326+extra]
 elif kind=='name':a=[0,45,320,326];b=[0,45+.13*extra,320+extra,326+extra]
 elif kind=='rule':a=[0,13,138,144,303,326];b=[0,13,138+.5*extra,144+.5*extra,303+extra,326+extra]
 elif kind=='toolbar':a=[0,60,187,326];b=[0,60,187+extra,326+extra]
 elif kind in {'section','group'}:a=[0,30,300,326];b=[0,30,300+extra,326+extra]
 else:return x
 if inverse:a,b=b,a
 for i in range(len(a)-1):
  if x<=a[i+1]:return b[i]+(x-a[i])*(b[i+1]-b[i])/(a[i+1]-a[i])
 return b[-1]+x-a[-1]

def draw():
 c=bpy.context
 if not c.screen.get('openxsi_sphere_window') or c.region.type!='WINDOW':return
 import xsi_layout as ui,sphere_parameters as sp,sphere_window as sw
 op=ACTIVE.get(c.window.as_pointer());st=state(c);obj=c.scene.objects.get(st.object_name);scale=geometry(c);h=c.region.height;rect,rounded,polygon=ui.gpu_shapes()
 kind=''
 width=c.region.width/scale
 def hx(x):return horizontal('number_nested' if kind=='number' and key!='radius' else kind,x,width)
 def r(x,y,w,hh,color):rect(hx(x)*scale,h-(y+hh)*scale,hx(x+w)*scale,h-y*scale,color)
 def text(x,y,label,size=12,color=None,bold=False):
  font=ui.FONT_BOLD if bold else ui.FONT;blf.size(font,size*scale);blf.color(font,*(color or COLORS['ink']));blf.position(font,hx(x)*scale,h-(y+size)*scale,0);blf.draw(font,label)
 def border(x,y,w,hh,fill):
  rounded(hx(x)*scale,h-(y+hh)*scale,hx(x+w)*scale,h-y*scale,4*scale,COLORS['line']);rounded(hx(x+1)*scale,h-(y+hh-1)*scale,hx(x+w-1)*scale,h-(y+1)*scale,3*scale,fill)
 r(0,0,c.region.width/scale,c.region.height/scale,COLORS['background'])
 for kind,key,y,hh in rows(st):
  if c.screen.get('openxsi_inspector_page')=='ROOT' and kind!='toolbar':
   if kind=='name':text(5,85,'Scene_Root',11,bold=True);text(10,110,'Name: '+c.scene.name);text(10,137,'Referenced Model',color=(.4,.4,.4,1))
   continue
  if kind=='toolbar':
   import ppg_icons
   ppg_icons.draw(r,lambda points,color:polygon([(hx(xx/scale)*scale,yy) for xx,yy in points],color),scale,h,border,COLORS)
  elif kind=='tabs':
   for x,label,ident in [(4,'Sphere','SPHERE'),(55,'Polygon Mesh','MESH'),(151,'Geometry','GEOMETRY')]:
    if st.tab==ident:r(x-1,y-1,len(label)*6+5,17,(.75,.75,.75,1))
    text(x,y,label,12,bold=True)
   r(4,y+18,316,1,(.42,.42,.42,1))
  elif kind=='name':
   text(4,y+2,'Name',11);border(45,y,275,19,(55/255,52/255,52/255,1));value=op.buffer if op and op.edit=='sphere_name' else st.sphere_name;text(49,y+2,value,11,(.9,.9,.9,1))
  elif kind=='section':
   r(4,y-2,316,1,(.45,.45,.45,1));opened=__import__('sphere_radius_limits').field_value(c,key);xx=7;yy=y+5
   polygon([((xx-3)*scale,h-(yy-2)*scale),((xx+3)*scale,h-(yy-2)*scale),(xx*scale,h-(yy+3)*scale)] if opened else [((xx-2)*scale,h-(yy-3)*scale),((xx-2)*scale,h-(yy+3)*scale),((xx+3)*scale,h-yy*scale)],COLORS['ink']);text(13,y-1,{'sphere_open':'Sphere','mesh_open':'Polygon Mesh','geometry_open':'Geometry'}[key],11,bold=True);text(309,y-1,'?',11,(.28,.28,.28,1))
  elif kind=='rule_label':text(14,y,'Subdivision Rule',11,bold=True)
  elif kind=='rule':
   border(13,y,135,18,(.20,.19,.19,1));text(18,y+2,{'CATMULL_CLARK':'Catmull-Clark','SIMPLE':'Linear'}[st.subdivision_rule],11,(.9,.9,.9,1));text(134,y+1,'v',11,(.9,.9,.9,1));text(153,y+3,'Use Loop for Triangles',10,(.08,.08,.08,1));border(303,y+2,14,14,(.73,.73,.73,1))
  elif kind=='group':
   r(10,y+8,310,1,(.52,.52,.52,1));r(10,y+8,1,46 if key=='Subdivisions' else 92,(.52,.52,.52,1));r(319,y+8,1,46 if key=='Subdivisions' else 92,(.52,.52,.52,1));r(10,y+(54 if key=='Subdivisions' else 100),310,1,(.52,.52,.52,1));rect(13*scale,h-(y+16)*scale,(13+len(key)*6+6)*scale,h-y*scale,COLORS['background']);text(14,y,key,11,bold=True)
  elif kind=='number':
   i=sp.ANIMATABLE.index(key);indicator=sw.indicator_state(obj,key,c.scene.frame_current,st.key_flags[i]);col={'available':(.59,.73,.53,1),'keyed':(.76,.52,.48,1),'dirty':(.95,.76,.2,1),'animated':(.59,.73,.53,1)}[indicator]
   r(14,y+5,8,8,COLORS['line']);r(15,y+6,6,6,col)
   label={'radius':'Radius','u':'U','v':'V','start_u':'Start U','end_u':'End U','start_v':'Start V','end_v':'End V'}[key];text(30,y+2,label,12)
   blf.size(ui.FONT,11*scale);end=30+blf.dimensions(ui.FONT,label)[0]/scale+3
   for xx in range(int(end),96,4):r(xx,y+12,1,1,(.47,.47,.47,1))
   # Joined native numeric/slider capsule, with fixed-size bevels at any width.
   lo,hi=RANGES[key];value=__import__('sphere_radius_limits').field_value(c,key);fraction=max(0,min(1,(value-lo)/(hi-lo)))
   left,right=hx(100),hx(319);top=y;bottom=y+18
   def capsule_points(l,t,rr,bb,rad):
    result=[]
    for cx,cy,start in [(rr-rad,t+rad,-90),(rr-rad,bb-rad,0),(l+rad,bb-rad,90),(l+rad,t+rad,180)]:
     for angle in range(start,start+91,15):
      aa=math.radians(angle);result.append((cx+rad*math.cos(aa),cy+rad*math.sin(aa)))
    return result
   def poly_top(points,color):polygon([(xx*scale,h-yy*scale) for xx,yy in points],color)
   poly_top(capsule_points(left,top,right,bottom,8),(64/255,64/255,64/255,1))
   inner=capsule_points(left+2,top+2,right-2,bottom-2,6)
   poly_top(inner,COLORS['slider'])
   cutoff=min(right-2,hx(159+fraction*155));clipped=[]
   for aa,bb in zip(inner,inner[1:]+inner[:1]):
    ain,bin=aa[0]<=cutoff,bb[0]<=cutoff
    if ain:clipped.append(aa)
    if ain!=bin:
     t=(cutoff-aa[0])/(bb[0]-aa[0]);clipped.append((cutoff,aa[1]+t*(bb[1]-aa[1])))
   if clipped:poly_top(clipped,COLORS['entry'])
   marker=min(right-5,hx(159+fraction*155))
   # Native has a fixed three-pixel value/track divider; no moving thumb.
   rect(hx(156)*scale,h-(y+16)*scale,(hx(156)+3)*scale,h-(y+2)*scale,(0,0,0,1))
   value_text=op.buffer if op and op.edit==key else format_value(value);text(110,y+2,value_text,12)
   if op and op.edit==key and op.selected:r(102,y+1,54,1,(.12,.12,.12,1))
 if op and op.menu:
  for j,(ident,label,enabled) in enumerate([('CATMULL_CLARK','Catmull-Clark',True),('DOO_SABIN','XSI-Doo-Sabin',False),('SIMPLE','Linear',True)]):
   border(13,op.menu_y+18*j,145,18,(.79,.79,.79,1));text(18,op.menu_y+18*j+2,label,11,COLORS['ink'] if enabled else (.46,.46,.46,1))
 if op and op.hover_hint and not (op.edit or op.drag or op.menu):
  kind='tabs';blf.size(ui.FONT,11*scale);tw=blf.dimensions(ui.FONT,op.hover_hint)[0]/scale+12;tx=max(3,min(width-tw-3,horizontal('toolbar',op.hover_x,width)-tw/2));r(tx,26,tw,22,(.22,.22,.22,1));r(tx+1,27,tw-2,20,(1,.98,.79,1));text(tx+6,30,op.hover_hint,11)
 if op and op.error:text(5,content_height(st)-13,op.error[:54],9,(.45,.10,.10,1))

class OPENXSI_MT_ppg_parameter(bpy.types.Menu):
 bl_label='Parameter'
 def draw(self,c):
  import sphere_window as sw,sphere_parameters as sp
  sw.draw_context_menu(self.layout,c,sp.ANIMATABLE.index(sw.MENU_KEY))

class OPENXSI_MT_ppg_toolbar(bpy.types.Menu):
 bl_label='Animation'
 def draw(self,c):
  import sphere_window as sw
  sw.draw_toolbar_menu(self.layout,c)

class OPENXSI_OT_ppg_canvas(bpy.types.Operator):
 bl_idname='openxsi.ppg_canvas';bl_label='Property Editor'
 def invoke(self,c,event):
  if c.window.as_pointer() in ACTIVE:return {'CANCELLED'}
  self.window=c.window;self.area=c.area;self.edit=None;self.buffer='';self.selected=False;self.drag=None;self.preview_mesh=None;self.hover_hint='';self.hover_x=0;self.menu=False;self.error='';ACTIVE[self.window.as_pointer()]=self;c.window_manager.modal_handler_add(self);c.area.tag_redraw();return {'RUNNING_MODAL'}
 def commit(self,c):
  if self.edit:
   try:set_value(c,self.edit,self.buffer if self.edit=='sphere_name' else float(self.buffer));self.error='';self.edit=None;return True
   except (ValueError,TypeError) as error:self.error=str(error);return False
  return True
 def finish_preview(self,c,restore=False):
  saved=self.preview_mesh
  if saved:
   mesh,signature,applied=saved;self.preview_mesh=None
   obj=c.scene.objects.get(state(c).object_name)
   if restore and obj:
    old=obj.data;obj.data=mesh;obj['openxsi_sphere_signature']=signature;obj['openxsi_sphere_applied']=applied
    if old.users==0:bpy.data.meshes.remove(old)
   elif mesh.users==0:bpy.data.meshes.remove(mesh)
 def begin_preview(self,c):
  obj=c.scene.objects.get(state(c).object_name)
  if obj and obj['openxsi_sphere']['radius']>__import__('sphere_radius_limits').FLOAT_MAX:
   self.preview_mesh=(obj.data.copy(),obj['openxsi_sphere_signature'],obj['openxsi_sphere_applied'])
 def pick(self,c,event):
  s=geometry(c);x=event.mouse_region_x/s;y=(c.region.height-event.mouse_region_y)/s;return x,y
 def modal(self,c,event):
  if ACTIVE.get(self.window.as_pointer()) is not self:return {'CANCELLED'}
  if not c.screen.get('openxsi_sphere_window'):
   ACTIVE.pop(self.window.as_pointer(),None);return {'CANCELLED'}
  if c.window!=self.window or c.area!=self.area:return {'PASS_THROUGH'}
  st=state(c);x,y=self.pick(c,event)
  hit_kind=next((kind for kind,key,yy,hh in rows(st) if yy<=y<yy+hh),'')
  hit_key=next((key for kind,key,yy,hh in rows(st) if yy<=y<yy+hh),'')
  if self.drag:hit_kind='number';hit_key=self.drag[0]
  if hit_kind=='number' and hit_key!='radius':hit_kind='number_nested'
  if self.menu:hit_kind='rule'
  x=horizontal(hit_kind,x,c.region.width/geometry(c),inverse=True)
  if event.type=='MOUSEMOVE':
   hint='Revert changes (Undo last scene action)' if y<24 and 253<=x<273 else 'Presets: save or load Sphere parameters' if y<24 and 273<=x<296 else ''
   if hint!=self.hover_hint:self.hover_hint=hint;self.hover_x=x;self.area.tag_redraw()
  if event.ctrl and event.value=='PRESS' and not self.edit and (event.type=='Z' or event.type=='Y' and not event.shift):
   if self.drag:
    key,old=self.drag[:2];set_value(c,key,old,record_global=False);self.finish_preview(c,True);self.drag=None;self.error='';self.area.tag_redraw();return {'RUNNING_MODAL'}
   bpy.ops.openxsi.sphere_revert(redo=event.type=='Y' or event.shift);self.area.tag_redraw();return {'RUNNING_MODAL'}
  if event.type=='ESC' and event.value=='PRESS':
   if self.drag:
    import sphere_window as sw
    key,old,history=self.drag;set_value(c,key,old,record_global=False);self.finish_preview(c,True)
    if history is None:sw.EDIT_HISTORY.pop(st.as_pointer(),None)
    else:sw.EDIT_HISTORY[st.as_pointer()]=history
    self.drag=None
   self.edit=None;self.menu=False;self.error='';self.area.tag_redraw();return {'RUNNING_MODAL'}
  if self.edit and event.value=='PRESS':
   if event.type in {'RET','NUMPAD_ENTER','TAB'}:
    key=self.edit
    if self.commit(c) and event.type=='TAB':
     self.edit=next_field(st,key,event.shift);self.buffer=format_value(__import__('sphere_radius_limits').field_value(c,self.edit));self.selected=True
   elif event.ctrl and event.type=='A':self.selected=True
   elif event.type=='BACK_SPACE':self.buffer='' if self.selected else self.buffer[:-1];self.selected=False
   elif event.type=='DEL':self.buffer='';self.selected=False
   elif event.unicode:
    self.buffer=('' if self.selected else self.buffer)+event.unicode;self.selected=False
   self.area.tag_redraw()
   if event.type not in {'LEFTMOUSE','RIGHTMOUSE','MOUSEMOVE'}:return {'RUNNING_MODAL'}
  if self.drag:
   if event.type=='MOUSEMOVE':
    key,old=self.drag[:2];lo,hi=RANGES[key]
    try:set_value(c,key,lo+max(0,min(1,(x-159)/158))*(hi-lo),record_global=False);self.error=''
    except ValueError as error:self.error=str(error)
    self.area.tag_redraw();return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':
    key,old=self.drag[:2]
    if __import__('sphere_radius_limits').field_value(c,key)!=old:__import__('sphere_global_history').commit(c,'Sphere '+key)
    self.finish_preview(c);self.drag=None;return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if not self.commit(c):return {'RUNNING_MODAL'}
   if self.menu:
    j=int((y-self.menu_y)/18)
    if 13<=x<=158 and 0<=j<3:
     if j==1:self.error='XSI-Doo-Sabin evaluation is not implemented'
     else:
      try:__import__('sphere_global_history').preflight(c)
      except ValueError as error:self.error=str(error);self.menu=False;return {'RUNNING_MODAL'}
      old_rule=st.subdivision_rule;st.subdivision_rule='CATMULL_CLARK' if j==0 else 'SIMPLE';self.error=''
      if old_rule!=st.subdivision_rule:__import__('sphere_global_history').commit(c,'Sphere Subdivision Rule')
    self.menu=False;self.area.tag_redraw();return {'RUNNING_MODAL'}
   hit=next(((kind,key,yy,hh) for kind,key,yy,hh in rows(st) if yy<=y<yy+hh),None)
   if hit:
    kind,key,yy,hh=hit
    if c.screen.get('openxsi_inspector_page')=='ROOT' and kind!='toolbar':return {'RUNNING_MODAL'}
    if kind=='section' and x<300:setattr(st,key,not __import__('sphere_radius_limits').field_value(c,key))
    elif kind=='tabs':st.tab='SPHERE' if x<55 else 'MESH' if x<151 else 'GEOMETRY'
    elif kind=='name' and x>=45:self.edit='sphere_name';self.buffer=st.sphere_name;self.selected=True
    elif kind=='number':
     import sphere_parameters as sp,sphere_window as sw
     if x<25:sw.key_parameter(c,st,key)
     elif x>=159:
      import copy
      try:__import__('sphere_global_history').preflight(c)
      except ValueError as error:self.error=str(error);return {'RUNNING_MODAL'}
      self.begin_preview(c)
      self.drag=(key,__import__('sphere_radius_limits').field_value(c,key),copy.deepcopy(sw.EDIT_HISTORY.get(st.as_pointer())));lo,hi=RANGES[key]
      try:set_value(c,key,lo+max(0,min(1,(x-159)/158))*(hi-lo),record_global=False)
      except ValueError as error:self.error=str(error)
     elif x>=100:self.edit=key;self.buffer=format_value(__import__('sphere_radius_limits').field_value(c,key));self.selected=True
    elif kind=='rule':
     if x<140:self.menu=True;self.menu_y=yy+18
     else:self.error='Loop triangle subdivision is not implemented'
    elif kind=='toolbar':
     if 3<=x<22:bpy.ops.openxsi.sphere_animation(action='SET_ALL')
     elif 22<=x<40:bpy.ops.openxsi.sphere_animation(action='PREV')
     elif 40<=x<60:bpy.ops.openxsi.sphere_animation(action='NEXT')
     elif 253<=x<273:bpy.ops.openxsi.sphere_revert()
     elif 273<=x<296:bpy.ops.wm.call_menu(name='OPENXSI_MT_sphere_presets')
     elif 187<=x<250:bpy.ops.openxsi.sphere_inspect(action='UP' if x<208 else 'BACK' if x<228 else 'FORWARD')
   self.area.tag_redraw();return {'RUNNING_MODAL'}
  if event.type=='RIGHTMOUSE' and event.value=='PRESS':
   if y<25:bpy.ops.wm.call_menu(name='OPENXSI_MT_ppg_toolbar');return {'RUNNING_MODAL'}
   hit=next((key for kind,key,yy,hh in rows(st) if kind=='number' and yy<=y<yy+hh),None)
   if hit:
    import sphere_window as sw
    sw.MENU_KEY=hit;bpy.ops.wm.call_menu(name='OPENXSI_MT_ppg_parameter');return {'RUNNING_MODAL'}
  if event.type in {'MIDDLEMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE'}:return {'RUNNING_MODAL'}
  # This region is a property editor, so idle keys must not invoke hidden 3D tools.
  return {'RUNNING_MODAL'}

def register():
 global HANDLE
 for cls in [OPENXSI_MT_ppg_parameter,OPENXSI_MT_ppg_toolbar,OPENXSI_OT_ppg_canvas]:bpy.utils.register_class(cls)
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 ACTIVE.clear()
 for cls in [OPENXSI_OT_ppg_canvas,OPENXSI_MT_ppg_toolbar,OPENXSI_MT_ppg_parameter]:bpy.utils.unregister_class(cls)
