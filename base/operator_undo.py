"""Whole-data Undo checkpoints for retained operator property windows."""
import bpy,json,uuid
from bpy.app.handlers import persistent
KEY='openxsi_operator_undo_context'
SEEN={}

def push(context,message):
 scene=context.scene
 # A view layer without an EditMesh selects Blender's whole-data Undo encoder.
 # The original scene, active object and BMesh stay in their existing modes.
 scratch=next((s for s in bpy.data.scenes if s.get('openxsi_undo_context')),None)
 if scratch is None:
  scratch=bpy.data.scenes.new('.OpenXSI Undo Context');scratch['openxsi_undo_context']=True
 obj=context.object
 state=dict(revision=uuid.uuid4().hex,active=obj.name if obj else '',edit=[o.name for o in scene.objects if o.mode=='EDIT'])
 scene[KEY]=json.dumps(state);SEEN[scene.name]=state['revision']
 with context.temp_override(scene=scratch,view_layer=scratch.view_layers[0],object=None,active_object=None,edit_object=None):bpy.ops.ed.undo_push(message=message)

@persistent
def restore_mode(_):
 # Whole-data Undo restores the settings, but decodes meshes in Object mode.
 # Restore component mode only when crossing one of our saved checkpoints;
 # ordinary user mode changes and unrelated mesh Undo are left alone.
 for window in bpy.context.window_manager.windows:
  if window.screen.get('openxsi_primitive_window'):continue
  scene=window.scene;raw=scene.get(KEY)
  if not raw:SEEN[scene.name]=None;continue
  state=json.loads(raw);revision=state['revision']
  if SEEN.get(scene.name)==revision:continue
  SEEN[scene.name]=revision
  if not state['edit']:continue
  owner=scene.objects.get(state['active'])
  area=next((a for a in window.screen.areas if a.type=='VIEW_3D'),None)
  if not owner or owner.mode=='EDIT' or not area:continue
  with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
   if bpy.context.mode=='OBJECT':
    window.view_layer.objects.active=owner
    bpy.ops.object.mode_set('EXEC_DEFAULT',False,mode='EDIT')

@persistent
def loaded(_):
 SEEN.clear()
 for scene in bpy.data.scenes:
  if scene.get(KEY):SEEN[scene.name]=json.loads(scene[KEY])['revision']

def register():
 for handlers,callback in ((bpy.app.handlers.undo_post,restore_mode),(bpy.app.handlers.redo_post,restore_mode),(bpy.app.handlers.load_post,loaded)):
  if callback not in handlers:handlers.append(callback)

def unregister():
 for handlers,callback in ((bpy.app.handlers.undo_post,restore_mode),(bpy.app.handlers.redo_post,restore_mode),(bpy.app.handlers.load_post,loaded)):
  if callback in handlers:handlers.remove(callback)
 SEEN.clear()
