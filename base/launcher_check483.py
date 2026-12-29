"""Opt-in self-closing check of actual launcher/bootstrap path."""
import bpy,runpy,json,traceback
from pathlib import Path
R=Path(__file__).resolve().parent
runpy.run_path(str(R/'bootstrap.py'),run_name='__main__')
def verify():
 result={'passed':False,'root':str(R)}
 try:
  import layout_state,openxsi_blender
  assert any(layout_state.is_toolbar(a) for a in bpy.context.screen.areas),'OpenXSI toolbar missing'
  assert bpy.data.objects.get('Cube') is None,'factory scene setup missing'
  result.update(passed=True,version=list(openxsi_blender.bl_info['version']))
  bpy.ops.screen.screenshot(filepath=str(R/'validation/launcher-483.png'))
 except Exception:result['error']=traceback.format_exc()
 (R/'validation/launcher-483.json').write_text(json.dumps(result,indent=2))
 bpy.ops.wm.quit_blender()
bpy.app.timers.register(verify,first_interval=8)
