"""Reference-image color submenu; actual socket writes stay in material_canvas.

Hue spans the horizontal axis; saturation falls towards the gray lower edge.
The separate vertical strip controls value. RGB entries use the shader's
linear values; desktop samples are converted from display sRGB to linear.
"""
import colorsys, math, sys
import bpy
TIMERS={}

def provider(op):
 return __import__('light_color_adapter') if getattr(op,'kind','')=='Light' else __import__('null_color_adapter') if getattr(op,'kind','')=='Null' else __import__('material_canvas')

def cleanup(window_pointer):
 timer=TIMERS.pop(window_pointer,None)
 if timer:
  try:bpy.context.window_manager.event_timer_remove(timer)
  except (ReferenceError,RuntimeError):pass

def open_popup(op,x,y):
 ui=provider(op)
 mat,node=ui.target(op);color=list(ui.shader.value(node,op.color_key))
 h,s,v=colorsys.rgb_to_hsv(*color[:3]);w,hh=ui.dimensions(op)
 op.picker=dict(x=max(2,min(x,w-158)),y=max(25,min(y,hh-252)),h=h,s=s,v=v,
                old_color=color,before=ui.snapshot(op),history=len(op.history),edit=None,buffer='',selected=True,drag=None,more=False,sampling=False)
 op.history.append(ui.snapshot(op))

def set_color(op,color):
 ui=provider(op)
 mat,node=ui.target(op);old=ui.shader.value(node,op.color_key)
 color=[max(0,min(1,float(c))) for c in color[:3]]+[old[3]]
 ui.apply(op,op.color_key,color,remember=False)
 h,s,v=colorsys.rgb_to_hsv(*color[:3]);p=op.picker
 # Keep the user's hue while choosing gray or black.
 if s>1e-8:p['h']=h
 if v>1e-8:p['s']=s
 p['v']=v

def hsv(op,h=None,s=None,v=None):
 p=op.picker
 for key,value in [('h',h),('s',s),('v',v)]:
  if value is not None:p[key]=max(0,min(1,value))
 set_color(op,colorsys.hsv_to_rgb(p['h'],p['s'],p['v']))

def close(op,cancel=False):
 ui=provider(op)
 p=op.picker
 if cancel:ui.restore(op,p['before']);op.history=op.history[:p['history']]
 if p.get('timer'):
  cleanup(op.window.as_pointer())
 op.picker=None
 if hasattr(ui,'complete'):ui.complete(op,cancel)

def sample_desktop():
 """Read one display pixel at the actual desktop cursor, without retaining it."""
 import ctypes as ct
 from ctypes import wintypes as wt
 user=ct.windll.user32;gdi=ct.windll.gdi32
 user.GetDC.argtypes=[wt.HWND];user.GetDC.restype=wt.HDC
 gdi.GetPixel.argtypes=[wt.HDC,ct.c_int,ct.c_int];gdi.GetPixel.restype=wt.DWORD
 user.ReleaseDC.argtypes=[wt.HWND,wt.HDC]
 pos=wt.POINT();user.GetCursorPos(ct.byref(pos));dc=user.GetDC(None)
 try:pixel=gdi.GetPixel(dc,pos.x,pos.y)
 finally:user.ReleaseDC(None,dc)
 if pixel==0xffffffff:raise ValueError('Cannot sample this display pixel')
 def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
 return [linear(((pixel>>(8*i))&255)/255) for i in range(3)]

def commit(op):
 ui=provider(op)
 p=op.picker
 if p['edit'] is None:return True
 try:
  value=float(p['buffer'])
  if not math.isfinite(value):raise ValueError('Enter a finite color value')
  mat,node=ui.target(op);color=list(ui.shader.value(node,op.color_key));color[p['edit']]=max(0,min(1,value));set_color(op,color);p['edit']=None;op.error='';return True
 except ValueError as e:op.error=str(e);return False

def event(op,c,e,x,y):
 p=op.picker
 if not p:return False
 if p['sampling']:
  import ctypes as ct
  if e.type in {'ESC','RIGHTMOUSE'} and e.value=='PRESS':
   set_color(op,p['sample_before']);p['sampling']=False
   cleanup(c.window.as_pointer());p.pop('timer');c.window.cursor_modal_restore();return True
  if e.type=='LEFTMOUSE' and e.value=='PRESS' and p['released']:
   set_color(op,sample_desktop());p['sampling']=False
   cleanup(c.window.as_pointer());p.pop('timer');c.window.cursor_modal_restore();return True
  if e.type=='TIMER':
   user=ct.windll.user32
   if user.GetAsyncKeyState(0x1b)&0x8000:
    set_color(op,p['sample_before']);p['sampling']=False
   else:
    set_color(op,sample_desktop());down=bool(user.GetAsyncKeyState(1)&0x8000)
    if not down:p['released']=True
    elif p['released']:p['sampling']=False
   if not p['sampling']:
    cleanup(c.window.as_pointer());p.pop('timer');c.window.cursor_modal_restore()
  return True
 if e.type in {'ESC','RIGHTMOUSE'} and e.value=='PRESS':close(op,True);return True
 if e.ctrl and e.type=='Z' and e.value=='PRESS':close(op,True);return True
 if p['edit'] is not None and e.value=='PRESS':
  if e.type in {'RET','NUMPAD_ENTER','TAB'}:commit(op);return True
  if e.ctrl and e.type=='A':p['selected']=True;return True
  if e.type in {'BACK_SPACE','DEL'}:p['buffer']='' if p['selected'] or e.type=='DEL' else p['buffer'][:-1];p['selected']=False;return True
  if e.unicode:p['buffer']=('' if p['selected'] else p['buffer'])+e.unicode;p['selected']=False;return True
 if e.type=='LEFTMOUSE' and e.value=='RELEASE':p['drag']=None;return True
 xx=x-p['x'];yy=y-p['y']
 if e.type=='MOUSEMOVE' and p['drag']:
  if p['drag']=='hs':hsv(op,h=(xx-5)/130,s=1-(yy-5)/130)
  else:hsv(op,v=1-(yy-5)/130)
  return True
 if e.type=='LEFTMOUSE' and e.value=='PRESS':
  if not commit(op):return True
  if not (0<=xx<=156 and 0<=yy<=250):close(op);return True
  if 5<=yy<=135 and 5<=xx<=151:
   p['drag']='hs' if xx<=135 else 'v'
   if p['drag']=='hs':hsv(op,h=(xx-5)/130,s=1-(yy-5)/130)
   else:hsv(op,v=1-(yy-5)/130)
  elif 199<=yy<=220:
   p['edit']=min(2,max(0,int((xx-5)/49)));p['selected']=True
   ui=provider(op)
   p['buffer']=format(ui.shader.value(ui.target(op)[1],op.color_key)[p['edit']],'.6g')
  elif 231<=yy<=248:
   if xx>=105:close(op)
   elif xx>=54:p['more']=not p['more']
   elif sys.platform=='win32':
    ui=provider(op)
    p['sample_before']=list(ui.shader.value(ui.target(op)[1],op.color_key));p['sampling']=True;p['released']=False;p['timer']=c.window_manager.event_timer_add(.03,window=c.window);TIMERS[c.window.as_pointer()]=p['timer'];c.window.cursor_modal_set('EYEDROPPER')
  elif 137<=yy<=159 and xx>=130:p['more']=not p['more']
  elif 160<=yy<=183 and 89<=xx<=110:
   set_color(op,p['old_color'])
  return True
 return True

def draw(op,r,text,border,polygon,scale,height):
 ui=provider(op)
 p=op.picker
 if not p:return
 x,y=p['x'],p['y'];mat,node=ui.target(op);color=list(ui.shader.value(node,op.color_key))
 # Shadow and raised menu edge, in the same 156x250 reference footprint.
 r(x+3,y+3,156,250,(.25,.25,.25,1));r(x,y,156,250,(.9,.9,.9,1));r(x+2,y+2,152,246,(.71,.71,.71,1))
 import gpu
 from gpu_extras.batch import batch_for_shader
 verts=[];cols=[];tri=[]
 for j in range(25):
  for i in range(25):
   verts.append(((x+5+i*130/24)*scale,height-(y+5+j*130/24)*scale));cols.append((*colorsys.hsv_to_rgb(i/24,1-j/24,p['v']),1))
 for j in range(24):
  for i in range(24):
   n=j*25+i;tri.extend([(n,n+1,n+25),(n+1,n+26,n+25)])
 n=len(verts)
 verts.extend([((x+xx)*scale,height-(y+yy)*scale) for xx,yy in [(137,5),(151,5),(137,135),(151,135)]])
 cols.extend([(*colorsys.hsv_to_rgb(p['h'],p['s'],v),1) for v in [1,1,0,0]]);tri.extend([(n,n+1,n+2),(n+1,n+3,n+2)])
 gpu_shader=gpu.shader.from_builtin('SMOOTH_COLOR');batch=batch_for_shader(gpu_shader,'TRIS',{'pos':verts,'color':cols},indices=tri);gpu_shader.bind();batch.draw(gpu_shader)
 # Small crosshair and brightness marker remain visible on pale and dark colors.
 hx=x+5+p['h']*130;hy=y+5+(1-p['s'])*130
 r(hx-3,hy,7,1,(0,0,0,1));r(hx,hy-3,1,7,(0,0,0,1));r(hx-2,hy+1,5,1,(1,1,1,1))
 by=y+5+(1-p['v'])*130;border(x+136,by-2,16,5,(.75,.75,.75,1))
 r(x+5,y+140,79,42,tuple(color));border(x+131,y+141,20,21,(.82,.82,.82,1));text(x+137,y+144,'>',10)
 # A palette indicator, like the small reference palette tool.
 border(x+89,y+162,20,19,(.82,.82,.82,1))
 for i,col in enumerate([(1,0,0,1),(1,1,0,1),(0,1,0,1),(0,0,1,1)]):r(x+94+(i%2)*5,y+166+(i//2)*5,4,4,col)
 for i,label in enumerate('RGB'):
  xx=x+5+i*49;text(xx,y+185,label,9);border(xx,y+199,46,20,(.20,.19,.19,1));text(xx+3,y+202,p['buffer'] if p['edit']==i else format(color[i],'.3f'),10,(.95,.95,.95,1))
 for xx,ww,label in [(5,46,''),(54,47,'...'),(104,47,'Close')]:border(x+xx,y+231,ww,17,(.82,.82,.82,1));text(x+xx+5,y+233,label,10)
 # Original small vector eyedropper rather than a hard-to-read font glyph.
 for i in range(9):r(x+20+i,y+243-i,2,2,(.12,.12,.12,1))
 r(x+28,y+233,5,3,(.12,.12,.12,1))
 if p['more']:
  r(x+4,y+139,125,43,(.71,.71,.71,1));text(x+8,y+141,'H %.3f  S %.3f'%(p['h'],p['s']),9);text(x+8,y+157,'V %.3f  (linear RGB)'%p['v'],9)
 if p['sampling']:text(x+5,y+221,'Click screen; Esc cancels',8)
