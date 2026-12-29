"""Dismiss OpenXSI floating inspectors before native main-window quit handling."""
import sys
import bpy
HOOKS={}
PENDING=set()
BYPASS=set()

def api():
    import ctypes as c
    from ctypes import wintypes as w
    user=c.WinDLL('user32',use_last_error=True)
    proc=c.WINFUNCTYPE(c.c_ssize_t,w.HWND,w.UINT,w.WPARAM,w.LPARAM)
    user.GetWindow.argtypes=[w.HWND,w.UINT];user.GetWindow.restype=w.HWND
    user.GetWindowLongPtrW.argtypes=[w.HWND,c.c_int];user.GetWindowLongPtrW.restype=c.c_ssize_t
    user.SetWindowLongPtrW.argtypes=[w.HWND,c.c_int,c.c_ssize_t];user.SetWindowLongPtrW.restype=c.c_ssize_t
    user.CallWindowProcW.argtypes=[c.c_void_p,w.HWND,w.UINT,w.WPARAM,w.LPARAM];user.CallWindowProcW.restype=c.c_ssize_t
    user.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
    user.IsWindow.argtypes=[w.HWND];user.IsWindow.restype=w.BOOL
    return c,user,proc

def dismiss_inspectors():
    # Window close preserves live object edits. It does not save or discard a file.
    import inspector_windows as inspectors
    for window in list(bpy.context.window_manager.windows):
        automatic=inspectors.automatic(window)
        if automatic or any(window.screen.get(k) for k in ['openxsi_userdata_window','openxsi_texture_window','openxsi_animation_editor']):
            if automatic:inspectors.finish_edits(window)
            with bpy.context.temp_override(window=window):bpy.ops.wm.window_close()


def request_exit(context):
    # Defer until the menu operator returns; its invoking editor may be closed.
    import inspector_windows
    main=next((w for w in context.window_manager.windows if not inspector_windows.automatic(w) and w.screen.get('openxsi_left_toolbar')),None)
    if main is None:
        main=next((w for w in context.window_manager.windows if not inspector_windows.automatic(w)),context.window)
    pointer=main.as_pointer()
    def finish():
        dismiss_inspectors()
        window=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==pointer),None)
        if window:
            with bpy.context.temp_override(window=window):bpy.ops.wm.quit_blender('INVOKE_DEFAULT')
        return None
    bpy.app.timers.register(finish,first_interval=.01)


def request_close(hwnd):
    if hwnd in PENDING:return
    PENDING.add(hwnd)
    def finish():
        PENDING.discard(hwnd)
        try:dismiss_inspectors()
        finally:
            if hwnd in HOOKS:
                c,user,proc=api()
                if user.IsWindow(hwnd):
                    BYPASS.add(hwnd);user.PostMessageW(hwnd,0x0010,0,0)
        return None
    bpy.app.timers.register(finish,first_interval=.01)

def watch_editor(editor):
    if sys.platform!='win32' or bpy.app.background:return
    c,user,proc=api()
    owner=user.GetWindow(editor,4)  # GW_OWNER; supplied handle is our exact new editor.
    if not owner:return
    owner=int(owner)
    if owner in HOOKS:return
    previous=user.GetWindowLongPtrW(owner,-4)
    if not previous:return
    @proc
    def handler(hwnd,message,wparam,lparam):
        if message==0x0010:
            if int(hwnd) in BYPASS:BYPASS.discard(int(hwnd))
            else:
                try:request_close(int(hwnd));return 0
                except Exception:pass  # Keep Blender's close handling usable.
        return user.CallWindowProcW(previous,hwnd,message,wparam,lparam)
    c.set_last_error(0)
    result=user.SetWindowLongPtrW(owner,-4,c.cast(handler,c.c_void_p).value)
    if result or not c.get_last_error():HOOKS[owner]=(previous,handler)

def unregister():
    if sys.platform=='win32' and HOOKS:
        c,user,proc=api()
        for hwnd,(previous,handler) in list(HOOKS.items()):
            if user.IsWindow(hwnd):user.SetWindowLongPtrW(hwnd,-4,previous)
    HOOKS.clear();PENDING.clear();BYPASS.clear()

