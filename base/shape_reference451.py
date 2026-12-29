"""Bounded shape reference frames on ordinary mesh Basis edits; no native history."""
import bpy,json,hashlib,math
from mathutils import Vector,Matrix
from bpy.app.handlers import persistent
BUSY=False

def digest(points):return hashlib.sha256(repr([tuple(p) for p in points]).encode()).hexdigest()
def frames(points,faces):
 normals=[Vector() for _ in points];neighbors=[set() for _ in points]
 for face in faces:
  if len(face)<3:continue
  normal=(points[face[1]]-points[face[0]]).cross(points[face[2]]-points[face[0]])
  for i,index in enumerate(face):normals[index]+=normal;neighbors[index].add(face[(i+1)%len(face)]);neighbors[index].add(face[i-1])
 result=[]
 for i,normal in enumerate(normals):
  if normal.length<1e-8 or not neighbors[i]:result.append(Matrix.Identity(3));continue
  normal.normalize();tangent=points[min(neighbors[i])]-points[i];tangent-=normal*tangent.dot(normal)
  if tangent.length<1e-8:result.append(Matrix.Identity(3));continue
  tangent.normalize();bitangent=normal.cross(tangent).normalized();result.append(Matrix((tangent,bitangent,normal)).transposed())
 return result

def set_mode(obj,mode):
 if mode not in {'LOCAL','OBJECT','ABSOLUTE'}:raise ValueError('Choose Local Relative, Object Relative or Absolute')
 if obj.modifiers or obj.data.users!=1 or not obj.data.shape_keys or not obj.data.shape_keys.use_relative:raise ValueError('Shape reference conversion supports unmodified, unshared meshes with relative keys')
 keys=obj.data.shape_keys;basis=[list(v.co) for v in keys.reference_key.data];shapes={key.name:[list(p.co) for p in key.data] for key in keys.key_blocks if key!=keys.reference_key}
 if len(shapes)>64 or len(basis)*max(1,len(shapes))>100000:raise ValueError('Use at most 64 keys and 100000 shape points')
 faces=[list(poly.vertices) for poly in obj.data.polygons];record=dict(mode=mode,basis=basis,faces=faces,shapes=shapes,last_basis=digest([Vector(p) for p in basis]),last_basis_positions=basis,last_shapes=shapes)
 obj['shape_reference451']=json.dumps(record,allow_nan=False);obj.pop('shape_reference_error451',None)

def update(obj):
 keys=obj.data.shape_keys;record=json.loads(obj['shape_reference451'])
 if obj.library or obj.override_library or obj.data.library or obj.data.users!=1 or obj.modifiers or not keys or not keys.use_relative:raise ValueError('Reference conversion paused: ownership, keys or modifiers changed')
 basis=[p.co.copy() for p in keys.reference_key.data]
 if not all(math.isfinite(n) for p in basis for n in p):raise ValueError('Reference conversion paused: nonfinite Basis')
 faces=[list(p.vertices) for p in obj.data.polygons]
 if faces!=record['faces'] or len(basis)!=len(record['basis']):raise ValueError('Reference conversion paused: topology changed')
 if digest(basis)==record['last_basis']:return False
 if set(record['shapes'])!={key.name for key in keys.key_blocks if key!=keys.reference_key}:raise ValueError('Reference conversion paused: shape membership changed')
 old=[Vector(p) for p in record['basis']];oldframes=frames(old,faces);newframes=frames(basis,faces);plans={}
 for name,points in record['shapes'].items():
  key=keys.key_blocks[name];last=[Vector(p) for p in record['last_shapes'][name]];lastbasis=[Vector(p) for p in record.get('last_basis_positions',record['basis'])];delta=[Vector(v)-base for v,base in zip(points,old)]
  # Preserve authored key edits; allow Blender's standard Basis delta propagation.
  if any((item.co-prev).length>1e-5 and (item.co-(prev+new-oldbase)).length>1e-5 for item,prev,new,oldbase in zip(key.data,last,basis,lastbasis)):raise ValueError('Reference conversion paused: authored key edits detected')
  if record['mode']=='ABSOLUTE':result=[Vector(p) for p in points]
  elif record['mode']=='OBJECT':result=[p+d for p,d in zip(basis,delta)]
  else:result=[p+newframe@oldframe.transposed()@d for p,d,newframe,oldframe in zip(basis,delta,newframes,oldframes)]
  if not all(math.isfinite(n) for p in result for n in p):raise ValueError('Reference conversion paused: nonfinite result')
  plans[name]=result
 for name,points in plans.items():
  for item,co in zip(keys.key_blocks[name].data,points):item.co=co
 record['last_basis']=digest(basis);record['last_basis_positions']=[list(p) for p in basis];record['last_shapes']={name:[list(p) for p in points] for name,points in plans.items()};obj['shape_reference451']=json.dumps(record,allow_nan=False);obj.pop('shape_reference_error451',None);return True

def sync():
 global BUSY
 if BUSY:return .3
 BUSY=True
 try:
  for obj in list(bpy.data.objects):
   if obj.type!='MESH' or obj.mode!='OBJECT' or not obj.get('shape_reference451'):continue
   try:update(obj)
   except (ValueError,RuntimeError,KeyError,TypeError,ReferenceError) as error:obj['shape_reference_error451']=str(error)
 finally:BUSY=False
 return .3
@persistent
def on_frame(scene,*args):sync()
def register():
 if on_frame not in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.append(on_frame)
 if not bpy.app.timers.is_registered(sync):bpy.app.timers.register(sync,first_interval=.3,persistent=True)
def unregister():
 if on_frame in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(on_frame)
 if bpy.app.timers.is_registered(sync):bpy.app.timers.unregister(sync)
