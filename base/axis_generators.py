"""Retained axis construction editors. Native runtime fixtures describe tested scope."""
import bpy,math,json,hashlib
from pathlib import Path
from mathutils import Vector,Matrix
from bpy.app.handlers import persistent
from coordinates import C,to_blender,to_xsi
KINDS={'Extrusion Along Axis','Revolution Around Axis'}
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-axis-generators-442.json').read_text())
BUSY=False
PENDING=False
TIMER=None
GENERATION=0

def install(pp):
 labels={'inputreadregion':"Inputs construction mode",'subdivtype':'Subdivision Type','subdivu':'U','subdivv':'V','subdivuperspan':'U','subdivvperspan':'V','closeu':'Close U','closev':'Close V','startpos':'Start Position','length':'Length','fromcenter':'From Center','snapprof':'Snap to Profile','alongx':'Along X','alongy':'Along Y','alongz':'Along Z','revx':'Around X','revy':'Around Y','revz':'Around Z','localaxis':'Local Axis','startang':'Start Angle','ang':'Angle'}
 for kind in KINDS:
  native='ExtrusionAlongAxis' if kind.startswith('Extrusion') else 'RevolutionAroundAxis'
  case=next(c for c in REFERENCE['cases'] if c['kind']==native and c['label']=='default')
  pp.OPERATOR_KINDS.add(kind);specs=[]
  for v in case['parameters']:
   if v['name'] not in labels:continue
   s=dict(v,group=kind,label=labels[v['name']]);s['animatable']=bool(v['animatable'])
   if s['name']=='subdivtype':s['choices']=[(0,'Per Span'),(1,'Absolute')]
   if s['name']=='inputreadregion':s['choices']=[(0,'Modeling'),(1,'Shape Modeling'),(2,'Animation'),(3,'Secondary Shape (Result)')]
   specs.append(s)
  specs.append(dict(name='_hide_input',value=False,min=0,max=1,suggested_min=0,suggested_max=1,group=kind,label='Hide / Unhide Input',animatable=False));pp.SCHEMAS[kind]=specs

def defaults(kind):return __import__('primitive_parameters').defaults(kind)
def signature(obj):
 if obj.type!='MESH':return __import__('surface_primitives').signature(obj)
 d=obj.data;state=[__import__('sphere_parameters').fingerprint(d),[(f.material_index,f.use_smooth) for f in d.polygons],[(a.name,a.data_type,a.domain) for a in d.attributes if not a.name.startswith('.') and a.name not in {'position','edge_verts','corner_vert','corner_edge','uv_seam','sharp_edge'}]]
 return hashlib.sha256(repr(state).encode()).hexdigest()
def editable(obj):
 return bool(obj and obj.type in {'MESH','SURFACE'} and obj.mode=='OBJECT' and not obj.library and not obj.override_library and not obj.data.library and not obj.data.shape_keys and not obj.vertex_groups and not (obj.type=='MESH' and obj.data.uv_layers) and __import__('axis_safety').output_guard(obj) and signature(obj)==obj.get('openxsi_primitive_signature') and not (obj.type=='MESH' and __import__('texture_projection').has_projection(obj)))
def enabled(obj,key):return key!='inputreadregion' and not (obj['openxsi_primitive_kind'].startswith('Extrusion') and key in {'startpos','fromcenter'} and obj['openxsi_primitive']['snapprof'])

def knots(n,degree,cyclic):
 return list(range(n+2*degree+1)) if cyclic else [0.]*(degree+1)+[i/(n-degree) for i in range(1,n-degree)]+[1.]*(degree+1)

def evaluate(points,degree,cyclic,t):
 n=len(points);p=[Vector(v) for v in points]
 if cyclic:
  p=[p[i%n] for i in range(1-degree,n+1)];u=degree+(t%1)*n;kts=knots(n,degree,True)
 else:
  if t>=1:return p[-1].copy()
  if t<=0:return p[0].copy()
  u=t;kts=knots(n,degree,False)
 k=next((i for i in range(degree,len(p)) if kts[i]<=u<kts[i+1]),len(p)-1);d=[p[k-degree+j].copy() for j in range(degree+1)]
 for r in range(1,degree+1):
  for j in range(degree,r-1,-1):
   i=j+k-degree;den=kts[i+degree-r+1]-kts[i];a=(u-kts[i])/den if den else 0.;d[j]=(1-a)*d[j-1]+a*d[j]
 return d[degree]

def point(v):return Vector(v[:3])/v[3]
def source_profiles(source,p):
 if not source or source.type!='CURVE' or source.mode!='OBJECT':raise ValueError('Select an object-mode curve profile')
 if source.modifiers:raise ValueError('Curve modifiers need freezing before retained axis construction')
 result=[]
 for s in source.data.splines:
  if s.type=='BEZIER':
   count=len(s.bezier_points);ends=count if s.use_cyclic_u else count-1
   for i in range(ends):
    a=s.bezier_points[i];b=s.bezier_points[(i+1)%count];result.append(([Vector((*v,1.)) for v in (a.co,a.handle_right,b.handle_left,b.co)],3,False))
  else:
   degree=1 if s.type=='POLY' else s.order_u-1
   if s.type=='NURBS' and not s.use_cyclic_u and not s.use_endpoint_u:raise ValueError('Open uniform non-endpoint NURBS profiles need endpoint conversion first')
   pts=[Vector(v.co) for v in s.points]
   # Blender stores Euclidean XYZ with a separate rational weight.
   pts=[Vector((v.x*v.w,v.y*v.w,v.z*v.w,v.w)) for v in pts]
   if len(pts)<degree+1 or any(v.w<=0 for v in pts):raise ValueError('Profile requires enough points and positive NURBS weights')
   result.append((pts,degree,s.use_cyclic_u))
 if not result:raise ValueError('Select a nonempty curve profile')
 return result

def transform_h(v,m):
 w=v.w;q=m@Vector((v.x,v.y,v.z,w));return Vector(q)

def ring_controls(n,start,angle):
 h=math.radians(angle)/n;cyclic=abs(abs(angle)-360)<1e-7;ts=[i/n for i in range(n)] if cyclic else __import__('surface_primitives').greville(n)
 for i,t in enumerate(ts):
  radius=3/(2+math.cos(h))
  if not cyclic:radius=1 if i in {0,n+2} else 9/(8+math.cos(h)) if i in {1,n+1} else radius
  yield math.radians(start+angle*t),radius

def rotate_profile(v,axis,theta,radius):
 q=Vector(v[:3]);parallel=axis*q.dot(axis);radial=q-parallel;rot=Matrix.Rotation(theta,3,axis);xyz=parallel+radius*(rot@radial);return Vector((*xyz,v.w))

def refined(points,degree,cyclic,segments):
 # Exact linear refinement; cubic knot insertion retains the original curve.
 n=len(points);spans=n if cyclic else n-degree
 if degree==1:
  return [evaluate(points,degree,cyclic,i/segments) for i in range(segments+(not cyclic))],1,cyclic
 if segments==spans:return points,degree,cyclic
 if cyclic:raise ValueError('Surface profile refinement of cyclic cubic curves is not yet available; use Polygon Mesh or one subdivision per span')
 if segments%spans:raise ValueError('Surface profile subdivisions must be a multiple of the original span count')
 controls=[Vector(v) for v in points];ks=knots(n,degree,False)
 for j in range(1,segments):
  u=j/segments
  if any(abs(u-v)<1e-9 for v in ks):continue
  k=next(i for i in range(degree,len(controls)) if ks[i]<=u<ks[i+1]);multiplicity=sum(abs(v-u)<1e-9 for v in ks);q=[None]*(len(controls)+1)
  for i in range(k-degree+1):q[i]=controls[i]
  for i in range(k-multiplicity,len(controls)):q[i+1]=controls[i]
  for i in range(k-degree+1,k-multiplicity+1):
   a=(u-ks[i])/(ks[i+degree]-ks[i]);q[i]=a*controls[i]+(1-a)*controls[i-1]
  controls=q;ks.insert(k+1,u)
 return controls,degree,False

def grids(source,kind,p,surface=False):
 __import__('axis_safety').validate_parameters(kind,p)
 __import__('axis_safety').validate_source(source,bpy.context.scene)
 __import__('axis_safety').budget(source,kind,p)
 extrusion=kind.startswith('Extrusion');axis=Vector(tuple(float(p[('along' if extrusion else 'rev')+a]) for a in 'xyz'))
 if axis.length==0:raise ValueError('Enable at least one axis')
 if not extrusion:axis.normalize()
 if not extrusion and (abs(p['ang'])<.001 or abs(p['ang'])>360):raise ValueError('Revolution angle must be nonzero and within 360 degrees')
 matrix=source.matrix_world.copy();C4=C.to_4x4();native=C4.transposed()@matrix
 result=[];base_axis=axis.copy()
 if any(s.type=='BEZIER' for s in source.data.splines) and p['closeu' if extrusion else 'closev']:raise ValueError('Close the Bezier input itself before construction; forced closure of separate Bezier patches is unavailable')
 for controls,degree,cyclic in source_profiles(source,p):
  profile_axis='u' if extrusion else 'v';spans=len(controls) if cyclic else len(controls)-degree
  ns=int(p['subdiv'+profile_axis]) if p['subdivtype'] else spans*int(p['subdiv'+profile_axis+'perspan'])
  sweep_axis='v' if extrusion else 'u';nt=int(p['subdiv'+sweep_axis]) if p['subdivtype'] else (1 if extrusion else 8)*int(p['subdiv'+sweep_axis+'perspan'])
  if (ns+4)*(nt+4)>65536:raise ValueError('Retained construction is limited to 65,536 control cells')
  local=p['localaxis'];base=[transform_h(v,native) for v in controls];output_matrix=Matrix.Identity(4)
  if local:
   rotation=(native@C4).to_quaternion().to_matrix();axis=rotation@base_axis
   if not extrusion:
    axis.normalize();origin=native.translation;base=[Vector((v.x-origin.x*v.w,v.y-origin.y*v.w,v.z-origin.z*v.w,v.w)) for v in base];output_matrix.translation=origin
  profile_closed=bool(p['close'+profile_axis]) or cyclic
  if profile_closed and not cyclic:
   cyclic=True;spans=len(base)
   if not p['subdivtype']:ns=spans*int(p['subdiv'+profile_axis+'perspan'])
  if surface:profile,pdegree,pcyclic=refined(base,degree,cyclic,ns)
  else:profile=[evaluate(base,degree,cyclic,i/ns) for i in range(ns+(not profile_closed))];pdegree=degree;pcyclic=profile_closed
  if extrusion:
   if not p['snapprof']:
    xyz=[point(v) for v in base];center=(Vector(tuple(min(q[a] for q in xyz) for a in range(3)))+Vector(tuple(max(q[a] for q in xyz) for a in range(3))))/2;anchor=center+(xyz[0]-center)*(p['fromcenter']/100)
    profile=[Vector((v.x-anchor.x*v.w,v.y-anchor.y*v.w,v.z-anchor.z*v.w,v.w)) for v in profile]
   ts=__import__('surface_primitives').greville(nt) if surface or p['closev'] else [i/nt for i in range(nt+1)]
   rows=[[transform_h(Vector((v.x+axis.x*(p['length']*t+(0 if p['snapprof'] else p['startpos']))*v.w,v.y+axis.y*(p['length']*t+(0 if p['snapprof'] else p['startpos']))*v.w,v.z+axis.z*(p['length']*t+(0 if p['snapprof'] else p['startpos']))*v.w,v.w)),output_matrix) for v in profile] for t in ts]
   if not surface and p['closev']:
    rows=[[evaluate([row[i] for row in rows],3,True,j/len(ts)) for i in range(len(profile))] for j in range(len(ts))]
   result.append((rows,pcyclic,bool(p['closev']),pdegree,3))
  else:
   full=abs(abs(p['ang'])-360)<1e-7;closed=full or bool(p['closeu']);ring=list(ring_controls(nt,p['startang'],p['ang']))
   rows=[]
   for v in profile:
    rr=[rotate_profile(v,axis,theta,radius) for theta,radius in ring]
    if not surface:rr=[evaluate(rr,3,closed,i/(nt if closed else nt)) for i in range(nt+(not closed))]
    rows.append([transform_h(q,output_matrix) for q in rr])
   result.append((rows,closed,pcyclic,3,pdegree))
 for rows,*rest in result:
  if any(not math.isfinite(v) or abs(v)>1e30 for row in rows for q in row for v in q):raise ValueError('Generated coordinates exceed finite storage limits')
 return result

def mesh_data(source,kind,p):
 grids_data=grids(source,kind,p);verts=[];faces=[];lookup={}
 for rows,cu,cv,du,dv in grids_data:
  ids=[]
  for row in rows:
   index=[]
   for v in row:
    co=to_blender(point(v));key=tuple(round(a,7) for a in co)
    if key not in lookup:lookup[key]=len(verts);verts.append(co)
    index.append(lookup[key])
   ids.append(index)
  nv=len(rows);nu=len(rows[0])
  for j in range(nv if cv else nv-1):
   for i in range(nu if cu else nu-1):
    face=[ids[j][i],ids[j][(i+1)%nu],ids[(j+1)%nv][(i+1)%nu],ids[(j+1)%nv][i]];face=list(dict.fromkeys(face))
    if len(face)>=3:faces.append(face)
 if not verts or not faces:raise ValueError('Construction has no polygon area; adjust the profile or axis')
 d=bpy.data.meshes.new(kind);d.from_pydata(verts,[],faces);d.update()
 if not any(f.area>1e-12 for f in d.polygons):d['openxsi_axis_degenerate']=True
 return d

def surface_data(source,kind,p):
 patches=grids(source,kind,p,True);c=bpy.context
 if c.mode!='OBJECT':raise ValueError('Return to Object mode before rebuilding a NURBS surface')
 selected=list(c.selected_objects);active=c.view_layer.objects.active;temps=[];result=None
 try:
  for o in selected:o.select_set(False)
  for rows,cu,cv,du,dv in patches:
   nu=len(rows[0]);nv=len(rows)
   if (cu and nu<du+1) or (cv and nv<dv+1):raise ValueError('This periodic surface needs more control points; increase subdivisions')
   transpose=nu>nv;nr=nv if transpose else nu;nc=nu if transpose else nv
   d=bpy.data.curves.new(kind,'SURFACE');d.dimensions='3D';d.resolution_u=8;d.resolution_v=8
   for j in range(nr):
    s=d.splines.new('NURBS');s.points.add(nc-1)
    for i,v in enumerate(s.points):v.co=(i,j,0,1);v.select=True
    s.order_u=min((du if transpose else dv)+1,nc);s.use_endpoint_u=True
   o=bpy.data.objects.new('OpenXSI axis assembly',d);c.scene.collection.objects.link(o);temps.append(o);o.select_set(True);c.view_layer.objects.active=o
   bpy.ops.object.mode_set(mode='EDIT');bpy.ops.curve.make_segment();bpy.ops.object.mode_set(mode='OBJECT');s=d.splines[0]
   if len(d.splines)!=1 or (s.point_count_u,s.point_count_v)!=(nr,nc):raise ValueError('Unexpected NURBS surface assembly')
   for j in range(nc):
    for i in range(nr):
     v=rows[i][j] if transpose else rows[j][i];s.points[j*nr+i].co=(*to_blender(point(v)),v.w)
   s.order_u=(dv if transpose else du)+1;s.order_v=(du if transpose else dv)+1;s.use_cyclic_u=cv if transpose else cu;s.use_cyclic_v=cu if transpose else cv;s.use_endpoint_u=not s.use_cyclic_u;s.use_endpoint_v=not s.use_cyclic_v;o.select_set(False)
  for o in temps:o.select_set(True)
  c.view_layer.objects.active=temps[0]
  if len(temps)>1:bpy.ops.object.join()
  result=c.object.data.copy();return result
 finally:
  if c.object and c.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  for o in temps:
   try:d=o.data;bpy.data.objects.remove(o,do_unlink=True)
   except ReferenceError:continue
   if not d.users:bpy.data.curves.remove(d)
  for o in selected:
   if o.name in c.view_layer.objects and not o.hide_get():o.select_set(True)
  c.view_layer.objects.active=active

def source_signature(source):return hashlib.sha256((__import__('circle_geometry').signature(source)+repr(tuple(tuple(r) for r in source.matrix_world))).encode()).hexdigest()
def store(obj,p):
 obj['openxsi_axis_guard']=__import__('axis_safety').extra_signature(obj);obj['openxsi_primitive']=p;obj['openxsi_primitive_signature']=signature(obj);obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True);obj['openxsi_source_signature']=source_signature(obj['openxsi_axis_source'])
def rebuild(obj,p):
 if __import__('axis_safety').set_visibility(obj,p):return
 if not editable(obj):raise ValueError('Authored output geometry, shapes, weights and UV projections are preserved')
 source=obj.get('openxsi_axis_source')
 if not source:raise ValueError('The input profile is missing; the last generated result is preserved')
 kind=obj['openxsi_primitive_kind'];new=(surface_data if obj.type=='SURFACE' else mesh_data)(source,kind,p);old=obj.data
 for mat in old.materials:new.materials.append(mat)
 obj.data=new
 if old.users==0:(bpy.data.curves if obj.type=='SURFACE' else bpy.data.meshes).remove(old)
 source.hide_set(bool(p.get('_hide_input',False)));store(obj,p);obj.pop('openxsi_axis_error',None)
def create(c,kind,surface=False):
 source=c.object
 if not source or len(c.selected_objects)!=1:raise ValueError('Select one curve profile; multiple splines in that curve are supported')
 p=defaults(kind);new=(surface_data if surface else mesh_data)(source,kind,p);obj=bpy.data.objects.new(kind,new);c.collection.objects.link(obj);obj['openxsi_axis_source']=source;obj['openxsi_primitive_kind']=kind;store(obj,p)
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;return obj

def rows(op):
 p=__import__('primitive_canvas').values(op);result=[('toolbar','',0,24),('name','',30,19)];y=60
 groups=[('Inputs',[('axis_input','Hide / Unhide'),('axis_select','Select Input'), 'inputreadregion']+ [('info',line) for line in __import__('axis_safety').status_lines(__import__('primitive_canvas').object_for(op))]+[('info','Input deletion / generated UVs unavailable.')]),('Subdivisions',['subdivtype','subdivuperspan','subdivvperspan'] if not p['subdivtype'] else ['subdivtype','subdivu','subdivv']),('Open / Close',['closeu','closev'])]
 if op.kind.startswith('Extrusion'):groups += [('Extrusion',['startpos','length','fromcenter','snapprof']),('Extrusion Axis',['localaxis','alongx','alongy','alongz'])]
 else:groups += [('Revolution',['startang','ang']),('Revolution Axis',['localaxis','revx','revy','revz'])]
 for group,fields in groups:
  result.append(('group',group,y,16));y+=22
  for key in fields:
   if isinstance(key,tuple):result.append((key[0],key[1],y,16));y+=19;continue
   result.append(('enum' if key in {'subdivtype','inputreadregion'} else 'bool' if isinstance(p[key],bool) else 'number',key,y,18));y+=22
 return result

@persistent
def update(scene,depsgraph=None):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for o in list(scene.objects):
   if o.get('openxsi_primitive_kind') not in KINDS:continue
   if not editable(o):
    __import__('axis_safety').set_error(o,'Authored result protected; updates paused');continue
   source=o.get('openxsi_axis_source')
   if not source:
    __import__('axis_safety').set_error(o,'Input missing; last result preserved');continue
   if source.mode!='OBJECT':
    __import__('axis_safety').set_error(o,'Input edit in progress; updates paused');continue
   try:
    __import__('axis_safety').validate_source(source,scene)
    p=dict((o.evaluated_get(depsgraph) if depsgraph and o.animation_data else o)['openxsi_primitive'])
    if source_signature(source)!=o.get('openxsi_source_signature') or json.dumps(p,sort_keys=True)!=o.get('openxsi_primitive_applied'):rebuild(o,p)
    o.pop('openxsi_axis_error',None)
   except (ValueError,RuntimeError) as e:__import__('axis_safety').set_error(o,str(e))
 finally:BUSY=False

@persistent
def schedule(scene,depsgraph=None):
 global PENDING,TIMER
 if BUSY or PENDING or bpy.app.background:return
 PENDING=True;name=scene.name;generation=GENERATION
 def refresh():
  global PENDING,TIMER
  if generation!=GENERATION:return None
  PENDING=False;TIMER=None;target=bpy.data.scenes.get(name)
  if target:
   with bpy.context.temp_override(scene=target):update(target)
  return None
 TIMER=refresh;bpy.app.timers.register(refresh,first_interval=.05)

def clear_pending():
 global PENDING,TIMER,GENERATION,BUSY
 GENERATION+=1
 if TIMER and bpy.app.timers.is_registered(TIMER):bpy.app.timers.unregister(TIMER)
 TIMER=None;PENDING=False;BUSY=False

@persistent
def reset_after_load(dummy):
 clear_pending()
 for scene in bpy.data.scenes:
  with bpy.context.temp_override(scene=scene):update(scene)


class OPENXSI_OT_axis_generator(bpy.types.Operator):
 bl_idname='openxsi.axis_generator';bl_label='Axis Construction';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[(k,k,'') for k in sorted(KINDS)])
 surface:bpy.props.BoolProperty(default=False)
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT' and c.object and c.object.type=='CURVE'
 def execute(self,c):
  try:self.created_name=create(c,self.kind,self.surface).name;return {'FINISHED'}
  except (ValueError,RuntimeError) as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
 def invoke(self,c,event):
  status=self.execute(c)
  if status!={'FINISHED'}:return status
  window=c.window;area=c.area;name=self.created_name
  def show():
   obj=window.scene.objects.get(name)
   if obj and area in list(window.screen.areas):
    with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):__import__('primitive_canvas').open_editor(bpy.context,obj)
  bpy.app.timers.register(show,first_interval=.01);return status

def register():
 clear_pending()
 if reset_after_load not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(reset_after_load)
 bpy.utils.register_class(OPENXSI_OT_axis_generator)
 if update not in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.append(update)
 if schedule not in bpy.app.handlers.depsgraph_update_post:bpy.app.handlers.depsgraph_update_post.append(schedule)
def unregister():
 clear_pending()
 if reset_after_load in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(reset_after_load)
 for handlers,callback in [(bpy.app.handlers.frame_change_post,update),(bpy.app.handlers.depsgraph_update_post,schedule)]:
  if callback in handlers:handlers.remove(callback)
 bpy.utils.unregister_class(OPENXSI_OT_axis_generator)

