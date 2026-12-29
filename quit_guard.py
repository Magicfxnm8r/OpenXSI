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

def is_inspector(window):
    import inspector_windows
    from creation_properties_window import FLAG

    if not window or not window.screen or window.screen.get('openxsi_left_toolbar'):
        return False
    return inspector_windows.automatic(window) or any(
        window.screen.get(key) for key in (
            FLAG, 'openxsi_follow_settings', 'openxsi_project_manager_window',
            'openxsi_userdata_window', 'openxsi_texture_window',
            'openxsi_animation_editor', 'openxsi_floating_anim_editor',
            'openxsi_render_preview_window', 'openxsi_material_manager',
            'openxsi_ppg_title', 'openxsi_text_window',
            'openxsi_native_project_settings',
        )
    )


def dismiss_inspectors():
    # Commit pending valid inspector input before the scene's save decision.
    import inspector_windows
    from basic_emission import EMISSION_WINDOW
    from emission_canvas import finish_window

    context = bpy.context
    # Close child PPGs before Material Manager so owned dialogs tear down cleanly.
    targets = sorted(
        [w for w in list(context.window_manager.windows) if is_inspector(w)],
        key=lambda w: 1 if (w.screen and w.screen.get('openxsi_material_manager')) else 0,
    )
    for window in targets:
        if len(context.window_manager.windows) <= 1:
            break
        if window.screen.get('openxsi_project_manager_window'):
            import project_manager_window
            operator = project_manager_window.ACTIVE.get(window.as_pointer())
            if operator:
                project_manager_window.shutdown(operator)
        if window.screen.get('openxsi_material_manager'):
            try:
                import material_manager
                material_manager.STATES.pop(window.as_pointer(), None)
                material_manager.PENDING.discard(window.as_pointer())
                material_manager.PREVIEW_QUEUE.clear()
            except Exception:
                pass
        if window.screen.get(EMISSION_WINDOW):
            finish_window(context, window)
        elif inspector_windows.automatic(window):
            inspector_windows.finish_edits(window)
        try:
            with context.temp_override(window=window, area=None, region=None):
                bpy.ops.wm.window_close()
        except Exception:
            pass
    if sys.platform == 'win32' and len(HOOKS) == 1:
        focus_owner(next(iter(HOOKS)))


def request_exit(context):
    # Defer until the menu operator returns; its invoking editor may be closed.
    import inspector_windows
    main=next((w for w in context.window_manager.windows if not inspector_windows.automatic(w) and w.screen.get('openxsi_left_toolbar')),None)
    if main is None:
        main=next((w for w in context.window_manager.windows if not is_inspector(w)),context.window)
    pointer=main.as_pointer()
    def prompt():
        window=next((w for w in bpy.context.window_manager.windows if w.as_pointer()==pointer),None)
        if window:
            if sys.platform=='win32' and len(HOOKS)==1:
                focus_owner(next(iter(HOOKS)))
            with bpy.context.temp_override(window=window,area=None,region=None):
                bpy.ops.wm.quit_blender('INVOKE_DEFAULT')
        return None

    def finish():
        dismiss_inspectors()
        bpy.app.timers.register(prompt,first_interval=.12)
        return None
    bpy.app.timers.register(finish,first_interval=.01)


def focus_owner(hwnd):
    from ctypes import wintypes
    _,user,_=api()
    user.SetForegroundWindow.argtypes=[wintypes.HWND]
    if user.IsWindow(hwnd):
        user.SetForegroundWindow(hwnd)


def request_close(hwnd):
    if hwnd in PENDING:return
    PENDING.add(hwnd)

    def close_owner():
        PENDING.discard(hwnd)
        if hwnd in HOOKS:
            _,user,_=api()
            if user.IsWindow(hwnd):
                focus_owner(hwnd)
                BYPASS.add(hwnd)
                user.PostMessageW(hwnd,0x0010,0,0)
        return None

    def finish():
        try:
            dismiss_inspectors()
        finally:
            bpy.app.timers.register(close_owner,first_interval=.12)
        return None
    bpy.app.timers.register(finish,first_interval=.01)


def watch_editor(editor):
    if sys.platform!='win32' or bpy.app.background or not editor:return
    c,user,proc=api()
    # Walk up GW_OWNER chain to the root main window (e.g. PPG -> Material Manager -> Main Window).
    owner=user.GetWindow(editor,4)
    for _ in range(8):
        if not owner:break
        nxt=user.GetWindow(owner,4)
        if not nxt or int(nxt)==int(owner):break
        owner=nxt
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



