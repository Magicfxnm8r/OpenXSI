import bpy,runpy
from pathlib import Path
root=Path(__file__).resolve().parent
runpy.run_path(str(root/'bootstrap.py'),run_name='__main__')
def show():
 if bpy.context.screen.get('openxsi_layout_building',True):return .5
 bpy.ops.openxsi.project_manager('INVOKE_DEFAULT');return None
bpy.app.timers.register(show,first_interval=3)





