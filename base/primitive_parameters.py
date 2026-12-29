"""Native-derived polygon primitive parameters and bounded base-mesh evaluators."""
import bpy,json,math
from pathlib import Path
from bpy.app.handlers import persistent
NATIVE=json.loads(Path(__file__).with_name('reference').joinpath('native-primitives-389.json').read_text())['primitives']
LABELS={'ulength':'U Length','vlength':'V Length','length':'Length','radius':'Radius','height':'Height','sectionradius':'Section Radius','innerradius':'Inner Radius','outerradius':'Outer Radius','subdivu':'U','subdivv':'V','subdivbase':'Base','startuangle':'Start U','enduangle':'End U','startvangle':'Start V','endvangle':'End V','closevmax':'Close top end','closevmin':'Close bottom end','closebottom':'Close bottom','freq':'Geodesic Frequency','method':'Subdivision Method'}
ORDER={'Cube':['length'],'Grid':['ulength','vlength'],'Cylinder':['radius','height'],'Cone':['radius','height'],'Torus':['radius','sectionradius'],'Disc':['innerradius','outerradius'],'Icosahedron':['radius']}
def fields(kind):
 props=NATIVE[kind]['properties'];result=[]
 for group,keys,suffix in [(kind,ORDER[kind],'.'+kind.lower()),('Subdivisions',['subdivu','subdivv','subdivbase','freq','method'],'.polymsh.geom'),('Extent (Angles)',['startuangle','enduangle','startvangle','endvangle'],'.polymsh.geom'),('Closure',['closevmax','closevmin','closebottom'],'.polymsh.geom')]:
  source={p['name']:p for p in props[suffix]}
  for key in keys:
   if key in source:result.append(dict(source[key],group=group,label='Base Radius' if kind=='Cone' and key=='radius' else LABELS[key]))
 return result
SCHEMAS={k:fields(k) for k in ORDER}
# Native Icosahedron radius has no finite suggested range; use an explicit finite UI bound.
SCHEMAS['Icosahedron'][0].update(suggested_min='-50',suggested_max='50',slider_provenance='OpenXSI finite slider; native declaration is unbounded')
ORDER['Circle']=['radius']
SCHEMAS['Circle']=[dict(name='radius',value=4.,min='.01',max='1.79769313486e308',suggested_min='.01',suggested_max='50',group='Circle',label='Radius'),dict(name='subdivu',value=16,min='3',max='16384',suggested_min='3',suggested_max='24',group='Geometry',label='Subdivisions')]

CURVE_KINDS={'Circle','Arc','Spiral','Square'}
CURVE_NATIVE=json.loads(Path(__file__).with_name('reference').joinpath('native-curves-surfaces-437.json').read_text())['objects']
for kind in ['Arc','Spiral','Square']:
 fields_native=CURVE_NATIVE[kind+'/NurbsCurve']['parameters'];primary=fields_native['.'+kind.lower()];ORDER[kind]=[p['name'] for p in primary]
 SCHEMAS[kind]=[dict(p,group=kind,label={'startangle':'Start Angle','endangle':'End Angle','startradius':'Start Radius','endradius':'End Radius'}.get(p['name'],p['name'].title())) for p in primary]+[dict(p,group='Geometry',label='Subdivisions') for p in fields_native['.crvlist.geom']]

SURFACE_KINDS={'Surface '+name for name in ['Cube','Grid','Cylinder','Cone','Torus','Disc','Sphere']}
for kind in sorted(SURFACE_KINDS):
 native_kind=kind.removeprefix('Surface ');props=CURVE_NATIVE[native_kind+'/NurbsSurface']['parameters'];ORDER[kind]=[p['name'] for p in props['.'+native_kind.lower()]];specs=[]
 for p in props['.'+native_kind.lower()]:specs.append(dict(p,group=kind,label=LABELS.get(p['name'],p['name'].title())))
 for p in props['.surfmsh.geom']:
  group='Subdivisions' if p['name'].startswith('subdiv') else 'Extent (Angles)' if p['name'].endswith('angle') else 'Closure'
  specs.append(dict(p,group=group,label=LABELS.get(p['name'],p['name'].title())))
 SCHEMAS[kind]=specs

SOLID_KINDS={'Tetrahedron','Octahedron','Icosahedron','Dodecahedron'}
for kind in sorted(SOLID_KINDS):
 source=__import__('solid_primitives').BASE[kind]['parameters'];ORDER[kind]=['radius'];SCHEMAS[kind]=[dict(source['.'+kind.lower()][0],group=kind,label='Radius',suggested_min='-50',suggested_max='50',slider_provenance='Finite OpenXSI range; native slider unbounded')]
 for p in source.get('.polymsh.geom',[]):SCHEMAS[kind].append(dict(p,group='Subdivisions',label=LABELS[p['name']]))

IMPLICIT_KINDS={'Implicit '+name for name in __import__('implicit_helpers').KINDS}
for kind in sorted(IMPLICIT_KINDS):
 shape=kind.removeprefix('Implicit ');primary=__import__('implicit_helpers').PARAMETERS[shape]['parameters'];ORDER[kind]=[p['name'] for p in primary];SCHEMAS[kind]=[]
 for p in primary:
  template=next((q for q in SCHEMAS.get(shape,[]) if q['name']==p['name']),{})
  SCHEMAS[kind].append(dict(p,group=kind,label=LABELS.get(p['name'],p['name'].replace('radius',' Radius').replace('angle',' Angle').title()),suggested_min=template.get('suggested_min','0'),suggested_max=template.get('suggested_max','50')))

__import__('model_operator_parameters').install(__import__(__name__))
SCHEMAS['Geometry']=[];OPERATOR_KINDS.add('Geometry')
__import__('null_parameters').install(__import__(__name__))
__import__('light_parameters').install(__import__(__name__));__import__('camera_parameters').install(__import__(__name__))

__import__('axis_generators').install(__import__(__name__))

def defaults(kind):return {p['name']:p['value'] for p in SCHEMAS[kind]}
def validate(kind,p):
 for spec in SCHEMAS[kind]:
  key=spec['name'];v=p[key]
  if isinstance(spec['value'],bool):continue
  if not math.isfinite(v) or not float(spec['min'])<=v<=float(spec['max']):raise ValueError(spec['label']+' is outside its range')
 for axis in ['u','v']:
  if 'start'+axis+'angle' in p and p['start'+axis+'angle']>=p['end'+axis+'angle']:raise ValueError('End angle must exceed start angle')
 if kind=='Disc' and p['innerradius']>=p['outerradius']:raise ValueError('Outer Radius must exceed Inner Radius')
 if kind=='Torus' and p['subdivv']<3:raise ValueError('Torus V below 3 native degenerate topology is not implemented')
 u=max(3,int(p.get('subdivu',1)));v=max(2,int(p.get('subdivv',1)));b=int(p.get('subdivbase',1))
 if 2*(u*v+u*b+v*b)>262144:raise ValueError('This build supports at most 262,144 primitive cells')
def geometry(kind,p):
 validate(kind,p)
 if kind in SOLID_KINDS:return __import__('solid_primitives').geometry(kind,p)
 verts=[];faces=[];lookup={}
 def vertex(co):
  # Native Y-up -> Blender Z-up, a rotation preserving handedness.
  xyz=(co[0],-co[2],co[1]);key=tuple(round(x,9) for x in xyz)
  if key not in lookup:lookup[key]=len(verts);verts.append(xyz)
  return lookup[key]
 def patch(fn,nu,nv,reverse=False):
  rows=[[vertex(fn(i/nu,j/nv)) for j in range(nv+1)] for i in range(nu+1)]
  for i in range(nu):
   for j in range(nv):
    f=[rows[i][j],rows[i][j+1],rows[i+1][j+1],rows[i+1][j]]
    f=list(dict.fromkeys(f))
    if len(f)>=3:faces.append(tuple(reversed(f)) if reverse else tuple(f))
 u=int(p.get('subdivu',1));v=int(p.get('subdivv',1));b=int(p.get('subdivbase',1))
 if kind=='Cube':
  l=p['length'];c=lambda t:l*(t-.5)
  for side in [-.5,.5]:
   patch(lambda a,z:(c(a),c(z),l*side),u,v,side>0)
   patch(lambda a,z:(c(a),l*side,c(z)),u,b,side<0)
   patch(lambda a,z:(l*side,c(a),c(z)),v,b,side>0)
 elif kind=='Grid':patch(lambda a,z:(p['ulength']*(a-.5),0,p['vlength']*(z-.5)),u,v)
 elif kind in {'Torus','Disc'}:
  u=max(3,u);v=max(3,v) if kind=='Torus' else v
  def point(a,z):
   angle=math.radians(p['startuangle']+(p['enduangle']-p['startuangle'])*a)
   if kind=='Disc':r=p['innerradius']+(p['outerradius']-p['innerradius'])*z;y=0
   else:
    t=math.radians(p['startvangle']+(p['endvangle']-p['startvangle'])*z);r=p['radius']+p['sectionradius']*math.cos(t);y=p['sectionradius']*math.sin(t)
   return (-r*math.cos(angle),y,r*math.sin(angle))
  patch(point,u,v,kind=='Torus')
 elif kind in {'Cylinder','Cone'}:
  u=max(3,u);v=max(1,v);r=p['radius'];h=p['height'];bottom=-h/3 if kind=='Cone' else -h/2
  def radial(a,z,rr):
   angle=math.radians(p['startuangle']+(p['enduangle']-p['startuangle'])*a);return (-rr*math.cos(angle),bottom+h*z,rr*math.sin(angle))
  patch(lambda a,z:radial(a,z,r*(1-z) if kind=='Cone' else r),u,v,True)
  if p.get('closebottom',p.get('closevmin',False)):patch(lambda a,z:radial(a,0,r*z),u,b,True)
  if kind=='Cylinder' and p['closevmax']:patch(lambda a,z:radial(a,1,r*z),u,b)
 elif kind=='Icosahedron':
  native=NATIVE[kind]['cases'][0];verts=[(x*p['radius']/4,-z*p['radius']/4,y*p['radius']/4) for x,y,z in native['points']];faces=native['faces']
 return verts,faces

def editable(obj):
 if obj and obj.get('openxsi_primitive_kind') in __import__('axis_generators').KINDS:return __import__('axis_generators').editable(obj)
 if obj and not getattr(obj,'_openxsi_operation_proxy',False) and obj.get('openxsi_primitive_kind')=='Light':return __import__('light_parameters').editable(obj)
 if obj and not getattr(obj,'_openxsi_operation_proxy',False) and obj.get('openxsi_primitive_kind')=='Camera':return __import__('camera_parameters').editable(obj)
 if obj and not getattr(obj,'_openxsi_operation_proxy',False) and obj.get('openxsi_primitive_kind')=='Null':return __import__('null_parameters').editable(obj)
 if not obj or obj.library or getattr(obj,'override_library',None) or (obj.data and obj.data.library):return False
 if obj and not getattr(obj,'_openxsi_operation_proxy',False) and obj.get('openxsi_geometry_preset'):return not obj.library and not obj.data.library
 if getattr(obj,'_openxsi_operation_proxy',False):return obj.editable()
 if obj and obj.get('openxsi_primitive_kind') in IMPLICIT_KINDS:return __import__('circle_geometry').editable(obj)
 if obj and obj.get('openxsi_primitive_kind') in SURFACE_KINDS:return __import__('surface_primitives').editable(obj)
 if obj and obj.get('openxsi_primitive_kind') in CURVE_KINDS:return __import__('circle_geometry').editable(obj)
 import sphere_parameters as sp
 return bool(obj and obj.type=='MESH' and obj.mode=='OBJECT' and obj.get('openxsi_primitive') and not obj.data.shape_keys and not obj.vertex_groups and obj.get('openxsi_primitive_signature')==sp.fingerprint(obj.data) and not __import__('texture_projection').has_projection(obj))
def rebuild(obj,p):
 if obj.get('openxsi_primitive_kind') in __import__('axis_generators').KINDS:return __import__('axis_generators').rebuild(obj,p)
 if obj.get('openxsi_primitive_kind')=='Light':return __import__('light_parameters').rebuild(obj,p)
 if obj.get('openxsi_primitive_kind')=='Camera':return __import__('camera_parameters').rebuild(obj,p)
 if obj.get('openxsi_primitive_kind')=='Null':return __import__('null_parameters').rebuild(obj,p)
 if not getattr(obj,'_openxsi_operation_proxy',False) and obj.get('openxsi_geometry_preset'):
  if p:raise ValueError('Stored geometry has no creation parameters')
  return
 if getattr(obj,'_openxsi_operation_proxy',False):validate(obj['openxsi_primitive_kind'],p);return obj.rebuild(p)
 if obj.get('openxsi_primitive_kind') in IMPLICIT_KINDS:return __import__('implicit_helpers').rebuild(obj,p)
 if obj.get('openxsi_primitive_kind') in SURFACE_KINDS:return __import__('surface_primitives').rebuild(obj,p)
 if obj.get('openxsi_primitive_kind') in CURVE_KINDS:return __import__('curve_primitives').rebuild(obj,p)
 if not editable(obj):raise ValueError('Authored geometry, UV projections, shape keys and weights are preserved; rebuild unavailable')
 verts,faces=geometry(obj['openxsi_primitive_kind'],p);mesh=bpy.data.meshes.new(obj.data.name);mesh.from_pydata(verts,[],faces);mesh.update();old=obj.data
 __import__('selection_sets').transfer(old,mesh)
 for mat in old.materials:mesh.materials.append(mat)
 obj.data=mesh
 if old.users==0:bpy.data.meshes.remove(old)
 obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=__import__('sphere_parameters').fingerprint(mesh)
 obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
def create(c,kind):
 if kind=='Null':return __import__('null_parameters').create(c)
 if kind in IMPLICIT_KINDS:return __import__('implicit_helpers').create(c,kind.removeprefix('Implicit '))
 if kind in SURFACE_KINDS:return __import__('surface_primitives').create(c,kind)
 if kind in CURVE_KINDS:return __import__('curve_primitives').create(c,kind)
 p=defaults(kind);verts,faces=geometry(kind,p);mesh=bpy.data.meshes.new(kind);mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new(kind.lower(),mesh);c.collection.objects.link(obj)
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;obj.location=c.scene.cursor.location
 obj['openxsi_primitive_kind']=kind;obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=__import__('sphere_parameters').fingerprint(mesh);obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
 return obj
@persistent
def animate(scene,depsgraph=None):
 for obj in scene.objects:
  if obj.get('openxsi_primitive_kind')in {'Camera','Light'}|__import__('axis_generators').KINDS:continue
  if not obj.get('openxsi_primitive') or not obj.animation_data or not editable(obj):continue
  source=obj.evaluated_get(depsgraph) if depsgraph else obj;p=dict(source.get('openxsi_primitive',{}))
  if json.dumps(p,sort_keys=True)==obj.get('openxsi_primitive_applied'):continue
  try:rebuild(obj,p)
  except ValueError:continue
class OPENXSI_OT_primitive_parameters(bpy.types.Operator):
 bl_idname='openxsi.primitive_parameters';bl_label='Primitive';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[(x,x,'') for x in ORDER])
 object_name:bpy.props.StringProperty()
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 def execute(self,c):
  create(c,self.kind);return {'FINISHED'}
 def invoke(self,c,event):
  obj=create(c,self.kind)
  if not obj or not obj.get('openxsi_primitive'):return {'CANCELLED'}
  __import__('primitive_canvas').open_editor(c,obj);return {'FINISHED'}
def register():
 __import__('axis_generators').register();__import__('camera_parameters').register();__import__('light_parameters').register();__import__('null_parameters').register();__import__('model_operator_parameters').register();__import__('solid_primitives').register();bpy.utils.register_class(OPENXSI_OT_primitive_parameters);bpy.app.handlers.frame_change_post.append(animate);__import__('primitive_canvas').register()
def unregister():
 __import__('primitive_canvas').unregister()
 if animate in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(animate)
 bpy.utils.unregister_class(OPENXSI_OT_primitive_parameters);__import__('solid_primitives').unregister();__import__('model_operator_parameters').unregister();__import__('null_parameters').unregister();__import__('light_parameters').unregister();__import__('camera_parameters').unregister();__import__('axis_generators').unregister()

