"""Sphere inspector transactions on Blender's shared global Undo stack."""
import bpy
from bpy.app.handlers import persistent

TARGETS={}

def track(window,obj):
    if obj is None:return
    TARGETS[window.as_pointer()]={'uid':obj.session_uid}

def preflight(context):
    if context.mode!='OBJECT':raise ValueError('Switch to Object mode before editing Sphere parameters')
    if not context.preferences.edit.use_global_undo:raise ValueError('Sphere property edits require Blender global Undo to be enabled')
    if not bpy.ops.ed.undo_push.poll():raise ValueError('Global Undo is unavailable in this context; the property is preserved')

def commit(context,label):
    preflight(context)
    bpy.ops.ed.undo_push(message=label)

def sync():
    import sphere_window as sw,sphere_parameters as sp
    live={window.as_pointer() for window in bpy.context.window_manager.windows}
    for pointer in list(TARGETS):
        if pointer not in live:TARGETS.pop(pointer,None)
    sw.SYNCING+=1
    try:
        for window in bpy.context.window_manager.windows:
            if not window.screen.get('openxsi_sphere_window'):continue
            st=window.screen.openxsi_sphere_editor;info=TARGETS.get(window.as_pointer())
            if info is None:continue
            matches=[obj for obj in window.scene.objects if obj.session_uid==info['uid']]
            obj=matches[0] if len(matches)==1 else None
            if obj is None:
                st.object_name='';continue
            st.object_name=obj.name;st.sphere_name=obj.name
            for key in sp.PARAMETERS:setattr(st,key,obj['openxsi_sphere'][key])
            st.subdivision_rule=obj.get('openxsi_subdivision_rule','CATMULL_CLARK')
            st.key_flags=(False,)*7
            for area in window.screen.areas:area.tag_redraw()
    finally:sw.SYNCING-=1

def step(context,redo=False):
    op=bpy.ops.ed.redo if redo else bpy.ops.ed.undo
    if not op.poll():return False
    result=op()
    sync()
    return result=={'FINISHED'}

@persistent
def after_history(_):
    sync()

def register():
    for handlers in [bpy.app.handlers.undo_post,bpy.app.handlers.redo_post]:
        if after_history not in handlers:handlers.append(after_history)

def unregister():
    for handlers in [bpy.app.handlers.undo_post,bpy.app.handlers.redo_post]:
        if after_history in handlers:handlers.remove(after_history)
    TARGETS.clear()
