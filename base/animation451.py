"""100 explicit animation/display routes. Native parity is not implied by dispatch."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
import character451 as ch,action451 as actions,mesh_animation451 as meshops,display451 as display
PATHS=json.loads(Path(__file__).with_name('animation451_routes.json').read_text(encoding='utf-8'))
ALIASES={p:p.replace('Animate/Create/','Model/Create/',1) for p in PATHS if p.startswith(('Animate/Create/Curve/','Animate/Create/Skeleton/'))}
MAPPINGS={p:('openxsi.animation451',{'path':p}) for p in PATHS}

def available(path,c):
 if path in ALIASES:return __import__('menu_system').allowed(ALIASES[path],c)
 if path.startswith('Display/'):return c.screen is not None
 if path.startswith('Model/Get/Primitive/Model/') or path.endswith(('Biped Guide','Biped Dog Leg Guide','Quadruped Guide')):return c.mode=='OBJECT'
 return c.object is not None and c.mode=='OBJECT' and not c.object.library and not c.object.override_library

def install(m):
 for path,value in MAPPINGS.items():m.COMMANDS[path]=value;m.NOTES[path]='Bounded evaluated host animation/display workflow. Native XSI rigs, ICE, mixer formats, defaults, history and full UI remain incomplete.'

def dispatch(c,op):
 path=op.path;label=path.split('/')[-1]
 if path not in PATHS:raise ValueError('Unknown animation route')
 if not all(math.isfinite(v) for v in [op.amount,op.height,op.radius,op.bias,op.time_scale,*op.offset]):raise ValueError('Use finite settings')
 if path in ALIASES:
  import menu_system as menus
  canonical=ALIASES[path]
  if not menus.allowed(canonical,c):raise ValueError('Select the objects and mode required by '+canonical)
  namespace,name=menus.COMMANDS[canonical][0].split('.');props=menus.COMMANDS[canonical][1];return getattr(getattr(bpy.ops,namespace),name)(**props)
 if path.startswith('Display/'):return display.operate(c,path,op)
 if path.startswith('Model/Get/Primitive/Model/'):
  kind='QUAD' if 'Quadruped' in label else 'BIPED';guide=ch.create_guide(c,kind,op.height,'Complete' in label,'Woman' in label);return ch.create_rig(c,guide,'Rig' in label)
 if '/Create/Character/' in path:return ch.character(c,label,op)
 obj=c.object;ch.local(obj)
 if c.mode!='OBJECT':raise ValueError('Use Object mode')
 if '/Actions/Store/' in path:return actions.capture(c,obj,label,op)
 if label in {'Paste Action...','Reconnect Animation Mixer'}:return actions.paste(c,obj,op,label.startswith('Reconnect'))
 if '/Tools/Import/Export/' in path:return actions.exchange(c,obj,label,op)
 if '/Deform/Deform/' in path or path.startswith('Simulate/Modify/Deform/'):return meshops.deform(c,label,op)
 if '/Deform/Envelope/' in path:return meshops.envelope(c,label,op)
 if '/Deform/Shape/' in path:return meshops.shapes(c,label,op)
 if label=='Custom Property Wizard':
  import animate_expansion as a
  name=a.valid_name(op.name)
  if name in obj:raise ValueError('An existing property with this name is preserved')
  value={'FLOAT':op.amount,'INT':op.integer,'BOOL':op.boolean,'TEXT':op.text}[op.property_type];obj[name]=value
  if op.property_type=='FLOAT':obj.id_properties_ui(name).update(min=-10000,max=10000,description=op.text)
  return name
 if label=='New DisplayInfo from Marked Parameters':
  import animate_expansion as a
  channels=a.channels(obj,op.channels)
  obj['display_info451']=json.dumps([dict(path=path,index=index) for path,index in channels]);return channels
 raise ValueError('Unimplemented animation operation')

class Animation451(bpy.types.Operator):
 bl_idname='openxsi.animation451';bl_label='Animation Workflow';bl_options={'REGISTER','UNDO'}
 path:bpy.props.StringProperty()
 name:bpy.props.StringProperty(name='Name / Shape',default='Animation')
 amount:bpy.props.FloatProperty(name='Strength / Scale',default=.25,min=-1000,max=1000)
 height:bpy.props.FloatProperty(name='Character Height',default=2,min=.1,max=100)
 radius:bpy.props.FloatProperty(name='Radius / Symmetry Tolerance',default=.001,min=.000001,max=100)
 offset:bpy.props.FloatVectorProperty(name='Offset / Fold Pivot',default=(0,0,0),size=3)
 seed:bpy.props.IntProperty(name='Seed',default=1,min=0)
 start:bpy.props.IntProperty(name='Start Frame',default=1,min=-10000,max=10000)
 end:bpy.props.IntProperty(name='End Frame',default=20,min=-10000,max=10000)
 step:bpy.props.IntProperty(name='Frame Step',default=1,min=1,max=1000)
 channels:bpy.props.StringProperty(name='Numeric Channels',default='')
 action_name:bpy.props.StringProperty(name='Source Action')
 target_name:bpy.props.StringProperty(name='Target / Source / Volume')
 rig_name:bpy.props.StringProperty(name='Armature')
 bone:bpy.props.StringProperty(name='Bone')
 group:bpy.props.StringProperty(name='Deformer Group(s)')
 bias:bpy.props.FloatProperty(name='Driver Source Offset',default=0)
 axis:bpy.props.EnumProperty(name='Rotation Axis',items=[(s,s,'') for s in 'XYZ'])
 time_scale:bpy.props.FloatProperty(name='Clip Time Scale',default=1,min=.01,max=100)
 reference_mode:bpy.props.EnumProperty(name='Shape Reference Mode',items=[('LOCAL','Local Relative','Local tangent-frame delta transport'),('OBJECT','Object Relative','Fixed object-space delta'),('ABSOLUTE','Absolute','Fixed object-space shape positions')])
 edit_shapes:bpy.props.BoolProperty(name='Edit Shapes',default=False)
 show_only:bpy.props.BoolProperty(name='Show Only Active Shape',default=False)
 property_type:bpy.props.EnumProperty(name='Property Type',items=[(s,s.title(),'') for s in ['FLOAT','INT','BOOL','TEXT']])
 integer:bpy.props.IntProperty(name='Integer Value',default=0)
 boolean:bpy.props.BoolProperty(name='Boolean Value',default=False)
 text:bpy.props.StringProperty(name='Text / Description')
 keywords:bpy.props.StringProperty(name='Object Keywords')
 attribute_name:bpy.props.StringProperty(name='Point Attribute',default='ice_id')
 filepath:bpy.props.StringProperty(name='OpenXSI JSON File',subtype='FILE_PATH')
 def invoke(self,c,event):
  if self.path=='Animate/Create/Curve/Sketch':return self.execute(c)
  if self.path in ALIASES:
   import menu_system as m
   op,props=m.COMMANDS[ALIASES[self.path]];namespace,name=op.split('.');return getattr(getattr(bpy.ops,namespace),name)('INVOKE_DEFAULT',True,**props)
  if self.path.startswith('Display/') and self.path not in {'Display/Attributes/User Keywords','Display/Attributes/Display/ICE Attributes','Display/Attributes/Unselected Tag Points'}:return self.execute(c)
  if self.path.endswith(('Export Action','Export Mixer','Import Action','Import Mixer (replace)')):c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  if not bpy.app.background:
   return __import__('extra_animate_ppg').open_451(c,self.path)
  return c.window_manager.invoke_props_dialog(self,width=430)
 def draw(self,c):
  l=self.layout;path=self.path;label=path.split('/')[-1];l.label(text=label);l.label(text='Host counterpart; full native parity incomplete')
  if path.startswith('Model/') or label in {'Biped Guide','Biped Dog Leg Guide','Quadruped Guide'}:l.prop(self,'height')
  elif '/Actions/Store/' in path:
   for key in ['name','channels','start','end','step']:l.prop(self,key)
   l.label(text='All Sources captures evaluated numeric samples')
  elif label in {'Paste Action...','Reconnect Animation Mixer'}:
   l.prop_search(self,'action_name',bpy.data,'actions');l.prop(self,'start');l.prop(self,'time_scale')
  elif label=='Custom Property Wizard':
   for key in ['name','property_type','amount' if self.property_type=='FLOAT' else 'integer' if self.property_type=='INT' else 'boolean' if self.property_type=='BOOL' else 'text']:l.prop(self,key)
  elif label=='New DisplayInfo from Marked Parameters':l.prop(self,'channels')
  elif path.startswith('Display/'):
   if label=='Unselected Tag Points':
    if c.object and c.object.type=='MESH':l.prop_search(self,'group',c.object,'vertex_groups')
   else:l.prop(self,'keywords' if label=='User Keywords' else 'attribute_name')
  elif '/Create/Character/' in path:
   if label in {'Center of Gravity','Left Foot','Right Foot'}:l.prop(self,'bone')
   if label=='Biped - Define Step Marks':
    for key in ['start','end','step']:l.prop(self,key)
   if label=='Biped - Deform Motion':l.prop(self,'offset')
  elif '/Deform/Shape/' in path:
   if label=='Preferences...':l.prop(self,'reference_mode');l.prop(self,'edit_shapes');l.prop(self,'show_only')
   elif label=='Convert Shape Reference Mode...':l.prop(self,'reference_mode')
   else:
    l.prop(self,'name')
    if label.startswith('Link '):
     l.prop_search(self,'target_name',bpy.data,'objects');l.prop(self,'channels' if label=='Link Deform with...' else 'bone');l.prop(self,'amount');l.prop(self,'bias')
     if 'Orientation' in label:l.prop(self,'axis')
  elif '/Envelope/' in path:
   if label in {'Exclusive','Inclusive','Limit'}:l.prop_search(self,'target_name',bpy.data,'objects');l.prop(self,'group')
   elif label in {'Reassign Locally','Remove Deformers'}:l.prop(self,'group')
   elif label=='Create Symmetry Mapping Template':l.prop(self,'radius')
   elif label in {'Reset Actor','Set Reference Poses'}:l.prop_search(self,'rig_name',bpy.data,'objects')
  elif '/Deform/' in path:
   if label in {'by Surface','by Spine','Footprints (ice)'}:l.prop_search(self,'target_name',bpy.data,'objects')
   l.prop(self,'amount')
   if label=='Footprints (ice)':l.prop(self,'radius')
   if label=='Shape Jitter':l.prop(self,'seed')
   if label=='Fold':l.prop(self,'offset')
  elif '/Import/Export/' in path:l.prop(self,'filepath')
 def execute(self,c):
  try:
   result=dispatch(c,self)
   if isinstance(result,set):return result
   return {'FINISHED'}
  except (ValueError,RuntimeError,KeyError,TypeError,OSError,AttributeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

class OPENXSI_PT_displayinfo451(bpy.types.Panel):
 bl_label='Marked Parameters';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return bool(c.object and c.object.get('display_info451'))
 def draw(self,c):
  import animate_expansion as a
  for row in json.loads(c.object['display_info451']):
   try:
    owner,prop,key,custom=a.access(c.object,row['path']);self.layout.prop(owner,prop,index=row['index'] if not isinstance(c.object.path_resolve(row['path']),(int,float)) else -1)
   except (ValueError,TypeError,AttributeError):self.layout.label(text='Missing: '+row['path'])

def register():
 for cls in [Animation451,OPENXSI_PT_displayinfo451]:bpy.utils.register_class(cls)
 display.register();__import__('shape_reference451').register()
def unregister():
 __import__('shape_reference451').unregister();display.unregister()
 for cls in [OPENXSI_PT_displayinfo451,Animation451]:bpy.utils.unregister_class(cls)
