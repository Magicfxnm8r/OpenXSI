"""Hold the last visible Blender frame while a Windows layout is rearranged."""
import ctypes as ct
import os
import sys
from ctypes import wintypes as wt


def hold_frame(window):
    if sys.platform != 'win32':
        return None
    user, gdi = ct.windll.user32, ct.windll.gdi32

    def bind(dll, name, result, *args):
        api = getattr(dll, name)
        api.restype = result
        api.argtypes = args
        return api

    handle, integer, flag = wt.HANDLE, ct.c_int, wt.DWORD
    point = ct.POINTER(wt.POINT)
    get_foreground = bind(user, 'GetForegroundWindow', handle)
    get_pid = bind(user, 'GetWindowThreadProcessId', flag, handle, ct.POINTER(flag))
    client_rect = bind(user, 'GetClientRect', wt.BOOL, handle, ct.POINTER(wt.RECT))
    client_origin = bind(user, 'ClientToScreen', wt.BOOL, handle, point)
    get_dc = bind(user, 'GetDC', handle, handle)
    release_dc = bind(user, 'ReleaseDC', integer, handle, handle)
    memory_dc = bind(gdi, 'CreateCompatibleDC', handle, handle)
    bitmap_for = bind(gdi, 'CreateCompatibleBitmap', handle, handle, integer, integer)
    select = bind(gdi, 'SelectObject', handle, handle, handle)
    delete_dc = bind(gdi, 'DeleteDC', wt.BOOL, handle)
    delete_bitmap = bind(gdi, 'DeleteObject', wt.BOOL, handle)
    copy_pixels = bind(gdi, 'BitBlt', wt.BOOL, handle, integer, integer, integer,
                       integer, handle, integer, integer, flag)
    create = bind(user, 'CreateWindowExW', handle, flag, wt.LPCWSTR, wt.LPCWSTR,
                  flag, integer, integer, integer, integer, handle, handle, handle, ct.c_void_p)
    publish = bind(user, 'UpdateLayeredWindow', wt.BOOL, handle, handle, point,
                   ct.POINTER(wt.SIZE), handle, point, flag, ct.c_void_p, flag)
    show = bind(user, 'ShowWindow', wt.BOOL, handle, integer)
    destroy = bind(user, 'DestroyWindow', wt.BOOL, handle)

    owner = get_foreground()
    pid = flag()
    rect, origin = wt.RECT(), wt.POINT()
    if not owner or not get_pid(owner, ct.byref(pid)) or pid.value != os.getpid():
        return None
    if not client_rect(owner, ct.byref(rect)) or not client_origin(owner, ct.byref(origin)):
        return None
    width, height = rect.right, rect.bottom
    if width <= 0 or height <= 0 or abs(width-window.width)>3 or abs(height-window.height)>3:
        return None

    display = get_dc(None)
    if not display:
        return None
    memory = bitmap = previous = shield = None
    displayed = False
    try:
        memory = memory_dc(display)
        if not memory:
            return None
        bitmap = bitmap_for(display, width, height)
        if not bitmap:
            return None
        previous = select(memory, bitmap)
        if not previous or previous == ct.c_void_p(-1).value:
            previous = None
            return None
        if not copy_pixels(memory, 0, 0, width, height, display, origin.x, origin.y, 0x40CC0020):
            return None

        layered_clickthrough = 0x80000 | 0x20 | 0x08000000 | 0x80
        shield = create(layered_clickthrough, 'STATIC', None, 0x80000000,
                        origin.x, origin.y, width, height, owner, None, None, None)
        if not shield:
            return None
        size, start = wt.SIZE(width, height), wt.POINT()
        if not publish(shield, display, ct.byref(origin), ct.byref(size),
                       memory, ct.byref(start), 0, None, 0x4):
            return None
        show(shield, 4)  # SW_SHOWNOACTIVATE
        displayed = True
    finally:
        if previous:
            select(memory, previous)
        if bitmap:
            delete_bitmap(bitmap)
        if memory:
            delete_dc(memory)
        release_dc(None, display)
        if shield and not displayed:
            destroy(shield)

    def release():
        nonlocal shield
        if shield:
            destroy(shield)
            shield = None

    return release
