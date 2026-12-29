"""Pure wire display, independent of front-facing polygon picking."""
import bpy
from bpy.app.handlers import persistent

def configure(space,kind=None):
    if kind:space.shading.type=kind
    if space.shading.type=='WIREFRAME':
        space.shading.show_xray_wireframe=True
        space.shading.xray_alpha_wireframe=0.
        space.overlay.show_faces=False
    else:space.overlay.show_faces=True

def repair():
    import layout_state
    for window in bpy.context.window_manager.windows:
        if not window.screen.get('openxsi_left_toolbar'):continue
        for area in layout_state.views(window.screen):
            if area.spaces.active.shading.type=='WIREFRAME':configure(area.spaces.active);area.tag_redraw()
    return None

@persistent
def loaded(*_):
    if not bpy.app.timers.is_registered(repair):bpy.app.timers.register(repair,first_interval=.2)

def register():bpy.app.handlers.load_post.append(loaded)
def unregister():
    if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
    if bpy.app.timers.is_registered(repair):bpy.app.timers.unregister(repair)
