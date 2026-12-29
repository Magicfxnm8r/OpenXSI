"""Additional bounded guide, kinematic and Bullet workflows for release 0.450."""
import bpy,json,math,copy
from mathutils import Vector,Matrix
from bpy.app.handlers import persistent
import hair_workflows as h,particle_workflows as p
from pathlib import Path
PATHS=json.loads(Path(__file__).with_name('batch450_routes.json').read_text(encoding='utf-8'))
MAPPINGS={path:('openxsi.extension450',{'path':path}) for path in PATHS}
MAPPINGS['Hair/Modify/Brush']=('openxsi.guide_brush450',{})
MAPPINGS['Simulate/Get/Force/Toric']=('openxsi.batch_force',dict(kind='TORIC',label='Toric',strength=1.))
HAIR_STATE={}

def local(obj):
 if not obj or obj.library or obj.override_library or obj.data and (obj.data.library or obj.data.override_library):raise ValueError('Choose local editable objects')

def hair(c):
 obj=h.owner(c.object)
 if not obj:raise ValueError('Select managed hair guides')
 h.validate(c,'SCALE');return obj

def pairs(obj):
 ps=h.points(obj);groups=json.loads(obj.get('hair_groups',json.dumps([0]*len(ps))))
 if len(groups)!=len(ps):raise ValueError('Interpolation group topology changed')
 extra=[]
 # One midpoint strand per nearest compatible pair; groups have a visible effect.
 for i in range(len(ps)):
  candidates=[j for j in range(i+1,len(ps)) if groups[j]==groups[i]]
  if not candidates:continue
  j=min(candidates,key=lambda j:(ps[i][0]-ps[j][0]).length_squared)
  n=max(len(ps[i]),len(ps[j]));extra.append([h.sample(ps[i],k/(n-1)).lerp(h.sample(ps[j],k/(n-1)),.5) for k in range(n)])
 return extra

def refresh_interpolation(obj):
 render=obj.get('openxsi_hair_render')
 if not render or render.get('openxsi_hair_owner')!=obj:raise ValueError('Owned render companion missing')
 h.geometry(render.data,h.points(obj)+pairs(obj),obj.get('openxsi_hair_width',.01))

def hair_step(obj,frame,scene):
 cfg=json.loads(obj['hair_dynamics']);start=cfg['start'];steps=frame-start
 if steps<0 or steps>256:raise ValueError('Hair dynamics replay supports 0 to 256 frames')
 ps=[[Vector(v) for v in strand] for strand in cfg['rest']];previous=copy.deepcopy(ps);dt=scene.render.fps_base/scene.render.fps;force=obj.get('hair_force');obstacle=obj.get('hair_obstacle');bvh=None
 if obstacle:bvh=p.tree(obstacle)
 for _ in range(steps):
  new=[]
  for strand,prev,rest in zip(ps,previous,cfg['rest']):
   out=[Vector(rest[0])]
   for i in range(1,len(strand)):
    acceleration=obj.matrix_world.inverted().to_3x3()@Vector(cfg['gravity'])
    if force and force.field:
     field=force.field
     if field.type=='WIND':acceleration+=obj.matrix_world.inverted().to_3x3()@(force.matrix_world.to_quaternion()@Vector((0,0,field.strength)))
     elif field.type=='FORCE':acceleration+=(strand[i]-(obj.matrix_world.inverted()@force.matrix_world.translation)).normalized()*field.strength
     elif field.type=='DRAG':acceleration-=(strand[i]-prev[i])/dt*max(0,field.strength)
    out.append(strand[i]+(strand[i]-prev[i])*math.exp(-cfg['drag']*dt)+acceleration*dt*dt)
   for iteration in range(12):
    out[0]=Vector(rest[0])
    for i in range(1,len(out)):
     length=(Vector(rest[i])-Vector(rest[i-1])).length;delta=out[i]-out[i-1];err=delta*(1-length/max(delta.length,1e-12))
     if i==1:out[i]-=err
     else:out[i]-=err*.5;out[i-1]+=err*.5
     if bvh:
      world=obj.matrix_world@out[i];q,n,index,d=bvh.find_nearest(world)
      if q is not None and ((world-q).dot(n)<0 or d<cfg['radius']):out[i]=obj.matrix_world.inverted()@(q+n*cfg['radius'])
   new.append(out)
  previous,ps=ps,new
 h.write(obj,ps);h.refresh(obj)
 if obj.get('hair_groups'):refresh_interpolation(obj)
 HAIR_STATE[obj.as_pointer()]=h.signature(obj)

@persistent
def frame_update(scene,*args):
 for obj in list(scene.objects):
  if obj.get('hair_dynamics'):
   try:
    if obj.mode!='OBJECT':raise ValueError('Hair dynamics paused in Edit mode')
    previous=HAIR_STATE.get(obj.as_pointer())
    if previous and previous!=h.signature(obj):raise ValueError('Guide edits detected; restart Dynamics to adopt them')
    hair_step(obj,scene.frame_current,scene);obj.pop('hair_dynamics_error',None)
   except (ValueError,RuntimeError,ReferenceError) as error:obj['hair_dynamics_error']=str(error)
  if obj.get('hair_groups') and not obj.get('hair_dynamics'):
   try:refresh_interpolation(obj)
   except (ValueError,RuntimeError,ReferenceError):pass

@persistent
def initial_rigid(scene,*args):
 if scene.frame_current!=scene.frame_start:return
 for obj in scene.objects:
  if obj.get('rigid_initial450') and obj.rigid_body:obj.matrix_world=Matrix(json.loads(obj['rigid_initial450']))

def available(path,c):
 if path=='Simulate/Get/Force/Toric':return c.mode=='OBJECT'
 if path.startswith('Hair/'):
  try:hair(c);return c.mode=='OBJECT' or path.endswith(('Merge','Split','Shatter','Resample Stretched Hairs'))
  except ValueError:return False
 return c.mode=='OBJECT' and c.object is not None

def install(m):
 for path,entry in MAPPINGS.items():m.COMMANDS[path]=entry;m.NOTES[path]='Bounded host guide, kinematic or physics workflow; native solver, history and complete UI parity remain incomplete.'

class Extension450(bpy.types.Operator):
 bl_idname='openxsi.extension450';bl_label='OpenXSI Workflow';bl_options={'REGISTER','UNDO'}
 path:bpy.props.StringProperty()
 target_name:bpy.props.StringProperty(name='Target / Source Object')
 group:bpy.props.StringProperty(name='Source Vertex Group',default='Weight')
 amount:bpy.props.FloatProperty(name='Strength / Drag',default=.3,min=0,max=100)
 radius:bpy.props.FloatProperty(name='Collision Margin',default=.02,min=.0001,max=10)
 gravity:bpy.props.FloatVectorProperty(name='Gravity (Host Axes)',default=(0,0,-9.81),size=3,min=-1000,max=1000)
 action:bpy.props.EnumProperty(name='Dynamics',items=[('START','Start / Adopt Current Guides',''),('STOP','Stop at Current Shape','')])
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=390)
 def draw(self,c):
  l=self.layout;l.label(text=self.path.split('/')[-1]);l.label(text='Bounded host workflow; native behavior differs')
  if self.path.endswith('/Dynamics'):
   for key in ['action','gravity','amount','radius']:l.prop(self,key)
  if self.path.endswith(('Apply Force','Set Obstacle','Transfer Map','Turret','Transform Objects by Particles','Add Compound Shape...')):l.prop_search(self,'target_name',bpy.data,'objects')
  if self.path.endswith('Transfer Map'):l.prop(self,'group')
 def execute(self,c):
  try:
   if self.path not in PATHS:raise ValueError('Unknown command')
   label=self.path.split('/')[-1];ref=bpy.data.objects.get(self.target_name)
   if self.path.startswith('Hair/'):
    obj=hair(c);ps=h.points(obj);chosen=h.selected(obj)
    if label=='Dynamics':
     if self.action=='STOP':obj.pop('hair_dynamics',None);HAIR_STATE.pop(obj.as_pointer(),None)
     else:
      if obj.parent and (obj.parent.animation_data or obj.parent.modifiers):raise ValueError('Dynamic guides require a static emitter')
      obj['hair_dynamics']=json.dumps(dict(start=c.scene.frame_current,rest=[[list(v) for v in s] for s in ps],gravity=list(self.gravity),drag=self.amount,radius=self.radius),allow_nan=False);obj['openxsi_hair_surface_lock']=False;HAIR_STATE[obj.as_pointer()]=h.signature(obj)
    elif label=='Apply Force':
     if not ref or not ref.field or ref.field.type not in {'WIND','FORCE','DRAG'}:raise ValueError('Choose a host Wind, Force or Drag field')
     obj['hair_force']=ref
    elif label=='Set Obstacle':p.mesh_snapshot(ref);obj['hair_obstacle']=ref
    elif label in {'Merge','Split','Shatter'}:
     groups=json.loads(obj.get('hair_groups',json.dumps([0]*len(ps))))
     if len(groups)!=len(ps):raise ValueError('Guide topology changed')
     new=max(groups,default=0)+1
     for i in chosen:groups[i]=0 if label=='Merge' else new if label=='Split' else new+i
     obj['hair_groups']=json.dumps(groups);h.refresh(obj);refresh_interpolation(obj)
    elif label=='Resample Stretched Hairs':
     for i in chosen:ps[i]=[h.sample(ps[i],j/max(1,len(ps[i])-1)) for j in range(len(ps[i]))]
     h.write(obj,ps);h.refresh(obj)
    elif label=='Transfer Map':
     if not ref or ref.type!='MESH' or not obj.parent or obj.parent.type!='MESH' or ref==obj.parent:raise ValueError('Choose a different source mesh for emitter vertex-group transfer')
     local(obj.parent);source=ref.vertex_groups.get(self.group)
     if not source:raise ValueError('Source vertex group is missing')
     if len(ref.data.vertices)>65536 or len(obj.parent.data.vertices)>65536:raise ValueError('Map transfer supports at most 65536 vertices')
     if obj.parent.data.users!=1:raise ValueError('Shared target emitter is preserved')
     from mathutils.kdtree import KDTree
     kd=KDTree(len(ref.data.vertices))
     for v in ref.data.vertices:kd.insert(ref.matrix_world@v.co,v.index)
     kd.balance();weights=[]
     for v in obj.parent.data.vertices:
      co,index,d=kd.find(obj.parent.matrix_world@v.co)
      try:weight=source.weight(index)
      except RuntimeError:weight=0.
      weights.append(weight)
     dest=obj.parent.vertex_groups.new(name=self.group+' transferred')
     for i,w in enumerate(weights):dest.add([i],w,'REPLACE')
     obj['hair_transferred_map']=dest.name
   elif self.path.startswith('ICE/Kinematics/'):
    obj=c.object;local(obj)
    if label=='Turret':
     if not ref or ref==obj or ref in obj.children_recursive:raise ValueError('Choose an independent target')
     con=obj.constraints.new('LOCKED_TRACK');con.name='OpenXSI Turret';con.target=ref;con.track_axis='TRACK_Y';con.lock_axis='LOCK_Z'
    elif label=='Transform Objects by Particles':
     cloud=ref or next((o for o in c.selected_objects if o.get('openxsi_particles')),None)
     if not cloud or not cloud.get('openxsi_particles'):raise ValueError('Choose a managed particle cloud target')
     actors=[o for o in c.selected_objects if o!=cloud];ps=p.STATE.get(cloud.as_pointer(),{}).get('particles')
     if not ps:ps=p.evaluate(cloud,c.scene.frame_current)
     if not actors or len(actors)>len(ps):raise ValueError('Select one actor per available particle')
     for actor in actors:
      local(actor)
      if actor.animation_data or actor.constraints or actor.parent or actor.rigid_body:raise ValueError('Actors require unparented, unconstrained, nonanimated objects')
     for actor,pt in zip(actors,ps):actor['particle_actor_cloud']=cloud;actor['particle_actor_id']=pt['id'];actor.location=pt['p'];actor.rotation_euler=pt['rotation']
    elif label=='Remove Particles Constraint':
     actors=[o for o in c.selected_objects if o.get('particle_actor_cloud')]
     if not actors:raise ValueError('Select actors bound to particles')
     for actor in actors:local(actor)
     for actor in actors:actor.pop('particle_actor_cloud',None);actor.pop('particle_actor_id',None)
   elif label=='Local Cloth Cluster':
    obj=c.object;local(obj)
    if obj.type!='MESH' or obj.data.users!=1 or obj.modifiers or obj.data.shape_keys:raise ValueError('Choose an unmodified unshared mesh')
    free=[v.index for v in obj.data.vertices if v.select]
    if not free or len(free)==len(obj.data.vertices):raise ValueError('Select a strict subset of free vertices before entering Object mode')
    group=obj.vertex_groups.new(name='Local Cloth Pin');group.add(list(range(len(obj.data.vertices))),1.,'REPLACE');group.add(free,0.,'REPLACE');mod=obj.modifiers.new('Local Cloth','CLOTH');mod.settings.vertex_group_mass=group.name
   elif label in {'Compound Rigid Body','Add Compound Shape...'}:
    parent=ref if label=='Add Compound Shape...' else c.object
    if not parent or parent.type!='MESH':raise ValueError('Choose a mesh compound parent')
    children=[o for o in c.selected_objects if o!=parent]
    if not children:raise ValueError('Select child meshes in addition to the compound parent')
    for obj in [parent]+children:
     local(obj)
     if obj.type!='MESH' or obj.animation_data or obj.constraints or obj.data.shape_keys or obj.parent or obj.modifiers:raise ValueError('Compound inputs must be independent ordinary meshes')
    for obj in [parent]+children:
     with c.temp_override(object=obj,active_object=obj,selected_objects=[obj],selected_editable_objects=[obj]):
      if not obj.rigid_body:bpy.ops.rigidbody.object_add()
     obj.rigid_body.collision_shape='COMPOUND' if obj==parent else 'CONVEX_HULL'
    for obj in children:matrix=obj.matrix_world.copy();obj.parent=parent;obj.matrix_world=matrix
   elif label=='Set Initial State':
    bodies=list(c.selected_objects)
    if not bodies:raise ValueError('Select rigid bodies')
    if c.scene.rigidbody_world and c.scene.rigidbody_world.point_cache.is_baked:raise ValueError('Baked rigid-body cache is preserved')
    for obj in bodies:
     local(obj)
     if not obj.rigid_body or obj.animation_data or obj.parent or obj.constraints:raise ValueError('Choose unanimated, unparented rigid bodies')
    for obj in bodies:obj['rigid_initial450']=json.dumps([list(row) for row in obj.matrix_world])
   return {'FINISHED'}
  except (ValueError,RuntimeError,KeyError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

class GuideBrush450(bpy.types.Operator):
 bl_idname='openxsi.guide_brush450';bl_label='Brush Guides';bl_options={'REGISTER','UNDO','BLOCKING'}
 radius:bpy.props.FloatProperty(name='Radius (pixels)',default=80,min=1,max=1000)
 strength:bpy.props.FloatProperty(name='Strength',default=.5,min=0,max=1)
 def invoke(self,c,event):
  if c.area.type!='VIEW_3D' or c.region.type!='WINDOW':return {'CANCELLED'}
  try:self.obj=hair(c)
  except ValueError:return {'CANCELLED'}
  if self.obj.get('hair_dynamics'):self.report({'WARNING'},'Stop dynamics before brushing');return {'CANCELLED'}
  self.saved=h.points(self.obj);self.last=None;self.paint=False;c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,event):
  if event.type in {'ESC','RIGHTMOUSE'}:
   h.write(self.obj,self.saved);h.refresh(self.obj);return {'CANCELLED'}
  if event.type in {'RET','NUMPAD_ENTER'}:return {'FINISHED'}
  if event.type=='LEFTMOUSE':self.paint=event.value=='PRESS';self.last=(event.mouse_region_x,event.mouse_region_y);return {'RUNNING_MODAL'}
  if event.type=='MOUSEMOVE' and self.paint:
   from bpy_extras.view3d_utils import location_3d_to_region_2d,region_2d_to_location_3d
   mouse=Vector((event.mouse_region_x,event.mouse_region_y));previous=Vector(self.last);ps=h.points(self.obj);matrix=self.obj.matrix_world;inverse=matrix.inverted()
   for strand in ps:
    for i in range(1,len(strand)):
     world=matrix@strand[i];screen=location_3d_to_region_2d(c.region,c.region_data,world)
     if screen is None:continue
     falloff=max(0,1-(screen-mouse).length/self.radius)*self.strength*i/max(1,len(strand)-1)
     if falloff:strand[i]+=inverse.to_3x3()@(region_2d_to_location_3d(c.region,c.region_data,mouse,world)-region_2d_to_location_3d(c.region,c.region_data,previous,world))*falloff
   h.write(self.obj,ps);h.refresh(self.obj);self.last=tuple(mouse);c.area.tag_redraw();return {'RUNNING_MODAL'}
  return {'RUNNING_MODAL'}

def register():
 for cls in [Extension450,GuideBrush450]:bpy.utils.register_class(cls)
 for collection,fn in [(bpy.app.handlers.frame_change_post,frame_update),(bpy.app.handlers.frame_change_pre,initial_rigid)]:
  if fn not in collection:collection.append(fn)
def unregister():
 for collection,fn in [(bpy.app.handlers.frame_change_post,frame_update),(bpy.app.handlers.frame_change_pre,initial_rigid)]:
  if fn in collection:collection.remove(fn)
 HAIR_STATE.clear()
 for cls in [GuideBrush450,Extension450]:bpy.utils.unregister_class(cls)
