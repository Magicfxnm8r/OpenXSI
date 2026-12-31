"""Persistent Softimage-style window position and size memory for OpenXSI floating windows.

Remembers the last (x, y, width, height) of Material Manager and every floating PPG/Editor
in openxsi-window-geometry.json across closes and restarts, clamping safely onto the
current Windows virtual desktop.
"""
import ctypes as ct
from ctypes import wintypes as wt
import json
import sys
from pathlib import Path
import bpy

_CACHE = None
_TRACKED = {}   # hwnd (int) -> (key, last_rect_tuple)
_TIMER_RUNNING = False


def _store_path():
    try:
        return __import__('project_manager').registry_path().with_name('openxsi-window-geometry.json')
    except Exception:
        return Path(__file__).resolve().parent / 'profile' / 'openxsi-window-geometry.json'


def _load():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    _CACHE = {}
    p = _store_path()
    try:
        if p.is_file():
            data = json.loads(p.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                _CACHE = data
    except Exception:
        _CACHE = {}
    return _CACHE


def _save():
    data = _load()
    p = _store_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2), encoding='utf-8')
    except Exception:
        pass


def _virtual_desktop_rect():
    if sys.platform != 'win32':
        return (0, 0, 1920, 1080)
    u = ct.windll.user32
    vx = int(u.GetSystemMetrics(76))   # SM_XVIRTUALSCREEN
    vy = int(u.GetSystemMetrics(77))   # SM_YVIRTUALSCREEN
    vw = int(u.GetSystemMetrics(78))   # SM_CXVIRTUALSCREEN
    vh = int(u.GetSystemMetrics(79))   # SM_CYVIRTUALSCREEN
    if vw < 320 or vh < 240:
        return (0, 0, 1920, 1080)
    return (vx, vy, vx + vw, vy + vh)


def _get_rect(hwnd):
    if sys.platform != 'win32' or not hwnd:
        return None
    u = ct.windll.user32
    if not u.IsWindow(hwnd) or u.IsIconic(hwnd):
        return None
    rc = wt.RECT()
    if not u.GetWindowRect(hwnd, ct.byref(rc)):
        return None
    w = int(rc.right - rc.left)
    h = int(rc.bottom - rc.top)
    if w < 120 or h < 80:
        return None
    return (int(rc.left), int(rc.top), w, h)


def get_saved(key):
    raw = _load().get(str(key))
    if isinstance(raw, (list, tuple)) and len(raw) == 4:
        try:
            x, y, w, h = (int(raw[0]), int(raw[1]), int(raw[2]), int(raw[3]))
            if w >= 180 and h >= 100:
                return (x, y, w, h)
        except Exception:
            pass
    return None


def remember(key, x, y, w, h):
    if w < 180 or h < 100:
        return
    data = _load()
    cur = data.get(str(key))
    nxt = [int(x), int(y), int(w), int(h)]
    if cur != nxt:
        data[str(key)] = nxt
        _save()


def restore(key, hwnd, default_w=None, default_h=None):
    """Apply saved (x, y, w, h) for key onto hwnd, falling back to default_w/default_h."""
    if sys.platform != 'win32' or not hwnd:
        return False
    u = ct.windll.user32
    u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.UINT]
    saved = get_saved(key)
    vx0, vy0, vx1, vy1 = _virtual_desktop_rect()
    if saved is not None:
        x, y, w, h = saved
        w = max(200, min(w, vx1 - vx0 - 20))
        h = max(120, min(h, vy1 - vy0 - 20))
        # If another live tracked window with the same key already sits at (x, y), nudge slightly
        for other_hwnd, (okey, orect) in list(_TRACKED.items()):
            if other_hwnd != int(hwnd) and okey == str(key) and orect is not None and u.IsWindow(other_hwnd) and u.IsWindowVisible(other_hwnd):
                if abs(orect[0] - x) < 12 and abs(orect[1] - y) < 12:
                    x += 24
                    y += 24
                    break
        x = max(vx0, min(x, vx1 - min(w, 160)))
        y = max(vy0, min(y, vy1 - min(h, 120)))
        u.SetWindowPos(hwnd, None, x, y, w, h, 0x0004 | 0x0010)
        return True
    cur = _get_rect(hwnd)
    if cur is None:
        return False
    cx, cy, cw, ch = cur
    w = int(default_w) if default_w else cw
    h = int(default_h) if default_h else ch
    # Avoid first-time windows spawning flush under the top main menu bar (e.g. y <= 40)
    if cy < vy0 + 64:
        cy = vy0 + 72
    if cx < vx0 + 24:
        cx = vx0 + 80
    x = max(vx0, min(cx, vx1 - min(w, 160)))
    y = max(vy0, min(cy, vy1 - min(h, 120)))
    u.SetWindowPos(hwnd, None, x, y, w, h, 0x0004 | 0x0010)
    return False


def _poll_tracked():
    global _TIMER_RUNNING
    if sys.platform != 'win32' or not _TRACKED:
        _TIMER_RUNNING = False
        return None
    u = ct.windll.user32
    for hwnd in list(_TRACKED.keys()):
        if not u.IsWindow(hwnd):
            _TRACKED.pop(hwnd, None)
            continue
        # Only save when window is visible and not hidden off-screen
        if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            continue
        rc = _get_rect(hwnd)
        if rc is None:
            continue
        x, y, w, h = rc
        if x < -16000 or y < -16000:
            continue
        key, prev = _TRACKED[hwnd]
        if rc != prev:
            _TRACKED[hwnd] = (key, rc)
            remember(key, x, y, w, h)
    if not _TRACKED:
        _TIMER_RUNNING = False
        return None
    return 0.25


def track(key, hwnd):
    """Watch hwnd while open and persist its position/size whenever moved or resized."""
    global _TIMER_RUNNING
    if sys.platform != 'win32' or not hwnd:
        return
    rc = _get_rect(hwnd)
    _TRACKED[int(hwnd)] = (str(key), rc)
    if not _TIMER_RUNNING and not bpy.app.background:
        _TIMER_RUNNING = True
        bpy.app.timers.register(_poll_tracked, first_interval=0.25, persistent=True)


def apply_and_track(key, hwnd, default_w=None, default_h=None):
    """Convenience helper: restore saved geometry (or defaults) and begin tracking."""
    restore(key, hwnd, default_w=default_w, default_h=default_h)
    track(key, hwnd)
