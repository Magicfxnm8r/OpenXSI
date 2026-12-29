"""Small original vector Explorer icons, reconstructed from the user reference."""
import math
def draw(box,poly,text,x,y,kind,obj,hidden=False):
 ink=(.12,.12,.12,1);paper=(.86,.86,.84,1)
 def p(points,c=ink):poly([(x+a,y+b) for a,b in points],c)
 def line(a,b,c,d,col=ink,width=1):
  dx=c-a;dy=d-b;length=max(.001,math.hypot(dx,dy));nx=-dy/length*width/2;ny=dx/length*width/2;p([(a+nx,b+ny),(c+nx,d+ny),(c-nx,d-ny),(a-nx,b-ny)],col)
 def circle(cx,cy,r,c):p([(cx+math.cos(i*math.pi/8)*r,cy+math.sin(i*math.pi/8)*r) for i in range(16)],c)
 if kind in {'Mixer','Mixer Track','Mixer Clip'}:
  box(x,y+2,13,11,ink);box(x+1,y+3,11,9,paper)
  for offset,length,color in ((0,6,(.32,.51,.65,1)),(3,7,(.51,.61,.35,1))):
   box(x+2+offset,y+4+offset,length,2,color)
  return
 if kind=='Mixer Folder':kind='Clusters'
 if kind=='Pass Renderer':
  box(x+1,y+2,12,12,(.69,.76,.84,1))
  text(x+3,y-1,'R',ink)
  return
 if kind in {'Redshift_Matte_Parameters','Redshift_Mesh_Parameters'}:
  box(x+1,y+2,12,12,(.88,.76,.62,1))
  text(x+3,y-1,'C',ink)
  return
 if kind=='Pass Partition':
  for dx,dy in [(2,10),(7,4),(12,10)]:circle(dx,dy,2.4,(.34,.47,.57,1))
 if kind=='Layer':
  box(x+1,y+2,9,9,ink)
  box(x+2,y+3,7,7,(.80,.84,.94,1))
  box(x+5,y+6,9,9,ink)
  box(x+6,y+7,7,7,(.36,.48,.76,1))
  return
 if kind=='Group Member':kind='OBJECT'
 if kind=='Object Group':kind='Associated Models'

 if kind.startswith('Region:'):
  color={'MODELING':(.55,.4,.6,1),'SHAPE':(.3,.6,.8,1),'ANIMATION':(.3,.65,.45,1),'SECONDARY':(.8,.4,.4,1)}[kind.split(':')[1]]
  line(1,1,1,13,color,2);p([(1,1),(12,1),(9,5),(1,5)],color)
 elif kind=='ROOT':
  circle(6,2,1.6,ink)
  for seg in [(6,4,6,9),(2,5,10,5),(6,9,2,14),(6,9,10,14)]:line(*seg,width=1.4)
 elif kind=='Material':
  p([(2,3),(6,0),(11,3),(11,9),(6,13),(1,9)],(.30,.12,.62,1));p([(2,3),(6,1),(6,7),(1,9)],(.62,.52,.98,1));p([(6,1),(10,3),(6,7)],(.88,.83,1,1))
 elif kind in {'Shader','Light Shader'}:
  box(x,y+1,13,13,ink);box(x+1,y+2,11,11,paper)
  for a,b,c in [(0,0,(0,.8,1,1)),(4,0,(1,0,.8,1)),(0,4,(1,1,0,1)),(4,4,(0,.7,.2,1))]:box(x+2+a,y+3+b,4,4,c)
 elif kind=='Associated Models':
  for cx,cy in [(6,2),(2,10),(10,10)]:circle(cx,cy,2.5,(.46,.26,.86,1))
  line(6,4,2,8);line(6,4,10,8)
 elif kind in {'Geometry'}:
  p([(6+math.cos(i*math.pi/8)*(7 if i%2==0 else 5),7+math.sin(i*math.pi/8)*(7 if i%2==0 else 5)) for i in range(16)],(.32,.32,.32,1));circle(6,7,3,paper);circle(6,7,1.5,ink)
 elif kind=='Generator':
  circle(6,7,6.5,ink);circle(6,7,5.3,paper);text(x+2,y-1,'P',width=10)
 elif kind=='Data':
  p([(6,0),(13,7),(6,14),(-1,7)],ink);p([(6,1),(12,7),(6,13),(0,7)],paper);text(x+2,y-1,'P',width=10)
 elif kind=='Modifiers':
  p([(6+math.cos(i*math.pi/8)*(6 if i%2==0 else 4),7+math.sin(i*math.pi/8)*(6 if i%2==0 else 4)) for i in range(16)])
  circle(6,7,2,paper)
 elif kind in {'Component Cluster','Imported Polygon Cluster','UV Cluster'}:
  p([(6,0),(12,4),(12,10),(6,14),(0,10),(0,4)],(.21,.32,.72,1))
  p([(0,4),(6,0),(12,4),(6,8)],(.53,.68,.98,1))
  if kind=='Imported Polygon Cluster':p([(0,4),(6,8),(6,14),(0,10)],(.91,.50,.23,1))
 elif kind=='OBJECT' and obj and obj.type in {'CURVE','SURFACE'}:
  points=[(6+math.cos(i*math.pi/9)*i/4,7+math.sin(i*math.pi/9)*i/4) for i in range(24)]
  for (a,b),(c,d) in zip(points,points[1:]):line(a,b,c,d)
 elif kind=='Clusters':
  p([(0,3),(4,3),(6,5),(13,5),(13,13),(0,13)],(.93,.93,.89,1));line(0,3,4,3);line(6,5,13,5);line(13,5,13,13);line(0,13,13,13)
 elif kind=='OBJECT' and obj and obj.get('openxsi_imported_texture_support'):
  p([(6,1),(11,7),(6,13),(1,7)],(.40,.26,.72,1));p([(6,3),(9,7),(6,11),(3,7)],paper)
  line(6,0,6,3,(.10,.45,.12,1));line(6,11,6,14,(.10,.45,.12,1))
 elif kind=='OBJECT' and obj and obj.type=='EMPTY' and obj.name=='pointcloud' and obj.get('openxsi_primitive_kind')!='Null':
  for cx,cy in ((2,3),(8,2),(5,7),(11,8),(3,12),(9,13)):
   circle(cx,cy,1.25,ink)
 elif kind=='OBJECT' and obj and obj.type=='EMPTY':
  line(6,1,6,13);line(1,7,11,7);line(2,2,10,12);circle(6,7,2,ink)
 elif kind=='OBJECT' and obj and obj.type=='CAMERA':
  box(x,y+5,9,7,(.73,.70,.16,1));p([(9,6),(13,3),(13,13),(9,10)],ink);box(x+2,y+6,3,4,paper)
 elif kind=='OBJECT' and obj and obj.type=='LIGHT':
  circle(6,5,4,(1,.91,.12,1));box(x+4,y+9,4,3,ink)
  for a,b,c,d in [(6,-1,6,0),(0,5,1,5),(11,5,13,5),(1,0,2,1),(10,0,11,-1)]:line(a,b,c,d)
 elif kind=='OBJECT':
  for a,b in [(0,0),(3,3),(1,6)]:
   p([(a,b+1),(a+8,b),(a+10,b+5),(a+2,b+6)],ink);p([(a+1,b+2),(a+7,b+1),(a+8,b+4),(a+2,b+5)],paper)
 elif kind!='Pass Partition':
  for i in range(10):
   v=.86-i*.065;box(x+i,y+1,1,13,(v,v,v,1))
 if hidden:
  box(x+4,y+6,11,10,ink)
  box(x+5,y+7,9,8,(1,.91,.16,1))
  box(x+7,y+8,1.5,6,ink)
  box(x+11,y+8,1.5,6,ink)
  box(x+8.5,y+10.25,2.5,1.5,ink)
