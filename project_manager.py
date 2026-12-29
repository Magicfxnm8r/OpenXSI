"""Native-derived project/scene browser using an OpenXSI-owned registry."""
import os,json
from pathlib import Path
import bpy
from bpy.app.handlers import persistent
import project_add_policy as add_policy
import project_store as store
import project_list_sync as list_sync
LIST_WARNING=''
EXPORT_SUSPENDED=False
NEW_GENERATION=0
from softimage_scene import OpenScene,OpenSoftimageScene,ConfirmSceneImport,SaveBeforeImport,SaveImportedProjectScene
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
def sync_export():
 global LIST_WARNING
 if EXPORT_SUSPENDED:return
 try:list_sync.export_if_changed(registry_path());LIST_WARNING=''
 except (OSError,ValueError) as exc:LIST_WARNING='Project list export failed: '+str(exc);print(LIST_WARNING)

def write_projects(data):
 global ACTIVE_LABEL
 store.write(registry_path(),data);ACTIVE_LABEL=data.get('labels',{}).get(data['active'],Path(data['active']).name if data['active'] else '')
 sync_export()
def scenes_folder(project):
 if not project or not store.valid(project):raise ValueError('Choose an available project folder containing Scenes')
 root=Path(project);return root/'Scenes' if (root/'Scenes').is_dir() else root
def remember_project(folder):
 data=read_projects();key=store.add(data,folder);data['active']=key;write_projects(data)
 __import__('native_project_bridge').sync_active(key)
 return key
def create_project(parent,name):return store.create(registry_path(),parent,name)


def render_pictures_dir(project=None,create=False):
 """Resolve the active/scene project's Softimage Render_Pictures directory."""
 target=Path(project).resolve() if project else None
 if target is None and bpy.data.filepath:
  p=Path(bpy.data.filepath).resolve()
  if p.parent.name.casefold()=='scenes' and store.valid(p.parent.parent):
   target=p.parent.parent
  else:
   for par in p.parents:
    if (par/'.blender_project').is_dir():
     target=par;break
 if target is None:
  try:
   active=read_projects().get('active','')
   if active and store.valid(active):target=Path(active).resolve()
  except (OSError,ValueError):pass
 if target is None:
  nroot=__import__('native_project_bridge').native_root()
  if nroot is not None:target=nroot
 if target is None:return None
 rp=target/'Render_Pictures'
 if create:
  try:rp.mkdir(parents=True,exist_ok=True)
  except OSError:pass
 return rp


def apply_project_render_paths(scene,project):
 """Point scene render output and pass output paths to <project>/Render_Pictures."""
 rp=render_pictures_dir(project,create=True)
 if rp is None or scene is None:return None
 stem=Path(bpy.data.filepath).stem if bpy.data.filepath else 'Untitled'
 scene.render.filepath=str(rp/(stem+'_'))
 if hasattr(scene,'openxsi_passes'):
  for p in scene.openxsi_passes:
   cur=str(getattr(p,'output_path','') or '')
   if not cur or 'converted-scenes' in cur.lower() or Path(cur).parent.name.lower()=='renders':
    p.output_path=str(rp/(p.name+'_Main_'))
 return rp
def seed():
 path=registry_path()
 if path.exists():return
 # Migrate only OpenXSI state or read native lists; never write native resources.
 previous=Path(__file__).resolve().parent.parents[1]/'open-xsi-blender-0.482-scene-renderer-2026-11-12/Open-XSI-Blender-0.482/profile/config'/REGISTRY_NAME
 if previous.is_file():write_projects(store.validate(json.loads(previous.read_text(encoding='utf-8'))));return
 data=store.empty()
 for source,origin in [(NATIVE_USER,'U'),(NATIVE_FACTORY,'F')]:
  try:
   if source.is_file():
    for p,label,_ in store.parse_list(source):store.add(data,p,label,origin,require_exists=False)
  except (OSError,ValueError):
   pass
 if data['projects']:data['default']=data['projects'][0];data['active']=next((p for p in data['projects'] if store.valid(p)),'')
 write_projects(data)
def startup():
 global LIST_WARNING,EXPORT_SUSPENDED
 EXPORT_SUSPENDED=True
 try:
  seed()
  try:LIST_WARNING='; '.join(list_sync.startup(registry_path()))
  except (OSError,ValueError) as exc:LIST_WARNING='Project list import failed: '+str(exc)
  warning=LIST_WARNING;data=read_projects()
  if data['default'] and store.valid(data['default']):data['active']=data['default']
 finally:EXPORT_SUSPENDED=False
 write_projects(data)
 if data.get('active'):__import__('native_project_bridge').sync_active(data['active'])
 if warning:LIST_WARNING=warning;print(warning)


def policy_path():return registry_path().with_name('project-manager-settings.json')
def scene_identity():
 scene=bpy.context.scene
 return (bpy.data.filepath,str(scene.get('openxsi_softimage_source','')) if scene else '',scene.as_pointer() if scene else 0)
def scene_project():
 identity=scene_identity()
 for filename in (identity[0],identity[1]):
  if not filename:continue
  path=Path(filename).resolve()
  if path.parent.name.casefold()=='scenes' and store.valid(path.parent.parent):return path.parent.parent
  for parent in path.parents:
   if (parent/'.blender_project').is_dir():return parent
 return None

def adopt_loaded(project,prompt=True):
 seed();data=read_projects();key=store.canonical(project);known=any(p.casefold()==key.casefold() for p in data['projects']);result=add_policy.decision(known,add_policy.read(policy_path()))
 if result in {'ACTIVATE','ADD'}:remember_project(project)
 elif result=='ASK' and prompt and not bpy.app.background:
  identity=scene_identity()
  def ask():
   if scene_identity()!=identity:return None
   mode=add_policy.read(policy_path())
   if mode=='ADD':remember_project(project);return None
   if mode=='NEVER':return None
   window=next((w for w in bpy.context.window_manager.windows if any(a.type=='VIEW_3D' for a in w.screen.areas)),None)
   if window:
    area=next(a for a in window.screen.areas if a.type=='VIEW_3D')
    with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.project_add_question('INVOKE_DEFAULT',project=key)
   return None
  bpy.app.timers.register(ask,first_interval=.3)
 return result

class DataPreferences(bpy.types.Operator):
 bl_idname='openxsi.project_data_preferences';bl_label='OpenXSI Preferences'
 mode:bpy.props.EnumProperty(name='Add new projects to the project list',items=add_policy.MODES,default='ADD')
 section:bpy.props.EnumProperty(name='Category',items=[('DATA','Data Management',''),('MODELING','Modeling','')],default='DATA')
 auto_sources:bpy.props.BoolProperty(name='Import List Directories at Startup')
 user_lists:bpy.props.StringProperty(name='User Data',subtype='DIR_PATH')
 workgroup_lists:bpy.props.StringProperty(name='Workgroup Data',subtype='DIR_PATH')
 factory_lists:bpy.props.StringProperty(name='Factory Data',subtype='DIR_PATH')
 auto_import:bpy.props.BoolProperty(name='Enable Auto-Import')
 auto_export:bpy.props.BoolProperty(name='Enable Auto-Export')
 list_file:bpy.props.StringProperty(name='Auto Import/Export file',subtype='FILE_PATH')
 auto_update:bpy.props.BoolProperty(name='Construction Mode - Enable Auto Update',default=True)
 def invoke(self,c,e):
  try:
   self.mode=add_policy.read(policy_path());self.auto_update=__import__('modeling_preferences').read();cfg=list_sync.read(registry_path());self.auto_import=cfg['auto_import'];self.auto_export=cfg['auto_export'];self.list_file=cfg['file'];self.auto_sources=cfg.get('auto_sources',False);sources=cfg.get('source_dirs',{});self.user_lists=sources.get('U','');self.workgroup_lists=sources.get('W','');self.factory_lists=sources.get('F','')
  except (OSError,ValueError) as err:self.report({'ERROR'},str(err));return {'CANCELLED'}
  return c.window_manager.invoke_props_dialog(self,width=540,confirm_text='Save Preferences')
 def draw(self,c):
  self.layout.prop(self,'section',expand=True)
  if self.section=='MODELING':
   self.layout.label(text='Modeling Preferences');self.layout.prop(self,'auto_update');self.layout.label(text='Update construction mode after topology, shapes and confirmed envelopes.');return
  self.layout.label(text='Data Management');self.layout.label(text='When opening a scene from an unlisted project:');self.layout.prop(self,'mode',text='');self.layout.label(text='Saved separately from scenes and the project list.');
  box=self.layout.box();box.label(text='Project Lists');box.prop(self,'auto_import');box.prop(self,'auto_export');box.prop(self,'list_file');box.label(text='Import at startup; export when the project list changes.')
  sources=self.layout.box();sources.prop(self,'auto_sources');sources.prop(self,'user_lists');sources.prop(self,'workgroup_lists');sources.prop(self,'factory_lists')
  self.layout.operator('screen.userpref_show',text='Other Blender Preferences...')
 def execute(self,c):
  try:
   if self.section=='MODELING':__import__('modeling_preferences').write(self.auto_update)
   else:
    list_sync.write(registry_path(),{'auto_import':self.auto_import,'auto_export':self.auto_export,'file':bpy.path.abspath(self.list_file) if self.list_file else '', 'auto_sources':self.auto_sources,'source_dirs':{key:bpy.path.abspath(value) if value else '' for key,value in [('U',self.user_lists),('W',self.workgroup_lists),('F',self.factory_lists)]}});add_policy.write(policy_path(),self.mode);sync_export()
  except (OSError,ValueError) as err:self.report({'ERROR'},str(err));return {'CANCELLED'}
  return {'FINISHED'}

class AddQuestion(bpy.types.Operator):
 bl_idname='openxsi.project_add_question';bl_label='Add Project to List?'
 project:bpy.props.StringProperty();identity=None
 def invoke(self,c,e):
  self.identity=scene_identity();return c.window_manager.invoke_props_dialog(self,width=540,confirm_text='Add Project')
 def draw(self,c):
  self.layout.label(text='Add this scene\'s project to the project list?');self.layout.label(text=self.project);self.layout.label(text='Cancel leaves the scene open without adding its project.')
 def execute(self,c):
  if self.identity is not None and self.identity!=scene_identity():self.report({'WARNING'},'The open scene changed; project was not added');return {'CANCELLED'}
  current=scene_project()
  if current is None or store.canonical(current)!=self.project:self.report({'WARNING'},'This project is no longer the open scene project');return {'CANCELLED'}
  try:remember_project(current);notify(c)
  except (OSError,ValueError) as err:self.report({'ERROR'},str(err));return {'CANCELLED'}
  return {'FINISHED'}

@persistent
def loaded_project(*_):
 """Adopt a loaded scene's known project, without touching native project lists."""
 global MANAGER
 MANAGER=None
 try:
  project=scene_project()
  if project is not None:adopt_loaded(project)
 except (OSError,ValueError) as e:print('OpenXSI project could not be adopted: '+str(e))

@persistent
def saved_project(*_):
 try:
  project=scene_project()
  if project is not None:adopt_loaded(project);notify(bpy.context)
 except (OSError,ValueError,ReferenceError) as exc:print('Saved scene project could not be adopted: '+str(exc))


def register_handlers():
 __import__('project_manager_window').register()
 if not hasattr(bpy.types.WindowManager,'openxsi_project_state'):bpy.types.WindowManager.openxsi_project_state=bpy.props.PointerProperty(type=ManagerState,options={'SKIP_SAVE'})
 if loaded_project not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(loaded_project)
 if saved_project not in bpy.app.handlers.save_post:bpy.app.handlers.save_post.append(saved_project)
 __import__('menu_system').COMMANDS['File/Preferences...']=('openxsi.project_data_preferences',{})
def unregister_handlers():
 __import__('project_manager_window').unregister()
 global MANAGER
 MANAGER=None
 if hasattr(bpy.types.WindowManager,'openxsi_project_state'):del bpy.types.WindowManager.openxsi_project_state
 if loaded_project in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded_project)
 if saved_project in bpy.app.handlers.save_post:bpy.app.handlers.save_post.remove(saved_project)
 __import__('menu_system').COMMANDS['File/Preferences...']=('screen.userpref_show',{})

def new_scene(c,project=None):
 if __import__('project_manager_gate').request_close(c):return {'CANCELLED'}
 global NEW_GENERATION
 NEW_GENERATION+=1;request=NEW_GENERATION
 old=c.scene.as_pointer();old_file=bpy.data.filepath;window=c.window
 result=bpy.ops.wm.read_homefile('INVOKE_DEFAULT',load_ui=False,use_empty=True)
 def finish(force=False):
  if request!=NEW_GENERATION or window not in list(bpy.context.window_manager.windows):return None
  if window.scene.as_pointer()==old and bpy.data.filepath==old_file and not force:return .25
  if bpy.data.filepath:return None
  with bpy.context.temp_override(window=window):
   s=window.scene;s.frame_start=1;s.frame_end=100;window.view_layer.name='Default_Pass'
   chosen=project or read_projects()['active']
   if chosen:
    data=read_projects();data['active']=chosen;write_projects(data)
   if chosen:s.render.filepath=str(Path(chosen)/'Render_Pictures/Untitled_')
   if not any(o.type=='CAMERA' for o in s.objects):__import__('camera_rig').create_default(bpy.context)
   for obj in s.objects:
    if obj.get('openxsi_camera_role'):obj.hide_set(True)
  return None
 if result=={'FINISHED'}:finish(True)
 elif result in ({'RUNNING_MODAL'},{'INTERFACE'}):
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
  files=store.scenes(selected(manager));stems=[p.stem.casefold() for p in files]
  for p in files:
   row=manager.scenes.add();row.name=p.name if stems.count(p.stem.casefold())>1 else p.stem;row.path=str(p)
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
 old_scene=manager.scenes[manager.scene_index].path if preserve and 0<=manager.scene_index<len(manager.scenes) else ''
 old=selected(manager) if preserve else '';data=read_projects();paths=list(data['projects'])
 if manager.sort=='NAME':paths.sort(key=lambda p:data['labels'].get(p,Path(p).name).casefold())
 elif manager.sort=='ORIGIN':paths.sort(key=lambda p:(data['origins'].get(p,'U'),data['labels'].get(p,Path(p).name).casefold()))
 if data['default'] in paths:paths.remove(data['default']);paths.insert(0,data['default'])
 SYNC=True
 try:
  manager.projects.clear()
  for path in paths:
   r=manager.projects.add();r.path=path;r.name='['+data['origins'].get(path,'U')+'] '+('(Default) ' if path==data['default'] else '')+data['labels'].get(path,Path(path).name);r.available=store.valid(path);r.is_default=path==data['default']
  target=old if old in paths else data['active'];manager.project_index=paths.index(target) if target in paths else 0
 finally:SYNC=False
 refresh_scenes(manager,c)
 if old_scene:manager.scene_index=next((i for i,row in enumerate(manager.scenes) if row.path==old_scene),0)
def notify(c):
 global ACTIVE_LABEL
 sync_export()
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
 filemode:bpy.props.IntProperty(default=8,options={'HIDDEN'})
 filter_folder:bpy.props.BoolProperty(default=True,options={'HIDDEN'})
 browse_parent:bpy.props.BoolProperty(default=False,options={'HIDDEN'})
 blender_project:bpy.props.BoolProperty(name='Enable Blender Project Settings',default=False)
 create:bpy.props.BoolProperty(default=False);directory:bpy.props.StringProperty(name='Location',subtype='DIR_PATH');name:bpy.props.StringProperty(name='Project Name')
 def invoke(self,c,e):
  if not self.directory:self.directory=str(Path.home())
  if not self.create or self.browse_parent:c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  return c.window_manager.invoke_props_dialog(self,width=460)
 def draw(self,c):
  self.layout.prop(self,'directory',text='Create In' if self.create else 'Project Folder')
  if self.create:
   self.layout.prop(self,'name');self.layout.prop(self,'blender_project')
   op=self.layout.operator('openxsi.project_folder',text='Browse Parent Folder...');op.create=True;op.browse_parent=True;op.name=self.name;op.directory=self.directory;op.blender_project=self.blender_project
 def execute(self,c):
  if self.browse_parent:return bpy.ops.openxsi.project_folder('INVOKE_DEFAULT',create=True,directory=self.directory,name=self.name,blender_project=self.blender_project)
  try:
   if not self.directory.strip():raise ValueError('Choose a project location')
   seed();root=create_project(Path(bpy.path.abspath(self.directory)),self.name) if self.create else remember_project(Path(bpy.path.abspath(self.directory)));notify(c)
   if MANAGER is not None:MANAGER.project_index=next((i for i,row in enumerate(MANAGER.projects) if row.path==str(root)),MANAGER.project_index)
   if self.create and self.blender_project:__import__('native_project_bridge').enable(root)
   self.report({'INFO'},'Active project: '+Path(root).name)
  except (OSError,ValueError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class ProjectAction(bpy.types.Operator):
 bl_idname='openxsi.project_action';bl_label='Project Action'
 action:bpy.props.EnumProperty(items=[(k,v,'') for k,v in [('ACTIVATE','Set Active Project'),('DEFAULT','Set as Default'),('FORGET','Remove from List'),('CLEAR','Clear List'),('DELETE','Delete Project'),('DELETE_SCENE','Delete Scene'),('NEW','New Scene'),('OPEN','Open Scene'),('SAVE','Save Scene As'),('HELP','Help'),('BLENDER_SETTINGS','Blender Project Settings'),('BLENDER_ENABLE','Enable Blender Project')]])
 project:bpy.props.StringProperty();scene:bpy.props.StringProperty(subtype='FILE_PATH')
 def invoke(self,c,e):
  if self.action in {'CLEAR','DELETE','DELETE_SCENE','BLENDER_ENABLE'}:return c.window_manager.invoke_props_dialog(self,width=520)
  return self.execute(c)
 def draw(self,c):
  self.layout.label(text={'CLEAR':'Remove all entries from OpenXSI list? Files are kept.','DELETE':'Move this project into its parent .OpenXSI-Trash folder?','DELETE_SCENE':'Move this scene into Scenes/.OpenXSI-Trash?','BLENDER_ENABLE':'Create Blender project settings (.blender_project) in this folder?'}[self.action])
  if self.action!='CLEAR':self.layout.label(text=self.scene or self.project)
 def execute(self,c):
  try:
   if self.action in {'OPEN','NEW','SAVE'} and __import__('project_manager_gate').request_close(c):return {'CANCELLED'}
   seed();d=read_projects();a=self.action
   if a=='BLENDER_SETTINGS':
    __import__('native_project_bridge').settings(c);return {'FINISHED'}
   if a=='BLENDER_ENABLE':
    if self.project not in d['projects'] or not store.valid(self.project):raise ValueError('Choose an available listed project')
    __import__('native_project_bridge').enable(self.project);d['active']=self.project;write_projects(d);notify(c);return {'FINISHED'}
   if a=='HELP':
    __import__('openxsi_docs').open_help('project-manager',context=c);return {'FINISHED'}
   if a=='CLEAR':
    excluded=list(dict.fromkeys(d.get('source_exclusions',[])+d['projects']));d.clear();d.update(store.empty());d['source_exclusions']=excluded;write_projects(d)
   elif a=='FORGET':store.forget(d,self.project);write_projects(d)
   elif a=='DELETE':
    if any(Path(filename).resolve().is_relative_to(Path(self.project).resolve()) for filename in scene_identity()[:2] if filename):raise ValueError('Open another scene before deleting its project')
    self.report({'INFO'},'Recover project from: '+str(store.trash_project(registry_path(),self.project,bpy.data.filepath)))
   elif a=='DELETE_SCENE':
    if any(Path(filename).resolve()==Path(self.scene).resolve() for filename in scene_identity()[:2] if filename):raise ValueError('Open another scene before deleting the current scene')
    self.report({'INFO'},'Recover scene from: '+str(store.trash_scene(self.project,self.scene,bpy.data.filepath)))
   else:
    if self.project not in d['projects']:raise ValueError('Choose a listed project')
    folder=scenes_folder(self.project)
    if a in {'ACTIVATE','DEFAULT'}:
     d['active']=self.project
     if a=='DEFAULT':d['default']=self.project
     write_projects(d)
     __import__('native_project_bridge').sync_active(self.project)
    elif a=='SAVE':return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT',filepath=str(folder/(Path(bpy.data.filepath).name or 'Untitled.blend')),check_existing=True)
    elif a in {'OPEN','NEW'}:
     if a=='OPEN' and self.scene:
      path=Path(self.scene).resolve()
      if path not in [p.resolve() for p in store.scenes(self.project)]:raise ValueError('Choose a scene from the selected project')
     if a=='NEW' or not self.scene:return new_scene(c,self.project)
     return open_scene(c,self.scene)
   notify(c)
  except (OSError,ValueError,RuntimeError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

def open_scene(c,path):
 if Path(path).suffix.lower()=='.scn':
  result=bpy.ops.openxsi.open_softimage_scene('EXEC_DEFAULT',filepath=path)
  return {'FINISHED'} if result=={'RUNNING_MODAL'} else result
 return bpy.ops.openxsi.open_scene('EXEC_DEFAULT',filepath=path)

class ProjectListFile(bpy.types.Operator):
 bl_idname='openxsi.project_list_file';bl_label='Project List'
 filemode:bpy.props.IntProperty(default=8,options={'HIDDEN'})
 action:bpy.props.EnumProperty(items=[('IMPORT','Import List',''),('EXPORT','Export List',''),('SCAN','Scan Disk','')]);filepath:bpy.props.StringProperty(subtype='FILE_PATH');directory:bpy.props.StringProperty(subtype='DIR_PATH');filter_glob:bpy.props.StringProperty(default='*.xsiprojects;*.json',options={'HIDDEN'});check_existing:bpy.props.BoolProperty(default=True,options={'HIDDEN'})
 def invoke(self,c,e):
  if self.action=='SCAN':self.filemode=8;c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  self.filemode=9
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
  if __import__('project_manager_gate').request_close(c):return {'CANCELLED'}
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
  LAST_PICK=None
  if not bpy.app.background:__import__('project_manager_window').open_window(c)
  return {'FINISHED'}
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

CLASSES=(OpenScene,OpenSoftimageScene,ConfirmSceneImport,SaveBeforeImport,SaveImportedProjectScene,ProjectRow,SceneRow,ManagerState,Projects,Scenes,ScenePick,ProjectFolder,ProjectAction,ProjectListFile,ProjectSave,DataPreferences,AddQuestion,ProjectManager)+__import__('project_manager_window').CLASSES






