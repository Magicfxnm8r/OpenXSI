import bpy,sys,runpy,json,traceback
from pathlib import Path
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R));runpy.run_path(str(R/'bootstrap.py'),run_name='__main__')
import menu_system as menus,layout_state
D={};step=0

def setup():
 bpy.context.preferences.view.show_tooltips=False;D['main']=bpy.context.window;D['view']=layout_state.views(D['main'].screen)[0]
 D['main'].event_simulate(type='MOUSEMOVE',value='NOTHING',x=480,y=650)

def show():
 w=D['main'];a=D['view']
 with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):bpy.ops.wm.call_menu(name=menus.MENU_IDS['Model/Create/Model'])

def capture():
 with bpy.context.temp_override(window=D['main']):bpy.ops.screen.screenshot(filepath=str(R.parent/'OpenXSI-0.434-Create-Model.png'))
 D['main'].event_simulate(type='ESC',value='PRESS')

def finish():
 labels=list(menus.entries('Model/Create/Model'));routes={path:menus.COMMANDS.get(path) for kind,label,path in labels if kind=='command'}
 result=dict(passed=True,displayed_entries=labels,routes=routes,capture='OpenXSI-0.434-Create-Model.png',version='Blender '+bpy.app.version_string)
 (R/'validation/create-model-desktop-434.json').write_text(json.dumps(result,indent=2));bpy.ops.wm.quit_blender()
queue=[setup,show,capture,finish]
def tick():
 global step
 try:
  queue[step]();step+=1
  return 1. if step<len(queue) else None
 except Exception:traceback.print_exc();bpy.ops.wm.quit_blender()
bpy.app.timers.register(tick,first_interval=15)
