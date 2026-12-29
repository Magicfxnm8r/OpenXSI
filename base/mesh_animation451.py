"""Bounded mesh shape, weight and deformation counterparts for animation batch 451."""
import bpy,json,math,hashlib,random,copy
from mathutils import Vector,Matrix
from mathutils.kdtree import KDTree
import animate_expansion as a
from character451 import local

def mesh(c,modifiers=False):
 obj=c.object;local(obj)
 if c.mode!='OBJECT' or obj.type!='MESH' or obj.data.users!=1 or not 1<=len(obj.data.vertices)<=65536:raise ValueError('Use an unshared local mesh in Object mode, at most 65536 points')
 if not modifiers and obj.modifiers:raise ValueError('Unapplied modifiers are preserved; use an ordinary mesh')
 if not all(math.isfinite(v) for p in obj.data.vertices for v in p.co):raise ValueError('Mesh contains nonfinite coordinates')
 return obj

def deform(c,label,op):
 obj=mesh(c,label in {'by Spine','by Surface','by Volume'});target=bpy.data.objects.get(op.target_name)
 if label in {'by Spine','by Surface'}:
  kind='CURVE' if label=='by Spine' else 'MESH'
  if not target or target==obj or target.type!=kind or obj in target.children_recursive:raise ValueError('Choose an independent '+kind+' target')
  if target.modifiers or target.constraints:raise ValueError('Use an unmodified deformation target')
  mod=obj.modifiers.new('OpenXSI '+label,'CURVE' if label=='by Spine' else 'SURFACE_DEFORM')
  try:
   if label=='by Spine':mod.object=target;mod.deform_axis='POS_X'
   else:
    mod.target=target
    with c.temp_override(object=obj,active_object=obj):bpy.ops.object.surfacedeform_bind(modifier=mod.name)
    if not mod.is_bound:raise ValueError('Surface binding failed')
  except Exception:obj.modifiers.remove(mod);raise
  return mod
 if label=='by Volume':
  coords=[v.co.copy() for v in obj.data.vertices]
  if not coords:raise ValueError('Mesh has no points')
  low=Vector([min(p[i] for p in coords) for i in range(3)]);high=Vector([max(p[i] for p in coords) for i in range(3)]);size=high-low
  if min(size)<1e-6:raise ValueError('Use a nonflat volume')
  data=bpy.data.lattices.new('Volume Deformation Cage');data.points_u=data.points_v=data.points_w=3;out=bpy.data.objects.new('Volume Deformation Cage',data);c.collection.objects.link(out);out.matrix_world=obj.matrix_world@Matrix.Translation((low+high)/2)@Matrix.Diagonal((*size,1));out['volume_owner451']=obj
  for pt in data.points:
   if pt.co_deform.z>0:pt.co_deform.x+=op.amount*pt.co_deform.z
  mod=obj.modifiers.new('OpenXSI Volume','LATTICE');mod.object=out;return mod
 if obj.data.shape_keys and not obj.data.shape_keys.use_relative:raise ValueError('Use relative shape keys')
 if not obj.data.vertices:raise ValueError('Mesh has no points')
 c.view_layer.update();points=[v.co.copy() for v in obj.evaluated_get(c.evaluated_depsgraph_get()).data.vertices];basis=[p.co.copy() for p in obj.data.shape_keys.reference_key.data] if obj.data.shape_keys else [p.copy() for p in points];height=max(p.z for p in points)-min(p.z for p in points);center=sum(points,Vector())/len(points);rng=random.Random(op.seed);result=[]
 if label in {'Bulge','Quick Stretch'} and height<1e-6:raise ValueError('Use a mesh with nonzero local Z extent')
 if label=='Footprints (ice)' and not target:raise ValueError('Choose a static footprint marker or mesh object')
 if label=='Quick Stretch' and op.amount<=-.95:raise ValueError('Stretch amount must exceed -.95')
 for point in points:
  q=point.copy()
  if label=='Bulge':
   t=(point.z-center.z)*2/height;factor=max(.01,1+op.amount*max(0,1-t*t));q.x=center.x+(q.x-center.x)*factor;q.y=center.y+(q.y-center.y)*factor
  elif label=='Fold':
   pivot=Vector(op.offset)
   if q.z>=pivot.z:q=pivot+Matrix.Rotation(op.amount,3,'Y')@(q-pivot)
  elif label=='Quick Stretch':
   factor=1+op.amount;q.z=center.z+(q.z-center.z)*factor;q.x=center.x+(q.x-center.x)/math.sqrt(factor);q.y=center.y+(q.y-center.y)/math.sqrt(factor)
  elif label=='Shape Jitter':q+=Vector([rng.uniform(-op.amount,op.amount) for _ in range(3)])
  elif label=='Footprints (ice)':
   world=obj.matrix_world@q;mark=target.matrix_world.translation;d=(Vector((world.x,world.y))-Vector((mark.x,mark.y))).length;world.z-=op.amount*math.exp(-(d/op.radius)**2);q=obj.matrix_world.inverted()@world
  else:raise ValueError('Unknown deformation')
  if not all(math.isfinite(v) for v in q):raise ValueError('Nonfinite deformation result')
  result.append(q)
 if not obj.data.shape_keys:obj.shape_key_add(name='Basis',from_mix=False)
 key=obj.shape_key_add(name=label+' 451',from_mix=False)
 for entry,q,source,base in zip(key.data,result,points,basis):entry.co=base+(q-source)
 key.value=1;return key

def topology(obj):return hashlib.sha256(repr(([tuple(v.co) for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])).encode()).hexdigest()
def symmetry(obj,tolerance):
 kd=KDTree(len(obj.data.vertices))
 for v in obj.data.vertices:kd.insert(v.co,v.index)
 kd.balance();mapping=[]
 for v in obj.data.vertices:
  co,index,distance=kd.find(Vector((-v.co.x,v.co.y,v.co.z)));mapping.append(index if distance<=tolerance else -1)
 for i,j in enumerate(mapping):
  if j>=0 and mapping[j]!=i:mapping[i]=-1
 return mapping

def rig(c,obj,name=''):
 out=bpy.data.objects.get(name) if name else obj if obj.type=='ARMATURE' else next((m.object for m in obj.modifiers if m.type=='ARMATURE' and m.object),None)
 local(out)
 if out.type!='ARMATURE':raise ValueError('Choose an armature or an enveloped mesh')
 return out

def envelope(c,label,op):
 if label in {'Set Reference Poses','Reset Actor'}:
  arm=rig(c,c.object,op.rig_name)
  if arm.animation_data and (arm.animation_data.action or arm.animation_data.nla_tracks or arm.animation_data.drivers):raise ValueError('Pause/bake animation separately; animated actor poses are preserved')
  if label=='Set Reference Poses':arm['reference_pose451']=json.dumps({b.name:[list(row) for row in b.matrix_basis] for b in arm.pose.bones})
  else:
   saved=json.loads(arm.get('reference_pose451','{}'))
   for bone in arm.pose.bones:bone.matrix_basis=Matrix(saved[bone.name]) if bone.name in saved else Matrix.Identity(4)
  return arm
 obj=mesh(c,True);selected=[v.index for v in obj.data.vertices if v.select]
 if label=='Create Symmetry Mapping Template':
  mapping=symmetry(obj,op.radius);obj['symmetry_map451']=json.dumps(dict(signature=topology(obj),mapping=mapping));return mapping
 old=a.weights(obj);values=copy.deepcopy(old);groups={g.name:g for g in obj.vertex_groups}
 if label=='Mirror Weights':
  data=json.loads(obj.get('symmetry_map451','{}'))
  if data.get('signature')!=topology(obj) or len(data.get('mapping',[]))!=len(values):raise ValueError('Create a symmetry template for the current mesh first')
  def swapped(name):
   for left,right in [('.L','.R'),('_L','_R')]:
    if name.endswith(left):return name[:-len(left)]+right
    if name.endswith(right):return name[:-len(right)]+left
   return name
  remap={g.index:groups.get(swapped(g.name),g).index for g in obj.vertex_groups}
  if any(g.lock_weight for g in obj.vertex_groups):raise ValueError('Unlock affected weights before mirroring')
  for i in selected:
   j=data['mapping'][i]
   if j>=0:values[i]={remap[g]:w for g,w in old[j].items()}
 elif label=='Remove Deformers':
  names=[n.strip() for n in op.group.split(',') if n.strip()]
  if not names or any(n not in groups or groups[n].lock_weight for n in names):raise ValueError('Choose existing unlocked deformer groups')
  for name in names:obj.vertex_groups.remove(groups[name])
  return names
 elif label=='Reassign Locally':
  group=groups.get(op.group)
  if not group or group.lock_weight or not selected:raise ValueError('Choose an unlocked group and selected mesh points')
  for i in selected:
   if any(obj.vertex_groups[j].lock_weight for j in old[i] if j!=group.index):raise ValueError('Locked influences are preserved')
   values[i]={group.index:1.}
 elif label in {'Exclusive','Inclusive','Limit'}:
  volume=bpy.data.objects.get(op.target_name);group=groups.get(op.group)
  if not group or group.lock_weight:raise ValueError('Choose an existing unlocked deformer group')
  import particle_workflows as p
  bvh=p.tree(volume);mask=[p.inside(bvh,obj.matrix_world@v.co) for v in obj.data.vertices]
  for i,hit in enumerate(mask):
   if label=='Limit':
    if not hit:values[i].pop(group.index,None)
   elif hit:
    if label=='Exclusive':
     if any(obj.vertex_groups[j].lock_weight for j in old[i] if j!=group.index):raise ValueError('Locked influences are preserved')
     values[i]={group.index:1.}
    else:values[i][group.index]=1.
 else:raise ValueError('Unknown envelope command')
 try:a.apply_weights(obj,values)
 except Exception:a.apply_weights(obj,old);raise
 return values

def shapes(c,label,op):
 obj=mesh(c,True)
 if obj.modifiers and label=='Save Deform Key':raise ValueError('Unapplied modifier results are not stored as shape keys')
 keys=obj.data.shape_keys
 if label=='Save Deform Key':
  if keys and not keys.use_relative:raise ValueError('Use relative keys')
  if not keys:obj.shape_key_add(name='Basis',from_mix=False)
  key=obj.shape_key_add(name=op.name,from_mix=True)
  import shape_reference451 as reference
  reference.set_mode(obj,c.scene.get('shape_reference_default451','LOCAL'));return key
 if not keys:raise ValueError('Create a shape key first')
 key=keys.key_blocks.get(op.name) or obj.active_shape_key
 if label=='Convert Shape Reference Mode...':
  import shape_reference451 as reference
  reference.set_mode(obj,op.reference_mode);return keys
 if label=='Preferences...':
  c.scene['shape_reference_default451']=op.reference_mode;obj.use_shape_key_edit_mode=op.edit_shapes;obj.show_only_shape_key=op.show_only;return obj
 if not key or key==keys.reference_key or not keys.use_relative:raise ValueError('Choose a non-Basis relative shape')
 if label=='Apply Deform Key':key.value=1;return key
 if label in {'Link Deform with...','Link Deform with Orientation...'}:
  ref=bpy.data.objects.get(op.target_name)
  if not ref or ref==obj or obj in ref.children_recursive:raise ValueError('Choose an independent source object')
  path=key.path_from_id('value')
  if keys.animation_data and any(f.data_path==path for f in keys.animation_data.drivers):raise ValueError('Existing driver is preserved')
  orientation=label=='Link Deform with Orientation...'
  if orientation:
   if op.bone and (ref.type!='ARMATURE' or op.bone not in ref.pose.bones):raise ValueError('Choose an existing source bone')
  else:
   channels=a.channels(ref,op.channels or 'location[0]')
   if len(channels)!=1:raise ValueError('Choose exactly one source component')
   source,index=channels[0];value=ref.path_resolve(source);source_path=source if isinstance(value,(int,float)) else source+'['+str(index)+']'
  fc=key.driver_add('value');driver=fc.driver;driver.type='SCRIPTED';var=driver.variables.new();var.name='source'
  if orientation:var.type='TRANSFORMS';var.targets[0].id=ref;var.targets[0].bone_target=op.bone;var.targets[0].transform_type='ROT_'+op.axis;var.targets[0].transform_space='LOCAL_SPACE'
  else:var.type='SINGLE_PROP';var.targets[0].id=ref;var.targets[0].data_path=source_path
  driver.expression='min(1,max(0,(source-'+repr(op.bias)+')*'+repr(op.amount)+'))';return fc
 raise ValueError('Unknown shape operation')
