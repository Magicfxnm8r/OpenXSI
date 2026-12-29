"""Generator input operations for retained axis and subdivision outputs."""
import bpy,sys
MAPPINGS={
 'Edit/Operator/Select Generator Inputs':('openxsi.generator_input',{'action':'SELECT'}),
 'Edit/Operator/Hide/Unhide Generator Inputs':('openxsi.generator_input',{'action':'VISIBILITY'}),
 'Edit/Operator/Freeze Generator & Delete Inputs':('openxsi.generator_input',{'action':'FREEZE_DELETE'})}
AXIS_KEYS={'openxsi_axis_source','openxsi_axis_guard','openxsi_axis_error','openxsi_primitive_kind','openxsi_primitive','openxsi_primitive_signature','openxsi_primitive_applied','openxsi_source_signature'}
SUBDIV_KEYS={'openxsi_subdivision_input','openxsi_mesh_subdivision','openxsi_subdivision_signature','openxsi_subdivision_source_signature','openxsi_subdivision_error'}

def source(obj):
 if not obj:return None
 if obj.get('openxsi_mesh_subdivision'):return obj.get('openxsi_subdivision_input')
 if obj.get('openxsi_primitive_kind') in {'Extrusion Along Axis','Revolution Around Axis'}:return obj.get('openxsi_axis_source')
 return None

def validate(c,obj,action):
 src=source(obj)
 if c.mode!='OBJECT' or not obj or not src:raise ValueError('Select a retained extrusion, revolution or subdivision result with an input')
 if obj.library or obj.override_library or src.library or src.override_library:raise ValueError('Linked and overridden generator inputs are preserved')
 if src.name not in c.scene.objects or src.name not in c.view_layer.objects:raise ValueError('Input is unavailable in this scene or view layer')
 if action=='SELECT' and (src.hide_get() or src.hide_viewport or src.hide_select):raise ValueError('Unhide and unlock the input before selecting it')
 if action=='FREEZE_DELETE':
  if obj==src or src.children or len(src.users_scene)>1:raise ValueError('Input hierarchy or multi-scene use prevents deleting it')
  users=bpy.data.user_map(subset={src}).get(src,set())
  if any(user!=obj and not isinstance(user,(bpy.types.Scene,bpy.types.Collection)) for user in users):raise ValueError('Input is referenced elsewhere; it is preserved')
 return src

def available(path,c):
 try:validate(c,c.object,MAPPINGS[path][1]['action']);return True
 except (ValueError,ReferenceError):return False

def close_owned_inspectors(c,objects):
 """Retire input widgets now; destroy their windows after the invoking operator returns."""
 import inspector_windows
 names={o.name for o in objects};pending=set()
 for window in list(c.window_manager.windows):
  if window.scene!=c.scene or len(window.screen.areas)!=1:continue
  matched=False
  for flag,module_name in inspector_windows.FLAGS.items():
   module=sys.modules.get(module_name);op=module.ACTIVE.get(window.as_pointer()) if module else None
   if not window.screen.get(flag) or not op:continue
   target=getattr(op,'object_name',None)
   if module_name=='ppg_canvas':target=window.screen.openxsi_sphere_editor.object_name
   if target in names:matched=True;break
  if not matched:continue
  inspector_windows.finish_edits(window);ptr=window.as_pointer();pending.add(ptr)
  for flag,module_name in inspector_windows.FLAGS.items():
   if flag in window.screen:del window.screen[flag]
   module=sys.modules.get(module_name)
   if module:module.ACTIVE.pop(ptr,None)
 if not pending:return
 def close_after_operation():
  for window in list(bpy.context.window_manager.windows):
   ptr=window.as_pointer()
   if ptr not in pending or len(window.screen.areas)!=1:continue
   with bpy.context.temp_override(window=window):bpy.ops.wm.window_close()
   sphere=sys.modules.get('sphere_window')
   if sphere:sphere.WINDOWS.discard(ptr);sphere.EDITOR_HANDLES.pop(ptr,None)
  return None
 bpy.app.timers.register(close_after_operation,first_interval=.05)

def execute(c,obj,action):
 src=validate(c,obj,action)
 if action=='SELECT':
  for other in c.selected_objects:other.select_set(False)
  src.select_set(True);c.view_layer.objects.active=src
 elif action=='VISIBILITY':
  hidden=not src.hide_get();src.hide_set(hidden);src.hide_render=hidden
  if obj.get('openxsi_axis_source'):
   import json
   p=dict(obj['openxsi_primitive']);p['_hide_input']=hidden;obj['openxsi_primitive']=p;obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
 elif action=='FREEZE_DELETE':
  close_owned_inspectors(c,[obj,src]);validate(c,obj,action)
  keys=SUBDIV_KEYS if obj.get('openxsi_mesh_subdivision') else AXIS_KEYS
  saved={k:(obj[k].to_dict() if hasattr(obj[k],'to_dict') else obj[k]) for k in keys if k in obj}
  try:
   for key in saved:del obj[key]
   bpy.data.objects.remove(src,do_unlink=True)
  except Exception:
   for key,value in saved.items():obj[key]=value
   raise
 else:raise ValueError('Unknown generator operation')

class OPENXSI_OT_generator_input(bpy.types.Operator):
 bl_idname='openxsi.generator_input';bl_label='Generator Inputs';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[('SELECT','Select Generator Inputs',''),('VISIBILITY','Hide/Unhide Generator Inputs',''),('FREEZE_DELETE','Freeze Generator & Delete Inputs','')])
 def invoke(self,c,event):
  try:validate(c,c.object,self.action)
  except ValueError as error:self.report({'ERROR'},str(error));return {'CANCELLED'}
  if self.action=='FREEZE_DELETE':return c.window_manager.invoke_confirm(self,event,title='Freeze Generator & Delete Inputs',message='Keep the current output and delete its unshared input object.')
  return self.execute(c)
 def execute(self,c):
  try:execute(c,c.object,self.action)
  except (ValueError,RuntimeError) as error:self.report({'ERROR'},str(error));return {'CANCELLED'}
  return {'FINISHED'}

def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]='Retained axis/subdivision inputs only. Native select, viewport/render visibility and freeze/delete fixtures retained; complete native operator-stack and multi-input behavior remain incomplete.'
def register():bpy.utils.register_class(OPENXSI_OT_generator_input)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_generator_input)
