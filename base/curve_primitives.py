"""Native-derived procedural curve primitives and their live rebuilds."""
import bpy,math,json
from mathutils import Vector
import circle_geometry as circle

def interpolate_arc(radius,start,end,n):
 h=math.radians(end-start)/n;start=math.radians(start);targets=[Vector((radius*math.sin(start+i*h),radius*math.cos(start+i*h),0)) for i in range(n+1)]
 tangent=radius*4/3*math.tan(h/4)
 first=targets[0]+Vector((math.cos(start),-math.sin(start),0))*tangent
 last=targets[-1]-Vector((math.cos(start+n*h),-math.sin(start+n*h),0))*tangent
 if n==1:return [targets[0],first,last,targets[-1]]
 count=n-1;diagonal=[4/6]*count;diagonal[0]=diagonal[-1]=.5 if n==2 else 7/12;rhs=[p.copy() for p in targets[1:-1]];rhs[0]-=first*.25;rhs[-1]-=last*.25
 for i in range(1,count):factor=(1/6)/diagonal[i-1];diagonal[i]-=factor/6;rhs[i]-=rhs[i-1]*factor
 controls=[None]*count;controls[-1]=rhs[-1]/diagonal[-1]
 for i in range(count-2,-1,-1):controls[i]=(rhs[i]-controls[i+1]/6)/diagonal[i]
 return [targets[0],first]+controls+[last,targets[-1]]

def data(kind,p):
 if kind=='Circle':return circle.data(p)
 __import__('primitive_parameters').validate(kind,p);n=int(p['subdivu'])
 if kind=='Arc':
  delta=p['endangle']-p['startangle']
  # The tangent form becomes singular at a four-turn span per segment.
  if abs(delta/n)>=360:raise ValueError('Arc angular span per subdivision must remain below 360 degrees')
  points=interpolate_arc(p['radius'],90-p['endangle'],90-p['startangle'],n)
 elif kind=='Spiral':
  points=[]
  for i in range(n+3):
   t=i/n;angle=math.radians(p['startangle']+(p['endangle']-p['startangle'])*t);r=p['startradius']+(p['endradius']-p['startradius'])*t;points.append(Vector((r*math.cos(angle),r*math.sin(angle),p['height']*t)))
 else:
  half=p['length']/2;corners=[Vector((-half,-half,0)),Vector((-half,half,0)),Vector((half,half,0)),Vector((half,-half,0))];points=[corners[side].lerp(corners[(side+1)%4],j/(n+2)) for side in range(4) for j in range(n+2)]
 from coordinates import to_blender
 if any(not math.isfinite(v) or abs(v)>3.4e38 for point in points for v in point):raise ValueError('Curve exceeds coordinate storage range')
 d=bpy.data.curves.new(kind+' Geometry','CURVE');d.dimensions='3D';d.resolution_u=12
 if kind=='Square':
  # Blender exposes no internal repeated-knot setter. Vector Bezier spans
  # preserve the native square outline and the native control-point locations.
  s=d.splines.new('BEZIER');s.bezier_points.add(len(points)-1)
  for point,co in zip(s.bezier_points,points):point.co=to_blender(co);point.handle_left_type='VECTOR';point.handle_right_type='VECTOR'
  s.use_cyclic_u=True
 else:
  s=d.splines.new('NURBS');s.points.add(len(points)-1)
  for point,co in zip(s.points,points):point.co=(*to_blender(co),1.)
  s.order_u=4;s.use_endpoint_u=True
 return d

def store(obj,p,kind):
 obj['openxsi_primitive_kind']=kind;obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=circle.signature(obj);obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
def create(c,kind):
 p=__import__('primitive_parameters').defaults(kind);obj=bpy.data.objects.new(kind.lower(),data(kind,p));c.collection.objects.link(obj);obj.location=c.scene.cursor.location
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;store(obj,p,kind);return obj

def rebuild(obj,p):
 if not circle.editable(obj):raise ValueError('Authored curve geometry, shapes and weights are preserved')
 kind=obj['openxsi_primitive_kind'];new=data(kind,p);old=obj.data
 for mat in old.materials:new.materials.append(mat)
 obj.data=new
 if old.users==0:bpy.data.curves.remove(old)
 store(obj,p,kind)
