"""One automatic property inspector per scene; unrelated editors stay open.

Close only after the replacement is initialized and the invoking operator has
returned. Never close a main window, graph editor, manager or Apply/Cancel form.
"""
import bpy,sys
FLAGS={'openxsi_text_window':'text_canvas','openxsi_sphere_window':'ppg_canvas',
       'openxsi_proportional_window':'proportional_canvas',
       'openxsi_primitive_window':'primitive_canvas',
       'openxsi_lattice_window':'lattice_canvas',
       'openxsi_material_window':'material_canvas'}

def automatic(window):return any(window.screen.get(k) for k in FLAGS)

def reuse(context):
 module=sys.modules.get('object_settings')
 return module.reuse_window(context) if module else None

def finish_edits(window):
 """Keep live edits and commit valid pending text; invalid text keeps last value."""
 ptr=window.as_pointer();area=window.screen.areas[0]
 with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
  for flag,module_name in FLAGS.items():
   if not window.screen.get(flag):continue
   module=sys.modules.get(module_name);op=module.ACTIVE.get(ptr) if module else None
   if not op:continue
   if module_name=='material_canvas' and op.picker:
    import material_color_popup as popup
    if op.picker.get('sampling'):window.cursor_modal_restore()
    popup.commit(op);popup.close(op)
   if module_name=='ppg_canvas':op.commit(bpy.context)
   else:op.commit()

def opened(c,new_window,flag):
 assert flag in FLAGS
 # A duplicated editor can inherit another property's screen marker.
 for other in FLAGS:
  if other!=flag and other in new_window.screen:del new_window.screen[other]
 new_window.screen[flag]=True
 keep=new_window.as_pointer();scene=new_window.scene.as_pointer()
 previous={w.as_pointer() for w in c.window_manager.windows if w.as_pointer()!=keep and w.scene.as_pointer()==scene and automatic(w)}
 if not previous:return
 def replace():
  windows=list(bpy.context.window_manager.windows)
  if not any(w.as_pointer()==keep for w in windows):return None
  for window in windows:
   ptr=window.as_pointer()
   if ptr not in previous or not automatic(window):continue
   finish_edits(window)
   with bpy.context.temp_override(window=window):bpy.ops.wm.window_close()
   for name in FLAGS.values():
    module=sys.modules.get(name)
    if module:module.ACTIVE.pop(ptr,None)
   sphere=sys.modules.get('sphere_window')
   if sphere:sphere.WINDOWS.discard(ptr);sphere.EDITOR_HANDLES.pop(ptr,None)
  return None
 bpy.app.timers.register(replace,first_interval=.05)
