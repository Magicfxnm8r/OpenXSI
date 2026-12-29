"""Disposable review window; preserve its factory scene and close after 3 minutes."""
import bpy,runpy,pathlib
root=pathlib.Path(__file__).resolve().parent
runpy.run_path(str(root/'bootstrap.py'),run_name='__main__')
def finish():
    if not bpy.data.filepath:
        bpy.ops.wm.save_as_mainfile(filepath=str(root/'menu25-review-session.blend'),check_existing=False)
        bpy.ops.wm.quit_blender()
    return None
bpy.app.timers.register(finish,first_interval=180)
