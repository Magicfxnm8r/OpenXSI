"""Native-style logical hide selection and live solid material colors."""
import bpy
from bpy.app.handlers import persistent
KEYS=[];BUSY=False;TRACE=[]
class HiddenSelection(bpy.types.PropertyGroup):
 object:bpy.props.PointerProperty(type=bpy.types.Object)
def remembered(c):return [x.object for x in getattr(c.scene,'openxsi_hidden_selection',[]) if x.object and x.object.name in c.view_layer.objects]
def remember(c,objects):
 c.scene.openxsi_hidden_selection.clear()
 for o in objects:c.scene.openxsi_hidden_selection.add().object=o
def selected(c):
 visible=list(c.selected_objects);old=remembered(c)
 if c.view_layer.objects.active in old and any(o.hide_get() for o in old):return old
 if visible:return visible
 return old if c.view_layer.objects.active in old else ([c.view_layer.objects.active] if c.view_layer.objects.active and c.view_layer.objects.active.hide_get() else [])

def select_logical(c,objects,active=None):
 objects=[o for o in objects if o.name in c.view_layer.objects]
 for o in c.view_layer.objects:o.select_set(False)
 for o in objects:
  if not o.hide_get():o.select_set(True)
 remember(c,objects);c.view_layer.objects.active=active if active in objects else next(iter(objects),None)

def component_toggle(c,reveal=False):
 import bmesh
 objects=[];seen=set();changed=False
 for obj in c.view_layer.objects:
  if obj.type=='MESH' and obj.mode=='EDIT' and obj.data.as_pointer() not in seen:objects.append(obj);seen.add(obj.data.as_pointer())
 for obj in objects:
  if obj.type!='MESH':continue
  bm=bmesh.from_edit_mesh(obj.data)
  if reveal:
   for elements in [bm.verts,bm.edges,bm.faces]:
    for e in elements:
     if e.hide:e.hide_set(False);e.select_set(True);changed=True
   bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False);continue
  domain='FACE' if c.tool_settings.mesh_select_mode[2] else 'EDGE' if c.tool_settings.mesh_select_mode[1] else 'POINT'
  seq={'POINT':bm.verts,'EDGE':bm.edges,'FACE':bm.faces}[domain];name='openxsi_hide_'+domain.lower()+'_batch';layer=seq.layers.int.get(name) or seq.layers.int.new(name)
  selected=[e for e in seq if e.select and not e.hide]
  targets=[e for e in seq if e.hide] if reveal else selected or [e for e in seq if e.hide and e[layer]]
  if not targets and not selected:targets=[e for e in seq if e.hide]
  if not targets:continue
  hide=bool(selected) and not reveal
  if hide:
   for e in seq:e[layer]=0
  for e in targets:e[layer]=int(hide);e.hide_set(hide);e.select_set(not hide)
  if hide:__import__('selection_sets').record_hidden(c,obj,bm,domain)
  if reveal:
   for elements in [bm.verts,bm.edges,bm.faces]:
    for e in elements:e.hide_set(False)
  bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False);changed=True
 return changed

class ComponentVisibility(bpy.types.Operator):
 bl_idname='openxsi.component_visibility';bl_label='Hide/Unhide Components';bl_options={'REGISTER','UNDO'}
 reveal:bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})
 @classmethod
 def poll(cls,c):return c.mode=='EDIT_MESH'
 def execute(self,c):return {'FINISHED'} if component_toggle(c,self.reveal) else {'CANCELLED'}
def refresh(c):
 import xsi_explorer as e
 for s in list(e.STATE.values()):
  try:
   if s.window.scene!=c.scene:continue
   with c.temp_override(window=s.window,area=s.area,region=next(r for r in s.area.regions if r.type=='WINDOW')):e.preview(bpy.context,s,bpy.context.scene.objects.get(s.focus) if s.focus else None)
  except (ReferenceError,RuntimeError):pass
 for a in c.screen.areas:a.tag_redraw()
class ToggleVisibility(bpy.types.Operator):
 bl_idname='openxsi.toggle_visibility';bl_label='Hide/Unhide Selection';bl_options={'REGISTER','UNDO'}
 @classmethod
 def poll(cls,c):return c.mode in {'OBJECT','EDIT_MESH'}
 def execute(self,c):
  if c.mode=='EDIT_MESH':return {'FINISHED'} if component_toggle(c) else {'CANCELLED'}
  objects=__import__('pass_manager').editable_visibility(c,selected(c))
  TRACE.append(dict(objects=[o.name for o in objects],area=c.area.type if c.area else '',before=[o.hide_get() for o in objects]));del TRACE[:-8]
  if not objects:return {'CANCELLED'}
  remember(c,objects);active=c.view_layer.objects.active
  for o in objects:o.hide_set(not o.hide_get())
  for o in objects:
   if not o.hide_get():o.select_set(True)
  c.view_layer.objects.active=active if active in objects else objects[0];refresh(c);return {'FINISHED'}
def surface_color(mat):
 if not mat or not mat.use_nodes or not mat.node_tree:return None
 out=next((n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
 socket=out.inputs.get('Surface') if out else None
 if not socket or not socket.is_linked:return None
 node=socket.links[0].from_node
 color=node.inputs.get('diffuse') if node.get('openxsi_phong') else node.inputs.get('Base Color') or node.inputs.get('Color')
 if color and color.type=='RGBA' and not color.is_linked:return tuple(color.default_value)
 return None
def manage(mat):
 if not mat or (mat.library and not mat.override_library):return
 if not mat.get('openxsi_solid_shader_color'):mat['openxsi_solid_shader_color']=True
 color=surface_color(mat)
 if color and any(abs(a-b)>1e-6 for a,b in zip(color,mat.diffuse_color)):mat.diffuse_color=color
@persistent
def sync(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for mat in bpy.data.materials:
   if mat.get('openxsi_solid_shader_color'):manage(mat)
 finally:BUSY=False
DISPLAY_MODES = (
 ('BOUNDING_BOX','Bounding Box'), ('WIREFRAME','Wireframe'), ('HIDDEN_LINE','Hidden Line Removal'),
 ('CONSTANT','Constant'), ('SOLID','Shaded'), ('TEXTURED','Textured'),
 ('DECAL','Textured Decal'), ('MATERIAL','Material Preview'), ('RENDERED','High Quality'),
)

def display_mode(space):
 if __import__('viewport_display_ops').get_state(space).get('bbox_mode'):
  return 'BOUNDING_BOX'
 shading=space.shading
 if shading.type=='WIREFRAME':
  return 'HIDDEN_LINE' if not shading.show_xray_wireframe else 'WIREFRAME'
 if shading.type=='SOLID':
  if shading.color_type=='TEXTURE':
   return 'DECAL' if shading.light=='FLAT' else 'TEXTURED'
  return 'CONSTANT' if shading.light=='FLAT' else 'SOLID'
 return shading.type

class Shading(bpy.types.Operator):
 bl_idname='openxsi.viewport_shading';bl_label='Viewport Shading'
 shade:bpy.props.EnumProperty(items=[(key,label,'') for key,label in DISPLAY_MODES])
 def execute(self,c):
  space=c.space_data
  if not space or space.type!='VIEW_3D':return {'CANCELLED'}
  vdo=__import__('viewport_display_ops')
  shading=space.shading
  mode=self.shade
  if mode=='BOUNDING_BOX':
   __import__('wire_display').configure(space,'WIREFRAME')
   vdo.apply_bbox(c.scene,space,True)
   c.area.tag_redraw();return {'FINISHED'}
  vdo.apply_bbox(c.scene,space,False)
  if mode in {'WIREFRAME','HIDDEN_LINE'}:
   __import__('wire_display').configure(space,'WIREFRAME')
   shading.show_xray_wireframe=mode=='WIREFRAME'
  elif mode in {'SOLID','CONSTANT','TEXTURED','DECAL'}:
   __import__('wire_display').configure(space,'SOLID')
   textured=mode in {'TEXTURED','DECAL'}
   shading.color_type='TEXTURE' if textured else 'MATERIAL'
   shading.light='FLAT' if mode in {'CONSTANT','DECAL'} else 'STUDIO'
   if textured:
    __import__('texture_display').prepare(c.scene)
   else:
    for o in c.scene.objects:
     for slot in o.material_slots:manage(slot.material)
  else:
   __import__('wire_display').configure(space,mode)
  c.area.tag_redraw();return {'FINISHED'}

def register():
 __import__('wire_display').register()
 __import__('viewport_display_ops').register()
 for cls in [HiddenSelection,ToggleVisibility,Shading,ComponentVisibility]:bpy.utils.register_class(cls)
 bpy.types.Scene.openxsi_hidden_selection=bpy.props.CollectionProperty(type=HiddenSelection)
 bpy.app.handlers.depsgraph_update_post.append(sync)
 __import__('texture_display').register()
 kc=bpy.context.window_manager.keyconfigs.addon
 if kc:
  for name,space in [('Object Mode','EMPTY'),('3D View','VIEW_3D')]:
   km=kc.keymaps.new(name=name,space_type=space)
   k=km.keymap_items.new('openxsi.toggle_visibility','H','PRESS',head=True);KEYS.append((km,k))
   k=km.keymap_items.new('openxsi.visibility','H','PRESS',alt=True,head=True);k.properties.action='SHOW';KEYS.append((km,k))
  km=kc.keymaps.new(name='Mesh',space_type='EMPTY')
  k=km.keymap_items.new('openxsi.component_visibility','H','PRESS',head=True);k.properties.reveal=False;KEYS.append((km,k))
  k=km.keymap_items.new('openxsi.component_visibility','H','PRESS',alt=True,head=True);k.properties.reveal=True;KEYS.append((km,k))
def unregister():
 __import__('texture_display').unregister()
 __import__('viewport_display_ops').unregister()
 __import__('wire_display').unregister()
 for km,k in KEYS:km.keymap_items.remove(k)
 KEYS.clear()
 if sync in bpy.app.handlers.depsgraph_update_post:bpy.app.handlers.depsgraph_update_post.remove(sync)
 del bpy.types.Scene.openxsi_hidden_selection
 for cls in [ComponentVisibility,Shading,ToggleVisibility,HiddenSelection]:bpy.utils.unregister_class(cls)
