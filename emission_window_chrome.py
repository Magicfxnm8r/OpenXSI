"""Own the Windows caption of the floating OpenXSI emitter only."""
import sys

ICON = None
PREVIOUS = {}
WM_GETICON = 0x007F
WM_SETICON = 0x0080


def native_api():
    from window_chrome import _api

    api, types, user, _, _ = _api()
    user.GetWindowTextW.argtypes = [types.HWND, types.LPWSTR, api.c_int]
    user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
    user.SendMessageW.argtypes = [types.HWND, types.UINT, types.WPARAM, types.LPARAM]
    user.SendMessageW.restype = api.c_ssize_t
    return api, types, user


def icon_for_process():
    global ICON
    if ICON is not None:
        return ICON
    api, types, user = native_api()
    # A slate tile with an original, light diagonal X. BGRA, bottom-up.
    edge = 16
    tile = bytearray()
    for y in range(edge):
        for x in range(edge):
            stroke = 3 <= x <= 12 and 3 <= y <= 12 and min(abs(x-y), abs(x+y-15)) <= 1
            tile.extend((245, 244, 234, 255) if stroke else (105, 79, 55, 255))
    mask = bytes(edge * 2)
    user.CreateIcon.argtypes = [types.HINSTANCE, api.c_int, api.c_int, types.BYTE, types.BYTE,
                                api.c_void_p, api.c_void_p]
    user.CreateIcon.restype = types.HICON
    ICON = user.CreateIcon(None, edge, edge, 1, 32,
                           api.create_string_buffer(mask), api.create_string_buffer(bytes(tile)))
    return ICON


def apply(window):
    if sys.platform != 'win32':
        return
    screen = window.screen
    handle = screen.get('openxsi_settings_hwnd')
    obj = screen.openxsi_emission_object
    if not handle or obj is None:
        return
    api, _, user = native_api()
    title = f'{obj.name} | Emit from Position - OpenXSI'
    current = api.create_unicode_buffer(1024)
    user.GetWindowTextW(handle, current, len(current))
    if current.value != title:
        user.SetWindowTextW(handle, title)
    icon = icon_for_process()
    if icon:
        if handle not in PREVIOUS:
            PREVIOUS[handle] = tuple(user.SendMessageW(handle, WM_GETICON, size, 0) for size in (0, 1))
        for size in (0, 1):
            if user.SendMessageW(handle, WM_GETICON, size, 0) != icon:
                user.SendMessageW(handle, WM_SETICON, size, icon)


def restore(window):
    handle = window.screen.get('openxsi_settings_hwnd')
    previous = PREVIOUS.pop(handle, None)
    if previous is not None:
        _, _, user = native_api()
        for size, icon in enumerate(previous):
            user.SendMessageW(handle, WM_SETICON, size, icon)


def prune(windows):
    live = {window.screen.get('openxsi_settings_hwnd') for window in windows}
    for handle in PREVIOUS.keys() - live:
        PREVIOUS.pop(handle)
