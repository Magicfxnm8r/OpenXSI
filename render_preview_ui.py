"""Authentic Softimage 2015 Render Preview window chrome & interactive toolbar.

Replaces Blender's Image Editor header, gizmos, and render-info text overlay on
OpenXSI floating Render Preview windows with Softimage 2015's 2-row toolbar
(Options, Save, Update, Lock, Matte BG / Progressive, Exposure, Gamma, Zoom +
reset icons) and bottom RGBA status bar.
"""
import os
import sys
import time
from pathlib import Path
import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader

PREVIEW_FLAG = 'openxsi_render_preview_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(...)
HITS = {}       # win_ptr -> list of (kind, key, x0, y0, x1, y1, meta)
MODALS = set()

TOP_BAR_H_1ROW = 26.0
TOP_BAR_H_2ROW = 50.0
WIDE_BREAKPOINT = 780.0
BOT_BAR_H = 20.0


def _top_bar_h(rw, s):
    return (TOP_BAR_H_1ROW if rw >= WIDE_BREAKPOINT * s else TOP_BAR_H_2ROW) * s

COL_BG = (0.67, 0.66, 0.65, 1.0)
COL_DARK = (0.36, 0.36, 0.35, 1.0)
COL_LIGHT = (0.86, 0.85, 0.84, 1.0)
COL_BTN = (0.67, 0.66, 0.65, 1.0)
COL_BTN_HOV = (0.74, 0.73, 0.72, 1.0)
COL_BTN_ON = (0.88, 0.87, 0.86, 1.0)
COL_SLIDER_BG = (0.54, 0.54, 0.54, 1.0)
COL_SLIDER_FILL = (0.84, 0.84, 0.84, 1.0)
COL_SLIDER_BORDER = (0.16, 0.16, 0.16, 1.0)
COL_TEXT = (0.06, 0.06, 0.06, 1.0)

_SHADER = None


def _shader():
    global _SHADER
    if _SHADER is None:
        _SHADER = gpu.shader.from_builtin('UNIFORM_COLOR')
    return _SHADER


def _rect(x0, y0, x1, y1, col):
    if x1 <= x0 or y1 <= y0:
        return
    sh = _shader()
    sh.bind()
    sh.uniform_float('color', col)
    batch_for_shader(sh, 'TRIS', {'pos': [(x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)]}).draw(sh)


def _poly(pts, col):
    if len(pts) < 3:
        return
    sh = _shader()
    sh.bind()
    sh.uniform_float('color', col)
    batch_for_shader(sh, 'TRI_FAN', {'pos': pts}).draw(sh)


def _line(x0, y0, x1, y1, col):
    sh = _shader()
    sh.bind()
    sh.uniform_float('color', col)
    batch_for_shader(sh, 'LINES', {'pos': [(x0, y0), (x1, y1)]}).draw(sh)


def _bevel_box(x0, y0, x1, y1, fill, depressed=False, hovered=False):
    _rect(x0, y0, x1, y1, fill)
    if depressed:
        hi = COL_DARK
        lo = (0.95, 0.94, 0.93, 1.0)
    elif hovered:
        hi = (0.92, 0.91, 0.90, 1.0)
        lo = (0.30, 0.30, 0.29, 1.0)
    else:
        hi = COL_LIGHT
        lo = COL_DARK
    _line(x0, y1, x1, y1, hi)
    _line(x0, y0, x0, y1, hi)
    _line(x0, y0, x1, y0, lo)
    _line(x1, y0, x1, y1, lo)


def _text(font_id, x, y, txt, size, col=COL_TEXT):
    blf.size(font_id, size)
    blf.color(font_id, *col)
    blf.position(font_id, x, y, 0)
    blf.draw(font_id, txt)


def _font():
    try:
        import xsi_layout
        return xsi_layout.FONT
    except Exception:
        return 0


def _update_caption(win, sess):
    if win is None or not win.screen:
        return
    zoom_pct = float(sess.get('zoom_pct', 100.0))
    w, h = sess.get('image_size', (640, 360))
    pname = sess.get('pass_name') or 'Render Preview'
    locked = ' [Locked]' if sess.get('locked') else ''
    title = f'{pname} - {w} x {h} RGBA/Float (Display Scale {zoom_pct:.1f}%){locked}'
    win.screen['openxsi_ppg_title'] = title
    hwnd = sess.get('hwnd')
    if hwnd and sys.platform == 'win32':
        try:
            import window_chrome
            _, wt, user, _, _ = window_chrome._api()
            user.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
            user.SetWindowTextW(hwnd, title)
        except Exception:
            pass


def _has_matte_objects(scene):
    return any(
        o.type == 'MESH' and not o.hide_render and (o.get('openxsi_rs_matte') or o.get('openxsi_shadow_catcher'))
        for o in scene.objects
    )


def _draw_reset_icon(cx, cy, s):
    # Crisp 1px Softimage reset U-arrow icon
    t = max(1.0, 1.3 * s)
    r = 4.2 * s
    # Top bar, right bar, left short stem, bottom-left arrowhead
    _rect(cx - r * 0.55, cy + r * 0.45, cx + r * 0.65, cy + r * 0.45 + t, COL_TEXT)
    _rect(cx + r * 0.65 - t, cy - r * 0.55, cx + r * 0.65, cy + r * 0.45 + t, COL_TEXT)
    _rect(cx - r * 0.55, cy - r * 0.05, cx - r * 0.55 + t, cy + r * 0.45 + t, COL_TEXT)
    _poly([
        (cx - r * 1.0, cy - r * 0.05),
        (cx - r * 0.05, cy - r * 0.05),
        (cx - r * 0.52, cy - r * 0.68),
    ], COL_TEXT)


def _draw_update_icon(cx, cy, s):
    t = max(1.0, 1.3 * s)
    r = 4.6 * s
    _rect(cx - r * 0.65, cy + r * 0.48, cx + r * 0.65, cy + r * 0.48 + t, COL_TEXT)
    _rect(cx + r * 0.65 - t, cy - r * 0.05, cx + r * 0.65, cy + r * 0.48 + t, COL_TEXT)
    _rect(cx - r * 0.65, cy - r * 0.58, cx + r * 0.65, cy - r * 0.58 + t, COL_TEXT)
    _rect(cx - r * 0.65, cy - r * 0.58, cx - r * 0.65 + t, cy + r * 0.05, COL_TEXT)
    _poly([
        (cx + r * 0.15, cy + r * 0.92),
        (cx + r * 0.92, cy + r * 0.48),
        (cx + r * 0.25, cy + r * 0.12),
    ], COL_TEXT)
    _poly([
        (cx - r * 0.15, cy - r * 0.92),
        (cx - r * 0.92, cy - r * 0.48),
        (cx - r * 0.25, cy - r * 0.12),
    ], COL_TEXT)


def _draw_lock_icon(cx, cy, s, locked):
    t = max(1.0, 1.3 * s)
    w = 3.8 * s
    h = 3.6 * s
    _rect(cx - w, cy - h, cx + w, cy + 0.4 * s, COL_TEXT if locked else (0.28, 0.28, 0.28, 1.0))
    _rect(cx - w * 0.55, cy + 0.4 * s, cx - w * 0.55 + t, cy + h, COL_TEXT)
    _rect(cx - w * 0.55, cy + h - t, cx + w * 0.55, cy + h, COL_TEXT)
    _rect(cx + w * 0.55 - t, cy + (0.4 * s if locked else 1.7 * s), cx + w * 0.55, cy + h, COL_TEXT)


def _redraw_toolbars(context):
    try:
        import layout_state
        wm = context.window_manager if context and getattr(context, 'window_manager', None) else bpy.context.window_manager
        for w in wm.windows:
            if not w.screen:
                continue
            for a in w.screen.areas:
                if layout_state.is_toolbar(a):
                    a.tag_redraw()
    except Exception:
        pass


def _draw_slider(hits, font, x, y, w, h, s, key, label, val, vmin, vmax, fmt, hover_key, pressed_key=None):
    blf.size(font, 11 * s)
    lw = blf.dimensions(font, label)[0] + 6 * s
    _text(font, x, y + (h - 9 * s) * 0.5, label, 11 * s)
    sx0 = x + lw
    reset_w = 18 * s
    sx1 = max(sx0 + 44 * s, x + w - reset_w - 3 * s)
    sy0 = y + 2 * s
    sy1 = y + h - 2 * s
    # Outer dark border + inner fill
    _rect(sx0, sy0, sx1, sy1, COL_SLIDER_BORDER)
    _rect(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, COL_SLIDER_BG)
    t = max(0.0, min(1.0, (val - vmin) / max(1e-6, vmax - vmin)))
    fill_x = sx0 + 1 + t * max(1.0, (sx1 - sx0 - 2))
    _rect(sx0 + 1, sy0 + 1, fill_x, sy1 - 1, COL_SLIDER_FILL)
    # Thumb tick
    _rect(max(sx0 + 1, fill_x - 1.5 * s), sy0 + 1, min(sx1 - 1, fill_x + 1.5 * s), sy1 - 1, COL_SLIDER_BORDER)
    # Value text inside left of slider (Softimage style)
    _text(font, sx0 + 5 * s, sy0 + (sy1 - sy0 - 9 * s) * 0.5, fmt.format(val), 10.5 * s)
    hits.append(('SLIDER', key, sx0, sy0, sx1, sy1, (vmin, vmax)))
    # Reset button (3-state: Normal / Hover / Selected)
    rx0 = sx1 + 2 * s
    rx1 = rx0 + reset_w
    rkey = f'RESET_{key}'
    r_sel = (pressed_key == rkey)
    r_hov = (not r_sel) and (hover_key == rkey)
    r_col = COL_BTN_ON if r_sel else (COL_BTN_HOV if r_hov else COL_BTN)
    _bevel_box(rx0, sy0, rx1, sy1, r_col, depressed=r_sel, hovered=r_hov)
    _draw_reset_icon((rx0 + rx1) * 0.5, (sy0 + sy1) * 0.5, s)
    hits.append(('BTN', rkey, rx0, sy0, rx1, sy1, None))
    return rx1 + 4 * s


def _draw_preview_chrome():
    ctx = bpy.context
    win = ctx.window
    if not win or not win.screen or not win.screen.get(PREVIEW_FLAG):
        return
    reg = ctx.region
    if not reg or reg.width < 80 or reg.height < 80:
        return
    wptr = win.as_pointer()
    sess = SESSIONS.get(wptr)
    if sess is None:
        return

    s = float(ctx.preferences.system.ui_scale or 1.0)
    rw, rh = float(reg.width), float(reg.height)
    single_row = rw >= WIDE_BREAKPOINT * s
    top_h = _top_bar_h(rw, s)
    bot_h = BOT_BAR_H * s
    font = _font()
    hover_key = sess.get('hover_key')
    pressed_key = sess.get('pressed_key')
    hits = []

    gpu.state.blend_set('ALPHA')

    # Top Softimage chrome bar (1 row when wide like Softimage 2015, 2 rows when narrow)
    y_bar0 = rh - top_h
    _rect(0, y_bar0, rw, rh, COL_BG)
    _line(0, rh - 1, rw, rh - 1, COL_LIGHT)
    _line(0, y_bar0, rw, y_bar0, COL_DARK)
    _line(0, y_bar0 + 1, rw, y_bar0 + 1, COL_LIGHT)

    # Row 1 (top half of toolbar, or the single row when wide)
    r1_y0 = rh - 23 * s
    r1_y1 = rh - 3 * s
    r1_h = r1_y1 - r1_y0
    x = 4 * s

    def add_btn(key, label, width, menu_tri=False, active=False):
        nonlocal x
        bx0, bx1 = x, x + width
        is_sel = bool(active or pressed_key == key)
        is_hov = (not is_sel) and (hover_key == key)
        col = COL_BTN_ON if is_sel else (COL_BTN_HOV if is_hov else COL_BTN)
        _bevel_box(bx0, r1_y0, bx1, r1_y1, col, depressed=is_sel, hovered=is_hov)
        if label:
            blf.size(font, 11 * s)
            tw = blf.dimensions(font, label)[0]
            tx = bx0 + max(4 * s, (width - tw - (6 * s if menu_tri else 0)) * 0.5)
            _text(font, tx, r1_y0 + (r1_h - 9 * s) * 0.5, label, 11 * s)
        if menu_tri:
            _poly([(bx1 - 7 * s, r1_y0 + 3 * s), (bx1 - 3 * s, r1_y0 + 3 * s), (bx1 - 3 * s, r1_y0 + 7 * s)], COL_TEXT)
        hits.append(('BTN', key, bx0, r1_y0, bx1, r1_y1, None))
        x = bx1 + 2 * s
        return bx0, bx1

    add_btn('OPTIONS', 'Options', 56 * s, menu_tri=True)
    add_btn('SAVE', 'Save', 46 * s, menu_tri=True)
    ux0, ux1 = add_btn('UPDATE', '', 22 * s)
    _draw_update_icon((ux0 + ux1) * 0.5, (r1_y0 + r1_y1) * 0.5, s)
    lx0, lx1 = add_btn('LOCK', '', 22 * s, active=bool(sess.get('locked')))
    _draw_lock_icon((lx0 + lx1) * 0.5, (r1_y0 + r1_y1) * 0.5, s, bool(sess.get('locked')))
    if _has_matte_objects(ctx.scene):
        add_btn('MATTE_BG', 'Matte BG', 64 * s, active=bool(sess.get('matte_bg')))
    else:
        add_btn('AUTOFIT', 'Autofit', 54 * s, active=bool(sess.get('autofit', True)))

    sp = ctx.space_data
    zoom_pct = float(getattr(sp, 'zoom_percentage', sess.get('zoom_pct', 100.0)) or 100.0)
    if abs(zoom_pct - float(sess.get('zoom_pct', 100.0))) > 0.25:
        sess['zoom_pct'] = zoom_pct
        _update_caption(win, sess)
    exp_val = float(ctx.scene.view_settings.exposure)
    gam_val = float(ctx.scene.view_settings.gamma)
    ch_map = {'COLOR_ALPHA': 'RGBA', 'COLOR': 'RGB', 'ALPHA': 'Alpha'}
    ch_cur = getattr(sp, 'display_channels', 'COLOR_ALPHA')
    ch_lbl = ch_map.get(ch_cur, 'RGBA')
    chan_w = 46 * s

    if single_row:
        # Softimage 2015 single-row wide layout: Exposure | Gamma | Zoom | RGBA
        avail = max(360 * s, rw - x - chan_w - 18 * s)
        sw = min(215 * s, avail / 3.0 - 4 * s)
        sx = x + 4 * s
        sx = _draw_slider(hits, font, sx, r1_y0, sw, r1_h, s, 'EXPOSURE', 'Exposure', exp_val, -5.0, 5.0, '{:.2f}', hover_key, pressed_key)
        sx = _draw_slider(hits, font, sx + 2 * s, r1_y0, sw, r1_h, s, 'GAMMA', 'Gamma', gam_val, 0.2, 3.0, '{:.2f}', hover_key, pressed_key)
        sx = _draw_slider(hits, font, sx + 2 * s, r1_y0, sw, r1_h, s, 'ZOOM', 'Zoom', zoom_pct, 10.0, 250.0, '{:.0f}%', hover_key, pressed_key)
        cx1 = rw - 4 * s
        cx0 = max(sx + 2 * s, cx1 - chan_w)
        if cx1 - cx0 >= 32 * s:
            c_sel = (pressed_key == 'CHANNELS')
            c_hov = (not c_sel) and (hover_key == 'CHANNELS')
            c_col = COL_BTN_ON if c_sel else (COL_BTN_HOV if c_hov else COL_BTN)
            _bevel_box(cx0, r1_y0, cx1, r1_y1, c_col, depressed=c_sel, hovered=c_hov)
            blf.size(font, 10.5 * s)
            tw = blf.dimensions(font, ch_lbl)[0]
            _text(font, cx0 + (cx1 - cx0 - tw) * 0.5, r1_y0 + (r1_h - 9 * s) * 0.5, ch_lbl, 10.5 * s)
            hits.append(('BTN', 'CHANNELS', cx0, r1_y0, cx1, r1_y1, None))
    else:
        # Compact 2-row layout for narrow preview windows
        exp_w = max(130 * s, min(250 * s, rw - x - 6 * s))
        if x + 120 * s < rw:
            _draw_slider(hits, font, x + 4 * s, r1_y0, exp_w, r1_h, s, 'EXPOSURE', 'Exposure', exp_val, -5.0, 5.0, '{:.2f}', hover_key, pressed_key)

        r2_y0 = rh - 47 * s
        r2_y1 = rh - 26 * s
        r2_h = r2_y1 - r2_y0
        x2 = 4 * s
        avail = max(240 * s, rw - chan_w - 16 * s)
        half_w = min(230 * s, avail * 0.49)
        x2 = _draw_slider(hits, font, x2, r2_y0, half_w, r2_h, s, 'GAMMA', 'Gamma', gam_val, 0.2, 3.0, '{:.2f}', hover_key, pressed_key)
        x2 = _draw_slider(hits, font, x2 + 4 * s, r2_y0, half_w, r2_h, s, 'ZOOM', 'Zoom', zoom_pct, 10.0, 250.0, '{:.0f}%', hover_key, pressed_key)

        cx1 = rw - 4 * s
        cx0 = max(x2 + 2 * s, cx1 - chan_w)
        if cx1 - cx0 >= 32 * s:
            c_sel = (pressed_key == 'CHANNELS')
            c_hov = (not c_sel) and (hover_key == 'CHANNELS')
            c_col = COL_BTN_ON if c_sel else (COL_BTN_HOV if c_hov else COL_BTN)
            _bevel_box(cx0, r2_y0, cx1, r2_y1, c_col, depressed=c_sel, hovered=c_hov)
            blf.size(font, 10.5 * s)
            tw = blf.dimensions(font, ch_lbl)[0]
            _text(font, cx0 + (cx1 - cx0 - tw) * 0.5, r2_y0 + (r2_h - 9 * s) * 0.5, ch_lbl, 10.5 * s)
            hits.append(('BTN', 'CHANNELS', cx0, r2_y0, cx1, r2_y1, None))

    # Subtle live rendering indicator on cleared canvas while Pass 1 is running
    if sess.get('rendering') and float(sess.get('progress', 0.0)) < 0.45:
        import math as _math
        cx = rw * 0.5
        cy = (bot_h + y_bar0) * 0.5
        bw_ind = min(220.0 * s, rw * 0.6)
        bh_ind = 48.0 * s
        _rect(cx - bw_ind * 0.5, cy - bh_ind * 0.5, cx + bw_ind * 0.5, cy + bh_ind * 0.5, (0.10, 0.10, 0.10, 0.85))
        _line(cx - bw_ind * 0.5, cy + bh_ind * 0.5, cx + bw_ind * 0.5, cy + bh_ind * 0.5, (0.45, 0.45, 0.45, 1.0))
        _line(cx - bw_ind * 0.5, cy - bh_ind * 0.5, cx + bw_ind * 0.5, cy - bh_ind * 0.5, (0.28, 0.28, 0.28, 1.0))
        # Animated 4-bucket Softimage scan squares so user sees active rendering motion
        step = int(time.monotonic() * 4.0) % 4
        sq = 10.0 * s
        gap = 5.0 * s
        row_w = 4 * sq + 3 * gap
        sx0 = cx - row_w * 0.5
        sy0 = cy + 4.0 * s
        for bi in range(4):
            bx = sx0 + bi * (sq + gap)
            col_b = (0.94, 0.62, 0.18, 1.0) if bi == step else (0.34, 0.34, 0.34, 1.0)
            _rect(bx, sy0, bx + sq, sy0 + sq, col_b)
        lbl_r = f"Rendering ({int(round(float(sess.get('progress', 0.0)) * 100))}%)..."
        blf.size(font, 11 * s)
        tw_r = blf.dimensions(font, lbl_r)[0]
        _text(font, cx - tw_r * 0.5, cy - 15.0 * s, lbl_r, 11 * s, (0.92, 0.92, 0.92, 1.0))

    # Recessed border around image canvas
    _line(0, bot_h, 0, y_bar0, COL_DARK)
    _line(rw - 1, bot_h, rw - 1, y_bar0, COL_LIGHT)

    # Bottom Softimage RGBA status bar (with Softimage-style right progress bar while rendering)
    _rect(0, 0, rw, bot_h, COL_BG)
    _line(0, bot_h, rw, bot_h, COL_DARK)
    _line(0, bot_h - 1, rw, bot_h - 1, COL_LIGHT)
    status = sess.get('status') or f"RGBA:  Pass {sess.get('pass_name', '')}  |  {sess['image_size'][0]} x {sess['image_size'][1]}  |  Scale {zoom_pct:.1f}%  |  {ch_lbl}"
    _text(font, 6 * s, (bot_h - 9 * s) * 0.5, status, 10.5 * s)
    if sess.get('rendering'):
        prog = max(0.0, min(1.0, float(sess.get('progress', 0.0))))
        pb_w = min(140.0 * s, max(60.0 * s, rw * 0.22))
        pb_x1 = rw - 42.0 * s
        pb_x0 = pb_x1 - pb_w
        if pb_x0 > 180.0 * s:
            _rect(pb_x0, 4 * s, pb_x1, bot_h - 4 * s, COL_SLIDER_BORDER)
            _rect(pb_x0 + 1, 5 * s, pb_x1 - 1, bot_h - 5 * s, COL_SLIDER_BG)
            _rect(pb_x0 + 1, 5 * s, pb_x0 + 1 + (pb_w - 2) * prog, bot_h - 5 * s, (0.86, 0.85, 0.82, 1.0))
        pct_lbl = f'{int(round(prog * 100))}%'
        _text(font, rw - 36.0 * s, (bot_h - 9 * s) * 0.5, pct_lbl, 10.0 * s)

    gpu.state.blend_set('NONE')
    HITS[wptr] = hits


def _apply_slider(context, win, sess, key, val):
    sc = context.scene
    if key == 'EXPOSURE':
        sc.view_settings.exposure = max(-5.0, min(5.0, float(val)))
    elif key == 'GAMMA':
        sc.view_settings.gamma = max(0.2, min(3.0, float(val)))
    elif key == 'ZOOM':
        pct = max(10.0, min(400.0, float(val)))
        sess['autofit'] = False
        sess['zoom_pct'] = pct
        area = win.screen.areas[0]
        reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if reg:
            with context.temp_override(window=win, area=area, region=reg):
                if bpy.ops.image.view_zoom_ratio.poll():
                    bpy.ops.image.view_zoom_ratio(ratio=pct / 100.0)
        _update_caption(win, sess)


def _sample_pixel_status(context, win, sess, mx, my):
    area = win.screen.areas[0]
    sp = area.spaces.active
    img = getattr(sp, 'image', None)
    if img is None or img.type == 'RENDER_RESULT':
        return
    iw, ih = img.size[0], img.size[1]
    if iw <= 0 or ih <= 0:
        return
    reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if not reg:
        return
    try:
        u, v = reg.view2d.region_to_view(mx, my)
        if 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0:
            px = min(iw - 1, max(0, int(u * iw)))
            py = min(ih - 1, max(0, int(v * ih)))
            cache = sess.get('_px_cache')
            if cache is None or cache[0] != img.as_pointer():
                import numpy as np
                buf = np.empty(iw * ih * 4, dtype=np.float32)
                img.pixels.foreach_get(buf)
                cache = (img.as_pointer(), buf.reshape(ih, iw, 4))
                sess['_px_cache'] = cache
            r, g, b, a = cache[1][py, px]
            sess['status'] = f'RGBA: {r:.3f}, {g:.3f}, {b:.3f}, {a:.3f} ( {int(r*255)}, {int(g*255)}, {int(b*255)}, {int(a*255)} )'
    except Exception:
        pass


class OPENXSI_OT_render_preview_save(bpy.types.Operator):
    bl_idname = 'openxsi.render_preview_save'
    bl_label = 'Save Render Preview'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.png;*.exr;*.jpg;*.tif', options={'HIDDEN'})

    def invoke(self, context, event):
        import redshift_options_ppg as ro
        out_dir = Path(ro.default_out_dir())
        pname = context.scene.openxsi_pass_active or 'Preview'
        self.filepath = str(out_dir / f'{pname}_preview.png')
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        sp = context.space_data
        img = getattr(sp, 'image', None) if sp and sp.type == 'IMAGE_EDITOR' else bpy.data.images.get('Render Result')
        if img is None:
            self.report({'WARNING'}, 'No preview image available to save')
            return {'CANCELLED'}
        out = Path(bpy.path.abspath(self.filepath))
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            img.save_render(str(out), scene=context.scene)
            self.report({'INFO'}, f'Saved preview: {out.name}')
            return {'FINISHED'}
        except RuntimeError as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}


class OPENXSI_MT_render_preview_options(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_preview_options'
    bl_label = 'Render Preview Options'

    def draw(self, context):
        layout = self.layout
        layout.operator('openxsi.pass_settings', text='Current Pass Render Options...').tab = 'OUTPUT'
        layout.operator('openxsi.redshift_options_ppg', text='Redshift / Output Options...')
        layout.operator('openxsi.render_preview', text='Preview Size (%)...').ask_scale = True
        layout.separator()
        layout.operator('openxsi.render_preview_action', text='Autofit Viewer').action = 'AUTOFIT'
        layout.operator('openxsi.render_preview_action', text='1:1 Pixel Zoom (100%)').action = 'ZOOM_100'
        layout.separator()
        layout.operator('openxsi.render_preview_action', text='Display RGBA').action = 'CH_RGBA'
        layout.operator('openxsi.render_preview_action', text='Display RGB').action = 'CH_RGB'
        layout.operator('openxsi.render_preview_action', text='Display Alpha').action = 'CH_ALPHA'
        if _has_matte_objects(context.scene):
            layout.separator()
            layout.operator('openxsi.render_preview_action', text='Render Matte Composite (w/ Rotoscope BG)').action = 'MATTE_BG'


class OPENXSI_OT_render_preview_action(bpy.types.Operator):
    bl_idname = 'openxsi.render_preview_action'
    bl_label = 'Render Preview Action'
    action: bpy.props.StringProperty()

    def execute(self, context):
        win = context.window
        wptr = win.as_pointer() if win else 0
        sess = SESSIONS.get(wptr)
        area = win.screen.areas[0] if (win and win.screen and win.screen.areas) else context.area
        sp = area.spaces.active if area else None
        if self.action == 'AUTOFIT' and area and sp:
            reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if reg:
                with context.temp_override(window=win, area=area, region=reg):
                    if bpy.ops.image.view_all.poll():
                        bpy.ops.image.view_all(fit_view=True)
            if sess:
                sess['autofit'] = True
        elif self.action == 'ZOOM_100' and area and sp:
            reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if reg:
                with context.temp_override(window=win, area=area, region=reg):
                    if bpy.ops.image.view_zoom_ratio.poll():
                        bpy.ops.image.view_zoom_ratio(ratio=1.0)
            if sess:
                sess['autofit'] = False
        elif self.action == 'CH_RGBA' and sp:
            sp.display_channels = 'COLOR_ALPHA'
        elif self.action == 'CH_RGB' and sp:
            sp.display_channels = 'COLOR'
        elif self.action == 'CH_ALPHA' and sp:
            sp.display_channels = 'ALPHA'
        elif self.action == 'MATTE_BG' and area and sp:
            _run_matte_bg_preview(context, win, sess, area, sp)
        if area:
            area.tag_redraw()
        return {'FINISHED'}


def _run_matte_bg_preview(context, win, sess, area, sp):
    import redshift_matte_ppg as rmp
    sc = context.scene
    w, h = sess.get('image_size', (640, 360)) if sess else (640, 360)
    prev_w, prev_h = sc.render.resolution_x, sc.render.resolution_y
    prev_pct = sc.render.resolution_percentage
    try:
        sc.render.resolution_x = w
        sc.render.resolution_y = h
        sc.render.resolution_percentage = 100
        res = rmp.render_matte_composite(context, use_roto_bg=True, samples=10)
        out_path = res[0]
        img = bpy.data.images.get('OpenXSI Matte Composite') or bpy.data.images.load(str(out_path), check_existing=False)
        sp.image = img
        if sess is not None:
            sess['matte_bg'] = True
            sess['_px_cache'] = None
            sess['status'] = f'RGBA:  Pass {sess.get("pass_name", "")}  |  {w} x {h} Matte Composite  |  Scale {sess.get("zoom_pct", 100.0):.1f}%'
    except Exception as err:
        if sess is not None:
            sess['status'] = f'Matte BG error: {err}'
    finally:
        sc.render.resolution_x, sc.render.resolution_y = prev_w, prev_h
        sc.render.resolution_percentage = prev_pct
    area.tag_redraw()


class OPENXSI_OT_render_preview_ui(bpy.types.Operator):
    bl_idname = 'openxsi.render_preview_ui'
    bl_label = 'Softimage Render Preview UI'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        wptr = context.window.as_pointer()
        if wptr in MODALS:
            return {'CANCELLED'}
        self._wptr = wptr
        self._drag = None
        self._pressed_btn = None
        MODALS.add(wptr)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _exec_btn(self, context, win, sess, area, reg, key):
        sp = area.spaces.active
        if key == 'OPTIONS':
            with context.temp_override(window=win, area=area, region=reg):
                bpy.ops.wm.call_menu(name='OPENXSI_MT_render_preview_options')
        elif key == 'SAVE':
            with context.temp_override(window=win, area=area, region=reg):
                bpy.ops.openxsi.render_preview_save('INVOKE_DEFAULT')
        elif key == 'UPDATE':
            if not sess.get('locked'):
                try:
                    import render_preview as rp
                    sess['status'] = 'Starting preview...'
                    area.tag_redraw()
                    rp.render_window(context, preview=True)
                except Exception as err:
                    sess['status'] = str(err)
        elif key == 'LOCK':
            sess['locked'] = not bool(sess.get('locked'))
            _update_caption(win, sess)
        elif key == 'MATTE_BG':
            if not sess.get('matte_bg'):
                _run_matte_bg_preview(context, win, sess, area, sp)
            else:
                rr = bpy.data.images.get('Render Result')
                if rr:
                    sp.image = rr
                sess['matte_bg'] = False
                sess['_px_cache'] = None
                sess['status'] = ''
        elif key == 'AUTOFIT':
            with context.temp_override(window=win, area=area, region=reg):
                if bpy.ops.image.view_all.poll():
                    bpy.ops.image.view_all(fit_view=True)
            sess['autofit'] = True
        elif key == 'RESET_EXPOSURE':
            cur = float(context.scene.view_settings.exposure)
            if abs(cur) > 1e-4:
                sess['prev_exposure'] = cur
                context.scene.view_settings.exposure = 0.0
            else:
                context.scene.view_settings.exposure = float(sess.get('prev_exposure', 0.0))
        elif key == 'RESET_GAMMA':
            cur = float(context.scene.view_settings.gamma)
            if abs(cur - 1.0) > 1e-4:
                sess['prev_gamma'] = cur
                context.scene.view_settings.gamma = 1.0
            else:
                context.scene.view_settings.gamma = float(sess.get('prev_gamma', 1.0))
        elif key == 'RESET_ZOOM':
            cur = float(sess.get('zoom_pct', 100.0))
            if abs(cur - 100.0) > 1.0:
                sess['prev_zoom'] = cur
                _apply_slider(context, win, sess, 'ZOOM', 100.0)
            else:
                _apply_slider(context, win, sess, 'ZOOM', float(sess.get('prev_zoom', 100.0)))
        elif key == 'CHANNELS':
            order = ('COLOR_ALPHA', 'COLOR', 'ALPHA')
            cur = sp.display_channels if sp.display_channels in order else 'COLOR_ALPHA'
            sp.display_channels = order[(order.index(cur) + 1) % len(order)]

    def modal(self, context, event):
        wptr = self._wptr
        win = next((w for w in context.window_manager.windows if w.as_pointer() == wptr), None)
        if win is None or not win.screen or not win.screen.get(PREVIEW_FLAG) or wptr not in SESSIONS:
            MODALS.discard(wptr)
            SESSIONS.pop(wptr, None)
            HITS.pop(wptr, None)
            _redraw_toolbars(context)
            return {'FINISHED'}

        sess = SESSIONS[wptr]
        if context.window != win:
            if sess.get('hover_key') or sess.get('pressed_key'):
                sess['hover_key'] = None
                sess['pressed_key'] = None
                self._pressed_btn = None
                if win.screen.areas:
                    win.screen.areas[0].tag_redraw()
            return {'PASS_THROUGH'}
        area = win.screen.areas[0]
        reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if reg is None:
            return {'PASS_THROUGH'}
        mx = event.mouse_x - reg.x
        my = event.mouse_y - reg.y
        s = float(context.preferences.system.ui_scale or 1.0)
        in_top = (reg.height - _top_bar_h(reg.width, s)) <= my <= reg.height and 0 <= mx <= reg.width

        if event.type == 'WINDOW_DEACTIVATE':
            if sess.get('hover_key') or sess.get('pressed_key'):
                sess['hover_key'] = None
                sess['pressed_key'] = None
                self._pressed_btn = None
                area.tag_redraw()
            return {'PASS_THROUGH'}

        if self._drag is not None:
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self._drag = None
                return {'RUNNING_MODAL'}
            if event.type == 'MOUSEMOVE':
                key, x0, x1, vmin, vmax = self._drag
                t = max(0.0, min(1.0, (mx - x0) / max(1.0, x1 - x0)))
                _apply_slider(context, win, sess, key, vmin + t * (vmax - vmin))
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if self._pressed_btn is not None:
            pkey, px0, py0, px1, py1 = self._pressed_btn
            if event.type == 'MOUSEMOVE':
                inside = (px0 <= mx <= px1 and py0 <= my <= py1)
                want = pkey if inside else None
                if sess.get('pressed_key') != want:
                    sess['pressed_key'] = want
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                inside = (px0 <= mx <= px1 and py0 <= my <= py1)
                self._pressed_btn = None
                sess['pressed_key'] = None
                if inside:
                    self._exec_btn(context, win, sess, area, reg, pkey)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type in {'ESC', 'RIGHTMOUSE'}:
                self._pressed_btn = None
                sess['pressed_key'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE':
            new_hov = None
            if in_top:
                for kind, key, x0, y0, x1, y1, _ in HITS.get(wptr, ()):
                    if x0 <= mx <= x1 and y0 <= my <= y1:
                        new_hov = key
                        break
            else:
                _sample_pixel_status(context, win, sess, mx, my)
            if new_hov != sess.get('hover_key'):
                sess['hover_key'] = new_hov
                area.tag_redraw()
            return {'PASS_THROUGH'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and in_top:
            for kind, key, x0, y0, x1, y1, meta in HITS.get(wptr, ()):
                if not (x0 <= mx <= x1 and y0 <= my <= y1):
                    continue
                if kind == 'SLIDER':
                    vmin, vmax = meta
                    t = max(0.0, min(1.0, (mx - x0) / max(1.0, x1 - x0)))
                    _apply_slider(context, win, sess, key, vmin + t * (vmax - vmin))
                    self._drag = (key, x0, x1, vmin, vmax)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if kind == 'BTN':
                    sess['pressed_key'] = key
                    area.tag_redraw()
                    if key in {'OPTIONS', 'SAVE'}:
                        self._exec_btn(context, win, sess, area, reg, key)
                        sess['pressed_key'] = None
                        area.tag_redraw()
                    else:
                        self._pressed_btn = (key, x0, y0, x1, y1)
                    return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}


_TOOL_HDR_ORIG = None


def _ensure_img_tool_header_guard():
    global _TOOL_HDR_ORIG
    if _TOOL_HDR_ORIG is not None:
        return
    try:
        from bl_ui.space_image import IMAGE_HT_tool_header
        orig = IMAGE_HT_tool_header.draw

        def _guarded(self, context):
            if context.screen and context.screen.get(PREVIEW_FLAG):
                return
            orig(self, context)

        _TOOL_HDR_ORIG = (IMAGE_HT_tool_header, orig)
        IMAGE_HT_tool_header.draw = _guarded
    except Exception:
        pass


def attach(window, image_size, pass_name='', hwnd=None, matte_bg=False):
    """Skin a floating IMAGE_EDITOR Render Preview window with Softimage 2015 chrome."""
    if window is None or not window.screen or not window.screen.areas:
        return
    _ensure_img_tool_header_guard()
    screen = window.screen
    area = screen.areas[0]
    sp = area.spaces.active
    # Hide ALL Blender Image Editor UI chrome, tool header, gizmos, and render-info text
    for attr in (
        'show_region_header', 'show_region_tool_header', 'show_region_toolbar',
        'show_region_ui', 'show_region_hud', 'show_gizmo', 'show_gizmo_navigate',
    ):
        try:
            setattr(sp, attr, False)
        except (AttributeError, TypeError):
            pass
    if hasattr(sp, 'overlay'):
        for attr in ('show_text_info', 'show_overlays'):
            try:
                setattr(sp.overlay, attr, False)
            except (AttributeError, TypeError):
                pass
    # Deferred pass in case SpaceImageEditor resets tool_header after area.type switch
    def _enforce_hidden():
        if window in bpy.context.window_manager.windows[:] and area in window.screen.areas[:]:
            s2 = area.spaces.active
            for a2 in ('show_region_header', 'show_region_tool_header', 'show_region_toolbar', 'show_region_ui', 'show_region_hud', 'show_gizmo', 'show_gizmo_navigate'):
                try:
                    setattr(s2, a2, False)
                except (AttributeError, TypeError):
                    pass
            area.tag_redraw()
        return None
    bpy.app.timers.register(_enforce_hidden, first_interval=0.05)

    screen[PREVIEW_FLAG] = True
    screen['openxsi_pass_switch_exempt'] = True
    wptr = window.as_pointer()
    SESSIONS[wptr] = {
        'win_ptr': wptr,
        'hwnd': hwnd,
        'image_size': tuple(image_size),
        'pass_name': pass_name or (bpy.context.scene.openxsi_pass_active if bpy.context.scene else 'Preview'),
        'zoom_pct': 100.0,
        'locked': False,
        'autofit': True,
        'matte_bg': bool(matte_bg),
        'hover_key': None,
        'pressed_key': None,
        'rendering': False,
        'progress': 0.0,
        'status': '',
    }
    _update_caption(window, SESSIONS[wptr])

    reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if reg is not None and not bpy.app.background:
        with bpy.context.temp_override(window=window, area=area, region=reg):
            bpy.ops.openxsi.render_preview_ui('INVOKE_DEFAULT')
    area.tag_redraw()
    _redraw_toolbars(bpy.context)


def is_locked(window):
    if window is None:
        return True
    sess = SESSIONS.get(window.as_pointer())
    return bool(sess.get('locked')) if sess else True


def set_session_progress(window, progress, status, rendering=True):
    if window is None:
        return
    sess = SESSIONS.get(window.as_pointer())
    if sess is None:
        return
    sess['rendering'] = bool(rendering)
    sess['progress'] = max(0.0, min(1.0, float(progress)))
    sess['status'] = status
    if window.screen and window.screen.areas:
        window.screen.areas[0].tag_redraw()


def set_session_status(window, status):
    if window is None:
        return
    sess = SESSIONS.get(window.as_pointer())
    if sess is None:
        return
    if sess.get('status') != status:
        sess['status'] = status
        if window.screen and window.screen.areas:
            window.screen.areas[0].tag_redraw()


def update_session_image(window, image, image_size, status='', rendering=False, progress=0.0):
    if window is None or not window.screen or not window.screen.areas:
        return
    area = window.screen.areas[0]
    sp = area.spaces.active
    if image is not None:
        sp.image = image
    sess = SESSIONS.get(window.as_pointer())
    if sess is not None:
        sess['image_size'] = tuple(image_size)
        sess['_px_cache'] = None
        sess['status'] = status
        sess['rendering'] = bool(rendering)
        sess['progress'] = max(0.0, min(1.0, float(progress)))
        _update_caption(window, sess)
    reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if reg is not None and (sess is None or sess.get('autofit', True)):
        try:
            with bpy.context.temp_override(window=window, area=area, region=reg):
                if bpy.ops.image.view_all.poll():
                    bpy.ops.image.view_all(fit_view=True)
        except Exception:
            pass
    area.tag_redraw()
    _redraw_toolbars(bpy.context)


def set_hwnd(window, hwnd):
    if window is None:
        return
    sess = SESSIONS.get(window.as_pointer())
    if sess is not None:
        sess['hwnd'] = hwnd
        _update_caption(window, sess)
    if hwnd and sys.platform == 'win32':
        try:
            import window_chrome
            c, w, user, dwm, _ = window_chrome._api()
            for attr, val in ((35, 0x00826E5B), (36, 0x00FFFFFF)):
                target = w.DWORD(val)
                dwm.DwmSetWindowAttribute(hwnd, attr, c.byref(target), c.sizeof(target))
            if hasattr(window_chrome, '_apply_window_icon'):
                window_chrome._apply_window_icon(user, hwnd, int(hwnd))
        except Exception:
            pass


_CLASSES = (
    OPENXSI_OT_render_preview_save,
    OPENXSI_MT_render_preview_options,
    OPENXSI_OT_render_preview_action,
    OPENXSI_OT_render_preview_ui,
)


@bpy.app.handlers.persistent
def _on_load_pre(_filepath=None):
    try:
        import render_preview as rp
        rp.cancel_active_preview()
    except Exception:
        pass
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()


@bpy.app.handlers.persistent
def _on_depsgraph_update(scene, depsgraph):
    if not SESSIONS:
        return
    try:
        import render_preview as rp
        rp.on_depsgraph_update(scene, depsgraph)
    except Exception:
        pass


def register():
    global DRAW_HANDLE
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceImageEditor.draw_handler_add(_draw_preview_chrome, (), 'WINDOW', 'POST_PIXEL')
    if _on_load_pre not in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.append(_on_load_pre)
    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)


def unregister():
    global DRAW_HANDLE, _TOOL_HDR_ORIG
    if _on_load_pre in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_on_load_pre)
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)
    if _TOOL_HDR_ORIG is not None:
        cls, orig = _TOOL_HDR_ORIG
        cls.draw = orig
        _TOOL_HDR_ORIG = None
    if DRAW_HANDLE is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
