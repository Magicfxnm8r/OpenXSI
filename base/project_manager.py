"""Native-derived project/scene browser using an OpenXSI-owned registry."""
import os,json
from pathlib import Path
import bpy
from bpy.app.handlers import persistent
import project_store as store
from softimage_scene import OpenScene,OpenSoftimageScene
FOLDERS=store.FOLDERS;REGISTRY_NAME='openxsi-projects.json';MANAGER=None;SYNC=False;LAST_PICK=None;ACTIVE_LABEL=''
NATIVE_USER=Path.home()/'Autodesk/Softimage_2015_SP2/Data/default.xsiprojects'
NATIVE_FACTORY=Path(r'C:\Program Files\Autodesk\Softimage 2015 SP2\Data\factory.xsiprojects')

def registry_path():
 override=os.environ.get('OPENXSI_PROJECT_REGISTRY')
 if override:return Path(override)
 root=Path(__file__).resolve().parent
 base=root.parents[2]/'user-data' if len(root.parents)>2 and root.parents[1].name=='releases' else Path(bpy.utils.user_resource('CONFIG',create=True))/'OpenXSI'
 return base/'projects.json'
def read_projects():return store.read(registry_path())
def write_projects(data):
 global ACTIVE_LABEL
 store.write(registry_path(),data);ACTIVE_LABEL=data.get('labels',{}).get(data['active'],Path(data['active']).name if data['active'] else '')
def scenes_folder(project):
 if not project or not store.valid(project):raise ValueError('Choose an available project folder containing Scenes')
 return Path(project)/'Scenes'
def remember_project(folder):
 data=read_projects();key=store.add(data,folder);data['active']=key;write_projects(data);return key
def create_project(parent,name):return store.create(registry_path(),parent,name)
def seed():
 path=registry_path()
 if path.exists():return
 # Migrate only OpenXSI state or read native lists; never write native resources.
 previous=Path(__file__).resolve().parent.parents[1]/'open-xsi-blender-0.482-scene-renderer-2026-11-12/Open-XSI-Blender-0.482/profile/config'/REGISTRY_NAME
 if previous.is_file():write_projects(store.validate(json.loads(previous.read_text(encoding='utf-8'))));return
 data=store.empty()
 for source,origin in [(NATIVE_USER,'U'),(NATIVE_FACTORY,'F')]:
  if source.is_file():
   for p,label,_ in store.parse_list(source):store.add(data,p,label,origin,require_exists=False)
 if data['projects']:data['default']=data['projects'][0];data['active']=next((p for p in data['projects'] if store.valid(p)),'')
 write_projects(data)
def startup():
 seed();data=read_projects()
 if data['default'] and store.valid(data['default']):data['active']=data['default']
 write_projects(data)

@persistent
def loaded_project(_):
 """Adopt a loaded scene's known project, without touching native project lists."""
 global MANAGER
 MANAGER=None
 try:
  source=bpy.context.scene.get('openxsi_softimage_source','') if bpy.context.scene else ''
  path=Path(source or bpy.data.filepath)
  if not (source or bpy.data.filepath) or path.parent.name.casefold()!='scenes':return
  project=path.parent.parent
  if not store.valid(project):return
  seed();remember_project(project)
 except (OSError,ValueError) as e:print('OpenXSI project could not be adopted: '+str(e))

def register_handlers():
 if not hasattr(bpy.types.WindowManager,'openxsi_project_state'):bpy.types.WindowManager.openxsi_project_state=bpy.props.PointerProperty(type=ManagerState,options={'SKIP_SAVE'})
 if loaded_project not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(loaded_project)
def unregister_handlers():
 global MANAGER
 MANAGER=None
 if hasattr(bpy.types.WindowManager,'openxsi_project_state'):del bpy.types.WindowManager.openxsi_project_state
 if loaded_project in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded_project)

def new_scene(c):
 old=c.scene.as_pointer();window=c.window
 result=bpy.ops.wm.read_homefile('INVOKE_DEFAULT',load_ui=False,use_empty=True)
 def finish(force=False):
  if window not in list(bpy.context.window_manager.windows):return None
  if window.scene.as_pointer()==old and not force:return .25
  with bpy.context.temp_override(window=window):
   s=window.scene;s.frame_start=1;s.frame_end=100;window.view_layer.name='Default_Pass'
   project=read_projects()['active']
   if project:s.render.filepath=str(Path(project)/'Render_Pictures/Untitled_')
   if not any(o.type=='CAMERA' for o in s.objects):__import__('camera_rig').create_default(bpy.context)
   for obj in s.objects:
    if obj.get('openxsi_camera_role'):obj.hide_set(True)
  return None
 if result=={'FINISHED'}:finish(True)
 elif result=={'RUNNING_MODAL'}:
  import time
  deadline=time.monotonic()+300
  def wait():return None if time.monotonic()>deadline else finish()
  bpy.app.timers.register(wait,first_interval=.25,persistent=True)
 return result

def selected(manager):
 return manager.projects[manager.project_index].path if 0<=manager.project_index<len(manager.projects) else ''
def refresh_scenes(manager,c):
 global SYNC
 if SYNC:return
 SYNC=True
 try:
  manager.scenes.clear();row=manager.scenes.add();row.name='New Scene';row.path=''
  for p in store.scenes(selected(manager)):
   row=manager.scenes.add();row.name=p.name;row.path=str(p)
  manager.scene_index=0
 finally:SYNC=False
def scene_selected(manager,c):
 global LAST_PICK
 if SYNC or not 0<=manager.scene_index<len(manager.scenes):return
 import time
 key=(manager.as_pointer(),selected(manager),manager.scenes[manager.scene_index].path)
 if not LAST_PICK or LAST_PICK[0]!=key:LAST_PICK=(key,time.monotonic())
def refresh(manager,c,preserve=True):
 global SYNC
 old=selected(manager) if preserve else '';data=read_projects();paths=list(data['projects'])
 if manager.sort=='NAME':paths.sort(key=lambda p:data['labels'].get(p,Path(p).name).casefold())
 elif manager.sort=='ORIGIN':paths.sort(key=lambda p:(data['origins'].get(p,'U'),data['labels'].get(p,Path(p).name).casefold()))
 if data['default'] in paths:paths.remove(data['default']);paths.insert(0,data['default'])
 SYNC=True
 try:
  manager.projects.clear()
  for path in paths:
   r=manager.projects.add();r.path=path;r.name='['+data['origins'].get(path,'U')+'] '+data['labels'].get(path,Path(path).name);r.available=store.valid(path);r.is_default=path==data['default']
  target=old if old in paths else data['active'];manager.project_index=paths.index(target) if target in paths else 0
 finally:SYNC=False
 refresh_scenes(manager,c)
def notify(c):
 global ACTIVE_LABEL
 data=read_projects();ACTIVE_LABEL=data['labels'].get(data['active'],Path(data['active']).name if data['active'] else '')
 if MANAGER:
  try:refresh(MANAGER,c)
  except ReferenceError:pass
 for w in c.window_manager.windows:
  for a in w.screen.areas:a.tag_redraw()

class ProjectRow(bpy.types.PropertyGroup):
 path:bpy.props.StringProperty();available:bpy.props.BoolProperty();is_default:bpy.props.BoolProperty()
class SceneRow(bpy.types.PropertyGroup):
 path:bpy.props.StringProperty()
class ManagerState(bpy.types.PropertyGroup):
 projects:bpy.props.CollectionProperty(type=ProjectRow);scenes:bpy.props.CollectionProperty(type=SceneRow)
 project_index:bpy.props.IntProperty(update=lambda self,c:refresh_scenes(self,c));scene_index:bpy.props.IntProperty(update=lambda self,c:scene_selected(self,c))
 sort:bpy.props.EnumProperty(name='Sort By',items=[('NONE','(none)',''),('NAME','Name',''),('ORIGIN','Origin','')],update=lambda self,c:refresh(self,c))

class Projects(bpy.types.UIList):
 bl_idname='OPENXSI_UL_projects'
 def draw_item(self,c,l,data,item,icon,active_data,active_propname,index):
  l.label(text=item.name+(' (Invalid)' if not item.available else ''),icon='SOLO_ON' if item.is_default else 'FILE_FOLDER')
class Scenes(bpy.types.UIList):
 bl_idname='OPENXSI_UL_project_scenes'
 def draw_item(self,c,l,data,item,icon,active_data,active_propname,index):
  op=l.operator('openxsi.project_scene_pick',text=item.name,emboss=False,icon='FILE_BLEND' if item.path.endswith('.blend') else 'FILE_NEW' if not item.path else 'FILE');op.index=index

class ScenePick(bpy.types.Operator):
 bl_idname='openxsi.project_scene_pick';bl_label='Select Scene'
 index:bpy.props.IntProperty()
 def invoke(self,c,e):
  global LAST_PICK
  if e.value=='DOUBLE_CLICK' or getattr(e,'prev_value','')=='DOUBLE_CLICK':
   m=MANAGER
   if m is None or not 0<=self.index<len(m.scenes):return {'CANCELLED'}
   m.scene_index=self.index;LAST_PICK=None
   return bpy.ops.openxsi.project_action('INVOKE_DEFAULT',action='OPEN',project=selected(m),scene=m.scenes[self.index].path)
  return self.execute(c)
 def execute(self,c):
  global LAST_PICK
  import time
  m=MANAGER
  if m is None or not 0<=self.index<len(m.scenes):return {'CANCELLED'}
  path=m.scenes[self.index].path;project=selected(m);now=time.monotonic();key=(m.as_pointer(),project,path)
  previous=LAST_PICK;m.scene_index=self.index;double=previous and previous[0]==key and .03<now-previous[1]<.5;LAST_PICK=(key,now)
  if double:
   LAST_PICK=None;return bpy.ops.openxsi.project_action('INVOKE_DEFAULT',action='OPEN',project=project,scene=path)
  return {'FINISHED'}

class ProjectFolder(bpy.types.Operator):
 bl_idname='openxsi.project_folder';bl_label='Project Folder'
 create:bpy.props.BoolProperty(default=False);directory:bpy.props.StringProperty(name='Location',subtype='DIR_PATH');name:bpy.props.StringProperty(name='Project Name')
 def invoke(self,c,e):
  if not self.directory:self.directory=str(Path.home())
  return c.window_manager.invoke_props_dialog(self,width=460)
 def draw(self,c):
  self.layout.prop(self,'directory',text='Create In' if self.create else 'Project Folder')
  if self.create:self.layout.prop(self,'name')
 def execute(self,c):
  try:
   if not self.directory.strip():raise ValueError('Choose a project location')
   seed();root=create_project(Path(bpy.path.abspath(self.directory)),self.name) if self.create else remember_project(Path(bpy.path.abspath(self.directory)));notify(c);self.report({'INFO'},'Active project: '+Path(root).name)
  except (OSError,ValueError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class ProjectAction(bpy.types.Operator):
 bl_idname='openxsi.project_action';bl_label='Project Action'
 action:bpy.props.EnumProperty(items=[(k,v,'') for k,v in [('ACTIVATE','Set Active Project'),('DEFAULT','Set as Default'),('FORGET','Remove from List'),('CLEAR','Clear List'),('DELETE','Delete Project'),('DELETE_SCENE','Delete Scene'),('NEW','New Scene'),('OPEN','Open Scene'),('SAVE','Save Scene As'),('HELP','Help')]])
 project:bpy.props.StringProperty();scene:bpy.props.StringProperty(subtype='FILE_PATH')
 def invoke(self,c,e):
  if self.action in {'CLEAR','DELETE','DELETE_SCENE'}:return c.window_manager.invoke_props_dialog(self,width=520)
  return self.execute(c)
 def draw(self,c):
  self.layout.label(text={'CLEAR':'Remove all entries from OpenXSI list? Files are kept.','DELETE':'Move this project into its parent .OpenXSI-Trash folder?','DELETE_SCENE':'Move this scene into Scenes/.OpenXSI-Trash?'}[self.action])
  if self.action!='CLEAR':self.layout.label(text=self.scene or self.project)
 def execute(self,c):
  try:
   seed();d=read_projects();a=self.action
   if a=='HELP':
    p=Path(r'D:\My Documents\Softimage_Docs\softimage_2015_offline_help_enu\userguide\files\projectmanager504.htm')
    if not p.is_file():raise ValueError('Installed Softimage Project Manager reference was not found')
    return bpy.ops.wm.url_open(url=p.as_uri())
   if a=='CLEAR':d=store.empty();write_projects(d)
   elif a=='FORGET':store.forget(d,self.project);write_projects(d)
   elif a=='DELETE':self.report({'INFO'},'Recover project from: '+str(store.trash_project(registry_path(),self.project,bpy.data.filepath)))
   elif a=='DELETE_SCENE':self.report({'INFO'},'Recover scene from: '+str(store.trash_scene(self.project,self.scene,bpy.data.filepath)))
   else:
    if self.project not in d['projects']:raise ValueError('Choose a listed project')
    folder=scenes_folder(self.project)
    if a in {'ACTIVATE','DEFAULT'}:
     d['active' if a=='ACTIVATE' else 'default']=self.project;write_projects(d)
    elif a=='SAVE':return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT',filepath=str(folder/(Path(bpy.data.filepath).name or 'Untitled.blend')),check_existing=True)
    elif a in {'OPEN','NEW'}:
     if a=='OPEN' and self.scene:
      path=Path(self.scene).resolve()
      if path not in [p.resolve() for p in store.scenes(self.project)]:raise ValueError('Choose a scene from the selected project')
     d['active']=self.project;write_projects(d)
     if a=='NEW' or not self.scene:return new_scene(c)
     return open_scene(c,self.scene)
   notify(c)
  except (OSError,ValueError,RuntimeError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

def open_scene(c,path):return bpy.ops.openxsi.open_scene('EXEC_DEFAULT',filepath=path)

class ProjectListFile(bpy.types.Operator):
 bl_idname='openxsi.project_list_file';bl_label='Project List'
 action:bpy.props.EnumProperty(items=[('IMPORT','Import List',''),('EXPORT','Export List',''),('SCAN','Scan Disk','')]);filepath:bpy.props.StringProperty(subtype='FILE_PATH');directory:bpy.props.StringProperty(subtype='DIR_PATH');filter_glob:bpy.props.StringProperty(default='*.xsiprojects;*.json',options={'HIDDEN'});check_existing:bpy.props.BoolProperty(default=True,options={'HIDDEN'})
 def invoke(self,c,e):
  if self.action=='SCAN':return c.window_manager.invoke_props_dialog(self,width=520)
  if self.action=='EXPORT' and not self.filepath:self.filepath='OpenXSI.xsiprojects'
  c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
 def draw(self,c):
  if self.action=='SCAN':self.layout.prop(self,'directory',text='Scan Folder');self.layout.label(text='Find projects with Scenes and system folders (up to 8 levels).')
 def execute(self,c):
  try:
   seed()
   if self.action=='SCAN' and not self.directory.strip() or self.action!='SCAN' and not self.filepath.strip():raise ValueError('Choose a folder or list file first')
   if self.action=='SCAN':count,limited=store.scan(registry_path(),bpy.path.abspath(self.directory));self.report({'INFO'},str(count)+' projects added'+('; scan limit reached' if limited else ''))
   elif self.action=='IMPORT':count=store.merge(registry_path(),bpy.path.abspath(self.filepath));self.report({'INFO'},str(count)+' projects added')
   else:store.export(registry_path(),bpy.path.abspath(self.filepath));self.report({'INFO'},'Project list exported')
   notify(c)
  except (OSError,ValueError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class ProjectSave(bpy.types.Operator):
 bl_idname='openxsi.project_save';bl_label='Save Scene'
 save_as:bpy.props.BoolProperty(default=False)
 def invoke(self,c,e):return self.execute(c)
 def execute(self,c):
  if bpy.data.filepath and not self.save_as:return bpy.ops.wm.save_mainfile('INVOKE_DEFAULT')
  try:
   seed();d=read_projects();folder=scenes_folder(d['active'])
  except (ValueError,OSError):folder=Path.home()
  return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT',filepath=str(folder/(Path(bpy.data.filepath).name or 'Untitled.blend')),check_existing=True)

class ProjectManager(bpy.types.Operator):
 bl_idname='openxsi.project_manager';bl_label='Project Manager'
 def invoke(self,c,e):
  global MANAGER,LAST_PICK
  MANAGER=c.window_manager.openxsi_project_state
  try:seed();refresh(MANAGER,c,False)
  except (ValueError,OSError) as err:self.report({'ERROR'},str(err));return {'CANCELLED'}
  LAST_PICK=None;return c.window_manager.invoke_props_dialog(self,width=840,confirm_text='Close')
 def draw(self,c):
  m=c.window_manager.openxsi_project_state;l=self.layout;l.operator_context='INVOKE_DEFAULT';banner=l.box();banner.label(text='OpenXSI  |  Project Manager',icon='FILE_FOLDER');d=read_projects();project=selected(m);scene=m.scenes[m.scene_index].path if 0<=m.scene_index<len(m.scenes) else ''
  row=l.row();left=row.column();left.ui_units_x=23;left.label(text='Select a Project:');left.template_list('OPENXSI_UL_projects','',m,'projects',m,'project_index',rows=15);left.prop(m,'sort')
  mid=row.column();mid.ui_units_x=18;mid.label(text='')
  mid.operator('openxsi.project_folder',text='New Project...').create=True
  def action(layout,code,text,enabled=True):
   r=layout.row();r.enabled=enabled;o=r.operator('openxsi.project_action',text=text);o.action=code;o.project=project;o.scene=scene
  good=bool(project and store.valid(project));action(mid,'DEFAULT','Set as Default',good);action(mid,'ACTIVATE','Set Active Project',good)
  box=mid.box();box.label(text='Project List');box.operator('openxsi.project_folder',text='Add Project...').create=False;action(box,'FORGET','Remove from List',bool(project));box.operator('openxsi.project_list_file',text='Scan Disk').action='SCAN';action(box,'CLEAR','Clear List',bool(d['projects']));box.operator('openxsi.project_list_file',text='Import List...').action='IMPORT';box.operator('openxsi.project_list_file',text='Export List...').action='EXPORT'
  action(mid,'DELETE','Delete Project',good and project not in {d['active'],d['default']})
  right=row.column();right.ui_units_x=25;right.label(text='Select Scene:');right.template_list('OPENXSI_UL_project_scenes','',m,'scenes',m,'scene_index',rows=15)
  buttons=row.column();buttons.ui_units_x=13;buttons.label(text='');action(buttons,'NEW','New Scene',good);action(buttons,'OPEN','Open Scene',good);action(buttons,'DELETE_SCENE','Delete',good and bool(scene));action(buttons,'SAVE','Save Scene As...',good);action(buttons,'HELP','Help')
  l.label(text='Project Path: '+project);l.label(text='Active: '+(Path(d['active']).name if d['active'] else '(none)')+'   |   Default: '+(Path(d['default']).name if d['default'] else '(none)'))
 def execute(self,c):
  global MANAGER
  MANAGER=None;return {'FINISHED'}
 def cancel(self,c):
  global MANAGER
  MANAGER=None

CLASSES=(OpenScene,OpenSoftimageScene,ProjectRow,SceneRow,ManagerState,Projects,Scenes,ScenePick,ProjectFolder,ProjectAction,ProjectListFile,ProjectSave,ProjectManager)

