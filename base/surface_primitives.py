"""Native-derived NURBS primitive patches with explicit clamped-region splits."""
import bpy,math,json,hashlib
from mathutils import Vector
from curve_primitives import interpolate_arc
from coordinates import to_blender

def greville(n):return [0.,1/(3*n)]+[i/n for i in range(1,n)]+[1-1/(3*n),1.]

def ring(n,start,end):
 n=max(3,n)
 h=math.radians(end-start)/n
 if abs(end-start-360)<1e-8:
  factor=3/(2+math.cos(h));points=[Vector((-factor*math.cos(math.radians(start)+i*h),0,factor*math.sin(math.radians(start)+i*h))) for i in range(n)]
  return points,True
 if abs((end-start)/n)>=360:raise ValueError('Angular span per subdivision must remain below 360 degrees')
 # Native open-surface control radii differ from the standalone Arc operator.
 # Endpoint handles lie at one-third of an angular step, with radius 9/(8+cos h).
 factor=3/(2+math.cos(h));handle=9/(8+math.cos(h));points=[]
 for index,t in enumerate(greville(n)):
  angle=math.radians(start+(end-start)*t);radius=1 if index in {0,n+2} else handle if index in {1,n+1} else factor
  points.append(Vector((-radius*math.cos(angle),0,radius*math.sin(angle))))
 return points,False


def profiles(kind,p):
 n=int(p['subdivv']);base=int(p.get('subdivbase',1))
 if kind=='Sphere':return [[(v.x,-v.y) for v in interpolate_arc(p['radius'],p['startvangle'],p['endvangle'],n)]],False
 if kind=='Disc':return [[(p['outerradius']+(p['innerradius']-p['outerradius'])*t,0.) for t in greville(n)]],False
 if kind=='Torus':
  n=max(3,n)
  q,closed=ring(n,p['startvangle'],p['endvangle'])
  if not closed:q=[Vector((-v.y,0,v.x)) for v in interpolate_arc(1.,p['startvangle'],p['endvangle'],n)]
  sign=1 if closed else -1;return [[(p['radius']+sign*p['sectionradius']*v.x,-sign*p['sectionradius']*v.z) for v in q]],closed
 height=p['height'] if kind!='Cube' else p['length'];radius=p['radius'] if kind!='Cube' else 1.;bottom=-height/3 if kind=='Cone' else -height/2;result=[]
 if p.get('closebottom',p.get('closevmin',kind=='Cube')):result.append([(radius*t,bottom) for t in greville(base)])
 result.append([(radius*(1-t) if kind=='Cone' else radius,bottom+height*t) for t in greville(n)])
 if p.get('closevmax',kind=='Cube'):result.append([(radius*(1-t),bottom+height) for t in greville(base)])
 return result,False

def split_low_periodic(grid,cu,cv):
 # Cubic periodic dimensions with <4 distinct controls need equivalent Bezier
 # spans because Blender requires at least four controls for a cubic NURBS.
 patches=[(grid,cu,cv)]
 for axis in [0,1]:
  next_patches=[]
  for g,u,v in patches:
   count=len(g[0]) if axis==0 else len(g);cyclic=u if axis==0 else v
   if not cyclic or count>=4:next_patches.append((g,u,v));continue
   for index in range(count):
    def convert(values):
     p0,p1,p2,p3=[Vector(values[i%count]) for i in [index-1,index,index+1,index+2]]
     return [(p0+4*p1+p2)/6,(2*p1+p2)/3,(p1+2*p2)/3,(p1+4*p2+p3)/6]
    if axis==0:gg=[convert(row) for row in g]
    else:
     columns=[convert([row[i] for row in g]) for i in range(len(g[0]))];gg=[[column[j] for column in columns] for j in range(4)]
    next_patches.append((gg,False if axis==0 else u,False if axis==1 else v))
  patches=next_patches
 return patches

def grids(kind,p):
 native=kind.removeprefix('Surface ');__import__('primitive_parameters').validate(kind,p)
 if p.get('innerradius',0)>=p.get('outerradius',float('inf')):raise ValueError('Outer Radius must exceed Inner Radius')
 nu=int(p['subdivu']);nv=int(p['subdivv'])
 if (nu+3)*(nv+3+2*(int(p.get('subdivbase',1))+3))*(4 if native=='Cube' else 1)>262144:raise ValueError('This build supports at most 262144 NURBS control cells')
 if native=='Grid':return [([[Vector((p['ulength']*(u-.5),0,p['vlength']*(.5-v))) for u in greville(nu)] for v in greville(nv)],False,False)]
 profile,cv=profiles(native,p);result=[]
 if native=='Cube':
  h=p['length']/2;corners=[Vector((-h,0,h)),Vector((h,0,h)),Vector((h,0,-h)),Vector((-h,0,-h))]
  for side in range(4):
   edge=[corners[side].lerp(corners[(side+1)%4],t) for t in greville(nu)]
   for rows in profile:result.append(([[Vector((v.x*r,y,v.z*r)) for v in edge] for r,y in rows],False,False))
 else:
  angular,cu=ring(nu,p['startuangle'],p['enduangle'])
  for rows in profile:result.extend(split_low_periodic([[Vector((v.x*r,y,v.z*r)) for v in angular] for r,y in rows],cu,cv))
 for grid,_,_ in result:
  if any(not math.isfinite(v) or abs(v)>3.4e38 for row in grid for point in row for v in point):raise ValueError('Surface exceeds coordinate storage range')
 return result

def data(c,kind,p):
 patches=grids(kind,p);selected=list(c.selected_objects);active=c.view_layer.objects.active;owned=[];owned_data=[];result=None
 try:
  for o in selected:o.select_set(False)
  for grid,cyclic_u,cyclic_v in patches:
   nv=len(grid);nu=len(grid[0]);transpose=nu>nv;rows=nv if transpose else nu;columns=nu if transpose else nv
   d=bpy.data.curves.new('NURBS patch','SURFACE');owned_data.append(d);d.dimensions='3D';d.resolution_u=8;d.resolution_v=8
   for j in range(rows):
    s=d.splines.new('NURBS');s.points.add(columns-1)
    for i,point in enumerate(s.points):point.co=(i,j,0,1);point.select=True
    s.order_u=4;s.use_endpoint_u=True
   temp=bpy.data.objects.new('OpenXSI surface build',d);c.scene.collection.objects.link(temp);owned.append(temp);temp.select_set(True);c.view_layer.objects.active=temp
   bpy.ops.object.mode_set(mode='EDIT');bpy.ops.curve.make_segment();bpy.ops.object.mode_set(mode='OBJECT');s=temp.data.splines[0]
   if len(temp.data.splines)!=1 or (s.point_count_u,s.point_count_v)!=(rows,columns):raise ValueError('Surface row assembly produced an unexpected grid')
   # make_segment puts input-row index on its U axis. Use the smaller dimension
   # for row count, then transpose coordinates/axis flags consistently.
   for v in range(columns):
    for u in range(rows):
     co=grid[u][v] if transpose else grid[v][u];s.points[v*rows+u].co=(*to_blender(co),1.)
   s.order_u=4;s.order_v=4;s.use_cyclic_u=cyclic_v if transpose else cyclic_u;s.use_cyclic_v=cyclic_u if transpose else cyclic_v;s.use_endpoint_u=not s.use_cyclic_u;s.use_endpoint_v=not s.use_cyclic_v
   temp.select_set(False)
  for temp in owned:temp.select_set(True)
  c.view_layer.objects.active=owned[0]
  if len(owned)>1:bpy.ops.object.join()
  temp=c.view_layer.objects.active;result=temp.data.copy();result.name=kind.removeprefix('Surface ')+' Surface Geometry';return result
 finally:
  if c.object and c.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  for temp in owned:
   try:exists=temp.name in bpy.data.objects
   except ReferenceError:continue
   if exists:
    d=temp.data;bpy.data.objects.remove(temp,do_unlink=True)
    if d.users==0:bpy.data.curves.remove(d)
  for d in owned_data:
   try:
    if d.name in bpy.data.curves and d.users==0:bpy.data.curves.remove(d)
   except ReferenceError:pass
  for o in selected:
   if o.name in c.view_layer.objects and not o.hide_get():o.select_set(True)
  c.view_layer.objects.active=active

def signature(obj):
 import circle_geometry
 return hashlib.sha256((circle_geometry.signature(obj)+repr([(s.point_count_u,s.point_count_v,s.order_v,s.use_cyclic_v,s.use_endpoint_v) for s in obj.data.splines])).encode()).hexdigest()
def editable(obj):return bool(obj and not obj.library and not obj.data.library and not obj.override_library and obj.type=='SURFACE' and obj.mode=='OBJECT' and not obj.data.shape_keys and not obj.vertex_groups and signature(obj)==obj.get('openxsi_primitive_signature'))
def store(obj,kind,p):obj['openxsi_primitive_kind']=kind;obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=signature(obj);obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
def create(c,kind):
 p=__import__('primitive_parameters').defaults(kind);obj=bpy.data.objects.new(kind.removeprefix('Surface ').lower(),data(c,kind,p));c.scene.collection.objects.link(obj);obj.location=c.scene.cursor.location
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;store(obj,kind,p);return obj

def rebuild(obj,p):
 if not editable(obj):raise ValueError('Authored surface points, shapes and weights are preserved')
 kind=obj['openxsi_primitive_kind'];new=data(bpy.context,kind,p);old=obj.data
 for mat in old.materials:new.materials.append(mat)
 obj.data=new
 if old.users==0:bpy.data.curves.remove(old)
 store(obj,kind,p)
