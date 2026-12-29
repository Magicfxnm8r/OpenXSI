"""Evaluated control objects with deterministic point motion and rest-state deformers.
The solver is an OpenXSI counterpart, not Softimage's ICE/rigid-body/hair solver.
"""
import bpy,json,math
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion,noise
ROOT='Model/Get/Primitive/Control Object/'
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-readiness-394.json').read_text())
KINDS=['Attractor','Drag','Eddy','Fan','Gravity','Toric','Turbulence','Volume Deform','Vortex','Wave','Wind']
FORCES=[k for k in KINDS if k not in {'Wave','Volume Deform'}]
LABELS=json.loads(Path(__file__).with_name('reference').joinpath('deferred-control-labels-401.json').read_text())
ENUM_FIELDS=['type','dir','flow_type','noisetype']
ENUM_ITEMS={(kind,field):[(value,label,'',0,int(value)) for value,label in meta['items']] for kind,definition in LABELS.items() for field,meta in definition['fields'].items() if meta['items']}
MAPPINGS={ROOT+k:('openxsi.control_create',{'kind':k}) for k in KINDS}
BUSY=False;CACHE={};ERRORS={}
WAVE_KEYS=json.loads(Path(__file__).with_name('reference').joinpath('native-surface-profile-401.json').read_text())['cases']['wave_profile']['profiles']['ampl_prof']['keys']
def changed(self,c):self.id_data.update_tag()
class WaveKey(bpy.types.PropertyGroup):
 x:bpy.props.FloatProperty(update=changed)
 y:bpy.props.FloatProperty(update=changed)
 left_x:bpy.props.FloatProperty(update=changed)
 left_y:bpy.props.FloatProperty(update=changed)
 right_x:bpy.props.FloatProperty(update=changed)
 right_y:bpy.props.FloatProperty(update=changed)
class Ref(bpy.types.PropertyGroup):
 control:bpy.props.PointerProperty(type=bpy.types.Object)
 bind:bpy.props.FloatVectorProperty(size=16,default=tuple(v for row in Matrix.Identity(4) for v in row))
 enabled:bpy.props.BoolProperty(default=True,update=changed)
 start:bpy.props.FloatProperty(default=1,update=changed)
 amplitude:bpy.props.FloatProperty(default=1,update=changed)
 fade_in:bpy.props.FloatProperty(default=10,min=0,update=changed)
 end:bpy.props.FloatProperty(default=100,update=changed)

def props(obj):return {p['name']:obj.get(p['name'],p['value']) for p in REFERENCE['presets'][obj['openxsi_control']]['parameters']}
def samples(obj,frame):
 values=props(obj);matrix=obj.matrix_world.copy();curves=__import__('sphere_window').curves(obj)
 if curves:
  loc=list(obj.location);rot=list(obj.rotation_euler);scale=list(obj.scale)
  for f in curves:
   if f.data_path in {'location','rotation_euler','scale'}:
    target={'location':loc,'rotation_euler':rot,'scale':scale}[f.data_path];target[f.array_index]=f.evaluate(frame)
   elif f.data_path.startswith('["') and f.data_path.endswith('"]'):
    key=f.data_path[2:-2]
    if key in values:
     value=f.evaluate(frame);values[key]=(value>=.5) if isinstance(values[key],bool) else int(round(value)) if isinstance(values[key],int) else value
  from mathutils import Euler
  matrix=Matrix.LocRotScale(Vector(loc),Euler(rot,obj.rotation_mode if obj.rotation_mode not in {'QUATERNION','AXIS_ANGLE'} else 'XYZ').to_quaternion(),Vector(scale))
  if obj.parent:matrix=obj.parent.matrix_world@obj.matrix_parent_inverse@matrix
 return values,matrix

GRADIENTS=[(1,1,0),(-1,1,0),(1,-1,0),(-1,-1,0),(1,0,1),(-1,0,1),(1,0,-1),(-1,0,-1),(0,1,1),(0,-1,1),(0,1,-1),(0,-1,-1)]
def simplex(point,seed):
 skew=sum(point)/3;cell=[math.floor(v+skew) for v in point];unskew=sum(cell)/6;x0=point-Vector(tuple(v-unskew for v in cell));order=sorted(range(3),key=lambda i:x0[i],reverse=True);offsets=[(0,0,0)];a=[0,0,0];a[order[0]]=1;offsets.append(tuple(a));a[order[1]]=1;offsets.append(tuple(a));offsets.append((1,1,1));value=0.
 for n,offset in enumerate(offsets):
  delta=x0-Vector(offset)+Vector((n/6,n/6,n/6));t=.6-delta.length_squared
  if t<=0:continue
  i,j,k=[cell[axis]+offset[axis] for axis in range(3)];h=(i*0x8DA6B343^j*0xD8163841^k*0xCB1AB31F^int(seed)*0x9E3779B1)&0xffffffff;h^=h>>16;h=(h*0x85EBCA6B)&0xffffffff;h^=h>>13;gradient=Vector(GRADIENTS[h%12]);value+=t**4*gradient.dot(delta)
 return value*32

def enum_callbacks(field):
 def items(self,c):return ENUM_ITEMS.get((self.get('openxsi_control',''),field),[('0','Default','',0,0)])
 def get(self):return int(self.get(field,0))
 def set(self,value):self[field]=value;self.update_tag()
 return items,get,set

def acceleration(control,position,velocity,seconds,frame,radius=.1):
 kind=control['openxsi_control'];p,matrix=samples(control,frame)
 if p.get('mute',False):return Vector((0,0,0))
 strength=abs(matrix.determinant())**(1/3)
 if strength<1e-10:return Vector((0,0,0))
 rot=matrix.to_quaternion();inv=matrix.inverted();local=inv@position;v=rot.inverted()@velocity;zero=Vector((0,0,0))
 radial=Vector((local.x,local.y,0));r=radial.length;unit=radial.normalized() if r>1e-10 else Vector((1,0,0));tangent=Vector((-unit.y,unit.x,0));d=local.length
 if kind=='Gravity':a=Vector((0,0,-float(p['ampl'])))
 elif kind=='Drag':
  area=math.pi*(radius if p['assume_area'] else float(p['area_radius']))**2
  a=-v*float(p['ampl'])*area*(v.length if int(p['flow_type']) else 1)
 elif kind in {'Attractor','Vortex'}:
  span=max(1e-8,float(p['range']))
  if p['local'] and d>=span:return zero
  fall=pow(max(1e-4,1-d/span),float(p['decay'])) if p['local'] else 1
  a=(local.normalized()*float(p['ampl']) if kind=='Attractor' else tangent*float(p['ampl'])+unit*float(p['radial']))*fall
 elif kind in {'Wind','Fan','Eddy'}:
  fall=1
  if kind!='Wind':
   span=max(1e-8,float(p['range']));rr=max(1e-8,float(p['radius']))
   if r>=rr or local.z<0 or local.z>=span:return zero
   fall=pow(max(1e-4,1-r/rr),float(p['radial_decay']))*pow(max(1e-4,1-local.z/span),float(p['axial_decay']))
  desired=Vector((0,0,float(p['velocity']))) if kind!='Eddy' else tangent*float(p['tangential_component'])+unit*float(p['radial_component'])+Vector((0,0,float(p['axial_component'])))
  a=(desired-v)*float(p['flow_viscosity'])*fall
  if p['use_size']:a*=max(1e-6,(radius/.1)**2)
 elif kind=='Toric':
  main=max(1e-8,float(p['main_radius']));section=max(1e-8,float(p['section_radius']));q=local-unit*main;dist=q.length
  if dist>=section or (math.degrees(math.atan2(local.y,local.x))%360)>float(p['extent']):return zero
  qhat=q.normalized() if dist>1e-8 else unit;around=tangent.cross(qhat)
  desired=around*float(p['tangential_component'])+qhat*float(p['radial_component'])+tangent*float(p['axial_component'])
  a=(desired-v)*float(p['flow_viscosity'])*pow(max(1e-4,1-dist/section),float(p['decay']))
  if p['use_size']:a*=max(1e-6,(radius/.1)**2)
 elif kind=='Turbulence':
  frequencies=[float(p['freqx']),float(p['freqy']),float(p['freqz'])]
  if p['isofreq']:frequencies=[frequencies[0]]*3
  seed=float(p['seed']);q=Vector((local.x*frequencies[0]+seed*.013,local.z*frequencies[1]+seed*.017,-local.y*frequencies[2]+seed*.019));q+=Vector((1,.731,1.317))*seconds*float(p['freqtime']);a=zero.copy()
  for octave in range(max(1,min(8,int(p['complexity'])))):
   sample=q*(2**octave)
   vector=Vector(tuple(simplex(sample,int(seed)+channel*1013) for channel in range(3))) if int(p['noisetype'])==0 else noise.noise_vector(sample,noise_basis='PERLIN_ORIGINAL')
   a+=Vector((vector.x,-vector.z,vector.y))/(2**octave)
  a*=float(p['ampl'])/max(1,1+float(p['attenuation'])*d)
 else:return zero
 return rot@(a*strength)

def deformer(obj):
 return next((m for m in obj.modifiers if m.type=='NODES' and m.node_group and m.node_group.get('openxsi_control_deformer')),None)
def ensure_deformer(obj):
 if deformer(obj):return
 group=bpy.data.node_groups.new('OpenXSI_Control_Deformer','GeometryNodeTree');group['openxsi_control_deformer']=True
 group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=group.nodes;links=group.links;input=nodes.new('NodeGroupInput');output=nodes.new('NodeGroupOutput');position=nodes.new('GeometryNodeSetPosition');attribute=nodes.new('GeometryNodeInputNamedAttribute');attribute.data_type='FLOAT_VECTOR';attribute.inputs['Name'].default_value='openxsi_control_position';links.new(input.outputs['Geometry'],position.inputs['Geometry']);links.new(attribute.outputs['Attribute'],position.inputs['Position']);links.new(attribute.outputs['Exists'],position.inputs['Selection']);links.new(position.outputs['Geometry'],output.inputs['Geometry'])
 mod=obj.modifiers.new('OpenXSI Controls','NODES');mod.node_group=group;obj.modifiers.move(len(obj.modifiers)-1,0)
def output_positions(obj):
 mod=deformer(obj);attribute=obj.data.attributes.get('openxsi_control_position')
 return [v.vector.copy() for v in attribute.data] if mod and mod.show_viewport and attribute else [v.co.copy() for v in obj.data.vertices]


def bind(obj,control,scene):
 if obj.type!='MESH' or obj.library or obj.data.library or obj.data.users!=1:raise ValueError('Use a single-user editable mesh')
 if any(ref.control==control for ref in obj.openxsi_force_refs):return
 mesh=obj.data
 if not mesh.attributes.get('openxsi_rest_position'):
  attr=mesh.attributes.new('openxsi_rest_position','FLOAT_VECTOR','POINT')
  for item,v in zip(attr.data,mesh.vertices):item.vector=v.co
 if not mesh.attributes.get('openxsi_rest_normal'):
  attr=mesh.attributes.new('openxsi_rest_normal','FLOAT_VECTOR','POINT')
  for item,v in zip(attr.data,mesh.vertices):item.vector=v.normal
 if not mesh.attributes.get('openxsi_initial_velocity'):mesh.attributes.new('openxsi_initial_velocity','FLOAT_VECTOR','POINT')
 if not mesh.attributes.get('openxsi_control_position'):
  attr=mesh.attributes.new('openxsi_control_position','FLOAT_VECTOR','POINT')
  for item,v in zip(attr.data,mesh.vertices):item.vector=v.co
 ensure_deformer(obj)
 ref=obj.openxsi_force_refs.add();ref.control=control;ref.bind=tuple(v for row in control.matrix_world for v in row);ref.start=scene.frame_current;ref.end=scene.frame_end
 if 'openxsi_sim_start' not in obj:obj['openxsi_sim_start']=scene.frame_current
 if 'openxsi_sim_substeps' not in obj:obj['openxsi_sim_substeps']=4
 if 'openxsi_sim_integrator' not in obj:obj['openxsi_sim_integrator']='SEMI_IMPLICIT'
 obj['openxsi_force_topology']=json.dumps([len(mesh.vertices),len(mesh.edges),len(mesh.polygons)])
 CACHE.pop(obj.as_pointer(),None)

def evaluate(obj,scene):
 if obj.mode=='EDIT':return
 if obj.data.users!=1:raise ValueError('Control targets must remain single-user; make this mesh single-user to resume')
 refs=[ref for ref in obj.openxsi_force_refs if ref.enabled and ref.control]
 mesh=obj.data;rest=mesh.attributes.get('openxsi_rest_position');initial=mesh.attributes.get('openxsi_initial_velocity')
 if not rest or not initial or json.loads(obj['openxsi_force_topology'])!=[len(mesh.vertices),len(mesh.edges),len(mesh.polygons)]:raise ValueError('Bound topology changed; rebind after restoring or baking geometry')
 fps=scene.render.fps/scene.render.fps_base;frames=max(0,scene.frame_current_final-float(obj.get('openxsi_sim_start',scene.frame_start)));steps=int(math.ceil(frames*max(1,min(32,int(obj.get('openxsi_sim_substeps',4))))))
 if any(ref.control.get('openxsi_control') in FORCES for ref in refs) and steps*len(mesh.vertices)>500000:raise ValueError('Simulation exceeds 500,000 point-substeps; bake or reduce the frame interval')
 signature=(scene.frame_current_final,fps,obj.get('openxsi_sim_substeps',4),obj.get('openxsi_sim_integrator','SEMI_IMPLICIT'),tuple(x for row in obj.matrix_world for x in row),tuple((r.control.as_pointer(),tuple(x for row in r.control.matrix_world for x in row),json.dumps(props(r.control),sort_keys=True),r.enabled,r.start,r.amplitude,r.fade_in,r.end,tuple((k.x,k.y,k.left_x,k.left_y,k.right_x,k.right_y) for k in r.control.openxsi_wave_profile)) for r in refs),tuple(tuple(v.co) for v in mesh.vertices),tuple(tuple(v.vector) for v in initial.data))
 if CACHE.get(obj.as_pointer())==signature:return
 h=frames/fps/max(1,steps);inv=obj.matrix_world.inverted();start=float(obj.get('openxsi_sim_start',scene.frame_start));force=[r.control for r in refs if r.control['openxsi_control'] in FORCES];volumes=[r for r in refs if r.control['openxsi_control']=='Volume Deform'];waves=[r for r in refs if r.control['openxsi_control']=='Wave'];out=[]
 for point_index,(base,iv) in enumerate(zip(mesh.vertices,initial.data)):
  rad=mesh.attributes.get('radius');particle_radius=float(rad.data[point_index].value) if rad and rad.data_type=='FLOAT' and rad.domain=='POINT' else float(obj.get('openxsi_particle_radius',.1))
  pos=obj.matrix_world@base.co;vel=obj.matrix_world.to_quaternion()@iv.vector
  def acc(p,v,t):return sum((acceleration(ctrl,p,v,t,start+t*fps,radius=particle_radius) for ctrl in force),Vector((0,0,0)))
  for step in range(steps if force else 0):
   t=step*h
   if obj.get('openxsi_sim_integrator','SEMI_IMPLICIT')=='SEMI_IMPLICIT':
    vel+=acc(pos,vel,t)*h;pos+=vel*h;continue
   a1=acc(pos,vel,t);v2=vel+a1*h*.5;a2=acc(pos+vel*h*.5,v2,t+h*.5);v3=vel+a2*h*.5;a3=acc(pos+v2*h*.5,v3,t+h*.5);v4=vel+a3*h;a4=acc(pos+v3*h,v4,t+h)
   pos+=(vel+2*v2+2*v3+v4)*(h/6);vel+=(a1+2*a2+2*a3+a4)*(h/6)
  if not force:pos+=vel*(frames/fps)
  for ref in volumes:
   control=ref.control;matrix=Matrix([ref.bind[i:i+4] for i in range(0,16,4)]);local=matrix.inverted()@pos;r=max(1e-8,float(control.get('radius',4)));d=local.length
   weight=max(0,1-d/r);weight=weight*weight*(3-2*weight)
   pos=pos.lerp(control.matrix_world@local,weight)
  for ref in waves:pos=wave_position(ref,pos,obj,point_index,scene)
  out.append(inv@pos)
 for v,p in zip(mesh.vertices,out):
  if not all(math.isfinite(x) for x in p):raise ValueError('Non-finite force result; reduce strength or integration interval')
 attribute=mesh.attributes.get('openxsi_control_position')
 if not attribute:raise ValueError('Control position layer was removed')
 for v,p in zip(attribute.data,out):
  if (v.vector-p).length>1e-7:v.vector=p
 CACHE[obj.as_pointer()]=signature
 mesh.update()

class Create(bpy.types.Operator):
 bl_idname='openxsi.control_create';bl_label='Control Object';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[(k,k,'Evaluated OpenXSI control; native solver differs') for k in KINDS])
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 def execute(self,c):
  targets=[o for o in c.selected_objects if o.type=='MESH'];obj=bpy.data.objects.new(self.kind.replace(' ','_'),None);c.collection.objects.link(obj);obj.location=c.scene.cursor.location;obj['openxsi_control']=self.kind
  obj.empty_display_type='CIRCLE' if self.kind=='Wave' else 'SPHERE' if self.kind in {'Attractor','Vortex','Volume Deform'} else 'CONE' if self.kind in {'Fan','Eddy'} else 'SINGLE_ARROW';obj.empty_display_size=1
  for p in REFERENCE['presets'][self.kind]['parameters']:obj[p['name']]=p['value']
  if self.kind=='Wave':
   for data in WAVE_KEYS:
    k=obj.openxsi_wave_profile.add();k.x=data[0];k.y=data[1];k.left_x=data[3];k.left_y=data[4];k.right_x=data[5];k.right_y=data[6]
  c.view_layer.update()
  for target in targets:
   if not target.library and not target.data.library and target.data.users==1:bind(target,obj,c.scene)
  for old in c.selected_objects:old.select_set(False)
  obj.select_set(True);c.view_layer.objects.active=obj
  return {'FINISHED'}
class Connect(bpy.types.Operator):
 bl_idname='openxsi.control_bind';bl_label='Connect Selected Geometry';bl_options={'REGISTER','UNDO'}
 object_name:bpy.props.StringProperty()
 disconnect:bpy.props.BoolProperty(default=False)
 restore:bpy.props.BoolProperty(default=True,name='Restore Saved Geometry')
 def execute(self,c):
  control=c.scene.objects.get(self.object_name) if self.object_name else c.active_object
  if not control or not control.get('openxsi_control'):return {'CANCELLED'}
  targets=[o for o in c.selected_objects if o!=control and o.type=='MESH']
  if not targets:return {'CANCELLED'}
  if any(o.library or o.data.library or o.data.users!=1 for o in targets):self.report({'WARNING'},'Use single-user editable target meshes');return {'CANCELLED'}
  for obj in targets:
   if self.disconnect:
    for i in reversed(range(len(obj.openxsi_force_refs))):
     if obj.openxsi_force_refs[i].control==control:obj.openxsi_force_refs.remove(i)
    for mod in list(obj.modifiers):
     if mod.type=='WAVE' and mod.start_position_object==control:obj.modifiers.remove(mod)
    if not obj.openxsi_force_refs:
     if not self.restore or not control.get('savegeom',True):
      positions=output_positions(obj)
      for v,value in zip(obj.data.vertices,positions):v.co=value
     mod=deformer(obj)
     if mod:
      group=mod.node_group;obj.modifiers.remove(mod)
      if group and group.users==0:bpy.data.node_groups.remove(group)
     for name in ['openxsi_rest_position','openxsi_initial_velocity','openxsi_rest_normal','openxsi_control_position']:
      attr=obj.data.attributes.get(name)
      if attr:obj.data.attributes.remove(attr)
     if 'openxsi_sim_start' in obj:del obj['openxsi_sim_start']
    CACHE.pop(obj.as_pointer(),None)
   else:
    try:bind(obj,control,c.scene)
    except ValueError as ex:self.report({'WARNING'},str(ex));return {'CANCELLED'}
  return {'FINISHED'}
def draw_control(l,obj):
 l.label(text=obj['openxsi_control'])
 for p in REFERENCE['presets'][obj['openxsi_control']]['parameters']:
  if p['name'] in obj:
   field=p['name'];meta=LABELS.get(obj['openxsi_control'],{}).get('fields',{}).get(field,{});label=meta.get('label',{'ampl':'Amplitude','radial':'Radial Component','savegeom':'Save Geometry'}.get(field,field.replace('_',' ').title()))
   l.prop(obj,'openxsi_control_enum_'+field if (obj['openxsi_control'],field) in ENUM_ITEMS else '["'+field+'"]',text=label)
 if obj['openxsi_control']=='Wave':
  box=l.box();box.label(text='Amplitude Profile (X / Y)')
  for key in obj.openxsi_wave_profile:
   row=box.row(align=True);row.prop(key,'x',text='');row.prop(key,'y',text='')
 l.operator(Connect.bl_idname).object_name=obj.name;op=l.operator(Connect.bl_idname,text='Disconnect / Restore');op.disconnect=True;op.object_name=obj.name

class Properties(bpy.types.Operator):
 bl_idname='openxsi.control_properties';bl_label='Control Object Properties'
 object_name:bpy.props.StringProperty()
 def invoke(self,c,event):return c.window_manager.invoke_popup(self,width=390)
 def execute(self,c):return {'FINISHED'}
 def draw(self,c):
  obj=c.scene.objects.get(self.object_name)
  if obj and obj.get('openxsi_control'):draw_control(self.layout,obj)
  else:self.layout.label(text='Control no longer exists')
class Panel(bpy.types.Panel):
 bl_label='Control Object';bl_idname='OPENXSI_PT_control_object';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object and c.active_object.get('openxsi_control')
 def draw(self,c):draw_control(self.layout,c.active_object)

def profile(control,x):
 keys=sorted(control.openxsi_wave_profile,key=lambda k:k.x)
 if any(not math.isfinite(v) for k in keys for v in [k.x,k.y,k.left_x,k.left_y,k.right_x,k.right_y]):raise ValueError('Wave profile must be finite')
 if any(a.x>=b.x for a,b in zip(keys,keys[1:])):raise ValueError('Wave profile key positions must be distinct')
 if len(keys)<2:return 0.
 if control.get('period',True):x=keys[0].x+(x-keys[0].x)%max(1e-8,keys[-1].x-keys[0].x)
 if x<=keys[0].x:return keys[0].y
 if x>=keys[-1].x:return keys[-1].y
 a,b=next((a,b) for a,b in zip(keys,keys[1:]) if a.x<=x<=b.x)
 x1=max(a.x,min(b.x,a.x+a.right_x));x2=max(x1,min(b.x,b.x+b.left_x))
 lo=0.;hi=1.
 for _ in range(40):
  t=(lo+hi)*.5;q=1-t;value=q*q*q*a.x+3*q*q*t*x1+3*q*t*t*x2+t*t*t*b.x
  if value<x:lo=t
  else:hi=t
 t=(lo+hi)*.5;q=1-t
 return q*q*q*a.y+3*q*q*t*(a.y+a.right_y)+3*q*t*t*(b.y+b.left_y)+t*t*t*b.y

def wave_position(ref,pos,obj,index,scene):
 control=ref.control;p,matrix=samples(control,scene.frame_current_final);local=matrix.inverted()@pos;typ=int(p['type']);r=local.length if typ==2 else local.x if typ==1 else math.hypot(local.x,local.y);fps=scene.render.fps/scene.render.fps_base;frame=scene.frame_current_final
 if p['time_period'] and ref.end>ref.start:frame=ref.start+(frame-ref.start)%(ref.end-ref.start)
 phase=r*fps-float(p['vel'])*frame-.5*float(p['acc'])*frame*frame/fps
 t=max(0,min(1,(scene.frame_current_final-ref.start)/ref.fade_in)) if ref.fade_in>0 else 1.;fade=t*t*(3-2*t)
 vertical=abs(local.z);start=float(p['vert_start']);end=max(start,float(p['vert_end']))
 attenuation=1. if vertical<=start else 0. if vertical>=end else (end-vertical)/max(1e-8,end-start)
 amp=profile(control,phase)*ref.amplitude*fade*attenuation
 direction=int(p['dir'])
 if direction==0:vector=Vector((0,0,1))
 elif direction==1:vector=local.normalized() if typ==2 else Vector((1,0,0)) if typ==1 else Vector((local.x,local.y,0)).normalized()
 else:vector=matrix.to_quaternion().inverted()@(obj.matrix_world.to_quaternion()@obj.data.vertices[index].normal)
 return pos+matrix.to_3x3()@(vector*amp)

class BindingPanel(bpy.types.Panel):
 bl_label='Connected Controls';bl_idname='OPENXSI_PT_connected_controls';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object and c.active_object.type=='MESH' and c.active_object.openxsi_force_refs
 def draw(self,c):
  obj=c.active_object;l=self.layout
  for ref in obj.openxsi_force_refs:
   if not ref.control:continue
   box=l.box();box.prop(ref,'enabled',text=ref.control.name)
   if ref.control.get('openxsi_control')=='Wave':
    for name in ['start','amplitude','fade_in','end']:box.prop(ref,name)
  for name,label in [('openxsi_sim_start','Start Frame'),('openxsi_sim_substeps','Substeps'),('openxsi_sim_integrator','Integrator')]:
   if name in obj:l.prop(obj,'["'+name+'"]',text=label)
  if obj.name in ERRORS:l.label(text=ERRORS[obj.name],icon='ERROR')

@bpy.app.handlers.persistent
def sync(*args):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  scene=args[0] if args and isinstance(args[0],bpy.types.Scene) else bpy.context.scene
  for obj in list(scene.objects):
   kind=obj.get('openxsi_control')
   if kind in {'Volume Deform','Attractor','Vortex'}:
    display=max(.01,float(obj.get('radius',4) if kind=='Volume Deform' else obj.get('range',5)))
    if abs(obj.empty_display_size-display)>1e-7:obj.empty_display_size=display
   if obj.type=='MESH' and obj.openxsi_force_refs:
    try:evaluate(obj,scene);ERRORS.pop(obj.name,None)
    except (ValueError,RuntimeError,OverflowError,ZeroDivisionError) as ex:ERRORS[obj.name]=str(ex)
 finally:BUSY=False
@bpy.app.handlers.persistent
def reset(*_):CACHE.clear();sync()
def register():
 for field in ENUM_FIELDS:
  items,get,set=enum_callbacks(field);setattr(bpy.types.Object,'openxsi_control_enum_'+field,bpy.props.EnumProperty(items=items,get=get,set=set))
 for cls in [WaveKey,Ref,Create,Connect,Properties,Panel,BindingPanel]:bpy.utils.register_class(cls)
 bpy.types.Object.openxsi_force_refs=bpy.props.CollectionProperty(type=Ref)
 bpy.types.Object.openxsi_wave_profile=bpy.props.CollectionProperty(type=WaveKey)
 for h in [bpy.app.handlers.frame_change_post,bpy.app.handlers.depsgraph_update_post]:h.append(sync)
 for h in [bpy.app.handlers.load_post,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post]:h.append(reset)
def unregister():
 for field in ENUM_FIELDS:delattr(bpy.types.Object,'openxsi_control_enum_'+field)
 for h in [bpy.app.handlers.frame_change_post,bpy.app.handlers.depsgraph_update_post]:
  if sync in h:h.remove(sync)
 for h in [bpy.app.handlers.load_post,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post]:
  if reset in h:h.remove(reset)
 del bpy.types.Object.openxsi_force_refs;del bpy.types.Object.openxsi_wave_profile
 for cls in [BindingPanel,Panel,Properties,Connect,Create,Ref,WaveKey]:bpy.utils.unregister_class(cls)
 CACHE.clear()
