"""Authentic Softimage 2015 SP2 Redshift_Environment Shader PPG (General / Back-Plate / Ray Switch).

Opened by double-clicking Redshift_Environment inside Pass Options -> Pass Shaders
(or clicking Inspect / Environment in XSI Explorer).
Every control is wired live to the active Pass/Scene Cycles World shader tree
and its openxsi_native_environment metadata.
"""
import json
import math
from pathlib import Path

import bpy

PPG_FLAG = 'openxsi_rs_env_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict
HITS = {}       # win_ptr -> Painter
MODALS = set()
_PREVIEW_CACHE = {}  # img_name -> downscaled bpy.types.Image name for fast PPG thumbnail

TEXTURE_MODES = ('Default', 'Custom')
PROJ_MODES = ('Spherical', 'Mirror Ball')
FIT_MODES = ('FIT', 'STRETCH', 'CROP')


def _active_pass_and_world(context, pass_name=''):
    import pass_manager as pm
    sc = context.scene
    pm.ensure(sc, context.view_layer)
    p = sc.openxsi_passes.get(pass_name) if pass_name else pm.active(sc)
    if p is None:
        p = pm.active(sc)
    w_obj = None
    if p is not None:
        w_obj = sc.openxsi_pass_scene.world if p.use_scene_world else p.world
    if w_obj is None:
        w_obj = sc.world
    return p, w_obj


def _load_env_meta(w_obj):
    if w_obj is None:
        return {'name': 'Redshift_Environment', 'progid': 'Redshift.environment-environment.1.0', 'parameters': {}}
    raw = w_obj.get('openxsi_native_environment')
    if raw:
        try:
            d = json.loads(raw)
            if isinstance(d, dict):
                d.setdefault('name', 'Redshift_Environment')
                d.setdefault('progid', 'Redshift.environment-environment.1.0')
                d.setdefault('parameters', {})
                return d
        except (ValueError, TypeError):
            pass
    return {'name': 'Redshift_Environment', 'progid': 'Redshift.environment-environment.1.0', 'parameters': {}}


def _save_env_meta(w_obj, meta):
    if w_obj is not None:
        w_obj['openxsi_native_environment'] = json.dumps(meta)


def _ensure_world_nodes(context, p, w_obj):
    sc = context.scene
    if w_obj is None:
        w_obj = bpy.data.worlds.new(f'{p.name if p else "Pass"}_Environment')
        w_obj.use_nodes = True
        if p is not None:
            p.world = w_obj
            p.use_scene_world = False
        sc.world = w_obj
    if not w_obj.use_nodes:
        w_obj.use_nodes = True
    nt = w_obj.node_tree
    if nt and nt.nodes.get('Background/Refraction') and nt.nodes.get('Reflections') and nt.nodes.get('GI'):
        return w_obj, nt
    tex_n = next((n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT'), None) if nt else None
    img = tex_n.image if tex_n else None
    import native_pass_import as npi
    meta = _load_env_meta(w_obj)
    npi.build_environment_tree(w_obj, meta, img)
    return w_obj, w_obj.node_tree


def _get_nodes(w_obj):
    if not w_obj or not w_obj.use_nodes or not w_obj.node_tree:
        return None, None, None, None, None, None
    nt = w_obj.node_tree
    tex_n = next((n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT'), None)
    mp_n = nt.nodes.get('Environment Transform') or next((n for n in nt.nodes if n.type == 'MAPPING'), None)
    bg_cam = nt.nodes.get('Background/Refraction') or nt.nodes.get('Camera Background')
    bg_refl = nt.nodes.get('Reflections') or nt.nodes.get('Reflection and Lighting') or next((n for n in nt.nodes if n.type == 'BACKGROUND'), None)
    bg_gi = nt.nodes.get('GI') or bg_refl
    return nt, tex_n, mp_n, bg_cam, bg_refl, bg_gi


def _get_or_make_thumb(img):
    """Create a small cached preview copy for huge HDRIs/panoramas (e.g., 10000x5000)."""
    if img is None or img.size[0] <= 0 or img.size[1] <= 0:
        return None
    if img.size[0] <= 2048 and img.size[1] <= 2048:
        return img
    key = img.name
    cached_name = _PREVIEW_CACHE.get(key)
    if cached_name:
        c_img = bpy.data.images.get(cached_name)
        if c_img is not None and c_img.size[0] > 0:
            return c_img
    try:
        cp = img.copy()
        cp.name = f'_OpenXSI_EnvThumb_{img.name[:24]}'
        tw = 512
        th = max(64, int(round(512 * img.size[1] / max(1, img.size[0]))))
        cp.scale(tw, th)
        _PREVIEW_CACHE[key] = cp.name
        return cp
    except Exception:
        return img


def _close_win(win_ptr):
    import softimage_ppg as ppg
    ppg.clear_pointer_state(win_ptr)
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


def _read_srt(mp_n):
    """Return Softimage-space S, R (deg), T from Environment Transform Mapping node."""
    if mp_n is None:
        return [1.0, 1.0, 1.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    sc = mp_n.inputs['Scale'].default_value
    rt = mp_n.inputs['Rotation'].default_value
    lc = mp_n.inputs['Location'].default_value
    # Note: Blender Mapping Scale Y carries -1.0 to undo Softimage Y-up -> Blender Z-up horizontal flip
    s_xsi = [float(sc[0]), float(-sc[1]) if sc[1] < 0 else float(sc[1]), float(sc[2])]
    r_xsi = [
        round(math.degrees(float(rt[0])), 2),
        round(math.degrees(float(rt[2])), 2),
        round(math.degrees(float(rt[1])), 2),
    ]
    t_xsi = [float(lc[0]), float(lc[1]), float(lc[2])]
    return s_xsi, r_xsi, t_xsi


def _write_srt(mp_n, s_xsi, r_xsi, t_xsi):
    if mp_n is None:
        return
    # Preserve the -1.0 Y-flip sign so Softimage S=(1,1,1) maps to Blender (1,-1,1)
    mp_n.inputs['Scale'].default_value = (float(s_xsi[0]), -abs(float(s_xsi[1])) if float(s_xsi[1]) >= 0 else abs(float(s_xsi[1])), float(s_xsi[2]))
    mp_n.inputs['Rotation'].default_value = (
        math.radians(float(r_xsi[0])),
        math.radians(float(r_xsi[2])),
        math.radians(float(r_xsi[1])),
    )
    mp_n.inputs['Location'].default_value = (float(t_xsi[0]), float(t_xsi[1]), float(t_xsi[2]))


def _fmt_num(v):
    if abs(v - round(v)) < 1e-3:
        return str(int(round(v)))
    return f'{v:.2f}'


def _draw_env_ppg():
    ctx = bpy.context
    if not ctx.screen or not ctx.screen.get(PPG_FLAG):
        return
    if not ctx.region or ctx.region.type != 'WINDOW':
        return
    wptr = ctx.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return

    import softimage_ppg as ppg
    scale = float(ctx.preferences.system.ui_scale or 1.0)
    pt = ppg.Painter(ctx.region, scale=scale)
    p, w_obj = _active_pass_and_world(ctx, sess.get('pass_name', ''))
    meta = _load_env_meta(w_obj)
    params = meta.get('parameters', {})
    _, tex_n, mp_n, bg_cam, bg_refl, bg_gi = _get_nodes(w_obj)

    env_name = meta.get('name') or 'Redshift_Environment'
    lw, lh = pt.background(section_title=env_name)

    tab = sess.get('tab', 'GENERAL')
    y = pt.tabs(46, [('GENERAL', 'General'), ('BACKPLATE', 'Back-Plate'), ('RAYSWITCH', 'Ray Switch')], tab)

    gx = 6.0
    gw = lw - 12.0
    ix = gx + 8.0
    iw = gw - 16.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    if tab == 'GENERAL':
        # Name row
        name_val = eb if ek == 'env_name' else env_name
        pt.text_field(ix, y, iw, 'env_name', 'Name', name_val, box_x=ix + 76, active=(ek == 'env_name'))
        y += 24

        # Texture group box
        pt.group(gx, y, gw, 232, 'Texture')
        tex_mode = str(params.get('texMode', 'Default'))
        pt.choice(ix, y + 16, iw, 'TEX_MODE', 'Texture Mode', tex_mode, box_x=ix + 96)

        map_img = tex_n.image if tex_n else None
        map_name = map_img.name if map_img else '(none)'
        pt.text(ix, y + 41, 'Map', size=10.2, color=ppg.COLORS['ink'])
        pt.dots(ix + 26, ix + 92, y + 49)
        btn_edit_w = 34.0
        btn_new_w = 40.0
        map_box_w = max(70.0, iw - 96.0 - btn_edit_w - btn_new_w - 6.0)
        pt.button(ix + 96.0, y + 38, map_box_w, 18, 'MAP_CYCLE', map_name[:18], arrow=True)
        pt.button(ix + 96.0 + map_box_w + 3.0, y + 38, btn_edit_w, 18, 'MAP_LOAD', 'Edit')
        pt.button(ix + 96.0 + map_box_w + btn_edit_w + 6.0, y + 38, btn_new_w, 18, 'MAP_NEW', 'New', arrow=True)

        # Preview box (matches Softimage "Large image (10000x5000) / Click here to load")
        px = ix + 96.0
        py = y + 62.0
        pw = max(120.0, iw - 96.0)
        ph = 136.0
        pt.box(px, py, pw, ph, (0.56, 0.56, 0.56, 1.0))
        pt.box(px, py, pw, 1, ppg.COLORS['line'])
        pt.box(px, py + ph - 1, pw, 1, ppg.COLORS['line'])
        pt.box(px, py, 1, ph, ppg.COLORS['line'])
        pt.box(px + pw - 1, py, 1, ph, ppg.COLORS['line'])
        is_large = bool(map_img and (map_img.size[0] >= 4096 or map_img.size[1] >= 4096))
        loaded_key = sess.get('preview_loaded_img')
        if map_img is None:
            pt.text(px + 26, py + ph * 0.5 - 6, '(no environment map)', size=9.6, color=ppg.COLORS['ink'])
        elif is_large and loaded_key != map_img.name:
            l1 = 'Large image'
            l2 = f'({map_img.size[0]}x{map_img.size[1]})'
            l3 = 'Click here to load'
            pt.text(px + max(8, (pw - pt._text_w(l1, 10.5)) * 0.5), py + ph * 0.5 - 22, l1, size=10.5, color=ppg.COLORS['ink'])
            pt.text(px + max(8, (pw - pt._text_w(l2, 10.5)) * 0.5), py + ph * 0.5 - 7, l2, size=10.5, color=ppg.COLORS['ink'])
            pt.text(px + max(8, (pw - pt._text_w(l3, 10.5)) * 0.5), py + ph * 0.5 + 8, l3, size=10.5, color=ppg.COLORS['ink'])
            pt.hits.append(('BTN', 'LOAD_PREVIEW', px, py, px + pw, py + ph, None))
        else:
            thumb = _get_or_make_thumb(map_img)
            pt.image_preview(px + 1, py + 1, pw - 2, ph - 2, thumb)
            pt.hits.append(('BTN', 'LOAD_PREVIEW', px, py, px + pw, py + ph, None))

        proj_lbl = 'Mirror Ball' if (tex_n and tex_n.projection == 'MIRROR_BALL') else 'Spherical'
        pt.choice(ix, y + 206, iw, 'PROJ_MODE', 'Projection Mode', proj_lbl, box_x=ix + 96)
        y += 238

        # Adjust group box
        pt.group(gx, y, gw, 266, 'Adjust')

        # Sub-group: Ray Type Intensity Multipliers
        pt.group(ix, y + 14, iw, 82, 'Ray Type Intensity Multipliers')
        v_bg = float(bg_cam.inputs['Strength'].default_value) if bg_cam else 0.0
        v_refl = float(bg_refl.inputs['Strength'].default_value) if bg_refl else 1.0
        v_gi = float(bg_gi.inputs['Strength'].default_value) if bg_gi else v_refl
        pt.slider(ix + 6, y + 30, iw - 12, 'SLD:BG', 'Background/Refraction', v_bg, 0.0, 5.0, fmt='{:.2f}', box_x=ix + 148, val_w=42, editing=(ek == 'SLD:BG'), edit_text=eb)
        pt.slider(ix + 6, y + 51, iw - 12, 'SLD:REFL', 'Reflections', v_refl, 0.0, 5.0, fmt='{:.2f}', box_x=ix + 148, val_w=42, editing=(ek == 'SLD:REFL'), edit_text=eb)
        pt.slider(ix + 6, y + 72, iw - 12, 'SLD:GI', 'GI', v_gi, 0.0, 5.0, fmt='{:.2f}', box_x=ix + 148, val_w=42, editing=(ek == 'SLD:GI'), edit_text=eb)

        # GI Affects Matte Objects
        gi_matte = bool(params.get('giAffectsMatteShadow', False))
        pt.checkbox_right(ix, y + 104, iw, 'GI_MATTE', 'GI Affects Matte Objects', gi_matte)

        # Transform S / R / T (X Y Z)
        s_xsi, r_xsi, t_xsi = _read_srt(mp_n)
        ty = y + 124
        pt.text(ix, ty + 10, 'Transform', size=10.2, color=ppg.COLORS['ink'])
        col_x0 = ix + 106.0
        col_w = (iw - 108.0) / 3.0
        for ci, clbl in enumerate(('X', 'Y', 'Z')):
            pt.text(col_x0 + ci * col_w + 10, ty, clbl, size=9.6, color=ppg.COLORS['muted'])
        for ri, (rlbl, rprefix, vals) in enumerate((('S', 'S', s_xsi), ('R', 'R', r_xsi), ('T', 'T', t_xsi))):
            ry = ty + 14 + ri * 21
            pt.text(col_x0 - 16, ry + 3, rlbl, size=9.8, color=ppg.COLORS['ink'])
            for ci in range(3):
                fkey = f'SRT:{rprefix}:{ci}'
                fx = col_x0 + ci * col_w
                val_s = eb if ek == fkey else _fmt_num(vals[ci])
                pt.text_field(fx, ry, col_w - 4, fkey, '', val_s, box_x=fx, active=(ek == fkey))

        # Alpha Channel Replace sub-group
        ay = y + 206
        pt.group(ix, ay, iw, 54, 'Alpha Channel Replace')
        ar_en = bool(params.get('alphaReplaceEnable', False))
        ar_val = float(params.get('alphaReplaceValue', 0.0))
        pt.checkbox_right(ix + 6, ay + 14, iw - 12, 'ALPHA_EN', 'Enable', ar_en)
        pt.slider(ix + 6, ay + 33, iw - 12, 'SLD:ALPHA', 'Alpha', ar_val, 0.0, 1.0, fmt='{:.2f}', box_x=ix + 104, val_w=42, enabled=ar_en, editing=(ek == 'SLD:ALPHA'), edit_text=eb)

    elif tab == 'BACKPLATE':
        cam = (p.camera if p else None) or ctx.scene.camera
        bg_slot = cam.data.background_images[0] if (cam and cam.data and len(cam.data.background_images) > 0) else None
        bp_en = bool(cam and cam.data and cam.data.show_background_images and bg_slot is not None)
        bp_img = bg_slot.image if bg_slot else None
        pt.group(gx, y, gw, 260, 'Back-Plate (Camera Rotoscope)')
        pt.checkbox_right(ix, y + 18, iw, 'BP_ENABLE', 'Enable Back-Plate', bp_en, enabled=cam is not None)
        pt.text(ix, y + 44, f'Map: {(bp_img.name if bp_img else "(none)")[:32]}', size=10.0, color=ppg.COLORS['ink'])
        pt.button(ix, y + 66, 110, 20, 'BP_LOAD', 'Load Image...')
        fit_lbl = bg_slot.frame_method if bg_slot else 'FIT'
        pt.choice(ix, y + 94, iw, 'BP_FIT', 'Fit Mode', fit_lbl, box_x=ix + 96, enabled=bg_slot is not None)
        if bp_img is not None:
            pt.image_preview(ix, y + 122, iw, 126, _get_or_make_thumb(bp_img))

    else:  # RAYSWITCH
        pt.group(gx, y, gw, 160, 'Ray Switch & Utilities')
        v_bg = float(bg_cam.inputs['Strength'].default_value) if bg_cam else 0.0
        v_refl = float(bg_refl.inputs['Strength'].default_value) if bg_refl else 1.0
        v_gi = float(bg_gi.inputs['Strength'].default_value) if bg_gi else v_refl
        pt.text(ix, y + 20, f'Camera / Refraction Multiplier:  {v_bg:.2f}', size=10.0)
        pt.text(ix, y + 40, f'Reflections Multiplier:          {v_refl:.2f}', size=10.0)
        pt.text(ix, y + 60, f'Global Illumination Multiplier:  {v_gi:.2f}', size=10.0)
        pt.button(ix, y + 88, iw * 0.5 - 3, 20, 'RST_MULT', 'Reset Multipliers')
        pt.button(ix + iw * 0.5 + 3, y + 88, iw * 0.5 - 3, 20, 'RST_SRT', 'Reset Transform')
        pt.button(ix, y + 116, iw, 20, 'EDIT_NODES', 'Open World Shader Tree...')

    if sess.get('status'):
        pt.text(8, lh - 16, str(sess['status'])[:54], size=9.2, color=(0.08, 0.28, 0.10, 1.0))

    HITS[wptr] = pt


def _commit_edit(sess, context):
    ek = sess.get('edit_key')
    eb = (sess.get('edit_buf') or '').strip()
    sess['edit_key'] = None
    sess['edit_buf'] = ''
    if not ek:
        return
    p, w_obj = _active_pass_and_world(context, sess.get('pass_name', ''))
    if w_obj is None:
        return
    if ek == 'env_name' and eb:
        meta = _load_env_meta(w_obj)
        meta['name'] = eb
        _save_env_meta(w_obj, meta)
        return
    if ek.startswith('SLD:'):
        try:
            val = float(eb)
        except ValueError:
            return
        bounds = sess.pop('edit_bounds', None)
        if bounds:
            val = max(bounds[0], min(bounds[1], val))
        _apply_slider(context, sess, ek, val)
        return
    if ek.startswith('SRT:'):
        _, kind, c_str = ek.split(':')
        ci = int(c_str)
        try:
            val = float(eb)
        except ValueError:
            return
        w_obj, _ = _ensure_world_nodes(context, p, w_obj)
        _, _, mp_n, _, _, _ = _get_nodes(w_obj)
        s_xsi, r_xsi, t_xsi = _read_srt(mp_n)
        if kind == 'S':
            s_xsi[ci] = val
        elif kind == 'R':
            r_xsi[ci] = val
        elif kind == 'T':
            t_xsi[ci] = val
        _write_srt(mp_n, s_xsi, r_xsi, t_xsi)


def _apply_slider(context, sess, key, val):
    p, w_obj = _active_pass_and_world(context, sess.get('pass_name', ''))
    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
    _, _, _, bg_cam, bg_refl, bg_gi = _get_nodes(w_obj)
    if key == 'SLD:BG' and bg_cam:
        bg_cam.inputs['Strength'].default_value = float(val)
    elif key == 'SLD:REFL' and bg_refl:
        bg_refl.inputs['Strength'].default_value = float(val)
    elif key == 'SLD:GI' and bg_gi:
        bg_gi.inputs['Strength'].default_value = float(val)
    elif key == 'SLD:ALPHA':
        meta = _load_env_meta(w_obj)
        meta.setdefault('parameters', {})['alphaReplaceValue'] = round(float(val), 3)
        _save_env_meta(w_obj, meta)
    try:
        __import__('render_preview').notify_scene_changed(context.scene)
    except Exception:
        pass


class OPENXSI_OT_rs_env_load_map(bpy.types.Operator):
    bl_idname = 'openxsi.rs_env_load_map'
    bl_label = 'Load Environment Map'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.hdr;*.exr;*.jpg;*.jpeg;*.png;*.tif;*.tiff;*.tga', options={'HIDDEN'})
    pass_name: bpy.props.StringProperty(default='')
    mode: bpy.props.EnumProperty(items=[('ENV', 'Environment', ''), ('BACKPLATE', 'Back-Plate', '')], default='ENV')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        fp = bpy.path.abspath(self.filepath)
        if not fp or not Path(fp).is_file():
            return {'CANCELLED'}
        try:
            img = bpy.data.images.load(fp, check_existing=True)
        except RuntimeError as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}
        p, w_obj = _active_pass_and_world(context, self.pass_name)
        if self.mode == 'BACKPLATE':
            cam = (p.camera if p else None) or context.scene.camera
            if cam and cam.data:
                cam.data.show_background_images = True
                slot = cam.data.background_images[0] if len(cam.data.background_images) else cam.data.background_images.new()
                slot.image = img
                cam['openxsi_roto_path'] = fp
        else:
            w_obj, _ = _ensure_world_nodes(context, p, w_obj)
            _, tex_n, _, _, _, _ = _get_nodes(w_obj)
            if tex_n is not None:
                tex_n.image = img
        for w in context.window_manager.windows:
            if w.screen and w.screen.areas:
                for a in w.screen.areas:
                    a.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_rs_env_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_env_ppg_modal'
    bl_label = 'Redshift Environment PPG Interaction'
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
        import softimage_ppg as ppg
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        sess = SESSIONS.get(self.win_ptr)
        if win is None or sess is None or not win.screen or not win.screen.get(PPG_FLAG):
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        if not self.drag:
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))

        if context.window != win:
            return {'PASS_THROUGH'}

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                pt = HITS.get(self.win_ptr)
                if pt:
                    t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                    _apply_slider(context, sess, key, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit(sess, context)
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

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            pt = HITS.get(self.win_ptr)
            hit = pt.hit_test(event.mouse_region_x, event.mouse_region_y) if pt else None
            if not hit:
                if sess.get('edit_key'):
                    _commit_edit(sess, context)
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            if sess.get('edit_key') and not (hit[0] == 'TEXT' and hit[1] == sess['edit_key']):
                _commit_edit(sess, context)
            kind, key, x0, y0, x1, y1, meta_h = hit
            sess['status'] = ''
            p, w_obj = _active_pass_and_world(context, sess.get('pass_name', ''))

            if kind == 'TAB':
                sess['tab'] = key
            elif kind == 'TEXT':
                sess['edit_key'] = key
                if key == 'env_name':
                    sess['edit_buf'] = _load_env_meta(w_obj).get('name', 'Redshift_Environment')
                elif key.startswith('SRT:'):
                    _, rkind, c_str = key.split(':')
                    _, _, mp_n, _, _, _ = _get_nodes(w_obj)
                    s_x, r_x, t_x = _read_srt(mp_n)
                    arr = {'S': s_x, 'R': r_x, 'T': t_x}[rkind]
                    sess['edit_buf'] = _fmt_num(arr[int(c_str)])
            elif kind == 'SLIDER_VAL' and key.startswith('SLD:'):
                vmin, vmax, cur_v = meta_h
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER':
                vmin, vmax = meta_h
                t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                _apply_slider(context, sess, key, vmin + t * (vmax - vmin))
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'CHECK':
                w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                if key == 'GI_MATTE':
                    em = _load_env_meta(w_obj)
                    cur = bool(em.get('parameters', {}).get('giAffectsMatteShadow', False))
                    em.setdefault('parameters', {})['giAffectsMatteShadow'] = not cur
                    _save_env_meta(w_obj, em)
                elif key == 'ALPHA_EN':
                    em = _load_env_meta(w_obj)
                    cur = bool(em.get('parameters', {}).get('alphaReplaceEnable', False))
                    em.setdefault('parameters', {})['alphaReplaceEnable'] = not cur
                    _save_env_meta(w_obj, em)
                elif key == 'BP_ENABLE':
                    cam = (p.camera if p else None) or context.scene.camera
                    if cam and cam.data:
                        cam.data.show_background_images = not bool(cam.data.show_background_images)
            elif kind == 'CHOICE':
                w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                if key == 'TEX_MODE':
                    em = _load_env_meta(w_obj)
                    cur = str(em.get('parameters', {}).get('texMode', 'Default'))
                    em.setdefault('parameters', {})['texMode'] = TEXTURE_MODES[(TEXTURE_MODES.index(cur) + 1) % len(TEXTURE_MODES)] if cur in TEXTURE_MODES else 'Default'
                    _save_env_meta(w_obj, em)
                elif key == 'PROJ_MODE':
                    _, tex_n, _, _, _, _ = _get_nodes(w_obj)
                    if tex_n is not None:
                        tex_n.projection = 'MIRROR_BALL' if tex_n.projection == 'EQUIRECTANGULAR' else 'EQUIRECTANGULAR'
                elif key == 'BP_FIT':
                    cam = (p.camera if p else None) or context.scene.camera
                    if cam and cam.data and len(cam.data.background_images):
                        slot = cam.data.background_images[0]
                        cur = slot.frame_method if slot.frame_method in FIT_MODES else 'FIT'
                        slot.frame_method = FIT_MODES[(FIT_MODES.index(cur) + 1) % len(FIT_MODES)]
            elif kind == 'BTN':
                if key == 'LOAD_PREVIEW':
                    _, tex_n, _, _, _, _ = _get_nodes(w_obj)
                    if tex_n and tex_n.image:
                        sess['preview_loaded_img'] = tex_n.image.name
                elif key == 'MAP_CYCLE':
                    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                    _, tex_n, _, _, _, _ = _get_nodes(w_obj)
                    imgs = [im for im in bpy.data.images if im.source == 'FILE' and not im.name.startswith('_OpenXSI_')]
                    if tex_n and imgs:
                        idx = imgs.index(tex_n.image) if tex_n.image in imgs else -1
                        tex_n.image = imgs[(idx + 1) % len(imgs)]
                        sess['preview_loaded_img'] = None
                elif key == 'MAP_LOAD':
                    # Softimage Edit next to Map opens the Image Clip PPG ('Clips : <clip_name>')!
                    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                    _, tex_n, _, _, _, _ = _get_nodes(w_obj)
                    if tex_n and tex_n.image:
                        import image_clip_ppg as icp
                        icp.open_clip_ppg(context, tex_n.image)
                    else:
                        bpy.ops.openxsi.rs_env_load_map('INVOKE_DEFAULT', pass_name=sess.get('pass_name', ''), mode='ENV')
                elif key == 'MAP_NEW':
                    bpy.ops.openxsi.rs_env_load_map('INVOKE_DEFAULT', pass_name=sess.get('pass_name', ''), mode='ENV')
                elif key == 'BP_LOAD':
                    bpy.ops.openxsi.rs_env_load_map('INVOKE_DEFAULT', pass_name=sess.get('pass_name', ''), mode='BACKPLATE')
                elif key == 'RST_MULT':
                    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                    _, _, _, bg_cam, bg_refl, bg_gi = _get_nodes(w_obj)
                    if bg_cam:
                        bg_cam.inputs['Strength'].default_value = 0.0
                    if bg_refl:
                        bg_refl.inputs['Strength'].default_value = 1.0
                    if bg_gi:
                        bg_gi.inputs['Strength'].default_value = 1.0
                    sess['status'] = 'Multipliers reset (BG=0, Refl=1, GI=1)'
                elif key == 'RST_SRT':
                    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
                    _, _, mp_n, _, _, _ = _get_nodes(w_obj)
                    _write_srt(mp_n, [1.0, 1.0, 1.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
                    sess['status'] = 'Transform reset to S=(1,1,1) R=(0,0,0) T=(0,0,0)'
                elif key == 'EDIT_NODES':
                    bpy.ops.openxsi.pass_environment('EXEC_DEFAULT', action='EDIT')
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_env_ppg(context, pass_name=''):
    import softimage_ppg as ppg
    p, w_obj = _active_pass_and_world(context, pass_name)
    w_obj, _ = _ensure_world_nodes(context, p, w_obj)
    pname = p.name if p else (context.scene.openxsi_pass_active or 'Pass')
    env_name = _load_env_meta(w_obj).get('name') or 'Redshift_Environment'
    title = f'{pname} : {env_name}'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, title, 360, 600)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = title
    SESSIONS[wptr] = {
        'win_ptr': wptr,
        'pass_name': pname,
        'tab': 'GENERAL',
        'edit_key': None,
        'edit_buf': '',
        'preview_loaded_img': None,
        'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_env_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_environment_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_environment_ppg'
    bl_label = 'Redshift Environment Shader'
    pass_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        return open_env_ppg(context, self.pass_name)


CLASSES = (
    OPENXSI_OT_rs_env_load_map,
    OPENXSI_OT_rs_env_ppg_modal,
    OPENXSI_OT_redshift_environment_ppg,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_env_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    _PREVIEW_CACHE.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
