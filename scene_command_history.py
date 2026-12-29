"""Persist the existing Gemini command list as passive, scene-local Blender data."""
import json,time
import bpy
from bpy.app.handlers import persistent
KEY='openxsi_command_history_v1'
ACTIVE=None
LIMIT_BYTES=32*1024*1024

def payload():
    import right_tabs_ui as ui,footer_controls as footer
    return {'schema':1,'entries':[list(row) for row in ui.CMD_LOG], 'draft':footer.DRAFT,'recent':list(footer.HISTORY)}

def decode(raw):
    if not isinstance(raw,str) or len(raw.encode('utf-8'))>LIMIT_BYTES:raise ValueError('Invalid command-history data size')
    data=json.loads(raw)
    if not isinstance(data,dict) or data.get('schema')!=1:raise ValueError('Unsupported command-history schema')
    rows=data.get('entries');recent=data.get('recent',[]);draft=data.get('draft','')
    if not isinstance(rows,list) or not isinstance(recent,list) or not isinstance(draft,str):raise ValueError('Invalid command-history data')
    if any(not isinstance(row,(list,tuple)) or len(row)!=2 or not all(isinstance(v,str) for v in row) for row in rows):raise ValueError('Invalid command-history entry')
    if any(not isinstance(v,str) for v in recent):raise ValueError('Invalid recent command')
    return rows,recent,draft

def status(message):
    import footer_controls as footer
    footer.STATUS=message;footer.UNTIL=time.monotonic()+9

def store(scene):
    if scene is not None:scene[KEY]=json.dumps(payload(),ensure_ascii=False,separators=(',',':'))

def restore(scene,announce=True):
    global ACTIVE
    import right_tabs_ui as ui,right_tabs_ops as ops,footer_controls as footer
    ui.CMD_LOG.clear();ops.STAGED_PY.clear();footer.HISTORY.clear()
    ui.POPUP_OPEN=False;ui.POPUP_HOVER=-1;ui.POPUP_SCROLL=0
    footer.DRAFT='';footer.CURSOR=0;footer.SELECTED=False;footer.EDITING=False
    raw=scene.get(KEY) if scene else None
    message='No saved command history in this scene.'
    if raw is not None:
        try:
            rows,recent,draft=decode(raw)
            ui.CMD_LOG.extend(tuple(row) for row in rows)
            for label,code in rows:
                if code:ops.STAGED_PY[label]=code
            footer.HISTORY.extend(recent);footer.DRAFT=draft;footer.CURSOR=len(draft)
            message='Restored '+str(len(rows))+' command-history entries. Select a command and press Enter to repeat.'
        except (ValueError,TypeError,RecursionError) as exc:message='Saved command history could not be read: '+str(exc)
    elif scene and scene.get('openxsi_softimage_source'):
        message='SCN import: no saved command log. Native construction history is separate from command recall.'
    ops.LAST_OP_PTR=None
    for wm in bpy.data.window_managers:
        if wm.operators:ops.LAST_OP_PTR=wm.operators[-1].as_pointer()
    footer.LAST_OPERATOR=ops.LAST_OP_PTR
    ACTIVE=scene
    if announce:status(message)

@persistent
def save_pre(*_):
    switch_scene();store(bpy.context.scene)

@persistent
def load_post(*_):restore(bpy.context.scene)

@persistent
def undo_post(*_):
    # Command recall is a chronological log, not Blender's Undo stack.
    global ACTIVE
    ACTIVE=bpy.context.scene

def switch_scene():
    global ACTIVE
    scene=bpy.context.scene
    try:
        if ACTIVE==scene:return
        if ACTIVE is not None and any(s==ACTIVE for s in bpy.data.scenes):store(ACTIVE)
    except ReferenceError:pass
    restore(scene)

def tick():
    switch_scene();return .5

def register():
    global ACTIVE
    if save_pre not in bpy.app.handlers.save_pre:bpy.app.handlers.save_pre.append(save_pre)
    if load_post not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(load_post)
    for handlers in (bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        if undo_post not in handlers:handlers.append(undo_post)
    ACTIVE=bpy.context.scene
    if ACTIVE and ACTIVE.get(KEY) is not None:restore(ACTIVE)
    if not bpy.app.background and not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=1,persistent=True)

def unregister():
    if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
    for handlers,fn in [(bpy.app.handlers.save_pre,save_pre),(bpy.app.handlers.load_post,load_post),(bpy.app.handlers.undo_post,undo_post),(bpy.app.handlers.redo_post,undo_post)]:
        if fn in handlers:handlers.remove(fn)
