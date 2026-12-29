"""Material Manager shelf with a real pinned Shader Editor, in its own window.
Native layout reference: supplied screenshot + installed TheMaterialManager guide.
"""
import bpy,blf,math,re,gpu
from gpu_extras.batch import batch_for_shader
from types import SimpleNamespace
STATES={};PENDING=set();HANDLE=None;KEYS=[];PREVIEWS={}

def users(scene,mat):
 return [o for o in scene.objects if getattr(o.data,'materials',None) is not None and any(s.material==mat for s in o.material_slots)]
def materials(scene,s):
 result=list(bpy.data.materials)
 if s.search:result=[m for m in result if s.search.casefold() in m.name.casefold()]
 if s.favorite:result=[m for m in result if m.get('openxsi_favorite',False)]
 if s.filter=='Used Materials':result=[m for m in result if users(scene,m)]
 elif s.filter=='Unused Materials':result=[m for m in result if not users(scene,m)]
 elif s.filter=='Highlighted Materials':result=[m for m in result if m.as_pointer() in s.selected]
 def natural(m):return [int(x) if x.isdigit() else x.casefold() for x in re.split(r'(\d+)',m.name)]
 if s.sort!='Creation Order':result.sort(key=natural,reverse=s.sort=='Reverse Order')
 if s.sort=='Used + Alphabetical':result.sort(key=lambda m:not bool(users(scene,m)))
 return result

def preview(mat,force=False):
 if mat.library:return
 image=mat.preview
 if force or not image or not image.image_size[0]:
  try:mat.asset_generate_preview()
  except RuntimeError:pass

def draw_preview(mat,x,y,size,scale,h):
 image=mat.preview
 if not image or not image.image_size[0] or not image.image_size[1]:return False
 width,height=image.image_size;pixels=list(image.image_pixels_float)
 if not pixels:return False
 key=(mat.as_pointer(),width,height,hash(tuple(pixels[::31])))
 item=PREVIEWS.get(mat.as_pointer())
 if not item or item[0]!=key:
  texture=gpu.types.GPUTexture((width,height),format='RGBA32F',data=gpu.types.Buffer('FLOAT',len(pixels),pixels))
  if mat.as_pointer() not in PREVIEWS and len(PREVIEWS)>=24:PREVIEWS.pop(next(iter(PREVIEWS)))
  PREVIEWS[mat.as_pointer()]=(key,texture)
 texture=PREVIEWS[mat.as_pointer()][1];shader=gpu.shader.from_builtin('IMAGE')
 shader.bind();shader.uniform_sampler('image',texture)
 coords=[(x*scale,(h-y-size)*scale),((x+size)*scale,(h-y-size)*scale),((x+size)*scale,(h-y)*scale),(x*scale,(h-y)*scale)]
 batch_for_shader(shader,'TRI_FAN',{'pos':coords,'texCoord':[(0,0),(1,0),(1,1),(0,1)]}).draw(shader)
 return True

def active(s):return next((m for m in bpy.data.materials if m.as_pointer()==s.current),None)
def select(s,mat,toggle=False):
 key=mat.as_pointer()
 if toggle:
  if key in s.selected:s.selected.remove(key)
  else:s.selected.add(key)
 else:s.selected={key}
 s.current=key;preview(mat)
 for a in s.window.screen.areas:
  if a==s.bottom and a.type=='NODE_EDITOR':
   a.spaces.active.shader_type='OBJECT';a.spaces.active.pin=True;a.spaces.active.node_tree=mat.node_tree
  a.tag_redraw()
 def frame():
  if s.window.as_pointer() not in STATES:return None
  if s.bottom.type=='NODE_EDITOR':
   with bpy.context.temp_override(window=s.window,area=s.bottom,region=next(r for r in s.bottom.regions if r.type=='WINDOW')):
    if bpy.ops.node.view_all.poll():bpy.ops.node.view_all()
  return None
 bpy.app.timers.register(frame,first_interval=.1)

def state(c):return STATES.get(c.window.as_pointer()) if c.window else None

def assign(c,mat):
 targets=[o for o in c.selected_objects if o.type in {'MESH','CURVE','SURFACE','FONT'} and not o.library and not o.data.library]
 if not targets:raise ValueError('Select editable geometry in the scene first')
 for o in targets:
  # Assignment must not change another object sharing this mesh.
  if o.data.users>1:o.data=o.data.copy()
  if o.data.materials:o.data.materials[min(o.active_material_index,len(o.data.materials)-1)]=mat
  else:o.data.materials.append(mat)
 __import__('viewport_behavior').manage(mat)
 return targets

class Action(bpy.types.Operator):
 bl_idname='openxsi.material_manager_action';bl_label='Material';bl_options={'REGISTER','UNDO'}
 action:bpy.props.StringProperty()
 def execute(self,c):
  s=state(c)
  if not s:return {'CANCELLED'}
  mat=active(s)
  try:
   if self.action=='new':
    mat,node=__import__('phong_material').new_material();select(s,mat)
   elif self.action=='preview' and mat:preview(mat,True)
   elif self.action=='duplicate' and mat:select(s,mat.copy())
   elif self.action=='assign' and mat:assign(c,mat)
   elif self.action=='favorite' and mat:mat['openxsi_favorite']=not mat.get('openxsi_favorite',False)
   elif self.action=='highlight':
    mats={slot.material for o in c.selected_objects for slot in o.material_slots if slot.material};s.selected={m.as_pointer() for m in mats}
    if mats:select(s,next(iter(sorted(mats,key=lambda m:m.name))),True);s.selected={m.as_pointer() for m in mats}
   elif self.action=='delete' and mat:
    if mat.library:raise ValueError('Linked material is read only')
    if mat.users:raise ValueError('Remove assignments before deleting a used material')
    bpy.data.materials.remove(mat);s.current=0;s.selected.clear()
   elif self.action=='properties' and mat:
    obj=next(iter(users(c.scene,mat)),c.active_object)
    output=next((n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None) if mat.use_nodes and mat.node_tree else None
    surface=output.inputs.get('Surface') if output else None;node=surface.links[0].from_node if surface and surface.is_linked else None
    if __import__('phong_material').compatible(node):__import__('material_canvas').open_editor(c,obj,mat,node)
    elif obj:bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',object_name=obj.name,section='Material',material_name=mat.name)
    else:self.report({'INFO'},'Edit this unassigned material in the Render Tree')
   elif self.action=='rename' and mat:bpy.ops.openxsi.material_manager_name('INVOKE_DEFAULT',value=mat.name)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  for a in c.screen.areas:a.tag_redraw()
  return {'FINISHED'}

class Name(bpy.types.Operator):
 bl_idname='openxsi.material_manager_name';bl_label='Rename Material';bl_options={'REGISTER','UNDO'}
 value:bpy.props.StringProperty(name='Name')
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=300)
 def draw(self,c):self.layout.prop(self,'value')
 def execute(self,c):
  s=state(c);m=active(s) if s else None
  if m and not m.library and self.value.strip():m.name=self.value.strip()
  return {'FINISHED'}

class Menu(bpy.types.Menu):
 bl_idname='OPENXSI_MT_material_manager';bl_label='Materials'
 def draw(self,c):
  for label,action in [('New Material','new'),('Duplicate','duplicate'),('Rename…','rename'),('Assign to Selected Objects','assign'),('Get Material from Selected Objects','highlight'),('Add / Remove Favorite','favorite'),('Properties','properties'),('Update Shaderball','preview'),('Delete Unused Material','delete')]:self.layout.operator(Action.bl_idname,text=label).action=action

def bottom(s,tab):
 s.tab=tab;s.bottom.type='NODE_EDITOR' if tab=='Render Tree' else 'VIEW_3D'
 if tab=='Render Tree':
  space=s.bottom.spaces.active;space.tree_type='ShaderNodeTree';space.shader_type='OBJECT';space.pin=True
  m=active(s)
  space.node_tree=m.node_tree if m else None
 else:
  sp=s.bottom.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_tool_header=False
 s.bottom.tag_redraw()

class Tab(bpy.types.Operator):
 bl_idname='openxsi.material_manager_tab';bl_label='Material View'
 tab:bpy.props.StringProperty()
 def execute(self,c):bottom(state(c),self.tab);return {'FINISHED'}

def tabs(self,c):
 s=state(c)
 if not s or c.area!=s.bottom:return
 row=self.layout.row(align=True)
 for name in ['Render Tree','Image Clips','Who Uses?']:
  op=row.operator(Tab.bl_idname,text=name,depress=s.tab==name);op.tab=name
 row=self.layout.row();row.enabled=False;row.label(text='Texture Layers')

def draw():
 c=bpy.context;s=state(c)
 if not s or c.region.type!='WINDOW' or c.area not in {s.left,s.shelf,s.bottom} or c.area.type!='VIEW_3D':return
 import xsi_layout as ui
 rect,rounded,poly=ui.gpu_shapes();scale=c.preferences.system.ui_scale or 1;w=c.region.width/scale;h=c.region.height/scale;hits=[]
 font=ui.FONT if ui.FONT is not None and ui.FONT>=0 else 0
 def box(x,y,ww,hh,col):rect(x*scale,(h-y-hh)*scale,(x+ww)*scale,(h-y)*scale,col)
 def text(x,y,value,width=None,col=(.05,.05,.05,1)):
  blf.size(font,12*scale);blf.color(font,*col);blf.disable(font,blf.CLIPPING);value=str(value)
  if width:
   while value and blf.dimensions(font,value)[0]>width*scale:value=value[:-2]+'…' if len(value)>2 else ''
  blf.position(font,x*scale,(h-y-14)*scale,0);blf.draw(font,value)
 def button(x,y,ww,label,key,on=False):
  box(x,y,ww-2,22,(.57,.65,.68,1) if on else (.69,.68,.67,1));box(x,y,ww-2,1,(.85,.84,.83,1));text(x+4,y+3,label,ww-8);hits.append((x,y,x+ww,y+22,key))
 box(0,0,w,h,(.65,.64,.63,1))
 if c.area==s.left:
  button(3,3,70,'Scene','scene',s.lefttab=='Scene');button(75,3,95,'Image Clips','clips',s.lefttab=='Image Clips')
  text(7,32,'Selected Objects' if s.lefttab=='Scene' else 'Scene Image Clips')
  y=58
  if s.lefttab=='Scene':
   for obj in c.selected_objects:
    text(8,y,obj.name,w-12);y+=21
    for slot in obj.material_slots:
     if slot.material:button(19,y,w-23,slot.material.name,('select',slot.material.as_pointer()));y+=24
   if not c.selected_objects:text(8,y,'Selection list is empty',w-12)
  else:
   for image in bpy.data.images:
    if image.source!='VIEWER':text(8,y,image.name,w-12);y+=22
 elif c.area==s.shelf:
  x=3
  for label,key,ww in [('Libraries','libraries',75),('Create','new',60),('Materials','menu',78),(s.filter+' ▾','filter',160),(s.sort+' ▾','sort',165)]:button(x,3,ww,label,key);x+=ww
  button(3,29,145,'Search: '+s.search+('|' if s.searching else ''),'search');button(150,29,28,'×','clear')
  x=185
  for label,key,ww in [('New','new',45),('Duplicate','duplicate',78),('Assign','assign',58),('Get Selected','highlight',95),('Favorite','favorite',70)]:button(x,29,ww,label,key);x+=ww
  button(3,55,48,'All','all',not s.favorite);button(53,55,85,'Favorites','favorites',s.favorite)
  mats=materials(c.scene,s);groups={}
  for m in mats:groups.setdefault(m.library.filepath if m.library else 'DefaultLib',[]).append(m)
  y=84-s.offset
  for group,items in groups.items():
   text(8,y,group+' ('+str(len(items))+')',w-12);y+=24;x=8
   for m in items:
    if x+96>w:x=8;y+=100
    if 80<=y<h:
     key=m.as_pointer();box(x,y,90,91,(.54,.61,.65,1) if key in s.selected else (.68,.67,.66,1))
     # Bounded fallback shaderball: material viewport color, not shader evaluation.
     color=tuple(m.diffuse_color);cx=x+45;cy=y+35
     for radius in range(30,0,-2):
      f=.32+.68*math.sqrt(max(0,1-(radius/31)**2));col=tuple(min(1,v*f) for v in color[:3])+(1,)
      poly([((cx+math.cos(i*math.pi/16)*radius)*scale,(h-cy-math.sin(i*math.pi/16)*radius)*scale) for i in range(32)],col)
     draw_preview(m,x+10,y+2,70,scale,h)
     text(x+4,y+72,m.name,82)
     count=len(users(c.scene,m))
     if count:text(x+66,y+49,'✓✓' if count>1 else '✓')
     hits.append((x,y,x+90,y+91,('select',key)))
    x+=100
   y+=104
  if not mats:text(12,95,'No matching materials')
  s.limit=max(0,y+s.offset-h+15)
 else:
  mat=active(s);text(12,10,s.tab+(' — '+mat.name if mat else ''))
  if not mat:text(12,44,'Selection list is empty')
  elif s.tab=='Who Uses?':
   y=44
   for obj in users(c.scene,mat):button(12,y,w-25,obj.name,('object',obj.name));y+=26
   if y==44:text(12,y,'No objects in this scene use this material')
  elif s.tab=='Image Clips':
   nodes=mat.node_tree.nodes if mat.use_nodes else []
   images=list(dict.fromkeys(n.image for n in nodes if n.type=='TEX_IMAGE' and n.image))
   for i,image in enumerate(images):text(12,44+i*24,image.name,w-24)
   if not images:text(12,44,'No image texture nodes in this material')
 s.hits[c.area.as_pointer()]=hits

class Input(bpy.types.Operator):
 bl_idname='openxsi.material_manager_input';bl_label='Material Manager Input'
 def invoke(self,c,event):self.window=c.window.as_pointer();self.session=state(c).session;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,event):
  s=STATES.get(self.window)
  if not s or s.session is not self.session:return {'FINISHED'}
  area=next((a for a in [s.left,s.shelf,s.bottom] if a.x<=event.mouse_x<a.x+a.width and a.y<=event.mouse_y<a.y+a.height),None)
  if not area or area.type!='VIEW_3D':return {'PASS_THROUGH'}
  region=next((r for r in area.regions if r.type=='WINDOW'),None)
  if not region:return {'PASS_THROUGH'}
  scale=c.preferences.system.ui_scale or 1;x=(event.mouse_x-region.x)/scale;y=(region.y+region.height-event.mouse_y)/scale
  if not (0<=x<=region.width/scale and 0<=y<=region.height/scale):return {'PASS_THROUGH'}
  if s.searching and event.value=='PRESS':
   if event.type in {'RET','NUMPAD_ENTER','ESC'}:s.searching=False
   elif event.type=='BACK_SPACE':s.search=s.search[:-1]
   elif event.unicode:s.search+=event.unicode
   c.area.tag_redraw();return {'RUNNING_MODAL'}
  if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'} and area==s.shelf:
   s.offset=max(0,min(s.limit,s.offset+(55 if event.type=='WHEELDOWNMOUSE' else -55)));c.area.tag_redraw();return {'RUNNING_MODAL'}
  if event.type not in {'LEFTMOUSE','RIGHTMOUSE'} or event.value!='PRESS':return {'PASS_THROUGH'}
  key=next((hit[4] for hit in reversed(s.hits.get(area.as_pointer(),[])) if hit[0]<=x<=hit[2] and hit[1]<=y<=hit[3]),None)
  if isinstance(key,tuple):
   if key[0]=='select':
    mat=next((m for m in bpy.data.materials if m.as_pointer()==key[1]),None)
    if mat:select(s,mat,event.ctrl)
    if event.type=='RIGHTMOUSE':bpy.ops.wm.call_menu(name=Menu.bl_idname)
   elif key[0]=='object':
    obj=c.scene.objects.get(key[1])
    if obj and not obj.hide_get():
     for old in c.selected_objects:old.select_set(False)
     obj.select_set(True);c.view_layer.objects.active=obj
  elif key in {'new','duplicate','assign','highlight','favorite'}:bpy.ops.openxsi.material_manager_action(action=key)
  elif key in {'menu','libraries'}:bpy.ops.wm.call_menu(name=Menu.bl_idname if key=='menu' else 'OPENXSI_MT_material_libraries')
  elif key=='filter':
   values=['All Materials','Used Materials','Unused Materials','Highlighted Materials'];s.filter=values[(values.index(s.filter)+1)%len(values)];s.offset=0
  elif key=='sort':
   values=['Alphabetical','Used + Alphabetical','Reverse Order','Creation Order'];s.sort=values[(values.index(s.sort)+1)%len(values)]
  elif key=='search':s.searching=True
  elif key=='clear':s.search='';s.offset=0
  elif key in {'all','favorites'}:s.favorite=key=='favorites';s.offset=0
  elif key in {'scene','clips'}:s.lefttab='Scene' if key=='scene' else 'Image Clips'
  for a in c.screen.areas:a.tag_redraw()
  return {'RUNNING_MODAL'}

class Libraries(bpy.types.Menu):
 bl_idname='OPENXSI_MT_material_libraries';bl_label='Libraries'
 def draw(self,c):
  self.layout.label(text='DefaultLib — local Blender materials')
  for lib in bpy.data.libraries:self.layout.label(text=lib.filepath)
  self.layout.operator('wm.append',text='Append Materials…')
  self.layout.operator('wm.link',text='Link Materials…')

class Open(bpy.types.Operator):
 bl_idname='openxsi.material_manager';bl_label='Material Manager';bl_description='Material shelf, scene assignments and render tree'
 @classmethod
 def poll(cls,c):return not bpy.app.background and c.window is not None
 def execute(self,c):
  existing=next((s for s in STATES.values() if s.window in list(c.window_manager.windows)),None)
  if PENDING:return {'FINISHED'}
  if existing:self.report({'INFO'},'Material Manager is already open');return {'FINISHED'}
  source=c.window;before={w.as_pointer() for w in c.window_manager.windows}
  source_area=max(c.screen.areas,key=lambda a:a.width*a.height)
  with c.temp_override(area=source_area,region=next(r for r in source_area.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
  new=next((w for w in c.window_manager.windows if w.as_pointer() not in before),None)
  if not new:return {'CANCELLED'}
  PENDING.add(new.as_pointer())
  def split_columns():
   if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
   area=new.screen.areas[0];area.type='VIEW_3D'
   with bpy.context.temp_override(window=new,area=area):bpy.ops.screen.area_split(direction='VERTICAL',factor=.20)
   bpy.app.timers.register(split_rows,first_interval=.3)
  def split_rows():
   if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
   right=max(new.screen.areas,key=lambda a:a.x)
   with bpy.context.temp_override(window=new,area=right):bpy.ops.screen.area_split(direction='HORIZONTAL',factor=.60)
   bpy.app.timers.register(finish,first_interval=.3)
  def finish():
   if new not in list(bpy.context.window_manager.windows) or new.as_pointer() not in PENDING:return None
   attach(new)
  bpy.app.timers.register(split_columns,first_interval=.1)
  return {'FINISHED'}

def attach(window):
 left=min(window.screen.areas,key=lambda a:a.x)
 rights=sorted([a for a in window.screen.areas if a!=left],key=lambda a:a.y);low=rights[0];shelf=rights[-1]
 s=SimpleNamespace(session=object(),window=window,left=left,shelf=shelf,bottom=low,current=0,selected=set(),search='',searching=False,filter='All Materials',sort='Alphabetical',favorite=False,lefttab='Scene',tab='Render Tree',offset=0,limit=0,hits={})
 STATES[window.as_pointer()]=s;PENDING.discard(window.as_pointer())
 for a in [left,shelf]:
  a.type='VIEW_3D';sp=a.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False;sp.show_region_header=False;sp.show_region_tool_header=False
 bottom(s,'Render Tree');sp=low.spaces.active;sp.show_region_toolbar=False;sp.show_region_ui=False
 with bpy.context.temp_override(window=window,area=shelf,region=next(r for r in shelf.regions if r.type=='WINDOW')):bpy.ops.openxsi.material_manager_input('INVOKE_DEFAULT')
 window.screen["openxsi_material_manager"]=True


def cleanup():
 live={w.as_pointer() for w in bpy.context.window_manager.windows}
 PENDING.intersection_update(live)
 if not STATES:PREVIEWS.clear()
 for key in list(STATES):
  if key not in live:STATES.pop(key)
 return 1.
@bpy.app.handlers.persistent
def loaded(_):
 STATES.clear();PENDING.clear();PREVIEWS.clear()
 def resume():
  for window in bpy.context.window_manager.windows:
   if window.screen.get('openxsi_material_manager') and len(window.screen.areas)==3:attach(window)
  return None
 if not bpy.app.background:bpy.app.timers.register(resume,first_interval=.5)

CLASSES=[Action,Name,Menu,Libraries,Tab,Input,Open]
def register():
 global HANDLE
 for cls in CLASSES:bpy.utils.register_class(cls)
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')
 bpy.app.handlers.load_post.append(loaded)
 bpy.types.NODE_HT_header.prepend(tabs);bpy.types.VIEW3D_HT_header.prepend(tabs)
 if not bpy.app.background:bpy.app.timers.register(cleanup,first_interval=1,persistent=True)
 km=bpy.context.window_manager.keyconfigs.addon
 if km:
  for name,space in [('Window','EMPTY'),('3D View','VIEW_3D')]:
   keymap=km.keymaps.new(name=name,space_type=space);key=keymap.keymap_items.new(Open.bl_idname,'SEVEN','PRESS',ctrl=True);KEYS.append((keymap,key))
def unregister():
 global HANDLE
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 if bpy.app.timers.is_registered(cleanup):bpy.app.timers.unregister(cleanup)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 bpy.types.NODE_HT_header.remove(tabs);bpy.types.VIEW3D_HT_header.remove(tabs)
 for km,k in KEYS:km.keymap_items.remove(k)
 KEYS.clear();STATES.clear();PENDING.clear();PREVIEWS.clear()
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

