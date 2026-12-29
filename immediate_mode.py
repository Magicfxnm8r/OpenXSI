"""Accepted-operation Modeling bake for supported mesh tools; cancel is inert."""
import bpy
import freeze_modeling as fm
PATCHES=[];GROUPS=[]
def enabled(c):return bool(getattr(c.scene,'openxsi_immediate_mode',False))
def check(o):
 mesh,mods=fm.prepare(o);bpy.data.meshes.remove(mesh)
def finish(o):
 mesh,mods=fm.prepare(o);fm.apply(o,mesh,mods);o.update_tag()
def patch(owner,name,replacement):PATCHES.append((owner,name,getattr(owner,name)));setattr(owner,name,replacement)
class Primitive(bpy.types.Operator):
 bl_idname='openxsi.immediate_primitive';bl_label='Primitive - Immediate';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.StringProperty()
 def invoke(self,c,e):
  import primitive_parameters as pp
  if self.kind not in KINDS:self.report({'WARNING'},'Immediate mode is not implemented for this primitive family');return {'CANCELLED'}
  p=getattr(self,'p_'+self.kind)
  for k,v in pp.defaults(self.kind).items():setattr(p,k,v)
  return __import__('generic_ppg').open_operator_ppg(c,self,width=440,confirm_text='OK')
 def draw(self,c):
  import primitive_parameters as pp
  self.layout.label(text=self.kind);p=getattr(self,'p_'+self.kind);seen=set();group=None
  for spec in pp.SCHEMAS[self.kind]:
   k=spec['name']
   if k in seen:continue
   seen.add(k)
   if spec['group']!=group:group=spec['group'];self.layout.label(text=group)
   self.layout.prop(p,k,text=spec.get('label',k))
 def execute(self,c):
  import primitive_parameters as pp
  o=None
  try:
   p={k:getattr(getattr(self,'p_'+self.kind),k) for k in pp.defaults(self.kind)};pp.validate(self.kind,p)
   o=pp.create(c,self.kind);pp.rebuild(o,p);finish(o)
  except (ValueError,RuntimeError) as error:
   if o:
    mesh=o.data;bpy.data.objects.remove(o,do_unlink=True)
    if not mesh.users:bpy.data.meshes.remove(mesh)
   self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
class Push(bpy.types.Operator):
 bl_idname='openxsi.immediate_push';bl_label='Push - Immediate';bl_options={'REGISTER','UNDO'}
 amplitude:bpy.props.FloatProperty(name='Amplitude',default=0)
 mute:bpy.props.BoolProperty(name='Mute',default=False)
 def invoke(self,c,e):return __import__('generic_ppg').open_operator_ppg(c,self,width=380,confirm_text='OK')
 def draw(self,c):self.layout.prop(self,'amplitude');self.layout.prop(self,'mute')
 def execute(self,c):
  import model_operator_parameters as mp
  try:
   check(c.object);proxy=mp.create(c,'Push');proxy.rebuild({'ampl':self.amplitude,'mute':self.mute});finish(c.object)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
KINDS=[]
def register():
 import primitive_parameters as pp,modeling_tools as mt,model_operator_parameters as mp,sphere_parameters as sp
 bpy.types.Scene.openxsi_immediate_mode=bpy.props.BoolProperty(name='Immediate Mode',description='Freeze Modeling after accepting supported mesh operations',default=False,options={'SKIP_SAVE'})
 for kind in pp.ORDER:
  if kind in pp.CURVE_KINDS|pp.SURFACE_KINDS|pp.IMPLICIT_KINDS|{'Null','Camera','Light'}:continue
  fields={};valid=True
  for k,v in pp.defaults(kind).items():
   if type(v) is bool:fields[k]=bpy.props.BoolProperty(default=v)
   elif type(v) is int:fields[k]=bpy.props.IntProperty(default=v)
   elif type(v) is float:fields[k]=bpy.props.FloatProperty(default=v)
   elif type(v) is str:fields[k]=bpy.props.StringProperty(default=v)
   else:valid=False;break
  if not valid:continue
  cls=type('OPENXSI_Immediate_'+kind,(bpy.types.PropertyGroup,),{'__annotations__':fields});bpy.utils.register_class(cls);GROUPS.append(cls);KINDS.append(kind);Primitive.__annotations__['p_'+kind]=bpy.props.PointerProperty(type=cls)
 bpy.utils.register_class(Primitive);bpy.utils.register_class(Push)
 original=pp.OPENXSI_OT_primitive_parameters.invoke
 def primitive_invoke(self,c,e):
  if enabled(c) and self.kind in KINDS:
   result=bpy.ops.openxsi.immediate_primitive('INVOKE_DEFAULT',kind=self.kind);return {'FINISHED'} if result=={'RUNNING_MODAL'} else result
  return original(self,c,e)
 patch(pp.OPENXSI_OT_primitive_parameters,'invoke',primitive_invoke)
 original_push=mp.OPENXSI_OT_model_operator.invoke
 def push_invoke(self,c,e):
  if enabled(c):
   result=bpy.ops.openxsi.immediate_push('INVOKE_DEFAULT');return {'FINISHED'} if result=={'RUNNING_MODAL'} else result
  return original_push(self,c,e)
 patch(mp.OPENXSI_OT_model_operator,'invoke',push_invoke)
 original_deform=mt.OPENXSI_OT_deform.execute
 def deform_execute(self,c):
  try:
   if enabled(c):check(c.object)
   result=original_deform(self,c)
   if enabled(c) and result=={'FINISHED'}:__import__('main_menu_bar').tag_modifiers();finish(c.object)
   return result
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
 patch(mt.OPENXSI_OT_deform,'execute',deform_execute)
 original_sphere=sp.OPENXSI_OT_sphere_parameters.invoke;execute_sphere=sp.OPENXSI_OT_sphere_parameters.execute;draw_sphere=sp.OPENXSI_OT_sphere_parameters.draw
 def sphere_invoke(self,c,e):
  if enabled(c):
   self.key_flags=(False,)*7
   if self.object_name:
    o=c.scene.objects.get(self.object_name)
    if not sp.can_edit(o):return {'CANCELLED'}
    self.sphere_name=o.name;self.subdivision_rule=o.get('openxsi_subdivision_rule','CATMULL_CLARK')
    for k in sp.PARAMETERS:setattr(self,k,o['openxsi_sphere'][k])
   return __import__('generic_ppg').open_operator_ppg(c,self,width=450,confirm_text='OK')
  return original_sphere(self,c,e)
 def sphere_execute(self,c):
  target=c.scene.objects.get(self.object_name) if self.object_name else None
  try:
   if enabled(c) and target:check(target)
   result=execute_sphere(self,c)
   if enabled(c) and result=={'FINISHED'}:finish(target if target else c.object)
   return result
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
 def sphere_draw(self,c):
  if not enabled(c):return draw_sphere(self,c)
  self.layout.prop(self,'sphere_name')
  for name in sp.PARAMETERS:self.layout.prop(self,name)
  self.layout.prop(self,'subdivision_rule')
 patch(sp.OPENXSI_OT_sphere_parameters,'invoke',sphere_invoke);patch(sp.OPENXSI_OT_sphere_parameters,'execute',sphere_execute);patch(sp.OPENXSI_OT_sphere_parameters,'draw',sphere_draw)
 selection=__import__('openxsi_blender').OPENXSI_OT_selection;original_selection=selection.execute
 def selection_execute(self,c):
  done=enabled(c) and c.object and c.object.type=='MESH' and c.object.mode=='EDIT' and self.mode=='OBJECT' and c.scene.openxsi_construction_mode=='MODELING'
  result=original_selection(self,c)
  if done and result=={'FINISHED'}:
   try:finish(c.object)
   except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error))
  return result
 patch(selection,'execute',selection_execute)
def unregister():
 for owner,name,original in reversed(PATCHES):setattr(owner,name,original)
 PATCHES.clear();bpy.utils.unregister_class(Push);bpy.utils.unregister_class(Primitive)
 for cls in reversed(GROUPS):bpy.utils.unregister_class(cls)
 GROUPS.clear();KINDS.clear();del bpy.types.Scene.openxsi_immediate_mode
