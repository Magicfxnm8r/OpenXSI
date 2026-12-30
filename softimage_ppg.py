"""Authentic Softimage 2015 SP2 PPG GPU-canvas toolkit (matches real Softimage captures)."""
import colorsys
import math
import blf
import bpy

COLORS = dict(
    bg=(173 / 255, 170 / 255, 167 / 255, 1.0),
    ink=(0.04, 0.04, 0.04, 1.0),
    muted=(0.24, 0.24, 0.24, 1.0),
    disabled=(0.45, 0.44, 0.43, 1.0),
    line=(86 / 255, 86 / 255, 86 / 255, 1.0),
    group_border=(116 / 255, 114 / 255, 112 / 255, 1.0),
    group_hi=(204 / 255, 202 / 255, 199 / 255, 1.0),
    border_dark=(48 / 255, 48 / 255, 48 / 255, 1.0),
    bevel_hi=(224 / 255, 222 / 255, 219 / 255, 1.0),
    bevel_lo=(108 / 255, 106 / 255, 104 / 255, 1.0),
    entry=(201 / 255, 201 / 255, 201 / 255, 1.0),
    entry_dark=(44 / 255, 43 / 255, 42 / 255, 1.0),
    entry_dark_dis=(132 / 255, 130 / 255, 128 / 255, 1.0),
    entry_dark_ink=(0.94, 0.94, 0.94, 1.0),
    entry_dis_ink=(0.28, 0.28, 0.27, 1.0),
    btn=(168 / 255, 166 / 255, 163 / 255, 1.0),
    btn_hover=(186 / 255, 184 / 255, 181 / 255, 1.0),
    btn_active=(224 / 255, 222 / 255, 219 / 255, 1.0),
    slider_track=(138 / 255, 138 / 255, 138 / 255, 1.0),
    slider_track_dis=(158 / 255, 155 / 255, 152 / 255, 1.0),
    slider_fill=(204 / 255, 202 / 255, 200 / 255, 1.0),
    slider_fill_dis=(172 / 255, 169 / 255, 166 / 255, 1.0),
    tab_active=(196 / 255, 194 / 255, 191 / 255, 1.0),
    tab_idle=(162 / 255, 159 / 255, 156 / 255, 1.0),
    toolbar=(166 / 255, 163 / 255, 160 / 255, 1.0),
    header_ink=(1.0, 1.0, 1.0, 1.0),
    check_bg=(184 / 255, 182 / 255, 179 / 255, 1.0),
    check_on=(26 / 255, 26 / 255, 26 / 255, 1.0),
    anim_dot=(0.59, 0.73, 0.53, 1.0),
    rule=(0.45, 0.45, 0.45, 1.0),
    dotted=(0.42, 0.42, 0.42, 1.0),
    preview_bg=(0.48, 0.48, 0.48, 1.0),
)

_PREVIEW_SHADER = None
_BTN_HOVER = {}    # win_ptr -> key
_BTN_PRESSED = {}  # win_ptr -> key
_COLOR_MODES = {}
_COLOR_HUE_CACHE = {}
COLOR_MODELS = ('RGB', 'HLS', 'HSV')
DEFAULT_COLOR_MODEL = 'RGB'


def set_default_color_mode(mode):
    global DEFAULT_COLOR_MODEL
    if mode in COLOR_MODELS:
        DEFAULT_COLOR_MODEL = mode


def color_mode(key_prefix):
    return _COLOR_MODES.get(key_prefix, DEFAULT_COLOR_MODEL)


def cycle_color_mode(key_prefix):
    cur = _COLOR_MODES.get(key_prefix, DEFAULT_COLOR_MODEL)
    nxt = COLOR_MODELS[(COLOR_MODELS.index(cur) + 1) % len(COLOR_MODELS)]
    _COLOR_MODES[key_prefix] = nxt
    return nxt


def rgb_to_model(rgb, mode='RGB', cache_key=None):
    """Convert linear RGB (0..1) to (values, labels, ranges) for RGB, HLS, or HSV."""
    r = float(rgb[0])
    g = float(rgb[1])
    b = float(rgb[2])
    if mode == 'HLS':
        rc, gc, bc = max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b))
        h, l, s = colorsys.rgb_to_hls(rc, gc, bc)
        cached = _COLOR_HUE_CACHE.get(cache_key) if cache_key else None
        if s > 1e-6 and 1e-6 < l < 1.0 - 1e-6:
            if cache_key:
                _COLOR_HUE_CACHE[cache_key] = (h, s)
        elif cached is not None:
            h = cached[0]
            if l <= 1e-6 or l >= 1.0 - 1e-6:
                s = cached[1]
        return (h * 360.0, l, s), ('H', 'L', 'S'), ((0.0, 360.0), (0.0, 1.0), (0.0, 1.0))
    if mode == 'HSV':
        rc, gc, bc = max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b))
        h, s, v = colorsys.rgb_to_hsv(rc, gc, bc)
        cached = _COLOR_HUE_CACHE.get(cache_key) if cache_key else None
        if s > 1e-6 and v > 1e-6:
            if cache_key:
                _COLOR_HUE_CACHE[cache_key] = (h, s)
        elif cached is not None:
            h = cached[0]
            if v <= 1e-6:
                s = cached[1]
        return (h * 360.0, s, v), ('H', 'S', 'V'), ((0.0, 360.0), (0.0, 1.0), (0.0, 1.0))
    return (r, g, b), ('R', 'G', 'B'), ((0.0, 1.0), (0.0, 1.0), (0.0, 1.0))


def model_to_rgb(vals, mode='RGB', cache_key=None):
    """Convert (c0, c1, c2) in RGB, HLS (H 0..360, L 0..1, S 0..1), or HSV to (r, g, b)."""
    c0, c1, c2 = float(vals[0]), float(vals[1]), float(vals[2])
    if mode == 'HLS':
        h = (c0 % 360.0) / 360.0
        l = max(0.0, min(1.0, c1))
        s = max(0.0, min(1.0, c2))
        if cache_key:
            _COLOR_HUE_CACHE[cache_key] = (h, s)
        return colorsys.hls_to_rgb(h, l, s)
    if mode == 'HSV':
        h = (c0 % 360.0) / 360.0
        s = max(0.0, min(1.0, c1))
        v = max(0.0, min(1.0, c2))
        if cache_key:
            _COLOR_HUE_CACHE[cache_key] = (h, s)
        return colorsys.hsv_to_rgb(h, s, v)
    return (c0, c1, c2)


def apply_color_channel(rgb, key_prefix, ch_idx, new_val):
    """Update channel ch_idx (0, 1, or 2) in the widget's active RGB/HLS/HSV mode and return (r, g, b)."""
    mode = color_mode(key_prefix)
    vals, _lbls, ranges = rgb_to_model(rgb, mode, cache_key=key_prefix)
    cur = list(vals)
    lo, hi = ranges[ch_idx]
    cur[ch_idx] = max(lo, min(hi, float(new_val))) if mode != 'RGB' else float(new_val)
    return model_to_rgb(cur, mode, cache_key=key_prefix)


def gradient_color(vals, mode, ch_idx, frac):
    """Sample RGBA color along channel ch_idx gradient at normalized frac (0..1)."""
    f = max(0.0, min(1.0, float(frac)))
    if mode == 'HLS':
        h_norm = (vals[0] % 360.0) / 360.0
        l_val = max(0.0, min(1.0, vals[1]))
        s_val = max(0.0, min(1.0, vals[2]))
        if ch_idx == 0:
            r, g, b = colorsys.hls_to_rgb(f, 0.5, 1.0)
        elif ch_idx == 1:
            r, g, b = colorsys.hls_to_rgb(h_norm, f, s_val)
        else:
            r, g, b = colorsys.hls_to_rgb(h_norm, max(0.08, min(0.92, l_val)), f)
        return (r, g, b, 1.0)
    if mode == 'HSV':
        h_norm = (vals[0] % 360.0) / 360.0
        s_val = max(0.0, min(1.0, vals[1]))
        v_val = max(0.0, min(1.0, vals[2]))
        if ch_idx == 0:
            r, g, b = colorsys.hsv_to_rgb(f, 1.0, 1.0)
        elif ch_idx == 1:
            r, g, b = colorsys.hsv_to_rgb(h_norm, f, max(0.15, v_val))
        else:
            r, g, b = colorsys.hsv_to_rgb(h_norm, s_val, f)
        return (r, g, b, 1.0)
    c = [max(0.0, min(1.0, float(vals[0]))), max(0.0, min(1.0, float(vals[1]))), max(0.0, min(1.0, float(vals[2])))]
    c[ch_idx] = f
    return (c[0], c[1], c[2], 1.0)


def update_pointer_state(win_ptr, area, painter, event, same_window=True):
    """Track 3-state button hover/press for any Softimage PPG window."""
    if not same_window or event.type == 'WINDOW_DEACTIVATE':
        changed = (_BTN_HOVER.pop(win_ptr, None) is not None) or (_BTN_PRESSED.pop(win_ptr, None) is not None)
        if changed and area:
            area.tag_redraw()
        return
    reg = getattr(painter, 'region', None) if painter else None
    if reg is None:
        return
    mx = event.mouse_x - reg.x
    my = event.mouse_y - reg.y
    inside = (0 <= mx <= reg.width and 0 <= my <= reg.height)
    if event.type == 'MOUSEMOVE':
        hit = painter.hit_test(mx, my) if inside else None
        new_h = hit[1] if (hit and hit[0] == 'BTN') else None
        if _BTN_HOVER.get(win_ptr) != new_h:
            if new_h is None:
                _BTN_HOVER.pop(win_ptr, None)
            else:
                _BTN_HOVER[win_ptr] = new_h
            if area:
                area.tag_redraw()
    elif event.type == 'LEFTMOUSE' and event.value == 'PRESS':
        hit = painter.hit_test(mx, my) if inside else None
        if hit and hit[0] == 'HELP':
            try:
                __import__('openxsi_docs').open_help(hit[1] or '', context=bpy.context)
            except Exception:
                pass
            return
        if hit and hit[0] == 'COLOR_MODE':
            cycle_color_mode(hit[1])
            if area:
                area.tag_redraw()
            return
        new_p = hit[1] if (hit and hit[0] == 'BTN') else None
        if new_p is not None and _BTN_PRESSED.get(win_ptr) != new_p:
            _BTN_PRESSED[win_ptr] = new_p
            if area:
                area.tag_redraw()
    elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
        if _BTN_PRESSED.pop(win_ptr, None) is not None and area:
            area.tag_redraw()


def clear_pointer_state(win_ptr):
    _BTN_HOVER.pop(win_ptr, None)
    _BTN_PRESSED.pop(win_ptr, None)


def _preview_shader():
    global _PREVIEW_SHADER
    if _PREVIEW_SHADER is None:
        import gpu
        interface = gpu.types.GPUStageInterfaceInfo('openxsi_ppg_preview_if')
        interface.smooth('VEC2', 'uv')
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', 'mvp')
        info.push_constant('BOOL', 'encode_srgb')
        info.sampler(0, 'FLOAT_2D', 'img_tex')
        info.vertex_in(0, 'VEC2', 'pos')
        info.vertex_in(1, 'VEC2', 'texCoord')
        info.vertex_out(interface)
        info.fragment_out(0, 'VEC4', 'fragColor')
        info.vertex_source('void main(){uv=texCoord;gl_Position=mvp*vec4(pos,0.0,1.0);}')
        info.fragment_source('''
            void main(){
                vec4 c = texture(img_tex, uv);
                vec3 rgb = c.rgb;
                if (encode_srgb) {
                    rgb = mix(12.92 * rgb, 1.055 * pow(max(rgb, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055,
                              greaterThan(rgb, vec3(0.0031308)));
                }
                fragColor = vec4(rgb, 1.0);
            }''')
        _PREVIEW_SHADER = gpu.shader.create_from_info(info)
    return _PREVIEW_SHADER


def _nudge_window_size(hwnd):
    """Jiggle current HWND size by +1/-1 px to force Blender area layout refresh without clobbering user size."""
    import window_chrome
    api, types, user, _, _ = window_chrome._api()
    user.SetWindowPos.argtypes = [
        types.HWND, types.HWND, api.c_int, api.c_int, api.c_int, api.c_int, types.UINT
    ]
    user.GetWindowRect.argtypes = [types.HWND, api.POINTER(types.RECT)]
    rc = types.RECT()
    if not user.GetWindowRect(hwnd, api.byref(rc)):
        return
    cw = rc.right - rc.left
    ch = rc.bottom - rc.top
    if cw < 120 or ch < 80:
        return
    user.SetWindowPos(hwnd, None, rc.left, rc.top, cw + 1, ch + 1, 0x0004 | 0x0010 | 0x0020)
    user.SetWindowPos(hwnd, None, rc.left, rc.top, cw, ch, 0x0004 | 0x0010 | 0x0020)
    window_chrome.invalidate()


def _apply_window_size(hwnd, width, height, scale):
    import window_chrome
    api, types, user, _, _ = window_chrome._api()
    user.SetWindowPos.argtypes = [
        types.HWND, types.HWND, api.c_int, api.c_int, api.c_int, api.c_int, types.UINT
    ]
    user.GetWindowRect.argtypes = [types.HWND, api.POINTER(types.RECT)]
    rc = types.RECT()
    user.GetWindowRect(hwnd, api.byref(rc))
    outer_w = round((width + 16) * scale)
    outer_h = round((height + 39) * scale)
    user.SetWindowPos(hwnd, None, rc.left, rc.top, outer_w, outer_h, 0x0004 | 0x0010 | 0x0020)
    window_chrome.invalidate()


_TOOL_HDR_GUARDED = False


def _ensure_tool_header_guard():
    global _TOOL_HDR_GUARDED
    if _TOOL_HDR_GUARDED:
        return
    try:
        from bl_ui.space_view3d import VIEW3D_HT_tool_header
        orig = VIEW3D_HT_tool_header.draw

        def _guarded(self, context):
            if context.screen and (
                context.screen.get('openxsi_camera_display_window')
                or context.screen.get('openxsi_camera_roto_window')
                or context.screen.get('openxsi_ppg_title')
            ):
                return
            orig(self, context)

        VIEW3D_HT_tool_header.draw = _guarded
        _TOOL_HDR_GUARDED = True
    except Exception:
        pass


def _raise_window(hwnd):
    if not hwnd:
        return
    try:
        import window_chrome
        api, types, user, _, _ = window_chrome._api()
        user.ShowWindow.argtypes = [types.HWND, api.c_int]
        user.BringWindowToTop.argtypes = [types.HWND]
        user.SetForegroundWindow.argtypes = [types.HWND]
        user.ShowWindow(hwnd, 9)  # SW_RESTORE
        user.BringWindowToTop(hwnd)
        user.SetForegroundWindow(hwnd)
    except Exception:
        pass


def open_ppg_window(context, flag, title, width, height):
    """Open or reuse a floating VIEW_3D window styled as an authentic Softimage 2015 PPG."""
    _ensure_tool_header_guard()
    from sphere_window import native_windows
    import window_chrome
    import quit_guard

    title_key = 'openxsi_display_title' if flag == 'openxsi_camera_display_window' else ('openxsi_roto_title' if flag == 'openxsi_camera_roto_window' else 'openxsi_ppg_title')
    scale = float(context.preferences.system.ui_scale or 1.0)
    geo_key = f'PPG:{flag}'
    default_outer_w = round((width + 16) * scale)
    default_outer_h = round((height + 39) * scale)
    for win in context.window_manager.windows:
        if win.screen and win.screen.get(flag):
            win.screen[title_key] = title
            win.screen['openxsi_ppg_title'] = title
            hwnd = win.screen.get('openxsi_settings_hwnd')
            if hwnd:
                try:
                    api, types, user, _, _ = window_chrome._api()
                    user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
                    user.SetWindowTextW(hwnd, title)
                    cur_scr = context.screen or (context.window.screen if context.window else None)
                    owner_hwnd = cur_scr.get('openxsi_material_manager_handle', 0) if cur_scr else 0
                    if owner_hwnd and int(owner_hwnd) != int(hwnd):
                        user.SetWindowLongPtrW.argtypes = [types.HWND, api.c_int, api.c_ssize_t]
                        user.SetWindowLongPtrW.restype = api.c_ssize_t
                        user.SetWindowLongPtrW(hwnd, -8, int(owner_hwnd))
                    import window_geometry as wg
                    if wg.get_saved(geo_key) is None:
                        _apply_window_size(hwnd, width, height, scale)
                    wg.track(geo_key, hwnd)
                    _raise_window(hwnd)
                except Exception:
                    pass
            if win.screen.areas:
                win.screen.areas[0].tag_redraw()
            return win, win.screen

    existing = {w.as_pointer() for w in context.window_manager.windows}
    handles = native_windows()
    src_win = context.window
    src_screen = context.screen or (src_win.screen if src_win else None)
    source = max(
        (a for a in (src_screen.areas if src_screen else ()) if a.type == 'VIEW_3D'),
        key=lambda a: a.width * a.height,
        default=context.area,
    )
    if source is None:
        for w_cand in context.window_manager.windows:
            if w_cand.screen:
                cand = max((a for a in w_cand.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height, default=None)
                if cand is not None:
                    src_win, src_screen, source = w_cand, w_cand.screen, cand
                    break
    if source is None:
        return None, None
    reg = next((r for r in source.regions if r.type == 'WINDOW'), None)
    if reg is None:
        return None, None
    ov = {'area': source, 'region': reg}
    if src_win is not None:
        ov['window'] = src_win
    if src_screen is not None:
        ov['screen'] = src_screen
    with context.temp_override(**ov):
        res = bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    windows = [w for w in context.window_manager.windows if w.as_pointer() not in existing]
    if res != {'FINISHED'} or len(windows) != 1:
        return None, None
    win = windows[0]
    screen = win.screen
    screen[flag] = True
    screen[title_key] = title
    screen['openxsi_ppg_title'] = title
    for key in (
        'openxsi_left_toolbar',
        'openxsi_right_panel',
        'openxsi_layout_building',
        'openxsi_dedicated_properties',
    ):
        screen.pop(key, None)

    area = screen.areas[0]
    area.type = 'VIEW_3D'
    sp = area.spaces.active
    sp.show_region_header = False
    sp.show_region_tool_header = False
    sp.show_region_toolbar = False
    sp.show_region_ui = False
    sp.show_region_hud = False
    sp.show_gizmo = False
    sp.show_gizmo_navigate = False
    sp.show_gizmo_tool = False
    sp.overlay.show_overlays = False
    sp.overlay.show_text = False
    sp.shading.type = 'SOLID'
    area.tag_redraw()

    win_ptr = win.as_pointer()

    def _collapse_tool_header():
        try:
            w_live = next((x for x in bpy.context.window_manager.windows if x.as_pointer() == win_ptr), None)
            if w_live is None or not w_live.screen or not w_live.screen.areas:
                return None
            a_live = w_live.screen.areas[0]
            sp_live = a_live.spaces.active if a_live.type == 'VIEW_3D' else None
            if sp_live is not None:
                sp_live.show_region_tool_header = True
                sp_live.show_region_tool_header = False
                if hwnd is not None and (a_live.width != w_live.width or a_live.height != w_live.height):
                    _nudge_window_size(hwnd)
                a_live.tag_redraw()
        except ReferenceError:
            pass
        return None

    bpy.app.timers.register(_collapse_tool_header, first_interval=0.05)

    new_handles = native_windows() - handles
    hwnd = next(iter(new_handles)) if len(new_handles) == 1 else None
    if hwnd is not None:
        api, types, user, _, _ = window_chrome._api()
        user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
        user.SetWindowTextW(hwnd, title)
        owner_hwnd = src_screen.get('openxsi_material_manager_handle', 0) if src_screen else 0
        if owner_hwnd and owner_hwnd in handles:
            try:
                user.SetWindowLongPtrW.argtypes = [types.HWND, api.c_int, api.c_ssize_t]
                user.SetWindowLongPtrW.restype = api.c_ssize_t
                user.SetWindowLongPtrW(hwnd, -8, int(owner_hwnd))
            except Exception:
                pass
        try:
            import window_geometry as wg
            wg.apply_and_track(geo_key, hwnd, default_w=default_outer_w, default_h=default_outer_h)
            window_chrome.invalidate()
        except Exception:
            _apply_window_size(hwnd, width, height, scale)
        _raise_window(hwnd)
        quit_guard.watch_editor(hwnd)
        screen['openxsi_settings_hwnd'] = hwnd

        def _relock():
            try:
                w_live = next((x for x in bpy.context.window_manager.windows if x.as_pointer() == win_ptr), None)
                if w_live is None or not w_live.screen or not w_live.screen.areas:
                    return None
                a_live = w_live.screen.areas[0]
                user.SetWindowTextW(hwnd, title)
                if a_live.width != w_live.width or a_live.height != w_live.height:
                    _nudge_window_size(hwnd)
                _raise_window(hwnd)
                window_chrome.invalidate()
                a_live.tag_redraw()
            except Exception:
                pass
            return None

        bpy.app.timers.register(_relock, first_interval=0.18)
    return win, screen


def _capsule_points(l, t, r, b, rad):
    rad = min(rad, (r - l) * 0.5, (b - t) * 0.5)
    pts = []
    for cx, cy, start in ((r - rad, t + rad, -90), (r - rad, b - rad, 0), (l + rad, b - rad, 90), (l + rad, t + rad, 180)):
        for angle in range(start, start + 91, 15):
            a = math.radians(angle)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


class Painter:
    """Immediate-mode Softimage 2015 SP2 PPG painter with automatic hit-rect recording."""

    def __init__(self, region, scale=1.0):
        import xsi_layout as ui
        self.region = region
        win = getattr(bpy.context, 'window', None)
        self._win_ptr = win.as_pointer() if win else 0
        self.w = min(region.width, win.width) if (win and win.width > 0) else region.width
        self.h = min(region.height, win.height) if (win and win.height > 0) else region.height
        self.s = max(0.75, float(scale))
        self.rect_fn, self.rounded_fn, self.poly_fn = ui.gpu_shapes()
        self.font = ui.FONT
        self.font_bold = ui.FONT_BOLD
        self.hits = []  # (kind, key, x0, y0, x1, y1, meta) in top-down logical px

    def _y(self, y_top, hh=0):
        return self.h - (y_top + hh) * self.s

    def box(self, x, y, w, h, color):
        self.rect_fn(x * self.s, self._y(y, h), (x + w) * self.s, self._y(y), color)

    def poly(self, pts_top, color):
        self.poly_fn([(px * self.s, self.h - py * self.s) for px, py in pts_top], color)

    def capsule(self, x, y, w, h, fill, border=None, rad=None):
        rr = (h * 0.5) if rad is None else rad
        self.poly(_capsule_points(x, y, x + w, y + h, rr), border or COLORS['border_dark'])
        self.poly(_capsule_points(x + 1, y + 1, x + w - 1, y + h - 1, max(1.0, rr - 1.0)), fill)

    def border_round(self, x, y, w, h, fill, radius=3, border=None):
        s = self.s
        self.rounded_fn(x * s, self._y(y, h), (x + w) * s, self._y(y), radius * s, border or COLORS['line'])
        self.rounded_fn((x + 1) * s, self._y(y + 1, h - 2), (x + w - 1) * s, self._y(y + 1), max(1, radius - 1) * s, fill)

    def stroke(self, pts, width=1.6, color=None):
        col = color or COLORS['ink']
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx_l, dy_l = bx - ax, by - ay
            length = math.hypot(dx_l, dy_l)
            if length < 1e-4:
                continue
            nx = -dy_l * width * 0.5 / length
            ny = dx_l * width * 0.5 / length
            self.poly([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)], col)

    def text(self, x, y, label, size=10.5, color=None, bold=False):
        font = self.font_bold if bold else self.font
        blf.size(font, size * self.s)
        blf.color(font, *(color or COLORS['ink']))
        blf.position(font, x * self.s, self._y(y, size), 0)
        blf.draw(font, str(label))

    def _text_w(self, label, size=10.5, bold=False):
        font = self.font_bold if bold else self.font
        blf.size(font, size * self.s)
        return blf.dimensions(font, str(label))[0] / self.s

    def dots(self, x0, x1, y_mid):
        for dx in range(int(x0), int(x1) - 1, 3):
            self.box(dx, y_mid, 1, 1, COLORS['dotted'])

    def background(self, section_title=None, help_topic=None):
        lw = self.w / self.s
        lh = self.h / self.s
        self.box(0, 0, lw, lh, COLORS['bg'])
        # Softimage 2015 PPG toolbar strip with vector icons reconstructed in base/ppg_icons.py.
        self.box(0, 0, lw, 24, COLORS['toolbar'])
        self.box(0, 23, lw, 1, COLORS['rule'])
        try:
            import ppg_icons
            shift = max(0.0, lw - 326.0)
            def _rect_shifted(x, y, w, h, color):
                sx = x + shift if x >= 180 else x
                self.box(sx, y, w, h, color)
            def _border_shifted(x, y, w, h, fill):
                sx = x + shift if x >= 180 else x
                self.border_round(sx, y, w, h, fill, radius=2, border=COLORS['line'])
            def _poly_shifted(pts, color):
                out = []
                for px, py in pts:
                    lx = px / self.s
                    out.append(((lx + shift) * self.s if lx >= 180 else px, py))
                self.poly_fn(out, color)
            ppg_icons.draw(_rect_shifted, _poly_shifted, self.s, self.h, _border_shifted, {'background': COLORS['toolbar']})
        except Exception:
            pass
        topic = help_topic if help_topic is not None else (section_title or '')
        self.hits.append(('HELP', topic, lw - 24, 2, lw - 2, 22, None))
        if section_title:
            # Top collapsible property header row (matches Softimage "▼ Camera Display   [?]").
            self.box(0, 24, lw, 1, COLORS['bevel_hi'])
            self.poly([(8, 32), (14, 32), (11, 37)], COLORS['ink'])
            self.text(18, 28, section_title, size=11, bold=True)
            self.border_round(lw - 20, 27, 14, 14, COLORS['btn'], radius=2, border=COLORS['line'])
            self.text(lw - 16, 28, '?', size=10, color=COLORS['muted'], bold=True)
            self.hits.append(('HELP', topic, lw - 20, 27, lw - 6, 41, None))
        return lw, lh

    def tabs(self, y, names, active_key):
        lw = self.w / self.s
        x = 6
        row_y = y
        row_h = 18
        for key, label in names:
            tw = max(46, self._text_w(label, size=10.5, bold=True) + 14)
            if x + tw > lw - 6 and x > 6:
                x = 6
                row_y += row_h
            is_act = (key == active_key)
            if is_act:
                self.box(x, row_y, tw, row_h, COLORS['tab_active'])
                self.box(x, row_y, tw, 1, COLORS['bevel_hi'])
                self.box(x, row_y, 1, row_h, COLORS['rule'])
                self.box(x + tw - 1, row_y, 1, row_h, COLORS['rule'])
            else:
                self.box(x, row_y + 2, tw, row_h - 2, COLORS['tab_idle'])
            self.text(x + 7, row_y + 3, label, size=10.5, bold=is_act, color=COLORS['ink'] if is_act else COLORS['ink'])
            self.hits.append(('TAB', key, x, row_y, x + tw, row_y + row_h, None))
            x += tw + 2
        self.box(4, row_y + row_h, lw - 8, 1, COLORS['rule'])
        return row_y + row_h + 6

    def group(self, x, y, w, h, title):
        """Softimage 2015 rounded-line group box with bold title breaking the top border."""
        b = COLORS['group_border']
        top = y + 6
        # Top, left, right, bottom 1px hairline border + subtle inner highlight
        self.box(x, top, w, 1, b)
        self.box(x, top, 1, h - 6, b)
        self.box(x + w - 1, top, 1, h - 6, b)
        self.box(x, y + h - 1, w, 1, b)
        self.box(x + 1, top + 1, w - 2, 1, COLORS['group_hi'])
        tw = self._text_w(title, size=10.5, bold=True)
        self.box(x + 7, y, tw + 6, 13, COLORS['bg'])
        self.text(x + 10, y, title, size=10.5, bold=True)

    def checkbox_right(self, x, y, w, key, label, checked, enabled=True, dot_leader=True):
        """Softimage 2015 signature row: Label .............. [✓] right-aligned."""
        col = COLORS['ink'] if enabled else COLORS['disabled']
        self.text(x, y + 2, label, size=10.5, color=col)
        cbx = x + w - 14
        if dot_leader:
            lx_end = x + self._text_w(label, size=10.5) + 4
            if lx_end < cbx - 4:
                self.dots(lx_end, cbx - 3, y + 10)
        bg = COLORS['check_bg'] if enabled else COLORS['bg']
        bdr = COLORS['line'] if enabled else COLORS['group_border']
        self.border_round(cbx, y + 1, 13, 13, bg, radius=2, border=bdr)
        if checked:
            ck_col = COLORS['check_on'] if enabled else COLORS['disabled']
            self.stroke([(cbx + 2.5, y + 7.5), (cbx + 5.2, y + 10.6), (cbx + 10.4, y + 4.2)], width=1.8, color=ck_col)
        if enabled:
            self.hits.append(('CHECK', key, x, y, x + w, y + 16, None))

    def checkbox(self, x, y, key, label, checked, enabled=True):
        col = COLORS['ink'] if enabled else COLORS['disabled']
        self.border_round(x, y + 1, 13, 13, COLORS['check_bg'] if enabled else COLORS['bg'], radius=2, border=COLORS['line'])
        if checked:
            self.stroke([(x + 2.5, y + 7.5), (x + 5.2, y + 10.6), (x + 10.4, y + 4.2)], width=1.8, color=COLORS['check_on'] if enabled else COLORS['disabled'])
        self.text(x + 18, y + 2, label, size=10.5, color=col)
        if enabled:
            self.hits.append(('CHECK', key, x, y, x + 22 + self._text_w(label, size=10.5), y + 16, None))

    def radio(self, x, y, key, label, selected, enabled=True):
        cx, cy = x + 7, y + 8
        outer = _capsule_points(cx - 6, cy - 6, cx + 6, cy + 6, 6)
        inner = _capsule_points(cx - 4.8, cy - 4.8, cx + 4.8, cy + 4.8, 4.8)
        self.poly(outer, COLORS['line'])
        self.poly(inner, COLORS['bevel_hi'] if enabled else COLORS['bg'])
        if selected:
            dot = _capsule_points(cx - 2.6, cy - 2.6, cx + 2.6, cy + 2.6, 2.6)
            self.poly(dot, COLORS['ink'] if enabled else COLORS['disabled'])
        self.text(x + 18, y + 2, label, size=10.5, color=COLORS['ink'] if enabled else COLORS['disabled'])
        if enabled:
            self.hits.append(('RADIO', key, x, y, x + 24 + self._text_w(label, size=10.5), y + 16, None))

    def button(self, x, y, w, h, key, label, active=False, arrow=False, hover=False):
        is_active = bool(active or _BTN_PRESSED.get(self._win_ptr) == key)
        is_hover = (not is_active) and bool(hover or _BTN_HOVER.get(self._win_ptr) == key)
        if is_active:
            fill = COLORS['btn_active']
            border = COLORS['border_dark']
            self.border_round(x, y, w, h, fill, radius=4, border=border)
            self.box(x + 3, y + h - 2, w - 6, 1, (0.96, 0.95, 0.94, 1.0))
        elif is_hover:
            fill = COLORS['btn_hover']
            border = COLORS['border_dark']
            self.border_round(x, y, w, h, fill, radius=4, border=border)
            self.box(x + 3, y + 1, w - 6, 1, (0.93, 0.92, 0.91, 1.0))
        else:
            fill = COLORS['btn']
            border = COLORS['line']
            self.border_round(x, y, w, h, fill, radius=4, border=border)
            self.box(x + 3, y + 1, w - 6, 1, COLORS['bevel_hi'])
        col = COLORS['ink']
        tw = self._text_w(label, size=10.5, bold=is_active) + (7 if arrow else 0)
        tx = x + max(5, (w - tw) * 0.5)
        self.text(tx, y + (h - 10.5) * 0.5 - 1, label, size=10.5, color=col, bold=is_active)
        if arrow:
            ax, ay = x + w - 9, y + h * 0.5 + 1
            self.poly([(ax - 2, ay + 2), (ax + 2, ay + 2), (ax + 2, ay - 2)], col)
        self.hits.append(('BTN', key, x, y, x + w, y + h, None))

    def choice(self, x, y, w, key, label, value_text, box_x=None, enabled=True, light=False):
        if label:
            col = COLORS['ink'] if enabled else COLORS['disabled']
            self.text(x, y + 3, label, size=10.5, color=col)
            bx = box_x if box_x is not None else (x + 128)
            lx_end = x + self._text_w(label, size=10.5) + 4
            if lx_end < bx - 4:
                self.dots(lx_end, bx - 3, y + 11)
        else:
            bx = x
        bw = max(60, (x + w) - bx)
        if light:
            fill = COLORS['entry']
            bdr = COLORS['line']
            txt_col = COLORS['ink']
            badge_bg = COLORS['btn']
            tri_col = COLORS['ink']
        else:
            fill = COLORS['entry_dark'] if enabled else COLORS['entry_dark_dis']
            bdr = COLORS['border_dark'] if enabled else COLORS['group_border']
            txt_col = COLORS['entry_dark_ink'] if enabled else COLORS['entry_dis_ink']
            badge_bg = COLORS['entry'] if enabled else COLORS['slider_track_dis']
            tri_col = COLORS['ink']
        self.capsule(bx, y, bw, 18, fill, border=bdr, rad=8)
        self.text(bx + 8, y + 3, value_text, size=10.2, color=txt_col)
        # Softimage circular dropdown arrow badge on the right end of the pill
        cx, cy = bx + bw - 9, y + 9
        self.poly(_capsule_points(cx - 5.5, cy - 5.5, cx + 5.5, cy + 5.5, 5.5), badge_bg)
        self.poly([(cx - 3, cy - 1.2), (cx + 3, cy - 1.2), (cx, cy + 2.4)], tri_col)
        if enabled:
            self.hits.append(('CHOICE', key, bx, y, bx + bw, y + 18, None))

    def number_pill(self, x, y, w, key, label, value_text, box_x=None, enabled=True, dot=False):
        bx = box_x if box_x is not None else (x + 128)
        tx = x
        if dot:
            self.box(x, y + 5, 7, 7, COLORS['line'])
            self.box(x + 1, y + 6, 5, 5, COLORS['anim_dot'])
            tx = x + 12
        self.text(tx, y + 3, label, size=10.5, color=COLORS['ink'] if enabled else COLORS['disabled'])
        lx_end = tx + self._text_w(label, size=10.5) + 4
        if lx_end < bx - 4:
            self.dots(lx_end, bx - 3, y + 11)
        bw = max(48, (x + w) - bx)
        fill = COLORS['entry_dark'] if enabled else COLORS['entry_dark_dis']
        bdr = COLORS['border_dark'] if enabled else COLORS['group_border']
        tcol = COLORS['entry_dark_ink'] if enabled else COLORS['entry_dis_ink']
        self.capsule(bx, y, bw, 18, fill, border=bdr, rad=8)
        self.text(bx + 8, y + 3, value_text, size=10.2, color=tcol)
        if enabled:
            self.hits.append(('BTN', key, bx, y, bx + bw, y + 18, None))

    def text_field(self, x, y, w, key, label, value_text, box_x=None, active=False, enabled=True, dot=False):
        """Editable Softimage 2015 dark rounded text input field."""
        bx = box_x if box_x is not None else (x + 118)
        tx = x
        if dot:
            self.box(x, y + 5, 7, 7, COLORS['line'])
            self.box(x + 1, y + 6, 5, 5, COLORS['anim_dot'])
            tx = x + 12
        if label:
            self.text(tx, y + 3, label, size=10.5, color=COLORS['ink'] if enabled else COLORS['disabled'])
            lx_end = tx + self._text_w(label, size=10.5) + 4
            if lx_end < bx - 4:
                self.dots(lx_end, bx - 3, y + 11)
        bw = max(44, (x + w) - bx)
        fill = COLORS['entry_dark'] if enabled else COLORS['entry_dark_dis']
        bdr = (0.85, 0.85, 0.85, 1.0) if active else (COLORS['border_dark'] if enabled else COLORS['group_border'])
        tcol = COLORS['entry_dark_ink'] if enabled else COLORS['entry_dis_ink']
        self.capsule(bx, y, bw, 18, fill, border=bdr, rad=6)
        shown = str(value_text) + ('|' if active else '')
        self.text(bx + 7, y + 3, shown[:36], size=10.2, color=tcol)
        if enabled:
            self.hits.append(('TEXT', key, bx, y, bx + bw, y + 18, None))

    def slider(self, x, y, w, key, label, value, vmin, vmax, fmt='{:.2f}', box_x=None, val_w=46, enabled=True, dot=True, editing=False, edit_text=''):
        tx = x
        if dot:
            self.box(x, y + 5, 7, 7, COLORS['line'])
            self.box(x + 1, y + 6, 5, 5, COLORS['anim_dot'])
            tx = x + 12
        self.text(tx, y + 2, label, size=10.5, color=COLORS['ink'] if enabled else COLORS['disabled'])
        left = box_x if box_x is not None else (x + 128)
        right = x + w
        lx_end = tx + self._text_w(label, size=10.5) + 4
        if lx_end < left - 4:
            self.dots(lx_end, left - 3, y + 10)
        top, bottom = y, y + 17
        bdr = (0.88, 0.88, 0.88, 1.0) if editing else (COLORS['border_dark'] if enabled else COLORS['group_border'])
        trk = COLORS['slider_track'] if enabled else COLORS['slider_track_dis']
        fl = COLORS['slider_fill'] if enabled else COLORS['slider_fill_dis']
        self.poly(_capsule_points(left, top, right, bottom, 8), bdr)
        inner = _capsule_points(left + 1.5, top + 1.5, right - 1.5, bottom - 1.5, 6.5)
        self.poly(inner, trk)
        div_x = left + val_w
        track_x = div_x + 2.5
        track_w = max(18, (right - 2) - track_x)
        # Softimage SettingValuesforParameters: auto-expand slider display range to 2x value when outside default bounds
        disp_lo, disp_hi = float(vmin), float(vmax)
        if value > disp_hi:
            disp_hi = max(disp_hi, float(value) * 2.0)
        if value < disp_lo:
            disp_lo = min(disp_lo, float(value) * 2.0)
        t = 0.0 if disp_hi <= disp_lo else max(0.0, min(1.0, (value - disp_lo) / (disp_hi - disp_lo)))
        cutoff = min(right - 1.5, track_x + t * track_w)
        clipped = []
        for aa, bb in zip(inner, inner[1:] + inner[:1]):
            ain, bin_ = aa[0] <= cutoff, bb[0] <= cutoff
            if ain:
                clipped.append(aa)
            if ain != bin_:
                frac = (cutoff - aa[0]) / (bb[0] - aa[0])
                clipped.append((cutoff, aa[1] + frac * (bb[1] - aa[1])))
        if clipped:
            self.poly(clipped, fl)
        if editing:
            self.box(left + 2, y + 1.5, max(12, val_w - 2), 14, COLORS['entry_dark'])
            self.text(left + 6, y + 2, (str(edit_text) + '|')[:8], size=10.2, color=COLORS['entry_dark_ink'])
        else:
            self.text(left + 7, y + 2, fmt.format(value), size=10.2, color=COLORS['ink'] if enabled else COLORS['disabled'])
        self.box(div_x, y + 1.5, 2.5, 14, COLORS['ink'] if enabled else COLORS['group_border'])
        if enabled:
            self.hits.append(('SLIDER_VAL', key, left, y, div_x, y + 17, (vmin, vmax, float(value))))
            self.hits.append(('SLIDER', key, track_x, y, right, y + 17, (vmin, vmax)))

    def rgb_color(self, x, y, w, label, rgb, key_prefix='FOG', enabled=True):
        """Softimage 2015 inline swatch + 3-way RGB/HLS/HSV toggle + 3 component gradient sliders."""
        mode = color_mode(key_prefix)
        vals, ch_labels, ranges = rgb_to_model(rgb, mode, cache_key=key_prefix)
        self.box(x, y + 4, 7, 7, COLORS['line'])
        self.box(x + 1, y + 5, 5, 5, COLORS['anim_dot'])
        self.text(x + 12, y + 2, label, size=10.5, color=COLORS['ink'] if enabled else COLORS['disabled'])
        sw_x = x + 116
        lx_end = x + 12 + self._text_w(label, size=10.5) + 4
        if lx_end < sw_x - 4:
            self.dots(lx_end, sw_x - 3, y + 9)
        sr, sg, sb = max(0.0, min(1.0, float(rgb[0]))), max(0.0, min(1.0, float(rgb[1]))), max(0.0, min(1.0, float(rgb[2])))
        self.border_round(sw_x, y, 22, 22, (sr, sg, sb, 1.0), radius=2, border=COLORS['border_dark'])
        self.border_round(sw_x, y + 25, 22, 13, COLORS['btn'], radius=2, border=COLORS['line'])
        self.text(sw_x + 2, y + 26, mode, size=8.5, color=COLORS['ink'])
        self.hits.append(('COLOR_MODE', key_prefix, sw_x, y + 25, sw_x + 22, y + 38, None))
        bx = sw_x + 28
        bw = max(90, (x + w) - bx)
        slot_codes = ('R', 'G', 'B')
        for i in range(3):
            ch = ch_labels[i]
            vmin, vmax = ranges[i]
            ry = y + i * 13
            self.text(bx, ry + 1, ch, size=9.5, bold=True, color=COLORS['ink'] if enabled else COLORS['disabled'])
            vx = bx + 11
            self.box(vx, ry, bw - 11, 12, COLORS['border_dark'])
            self.box(vx + 1, ry + 1, 36, 10, COLORS['entry'])
            fmt_v = f'{vals[i]:.1f}' if (vmax > 1.5) else f'{vals[i]:.3f}'
            self.text(vx + 3, ry + 1, fmt_v, size=8.8, color=COLORS['ink'])
            gx = vx + 38
            gw = max(30, (bx + bw) - gx - 1)
            steps = 16
            sw_step = gw / steps
            for s_i in range(steps):
                f = s_i / max(1, steps - 1)
                col = gradient_color(vals, mode, i, f)
                self.box(gx + s_i * sw_step, ry + 1, sw_step + 0.5, 10, col)
            span = max(1e-6, vmax - vmin)
            mx = gx + max(0.0, min(1.0, (vals[i] - vmin) / span)) * gw
            self.poly([(mx - 2.5, ry + 11), (mx + 2.5, ry + 11), (mx, ry + 7)], COLORS['ink'])
            if enabled:
                self.hits.append(('SLIDER', f'{key_prefix}_{slot_codes[i]}', gx, ry, gx + gw, ry + 12, (vmin, vmax)))

    def image_preview(self, x, y, w, h, image):
        """Draw live aspect-fit rotoscope preview thumbnail matching Softimage Camera Rotoscopy."""
        self.box(x, y, w, h, COLORS['preview_bg'])
        if image is None:
            self.text(x + (w - 60) * 0.5, y + h * 0.5 - 6, '(no image)', size=10.5, color=COLORS['entry_dark_ink'])
            return
        iw, ih = tuple(image.size)
        if iw <= 0 or ih <= 0:
            return
        scale = min(w / iw, h / ih)
        dw, dh = iw * scale, ih * scale
        ox = x + (w - dw) * 0.5
        oy = y + (h - dh) * 0.5
        x0, x1 = ox * self.s, (ox + dw) * self.s
        y0, y1 = self._y(oy, dh), self._y(oy)
        import gpu
        from gpu_extras.batch import batch_for_shader
        prog = _preview_shader()
        batch = batch_for_shader(
            prog, 'TRIS',
            {'pos': [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
             'texCoord': [(0, 0), (1, 0), (1, 1), (0, 1)]},
            indices=((0, 1, 2), (0, 2, 3)),
        )
        blend = gpu.state.blend_get()
        try:
            gpu.state.blend_set('ALPHA')
            prog.bind()
            prog.uniform_float('mvp', gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix())
            prog.uniform_bool('encode_srgb', False)
            prog.uniform_sampler('img_tex', gpu.texture.from_image(image))
            batch.draw(prog)
        finally:
            gpu.state.blend_set(blend)

    def hit_test(self, mouse_region_x, mouse_region_y):
        lx = mouse_region_x / self.s
        ly = (self.h - mouse_region_y) / self.s
        for item in reversed(self.hits):
            _, _, x0, y0, x1, y1, _ = item
            if x0 <= lx <= x1 and y0 <= ly <= y1:
                return item
        return None
