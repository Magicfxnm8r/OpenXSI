"""Editable compatibility controls; Blender shading approximation, not native Phong."""
import bpy,math
FIELDS={
 'diffuse_inuse':('Enable','BOOL',True),'diffuse':('Color','COLOR',(.7,.7,.7,1)),'ambient':('Ambient','COLOR',(.3,.3,.3,1)),
 'specular_inuse':('Enable','BOOL',True),'specular':('Color','COLOR',(1,1,1,1)),'shiny':('Specular Decay','FLOAT',50.),
 'refract_inuse':('Enable','BOOL',True),'transparency':('Color','COLOR',(0,0,0,1)),'index_of_refraction':('Index of Refraction','FLOAT',1.),
 'reflect_inuse':('Enable','BOOL',True),'reflectivity':('Color','COLOR',(0,0,0,1)),
 'translucent_inuse':('Enable','BOOL',True),'translucency':('Translucency','FLOAT',0.),
 'incand_inuse':('Enable','BOOL',True),'incandescence':('Color','COLOR',(1,1,1,1)),'inc_inten':('Intensity','FLOAT',0.),
}
PAGES=[('Illumination',[('Diffuse',['diffuse_inuse','diffuse','ambient']),('Specular',['specular_inuse','specular','shiny'])]),('Transparency / Reflection',[('Transparency',['refract_inuse','transparency','index_of_refraction']),('Reflection',['reflect_inuse','reflectivity'])]),('Indirect Illumination',[('Translucency',['translucent_inuse','translucency']),('Incandescence',['incand_inuse','incandescence','inc_inten'])])]
def new_material():
 name=next('Material'+str(i) for i in range(1,100000) if 'Material'+str(i) not in bpy.data.materials)
 mat=bpy.data.materials.new(name);mat.use_nodes=True;tree=mat.node_tree;tree.nodes.clear();group=bpy.data.node_groups.new('OpenXSI Phong','ShaderNodeTree');group['openxsi_phong']=1
 for key,(_,kind,default) in FIELDS.items():
  s=group.interface.new_socket(name=key,in_out='INPUT',socket_type={'BOOL':'NodeSocketBool','COLOR':'NodeSocketColor','FLOAT':'NodeSocketFloat'}[kind]);s.default_value=default
  if kind=='FLOAT':s.min_value=0;s.max_value=10000
 group.interface.new_socket(name='Shader',in_out='OUTPUT',socket_type='NodeSocketShader')
 ns=group.nodes;links=group.links;inp=ns.new('NodeGroupInput');out=ns.new('NodeGroupOutput');bsdf=ns.new('ShaderNodeBsdfPrincipled')
 def mathnode(op,a,b=None):
  n=ns.new('ShaderNodeMath');n.operation=op
  if hasattr(a,'bl_rna'):links.new(a,n.inputs[0])
  else:n.inputs[0].default_value=a
  if b is not None:
   if hasattr(b,'bl_rna'):links.new(b,n.inputs[1])
   else:n.inputs[1].default_value=b
  return n.outputs[0]
 def scalar_color(key):
  n=ns.new('ShaderNodeRGBToBW');links.new(inp.outputs[key],n.inputs[0]);return n.outputs[0]
 diffuse=ns.new('ShaderNodeVectorMath');diffuse.operation='SCALE';links.new(inp.outputs['diffuse'],diffuse.inputs[0]);links.new(inp.outputs['diffuse_inuse'],diffuse.inputs['Scale']);links.new(diffuse.outputs[0],bsdf.inputs['Base Color'])
 bsdf.inputs['Specular IOR Level'].default_value=0
 gloss=ns.new('ShaderNodeBsdfGlossy');spec=ns.new('ShaderNodeVectorMath');spec.operation='SCALE';links.new(inp.outputs['specular'],spec.inputs[0]);links.new(inp.outputs['specular_inuse'],spec.inputs['Scale']);links.new(spec.outputs[0],gloss.inputs['Color']);links.new(mathnode('SQRT',mathnode('DIVIDE',2,mathnode('ADD',inp.outputs['shiny'],2))),gloss.inputs['Roughness'])
 links.new(mathnode('MULTIPLY',scalar_color('transparency'),inp.outputs['refract_inuse']),bsdf.inputs['Transmission Weight']);links.new(inp.outputs['index_of_refraction'],bsdf.inputs['IOR']);links.new(mathnode('MULTIPLY',scalar_color('reflectivity'),inp.outputs['reflect_inuse']),bsdf.inputs['Coat Weight']);links.new(inp.outputs['reflectivity'],bsdf.inputs['Coat Tint'])
 links.new(mathnode('MULTIPLY',inp.outputs['translucency'],inp.outputs['translucent_inuse']),bsdf.inputs['Subsurface Weight'])
 ambient=ns.new('ShaderNodeVectorMath');ambient.operation='SCALE';links.new(inp.outputs['ambient'],ambient.inputs[0]);links.new(mathnode('MULTIPLY',inp.outputs['diffuse_inuse'],.1),ambient.inputs['Scale'])
 glow=ns.new('ShaderNodeVectorMath');glow.operation='SCALE';links.new(inp.outputs['incandescence'],glow.inputs[0]);links.new(mathnode('MULTIPLY',inp.outputs['incand_inuse'],inp.outputs['inc_inten']),glow.inputs['Scale']);add=ns.new('ShaderNodeVectorMath');add.operation='ADD';links.new(ambient.outputs[0],add.inputs[0]);links.new(glow.outputs[0],add.inputs[1]);links.new(add.outputs[0],bsdf.inputs['Emission Color']);bsdf.inputs['Emission Strength'].default_value=1
 combine=ns.new('ShaderNodeAddShader');links.new(bsdf.outputs[0],combine.inputs[0]);links.new(gloss.outputs[0],combine.inputs[1]);links.new(combine.outputs[0],out.inputs['Shader']);node=tree.nodes.new('ShaderNodeGroup');node.node_tree=group;node.name='Phong';node.label='Phong';node['openxsi_phong']=1;output=tree.nodes.new('ShaderNodeOutputMaterial');tree.links.new(node.outputs['Shader'],output.inputs['Surface']);mat['openxsi_phong']=1
 __import__('viewport_behavior').manage(mat);return mat,node
def create(c):
 if c.mode!='OBJECT' or not any(o.type in {'MESH','CURVE','SURFACE','FONT'} and not o.library and not o.data.library for o in c.selected_objects):raise ValueError('Select editable geometry in Object mode')
 mat,node=new_material();__import__('material_manager').assign(c,mat);return mat,node
def compatible(node):return bool(node and node.type in {'BSDF_PRINCIPLED','GROUP'} and (node.type=='BSDF_PRINCIPLED' or node.get('openxsi_phong')))
def socket(node,key):
 if node.get('openxsi_phong'):return node.inputs.get(key)
 return node.inputs.get({'diffuse':'Base Color','specular':'Specular Tint','shiny':'Roughness','index_of_refraction':'IOR','translucency':'Subsurface Weight','incandescence':'Emission Color','inc_inten':'Emission Strength'}.get(key,''))
def value(node,key):
 s=socket(node,key)
 if not s:return None
 if key=='shiny' and node.type=='BSDF_PRINCIPLED':return max(0,2/max(float(s.default_value)**2,1e-8)-2)
 return list(s.default_value) if FIELDS[key][1]=='COLOR' else s.default_value
def set_value(mat,node,key,value):
 s=socket(node,key)
 if mat.library or mat.node_tree.library or not s or s.is_linked:raise ValueError('This parameter is connected, unavailable or read-only')
 if FIELDS[key][1]=='COLOR':
  if len(value)!=4 or any(not math.isfinite(v) or v<0 or v>1 for v in value):raise ValueError('RGB channels must be between zero and one')
 elif not math.isfinite(float(value)) or float(value)<0 or float(value)>10000:raise ValueError('Value is outside the supported range')
 if key=='shiny' and node.type=='BSDF_PRINCIPLED':value=math.sqrt(2/(float(value)+2))
 s.default_value=value;__import__('viewport_behavior').manage(mat)
class CreatePhong(bpy.types.Operator):
 bl_idname='openxsi.phong_material';bl_label='Phong';bl_options={'REGISTER','UNDO'}
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT' and bool(c.object and c.object.type in {'MESH','CURVE','SURFACE','FONT'} and not c.object.library and not c.object.data.library)
 def execute(self,c):
  try:create(c)
  except ValueError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
 def invoke(self,c,event):
  try:mat,node=create(c)
  except ValueError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  __import__('material_canvas').open_editor(c,c.object,mat,node);return {'FINISHED'}
def register():bpy.utils.register_class(CreatePhong)
def unregister():bpy.utils.unregister_class(CreatePhong)
