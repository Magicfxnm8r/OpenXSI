"""Blender-native project settings without replacing the artist's scene."""
from pathlib import Path
import bpy,subprocess,tempfile,json,time,os
WINDOW=None
PENDING={}

def native_root():return Path(bpy.data.project.root_path).resolve() if bpy.data.project else None


def sync_active(project):
 """Activate a Blender 5.3 native project ONLY when safe (never wipes an open/dirty scene).
 Opening any .blend inside a .blender_project folder activates it automatically in Blender 5.3."""
 if not project:
  return False
 try:
  root=Path(project).resolve()
 except OSError:
  return False
 if not (root/'.blender_project').is_dir():
  return False
 current=native_root()
 if current is not None and current==root:
  return True
 # bpy.ops.project.open() resets the current scene, so never invoke it while a scene is open or modified.
 if bpy.data.filepath or bpy.data.is_dirty:
  return False
 try:
  if hasattr(bpy.ops,'project') and hasattr(bpy.ops.project,'open'):
   res=bpy.ops.project.open('EXEC_DEFAULT',directory=str(root),skip_save_check=True)
   return res=={'FINISHED'}
 except (RuntimeError,TypeError,AttributeError):
  return False
 return False

def poll():
 for key,(proc,receipt,log,deadline) in list(PENDING.items()):
  if proc.poll() is None:
   if time.monotonic()<deadline:continue
   proc.kill();proc.wait(timeout=5)
  data={}
  try:
   data=json.loads(receipt.read_text());message='Blender settings ready for '+Path(key).name+'. Open a scene in that folder to use them.' if data.get('ok') else 'Blender project setup failed: '+data.get('error','Unknown error')
   if data.get('ok'):sync_active(key)
  except (OSError,ValueError):message='Blender project setup failed; see '+str(log.name)
  log.close();PENDING.pop(key,None)
  import footer_controls as footer
  footer.STATUS=message;footer.UNTIL=time.monotonic()+10
  manager=__import__('project_manager_window')
  for op in manager.ACTIVE.values():
   try:op.notice=message;op.error='' if data.get('ok',False) else message;op.area.tag_redraw()
   except ReferenceError:pass
 return .2 if PENDING else None

def enable(project):
 root=Path(project).resolve()
 if not root.is_dir():raise ValueError('Choose an existing project folder')
 if (root/'.blender_project').is_dir():
  for op in __import__('project_manager_window').ACTIVE.values():op.notice='Blender settings already exist for '+root.name+'. Open a scene there to use them.'
  return True
 if str(root) in PENDING:raise ValueError('Project setup is already running for this folder')
 tmp_base=bpy.app.tempdir if (not bpy.app.background and bpy.app.tempdir and Path(bpy.app.tempdir).is_dir()) else tempfile.gettempdir()
 folder=Path(tempfile.mkdtemp(prefix='native-project-',dir=tmp_base))
 receipt=folder/'result.json';log=(folder/'worker.log').open('w');worker=Path(__file__).with_name('native_project_create.py')
 command=[bpy.app.binary_path,'--offline-mode','--background','--factory-startup','--python',str(worker),'--',str(root),str(receipt)]
 config=folder/'config';config.mkdir();env=os.environ.copy();env['BLENDER_USER_CONFIG']=str(config)
 proc=subprocess.Popen(command,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if bpy.app.background:
  try:proc.wait(timeout=90)
  except subprocess.TimeoutExpired:proc.kill();proc.wait();raise ValueError('Project setup timed out')
  finally:log.close()
  data=json.loads(receipt.read_text())
  if not data.get('ok'):raise ValueError(data.get('error','Project setup failed'))
  sync_active(root)
  return True
 PENDING[str(root)]=(proc,receipt,log,time.monotonic()+90)
 for op in __import__('project_manager_window').ACTIVE.values():op.notice='Creating Blender project settings for '+root.name+'... Please wait.'
 if not bpy.app.timers.is_registered(poll):bpy.app.timers.register(poll,first_interval=.2,persistent=True)
 return False

def settings(c):
 global WINDOW
 w=next((w for w in c.window_manager.windows if w.as_pointer()==WINDOW and w.screen.get('openxsi_native_project_settings')),None)
 if w:return w
 import layout_state,batch_views
 owner=next((w for w in c.window_manager.windows if w.screen.get('openxsi_left_toolbar')),c.window)
 a=next((a for a in layout_state.views(owner.screen)),owner.screen.areas[0])
 with c.temp_override(window=owner,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):w,a=batch_views.new_editor(bpy.context,'PROJECT')
 for key in list(w.screen.keys()):
  if key.startswith('openxsi_'):del w.screen[key]
 w.screen['openxsi_pass_switch_exempt']=True;w.screen['openxsi_native_project_settings']=True
 WINDOW=w.as_pointer();return w
