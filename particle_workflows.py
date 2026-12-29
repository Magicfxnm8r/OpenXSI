"""Bounded CPU particle workflows. Not an ICE graph interpreter or native cache format.
World-space points, static triangle emitters/colliders, deterministic seeded replay.
"""
import bpy,json,math,random,hashlib,copy
from pathlib import Path
from mathutils import Vector,Euler
from mathutils.bvhtree import BVHTree
from bpy.app.handlers import persistent
PATHS=json.loads(Path(__file__).with_name('particle_routes.json').read_text(encoding='utf-8'))
MAPPINGS={p:('openxsi.particle_workflow',{'path':p}) for p in PATHS}
STATE={};BUSY=False
MAX_POINTS=512;MAX_STEPS=256;MAX_OPS=64

def config(obj):return json.loads(obj['openxsi_particle_config'])
def store(obj,cfg):obj['openxsi_particle_config']=json.dumps(cfg,allow_nan=False);STATE.pop(obj.as_pointer(),None)
def active(c):return c.object if c.object and c.object.get('openxsi_particles') else None
def target(obj,op):return obj.get('particle_target_'+str(op['uid']))
def editable(obj):
 if obj.library or obj.override_library or obj.data.library or obj.data.override_library or obj.data.users!=1 or obj.data.shape_keys:raise ValueError('Use local, unshared, ordinary mesh data')
 if obj.mode!='OBJECT':raise ValueError('Use Object mode')
 if any(m.type!='NODES' or not (m.node_group and m.node_group.get('openxsi_particle_visual')) for m in obj.modifiers):raise ValueError('Unowned particle modifiers are preserved')
 if any(abs(obj.matrix_world[i][j]-(1 if i==j else 0))>1e-6 for i in range(4) for j in range(4)):raise ValueError('Particle container must retain its identity transform')

def mesh_snapshot(obj):
 if not obj or obj.type!='MESH' or len(obj.data.vertices)>65536 or not obj.data.polygons:raise ValueError('Choose a mesh surface with 1 to 65536 vertices')
 if obj.animation_data or obj.modifiers or obj.constraints or (obj.parent and obj.parent.animation_data):raise ValueError('This solver supports static, unmodified surface references only')
 mesh=obj.data;mesh.calc_loop_triangles();verts=[obj.matrix_world@v.co for v in mesh.vertices]
 if not all(math.isfinite(x) for v in verts for x in v):raise ValueError('Surface has nonfinite coordinates')
 tris=[tuple(t.vertices) for t in mesh.loop_triangles]
 return verts,tris

def tree(obj):
 v,t=mesh_snapshot(obj);return BVHTree.FromPolygons(v,t,all_triangles=True)
def inside(bvh,pos):
 # Odd ray intersections, suitable for closed watertight meshes only.
 direction=Vector((.923,.371,.107)).normalized();count=0;start=Vector(pos)
 for _ in range(256):
  hit,normal,index,distance=bvh.ray_cast(start,direction,1e6)
  if hit is None:return bool(count%2)
  count+=1;start=hit+direction*1e-5
 raise ValueError('Volume ray exceeded 256 intersections')

def sample_surface(emitter,rng,weightmap=''):
 verts,tris=mesh_snapshot(emitter);weights=[];group=emitter.vertex_groups.get(weightmap) if weightmap else None
 if weightmap and group is None:raise ValueError('Emitter vertex group is missing')
 def weight(i):
  try:return group.weight(i)
  except RuntimeError:return 0.
 for t in tris:
  area=(verts[t[1]]-verts[t[0]]).cross(verts[t[2]]-verts[t[0]]).length/2
  weights.append(area*(sum(weight(i) for i in t)/3 if group else 1))
 if sum(weights)<=1e-12:raise ValueError('Emitter has no positive weighted area')
 t=rng.choices(tris,weights=weights,k=1)[0];u=math.sqrt(rng.random());v=rng.random();a,b,c=1-u,u*(1-v),u*v
 point=verts[t[0]]*a+verts[t[1]]*b+verts[t[2]]*c;normal=(verts[t[1]]-verts[t[0]]).cross(verts[t[2]]-verts[t[0]]).normalized()
 return point,normal

def record(i,p,v,life=3,size=.08):return dict(id=i,p=list(p),v=list(v),origin=list(p),age=0.,life=life,mass=1.,size=size,color=[.5,.7,1.,1.],rotation=[0.,0.,0.],state=0,trail=[list(p)],depth=0)
def attributes(obj,particles):
 mesh=obj.data;mesh.clear_geometry();mesh.from_pydata([p['p'] for p in particles],[],[])
 fields={'ice_id':('INT','id'),'ice_age':('FLOAT','age'),'ice_age_limit':('FLOAT','life'),'ice_mass':('FLOAT','mass'),'ice_size':('FLOAT','size'),'ice_state':('INT','state'),'ice_velocity':('FLOAT_VECTOR','v'),'ice_rotation':('FLOAT_VECTOR','rotation'),'ice_color':('FLOAT_COLOR','color')}
 for name,(kind,key) in fields.items():
  attr=mesh.attributes.get(name) or mesh.attributes.new(name,kind,'POINT');field='vector' if kind=='FLOAT_VECTOR' else 'color' if kind=='FLOAT_COLOR' else 'value'
  for item,p in zip(attr.data,particles):setattr(item,field,p[key])
 mesh.update()
def signature(obj):
 return hashlib.sha256(repr(([(tuple(v.co)) for v in obj.data.vertices],[(a.name,[tuple(d.vector) if a.data_type=='FLOAT_VECTOR' else tuple(d.color) if a.data_type=='FLOAT_COLOR' else d.value for d in a.data]) for a in obj.data.attributes if a.name.startswith('ice_')])).encode()).hexdigest()

def visual(obj,instance=None):
 mod=next((m for m in obj.modifiers if (m.node_group and m.node_group.get('openxsi_particle_visual'))),None)
 if not mod:mod=obj.modifiers.new('Particles — host instances','NODES')
 old=mod.node_group;group=bpy.data.node_groups.new('OpenXSI Particle Display','GeometryNodeTree');mod.node_group=group;group['openxsi_particle_visual']=True
 if old and not old.users:bpy.data.node_groups.remove(old)
 group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=group.nodes;links=group.links;inp=nodes.new('NodeGroupInput');out=nodes.new('NodeGroupOutput');inst=nodes.new('GeometryNodeInstanceOnPoints');links.new(inp.outputs['Geometry'],inst.inputs['Points'])
 if instance:
  node=nodes.new('GeometryNodeObjectInfo');node.inputs['Object'].default_value=instance;node.inputs['As Instance'].default_value=True;links.new(node.outputs['Geometry'],inst.inputs['Instance'])
 else:
  node=nodes.new('GeometryNodeMeshIcoSphere');node.inputs['Radius'].default_value=1.;node.inputs['Subdivisions'].default_value=1;links.new(node.outputs['Mesh'],inst.inputs['Instance'])
 for name,socket in [('ice_size','Scale'),('ice_rotation','Rotation')]:
  node=nodes.new('GeometryNodeInputNamedAttribute');node.data_type='FLOAT' if name=='ice_size' else 'FLOAT_VECTOR';node.inputs['Name'].default_value=name;links.new(node.outputs['Attribute'],inst.inputs[socket])
 real=nodes.new('GeometryNodeRealizeInstances');links.new(inst.outputs['Instances'],real.inputs['Geometry'])
 mat=obj.get('particle_material')
 if not mat:
  mat=bpy.data.materials.new('Particle Color');mat.use_nodes=True;attr=mat.node_tree.nodes.new('ShaderNodeAttribute');attr.attribute_name='ice_color';bsdf=mat.node_tree.nodes.get('Principled BSDF');mat.node_tree.links.new(attr.outputs['Color'],bsdf.inputs['Base Color']);obj['particle_material']=mat
 material=nodes.new('GeometryNodeSetMaterial');material.inputs['Material'].default_value=mat;links.new(real.outputs['Geometry'],material.inputs['Geometry']);links.new(material.outputs['Geometry'],out.inputs['Geometry'])

def new_cloud(c,label,rate=4,life=3,speed=1,seed=1):
 mesh_snapshot(c.object);emitter=c.object;sample_surface(emitter,random.Random(seed))
 data=bpy.data.meshes.new('Particle Data');obj=bpy.data.objects.new(label,data);c.collection.objects.link(obj);obj['openxsi_particles']=True;obj['particle_emitter']=emitter
 cfg=dict(schema=1,start=c.scene.frame_current,rate=rate,life=life,speed=speed,seed=seed,ops=[],max_points=MAX_POINTS)
 store(obj,cfg);visual(obj)
 for o in c.selected_objects:o.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;return obj

def nearest_curve(obj,p):
 if not obj or obj.type!='CURVE' or obj.animation_data or obj.modifiers or any(s.type!='POLY' for s in obj.data.splines):raise ValueError('Use a static polygon curve')
 best=None
 for s in obj.data.splines:
  for a,b in zip(s.points,s.points[1:]):
   a=obj.matrix_world@Vector(a.co[:3]);b=obj.matrix_world@Vector(b.co[:3]);delta=b-a
   t=max(0,min(1,(p-a).dot(delta)/max(delta.length_squared,1e-20)));q=a+delta*t;d=(p-q).length
   if best is None or d<best[0]:best=(d,q,delta.normalized())
 if best is None:raise ValueError('Curve has no segments')
 return best

def validate_op(obj,op):
 if op['path'] not in PATHS:raise ValueError('Unknown particle route')
 if len(config(obj)['ops'])>=MAX_OPS:raise ValueError('At most 64 operations per cloud')
 if not all(math.isfinite(v) for v in [op['amount'],*op['vector'],*op['color']]):raise ValueError('Use finite parameters')
 label=op['path'].split('/')[-1];ref=target(obj,op)
 if label in {'Align to Camera','Visibility From Camera Trigger'} and (not ref or ref.type!='CAMERA'):raise ValueError('Choose a camera target')
 surface={'Distance to Surface Trigger','Inside Geometry Trigger','Weightmap Value Trigger','Align to Surface','Bounce off Surface','Delete by Volume','Delete on Collision','Flow around Surface','Slide on Surface','Spawn on Collision','Stick to Surface'}
 if label in surface:mesh_snapshot(ref)
 if label=='Flow along Curve':nearest_curve(ref,Vector((0,0,0)))
 if label in {'Null Controller','Point','Use Instance Geometry','Add Geometry','Control Instance Animation'} and not ref:raise ValueError('Choose a target object')
 if label=='Use Instance Geometry' and (ref==obj or ref.type not in {'MESH','CURVE'}):raise ValueError('Choose an independent mesh or curve instance')
 if label=='Control Instance Animation' and (ref.type!='MESH' or not ref.animation_data or not ref.animation_data.action):raise ValueError('Choose a mesh with a local object action')
 if label=='Weightmap Value Trigger' and (not op['group'] or not ref.vertex_groups.get(op['group'])):raise ValueError('Choose a target vertex group')
 if label=='Emit from Weightmap':sample_surface(obj['particle_emitter'],random.Random(1),op['group'])
 if label=='Every Nth Particle Trigger' and op['integer']<1:raise ValueError('Nth value must be positive')
 if label=='Add Geometry' and (ref==obj or ref.type!='MESH'):raise ValueError('Choose an independent mesh')

def append(obj,op,ref=None):
 editable(obj)
 if config(obj).get('bullet'):raise ValueError('Bullet burst accepts inspectors/cache only; ICE force and emission operations do not control Bullet')
 if obj.get('particle_signature') and signature(obj)!=obj['particle_signature']:raise ValueError('Particle output was edited; reset explicitly before adding operations')
 key='particle_target_'+str(op['uid'])
 if ref:obj[key]=ref
 try:validate_op(obj,op)
 except Exception:
  obj.pop(key,None);raise
 cfg=config(obj);cfg['ops'].append(op);store(obj,cfg)
 if op['path'].endswith('/Use Instance Geometry'):visual(obj,ref)
 if op['path'].endswith('/Control Instance Animation'):
  for mod in obj.modifiers:mod.show_viewport=False;mod.show_render=False

def trigger(obj,op,p,bvh,frame,c):
 label=op['path'].split('/')[-1];pos=Vector(p['p']);v=Vector(p['v']);a=op['amount'];n=op['integer'];ref=target(obj,op)
 if label=='Every Nth Particle Trigger':return p['id']%n==0
 if label=='Particle ID Trigger':return p['id']==n
 if label=='Particle Age Trigger':return p['age']>=a
 if label=='Particle Position Trigger':return pos[op.get('axis',2)]>=a
 if label=='Particle Reached Age Limit Trigger':return p['age']>=p['life']
 if label=='Particle Velocity Trigger':return v.length>=a
 if label=='Random Probability Trigger':return random.Random(p['id']*8389+frame*199+op['uid']).random()<max(0,min(1,a))
 if label=='Distance to Surface Trigger':return bvh.find_nearest(pos)[3]<=a
 if label=='Inside Geometry Trigger':return inside(bvh,pos)
 if label=='Visibility From Camera Trigger':
  from bpy_extras.object_utils import world_to_camera_view
  co=world_to_camera_view(c.scene,ref,pos);return co.z>0 and 0<=co.x<=1 and 0<=co.y<=1
 if label=='Weightmap Value Trigger':
  vs,_=mesh_snapshot(ref);i=min(range(len(vs)),key=lambda i:(vs[i]-pos).length_squared)
  try:return ref.vertex_groups[op['group']].weight(i)>=a
  except RuntimeError:return False
 return False

def birth(obj,cfg,i,frame,c):
 rng=random.Random(cfg['seed']*1000003+i);ops=cfg['ops']
 emission=cfg.get('position_emission')
 if emission:
  from basic_emission import initial_particle
  p,normal=initial_particle(emission,rng,i,cfg)
 else:
  group=next((o['group'] for o in ops if o['path'].endswith('/Emit from Weightmap')),'')
  pos,normal=sample_surface(obj['particle_emitter'],rng,group)
  p=record(i,pos,normal*cfg['speed'],cfg['life'])
 for op in ops:
  if '/On Emission/Particles/' not in op['path']:continue
  label=op['path'].split('/')[-1];a=op['amount']
  if label=='Offset Emitter':p['p']=list(Vector(p['p'])+Vector(op['vector']));p['origin']=p['p'][:]
  elif label=='Randomize Color':p['color']=[rng.random()*v for v in op['color'][:3]]+[op['color'][3]]
  elif label=='Randomize Direction':p['v']=list((normal+Vector([rng.uniform(-a,a) for _ in range(3)])).normalized()*Vector(p['v']).length)
  elif label=='Randomize Mass':p['mass']=max(.001,rng.uniform(.001,max(.001,a)))
  elif label=='Randomize Size':p['size']=max(.001,rng.uniform(.001,max(.001,a)))
  elif label=='Randomize Speed':p['v']=list(Vector(p['v']).normalized()*rng.uniform(0,max(0,a)))
  elif label=='Set Age Limit':p['life']=max(.001,a)
 if cfg.get('intersection'):
  source=cfg['intersection'];p['p']=source[i%len(source)][:];p['origin']=p['p'][:];p['trail']=[p['p'][:]]
 p['color']=cfg.get('color',p['color'])[:]
 return p

def step(obj,cfg,ps,next_id,frame,c):
 dt=c.scene.render.fps_base/c.scene.render.fps;execution=cfg.get('ice_execution',{});simulate=execution.get('simulate',True)
 ops=cfg['ops'] if simulate else [];out=[] if simulate else list(ps);spawn=[];trees={}
 for op in ops:
  ref=target(obj,op)
  if ref and ref.type=='MESH' and ('/Collision/Particles/' in op['path'] and not op['path'].endswith('/Flow along Curve') or op['path'].endswith(('Distance to Surface Trigger','Inside Geometry Trigger','Weightmap Value Trigger'))):trees[op['uid']]=tree(ref)
 for original in (ps if simulate else ()):
  p=copy.deepcopy(original);pos=Vector(p['p']);prev=pos.copy();vel=Vector(p['v']);p['age']+=dt;alive=True
  for op in ops:
   path=op['path'];label=path.split('/')[-1];a=op['amount'];vec=Vector(op['vector']);ref=target(obj,op);bvh=trees.get(op['uid'])
   if '/Force/Particles/' in path:
    if label in {'Gravity','Wind'}:vel+=vec*a*dt/max(.001,p['mass'])
    elif label=='Drag':vel*=math.exp(-max(0,a)*dt)
    elif label in {'Point','Null Controller'}:
     delta=ref.matrix_world.translation-pos;vel+=delta.normalized()*a*dt/max(.001,p['mass'])
    elif label in {'Coagulate','Neighboring'}:
     nearby=[Vector(q['p'])-pos for q in ps if q['id']!=p['id'] and (Vector(q['p'])-pos).length<max(.001,op['radius'])][:64]
     if nearby:vel+=(sum(nearby,Vector())/len(nearby))*(a*dt*(1 if label=='Coagulate' else -1))
   elif label in {'Add Curl Noise','Turbulize Velocity'}:
    x,y,z=pos;phase=frame*dt;noise=Vector((math.cos(y+phase)-math.sin(z),math.cos(z+phase)-math.sin(x),math.cos(x+phase)-math.sin(y)))
    vel+=noise*a*dt
  pos+=vel*dt
  for op in ops:
   path=op['path'];label=path.split('/')[-1];a=op['amount'];ref=target(obj,op);bvh=trees.get(op['uid'])
   p['p']=list(pos);p['v']=list(vel)
   if '/State Machine/' in path:
    if label=='Add State':p['state']=op['integer']
    elif (op['from_state']<0 or p['state']==op['from_state']) and trigger(obj,op,p,bvh,frame,c):p['state']=op['integer']
   elif label=='Delete At Age Limit' and p['age']>=p['life']:alive=False
   elif label=='Kill Particles' and (op['from_state']<0 or p['state']==op['from_state']):alive=False
   elif label=='Stick to Location':pos=Vector(p['origin']);vel=Vector()
   elif label in {'Modify Color','Modify Color at Age Limit'}:
    t=min(1,p['age']/max(.001,p['life'])) if label.endswith('Age Limit') else max(0,min(1,a));p['color']=[x+(y-x)*t for x,y in zip(p['color'],op['color'])]
   elif label in {'Spin Particles','Roll Particles'}:p['rotation']=[x+y*a*dt for x,y in zip(p['rotation'],op['vector'])]
   elif label=='Align on Velocity' and vel.length>1e-9:p['rotation']=list(vel.to_track_quat('Z','Y').to_euler())
   elif label=='Align to Camera':
    delta=ref.matrix_world.translation-pos
    if delta.length:p['rotation']=list(delta.to_track_quat('Z','Y').to_euler())
   elif label=='Spawn Trails' and p['depth']==0 and frame%max(1,op['integer'])==0:spawn.append((p,pos.copy(),vel.copy()))
   elif '/Collision/Particles/' in path:
    if label=='Flow along Curve':
     dist,q,tangent=nearest_curve(ref,pos);vel=tangent*a+(q-pos)*op['radius']
    elif label=='Delete by Volume':alive=alive and not inside(bvh,pos)
    else:
     delta=pos-prev;hit=None;normal=None
     if delta.length>1e-10:hit,normal,index,d=bvh.ray_cast(prev,delta.normalized(),delta.length+1e-6)
     if hit is None:
      q,n,index,d=bvh.find_nearest(pos)
      if d is not None and d<=op['radius']:hit,normal=q,n
     if hit is not None:
      if normal.dot(prev-hit)<0:normal=-normal
      incoming=vel.dot(normal)<-1e-6
      if label=='Delete on Collision':alive=False
      elif label=='Spawn on Collision' and incoming and p['depth']==0:spawn.append((p,hit+normal*op['radius'],vel-normal*2*vel.dot(normal)))
      elif label=='Align to Surface':p['rotation']=list(normal.to_track_quat('Z','Y').to_euler())
      elif label=='Stick to Surface':pos=hit+normal*op['radius'];vel=Vector()
      elif label=='Bounce off Surface' and incoming:pos=hit+normal*op['radius'];vel-=normal*(1+max(0,min(1,a)))*vel.dot(normal)
      elif label in {'Slide on Surface','Flow around Surface'}:vel-=normal*vel.dot(normal);pos=hit+normal*op['radius'];vel+=normal*max(0,a)*dt if label=='Flow around Surface' else Vector()
  p['p']=list(pos);p['v']=list(vel);p['trail']=(p['trail']+[list(pos)])[-32:]
  if alive:out.append(p)
 for parent,pos,vel in spawn[:MAX_POINTS-len(out)]:
  q=record(next_id,pos,vel,parent['life'],parent['size']);q['depth']=1;next_id+=1;out.append(q)
 ranges=[o for o in cfg['ops'] if o['path'].endswith('/Limit Time Range')];emit=not ranges or all(o['integer']<=frame<=o['end'] for o in ranges)
 if simulate and cfg.get('strands')=='Dynamic Strands':
  from particle_special import dynamic_rope
  for p in out:dynamic_rope(p,dt)
 if emit and execution.get('emit',True):
  rate=cfg['rate']
  emission=cfg.get('position_emission')
  if emission:
   from basic_emission import births
   rate=births(emission,rate,frame-cfg['start'],dt)
  for _ in range(min(rate,MAX_POINTS-len(out))):out.append(birth(obj,cfg,next_id,frame,c));next_id+=1
 return out,next_id

def strands(obj,ps,cfg):
 ops=cfg['ops'];strandops=[o for o in ops if '/Strands/' in o['path']];mode=cfg.get('strands')
 if not strandops and not mode:
  child=obj.get('particle_strands')
  if child and child.get('particle_owner')==obj:bpy.data.objects.remove(child,do_unlink=True)
  obj.pop('particle_strands',None)
  return
 child=obj.get('particle_strands')
 if not child:
  data=bpy.data.curves.new('Particle Strands','CURVE');child=bpy.data.objects.new('Particle Strands',data);bpy.context.collection.objects.link(child);obj['particle_strands']=child;child['particle_owner']=obj
 if child.get('particle_owner')!=obj:raise ValueError('Strand output ownership changed')
 strand_tips={}
 data=child.data;data.splines.clear();data.dimensions='3D';data.bevel_depth=.01
 for p in ps:
  root=Vector(p['p']);n=16;total=1.;direction=Vector((0,0,-1));trail=mode=='Strands Trails' or any(o['path'].endswith(('Generate Strand Trails','Align To Particle Trajectory')) for o in strandops)
  if mode=='Growing Strands':total=min(1,p['age'])
  for op in strandops:
   label=op['path'].split('/')[-1]
   if label=='Segment Size Mode':n=max(1,min(32,op['integer']))
   if label=='Constrain Strand Length':total=max(.001,op['amount'])
  points=[Vector(v) for v in p['trail']] if trail else [root+direction*total*i/n for i in range(n+1)]
  if mode=='Dynamic Strands':points=[Vector(v) for v in p.get('rope',[p['p'],list(root+Vector((1,0,0)))])]
  if len(points)<2:points=[root,root+Vector((0,0,-.001))]
  for op in strandops:
   label=op['path'].split('/')[-1];a=op['amount']
   for i in range(1,len(points)):
    t=i/(len(points)-1)
    if label=='Bend':points[i]+=Vector(op['vector'])*a*t*t
    elif label=='Curl':points[i]+=Vector((math.sin(t*math.tau),math.cos(t*math.tau)-1,0))*a*t
    elif label=='Turbulize':points[i]+=Vector([math.sin(i*1.7+j+p['id']) for j in range(3)])*a*t
    elif label=='Gravity' and '/Force/Strands/' in op['path']:points[i]+=Vector(op['vector'])*a*p['age']**2*.5*t
    elif label=='Drag' and '/Force/Strands/' in op['path']:points[i]=root+(points[i]-root)*math.exp(-max(0,a)*p['age'])
   if label=='Constrain Strand Length':
    length=sum((b-a).length for a,b in zip(points,points[1:]));points=[points[0]+(v-points[0])*total/max(1e-12,length) for v in points]
  strand_tips[p['id']]=list(points[-1])
  spline=data.splines.new('POLY');spline.points.add(len(points)-1)
  for v,pnt in zip(points,spline.points):pnt.co=(*v,1)
 # Add Geometry uses real linked mesh copies, bounded to one object per strand tip.
 refs=[o for o in strandops if o['path'].endswith('/Add Geometry')]
 if refs:
  ref=target(obj,refs[-1]);existing={o.get('particle_id'):o for o in bpy.data.objects if o.get('particle_tip_owner')==obj}
  for p in ps:
   inst=existing.pop(p['id'],None)
   if not inst:inst=bpy.data.objects.new('Strand Tip',ref.data);bpy.context.collection.objects.link(inst);inst['particle_tip_owner']=obj;inst['particle_id']=p['id']
   inst.location=strand_tips[p['id']];inst.scale=(p['size'],)*3
  for inst in existing.values():bpy.data.objects.remove(inst,do_unlink=True)

def display_config(obj,cfg):
 refs=[target(obj,o) for o in cfg['ops'] if o['path'].endswith('/Use Instance Geometry')]
 ref=refs[-1] if refs else obj.get('particle_leaf_source')
 if obj.get('particle_visual_source')!=ref:
  visual(obj,ref)
  if ref:obj['particle_visual_source']=ref
  else:obj.pop('particle_visual_source',None)
 animated=any(o['path'].endswith('/Control Instance Animation') for o in cfg['ops'])
 for mod in obj.modifiers:mod.show_viewport=not animated;mod.show_render=not animated
 if not animated:
  for carrier in list(bpy.data.objects):
   if carrier.get('particle_animation_owner')==obj:
    for child in list(carrier.children):bpy.data.objects.remove(child,do_unlink=True)
    bpy.data.objects.remove(carrier,do_unlink=True)
 if not any(o['path'].endswith('/Add Geometry') for o in cfg['ops']):
  for tip in list(bpy.data.objects):
   if tip.get('particle_tip_owner')==obj:bpy.data.objects.remove(tip,do_unlink=True)

def evaluate(obj,frame,c=None,force=False):
 c=c or bpy.context;editable(obj);cfg=config(obj)
 if cfg.get('bullet'):
  from particle_special import bullet_evaluate
  return bullet_evaluate(obj,c)
 if cfg.get('position_emission') and cfg.get('ice_disconnected'):
  from ice_connections import execution
  cfg['ice_execution']=execution(cfg)
 start=cfg['start'];steps=max(0,frame-start+1)
 if steps>MAX_STEPS:raise ValueError('Replay is bounded to 256 frames from simulation start')
 current=STATE.get(obj.as_pointer())
 if obj.get('particle_signature') and signature(obj)!=obj['particle_signature'] and not force:raise ValueError('Particle output was edited; reset explicitly to discard authored edits')
 for op in cfg['ops']:
  ref=target(obj,op)
  if ref and not op['path'].endswith(('/Control Instance Animation','/Use Instance Geometry','/Add Geometry')):
   ancestry=[ref]+list(ref.parent_recursive) if hasattr(ref,'parent_recursive') else [ref]+([ref.parent] if ref.parent else [])
   if any(o.animation_data or o.constraints for o in ancestry):raise ValueError('Animated or constrained solver references are unsupported; retain a static reference')
 ps=json.loads(obj.get('particle_initial','[]'));next_id=max([p['id']+1 for p in ps],default=0)
 # Replay is intentional: deterministic static references, bounded allocation.
 from basic_emission import emission_at_frame, emission_curves
 curves=emission_curves(obj) if cfg.get('position_emission') else {}
 for f in range(start,frame+1):ps,next_id=step(obj,emission_at_frame(cfg,f,curves),ps,next_id,f,c)
 if not cfg.get('ice_execution',{}).get('publish',True):ps=[]
 display_config(obj,cfg);attributes(obj,ps);strands(obj,ps,cfg)
 for op in cfg['ops']:
  if op['path'].endswith('/Control Instance Animation'):
   from particle_special import animate_instances
   animate_instances(obj,ps,op,c)
 STATE[obj.as_pointer()]=dict(frame=frame,particles=ps,signature=signature(obj));obj['particle_signature']=signature(obj);obj.pop('particle_error',None)
 for actor in bpy.data.objects:
  if actor.get('particle_actor_cloud')==obj:
   found=next((p for p in ps if p['id']==actor.get('particle_actor_id')),None)
   if found:actor.location=found['p'];actor.rotation_euler=found['rotation']
 return ps

@persistent
def frame_update(scene,*args):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for obj in list(scene.objects):
   if not obj.get('openxsi_particles') or obj.get('particle_cache_loaded'):continue
   try:evaluate(obj,scene.frame_current)
   except (ValueError,RuntimeError,ReferenceError,KeyError) as error:obj['particle_error']=str(error)
 finally:BUSY=False

def current_records(obj):
 if obj.get('particle_signature') and signature(obj)!=obj['particle_signature']:raise ValueError('Output edits must be reset or adopted before capturing state')
 if obj.get('particle_cache_loaded') and obj.get('particle_loaded_records'):return json.loads(obj['particle_loaded_records'])
 runtime=STATE.get(obj.as_pointer())
 if runtime and runtime['signature']==signature(obj):return runtime['particles']
 return evaluate(obj,bpy.context.scene.frame_current)

def cache_save(obj,path):
 path=Path(bpy.path.abspath(path))
 if path.suffix.lower()!='.json':raise ValueError('Use an OpenXSI .json cache, not native .icecache')
 if path.exists():raise ValueError('Choose a new cache filename; existing files are preserved')
 ps=current_records(obj)
 payload=dict(schema='openxsi-points-1',frame=bpy.context.scene.frame_current,particles=ps)
 serialized=json.dumps(payload,allow_nan=False)
 with path.open('x',encoding='utf-8') as f:f.write(serialized)

def cache_load(obj,path):
 path=Path(bpy.path.abspath(path))
 if path.suffix.lower()!='.json' or path.stat().st_size>4*1024*1024:raise ValueError('Use an OpenXSI JSON cache under 4 MiB')
 data=json.loads(path.read_text(encoding='utf-8'));ps=data.get('particles')
 if data.get('schema')!='openxsi-points-1' or not isinstance(ps,list) or len(ps)>MAX_POINTS:raise ValueError('Unsupported cache schema or point count')
 ids=set()
 for p in ps:
  if not isinstance(p.get('id'),int) or p['id'] in ids:raise ValueError('Particle IDs must be unique integers')
  ids.add(p['id'])
  for k,n in [('p',3),('v',3),('origin',3),('rotation',3),('color',4)]:
   if len(p.get(k,[]))!=n or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in p[k]):raise ValueError('Invalid cache vector')
  for k in ['age','life','mass','size']:
   if not isinstance(p.get(k),(int,float)) or not math.isfinite(p[k]) or p[k]<0:raise ValueError('Invalid cache scalar')
  if not isinstance(p.get('state'),int) or not isinstance(p.get('depth'),int) or len(p.get('trail',[]))>32 or any(len(v)!=3 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in v) for v in p['trail']):raise ValueError('Invalid cache state/trail')
 attributes(obj,ps);strands(obj,ps,config(obj));STATE[obj.as_pointer()]=dict(frame=data['frame'],particles=ps,signature=signature(obj));obj['particle_cache_loaded']=True;obj['particle_loaded_records']=json.dumps(ps,allow_nan=False);obj['particle_signature']=signature(obj)

def available(path,c):
 if c.mode!='OBJECT':return False
 if active(c) and config(active(c)).get('bullet') and '/Simulation/' not in path:return False
 if path.endswith('/Basic Emission') and hasattr(bpy.types,'OPENXSI_OT_emit_from_position'):return True
 if '/Create/' in path:return bool(c.object and c.object.type=='MESH' and not c.object.library)
 return active(c) is not None

def install(m):
 for path,value in MAPPINGS.items():
  m.COMMANDS[path]=value;m.NOTES[path]='Bounded host particle workflow; static surfaces, 512 points, 256 frames. Native ICE graphs, solvers, cache and UI remain incomplete.'

TARGET_LABELS={'Align to Camera','Visibility From Camera Trigger','Distance to Surface Trigger','Inside Geometry Trigger','Weightmap Value Trigger','Align to Surface','Bounce off Surface','Delete by Volume','Delete on Collision','Flow along Curve','Flow around Surface','Slide on Surface','Spawn on Collision','Stick to Surface','Null Controller','Point','Use Instance Geometry','Add Geometry','Control Instance Animation'}
def fields(label,path):
 if 'Trigger' in label:return ['integer','from_state']+([] if label in {'Inside Geometry Trigger','Visibility From Camera Trigger','Particle Reached Age Limit Trigger','Particle ID Trigger','Every Nth Particle Trigger'} else ['amount'])
 if label=='Add State':return ['integer']
 if label=='Limit Time Range':return ['integer']
 if label in {'Create Strands','Generate Strand Trails','Align To Particle Trajectory','Delete At Age Limit','Stick to Location','Align on Velocity','Align to Camera','Use Instance Geometry','Add Geometry'}:return []
 if label=='Kill Particles':return ['from_state']
 if label=='Segment Size Mode':return ['integer']
 if label in {'Gravity','Wind','Offset Emitter','Spin Particles','Roll Particles','Bend'}:return ['amount','vector']
 if label in {'Coagulate','Neighboring','Flow along Curve','Bounce off Surface','Slide on Surface','Flow around Surface','Spawn on Collision','Stick to Surface','Align to Surface','Delete on Collision'}:return ['amount','radius']
 if label in {'Spawn Trails'}:return ['integer']
 if label in {'Delete by Volume','Emit from Weightmap'}:return []
 return ['amount']

class ParticleWorkflow(bpy.types.Operator):
 bl_idname='openxsi.particle_workflow';bl_label='Particle Workflow';bl_options={'REGISTER','UNDO'}
 path:bpy.props.StringProperty()
 amount:bpy.props.FloatProperty(name='Strength / Threshold',default=1,min=-10000,max=10000)
 vector:bpy.props.FloatVectorProperty(name='Direction / Offset',default=(0,0,-1),size=3,min=-10000,max=10000)
 color:bpy.props.FloatVectorProperty(name='Color',subtype='COLOR',size=4,default=(1,.3,.05,1),min=0,max=1)
 integer:bpy.props.IntProperty(name='State / ID / Interval / Segments',default=1,min=0,max=10000)
 from_state:bpy.props.IntProperty(name='From State (-1 = all)',default=-1,min=-1,max=10000)
 end:bpy.props.IntProperty(name='End Frame',default=100,min=-10000,max=10000)
 axis:bpy.props.IntProperty(name='Position Axis (Host X=0 Y=1 Z=2)',default=2,min=0,max=2)
 radius:bpy.props.FloatProperty(name='Contact / Neighbor Radius',default=.1,min=.0001,max=1000)
 rate:bpy.props.IntProperty(name='Births Per Frame',default=4,min=0,max=64)
 life:bpy.props.FloatProperty(name='Age Limit (seconds)',default=3,min=.001,max=1000)
 speed:bpy.props.FloatProperty(name='Emission Speed',default=1,min=0,max=1000)
 seed:bpy.props.IntProperty(name='Seed',default=1,min=0,max=100000)
 target_name:bpy.props.StringProperty(name='Target Object')
 group:bpy.props.StringProperty(name='Vertex Group')
 filepath:bpy.props.StringProperty(name='OpenXSI Cache (.json)',subtype='FILE_PATH')
 action:bpy.props.EnumProperty(name='Action',items=[('KEEP','Inspect',''),('RESET','Reset Output',''),('CLEAR','Clear Last Operation',''),('SAVE','Save Cache',''),('LOAD','Load Cache','')])
 def invoke(self,c,event):
  obj=active(c)
  if obj:
   cfg=config(obj);self.rate=cfg['rate'];self.life=cfg['life'];self.speed=cfg['speed'];self.seed=cfg['seed']
  return __import__('generic_ppg').open_operator_ppg(c,self,width=430)
 def draw(self,c):
  l=self.layout;label=self.path.split('/')[-1];l.label(text=label);l.label(text='Host counterpart; native ICE parity incomplete')
  if '/Create/' in self.path or label=='Inspect Emitter...':
   for key in ['rate','life','speed','seed']:l.prop(self,key)
   if label in {'Splash from Surface Collision','Trail at Surface Intersection'}:l.prop_search(self,'target_name',bpy.data,'objects')
  elif '/Simulation/' in self.path:
   obj=active(c)
   if obj:
    cfg=config(obj);l.label(text=str(len(obj.data.vertices))+' particles; '+str(len(cfg['ops']))+' operations');l.label(text=obj.get('particle_error','Static references; 256-frame replay limit'))
    for op in cfg['ops'][-12:]:
     ref=target(obj,op);l.label(text=op['path'].split('/')[-1]+(' → '+ref.name if ref else ''))
   if 'Cache' in label:l.prop(self,'filepath')
   if label in {'Cache Manager...','Inspect Simulation Node...','Inspect Simulation Root...','Inspect Environment'}:l.prop(self,'action')
  else:
   for key in fields(label,self.path):l.prop(self,key)
   if label=='Particle Position Trigger':l.prop(self,'axis')
   if 'Color' in label:l.prop(self,'color')
   if label=='Limit Time Range':l.prop(self,'end')
   if label in TARGET_LABELS:l.prop_search(self,'target_name',bpy.data,'objects')
   if 'Weightmap' in label:l.prop(self,'group')
 def execute(self,c):
  try:
   if self.path not in PATHS or c.mode!='OBJECT':raise ValueError('Unknown command or unsupported mode')
   label=self.path.split('/')[-1]
   if '/Create/' in self.path:
    if label=='Rigid Bodies':
     from particle_special import rigid
     rigid(c,label,self.rate,self.life,self.speed,self.seed);return {'FINISHED'}
    intersection=None
    if label=='Splash from Surface Collision':mesh_snapshot(bpy.data.objects.get(self.target_name))
    if label=='Trail at Surface Intersection':
     from particle_special import intersection as find_intersection
     intersection=find_intersection(c.object,bpy.data.objects.get(self.target_name))
    obj=new_cloud(c,label,self.rate,self.life,self.speed,self.seed);cfg=config(obj)
    def preset(name,**kw):
     p=next(p for p in PATHS if p.endswith('/'+name) and '/Force/Strands/' not in p);op=dict(path=p,uid=len(cfg['ops']),amount=1.,vector=[0,0,-1],color=[1,.3,.05,1],integer=1,from_state=-1,end=100,radius=.1,group='');op.update(kw);cfg['ops'].append(op)
    if intersection is not None:cfg['intersection']=[list(v) for v in intersection];cfg['strands']='Strands Trails'
    if label=='Basic Fire':cfg['color']=[1,.15,.01,1];preset('Wind',amount=4.,vector=[0,0,1]);preset('Modify Color at Age Limit',color=[.1,0,0,0]);preset('Delete At Age Limit')
    elif label=='Blast':cfg['rate']=64;preset('Limit Time Range',integer=cfg['start'],end=cfg['start']);preset('Randomize Direction',amount=10.);preset('Randomize Speed',amount=5.)
    elif label=='Bubbles':preset('Wind',amount=2.,vector=[0,0,1]);preset('Add Curl Noise',amount=.5)
    elif label=='Cigarette Smoke':cfg['color']=[.4,.4,.4,1];preset('Wind',amount=1.,vector=[0,0,1]);preset('Add Curl Noise',amount=2.);preset('Modify Color',color=[.4,.4,.4,1])
    elif label=='Falling Leaves':
     mesh=bpy.data.meshes.new('Leaf Shape');mesh.from_pydata([(-1,0,0),(0,-.3,0),(1,0,0),(0,.3,0)],[],[(0,1,2,3)]);leaf=bpy.data.objects.new('Leaf Source',mesh);c.collection.objects.link(leaf);leaf.hide_render=True;leaf.hide_set(True);obj['particle_leaf_source']=leaf;visual(obj,leaf);cfg['color']=[.2,.5,.05,1]
     preset('Gravity',amount=2.);preset('Drag',amount=1.);preset('Spin Particles',amount=2.,vector=[1,2,1])
    elif label=='Splash from Surface Collision':
     ref=bpy.data.objects.get(self.target_name);mesh_snapshot(ref);preset('Bounce off Surface',amount=.5);obj['particle_target_'+str(cfg['ops'][-1]['uid'])]=ref;preset('Spawn on Collision');obj['particle_target_'+str(cfg['ops'][-1]['uid'])]=ref
    elif '/Create/Strands/' in self.path:cfg['strands']=label
    store(obj,cfg);evaluate(obj,c.scene.frame_current,force=True)
   else:
    obj=active(c)
    if not obj:raise ValueError('Select a managed particle cloud')
    editable(obj);cfg=config(obj)
    if '/Simulation/' in self.path:
     if label=='Inspect Emitter...' and cfg.get('bullet'):raise ValueError('Bullet preset is a fixed burst; edit actual rigid bodies for Bullet settings')
     if label=='Inspect Emitter...':cfg.update(rate=self.rate,life=self.life,speed=self.speed,seed=self.seed);store(obj,cfg)
     elif label=='Set Initial State':obj['particle_initial']=json.dumps(current_records(obj),allow_nan=False)
     elif label=='Remove Initial State':obj.pop('particle_initial',None)
     elif label=='Save Cache on Selection' or self.action=='SAVE':cache_save(obj,self.filepath)
     elif label=='Load Cache from Selection' or self.action=='LOAD':cache_load(obj,self.filepath)
     elif self.action=='RESET':obj.pop('particle_cache_loaded',None);obj.pop('particle_loaded_records',None);evaluate(obj,c.scene.frame_current,force=True)
     elif self.action=='CLEAR':
      if cfg['ops']:cfg['ops'].pop();store(obj,cfg);evaluate(obj,c.scene.frame_current,force=True)
    else:
     op=dict(path=self.path,uid=max([o['uid'] for o in cfg['ops']],default=-1)+1,amount=self.amount,axis=self.axis,vector=list(self.vector),color=list(self.color),integer=self.integer,from_state=self.from_state,end=self.end,radius=self.radius,group=self.group)
     append(obj,op,bpy.data.objects.get(self.target_name));evaluate(obj,c.scene.frame_current,force=True)
   return {'FINISHED'}
  except (ValueError,RuntimeError,OSError,KeyError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():
 bpy.utils.register_class(ParticleWorkflow)
 if frame_update not in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.append(frame_update)
def unregister():
 if frame_update in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(frame_update)
 STATE.clear();bpy.utils.unregister_class(ParticleWorkflow)




