"""Bake the Modeling prefix without evaluating away later construction regions."""
import bpy,json
import construction_modes as cm

def generator_keys(o):
 return [k for k in o.keys() if k.startswith(('openxsi_sphere','openxsi_primitive','openxsi_axis_','openxsi_subdivision_')) or k in {'openxsi_mesh_subdivision','openxsi_source_signature','openxsi_construction_settings'}]

def prepare(o):
 cm.eligible(o)
 if o.get('ox_disabled_history') and json.loads(o['ox_disabled_history']):raise ValueError('Re-enable the disabled history before Freeze Modeling')
 if o.override_library:raise ValueError('Freeze Modeling requires a local editable object')
 if o.mode!='OBJECT' or cm.draft(o):raise ValueError('Finish the component or regional edit before Freeze Modeling')
 kinds=[cm.region(o,m) for m in o.modifiers]
 if kinds!=sorted(kinds,key=cm.ORDER.index):raise ValueError('Construction region order is invalid; history was preserved')
 modeling=[m for m in o.modifiers if cm.region(o,m)=='MODELING']
 if any(not m.show_viewport or not m.show_render for m in modeling):raise ValueError('Enable Modeling operators in viewport and render before freezing')
 # A simulation/cache or opaque procedural generator needs its own freeze contract.
 if any(m.type in {'CLOTH','SOFT_BODY','FLUID','PARTICLE_SYSTEM','DYNAMIC_PAINT','MULTIRES'} for m in modeling):raise ValueError('This Modeling operator cannot yet be frozen safely')
 cm.records(o);json.loads(o.get('ox_region_uids','{}'));json.loads(o.get('openxsi_construction_regions','{}'))
 mesh=cm.capture(o,'MODELING')
 try:
  for key in o.data.keys():mesh[key]=o.data[key]
  # Upper regions use point indices. Baking must preserve their evaluated input.
  upper=[m for m in o.modifiers if m not in modeling]
  if upper and not mesh.vertices:raise ValueError('Cannot preserve upper regions with an empty Modeling result')
  return mesh,modeling
 except Exception:
  bpy.data.meshes.remove(mesh);raise

def apply(o,mesh,modeling,extra_prefixes=(),detach_generator=True):
 removed={m.persistent_uid for m in modeling};names={m.name for m in modeling}
 operator_ids=[key for key,record in o.get('openxsi_operators',{}).items() if record.get('uid') in removed]
 extra_prefixes=tuple(extra_prefixes)+tuple('["openxsi_operators"]["'+key+'"]' for key in operator_ids)
 if mesh is not None:
  old=o.data;mesh.name=old.name+' Frozen Modeling';o.data=mesh
 # Do not touch upper modifiers, their drivers/actions, weights or helper objects.
 for m in modeling:o.modifiers.remove(m)
 cm.write(o,[i for i in cm.records(o) if i.get('uid') not in removed and not (i.get('uid') is None and i.get('modifier') in names)])
 o['ox_region_uids']=json.dumps({k:v for k,v in json.loads(o.get('ox_region_uids','{}')).items() if k not in {str(i) for i in removed}})
 o['openxsi_construction_regions']=json.dumps({k:v for k,v in json.loads(o.get('openxsi_construction_regions','{}')).items() if k not in names})
 # Baked modifier animation must not revive if a modifier name is reused.
 if o.animation_data:
  prefixes=tuple('modifiers['+json.dumps(n)+']' for n in names)+tuple('["'+k+'"]' for k in generator_keys(o) if detach_generator)+tuple(extra_prefixes)
  if prefixes:
   for f in list(o.animation_data.drivers):
    if f.data_path.startswith(prefixes):o.driver_remove(f.data_path,f.array_index)
  # Shared actions stay untouched. Remove only this object's animation channels.
  def trim(action):
   action=action.copy()
   for layer in action.layers:
    for strip in layer.strips:
     for bag in strip.channelbags:
      for f in list(bag.fcurves):
       if f.data_path.startswith(prefixes):bag.fcurves.remove(f)
   return action
  action=o.animation_data.action
  if action and prefixes:
   slot=o.animation_data.action_slot
   o.animation_data.action=trim(action)
   if slot:o.animation_data.action_slot_handle=slot.handle
  def strips(items):
   for strip in items:
    if strip.type=='CLIP' and strip.action and prefixes:
     handle=strip.action_slot_handle;strip.action=trim(strip.action);strip.action_slot_handle=handle
    elif strip.type=='META':strips(strip.strips)
  for track in o.animation_data.nla_tracks:strips(track.strips)
 if detach_generator:
  for key in generator_keys(o):del o[key]
 for key in operator_ids:del o['openxsi_operators'][key]
 if o.get('openxsi_host_geometry_generator') in removed:o.pop('openxsi_host_geometry_generator',None)
 o.update_tag()

class FreezeModeling(bpy.types.Operator):
 bl_idname='openxsi.freeze_modeling';bl_label='Freeze Modeling';bl_options={'REGISTER','UNDO'}
 bl_description='Bake Modeling at the current frame while preserving Shape Modeling, Animation and Secondary Shape Modeling'
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT' and bool(c.selected_objects)
 def execute(self,c):
  prepared=[]
  try:
   for o in c.selected_objects:
    mesh,mods=prepare(o);prepared.append((o,mesh,mods))
  except (ValueError,RuntimeError) as error:
   for _,mesh,_ in prepared:bpy.data.meshes.remove(mesh)
   self.report({'WARNING'},str(error));return {'CANCELLED'}
  __import__('generator_inputs').close_owned_inspectors(c,[o for o,_,_ in prepared])
  for o,mesh,mods in prepared:apply(o,mesh,mods)
  c.view_layer.update();self.report({'INFO'},'Modeling frozen; upper construction regions preserved')
  return {'FINISHED'}

def register():
 bpy.utils.register_class(FreezeModeling)
 menus=__import__('menu_system')
 menus.COMMANDS['Edit/Operator/Freeze Modeling']=('openxsi.freeze_modeling',{})
 if 'Freeze Modeling' not in menus.CATALOG['Edit/Operator']:menus.CATALOG['Edit/Operator'].append('Freeze Modeling')

def unregister():
 __import__('menu_system').COMMANDS.pop('Edit/Operator/Freeze Modeling',None)
 if 'Freeze Modeling' in __import__('menu_system').CATALOG['Edit/Operator']:__import__('menu_system').CATALOG['Edit/Operator'].remove('Freeze Modeling')
 bpy.utils.unregister_class(FreezeModeling)




