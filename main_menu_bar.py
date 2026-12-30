"""Main-bar controls from the installed Softimage guide; bounded host mappings."""
import bpy,sys,json
from bpy.app.handlers import persistent
KEYS=[];HISTORY=[];KNOWN=set();BUSY=False;OPTIONS_DRAWS=0;PREVIOUS_SEARCH=None
MODES=[('MODELING','Modeling Construction Mode','Modeling'),('SHAPE','Shape Modeling Construction Mode','Shape Modeling'),('ANIMATION','Animation Construction Mode','Animation'),('SECONDARY','Secondary Shape Modeling Construction Mode','Secondary Shape Modeling')]
STANDARD_MENUS=('File','Edit','View','Display','Window','Help')
TOOLBAR_MENUS=('Model','Animate','Render','ICE','Simulate','Hair','Face Robot')

def draw(layout,c):
 """One complete main bar for each of the six workflow interfaces."""
 import menu_system
 for name in STANDARD_MENUS:
  layout.menu('OPENXSI_MT_window' if name=='Window' else menu_system.MENU_IDS[name],text=name)
 layout.separator()
 if c.window_manager.openxsi_bar_toolbars:
  for name in TOOLBAR_MENUS:layout.menu(menu_system.MENU_IDS[name],text=name)
 controls(layout,c)
 layout.menu('OPENXSI_MT_mainbar_options',text='',icon='DOWNARROW_HLT')

def widths(c):
 width=c.window.width/(c.preferences.system.ui_scale or 1)
 # Keep the menu groups and each control reachable on smaller main windows.
 return (12,9,10) if width>=1450 else (8,6,6) if width>=1150 else (7,5,5)

class RestoreBar(bpy.types.Operator):
 bl_idname='openxsi.restore_mainbar';bl_label='Show Complete Main Menu Bar'
 bl_description='Show toolbar menus, construction mode, render pass and Quick Filter across all six main interfaces'
 def execute(self,c):
  for name in ['toolbars','construction','pass','filter']:setattr(c.window_manager,'openxsi_bar_'+name,True)
  redraw(c);return {'FINISHED'}

def main_context(c):
 import xsi_layout
 w=c.window
 if c.screen.get('openxsi_floating_menu') or c.screen.get('openxsi_scene_search'):
  ptr=c.screen.get('openxsi_menu_owner','')
  w=next((w for w in c.window_manager.windows if str(w.as_pointer())==ptr),None)
 if not w:return None,None
 with c.temp_override(window=w):a=xsi_layout.target_view(bpy.context)
 return w,a

def redraw(c):
 for w in c.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()

def choose_name(c,name):
 obj=c.scene.objects.get(name)
 if not obj:return False
 if c.object and c.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
 __import__('viewport_behavior').select_logical(c,[obj],obj)
 c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False;c.scene.openxsi_active_filter='OBJECT'
 if name in HISTORY:HISTORY.remove(name)
 HISTORY.insert(0,name);del HISTORY[12:];redraw(c);return True

def query_changed(wm,c):
 if c and wm.openxsi_quick_filter in c.scene.objects:choose_name(c,wm.openxsi_quick_filter)

class PolygonMode(bpy.types.Operator):
 bl_idname='openxsi.polygon_mode';bl_label='Polygon Selection';bl_options={'REGISTER','UNDO'}
 @classmethod
 def poll(cls,c):return bool(c.object and c.object.type=='MESH' and c.mode in {'OBJECT','EDIT_MESH'})
 def execute(self,c):
  __import__('right_panel').choose_selection_mode(c,'FACE');return {'FINISHED'}

class QuickClear(bpy.types.Operator):
 bl_idname='openxsi.quick_filter_clear';bl_label='Clear Quick Filter'
 def execute(self,c):c.window_manager.openxsi_quick_filter='';redraw(c);return {'FINISHED'}

class Recall(bpy.types.Operator):
 bl_idname='openxsi.quick_filter_recall';bl_label='Recall Search'
 name:bpy.props.StringProperty()
 def execute(self,c):c.window_manager.openxsi_quick_filter=self.name;return {'FINISHED'}

class Recent(bpy.types.Menu):
 bl_idname='OPENXSI_MT_filter_recent';bl_label='Recent Searches'
 def draw(self,c):
  for name in HISTORY:self.layout.operator('openxsi.quick_filter_recall',text=name).name=name
  if not HISTORY:self.layout.label(text='No recent searches')

class Options(bpy.types.Menu):
 bl_idname='OPENXSI_MT_mainbar_options';bl_label='Main Menu Bar'
 def draw(self,c):
  global OPTIONS_DRAWS
  OPTIONS_DRAWS+=1
  for prop,label in [('openxsi_bar_toolbars','Toolbar Menus'),('openxsi_bar_construction','Construction Mode'),('openxsi_bar_pass','Render Pass'),('openxsi_bar_filter','Quick Filter')]:self.layout.prop(c.window_manager,prop,text=label)
  self.layout.operator('openxsi.project_data_preferences',text='Modeling Preferences...').section='MODELING'
  self.layout.separator();self.layout.operator('openxsi.restore_mainbar')

class BarOptions(bpy.types.Operator):
 bl_idname='openxsi.mainbar_options';bl_label='Main Menu Bar Options'
 @classmethod
 def poll(cls,c):return bool(c.area and c.area.type=='TOPBAR')
 def execute(self,c):bpy.ops.wm.call_menu(name='OPENXSI_MT_mainbar_options');return {'FINISHED'}

class SceneSearch(bpy.types.Operator):
 bl_idname='openxsi.scene_search';bl_label='Scene Search'
 def execute(self,c):
  w,a=main_context(c)
  if not a:return {'CANCELLED'}
  before={w.as_pointer() for w in c.window_manager.windows};native=__import__('sphere_window').native_windows()
  with c.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
  new=next(w for w in c.window_manager.windows if w.as_pointer() not in before);screen=new.screen
  for k in list(screen.keys()):
   if k.startswith('openxsi_'):del screen[k]
  screen['openxsi_scene_search']=True;screen['openxsi_menu_owner']=str(w.as_pointer());area=screen.areas[0]
  with c.temp_override(window=new,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
   bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT');state=__import__('xsi_explorer').state(area);state.find=c.window_manager.openxsi_quick_filter;state.finding=True
  size_window(native,'Scene Search',750,520)
  return {'FINISHED'}

def size_window(before,title,width,height):
 handles=__import__('sphere_window').native_windows()-before
 if sys.platform=='win32' and len(handles)==1:
  import window_chrome
  ct,wt,user,dwm,callback=window_chrome._api();handle=next(iter(handles));user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT];user.SetWindowTextW.argtypes=[wt.HWND,wt.LPCWSTR];rc=wt.RECT();user.GetWindowRect(handle,ct.byref(rc));user.SetWindowTextW(handle,title)
  try:
   import window_geometry as wg
   wg.apply_and_track(f'ToolWindow:{title}',handle,default_w=width,default_h=height)
  except Exception:
   user.SetWindowPos(handle,None,rc.left,rc.top,width,height,0x0004|0x0010)

@persistent
def baseline(*_):
 KNOWN.clear()
 for o in bpy.data.objects:
  for m in o.modifiers:KNOWN.add(m.as_pointer())

@persistent
def tag_modifiers(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for scene in bpy.data.scenes:
   for obj in scene.objects:
    for mod in list(obj.modifiers):
     ptr=mod.as_pointer()
     if ptr in KNOWN:continue
     KNOWN.add(ptr)
     # Undo/load restores authored regions. Do not retag restored operators
     # with the current mode merely because their runtime pointers changed.
     if str(mod.persistent_uid) in json.loads(obj.get('ox_region_uids','{}')):continue
     if not obj.library:
      __import__('construction_modes').tag_new(obj,mod,scene.openxsi_construction_mode,scene)
 finally:BUSY=False

_PASS_ENUM_CACHE=[]

def _pass_enum_items(self,c):
 global _PASS_ENUM_CACHE
 sc=self if isinstance(self,bpy.types.Scene) else (c.scene if c else bpy.context.scene)
 items=[(vl.name,vl.name,f'Switch active render pass to {vl.name}','RENDERLAYERS',i) for i,vl in enumerate(sc.view_layers)]
 items.append(('__EDIT__','Edit Current Pass...','Open Render Pass Options','PREFERENCES',len(items)))
 items.append(('__DUP__','Duplicate Current Pass...','Create a new render pass','DUPLICATE',len(items)))
 _PASS_ENUM_CACHE=items
 return items

def _pass_enum_get(self):
 c=bpy.context
 cur=c.view_layer.name if (c and c.view_layer) else ''
 for i,vl in enumerate(self.view_layers):
  if vl.name==cur:return i
 return 0

def _pass_enum_set(self,val):
 layers=list(self.view_layers)
 if 0<=val<len(layers):
  name=layers[val].name
  try:__import__('pass_manager').activate(bpy.context,name)
  except Exception:pass
 elif val==len(layers):
  bpy.app.timers.register(lambda:(bpy.ops.openxsi.pass_settings('INVOKE_DEFAULT'),None)[1],first_interval=0.01)
 elif val==len(layers)+1:
  bpy.app.timers.register(lambda:(bpy.ops.openxsi.pass_new('INVOKE_DEFAULT'),None)[1],first_interval=0.01)

def controls(layout,c):
 wm=c.window_manager
 construction,render_pass,quick_filter=widths(c)
 if wm.openxsi_bar_construction:
  row=layout.row(align=True);row.ui_units_x=construction;row.prop(c.scene,'openxsi_construction_mode',text='')
  if __import__('construction_modes').draft(c.object):row.operator('openxsi.region_edit',text='',icon='LOOP_BACK').action='CANCEL'
  if c.scene.openxsi_construction_notice:row.label(text=c.scene.openxsi_construction_notice,icon='ERROR')
 if wm.openxsi_bar_pass:
  row=layout.row(align=True);row.ui_units_x=render_pass;row.prop(c.scene,'openxsi_active_pass',text='',icon='RENDERLAYERS')
 if wm.openxsi_bar_filter:
  row=layout.row(align=True);field=row.row(align=True);field.ui_units_x=quick_filter;field.prop_search(wm,'openxsi_quick_filter',c.scene,'objects',text='',icon='VIEWZOOM');row.menu('OPENXSI_MT_filter_recent',text='',icon='DOWNARROW_HLT');row.operator('openxsi.quick_filter_clear',text='C');row.operator('openxsi.scene_search',text='…')

CLASSES=[PolygonMode,QuickClear,Recall,Recent,Options,BarOptions,SceneSearch,RestoreBar]
def register():
 global PREVIOUS_SEARCH
 for cls in CLASSES:bpy.utils.register_class(cls)
 bpy.types.Scene.openxsi_construction_mode=bpy.props.EnumProperty(name='Construction Mode',items=MODES,default='MODELING',update=__import__('construction_modes').mode_changed)
 bpy.types.Scene.openxsi_active_pass=bpy.props.EnumProperty(name='Render Pass',items=_pass_enum_items,get=_pass_enum_get,set=_pass_enum_set)
 for name in ['toolbars','construction','pass','filter']:setattr(bpy.types.WindowManager,'openxsi_bar_'+name,bpy.props.BoolProperty(default=True,options={'SKIP_SAVE'}))
 bpy.types.WindowManager.openxsi_quick_filter=bpy.props.StringProperty(name='Quick Filter',description='Find scene objects by name',update=query_changed,options={'SKIP_SAVE'})
 kc=bpy.context.window_manager.keyconfigs.addon
 if kc:
  for name,space in [('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY')]:
   km=kc.keymaps.new(name=name,space_type=space);k=km.keymap_items.new('openxsi.polygon_mode','U','PRESS',head=True);KEYS.append((km,k))
   k=km.keymap_items.new('openxsi.scene_search','F','PRESS',ctrl=True,head=True);KEYS.append((km,k))
  km=kc.keymaps.new(name='Top Bar',space_type='TOPBAR',region_type='HEADER');k=km.keymap_items.new('wm.call_menu','RIGHTMOUSE','PRESS',head=True);k.properties.name='OPENXSI_MT_mainbar_options';KEYS.append((km,k))
  for name in ['Screen','Region Context Menu']:
   km=kc.keymaps.new(name=name,space_type='EMPTY',region_type='WINDOW');k=km.keymap_items.new('openxsi.mainbar_options','RIGHTMOUSE','PRESS',head=True);KEYS.append((km,k))
 baseline();bpy.app.handlers.depsgraph_update_post.append(tag_modifiers);bpy.app.handlers.load_post.append(baseline)
 import menu_system
 PREVIOUS_SEARCH=menu_system.COMMANDS.get('View/General/Scene Search');menu_system.COMMANDS['View/General/Scene Search']=('openxsi.scene_search',{})
 __import__('floating_menus').register()
 __import__('construction_modes').register()
def unregister():
 __import__('construction_modes').unregister()
 import menu_system
 if PREVIOUS_SEARCH is not None:menu_system.COMMANDS['View/General/Scene Search']=PREVIOUS_SEARCH
 __import__('floating_menus').unregister()
 for handler,fn in [(bpy.app.handlers.depsgraph_update_post,tag_modifiers),(bpy.app.handlers.load_post,baseline)]:
  if fn in handler:handler.remove(fn)
 for km,k in KEYS:km.keymap_items.remove(k)
 KEYS.clear();HISTORY.clear();KNOWN.clear()
 for name in ['toolbars','construction','pass','filter']:delattr(bpy.types.WindowManager,'openxsi_bar_'+name)
 del bpy.types.WindowManager.openxsi_quick_filter;del bpy.types.Scene.openxsi_construction_mode;del bpy.types.Scene.openxsi_active_pass
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)





