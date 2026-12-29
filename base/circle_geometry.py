"""Native-derived periodic cubic circle in Softimage's XY plane (Y-up)."""
import bpy,math,json,hashlib
from mathutils import Vector

def signature(obj):
 d=obj.data
 payload=(__import__('text_geometry').signature(obj),d.dimensions,d.bevel_depth,d.extrude,d.fill_mode,[(s.type,s.order_u,s.use_cyclic_u,s.use_endpoint_u) for s in d.splines])
 return hashlib.sha256(repr(payload).encode()).hexdigest()
def editable(obj):
 return bool(obj and not obj.library and not obj.data.library and not obj.override_library and obj.type=='CURVE' and obj.mode=='OBJECT' and not obj.data.shape_keys and not obj.vertex_groups and signature(obj)==obj.get('openxsi_primitive_signature'))
def data(p):
 __import__('primitive_parameters').validate('Circle',p);n=int(p['subdivu']);r=p['radius']*3/(2+math.cos(2*math.pi/n));points=[Vector((r*math.cos(2*math.pi*i/n),0.,-r*math.sin(2*math.pi*i/n))) for i in range(n)]
 if not math.isfinite(r) or abs(r)>3.4e38:raise ValueError('Radius exceeds curve-coordinate storage range')
 d=bpy.data.curves.new('Circle Geometry','CURVE');d.dimensions='3D';d.fill_mode='FULL';d.resolution_u=12
 if n>=4:
  spline=d.splines.new('NURBS');spline.points.add(n-1)
  for point,co in zip(spline.points,points):point.co=(*co,1.)
  spline.order_u=4;spline.use_cyclic_u=True;spline.use_endpoint_u=False
 else:
  # Blender cannot represent a cubic periodic NURBS with only three CVs.
  # Equivalent periodic cubic spans are represented as three Bezier segments.
  spline=d.splines.new('BEZIER');spline.bezier_points.add(n-1)
  for i,point in enumerate(spline.bezier_points):
   before,current,after=points[(i-1)%n],points[i],points[(i+1)%n];point.handle_left_type='FREE';point.handle_right_type='FREE';point.co=(before+4*current+after)/6;point.handle_left=(before+2*current)/3;point.handle_right=(2*current+after)/3
  spline.use_cyclic_u=True
 return d

def store(obj,p):
 obj['openxsi_primitive_kind']='Circle';obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=signature(obj);obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
def create(c):
 p=__import__('primitive_parameters').defaults('Circle');obj=bpy.data.objects.new('circle',data(p));c.collection.objects.link(obj);obj.location=c.scene.cursor.location
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;store(obj,p);return obj

def rebuild(obj,p):
 if not editable(obj):raise ValueError('Authored circle geometry, shapes and weights are preserved')
 new=data(p);old=obj.data
 for mat in old.materials:new.materials.append(mat)
 obj.data=new
 if old.users==0:bpy.data.curves.remove(old)
 store(obj,p)
