"""Open the project browser after the isolated OpenXSI layout is ready."""
import bpy,runpy,os,json,traceback
from pathlib import Path
root=Path(__file__).resolve().parent
runpy.run_path(str(root/'bootstrap.py'),run_name='__main__')
def show():
 import layout_state
 if bpy.context.screen.get('openxsi_layout_building',True) or len(layout_state.views(bpy.context.screen))!=4:return .5
 bpy.ops.openxsi.project_manager('INVOKE_DEFAULT');return None
bpy.app.timers.register(show,first_interval=3)
if os.environ.get('OPENXSI_PROJECT_MANAGER_SELF_CHECK')=='1':
 def verify():
  result={'passed':False}
  try:
   import project_manager as pm
   m=pm.MANAGER
   assert m and len(m.projects)>0 and len(m.scenes)>1
   result.update(passed=True,projects=len(m.projects),scenes=len(m.scenes),selected_project=pm.selected(m))
   bpy.ops.screen.screenshot(filepath=str(root/'validation/project-manager-483/native-manager.png'))
  except Exception:result['error']=traceback.format_exc()
  (root/'validation/project-manager-483/launcher.json').write_text(json.dumps(result,indent=2));bpy.ops.wm.quit_blender()
 bpy.app.timers.register(verify,first_interval=18,persistent=True)
