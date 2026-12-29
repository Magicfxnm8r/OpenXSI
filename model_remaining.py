"""Explicit host counterparts for remaining procedural primitives and lighting."""
import bpy,math
from mathutils import Vector
def local_mesh(c):
 o=c.object
 if c.mode!='OBJECT' or not o or o.type!='MESH' or o.library or o.data.library or o.override_library:raise ValueError('Select an editable polygon mesh in Object mode')
 return o
def geometry(c):
 mesh=bpy.data.meshes.new('Geometry Generator');o=bpy.data.objects.new('Geometry Shader Primitive',mesh);c.collection.objects.link(o)
 group=bpy.data.node_groups.new('Geometry Generator','GeometryNodeTree');group.is_modifier=True;group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=group.nodes;cube=nodes.new('GeometryNodeMeshCube');out=nodes.new('NodeGroupOutput');group.links.new(cube.outputs['Mesh'],out.inputs['Geometry'])
 group['ox_fixed_region']='MODELING';mod=o.modifiers.new('Geometry Generator','NODES');mod.node_group=group;o.location=c.scene.cursor.location;o['openxsi_host_geometry_generator']=mod.persistent_uid
 __import__('construction_modes').tag_new(o,mod,'MODELING',c.scene)
 for obj in c.selected_objects:obj.select_set(False)
 o.select_set(True);c.view_layer.objects.active=o;return o
def footprints(c,deformer,radius,depth):
 o=local_mesh(c)
 if not deformer or deformer==o or deformer.type not in {'MESH','SURFACE'}:raise ValueError('Choose a separate mesh or surface contact object')
 if not all(math.isfinite(v) for v in [radius,depth]) or radius<=0 or depth<0:raise ValueError('Use positive contact radius and nonnegative finite depth')
 group=bpy.data.node_groups.new('Footprints Contact','GeometryNodeTree');group.is_modifier=True
 group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 n=group.nodes;l=group.links;src=n.new('NodeGroupInput');out=n.new('NodeGroupOutput');info=n.new('GeometryNodeObjectInfo');info.inputs['Object'].default_value=deformer;info.transform_space='RELATIVE'
 proximity=n.new('GeometryNodeProximity');l.new(info.outputs['Geometry'],proximity.inputs['Target'])
 falloff=n.new('ShaderNodeMapRange');falloff.clamp=True;falloff.interpolation_type='SMOOTHSTEP';falloff.inputs['From Min'].default_value=0;falloff.inputs['From Max'].default_value=radius;falloff.inputs['To Min'].default_value=1;falloff.inputs['To Max'].default_value=0;l.new(proximity.outputs['Distance'],falloff.inputs['Value'])
 multiply=n.new('ShaderNodeMath');multiply.operation='MULTIPLY';multiply.inputs[1].default_value=-depth;l.new(falloff.outputs['Result'],multiply.inputs[0])
 normal=n.new('GeometryNodeInputNormal');scale=n.new('ShaderNodeVectorMath');scale.operation='SCALE';l.new(normal.outputs[0],scale.inputs[0]);l.new(multiply.outputs[0],scale.inputs['Scale'])
 pos=n.new('GeometryNodeSetPosition');l.new(src.outputs['Geometry'],pos.inputs['Geometry']);l.new(scale.outputs['Vector'],pos.inputs['Offset']);l.new(pos.outputs['Geometry'],out.inputs['Geometry'])
 mod=o.modifiers.new('Footprints','NODES');mod.node_group=group;__import__('construction_modes').tag_new(o,mod,c.scene.openxsi_construction_mode,c.scene);return mod
def light_rig(c,image,count,strength,distance,threshold):
 if not 1<=count<=64 or not all(math.isfinite(v) for v in [strength,distance,threshold]) or strength<0 or distance<=0 or threshold<0:raise ValueError('Use 1-64 lights, positive radius and nonnegative finite strength/threshold')
 if not image.has_data or image.size[0]<1 or image.size[1]<1:raise ValueError('Choose a readable image')
 w,h=image.size;pixels=image.pixels[:];samples=[]
 sx=max(1,min(w,32));sy=max(1,min(h,16))
 for j in range(sy):
  y=min(h-1,int((j+.5)*h/sy));latitude=((j+.5)/sy-.5)*math.pi
  for i in range(sx):
   x=min(w-1,int((i+.5)*w/sx));p=(y*w+x)*4;color=tuple(max(0,float(v)) for v in pixels[p:p+3]);lum=sum(a*b for a,b in zip(color,(.2126,.7152,.0722)))*math.cos(latitude)
   if lum>threshold:samples.append((lum,i,j,color))
 samples=sorted(samples,reverse=True)[:count]
 if not samples:raise ValueError('No image samples exceed the luminance threshold')
 root=bpy.data.objects.new('LightRig',None);c.collection.objects.link(root);root.location=c.scene.cursor.location;root['Intensity']=1.;root.id_properties_ui('Intensity').update(min=0,soft_max=10)
 for lum,i,j,color in samples:
  u=(i+.5)/sx;v=(j+.5)/sy;phi=(v-.5)*math.pi;theta=u*math.tau;direction=Vector((math.cos(phi)*math.cos(theta),math.cos(phi)*math.sin(theta),math.sin(phi)))
  data=bpy.data.lights.new('ImageRig Light','AREA');peak=max(color);data.color=tuple(v/peak for v in color);data.energy=lum*strength*distance*distance/len(samples);data.size=distance*.15
  light=bpy.data.objects.new('ImageRig Light',data);c.collection.objects.link(light);light.parent=root;light.location=direction*distance;light.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
  energy=data.energy;f=data.driver_add('energy');driver=f.driver;driver.expression=str(energy)+' * intensity';var=driver.variables.new();var.name='intensity';var.targets[0].id=root;var.targets[0].data_path='["Intensity"]'
 for obj in c.selected_objects:obj.select_set(False)
 root.select_set(True);c.view_layer.objects.active=root;return root
class Geometry(bpy.types.Operator):
 bl_idname='openxsi.geometry_generator';bl_label='Geometry Shader Primitive';bl_options={'REGISTER','UNDO'}
 def execute(self,c):geometry(c);return {'FINISHED'}
 def invoke(self,c,event):
  obj=geometry(c)
  if c.area is not None:__import__('object_settings').open_general(c,obj)
  return {'FINISHED'}
class Footprints(bpy.types.Operator):
 bl_idname='openxsi.footprints';bl_label='Footprints - Contact Deformation';bl_options={'REGISTER','UNDO'}
 deformer:bpy.props.StringProperty(name='Contact object')
 radius:bpy.props.FloatProperty(name='Contact radius',default=1,min=.0001)
 depth:bpy.props.FloatProperty(name='Depth',default=.1,min=0)
 def invoke(self,c,e):return __import__('generic_ppg').open_operator_ppg(c,self,width=420)
 def draw(self,c):self.layout.prop_search(self,'deformer',c.scene,'objects');self.layout.prop(self,'radius');self.layout.prop(self,'depth')
 def execute(self,c):
  try:footprints(c,c.scene.objects.get(self.deformer),self.radius,self.depth)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
class LightRig(bpy.types.Operator):
 bl_idname='openxsi.light_rig_image';bl_label='Light Rig from Image';bl_options={'REGISTER','UNDO'}
 filepath:bpy.props.StringProperty(name='Image',subtype='FILE_PATH')
 count:bpy.props.IntProperty(name='Maximum lights',default=16,min=1,max=64)
 strength:bpy.props.FloatProperty(name='Strength',default=10,min=0)
 distance:bpy.props.FloatProperty(name='Rig radius',default=10,min=.01)
 threshold:bpy.props.FloatProperty(name='Minimum luminance',default=.05,min=0)
 def invoke(self,c,e):return __import__('generic_ppg').open_operator_ppg(c,self,width=450)
 def draw(self,c):
  for name in ['filepath','count','strength','distance','threshold']:self.layout.prop(self,name)
 def execute(self,c):
  image=None
  try:
   image=bpy.data.images.load(bpy.path.abspath(self.filepath),check_existing=False)
   if max(image.size)>512:
    ratio=512/max(image.size);image.scale(max(1,int(image.size[0]*ratio)),max(1,int(image.size[1]*ratio)))
   light_rig(c,image,self.count,self.strength,self.distance,self.threshold)
  except (ValueError,RuntimeError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  finally:
   if image and not image.users:bpy.data.images.remove(image)
  return {'FINISHED'}
MAPPINGS={
 'Model/Get/Primitive/Stand-in':('openxsi.model_reference',{'action':'LINK'},'Blender linked collection stand-in; native renderer proxy formats are not loaded.'),
 'Model/Get/Primitive/Geometry Shader Primitive':('openxsi.geometry_generator',{},'Editable Geometry Nodes generator; not a native mental ray geometry shader.'),
 'Model/Get/Primitive/Light/Light Rig from Image':('openxsi.light_rig_image',{},'Image-sampled area-light rig with master intensity; native luminance-layer algorithm is not reproduced.'),
 'Model/Modify/Deform/Footprints (ICE)':('openxsi.footprints',{},'Live proximity/contact deformation using Geometry Nodes; native ICE compound is not executed.')}
def register():
 for cls in [Geometry,Footprints,LightRig]:bpy.utils.register_class(cls)
 m=__import__('menu_system')
 for path,(op,props,note) in MAPPINGS.items():m.COMMANDS[path]=(op,props);m.NOTES[path]=note
def unregister():
 m=__import__('menu_system')
 for path in MAPPINGS:m.COMMANDS.pop(path,None)
 for cls in [LightRig,Footprints,Geometry]:bpy.utils.unregister_class(cls)
