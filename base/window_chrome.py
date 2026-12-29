"""Independent Windows caption color for this Blender process only.

The native menu bar keeps the interface gray. DWM owns the separate caption;
no system theme/preferences or other applications are changed.
"""
import sys,os,time
import bpy
_API=None
_SAVED={}
_SAVED_ICONS={}
_HICONS=None
_GEOMETRY={}
_PENDING={}
_OWNER=object()
_DIRTY_AT=0.0
WM_SETICON=0x0080
WM_GETICON=0x007F
ICON_SMALL=0
ICON_BIG=1
IMAGE_ICON=1
LR_LOADFROMFILE=0x0010


def _api():
    global _API
    if _API is None:
        import ctypes as c
        from ctypes import wintypes as w
        user=c.WinDLL('user32',use_last_error=True);dwm=c.WinDLL('dwmapi')
        callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        user.EnumWindows.argtypes=[callback,w.LPARAM];user.EnumWindows.restype=w.BOOL
        user.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
        user.GetClassNameW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
        user.GetWindowRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
        user.GetForegroundWindow.restype=w.HWND;user.SetForegroundWindow.argtypes=[w.HWND];user.SetForegroundWindow.restype=w.BOOL;user.BringWindowToTop.argtypes=[w.HWND];user.SetWindowPos.argtypes=[w.HWND,w.HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT];user.SetWindowPos.restype=w.BOOL;user.ShowWindow.argtypes=[w.HWND,c.c_int];user.ShowWindow.restype=w.BOOL
        user.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,c.c_int];user.SetWindowTextW.argtypes=[w.HWND,w.LPWSTR];user.SetWindowTextW.restype=w.BOOL
        user.SendMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,c.c_void_p];user.SendMessageW.restype=c.c_void_p
        user.LoadImageW.argtypes=[c.c_void_p,w.LPCWSTR,w.UINT,c.c_int,c.c_int,w.UINT];user.LoadImageW.restype=c.c_void_p
        user.DestroyIcon.argtypes=[c.c_void_p];user.DestroyIcon.restype=w.BOOL
        user.GetSystemMetrics.argtypes=[c.c_int];user.GetSystemMetrics.restype=c.c_int
        for fn in [dwm.DwmGetWindowAttribute,dwm.DwmSetWindowAttribute]:
            fn.argtypes=[w.HWND,w.DWORD,c.c_void_p,w.DWORD];fn.restype=c.c_long
        _API=(c,w,user,dwm,callback)
    return _API

def _load_icons(user):
    global _HICONS
    if _HICONS is not None:
        return _HICONS
    ico_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'icons','openxsi_ppg.ico')
    if not os.path.isfile(ico_path):
        _HICONS=(None,None);return _HICONS
    sm_w=max(16,user.GetSystemMetrics(49) or 16)  # SM_CXSMICON
    sm_h=max(16,user.GetSystemMetrics(50) or 16)  # SM_CYSMICON
    bg_w=max(32,user.GetSystemMetrics(11) or 32)  # SM_CXICON
    bg_h=max(32,user.GetSystemMetrics(12) or 32)  # SM_CYICON
    h_small=user.LoadImageW(None,ico_path,IMAGE_ICON,sm_w,sm_h,LR_LOADFROMFILE)
    h_big=user.LoadImageW(None,ico_path,IMAGE_ICON,bg_w,bg_h,LR_LOADFROMFILE)
    _HICONS=(h_small,h_big)
    return _HICONS

def _apply_window_icon(user,hwnd,window):
    h_small,h_big=_load_icons(user)
    if not (h_small or h_big):
        return
    for kind,hicon in ((ICON_SMALL,h_small),(ICON_BIG,h_big)):
        if not hicon:
            continue
        key=(window,kind)
        if key not in _SAVED_ICONS:
            prev=user.SendMessageW(hwnd,WM_GETICON,kind,None)
            _SAVED_ICONS[key]=prev
        user.SendMessageW(hwnd,WM_SETICON,kind,hicon)

def invalidate():
    global _DIRTY_AT
    _GEOMETRY.clear();_PENDING.clear();_DIRTY_AT=time.monotonic()

def update():
    if time.monotonic()-_DIRTY_AT<.5:return .25
    c,w,user,dwm,callback=_api()
    def visit(hwnd,_):
        pid=w.DWORD();user.GetWindowThreadProcessId(hwnd,c.byref(pid))
        if pid.value!=os.getpid():return True
        name=c.create_unicode_buffer(128);user.GetClassNameW(hwnd,name,128)
        if name.value=='#32770':user.BringWindowToTop(hwnd);user.SetForegroundWindow(hwnd);return True
        if not name.value.startswith('GHOST_WindowClass'):return True
        # Apply once after initial setup or a completed window move/resize.
        rect=w.RECT();user.GetWindowRect(hwnd,c.byref(rect))
        title=c.create_unicode_buffer(1024);user.GetWindowTextW(hwnd,title,1024)
        anim_win=next((win for win in bpy.context.window_manager.windows if win.screen.get('openxsi_floating_anim_editor')),None)
        ed_mode=anim_win.screen.get('openxsi_anim_editor_mode','FCURVES') if anim_win is not None else 'FCURVES'
        ppg_titles={}
        for _w in bpy.context.window_manager.windows:
            _sc=_w.screen
            _h=_sc.get('openxsi_settings_hwnd')
            if not _h:continue
            if _sc.get('openxsi_ppg_title'):
                ppg_titles[int(_h)]=str(_sc.get('openxsi_ppg_title'))
            elif _sc.get('openxsi_camera_display_window'):
                ppg_titles[int(_h)]=str(_sc.get('openxsi_display_title','Scene_Root : Camera : Camera Display'))
            elif _sc.get('openxsi_camera_roto_window'):
                ppg_titles[int(_h)]=str(_sc.get('openxsi_roto_title','Scene_Root : Camera : Camera Rotoscopy'))
        signature=(rect.left,rect.top,rect.right,rect.bottom,title.value,ed_mode,tuple(sorted(ppg_titles.items())),user.GetForegroundWindow()==hwnd,bpy.data.filepath,tuple((w.screen.as_pointer(),w.workspace.as_pointer()) for w in bpy.context.window_manager.windows));window=int(hwnd)
        if _GEOMETRY.get(window)==signature:return True
        pending=_PENDING.get(window)
        if pending is None or pending[0]!=signature:
            _PENDING[window]=(signature,time.monotonic());return True
        if time.monotonic()-pending[1]<.35:return True
        _GEOMETRY[window]=signature;_PENDING.pop(window,None)
        # DWMWA_CAPTION_COLOR=35, DWMWA_TEXT_COLOR=36. COLORREF is BGR.
        is_anim=title.value.startswith('Animation Editor') or (title.value=='Image Editor' and anim_win is not None)
        if is_anim:
            _titles={'EXPRESSION':'Animation Editor - Expression Editor','SCRIPTED_OP':'Animation Editor - Scripted Operator Editor','FCURVES':'Animation Editor - FCurve Editor','DOPESHEET':'Animation Editor - DopeSheet'}
            desired_title=_titles.get(ed_mode,'Animation Editor - FCurve Editor')
            if title.value!=desired_title:user.SetWindowTextW(hwnd,desired_title)
            has_popup=any(r.type=='TEMPORARY' for win in bpy.context.window_manager.windows if not win.screen.get('openxsi_floating_anim_editor') for a in win.screen.areas for r in a.regions)
            user.ShowWindow(hwnd,0 if has_popup else 5)
        ppg_desired=ppg_titles.get(window)
        if ppg_desired and title.value!=ppg_desired:
            user.SetWindowTextW(hwnd,ppg_desired)
        is_ppg=bool(ppg_desired) or title.value in {'Camera Display','Viewport Rotoscopy'} or title.value.startswith('Camera Rotoscopy')
        _apply_window_icon(user,hwnd,window)
        pairs=[(35,0x00826E5B),(36,0x00FFFFFF)] if (is_anim or is_ppg) else [(35,0x00FAF5EF),(36,0x00000000)]
        for attr,value in pairs:
            key=(int(hwnd),attr)
            current=w.DWORD()
            if dwm.DwmGetWindowAttribute(hwnd,attr,c.byref(current),c.sizeof(current))!=0:current.value=0xFFFFFFFF
            _SAVED.setdefault(key,current.value)
            if current.value!=value:
                target=w.DWORD(value);dwm.DwmSetWindowAttribute(hwnd,attr,c.byref(target),c.sizeof(target))
        return True
    user.EnumWindows(callback(visit),0)
    return .25

def register():
    if sys.platform=='win32' and not bpy.app.background and not bpy.app.timers.is_registered(update):
        # Allow initial layout/theme setup to settle. Set each window once;
        # never race Blender by repainting the caption in a background thread.
        bpy.app.timers.register(update,first_interval=8,persistent=True)
        properties = bpy.types.ThemeSpaceGeneric.bl_rna.properties
        for prop in ['header','text','header_text']:
            if prop not in properties:
                continue
            bpy.msgbus.subscribe_rna(key=(bpy.types.ThemeSpaceGeneric,prop),owner=_OWNER,args=(),notify=invalidate,options={'PERSISTENT'})

def unregister():
    global _HICONS
    bpy.msgbus.clear_by_owner(_OWNER)
    if bpy.app.timers.is_registered(update):bpy.app.timers.unregister(update)
    if _API:
        c,w,user,dwm,callback=_API
        for (hwnd,attr),value in _SAVED.items():
            target=w.DWORD(value);dwm.DwmSetWindowAttribute(hwnd,attr,c.byref(target),c.sizeof(target))
        for (hwnd,kind),prev in _SAVED_ICONS.items():
            user.SendMessageW(hwnd,WM_SETICON,kind,prev)
        if _HICONS:
            for hicon in _HICONS:
                if hicon:user.DestroyIcon(hicon)
            _HICONS=None
    _SAVED.clear();_SAVED_ICONS.clear();_GEOMETRY.clear();_PENDING.clear()

