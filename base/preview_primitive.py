from pathlib import Path
import runpy,bpy,json
ns=runpy.run_path(str(Path(__file__).with_name('test_primitive_review.py')))
def finish():
 def go():
  bpy.ops.screen.screenshot(filepath=str(ns['OUT']/'Cube-default.png'))
  info={'region':[bpy.context.region.width,bpy.context.region.height],'expected':ns['ui'].dimensions(ns['data']['op'])};(ns['OUT']/'cube-preview.json').write_text(json.dumps(info));assert bpy.context.region.height>250,info
 ns['ctx'](go);bpy.ops.wm.quit_blender()
ns['steps'][:]=[lambda:ns['setup']('Cube'),ns['init'],lambda:None,lambda:None,lambda:None,finish]
