"""Special particle presets and action-time instances, with bounded ownership."""
import bpy,math,json
from mathutils import Vector

def intersection(emitter,other):
 import particle_workflows as p
 a,ta=p.mesh_snapshot(emitter);b,tb=p.mesh_snapshot(other);ba=p.tree(emitter);bb=p.tree(other);points=[]
 for verts,tris,bvh in [(a,ta,bb),(b,tb,ba)]:
  edges={tuple(sorted((t[i],t[(i+1)%3]))) for t in tris for i in range(3)}
  for i,j in edges:
   d=verts[j]-verts[i]
   if d.length<1e-10:continue
   hit,n,k,distance=bvh.ray_cast(verts[i],d.normalized(),d.length)
   if hit is not None and all((hit-v).length>1e-5 for v in points):points.append(hit)
 if not points:raise ValueError('Static mesh triangles have no detected edge intersections')
 return points[:512]

def rigid(c,label,rate,life,speed,seed):
 import particle_workflows as p
 obj=p.new_cloud(c,label,min(rate,16),life,speed,seed);cfg=p.config(obj);cfg['rate']=0;cfg['bullet']=True;p.store(obj,cfg)
 obj.modifiers.clear();ps=[]
 for i in range(max(1,min(16,rate))):
  point,normal=p.sample_surface(obj['particle_emitter'],__import__('random').Random(seed*1009+i));point+=normal*(.2+i*.21)
  bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=.08,location=point);body=c.object;body.name='Particle Rigid Body';body['particle_body_owner']=obj;body['particle_id']=i;bpy.ops.rigidbody.object_add();body.rigid_body.collision_shape='SPHERE';ps.append(p.record(i,point,(0,0,0),life))
 obj['particle_initial']=json.dumps(ps);p.attributes(obj,ps)
 for other in c.selected_objects:other.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;return obj

def bullet_evaluate(obj,c):
 import particle_workflows as p
 ps=[];deps=c.evaluated_depsgraph_get()
 for body in bpy.data.objects:
  if body.get('particle_body_owner')==obj:ps.append(p.record(body['particle_id'],body.evaluated_get(deps).matrix_world.translation,(0,0,0)))
 p.attributes(obj,ps);p.STATE[obj.as_pointer()]=dict(frame=c.scene.frame_current,particles=ps,signature=p.signature(obj));return ps

def animate_instances(obj,ps,op,c):
 import particle_workflows as p
 ref=p.target(obj,op)
 if not ref or ref.type!='MESH' or not ref.animation_data or not ref.animation_data.action:raise ValueError('Choose a mesh with an object action; armature and shape-key actions are unsupported')
 action=ref.animation_data.action;existing={o['particle_id']:o for o in bpy.data.objects if o.get('particle_animation_owner')==obj}
 for pt in ps[:64]:
  parent=existing.pop(pt['id'],None)
  if not parent:
   parent=bpy.data.objects.new('Particle Animation Carrier',None);c.collection.objects.link(parent);parent['particle_animation_owner']=obj;parent['particle_id']=pt['id']
   actor=bpy.data.objects.new('Particle Animated Instance',ref.data);c.collection.objects.link(actor);actor.parent=parent;anim=actor.animation_data_create();track=anim.nla_tracks.new();strip=track.strips.new('Particle Time',int(c.scene.frame_current-pt['age']*c.scene.render.fps),action);strip.scale=max(.01,op['amount'])
   if hasattr(strip,'action_slot') and ref.animation_data.action_slot:strip.action_slot=ref.animation_data.action_slot
  parent.location=pt['p'];parent.rotation_euler=pt['rotation'];parent.scale=(pt['size'],)*3
 for carrier in existing.values():
  for child in list(carrier.children):bpy.data.objects.remove(child,do_unlink=True)
  bpy.data.objects.remove(carrier,do_unlink=True)

def dynamic_rope(p,dt,gravity=(0,0,-9.81),drag=.3):
 root=Vector(p['p']);count=8;seg=.125
 old=[Vector(v) for v in p.get('rope',[list(root+Vector((i*seg,0,0))) for i in range(count+1)])];prev=[Vector(v) for v in p.get('rope_previous',[list(v) for v in old])];new=[root]
 for i in range(1,len(old)):new.append(old[i]+(old[i]-prev[i])*math.exp(-drag*dt)+Vector(gravity)*dt*dt)
 for _ in range(8):
  new[0]=root.copy()
  for i in range(1,len(new)):
   d=new[i]-new[i-1];err=d*(1-seg/max(1e-10,d.length))
   if i==1:new[i]-=err
   else:new[i]-=err*.5;new[i-1]+=err*.5
 p['rope_previous']=[list(v) for v in old];p['rope']=[list(v) for v in new]
 return new
