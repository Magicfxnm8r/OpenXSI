"""Authentic Softimage 2015 SP2 PPG Submenus.
Replaces remaining Blender-style PROPERTIES windows and invoke_props_dialog
popups across OpenXSI:
  1. Object / Explorer PPG (Kinematics, Visibility, Display, Approx / Modifiers)
  2. Render Preview Size PPG (5% - 100% scale with live resolution readout)
  3. Application : Play Control PPG (Options, Playback, Frame Rate)
  4. Softimage Text Input PPG (Rename Material, New Pass, Rename Pass, etc.)
"""
import math
import bpy

OBJ_FLAG = 'openxsi_softimage_object_ppg'
PREV_FLAG = 'openxsi_softimage_preview_scale_ppg'
PLAY_FLAG = 'openxsi_softimage_play_control_ppg'
PROMPT_FLAG = 'openxsi_softimage_prompt_ppg'
DEBUG_FLAG = 'openxsi_softimage_scene_debugger_ppg'

DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict
HITS = {}       # win_ptr -> Painter
MODALS = set()


def _close_win(win_ptr):
    win = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == win_ptr), None)
    SESSIONS.pop(win_ptr, None)
    HITS.pop(win_ptr, None)
    MODALS.discard(win_ptr)
    if win is not None:
        try:
            with bpy.context.temp_override(window=win):
                bpy.ops.wm.window_close()
        except RuntimeError:
            pass


def _tag_all(scene):
    for w in bpy.context.window_manager.windows:
        if w.scene == scene and w.screen:
            for a in w.screen.areas:
                a.tag_redraw()


def _notify_scene(scene):
    _tag_all(scene)
    try:
        import render_preview as rp
        rp.notify_scene_changed(scene)
    except Exception:
        pass


def _get_xsi_vec(obj, kind):
    """Read Position / Rotation (deg) / Scale in Softimage coordinates safely."""
    try:
        import object_pivot as opiv
        if getattr(obj, 'openxsi_pivot_active', True) and (opiv.has_pivot(obj) or opiv.has_comp(obj)):
            opiv._ensure_local_srt_synced(obj)
            attr = {'pos': 'openxsi_piv_loc_pos', 'rot': 'openxsi_piv_loc_rot', 'scl': 'openxsi_piv_loc_scl'}[kind]
            v = getattr(obj, attr)
            return [float(v[0]), float(v[1]), float(v[2])]
    except Exception:
        pass
    try:
        import coordinates as coords
        if kind == 'pos':
            v = coords.to_xsi(obj.location)
            return [float(v[0]), float(v[1]), float(v[2])]
        if kind == 'rot':
            if hasattr(obj, 'openxsi_rotation'):
                r = obj.openxsi_rotation
                return [math.degrees(float(r[0])), math.degrees(float(r[1])), math.degrees(float(r[2]))]
            e = obj.rotation_euler
            return [math.degrees(float(e.x)), math.degrees(float(e.y)), math.degrees(float(e.z))]
        if kind == 'scl':
            return [float(obj.scale[coords.scale_index(obj, i)]) for i in range(3)]
    except Exception:
        pass
    if kind == 'pos':
        return [float(obj.location.x), float(obj.location.y), float(obj.location.z)]
    if kind == 'rot':
        return [math.degrees(float(obj.rotation_euler.x)), math.degrees(float(obj.rotation_euler.y)), math.degrees(float(obj.rotation_euler.z))]
    return [float(obj.scale.x), float(obj.scale.y), float(obj.scale.z)]


def _set_xsi_vec(obj, kind, idx, val):
    try:
        import object_pivot as opiv
        if getattr(obj, 'openxsi_pivot_active', True) and (opiv.has_pivot(obj) or opiv.has_comp(obj)):
            opiv.set_local_transform_around_pivot(obj, kind, idx, val)
            return
    except Exception:
        pass
    try:
        import coordinates as coords
        if kind == 'pos' and hasattr(obj, 'openxsi_position'):
            v = list(obj.openxsi_position)
            v[idx] = float(val)
            obj.openxsi_position = v
            return
        if kind == 'rot' and hasattr(obj, 'openxsi_rotation'):
            v = list(obj.openxsi_rotation)
            v[idx] = math.radians(float(val))
            obj.openxsi_rotation = v
            return
        if kind == 'scl':
            obj.scale[coords.scale_index(obj, idx)] = float(val)
            return
    except Exception:
        pass
    if kind == 'pos':
        obj.location[idx] = float(val)
    elif kind == 'rot':
        obj.rotation_euler[idx] = math.radians(float(val))
    else:
        obj.scale[idx] = float(val)


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def _draw_all():
    context = bpy.context
    if not context.screen or not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    kind = sess.get('kind')
    if kind == 'OBJECT' and context.screen.get(OBJ_FLAG):
        _draw_object_ppg(context, wptr, sess)
    elif kind == 'PREVIEW_SCALE' and context.screen.get(PREV_FLAG):
        _draw_preview_scale_ppg(context, wptr, sess)
    elif kind == 'PLAY_CONTROL' and context.screen.get(PLAY_FLAG):
        _draw_play_control_ppg(context, wptr, sess)
    elif kind == 'PROMPT' and context.screen.get(PROMPT_FLAG):
        _draw_prompt_ppg(context, wptr, sess)
    elif kind == 'DEBUGGER' and context.screen.get(DEBUG_FLAG):
        _draw_scene_debugger_ppg(context, wptr, sess)


def _draw_object_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    obj = context.scene.objects.get(sess.get('obj_name', ''))
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='property-editors')
    tabs = [
        ('KINEMATICS', 'Kinematics'),
        ('PIVOT', 'Pivot'),
        ('VISIBILITY', 'Visibility'),
        ('DISPLAY', 'Display'),
        ('APPROX', 'Approx / Mods'),
    ]
    cur_tab = sess.get('tab', 'KINEMATICS')
    p.tabs(28, tabs, cur_tab)
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 96.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    if obj is None:
        p.text(14, 62, 'Object no longer exists in scene.', size=10.5, color=ppg.COLORS['ink'])
        p.button(lw - 68, lh - 26, 60, 20, 'CLOSE', 'Close')
        HITS[wptr] = p
        return

    y = 56.0
    # Softimage Name capsule
    p.text(ix, y + 3, 'Name', size=10.2, color=ppg.COLORS['ink'])
    p.dots(ix + 38, bx - 4, y + 10)
    nm_txt = (eb + '|') if ek == 'OBJ_NAME' else obj.name
    p.capsule(bx, y + 1, iw - (bx - ix), 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
    p.text(bx + 7, y + 3, nm_txt[:34], size=10.0, color=ppg.COLORS['entry_dark_ink'])
    p.hits.append(('EDIT_TEXT', 'OBJ_NAME', bx, y + 1, ix + iw, y + 18, obj.name))
    y += 24.0

    if cur_tab == 'KINEMATICS':
        pos = _get_xsi_vec(obj, 'pos')
        rot = _get_xsi_vec(obj, 'rot')
        scl = _get_xsi_vec(obj, 'scl')
        # Local Transform group
        p.group(gx, y, gw, 212.0, 'Local Transform')
        ry = y + 16.0
        for g_lbl, g_kind, vals, lo, hi, fmt in (
            ('Position', 'pos', pos, -100.0, 100.0, '{:.3f}'),
            ('Rotation', 'rot', rot, -180.0, 180.0, '{:.2f}'),
            ('Scaling', 'scl', scl, 0.01, 10.0, '{:.3f}'),
        ):
            for ai, ax in enumerate(('X', 'Y', 'Z')):
                k = f'XFORM:{g_kind}:{ai}'
                p.slider(
                    ix, ry, iw, k, f'{g_lbl} {ax}', vals[ai], lo, hi,
                    fmt=fmt, box_x=bx, val_w=54.0,
                    editing=(ek == k), edit_text=eb, dot=True,
                )
                ry += 21.0
            ry += 2.0
        y += 218.0
        # Global Transform readout
        p.group(gx, y, gw, 78.0, 'Global Transform (World)')
        loc_w, rot_w, scl_w = obj.matrix_world.decompose()
        try:
            import coordinates as coords
            gl = coords.to_xsi(loc_w)
            gr = coords.matrix_rotation_xsi(obj, rot_w.to_matrix()).to_euler()
            gs = coords.scale_xsi(scl_w, obj)
            g_pos = (gl[0], gl[1], gl[2])
            g_rot = (math.degrees(gr[0]), math.degrees(gr[1]), math.degrees(gr[2]))
            g_scl = (gs[0], gs[1], gs[2])
        except Exception:
            ge = rot_w.to_euler()
            g_pos = (loc_w.x, loc_w.y, loc_w.z)
            g_rot = (math.degrees(ge.x), math.degrees(ge.y), math.degrees(ge.z))
            g_scl = (scl_w.x, scl_w.y, scl_w.z)
        ry = y + 16.0
        for glbl, gv in (('Pos', g_pos), ('Rot', g_rot), ('Scl', g_scl)):
            p.text(ix, ry + 2, f'{glbl}:  X {gv[0]:.3f}   Y {gv[1]:.3f}   Z {gv[2]:.3f}', size=9.8, color=ppg.COLORS['ink'])
            ry += 18.0

    elif cur_tab == 'PIVOT':
        p_act = bool(getattr(obj, 'openxsi_pivot_active', True))
        p_cmp = bool(getattr(obj, 'openxsi_pivot_comp_active', True))
        p_pos = tuple(getattr(obj, 'openxsi_pivot_pos', (0.0, 0.0, 0.0)))
        p_rot = tuple(getattr(obj, 'openxsi_pivot_rot', (0.0, 0.0, 0.0)))
        p_scl = tuple(getattr(obj, 'openxsi_pivot_scl', (1.0, 1.0, 1.0)))
        c_pos = tuple(getattr(obj, 'openxsi_pivot_comp_pos', (0.0, 0.0, 0.0)))
        c_rot = tuple(getattr(obj, 'openxsi_pivot_comp_rot', (0.0, 0.0, 0.0)))
        c_scl = tuple(getattr(obj, 'openxsi_pivot_comp_scl', (1.0, 1.0, 1.0)))

        # Pivot Control
        p.group(gx, y, gw, 64.0, 'Pivot Control')
        ry = y + 16.0
        half = iw * 0.5 - 4.0
        p.checkbox_right(ix, ry, half, 'PIV:ACTIVE', 'Active', p_act)
        p.checkbox_right(ix + half + 8.0, ry, half, 'PIV:COMP', 'Compensate Pivot', p_cmp)
        ry += 22.0
        p.button(ix, ry, half, 19.0, 'PIV_RESET', 'Reset Pivot')
        p.button(ix + half + 8.0, ry, half, 19.0, 'PIV_CURSOR', 'Set to 3D Cursor')
        y += 70.0

        # Pivot Transform sliders (Y-up Softimage)
        p.group(gx, y, gw, 198.0, 'Pivot Transform')
        ry = y + 16.0
        for g_lbl, g_kind, vals, lo, hi, fmt in (
            ('Pivot Pos', 'pos', p_pos, -100.0, 100.0, '{:.3f}'),
            ('Pivot Rot', 'rot', p_rot, -180.0, 180.0, '{:.2f}'),
            ('Pivot Scl', 'scl', p_scl, 0.01, 10.0, '{:.3f}'),
        ):
            for ai, ax in enumerate(('X', 'Y', 'Z')):
                k = f'PIV:{g_kind}:{ai}'
                p.slider(
                    ix, ry, iw, k, f'{g_lbl} {ax}', vals[ai], lo, hi,
                    fmt=fmt, box_x=bx, val_w=54.0,
                    editing=(ek == k), edit_text=eb, dot=True,
                )
                ry += 19.5
            ry += 1.5
        y += 204.0

        # Constant-interpolation Pivot Keying buttons (rolling-cube workflow)
        p.group(gx, y, gw, 44.0, 'Pivot Keying (Constant Interpolation)')
        bw = (iw - 12.0) / 4.0
        for i_k, (kb, kl) in enumerate((('PIV_KEY_POS', 'Key Pos'), ('PIV_KEY_ROT', 'Key Rot'), ('PIV_KEY_SCL', 'Key Scl'), ('PIV_KEY_ALL', 'Key All'))):
            p.button(ix + i_k * (bw + 4.0), y + 17.0, bw, 19.0, kb, kl)
        y += 50.0

        # Read-only Compensation readout
        p.group(gx, y, gw, 68.0, 'Pivot Compensation (Auto-Computed)')
        ry = y + 15.0
        for clbl, cv in (('Comp Pos', c_pos), ('Comp Rot', c_rot), ('Comp Scl', c_scl)):
            p.text(ix, ry + 1, f'{clbl}:  {cv[0]:.3f},  {cv[1]:.3f},  {cv[2]:.3f}', size=9.2, color=ppg.COLORS['muted'])
            ry += 16.0

    elif cur_tab == 'VISIBILITY':
        p.group(gx, y, gw, 114.0, 'Visibility')
        ry = y + 18.0
        view_vis = not (obj.hide_viewport or obj.hide_get(view_layer=context.view_layer))
        rend_vis = not obj.hide_render
        sel_vis = not obj.hide_select
        p.checkbox_right(ix, ry, iw, 'VIS:VIEW', 'View Visibility', view_vis)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'VIS:RENDER', 'Render Visibility', rend_vis)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'VIS:SELECT', 'Selectability', sel_vis)
        ry += 24.0
        if obj.type == 'MESH':
            p.checkbox_right(ix, ry, iw, 'VIS:SHADOW', 'Shadow Catcher (Cycles)', bool(getattr(obj, 'is_shadow_catcher', False)))

    elif cur_tab == 'DISPLAY':
        p.group(gx, y, gw, 134.0, 'Display Properties')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DISP:TYPE', 'Display Type', str(obj.display_type), box_x=bx)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'DISP:NAME', 'Show Object Name', bool(obj.show_name))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'DISP:WIRE', 'Show Wireframe Overlay', bool(obj.show_wire))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'DISP:FRONT', 'Display In Front', bool(obj.show_in_front))
        ry += 24.0
        if obj.type == 'MESH':
            p.text(ix, ry + 2, f'Mesh: {len(obj.data.vertices):,} pts  |  {len(obj.data.polygons):,} polys', size=9.6, color=ppg.COLORS['muted'])

    elif cur_tab == 'APPROX':
        mods = list(obj.modifiers)
        gh = max(84.0, min(250.0, 26.0 + max(1, len(mods)) * 24.0))
        p.group(gx, y, gw, gh, 'Geometry Approximation / Modifiers')
        ry = y + 18.0
        if not mods:
            p.text(ix, ry + 2, 'No modifiers on this object.', size=10.0, color=ppg.COLORS['muted'])
        else:
            for mod in mods[:9]:
                p.text(ix, ry + 2, f'{mod.name} ({mod.type})'[:28], size=9.8, color=ppg.COLORS['ink'])
                p.button(ix + iw - 92, ry, 42, 18, f'MODVP:{mod.name}', 'View', active=bool(mod.show_viewport))
                p.button(ix + iw - 46, ry, 44, 18, f'MODRN:{mod.name}', 'Rend', active=bool(mod.show_render))
                ry += 22.0
        y += gh + 8.0
        sub = next((m for m in mods if m.type == 'SUBSURF'), None)
        if sub is not None:
            p.group(gx, y, gw, 74.0, 'Subdivision Levels')
            ry = y + 18.0
            k1 = f'SUBLV:{sub.name}:levels'
            p.slider(ix, ry, iw, k1, 'OGL Level', float(sub.levels), 0.0, 5.0, fmt='{:.0f}', box_x=bx, val_w=42.0, editing=(ek == k1), edit_text=eb)
            ry += 24.0
            k2 = f'SUBLV:{sub.name}:render_levels'
            p.slider(ix, ry, iw, k2, 'Render Level', float(sub.render_levels), 0.0, 5.0, fmt='{:.0f}', box_x=bx, val_w=42.0, editing=(ek == k2), edit_text=eb)

    # Footer bar
    p.box(0, lh - 28, lw, 28, ppg.COLORS['toolbar'])
    p.box(0, lh - 28, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 68, lh - 24, 60, 20, 'CLOSE', 'Close')

    # Popup for Display Type
    pop = sess.get('popup')
    if pop:
        pop_kind, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        p.border_round(px, py, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        for idx, opt in enumerate(opts):
            oy = py + 2 + idx * 19
            is_cur = (str(obj.display_type) == opt)
            if is_cur:
                p.box(px + 2, oy, pw - 4, 18, ppg.COLORS['tab_active'])
                p.text(px + 6, oy + 2, opt, size=10.0, color=ppg.COLORS['ink'], bold=True)
            else:
                p.text(px + 6, oy + 2, opt, size=10.0, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pop_kind}:{idx}', px, oy, px + pw, oy + 19, (pop_kind, opt)))

    HITS[wptr] = p


def _draw_preview_scale_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    import render_preview as rp
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='render-region')
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    pct = max(5, min(100, int(sess.get('scale_percent', 50))))
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    p.group(gx, 32.0, gw, 106.0, 'Render Preview Size')
    p.slider(
        ix, 50.0, iw, 'PREV_PCT', 'Preview Size (%)', float(pct), 5.0, 100.0,
        fmt='{:.0f}', box_x=ix + 114.0, val_w=46.0, editing=(ek == 'PREV_PCT'), edit_text=eb, dot=False,
    )
    # Quick Softimage preset buttons
    bx = ix
    for pval in (25, 50, 75, 100):
        p.button(bx, 76.0, 56.0, 19.0, f'PCT_PRESET:{pval}', f'{pval}%', active=(pct == pval))
        bx += 60.0
    pw, ph, full_w, full_h, c_pct = rp.preview_dimensions(context.scene, pct)
    p.text(ix, 108.0, f'Output: {pw} x {ph}   ({c_pct}% of {full_w} x {full_h})', size=10.0, color=ppg.COLORS['ink'], bold=True)

    p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
    p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 178, lh - 25, 104, 21, 'PREV_GO', 'Render Preview')
    p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Cancel')
    HITS[wptr] = p


def _draw_play_control_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    sc = context.scene
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='playback-timeline')
    tabs = [('OPTIONS', 'Options'), ('PLAYBACK', 'Playback')]
    cur_tab = sess.get('tab', 'OPTIONS')
    p.tabs(28, tabs, cur_tab)
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 114.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    y = 56.0
    if cur_tab == 'OPTIONS':
        p.group(gx, y, gw, 160.0, 'Scene Time / Timing')
        ry = y + 18.0
        for k, lbl, val, lo, hi in (
            ('PC:frame_start', 'Frame In', float(sc.frame_start), -1000.0, 10000.0),
            ('PC:frame_end', 'Frame Out', float(sc.frame_end), -1000.0, 10000.0),
            ('PC:frame_current', 'Current Frame', float(sc.frame_current), float(sc.frame_start), float(max(sc.frame_start + 1, sc.frame_end))),
            ('PC:frame_step', 'Frame Step', float(sc.frame_step), 1.0, 20.0),
        ):
            p.slider(ix, ry, iw, k, lbl, val, lo, hi, fmt='{:.0f}', box_x=bx, val_w=54.0, editing=(ek == k), edit_text=eb, dot=False)
            ry += 23.0
        p.checkbox_right(ix, ry, iw, 'PC:LOOP', 'Loop Preview Range', bool(sc.use_preview_range))
        ry += 22.0
        p.slider(ix, ry, iw, 'PC:frame_preview_start', 'Loop In', float(sc.frame_preview_start), -1000.0, 10000.0, fmt='{:.0f}', box_x=bx, val_w=54.0, editing=(ek == 'PC:frame_preview_start'), edit_text=eb, enabled=bool(sc.use_preview_range), dot=False)
        y += 168.0

        p.group(gx, y, gw, 84.0, 'Frame Rate')
        ry = y + 18.0
        cur_fps = float(sc.render.fps) / max(0.001, float(sc.render.fps_base))
        p.slider(ix, ry, iw, 'PC:fps', 'Frame Rate (fps)', cur_fps, 1.0, 120.0, fmt='{:.2f}', box_x=bx, val_w=54.0, editing=(ek == 'PC:fps'), edit_text=eb, dot=False)
        ry += 26.0
        fx = ix
        for flbl, fval, fbase in (('24', 24, 1.0), ('25', 25, 1.0), ('29.97', 30, 1.001), ('30', 30, 1.0), ('60', 60, 1.0)):
            p.button(fx, ry, 52.0, 19.0, f'FPS:{fval}:{fbase}', flbl, active=(abs(cur_fps - (fval / fbase)) < 0.015))
            fx += 56.0
    else:
        p.group(gx, y, gw, 118.0, 'Transport & Sync')
        ry = y + 20.0
        tx = ix
        for act, lbl in (('FIRST', '|<'), ('PREV', '<'), ('PLAY', 'Play / Stop'), ('NEXT', '>'), ('LAST', '>|')):
            bw = 86.0 if act == 'PLAY' else 40.0
            p.button(tx, ry, bw, 22.0, f'TRANS:{act}', lbl)
            tx += bw + 5.0
        ry += 32.0
        p.checkbox_right(ix, ry, iw, 'PC:SYNC', 'Drop Frames (Real-Time Sync)', sc.sync_mode == 'FRAME_DROP')
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'PC:AUDIO', 'Audio Scrubbing', bool(sc.use_audio_scrub))

    p.box(0, lh - 28, lw, 28, ppg.COLORS['toolbar'])
    p.box(0, lh - 28, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 68, lh - 24, 60, 20, 'CLOSE', 'Close')
    HITS[wptr] = p


def _draw_prompt_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic=sess.get('group_title', 'property-editors'))
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    p.group(gx, 32.0, gw, 62.0, sess.get('group_title', 'Input'))
    lbl = sess.get('field_label', 'Name')
    bx = ix + max(64.0, p._text_w(lbl, size=10.2) + 14.0)
    p.text(ix, 55.0, lbl, size=10.2, color=ppg.COLORS['ink'])
    p.dots(ix + p._text_w(lbl, size=10.2) + 4, bx - 4, 62.0)
    val_txt = sess.get('edit_buf', '') + '|'
    p.capsule(bx, 52.0, max(60.0, ix + iw - bx), 19.0, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
    p.text(bx + 7, 55.0, val_txt[-34:], size=10.2, color=ppg.COLORS['entry_dark_ink'])

    p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
    p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 134, lh - 25, 60, 21, 'PROMPT_OK', sess.get('ok_label', 'OK'))
    p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Cancel')
    HITS[wptr] = p


def _draw_scene_debugger_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    sc = context.scene
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='xsi-explorer')
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0

    objs = list(sc.objects)
    meshes = [o for o in objs if o.type == 'MESH' and o.data]
    total_verts = sum(len(o.data.vertices) for o in meshes)
    total_polys = sum(len(o.data.polygons) for o in meshes)
    lights = sum(1 for o in objs if o.type == 'LIGHT')
    cams = sum(1 for o in objs if o.type == 'CAMERA')
    missing_imgs = sum(1 for im in bpy.data.images if im.source == 'FILE' and not im.packed_file and im.size[0] == 0)

    p.group(gx, 32.0, gw, 126.0, 'Scene Statistics')
    ry = 50.0
    for lbl, val in (
        ('Scene / Active Pass', f'{sc.name}  ({context.view_layer.name})'),
        ('Objects', f'{len(objs)} total  ({len(meshes)} meshes, {lights} lights, {cams} cams)'),
        ('Geometry', f'{total_verts:,} points  |  {total_polys:,} polygons'),
        ('Materials / Images', f'{len(bpy.data.materials)} materials  |  {len(bpy.data.images)} images ({missing_imgs} unlinked)'),
        ('Render Resolution', f'{sc.render.resolution_x} x {sc.render.resolution_y} ({sc.render.resolution_percentage}%)  |  {sc.render.engine}'),
    ):
        p.text(ix, ry, f'{lbl}:', size=10.0, bold=True, color=ppg.COLORS['ink'])
        p.text(ix + 122, ry, val[:52], size=10.0, color=ppg.COLORS['ink'])
        ry += 20.0

    p.group(gx, 166.0, gw, 82.0, 'Performance & Memory')
    ry = 184.0
    try:
        stat_str = bpy.context.scene.statistics(context.view_layer)
        mem_part = next((tok.strip() for tok in stat_str.split('|') if 'Mem' in tok), 'Memory: N/A')
    except Exception:
        mem_part = 'Memory: N/A'
    if not mem_part.lower().startswith('mem'):
        mem_part = f'Memory: {mem_part}'
    p.text(ix, ry, mem_part, size=10.0, color=ppg.COLORS['ink'])
    ry += 20.0
    p.text(ix, ry, f'Open Windows:  {len(context.window_manager.windows)}   |   Frame:  {sc.frame_current} / {sc.frame_end}', size=10.0, color=ppg.COLORS['ink'])
    ry += 20.0
    p.text(ix, ry, f'Cycles Device:  {sc.cycles.device}  ({sc.cycles.samples} samples)', size=10.0, color=ppg.COLORS['ink'])

    p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
    p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
    p.button(8, lh - 25, 118, 21, 'DBG_PURGE', 'Purge Orphan Data')
    p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Close')
    HITS[wptr] = p


# ---------------------------------------------------------------------------
# Modal Operator
# ---------------------------------------------------------------------------
class OPENXSI_OT_softimage_submenus_modal(bpy.types.Operator):
    bl_idname = 'openxsi.softimage_submenus_modal'
    bl_label = 'Softimage Submenus PPG Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, _event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in MODALS:
            return {'CANCELLED'}
        MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        sess = SESSIONS.get(self.win_ptr)
        if win is None or sess is None or not win.screen:
            import softimage_ppg as ppg
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        skind = sess.get('kind')
        sc = context.scene

        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _commit_edit():
            ek = sess.get('edit_key')
            eb = (sess.get('edit_buf') or '').strip()
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if not ek or not eb:
                return
            if skind == 'OBJECT':
                obj = sc.objects.get(sess.get('obj_name', ''))
                if obj is None:
                    return
                if ek == 'OBJ_NAME':
                    obj.name = eb
                    sess['obj_name'] = obj.name
                    win.screen['openxsi_ppg_title'] = f'{obj.name} : Properties'
                    _tag_all(sc)
                    return
                try:
                    v = float(eb)
                    if ek.startswith('XFORM:'):
                        _, gk, ai = ek.split(':')
                        _set_xsi_vec(obj, gk, int(ai), v)
                        _notify_scene(sc)
                    elif ek.startswith('PIV:'):
                        _, gk, ai = ek.split(':')
                        import object_pivot as opiv
                        cur = list(getattr(obj, f'openxsi_pivot_{gk}'))
                        cur[int(ai)] = v
                        opiv.set_pivot_pose(obj, **{gk: cur})
                        _notify_scene(sc)
                    elif ek.startswith('SUBLV:'):
                        _, mnm, attr = ek.split(':')
                        m = obj.modifiers.get(mnm)
                        if m:
                            setattr(m, attr, max(0, min(6, int(round(v)))))
                            _notify_scene(sc)
                except ValueError:
                    pass
            elif skind == 'PREVIEW_SCALE':
                try:
                    sess['scale_percent'] = max(5, min(100, int(round(float(eb)))))
                except ValueError:
                    pass
            elif skind == 'PLAY_CONTROL':
                try:
                    v = float(eb)
                    if ek == 'PC:fps':
                        sc.render.fps = max(1, min(120, int(round(v))))
                        sc.render.fps_base = 1.0
                    elif ek.startswith('PC:'):
                        attr = ek[3:]
                        setattr(sc, attr, int(round(v)))
                    _tag_all(sc)
                except ValueError:
                    pass

        # Text prompt direct keyboard handling
        if skind == 'PROMPT' and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                val = (sess.get('edit_buf') or '').strip()
                cb = sess.get('callback')
                _close_win(self.win_ptr)
                if cb and val:
                    bpy.app.timers.register(lambda: (cb(val), None)[1], first_interval=0.02)
                return {'FINISHED'}
            if event.type == 'ESC':
                _close_win(self.win_ptr)
                return {'FINISHED'}
            if event.type == 'BACK_SPACE':
                sess['edit_buf'] = sess.get('edit_buf', '')[:-1]
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                sess['edit_buf'] = sess.get('edit_buf', '') + event.unicode
                area.tag_redraw()
                return {'RUNNING_MODAL'}

        # Preview scale quick Enter / Esc
        if skind == 'PREVIEW_SCALE' and not sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                pct = max(5, min(100, int(sess.get('scale_percent', 50))))
                act = sess.get('action', 'AUTO')
                _close_win(self.win_ptr)
                _launch_preview_with_scale(act, pct)
                return {'FINISHED'}
            if event.type == 'ESC':
                _close_win(self.win_ptr)
                return {'FINISHED'}

        if self.drag:
            key_d, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    if event.shift:
                        dx = (event.mouse_x - getattr(self, '_drag_last_x', event.mouse_x)) / max(1.0, p.s * (x1 - x0))
                        base_t = getattr(self, '_drag_t', max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0))))
                        t = max(0.0, min(1.0, base_t + dx * 0.1))
                    else:
                        t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    self._drag_last_x = event.mouse_x
                    self._drag_t = t
                    val = vmin + t * (vmax - vmin)
                    if skind == 'OBJECT':
                        obj = sc.objects.get(sess.get('obj_name', ''))
                        if obj:
                            if key_d.startswith('XFORM:'):
                                _, gk, ai = key_d.split(':')
                                _set_xsi_vec(obj, gk, int(ai), val)
                                _notify_scene(sc)
                            elif key_d.startswith('PIV:'):
                                _, gk, ai = key_d.split(':')
                                import object_pivot as opiv
                                cur = list(getattr(obj, f'openxsi_pivot_{gk}'))
                                cur[int(ai)] = val
                                opiv.set_pivot_pose(obj, **{gk: cur})
                                _notify_scene(sc)
                            elif key_d.startswith('SUBLV:'):
                                _, mnm, attr = key_d.split(':')
                                m = obj.modifiers.get(mnm)
                                if m:
                                    setattr(m, attr, max(0, min(6, int(round(val)))))
                                    _notify_scene(sc)
                    elif skind == 'PREVIEW_SCALE':
                        sess['scale_percent'] = max(5, min(100, int(round(val))))
                    elif skind == 'PLAY_CONTROL':
                        if key_d == 'PC:fps':
                            sc.render.fps = max(1, min(120, int(round(val))))
                            sc.render.fps_base = 1.0
                        elif key_d.startswith('PC:'):
                            setattr(sc, key_d[3:], int(round(val)))
                        _tag_all(sc)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type == 'TAB':
                cur_ek = sess.get('edit_key')
                _commit_edit()
                p = HITS.get(self.win_ptr)
                if p:
                    fields = [h for h in p.hits if h[0] == 'SLIDER_VAL']
                    idx_f = next((i for i, h in enumerate(fields) if h[1] == cur_ek), -1)
                    if fields and idx_f >= 0:
                        nxt = fields[(idx_f + (-1 if event.shift else 1)) % len(fields)]
                        sess['edit_key'] = nxt[1]
                        sess['edit_buf'] = f'{nxt[6][2]:g}'
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit()
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'ESC':
                sess['edit_key'] = None
                sess['edit_buf'] = ''
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                sess['edit_buf'] = sess.get('edit_buf', '')[:-1]
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                sess['edit_buf'] = sess.get('edit_buf', '') + event.unicode
                area.tag_redraw()
                return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS' and sess.get('popup'):
            sess['popup'] = None
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                if sess.get('popup'):
                    sess['popup'] = None
                    area.tag_redraw()
                if sess.get('edit_key'):
                    _commit_edit()
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind in {'SLIDER_VAL', 'EDIT_TEXT'} and key == sess['edit_key']):
                _commit_edit()
            if kind == 'POP_OPT':
                pop_kind, opt_val = meta
                if pop_kind == 'DISP_TYPE':
                    obj = sc.objects.get(sess.get('obj_name', ''))
                    if obj:
                        obj.display_type = opt_val
                        _tag_all(sc)
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if sess.get('popup'):
                sess['popup'] = None
            if kind == 'TAB':
                sess['tab'] = key
            elif kind == 'EDIT_TEXT':
                sess['edit_key'] = key
                sess['edit_buf'] = str(meta or '')
            elif kind == 'SLIDER_VAL':
                _, _, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                self._drag_last_x = event.mouse_x
                self._drag_t = t
                val = vmin + t * (vmax - vmin)
                self.drag = (key, x0, x1, vmin, vmax)
                if skind == 'OBJECT':
                    obj = sc.objects.get(sess.get('obj_name', ''))
                    if obj:
                        if key.startswith('XFORM:'):
                            _, gk, ai = key.split(':')
                            _set_xsi_vec(obj, gk, int(ai), val)
                            _notify_scene(sc)
                        elif key.startswith('PIV:'):
                            _, gk, ai = key.split(':')
                            import object_pivot as opiv
                            cur = list(getattr(obj, f'openxsi_pivot_{gk}'))
                            cur[int(ai)] = val
                            opiv.set_pivot_pose(obj, **{gk: cur})
                            _notify_scene(sc)
                        elif key.startswith('SUBLV:'):
                            _, mnm, attr = key.split(':')
                            m = obj.modifiers.get(mnm)
                            if m:
                                setattr(m, attr, max(0, min(6, int(round(val)))))
                                _notify_scene(sc)
                elif skind == 'PREVIEW_SCALE':
                    sess['scale_percent'] = max(5, min(100, int(round(val))))
                elif skind == 'PLAY_CONTROL':
                    if key == 'PC:fps':
                        sc.render.fps = max(1, min(120, int(round(val))))
                        sc.render.fps_base = 1.0
                    elif key.startswith('PC:'):
                        setattr(sc, key[3:], int(round(val)))
                    _tag_all(sc)
            elif kind == 'CHOICE' and key == 'DISP:TYPE':
                sess['popup'] = ('DISP_TYPE', x0, y1 + 1, max(120.0, x1 - x0), ('TEXTURED', 'SOLID', 'WIRE', 'BOUNDS'))
            elif kind == 'CHECK':
                if skind == 'OBJECT':
                    obj = sc.objects.get(sess.get('obj_name', ''))
                    if obj:
                        if key == 'VIS:VIEW':
                            vis_now = not (obj.hide_viewport or obj.hide_get(view_layer=context.view_layer))
                            obj.hide_viewport = vis_now
                            obj.hide_set(vis_now, view_layer=context.view_layer)
                        elif key == 'VIS:RENDER':
                            obj.hide_render = not obj.hide_render
                        elif key == 'VIS:SELECT':
                            obj.hide_select = not obj.hide_select
                        elif key == 'VIS:SHADOW' and hasattr(obj, 'is_shadow_catcher'):
                            obj.is_shadow_catcher = not obj.is_shadow_catcher
                        elif key == 'DISP:NAME':
                            obj.show_name = not obj.show_name
                        elif key == 'DISP:WIRE':
                            obj.show_wire = not obj.show_wire
                        elif key == 'DISP:FRONT':
                            obj.show_in_front = not obj.show_in_front
                        elif key == 'PIV:ACTIVE':
                            __import__('object_pivot').set_pivot_active(obj, not obj.openxsi_pivot_active)
                        elif key == 'PIV:COMP':
                            obj.openxsi_pivot_comp_active = not obj.openxsi_pivot_comp_active
                        _notify_scene(sc)
                elif skind == 'PLAY_CONTROL':
                    if key == 'PC:LOOP':
                        sc.use_preview_range = not sc.use_preview_range
                    elif key == 'PC:SYNC':
                        sc.sync_mode = 'NONE' if sc.sync_mode == 'FRAME_DROP' else 'FRAME_DROP'
                    elif key == 'PC:AUDIO':
                        sc.use_audio_scrub = not sc.use_audio_scrub
                    _tag_all(sc)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if skind == 'OBJECT' and key.startswith('PIV_'):
                    obj = sc.objects.get(sess.get('obj_name', ''))
                    if obj:
                        import object_pivot as opiv
                        if key == 'PIV_RESET':
                            opiv.reset_pivot(obj)
                        elif key == 'PIV_CURSOR':
                            local_b = obj.matrix_world.inverted_safe() @ sc.cursor.location
                            opiv.set_pivot_pose(obj, pos=opiv._to_x_pos(local_b))
                            sc.openxsi_show_object_pivots = True
                        elif key.startswith('PIV_KEY_'):
                            opiv.key_pivot(obj, sc.frame_current, channels=key[8:])
                        _notify_scene(sc)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if key == 'DBG_PURGE':
                    try:
                        bpy.ops.outliner.orphans_purge(do_recursive=True)
                    except Exception:
                        pass
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if key == 'PROMPT_OK':
                    val = (sess.get('edit_buf') or '').strip()
                    cb = sess.get('callback')
                    _close_win(self.win_ptr)
                    if cb and val:
                        bpy.app.timers.register(lambda: (cb(val), None)[1], first_interval=0.02)
                    return {'FINISHED'}
                if key == 'PREV_GO':
                    pct = max(5, min(100, int(sess.get('scale_percent', 50))))
                    act = sess.get('action', 'AUTO')
                    _close_win(self.win_ptr)
                    _launch_preview_with_scale(act, pct)
                    return {'FINISHED'}
                if key.startswith('PCT_PRESET:'):
                    sess['scale_percent'] = int(key.split(':')[1])
                elif key.startswith('FPS:'):
                    _, fv, fb = key.split(':')
                    sc.render.fps = int(fv)
                    sc.render.fps_base = float(fb)
                    _tag_all(sc)
                elif key.startswith('TRANS:'):
                    act = key.split(':')[1]
                    if act == 'FIRST':
                        sc.frame_set(sc.frame_start)
                    elif act == 'LAST':
                        sc.frame_set(sc.frame_end)
                    elif act == 'PREV':
                        sc.frame_set(sc.frame_current - 1)
                    elif act == 'NEXT':
                        sc.frame_set(sc.frame_current + 1)
                    elif act == 'PLAY':
                        bpy.ops.screen.animation_play()
                    _tag_all(sc)
                elif key.startswith('MODVP:') or key.startswith('MODRN:'):
                    obj = sc.objects.get(sess.get('obj_name', ''))
                    if obj:
                        m = obj.modifiers.get(key[6:])
                        if m:
                            if key.startswith('MODVP:'):
                                m.show_viewport = not m.show_viewport
                            else:
                                m.show_render = not m.show_render
                            _notify_scene(sc)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def _launch_preview_with_scale(action, scale_percent):
    def _run():
        try:
            import render_preview as rp
            wm = bpy.context.window_manager
            win = next((w for w in wm.windows if w.screen and w.screen.get('openxsi_left_toolbar')), None) or (wm.windows[0] if wm.windows else None)
            if win is None:
                return None
            if hasattr(win.scene, 'openxsi_preview_percent'):
                win.scene.openxsi_preview_percent = max(5, min(100, int(scale_percent)))
            engine = action if action in rp.ENGINES else None
            area = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height, default=win.screen.areas[0])
            reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
            with bpy.context.temp_override(window=win, screen=win.screen, area=area, region=reg):
                rp.render_window(bpy.context, engine, preview=True, scale_percent=int(scale_percent))
        except Exception:
            import traceback
            traceback.print_exc()
        return None
    bpy.app.timers.register(_run, first_interval=0.04)


# ---------------------------------------------------------------------------
# Public Open Helpers
# ---------------------------------------------------------------------------
def _spawn(context, flag, title, width, height, sess_dict):
    import softimage_ppg as ppg
    win, screen = ppg.open_ppg_window(context, flag, title, width, height)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    SESSIONS[wptr] = sess_dict
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.softimage_submenus_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def open_object_ppg(context, obj, tab='KINEMATICS'):
    if obj is None:
        return {'CANCELLED'}
    if tab in {'Approximation', 'Geometry Approximation'}:
        return __import__('geom_approx_ppg').open_geom_approx_ppg(context, obj)
    tab_map = {
        'Kinematics': 'KINEMATICS', 'Local Transform': 'KINEMATICS', 'Global Transform': 'KINEMATICS', 'OBJECT': 'KINEMATICS',
        'Pivot': 'PIVOT', 'Object Pivot': 'PIVOT', 'PIVOT': 'PIVOT',
        'Visibility': 'VISIBILITY', 'Camera Visibility': 'VISIBILITY',
        'Display': 'DISPLAY',
        'Approximation': 'APPROX', 'Modifiers': 'APPROX', 'Geometry Approximation': 'APPROX',
    }
    norm_tab = tab_map.get(tab, tab if tab in {'KINEMATICS', 'PIVOT', 'VISIBILITY', 'DISPLAY', 'APPROX'} else 'KINEMATICS')
    return _spawn(
        context, OBJ_FLAG, f'{obj.name} : {norm_tab.title()}', 376, 512,
        {'kind': 'OBJECT', 'obj_name': obj.name, 'tab': norm_tab, 'popup': None, 'edit_key': None, 'edit_buf': ''},
    )


def open_preview_scale_ppg(context, action='AUTO'):
    cur = int(getattr(context.scene, 'openxsi_preview_percent', 50) or 50)
    return _spawn(
        context, PREV_FLAG, 'Render Preview Size', 330, 180,
        {'kind': 'PREVIEW_SCALE', 'action': action, 'scale_percent': max(5, min(100, cur)), 'popup': None, 'edit_key': None, 'edit_buf': ''},
    )


def open_play_control_ppg(context, tab='OPTIONS'):
    norm = 'PLAYBACK' if str(tab).upper() in {'PLAYBACK', 'UPDATE', 'AUDIO'} else 'OPTIONS'
    return _spawn(
        context, PLAY_FLAG, 'Application : Play Control', 376, 360,
        {'kind': 'PLAY_CONTROL', 'tab': norm, 'popup': None, 'edit_key': None, 'edit_buf': ''},
    )


def open_text_prompt_ppg(context, title, field_label, initial, callback, *, group_title=None, ok_label='OK'):
    return _spawn(
        context, PROMPT_FLAG, title, 330, 138,
        {
            'kind': 'PROMPT',
            'group_title': group_title or title,
            'field_label': field_label,
            'edit_buf': str(initial or ''),
            'ok_label': ok_label,
            'callback': callback,
            'popup': None,
            'edit_key': None,
        },
    )


def open_scene_debugger_ppg(context):
    return _spawn(
        context, DEBUG_FLAG, 'Scene Debugger', 440, 290,
        {'kind': 'DEBUGGER', 'popup': None, 'edit_key': None, 'edit_buf': ''},
    )


def register():
    global DRAW_HANDLE
    bpy.utils.register_class(OPENXSI_OT_softimage_submenus_modal)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_all, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    bpy.utils.unregister_class(OPENXSI_OT_softimage_submenus_modal)
