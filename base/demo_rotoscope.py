import bpy,sys,pathlib,math
root=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import bootstrap,rotoscope as r,layout_state
state={}
def prepared():
 views=sorted(layout_state.views(bpy.context.screen),key=lambda a:(-a.y,a.x))
 top=views[0];region=next(z for z in top.regions if z.type=='WINDOW')
 image=bpy.data.images.new('Rotoscope tracing demo',width=128,height=128)
 pixels=[]
 for y in range(128):
  for x in range(128):
   line=abs(math.hypot(x-64,y-64)-44)<2 or abs(x-64)<1 or abs(y-64)<1
   pixels.extend((.08,.2,.7,1) if line else (.95,.95,.95,1))
 image.pixels=pixels
 folder=root/'test-artifacts';folder.mkdir(exist_ok=True)
 image.filepath_raw=str(folder/'rotoscope-demo.png');image.file_format='PNG';image.save()
 with bpy.context.temp_override(area=top,region=region):
  key=r.viewport_key(bpy.context)
  bpy.ops.openxsi.rotoscope_load(filepath=image.filepath_raw)
  item=r.settings(bpy.context.scene,key);item.opacity=.4
  state['key']=key
  state['space']=top.spaces.active.as_pointer()
  bpy.ops.screen.screen_full_area()
 bpy.app.timers.register(maximized,first_interval=.8)
 return None
def maximized():
 top=nextlayout_state.views(bpy.context.screen)
 region=next(z for z in top.regions if z.type=='WINDOW')
 with bpy.context.temp_override(area=top,region=region):
  current=r.viewport_key(bpy.context)
  print('MAXIMIZE CHECK',state['key'],current,'same-space',state['space']==top.spaces.active.as_pointer(),flush=True)
  assert current==state['key'], 'Rotoscope lost its viewport when maximized'
  bpy.ops.screen.screen_full_area()
 bpy.app.timers.register(restored,first_interval=.8)
 return None
def restored():
 views=sorted(layout_state.views(bpy.context.screen),key=lambda a:(-a.y,a.x))
 for index,area in enumerate(views):
  region=next(z for z in area.regions if z.type=='WINDOW')
  with bpy.context.temp_override(area=area,region=region):
   item=r.settings(bpy.context.scene,r.viewport_key(bpy.context))
   assert bool(item and item.image)==(index==0), (index,r.viewport_key(bpy.context))
 print('PASS: maximize/restore preserves independent per-viewport image; demo ready',flush=True)
 return None
bpy.app.timers.register(prepared,first_interval=4.)
