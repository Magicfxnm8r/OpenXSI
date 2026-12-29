"""Original vector reconstructions from Steve's Softimage toolbar reference.
No font glyphs or redistributed Autodesk bitmap resources.
Coordinates use a 16-pixel grid and filled strokes for stable small-size rendering.
"""
import math
BUTTONS=((4,'key'),(24,'previous'),(42,'next'),(190,'up'),(209,'back'),(228,'forward'),(255,'revert'),(274,'presets'),(303,'help'))
def draw(rect,polygon,scale,height,border,colors):
 ink=(.20,.20,.20,1); highlight=(.84,.83,.82,1)
 for x,name in BUTTONS:
  if name not in {'revert','presets','help'}:border(x,3,16,17,colors['background'])
  def poly(points,color=ink):
   # Concave arrow/key silhouettes require triangulation, not TRI_FAN.
   from mathutils import Vector
   from mathutils.geometry import tessellate_polygon
   vertices=[Vector(((x+a)*scale,height-(3+b)*scale,0)) for a,b in points]
   for triangle in tessellate_polygon([vertices]):polygon([(vertices[v].x,vertices[v].y) if isinstance(v,int) else (v.x,v.y) for v in triangle],color)
  def box(a,b,w,h,color=ink):rect(x+a,3+b,w,h,color)
  def stroke(points,width=1.7,color=ink):
   for (a,b),(c,d) in zip(points,points[1:]):
    length=math.hypot(c-a,d-b)
    if not length:continue
    dx=-(d-b)*width/2/length;dy=(c-a)*width/2/length
    poly([(a+dx,b+dy),(c+dx,d+dy),(c-dx,d-dy),(a-dx,b-dy)],color)
  def arc(cx,cy,r,start,end,width=1.7):
   stroke([(cx+math.cos(math.radians(t))*r,cy+math.sin(math.radians(t))*r) for t in range(start,end+1,15)],width)
  # A subtle upper bevel keeps the same compact raised-control vocabulary.
  if name not in {'revert','presets','help'}:box(3,1,10,1,highlight)
  if name=='key':
   arc(5.5,5.5,3,0,360,2);stroke([(7.5,7.5),(12,12),(10,14),(8,12)],2.4)
  elif name in {'previous','next'}:
   poly([(5,8),(11,3),(11,13)] if name=='previous' else [(11,8),(5,3),(5,13)])
  elif name=='up':
   poly([(8,3),(2,9),(5,9),(5,13),(11,13),(11,9),(14,9)])
   box(2,14,12,1.5)
  elif name in {'back','forward'}:
   pts=[(2,8),(8,3),(8,6),(14,6),(14,10),(8,10),(8,13)]
   poly(pts if name=='back' else [(16-a,b) for a,b in pts])
  elif name=='revert':
   # Native PPG: arch returning down the left side, with a separate right stem.
   # Shaded strokes avoid the old closed ring/gear silhouette.
   stroke([(3,9),(3,6),(4,3),(7,2),(10,2),(13,4),(13,12)],3.3,(.48,.47,.46,1))
   stroke([(4,8),(4,5),(6,3),(9,3),(11,4)],1,(.86,.85,.84,1))
   poly([(0,8),(6,8),(3,14)],(.34,.33,.32,1))
   box(11.4,9,3,5,(.31,.30,.29,1))
  elif name=='presets':
   # Native PPG: a tilted preset sheet in an open tray, with an upper-right tab.
   # Broad filled planes remain readable at the native sixteen-pixel size.
   poly([(2,5),(7,3),(13,5),(10,13),(5,14)],(.32,.31,.30,1))
   poly([(2,5),(5,7),(5,14),(2,11)],(.61,.60,.59,1))
   poly([(2,5),(7,3),(13,5),(8,7)],(.87,.86,.85,1))
   poly([(6,6),(11,5),(9,11),(6,12)],(.52,.51,.50,1))
   poly([(12,2),(16,3),(13,7)],(.30,.29,.28,1))
   stroke([(3,12),(5,14),(10,13),(13,7)],1,(.82,.81,.80,1))
  elif name=='help':
   # Explicit question mark; independent of font fallback and hinting.
   stroke([(3,5),(4,3),(7,2),(11,2),(13,4),(13,6),(10,8),(8,10),(8,11)],2.5)
   box(6.8,13,3,2.5)

