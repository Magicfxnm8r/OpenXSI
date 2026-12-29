"""Modal owner input gate and scene-command guards for Project Manager."""
import bpy,time
KEYMAPS=[]
LOCKED=set();LAST_CHIME=0.;CHIME_COUNT=0

def is_open():
 import project_manager_window as pw
 return bool(pw.ACTIVE)

def request_close(c):
 global LAST_CHIME,CHIME_COUNT
 if not is_open():return False
 now=time.monotonic()
 if now-LAST_CHIME>.4:
  LAST_CHIME=now;CHIME_COUNT+=1
  try:
   import winsound
   winsound.MessageBeep(winsound.MB_ICONASTERISK)
  except (ImportError,RuntimeError,OSError):pass
 import project_manager_window as pw
 for op in list(pw.ACTIVE.values()):
  try:
   op.notice='Close Project Manager before opening or saving a scene.';op.area.tag_redraw()
   if op.hwnd:
    import window_chrome
    ct,wt,user,dwm,callback=window_chrome._api();user.SetForegroundWindow.argtypes=[wt.HWND];user.SetForegroundWindow(op.hwnd)
   break
  except ReferenceError:continue
 return True

class OwnerGate(bpy.types.Operator):
 bl_idname='openxsi.project_manager_owner_gate';bl_label='Project Manager Owner Gate';bl_options={'INTERNAL'}
 def invoke(self,c,e):
  self.window=c.window;self.pointer=c.window.as_pointer()
  if self.pointer in LOCKED:return {'CANCELLED'}
  LOCKED.add(self.pointer);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def cancel(self,c):LOCKED.discard(self.pointer)
 def modal(self,c,e):
  # Retire obsolete broad gates without consuming an event in any window.
  LOCKED.discard(self.pointer);return {'FINISHED','PASS_THROUGH'}

DISABLED_OWNERS={}

def release_owner(op):
 record=DISABLED_OWNERS.pop(op.pointer,None)
 if record:
  import ctypes
  user=ctypes.windll.user32;user.EnableWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
  if user.IsWindow(ctypes.c_void_p(record)):user.EnableWindow(record,True)

def install(c):
 # Native owner disabling leaves the auxiliary manager and its children usable.
 # Windows supplies disabled-owner click feedback; no cross-window modal handler.
 import ctypes,project_manager_window as pw
 user=ctypes.windll.user32;user.GetWindow.argtypes=[ctypes.c_void_p,ctypes.c_uint];user.GetWindow.restype=ctypes.c_void_p
 user.EnableWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
 for op in pw.ACTIVE.values():
  if op.hwnd and op.pointer not in DISABLED_OWNERS:
   owner=user.GetWindow(op.hwnd,4)
   if owner:
    DISABLED_OWNERS[op.pointer]=owner;user.EnableWindow(owner,False)


class SceneShortcut(bpy.types.Operator):
 bl_idname='openxsi.project_manager_scene_shortcut';bl_label='Project Manager Scene Shortcut Guard';bl_options={'INTERNAL'}
 @classmethod
 def poll(cls,c):return is_open() and not c.screen.get('openxsi_native_project_settings',False)
 def invoke(self,c,e):request_close(c);return {'FINISHED'}

class ExitShortcut(bpy.types.Operator):
 bl_idname='openxsi.project_manager_exit_shortcut';bl_label='Exit OpenXSI With Project Manager';bl_options={'INTERNAL'}
 @classmethod
 def poll(cls,c):return is_open()
 def invoke(self,c,e):__import__('quit_guard').request_exit(c);return {'FINISHED'}

def register():
 if bpy.app.background:return
 kc=bpy.context.window_manager.keyconfigs.user;km=kc.keymaps.get('Window') or kc.keymaps.new(name='Window',space_type='EMPTY')
 for key,shift in [('S',False),('S',True),('O',False),('N',False)]:
  item=km.keymap_items.new(SceneShortcut.bl_idname,key,'PRESS',ctrl=True,shift=shift,head=True);KEYMAPS.append((km,item))
 item=km.keymap_items.new(ExitShortcut.bl_idname,'Q','PRESS',ctrl=True,head=True);KEYMAPS.append((km,item))
def unregister():
 for km,item in KEYMAPS:km.keymap_items.remove(item)
 KEYMAPS.clear()
CLASSES=(OwnerGate,SceneShortcut,ExitShortcut)
