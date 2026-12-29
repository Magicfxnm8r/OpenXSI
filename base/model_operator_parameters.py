"""Per-operator native parameter bindings; independent of primitive creation data."""
import bpy,json,uuid,math,hashlib
from pathlib import Path
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-deform-437.json').read_text())
NATIVE={c['kind']:c for c in REFERENCE['cases'] if not c.get('error')}
KEY='openxsi_operators'

def install(pp):
 pp.OPERATOR_KINDS={'Push'}
 pp.SCHEMAS['Push']=[dict(p,group='Push',animatable=True,label={'ampl':'Amplitude','mute':'Mute'}[p['name']]) for p in NATIVE['Push']['operators'][0]['parameters']]

def owner_name(obj):return obj.owner.name if isinstance(obj,OperatorProxy) else obj.name

def graph_signature(tree):
 nodes=[(n.name,n.bl_idname,n.mute,getattr(n,'operation',''),getattr(n,'domain',''),getattr(n,'data_type',''),getattr(n,'input_type','')) for n in tree.nodes]
 links=[(l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in tree.links]
 drivers=[(f.data_path,f.driver.expression,[(v.name,v.type,[(t.data_path) for t in v.targets]) for v in f.driver.variables]) for f in (tree.animation_data.drivers if tree.animation_data else [])]
 return hashlib.sha256(repr((nodes,links,drivers)).encode()).hexdigest()

class OperatorProxy:
 _openxsi_operation_proxy=True
 def __init__(self,owner,identifier):self.owner=owner;self.identifier=identifier
 @property
 def record(self):return self.owner[KEY][self.identifier]
 @property
 def modifier(self):return next((m for m in self.owner.modifiers if m.persistent_uid==self.record['uid']),None)
 @property
 def name(self):return self.modifier.name
 @name.setter
 def name(self,value):self.modifier.name=value
 def __getattr__(self,key):return getattr(self.owner,key)
 def __getitem__(self,key):
  if key=='openxsi_primitive_kind':return self.record['kind']
  if key=='openxsi_primitive':return self.record['parameters']
  return self.owner[key]
 def get(self,key,default=None):
  try:return self[key]
  except KeyError:return default
 def __setitem__(self,key,value):
  if key=='openxsi_primitive_rule':return
  self.owner[key]=value
 def path(self,key):return '["'+KEY+'"]["'+self.identifier+'"]["parameters"]["'+key+'"]'
 def resolve_path(self,path):
  prefix='["openxsi_primitive"]["'
  return self.path(path[len(prefix):-2]) if path.startswith(prefix) else path
 def keyframe_insert(self,**kw):kw['data_path']=self.resolve_path(kw['data_path']);return self.owner.keyframe_insert(**kw)
 def binding_value(self,key):return self.modifier.node_group.nodes[self.record['inputs'][key]].outputs[0].default_value
 def editable(self):
  m=self.modifier
  return bool(m and not self.owner.library and not self.owner.data.library and not self.owner.override_library and m.type=='NODES' and m.node_group and not m.node_group.library and m.node_group.get('openxsi_native_profile')=='Push' and graph_signature(m.node_group)==self.record['graph_signature'])
 def rebuild(self,p):
  if not self.editable():raise ValueError('The authored operator configuration is preserved')
  if abs(p['ampl'])>3.4e38:raise ValueError('Amplitude exceeds coordinate storage range')
  tree=self.modifier.node_group;targets=[t for f in (tree.animation_data.drivers if tree.animation_data else []) for v in f.driver.variables for t in v.targets]
  if tree.users>1 or any(t.id and t.id!=self.owner for t in targets):
   tree=tree.copy();self.modifier.node_group=tree
   for f in tree.animation_data.drivers:
    for v in f.driver.variables:
     for t in v.targets:t.id=self.owner
  for key,value in p.items():self.record['parameters'][key]=value
  self.owner.update_tag();bpy.context.view_layer.update()

def proxy(owner,identifier):
 if not owner or identifier not in owner.get(KEY,{}):return None
 result=OperatorProxy(owner,identifier);return result if result.modifier else None

def bind(modifier,field,proxy,key,inverse=False):
 f=modifier.driver_add(field);driver=f.driver;driver.type='SCRIPTED';driver.expression='not value' if inverse else 'value';v=driver.variables.new();v.name='value';v.type='SINGLE_PROP';v.targets[0].id=proxy.owner;v.targets[0].data_path=proxy.path(key)

def push_graph(selection_name=''):
 tree=bpy.data.node_groups.new('Push','GeometryNodeTree');tree['openxsi_native_profile']='Push';tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 nodes=tree.nodes;links=tree.links;source=nodes.new('NodeGroupInput');amplitude=nodes.new('ShaderNodeValue');amplitude.name='Amplitude';amplitude.outputs[0].default_value=0.;mute=nodes.new('ShaderNodeValue');mute.name='Mute';mute.outputs[0].default_value=0.;output=nodes.new('NodeGroupOutput');normal=nodes.new('GeometryNodeInputNormal');face=nodes.new('GeometryNodeFieldOnDomain');face.data_type='FLOAT_VECTOR';face.domain='FACE';point=nodes.new('GeometryNodeFieldOnDomain');point.data_type='FLOAT_VECTOR';point.domain='POINT';normalize=nodes.new('ShaderNodeVectorMath');normalize.operation='NORMALIZE';scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';setpos=nodes.new('GeometryNodeSetPosition');switch=nodes.new('GeometryNodeSwitch');switch.input_type='GEOMETRY'
 links.new(normal.outputs['Normal'],face.inputs['Value']);links.new(face.outputs['Value'],point.inputs['Value']);links.new(point.outputs['Value'],normalize.inputs[0]);links.new(normalize.outputs['Vector'],scale.inputs[0]);links.new(amplitude.outputs[0],scale.inputs['Scale']);links.new(source.outputs['Geometry'],setpos.inputs['Geometry']);links.new(scale.outputs['Vector'],setpos.inputs['Offset'])
 if selection_name:
  attr=nodes.new('GeometryNodeInputNamedAttribute');attr.data_type='FLOAT';attr.inputs['Name'].default_value=selection_name;links.new(attr.outputs['Attribute'],setpos.inputs['Selection'])
 links.new(mute.outputs[0],switch.inputs['Switch']);links.new(setpos.outputs['Geometry'],switch.inputs['False']);links.new(source.outputs['Geometry'],switch.inputs['True']);links.new(switch.outputs['Output'],output.inputs['Geometry'])
 return tree,dict(ampl='Amplitude',mute='Mute')


def create(c,kind):
 obj=c.object
 if not obj or obj.type!='MESH' or obj.library or obj.data.library or obj.override_library:raise ValueError('Select an editable polygon mesh')
 if kind!='Push':raise ValueError('Unknown operator profile')
 if __import__('construction_modes').draft(obj):raise ValueError('Finish the current construction-region edit first')
 mode=obj.mode;indices=None;group=None;modifier=None;identifier=uuid.uuid4().hex
 if mode=='EDIT':
  import bmesh
  bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table();bm.verts.index_update();indices=[v.index for v in bm.verts if v.select and not v.hide]
  if not indices:raise ValueError('Select components to push')
  bpy.ops.object.mode_set(mode='OBJECT')
 try:
  if mode not in {'EDIT','OBJECT'}:raise ValueError('Push requires Object or component selection mode')
  if indices is not None:group=obj.vertex_groups.new(name='PushSelection');group.add(indices,1.,'REPLACE')
  modifier=obj.modifiers.new('Push','NODES');modifier.node_group,inputs=push_graph(group.name if group else '');modifier.show_in_editmode=True
  if KEY not in obj:obj[KEY]={}
  obj[KEY][identifier]={'kind':kind,'uid':modifier.persistent_uid,'inputs':inputs,'selection_group':group.name if group else '', 'parameters':{p['name']:p['value'] for p in NATIVE[kind]['operators'][0]['parameters']}}
  result=OperatorProxy(obj,identifier)
  for key,node_name in inputs.items():bind(modifier.node_group.nodes[node_name].outputs[0],'default_value',result,key)
  result.record['graph_signature']=graph_signature(modifier.node_group)
  cm=__import__('construction_modes');cm.mark(obj,modifier,c.scene.openxsi_construction_mode);cm.order(obj)
  obj.update_tag();return result
 except Exception:
  if modifier:
   tree=modifier.node_group;obj.modifiers.remove(modifier)
   if tree and not tree.users:bpy.data.node_groups.remove(tree)
  if group:obj.vertex_groups.remove(group)
  if identifier in obj.get(KEY,{}):del obj[KEY][identifier]
  raise
 finally:
  if mode=='EDIT' and obj.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')

def checkpoint(op):
 if (not getattr(op,'operation_id','') and getattr(op,'kind','') not in ({'Null','Camera','Light'}|__import__('axis_generators').KINDS)) or not hasattr(op,'window'):return
 # Leave the editor's modal handler before adding a main-window Undo state.
 if getattr(op,'checkpoint_pending',False):return
 op.checkpoint_pending=True;scene_name=op.window.scene.name;owner_name=op.object_name;identifier=op.operation_id
 def save():
  op.checkpoint_pending=False
  scene=bpy.data.scenes.get(scene_name)
  if not scene or not scene.objects.get(owner_name) or (identifier and not proxy(scene.objects.get(owner_name),identifier)):return None
  import layout_state
  for window in bpy.context.window_manager.windows:
   if window.scene!=scene or window.screen.get('openxsi_primitive_window'):continue
   areas=layout_state.views(window.screen)
   if not areas:continue
   area=areas[0]
   with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):__import__('operator_undo').push(bpy.context,'Operator Parameters')
   break
  return None
 bpy.app.timers.register(save,first_interval=.01)

def defer_editor(c,owner,identifier):
 window=c.window;area=c.area;name=owner.name
 def show():
  if window not in list(bpy.context.window_manager.windows) or area not in list(window.screen.areas):return None
  obj=bpy.data.objects.get(name)
  if not proxy(obj,identifier):return None
  with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):__import__('primitive_canvas').open_editor(bpy.context,obj,identifier)
  return None
 bpy.app.timers.register(show,first_interval=.01)

class OPENXSI_OT_inspect_model_operator(bpy.types.Operator):
 bl_idname='openxsi.inspect_model_operator';bl_label='Inspect Model Operator'
 object_name:bpy.props.StringProperty();identifier:bpy.props.StringProperty()
 def execute(self,c):
  owner=c.scene.objects.get(self.object_name)
  if not proxy(owner,self.identifier):return {'CANCELLED'}
  defer_editor(c,owner,self.identifier);return {'FINISHED'}

class OPENXSI_OT_model_operator(bpy.types.Operator):
 bl_idname='openxsi.model_operator';bl_label='Model Operator';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[('Push','Push','Push points along mesh normals')]);object_name:bpy.props.StringProperty();identifier:bpy.props.StringProperty()
 @classmethod
 def poll(cls,c):return c.mode in {'OBJECT','EDIT_MESH'}
 def execute(self,c):
  try:
   result=create(c,self.kind)
   if not result:return {'CANCELLED'}
   self.object_name=result.owner.name;self.identifier=result.identifier;return {'FINISHED'}
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
 def invoke(self,c,event):
  if self.execute(c)!={'FINISHED'}:return {'CANCELLED'}
  defer_editor(c,c.scene.objects[self.object_name],self.identifier);return {'FINISHED'}

def register():
 __import__('operator_undo').register()
 bpy.utils.register_class(OPENXSI_OT_model_operator);bpy.utils.register_class(OPENXSI_OT_inspect_model_operator)
def unregister():
 __import__('operator_undo').unregister()
 bpy.utils.unregister_class(OPENXSI_OT_inspect_model_operator);bpy.utils.unregister_class(OPENXSI_OT_model_operator)
