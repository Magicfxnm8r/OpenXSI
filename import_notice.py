"""Persistent conversion notice, painted before starting background workers."""
import bpy,blf,gpu
from gpu_extras.batch import batch_for_shader
ACTIVE=None

class Notice:
 def __init__(self,c,source):
  self.window=c.window;self.source=source.name;self.phase='Preparing import';self.handler=None
  self.area=next((a for a in c.window.screen.areas if a.type=='VIEW_3D'),None)
  if self.area:self.handler=bpy.types.SpaceView3D.draw_handler_add(self.draw,(),'WINDOW','POST_PIXEL')
  c.window.cursor_modal_set('WAIT');self.refresh()
 def refresh(self):
  if self.area:self.area.tag_redraw()
 def update(self,phase):self.phase=phase;self.refresh()
 def draw(self):
  c=bpy.context
  if c.window!=self.window or c.area!=self.area:return
  w=min(510,c.region.width-24);h=148;x=(c.region.width-w)/2;y=(c.region.height-h)/2
  shader=gpu.shader.from_builtin('UNIFORM_COLOR');gpu.state.blend_set('ALPHA')
  try:
   shader.bind();shader.uniform_float('color',(.08,.08,.08,.96))
   batch_for_shader(shader,'TRI_FAN',{'pos':[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]}).draw(shader)
   for text,size,dy,color in [('Importing Softimage scene...',19,115,(1,1,1,1)),(self.source,14,86,(.85,.85,.85,1)),('Please wait - '+self.phase,15,57,(1,.85,.45,1)),('Press Esc to cancel',13,25,(.8,.8,.8,1))]:
    blf.size(0,size)
    while text and blf.dimensions(0,text)[0]>w-32:text=text[:-1]
    blf.color(0,*color);blf.position(0,x+16,y+dy,0);blf.draw(0,text)
  finally:gpu.state.blend_set('NONE')
 def close(self):
  if self.handler:bpy.types.SpaceView3D.draw_handler_remove(self.handler,'WINDOW');self.handler=None
  try:self.window.cursor_modal_restore();self.refresh()
  except ReferenceError:pass

def begin(c,source):
 global ACTIVE
 if ACTIVE:raise ValueError('A Softimage scene import is already running')
 ACTIVE=Notice(c,source);return ACTIVE

def end(notice):
 global ACTIVE
 if notice:notice.close()
 if ACTIVE is notice:ACTIVE=None



