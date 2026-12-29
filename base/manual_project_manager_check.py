import bpy,sys,os,json,runpy,traceback,tempfile
from pathlib import Path
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R));import project_store as store
V=R/'validation/project-manager-483';V.mkdir(parents=True,exist_ok=True);temp=Path(tempfile.mkdtemp(prefix='desktop-',dir=V));registry=temp/'registry.json';os.environ['OPENXSI_PROJECT_REGISTRY']=str(registry)
a=store.create(registry,temp,'Alpha');b=store.create(registry,temp,'Beta');(a/'Scenes/native.scn').write_text('dispatch-only fixture');(a/'Scenes/native.scntoc').write_text('dispatch-only fixture')
bpy.context.preferences.use_preferences_save=False;bpy.context.preferences.filepaths.file_preview_type='NONE';bpy.context.scene['project_fixture']='opened';fixture=a/'Scenes/Project-Manager-483-Check.blend';bpy.ops.wm.save_as_mainfile(filepath=str(fixture),check_existing=False)
runpy.run_path(str(R/'bootstrap.py'),run_name='__main__');import project_manager as pm,layout_state,menu_system

def show():
 if bpy.context.screen.get('openxsi_layout_building',True):return .5
 bpy.ops.wm.save_as_mainfile(filepath=str(fixture),check_existing=False)
 bpy.ops.openxsi.project_manager('INVOKE_DEFAULT')
 return None
bpy.app.timers.register(show,first_interval=10)
