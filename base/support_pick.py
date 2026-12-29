"""Screen-space picking for imported support overlays; display-only selection."""
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d,region_2d_to_origin_3d

def distance(point,a,b):
 delta=b-a;t=max(0,min(1,(point-a).dot(delta)/delta.length_squared)) if delta.length_squared else 0
 return (point-(a+delta*t)).length,t

def pick(c,xy):
 import support_display as sd
 if c.mode!='OBJECT' or not c.area or c.area.type!='VIEW_3D' or not c.region or c.region.type!='WINDOW' or __import__('layout_state').is_toolbar(c.area) or not c.space_data.overlay.show_overlays:return None
 x,y=xy;scale=c.preferences.system.ui_scale or 1
 if not (10<x<c.region.width-10 and 10<y<c.region.height-10):return None
 ex=__import__('xsi_explorer').state(c.area)
 if ex and (x<=__import__('xsi_explorer').tree_width(c.region,ex)+5*scale or y>=c.region.height-26*scale):return None
 rv=c.space_data.region_3d;point=Vector(xy);origin=region_2d_to_origin_3d(c.region,rv,xy);best=None
 for obj in c.scene.objects:
  if not sd.supported(obj) or obj.hide_select or not obj.visible_get(view_layer=c.view_layer,viewport=c.space_data):continue
  points=sd.world_points(obj)
  for a,b in zip(points[::2],points[1::2]):
   sa=location_3d_to_region_2d(c.region,rv,a);sb=location_3d_to_region_2d(c.region,rv,b)
   if sa is None or sb is None:continue
   dist,t=distance(point,sa,sb)
   if dist>6*scale:continue
   rank=(dist,(a.lerp(b,t)-origin).length,obj.name)
   if best is None or rank<best[0]:best=(rank,obj)
 return best[1] if best else None

def click(c,event):
 if event.type!='LEFTMOUSE' or event.value!='PRESS' or event.alt or event.ctrl or event.oskey:return False
 obj=pick(c,(event.mouse_region_x,event.mouse_region_y))
 if obj is None:return False
 vb=__import__('viewport_behavior');prior=vb.selected(c) if event.shift else []
 vb.select_logical(c,prior+([obj] if obj not in prior else []),obj)
 s=__import__('xsi_explorer').state(c.area)
 if s:
  s.cursor=__import__('xsi_explorer').identity(obj);s.keyboard=False
  if not s.lock:s.focus=obj.name
 for a in c.screen.areas:a.tag_redraw()
 return True
