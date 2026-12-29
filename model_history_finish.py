"""Whole/prefix history baking and point-preserving deformation collapse."""
import bpy,json
import construction_modes as cm,history_tools as ht,freeze_modeling as fm
CHOICES={}
def ready(o):
 ht.editable(o)
 if ht.batches(o):raise ValueError('Enable the entire history before freezing or collapsing')
 if any(not m.show_viewport or not m.show_render for m in o.modifiers):raise ValueError('Enable viewport and render history before freezing or collapsing')
 if any(m.type in {'CLOTH','SOFT_BODY','FLUID','PARTICLE_SYSTEM','DYNAMIC_PAINT','MULTIRES'} for m in o.modifiers):raise ValueError('Simulation/cache history needs a dedicated bake')
def sample(o,last):
 flags=[(m,m.show_viewport) for m in o.modifiers]
 try:
  for i,(m,_) in enumerate(flags):m.show_viewport=i<=last
  bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();dg.update()
  return bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
 finally:
  for m,flag in flags:m.show_viewport=flag
  bpy.context.view_layer.update()
def detach(o,mods):
 items=[i for i in cm.records(o) if any(cm.layer_matches(m,i) for m in mods)]
 for item in items:
  helper=cm.layer_helper(o,item)
  for other in list(bpy.data.objects):
   if other!=o and cm.managed(other) and any(cm.layer_helper(other,i)==helper for i in cm.records(other)):cm.make_unique(other)
 cm.make_unique(o)
 return [(i,cm.layer_helper(o,i),cm.layer_modifier(o,i).node_group) for i in cm.records(o) if any(cm.layer_matches(m,i) for m in mods)]
def cleanup(o,removed):
 for item,helper,group in removed:
  if group and not group.users:bpy.data.node_groups.remove(group)
  if helper and helper.users<=1:
   mesh=helper.data;bpy.data.objects.remove(helper,do_unlink=True)
   if not mesh.users:bpy.data.meshes.remove(mesh)
  o.pop(item['property'],None)
def freeze(o,last=None):
 ready(o);last=len(o.modifiers)-1 if last is None else last
 if not -1<=last<len(o.modifiers):raise ValueError('Choose a valid history boundary')
 mods=list(o.modifiers)[:last+1];mesh=sample(o,last)
 try:
  for k in o.data.keys():mesh[k]=o.data[k]
  removed=detach(o,mods);prefixes=tuple('["'+item['property']+'"]' for item,_,_ in removed)
  fm.apply(o,mesh,mods,prefixes);cleanup(o,removed)
 except Exception:
  if not mesh.users:bpy.data.meshes.remove(mesh)
  raise
def collapse(o,first,last):
 ready(o);mods=list(o.modifiers)
 if not 0<=first<=last<len(mods):raise ValueError('Choose an ordered contiguous deformation range')
 selected=mods[first:last+1];kind=cm.region(o,selected[0]);records=cm.records(o)
 if any(cm.region(o,m)!=kind for m in selected):raise ValueError('Collapse one construction region at a time')
 if any(m.type not in {'SIMPLE_DEFORM','DISPLACE','ARMATURE'} and not (m.type=='NODES' and m.node_group and m.node_group.get('openxsi_native_profile')=='Push') and not any(cm.layer_matches(m,i) and i['working'] for i in records) for m in selected):raise ValueError('Only supported point-preserving deformations can collapse; topology and stored shape combiners are preserved')
 before=sample(o,first-1);after=None
 try:
  after=sample(o,last)
  if not cm.same_topology(before,after):raise ValueError('This range changes topology and cannot collapse to offsets')
  offsets=[v.co-before.vertices[i].co for i,v in enumerate(after.vertices)]
  removed=detach(o,selected);item=cm.add_layer(o,kind,offsets,'Offset',True)
  new=cm.layer_modifier(o,item);prefixes=tuple('["'+i['property']+'"]' for i,_,_ in removed)
  fm.apply(o,None,selected,prefixes,detach_generator=False);cleanup(o,removed)
  o.modifiers.move(list(o.modifiers).index(new),first);o.update_tag();return item
 finally:
  bpy.data.meshes.remove(before)
  if after:bpy.data.meshes.remove(after)
def choices(self,c):
 key=tuple(m.name for m in c.object.modifiers) if c.object else ()
 if key not in CHOICES:CHOICES[key]=[(n,n,'') for n in key] or [('NONE','No history','')]
 return CHOICES[key]
class HistoryBake(bpy.types.Operator):
 bl_idname='openxsi.history_bake';bl_label='Freeze / Collapse History';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[('ALL','Freeze Selected','Freeze entire history at current frame'),('PREFIX','Freeze through Operator','Freeze generator through the selected operator'),('COLLAPSE','Collapse Operators','Replace consecutive deformations by a point-offset operator')])
 first:bpy.props.EnumProperty(name='First operator',items=choices)
 last:bpy.props.EnumProperty(name='Last operator',items=choices)
 @classmethod
 def poll(cls,c):return bool(c.mode=='OBJECT' and c.object and c.object.type=='MESH')
 def invoke(self,c,e):return self.execute(c) if self.action=='ALL' else __import__('generic_ppg').open_operator_ppg(c,self,width=470,confirm_text='Apply')
 def draw(self,c):
  self.layout.prop(self,'action',text='Operation')
  if self.action=='COLLAPSE':self.layout.prop(self,'first')
  if self.action!='ALL':self.layout.prop(self,'last')
  self.layout.label(text='Selected history and its parameter animation are baked at this frame.')
 def execute(self,c):
  try:
   if self.action=='ALL':
    for o in c.selected_objects:ready(o)
    for o in c.selected_objects:freeze(o)
   elif self.action=='PREFIX':freeze(c.object,list(c.object.modifiers).index(c.object.modifiers[self.last]))
   else:collapse(c.object,list(c.object.modifiers).index(c.object.modifiers[self.first]),list(c.object.modifiers).index(c.object.modifiers[self.last]))
  except (ValueError,RuntimeError,KeyError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
PATHS={'Edit/Operator/Freeze Operator Stack':'ALL','Edit/Operator/Freeze Selected':'ALL','Edit/Operator/Freeze through Operator...':'PREFIX','Edit/Operator/Collapse Operators...':'COLLAPSE'}
def register():
 bpy.utils.register_class(HistoryBake);m=__import__('menu_system')
 for path,action in PATHS.items():
  m.COMMANDS[path]=(HistoryBake.bl_idname,{'action':action})
  label=path.rsplit('/',1)[1]
  if label not in m.CATALOG['Edit/Operator']:m.CATALOG['Edit/Operator'].append(label)
def unregister():
 m=__import__('menu_system')
 for path in PATHS:m.COMMANDS.pop(path,None)
 bpy.utils.unregister_class(HistoryBake)
