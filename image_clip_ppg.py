"""Authentic Softimage 2015 SP2 Image Clip PPG ('Clips : <clip_name>').

Opened by clicking Edit next to Map in Redshift_Environment (or any texture/clip slot).
Matches Softimage's Adjust / General / Transform / Texturing + Source + Time Control layout
and wires Color Profile, Exposure, Color Correction Effects, Source File reload/relink,
and preview loading live to Blender's Image datablock & shader trees.
"""
import json
from pathlib import Path

import bpy

PPG_FLAG = 'openxsi_image_clip_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict
HITS = {}       # win_ptr -> Painter
MODALS = set()
_THUMB_CACHE = {}

COLOR_PROFILES = ('Linear', 'sRGB', 'Automatic', 'User Gamma', 'Non-Color')
ALPHA_MODES = ('STRAIGHT', 'PREMUL', 'CHANNEL_PACKED', 'NONE')

DEFAULT_CLIP = {
    'display_gamma': 2.2,
    'exposure': 0.0,
    'color_profile': 'Linear',
    'user_gamma': 2.2,
    'effects_enabled': False,
    'hue': 0.0,
    'saturation': 100.0,
    'gain': 100.0,
    'brightness': 0.0,
    'grayscale': False,
    'bits_16': False,
    'blur_radius': 0.0,
    'blur_amount': 1.0,
    'blur_alpha': False,
    'flip_h': False,
    'flip_v': False,
    'crop_min_x': 0.0,
    'crop_max_x': 1.0,
    'crop_min_y': 0.0,
    'crop_max_y': 1.0,
    'in_frame': 0,
    'out_frame': 0,
    'start_offset': 0,
    'time_scale': 1.0,
    'fps': 30,
}


def _display_clip_name(img):
    return img.name.replace('.', '_') if img else 'No_Clip'


def _profile_from_colorspace(cs_name):
    low = (cs_name or '').lower()
    if 'linear' in low:
        return 'Linear'
    if 'non-color' in low or 'raw' in low:
        return 'Non-Color'
    if 'srgb' in low:
        return 'sRGB'
    return 'Automatic'


def _apply_colorspace(img, profile):
    if img is None:
        return
    mapping = {
        'Linear': ('Linear Rec.709', 'Linear', 'sRGB'),
        'sRGB': ('sRGB',),
        'Automatic': ('sRGB',),
        'User Gamma': ('sRGB',),
        'Non-Color': ('Non-Color', 'Raw'),
    }
    cur = img.colorspace_settings.name
    for cand in mapping.get(profile, ('sRGB',)):
        if cur == cand:
            return
        try:
            img.colorspace_settings.name = cand
            return
        except (TypeError, ValueError):
            continue


def get_clip_props(img):
    d = dict(DEFAULT_CLIP)
    if img is not None:
        d['color_profile'] = _profile_from_colorspace(img.colorspace_settings.name)
        raw = img.get('openxsi_clip_props')
        if raw:
            try:
                saved = json.loads(raw)
                if isinstance(saved, dict):
                    d.update(saved)
            except (ValueError, TypeError):
                pass
    return d


def save_clip_props(img, props):
    if img is None:
        return
    img['openxsi_clip_props'] = json.dumps(props)
    _apply_colorspace(img, props.get('color_profile', 'Linear'))
    _sync_world_clip_adjust(img, props)
    try:
        __import__('render_preview').notify_scene_changed()
    except Exception:
        pass


def _sync_world_clip_adjust(img, props):
    """Apply unclamped live Exposure (2^f-stop) & Color Correction Effects onto any World Environment using this clip."""
    if img is None:
        return
    exp = float(props.get('exposure', 0.0))
    eff = bool(props.get('effects_enabled', False))
    hue = float(props.get('hue', 0.0))
    sat = float(props.get('saturation', 100.0))
    gain = float(props.get('gain', 100.0))
    bright = float(props.get('brightness', 0.0))
    gray = bool(props.get('grayscale', False))
    needs_adj = (abs(exp) > 1e-4) or eff

    for world in bpy.data.worlds:
        if not world.use_nodes or not world.node_tree:
            continue
        nt = world.node_tree
        tex_n = next((n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT' and n.image == img), None)
        if tex_n is None:
            continue
        hsv = nt.nodes.get('_OpenXSI_Clip_HSV')
        bc = nt.nodes.get('_OpenXSI_Clip_BC')
        exp_n = nt.nodes.get('_OpenXSI_Clip_EXP')
        if not needs_adj:
            if hsv or bc or exp_n:
                tail = exp_n or bc or hsv
                targets = [lk.to_socket for lk in list(tail.outputs[0].links)]
                for to_s in targets:
                    nt.links.new(tex_n.outputs['Color'], to_s)
                for n_rem in (exp_n, bc, hsv):
                    if n_rem:
                        nt.nodes.remove(n_rem)
            continue

        if hsv is None:
            hsv = nt.nodes.new('ShaderNodeHueSaturation')
            hsv.name = '_OpenXSI_Clip_HSV'
            hsv.label = 'Clip Adjust (HSV)'
            hsv.location = (tex_n.location.x + 210, tex_n.location.y)
        if bc is None:
            bc = nt.nodes.new('ShaderNodeBrightContrast')
            bc.name = '_OpenXSI_Clip_BC'
            bc.label = 'Clip Adjust (Bright)'
            bc.location = (hsv.location.x + 175, hsv.location.y)
        if exp_n is None:
            exp_n = nt.nodes.new('ShaderNodeVectorMath')
            exp_n.name = '_OpenXSI_Clip_EXP'
            exp_n.label = 'Clip Exposure (2^f-stop)'
            exp_n.operation = 'SCALE'
            exp_n.location = (bc.location.x + 175, bc.location.y)

        # Splice chain: tex_n -> hsv -> bc -> exp_n -> original downstream sockets
        direct_targets = [lk.to_socket for lk in list(tex_n.outputs['Color'].links) if lk.to_node != hsv]
        if direct_targets:
            for lk in list(tex_n.outputs['Color'].links):
                if lk.to_node != hsv:
                    nt.links.remove(lk)
            nt.links.new(tex_n.outputs['Color'], hsv.inputs['Color'])
            nt.links.new(hsv.outputs['Color'], bc.inputs['Color'])
            nt.links.new(bc.outputs['Color'], exp_n.inputs[0])
            for to_s in direct_targets:
                nt.links.new(exp_n.outputs[0], to_s)
        else:
            # Handle legacy splice where bc fed downstream directly (before exp_n existed)
            bc_targets = [lk.to_socket for lk in list(bc.outputs['Color'].links) if lk.to_node != exp_n]
            if bc_targets:
                for lk in list(bc.outputs['Color'].links):
                    if lk.to_node != exp_n:
                        nt.links.remove(lk)
                nt.links.new(bc.outputs['Color'], exp_n.inputs[0])
                for to_s in bc_targets:
                    nt.links.new(exp_n.outputs[0], to_s)
            if not hsv.inputs['Color'].is_linked:
                nt.links.new(tex_n.outputs['Color'], hsv.inputs['Color'])
            if not bc.inputs['Color'].is_linked:
                nt.links.new(hsv.outputs['Color'], bc.inputs['Color'])
            if not exp_n.inputs[0].is_linked:
                nt.links.new(bc.outputs['Color'], exp_n.inputs[0])

        hsv.inputs['Hue'].default_value = (0.5 + (hue / 360.0)) % 1.0 if eff else 0.5
        hsv.inputs['Saturation'].default_value = (0.0 if gray else max(0.0, sat / 100.0)) if eff else 1.0
        hsv.inputs['Value'].default_value = 1.0
        bc.inputs['Bright'].default_value = (bright / 100.0) if eff else 0.0
        bc.inputs['Contrast'].default_value = 0.0
        exp_mult = 2.0 ** max(-8.0, min(8.0, exp))
        gain_mult = max(0.0, gain / 100.0) if eff else 1.0
        exp_n.inputs['Scale'].default_value = float(exp_mult * gain_mult)


def _get_or_make_thumb(img):
    if img is None or img.size[0] <= 0 or img.size[1] <= 0:
        return None
    if img.size[0] <= 2048 and img.size[1] <= 2048:
        return img
    cname = _THUMB_CACHE.get(img.name)
    if cname:
        c_img = bpy.data.images.get(cname)
        if c_img is not None and c_img.size[0] > 0:
            return c_img
    try:
        cp = img.copy()
        cp.name = f'_OpenXSI_ClipThumb_{img.name[:22]}'
        tw = 512
        th = max(64, int(round(512 * img.size[1] / max(1, img.size[0]))))
        cp.scale(tw, th)
        _THUMB_CACHE[img.name] = cp.name
        return cp
    except Exception:
        return img


def _short_rel_path(img):
    if img is None:
        return ''
    fp = bpy.path.abspath(img.filepath or '')
    if not fp:
        return img.name
    p = Path(fp)
    parts = p.parts
    if len(parts) >= 2:
        return f'{parts[-2]}\\{parts[-1]}'
    return p.name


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


def _draw_clip_ppg():
    ctx = bpy.context
    if not ctx.screen or not ctx.screen.get(PPG_FLAG):
        return
    if not ctx.region or ctx.region.type != 'WINDOW':
        return
    wptr = ctx.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return

    import gpu
    import softimage_ppg as ppg

    img = bpy.data.images.get(sess.get('image_name', ''))
    props = get_clip_props(img)
    clip_lbl = _display_clip_name(img)

    scale = float(ctx.preferences.system.ui_scale or 1.0)
    pt = ppg.Painter(ctx.region, scale=scale)
    lw, lh = pt.background(help_topic='image-clips')

    # Softimage 2-tier top clip tabs: [ <clip_name> ] | [ Time Control ]
    top_tab = sess.get('top_tab', 'CLIP')
    y0 = pt.tabs(26, [('CLIP', clip_lbl[:28]), ('TIME', 'Time Control')], top_tab)

    # Scrollable body region
    body_top = y0 - 2.0
    body_bot = lh - 22.0
    body_h = max(120.0, body_bot - body_top)
    scroll_max = max(0.0, float(sess.get('content_h', 820.0)) - body_h)
    scroll = max(0.0, min(scroll_max, float(sess.get('scroll', 0.0))))
    sess['scroll'] = scroll
    n_pre_hits = len(pt.hits)

    sb_w = 12.0 if scroll_max > 1.0 else 0.0
    gx = 6.0
    gw = lw - 12.0 - sb_w
    ix = gx + 8.0
    iw = gw - 16.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    prev_box = gpu.state.scissor_get() if hasattr(gpu.state, 'scissor_get') else None
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(
        0,
        max(0, int((lh - body_bot) * scale)),
        max(1, int(lw * scale)),
        max(1, int(body_h * scale)),
    )

    y = body_top + 2.0 - scroll
    try:
        # Collapsible Clip Section Header ("▼ kitchen-panorama_ref_jpg")
        pt.poly([(gx + 2, y + 5), (gx + 8, y + 5), (gx + 5, y + 10)], ppg.COLORS['ink'])
        pt.text(gx + 12, y + 1, clip_lbl[:34], size=10.5, bold=True)
        y += 18.0

        sub_tab = sess.get('sub_tab', 'ADJUST')
        y = pt.tabs(y, [('SUB_GENERAL', 'General'), ('ADJUST', 'Adjust'), ('TRANSFORM', 'Transform'), ('TEXTURING', 'Texturing')], sub_tab)

        if top_tab == 'CLIP':
            if sub_tab == 'ADJUST':
                # Preview transport buttons + large image preview box
                tx = gx + 2.0
                for bkey, blbl in (('PREV_PLAY', '>'), ('PREV_PAUSE', '||'), ('PREV_STOP', '[]'), ('PREV_RELOAD', 'R')):
                    pt.button(tx, y, 22, 18, bkey, blbl)
                    tx += 23.0
                y += 20.0

                pw = min(gw - 24.0, 236.0)
                ph = 148.0
                pt.box(gx + 2, y, pw, ph, (0.56, 0.56, 0.56, 1.0))
                pt.box(gx + 2, y, pw, 1, ppg.COLORS['line'])
                pt.box(gx + 2, y + ph - 1, pw, 1, ppg.COLORS['line'])
                pt.box(gx + 2, y, 1, ph, ppg.COLORS['line'])
                pt.box(gx + 2 + pw - 1, y, 1, ph, ppg.COLORS['line'])
                is_large = bool(img and (img.size[0] >= 4096 or img.size[1] >= 4096))
                if img is None:
                    pt.text(gx + 34, y + ph * 0.5 - 6, '(no image)', size=10.0)
                elif is_large and sess.get('preview_loaded') != img.name:
                    for dy, line_txt in ((-20, 'Large image'), (-5, f'({img.size[0]}x{img.size[1]})'), (10, 'Click here to load')):
                        tw = pt._text_w(line_txt, 10.5)
                        pt.text(gx + 2 + max(6, (pw - tw) * 0.5), y + ph * 0.5 + dy, line_txt, size=10.5, color=ppg.COLORS['ink'])
                    pt.hits.append(('BTN', 'LOAD_PREVIEW', gx + 2, y, gx + 2 + pw, y + ph, None))
                else:
                    pt.image_preview(gx + 3, y + 1, pw - 2, ph - 2, _get_or_make_thumb(img))
                    pt.hits.append(('BTN', 'LOAD_PREVIEW', gx + 2, y, gx + 2 + pw, y + ph, None))
                y += ph + 8.0

                # HDR and OpenEXR
                sx = ix + 114
                def _sl(yy, skey, slbl, sval, vmin, vmax, fmt='{:.2f}', en=True):
                    pt.slider(ix, yy, iw, skey, slbl, sval, vmin, vmax, fmt=fmt, box_x=sx, val_w=44, enabled=en, editing=(ek == skey), edit_text=eb)

                pt.group(gx, y, gw, 42, 'HDR and OpenEXR')
                _sl(y + 17, 'SLD:display_gamma', 'Display Gamma', float(props['display_gamma']), 0.1, 5.0, fmt='{:.1f}')
                y += 48.0

                # Exposure
                pt.group(gx, y, gw, 42, 'Exposure')
                _sl(y + 17, 'SLD:exposure', 'Exposure (f-stop)', float(props['exposure']), -8.0, 8.0, fmt='{:.2f}')
                y += 48.0

                # Color Profile
                pt.group(gx, y, gw, 64, 'Color Profile')
                prof = str(props.get('color_profile', 'Linear'))
                pt.choice(ix, y + 16, iw, 'COLOR_PROFILE', 'Color Profile', prof, box_x=sx)
                _sl(y + 39, 'SLD:user_gamma', 'Gamma', float(props['user_gamma']), 0.1, 5.0, fmt='{:.1f}', en=(prof == 'User Gamma'))
                y += 70.0

                # Enable Effects / Disable Effects
                eff = bool(props.get('effects_enabled', False))
                pt.button(gx + 2, y, 86, 20, 'EFF_ON', 'Enable Effects', active=eff)
                pt.button(gx + 92, y, 88, 20, 'EFF_OFF', 'Disable Effects', active=not eff)
                y += 26.0

                # Color Correction
                pt.group(gx, y, gw, 106, 'Color Correction')
                _sl(y + 16, 'SLD:hue', 'Hue', float(props['hue']), -180.0, 180.0, fmt='{:.0f}', en=eff)
                _sl(y + 38, 'SLD:saturation', 'Saturation', float(props['saturation']), 0.0, 200.0, fmt='{:.0f}', en=eff)
                _sl(y + 60, 'SLD:gain', 'Gain', float(props['gain']), 0.0, 200.0, fmt='{:.0f}', en=eff)
                _sl(y + 82, 'SLD:brightness', 'Brightness', float(props['brightness']), -100.0, 100.0, fmt='{:.0f}', en=eff)
                y += 112.0

                # Convert
                pt.group(gx, y, gw, 58, 'Convert')
                pt.checkbox_right(ix, y + 16, iw, 'CHK:grayscale', 'RGBA to Grayscale', bool(props['grayscale']), enabled=eff)
                pt.checkbox_right(ix, y + 36, iw, 'CHK:bits_16', '8 to 16 Bits per Channel', bool(props['bits_16']), enabled=eff)
                y += 64.0

                # Blur
                pt.group(gx, y, gw, 82, 'Blur')
                _sl(y + 16, 'SLD:blur_radius', 'Radius', float(props['blur_radius']), 0.0, 20.0, fmt='{:.1f}', en=eff)
                _sl(y + 38, 'SLD:blur_amount', 'Amount', float(props['blur_amount']), 0.0, 100.0, fmt='{:.0f}', en=eff)
                pt.checkbox_right(ix, y + 60, iw, 'CHK:blur_alpha', 'Blur Alpha', bool(props['blur_alpha']), enabled=eff)
                y += 90.0

            elif sub_tab == 'SUB_GENERAL':
                pt.group(gx, y, gw, 94, 'Clip Properties')
                pt.text(ix, y + 18, f'Name: {(img.name if img else "(none)")[:32]}', size=10.2)
                pt.text(ix, y + 38, f'Color Space: {img.colorspace_settings.name if img else "-"}', size=10.0)
                am = img.alpha_mode if img else 'STRAIGHT'
                pt.choice(ix, y + 58, iw, 'ALPHA_MODE', 'Alpha Mode', am, box_x=ix + 96, enabled=img is not None)
                y += 102.0

            elif sub_tab == 'TRANSFORM':
                pt.group(gx, y, gw, 114, 'Crop & Flip')
                pt.checkbox_right(ix, y + 16, iw, 'CHK:flip_h', 'Flip Horizontal', bool(props['flip_h']))
                pt.checkbox_right(ix, y + 36, iw, 'CHK:flip_v', 'Flip Vertical', bool(props['flip_v']))
                pt.slider(ix, y + 58, iw, 'SLD:crop_min_x', 'Crop Min X', float(props['crop_min_x']), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 96, val_w=42)
                pt.slider(ix, y + 80, iw, 'SLD:crop_max_x', 'Crop Max X', float(props['crop_max_x']), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 96, val_w=42)
                y += 122.0

            else:  # TEXTURING
                pt.group(gx, y, gw, 68, 'Texturing Options')
                pt.text(ix, y + 18, f'Packed: {"Yes" if (img and img.packed_file) else "No"}', size=10.0)
                pt.button(ix, y + 38, 120, 20, 'RELOAD_IMG', 'Reload From Disk')
                y += 76.0

            # Bottom Source Section (always visible below Adjust, matching Steve's screenshot!)
            pt.poly([(gx + 2, y + 5), (gx + 8, y + 5), (gx + 5, y + 10)], ppg.COLORS['ink'])
            pt.text(gx + 12, y + 1, clip_lbl[:34], size=10.5, bold=True)
            y += 18.0
            src_tab = sess.get('src_tab', 'SRC_GENERAL')
            y = pt.tabs(y, [('SRC_GENERAL', 'General'), ('INFO', 'Info'), ('VIDEO', 'Video')], src_tab)

            if src_tab == 'SRC_GENERAL':
                btn_row_w = 28.0 * 3 + 6.0
                path_w = max(100.0, gw - btn_row_w - 6.0)
                fp_disp = eb if ek == 'filepath' else _short_rel_path(img)
                pt.text_field(gx + 2, y, path_w, 'filepath', '', fp_disp, box_x=gx + 2, active=(ek == 'filepath'))
                bx = gx + 2 + path_w + 3.0
                pt.button(bx, y, 28, 18, 'SRC_USR', 'Usr')
                pt.button(bx + 30, y, 28, 18, 'SRC_RES', 'Res')
                pt.button(bx + 60, y, 28, 18, 'SRC_BROWSE', '...')
                y += 24.0

                xr = img.size[0] if img else 0
                yr = img.size[1] if img else 0
                col2_x = gx + gw * 0.5 + 4.0
                pt.text(gx + 4, y + 2, 'X Res.', size=9.8, color=ppg.COLORS['muted'])
                pt.capsule(gx + 54, y, gw * 0.5 - 58, 17, ppg.COLORS['entry_dark_dis'], border=ppg.COLORS['group_border'], rad=7)
                pt.text(gx + 60, y + 2, str(xr), size=9.8, color=ppg.COLORS['entry_dark_ink'])
                pt.text(col2_x, y + 2, 'Playback', size=9.6, color=ppg.COLORS['muted'])
                pt.capsule(col2_x + 58, y, gw * 0.5 - 64, 17, ppg.COLORS['entry_dark_dis'], border=ppg.COLORS['group_border'], rad=7)
                pt.text(col2_x + 64, y + 2, str(int(props.get('fps', 30))), size=9.8, color=ppg.COLORS['entry_dark_ink'])
                y += 21.0

                pt.text(gx + 4, y + 2, 'Y Res.', size=9.8, color=ppg.COLORS['muted'])
                pt.capsule(gx + 54, y, gw * 0.5 - 58, 17, ppg.COLORS['entry_dark_dis'], border=ppg.COLORS['group_border'], rad=7)
                pt.text(gx + 60, y + 2, str(yr), size=9.8, color=ppg.COLORS['entry_dark_ink'])
                pt.text(col2_x, y + 2, 'Frames', size=9.6, color=ppg.COLORS['muted'])
                pt.capsule(col2_x + 58, y, gw * 0.5 - 64, 17, ppg.COLORS['entry_dark_dis'], border=ppg.COLORS['group_border'], rad=7)
                pt.text(col2_x + 64, y + 2, str(int(getattr(img, 'frame_duration', 1) or 1)), size=9.8, color=ppg.COLORS['entry_dark_ink'])
                y += 26.0
            elif src_tab == 'INFO':
                full_fp = bpy.path.abspath(img.filepath) if img else ''
                pt.text(gx + 4, y + 2, f'File: {full_fp[-42:]}', size=9.4)
                pt.text(gx + 4, y + 18, f'Size: {img.size[0]}x{img.size[1]}  Depth: {img.depth}bit  Users: {img.users}' if img else 'No image', size=9.4)
                y += 40.0
            else:
                pt.text(gx + 4, y + 2, f'Source: {img.source if img else "-"}   Format: {img.file_format if img else "-"}', size=9.6)
                y += 26.0

        # Time Control Section (always accessible below Source or directly via top Time Control tab)
        pt.poly([(gx + 2, y + 5), (gx + 8, y + 5), (gx + 5, y + 10)], ppg.COLORS['ink'])
        pt.text(gx + 12, y + 1, 'Time Control', size=10.5, bold=True)
        y += 18.0
        tc_tab = sess.get('tc_tab', 'TC_GENERAL')
        y = pt.tabs(y, [('TC_GENERAL', 'General'), ('EXTRAP', 'Extrapolation'), ('WARP', 'Warp'), ('PARENT', 'Parent Clipping')], tc_tab)

        half = (gw - 6.0) * 0.5
        pt.group(gx, y, half, 66, 'Source Clipping')
        pt.text_field(gx + 8, y + 16, half - 16, 'in_frame', 'In', eb if ek == 'in_frame' else str(int(props['in_frame'])), box_x=gx + 64, active=(ek == 'in_frame'))
        pt.text_field(gx + 8, y + 38, half - 16, 'out_frame', 'Out', eb if ek == 'out_frame' else str(int(props['out_frame'])), box_x=gx + 64, active=(ek == 'out_frame'))

        rx = gx + half + 6.0
        pt.group(rx, y, half, 66, 'Info')
        pt.text(rx + 8, y + 18, 'Duration .... 1', size=9.6, color=ppg.COLORS['muted'])
        pt.text(rx + 8, y + 34, 'End Time .... 1', size=9.6, color=ppg.COLORS['muted'])
        pt.text(rx + 8, y + 50, 'Cycle Id .... 0', size=9.6, color=ppg.COLORS['muted'])
        y += 72.0

        pt.group(gx, y, half, 66, 'Time Reference')
        pt.text_field(gx + 8, y + 16, half - 16, 'start_offset', 'Start Offset', eb if ek == 'start_offset' else str(int(props['start_offset'])), box_x=gx + 76, active=(ek == 'start_offset'))
        pt.text_field(gx + 8, y + 38, half - 16, 'time_scale', 'Scale', eb if ek == 'time_scale' else f"{float(props['time_scale']):g}", box_x=gx + 76, active=(ek == 'time_scale'))
        y += 74.0
    finally:
        if prev_box is not None:
            gpu.state.scissor_set(*prev_box)
        gpu.state.scissor_test_set(False)

    # Clamp scrolled hits
    kept = pt.hits[:n_pre_hits]
    for kind, key, x0, y0, x1, y1, meta in pt.hits[n_pre_hits:]:
        cy0 = max(body_top, y0)
        cy1 = min(body_bot, y1)
        if cy1 > cy0 + 1.0:
            kept.append((kind, key, x0, cy0, x1, cy1, meta))
    pt.hits = kept

    sess['content_h'] = (y + scroll) - body_top + 8.0

    # Scrollbar
    if scroll_max > 1.0:
        sb_x = lw - 11.0
        pt.box(sb_x, body_top, 9, body_h, ppg.COLORS['slider_track'])
        thumb_h = max(24.0, body_h * (body_h / max(1.0, sess['content_h'])))
        thumb_y = body_top + (scroll / scroll_max) * (body_h - thumb_h)
        pt.border_round(sb_x + 1, thumb_y, 7, thumb_h, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
        pt.hits.append(('SCROLLBAR', 'SB', sb_x - 2, body_top, lw, body_top + body_h, (body_top, body_h, thumb_y, thumb_h, scroll_max)))

    # Bottom status line
    pt.box(0, body_bot, lw, lh - body_bot, ppg.COLORS['toolbar'])
    pt.box(0, body_bot, lw, 1, ppg.COLORS['rule'])
    status = sess.get('status') or (f'{img.name}  ({img.size[0]} x {img.size[1]})' if img else 'No image clip')
    pt.text(6, body_bot + 5, status[:52], size=9.2, color=ppg.COLORS['muted'])

    HITS[wptr] = pt


def _commit_edit(sess, context):
    ek = sess.get('edit_key')
    eb = (sess.get('edit_buf') or '').strip()
    sess['edit_key'] = None
    sess['edit_buf'] = ''
    img = bpy.data.images.get(sess.get('image_name', ''))
    if not ek or img is None:
        return
    if ek == 'filepath' and eb:
        p = Path(eb)
        if p.is_file():
            img.filepath = str(p)
            img.reload()
            sess['status'] = f'Reloaded {p.name}'
        return
    props = get_clip_props(img)
    try:
        if ek.startswith('SLD:'):
            pk = ek[4:]
            val = float(eb)
            bounds = sess.pop('edit_bounds', None)
            if bounds:
                val = max(bounds[0], min(bounds[1], val))
            props[pk] = round(val, 3)
        elif ek in {'in_frame', 'out_frame', 'start_offset'}:
            props[ek] = int(round(float(eb)))
        elif ek == 'time_scale':
            props[ek] = float(eb)
        save_clip_props(img, props)
    except ValueError:
        pass


class OPENXSI_OT_clip_browse_file(bpy.types.Operator):
    bl_idname = 'openxsi.clip_browse_file'
    bl_label = 'Select Image Clip File'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.hdr;*.exr;*.jpg;*.jpeg;*.png;*.tif;*.tiff;*.tga;*.pic', options={'HIDDEN'})
    image_name: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        img = bpy.data.images.get(self.image_name)
        if img and img.filepath:
            self.filepath = bpy.path.abspath(img.filepath)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        fp = bpy.path.abspath(self.filepath)
        img = bpy.data.images.get(self.image_name)
        if img is None or not fp or not Path(fp).is_file():
            return {'CANCELLED'}
        img.filepath = fp
        try:
            img.reload()
        except RuntimeError as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}
        _THUMB_CACHE.pop(img.name, None)
        for w in context.window_manager.windows:
            if w.screen:
                for a in w.screen.areas:
                    a.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_image_clip_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.image_clip_ppg_modal'
    bl_label = 'Image Clip PPG Interaction'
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

        img = bpy.data.images.get(sess.get('image_name', ''))

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                pt = HITS.get(self.win_ptr)
                if pt:
                    if key == '__SCROLL__':
                        ly = (pt.h - event.mouse_region_y) / pt.s
                        t = max(0.0, min(1.0, (ly - vmin - x0) / max(1.0, x1)))
                        sess['scroll'] = t * vmax
                        area.tag_redraw()
                    elif img is not None:
                        t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                        props = get_clip_props(img)
                        props[key] = round(vmin + t * (vmax - vmin), 3)
                        save_clip_props(img, props)
                        area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.value == 'PRESS':
            delta = -36.0 if event.type == 'WHEELUPMOUSE' else 36.0
            sess['scroll'] = max(0.0, float(sess.get('scroll', 0.0)) + delta)
            area.tag_redraw()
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
            kind, key, x0, y0, x1, y1, meta = hit
            sess['status'] = ''

            if kind == 'SCROLLBAR':
                c_top, v_h, th_y, th_h, m_scr = meta
                ly = (pt.h - event.mouse_region_y) / pt.s
                track_span = max(1.0, v_h - th_h)
                if th_y <= ly <= th_y + th_h:
                    grab_off = ly - th_y
                else:
                    grab_off = th_h * 0.5
                    t = max(0.0, min(1.0, (ly - grab_off - c_top) / track_span))
                    sess['scroll'] = t * m_scr
                self.drag = ('__SCROLL__', c_top, track_span, grab_off, m_scr)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if kind == 'TAB':
                if key in {'CLIP', 'TIME'}:
                    sess['top_tab'] = key
                    sess['scroll'] = 0.0
                elif key in {'SUB_GENERAL', 'ADJUST', 'TRANSFORM', 'TEXTURING'}:
                    sess['sub_tab'] = key
                elif key in {'SRC_GENERAL', 'INFO', 'VIDEO'}:
                    sess['src_tab'] = key
                elif key in {'TC_GENERAL', 'EXTRAP', 'WARP', 'PARENT'}:
                    sess['tc_tab'] = key
            elif img is not None:
                props = get_clip_props(img)
                if kind == 'TEXT':
                    sess['edit_key'] = key
                    sess['edit_buf'] = _short_rel_path(img) if key == 'filepath' else str(props.get(key, ''))
                elif kind == 'SLIDER_VAL' and key.startswith('SLD:'):
                    vmin, vmax, cur_v = meta
                    sess['edit_key'] = key
                    sess['edit_buf'] = f'{cur_v:g}'
                    sess['edit_bounds'] = (vmin, vmax)
                elif kind == 'SLIDER' and key.startswith('SLD:'):
                    pk = key[4:]
                    vmin, vmax = meta
                    t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                    props[pk] = round(vmin + t * (vmax - vmin), 3)
                    save_clip_props(img, props)
                    self.drag = (pk, x0, x1, vmin, vmax)
                elif kind == 'CHECK' and key.startswith('CHK:'):
                    pk = key[4:]
                    props[pk] = not bool(props.get(pk, False))
                    save_clip_props(img, props)
                elif kind == 'CHOICE':
                    if key == 'COLOR_PROFILE':
                        cur = props.get('color_profile', 'Linear')
                        props['color_profile'] = COLOR_PROFILES[(COLOR_PROFILES.index(cur) + 1) % len(COLOR_PROFILES)] if cur in COLOR_PROFILES else 'Linear'
                        save_clip_props(img, props)
                    elif key == 'ALPHA_MODE':
                        cur = img.alpha_mode if img.alpha_mode in ALPHA_MODES else 'STRAIGHT'
                        img.alpha_mode = ALPHA_MODES[(ALPHA_MODES.index(cur) + 1) % len(ALPHA_MODES)]
                elif kind == 'BTN':
                    if key == 'LOAD_PREVIEW':
                        sess['preview_loaded'] = img.name
                    elif key == 'EFF_ON':
                        props['effects_enabled'] = True
                        save_clip_props(img, props)
                        sess['status'] = 'Color Correction & Blur effects enabled'
                    elif key == 'EFF_OFF':
                        props['effects_enabled'] = False
                        save_clip_props(img, props)
                        sess['status'] = 'Effects disabled'
                    elif key in {'PREV_RELOAD', 'SRC_RES', 'RELOAD_IMG'}:
                        try:
                            img.reload()
                            _THUMB_CACHE.pop(img.name, None)
                            sess['status'] = f'Reloaded {img.name} from disk'
                        except RuntimeError as err:
                            sess['status'] = str(err)
                    elif key == 'SRC_USR':
                        sess['status'] = f'Path: {bpy.path.abspath(img.filepath)}'
                    elif key == 'SRC_BROWSE':
                        bpy.ops.openxsi.clip_browse_file('INVOKE_DEFAULT', image_name=img.name)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_clip_ppg(context, image):
    import softimage_ppg as ppg
    if isinstance(image, str):
        image = bpy.data.images.get(image)
    if image is None:
        return {'CANCELLED'}
    clip_lbl = _display_clip_name(image)
    title = f'Clips : {clip_lbl}'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, title, 356, 720)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = title
    SESSIONS[wptr] = {
        'win_ptr': wptr,
        'image_name': image.name,
        'top_tab': 'CLIP',
        'sub_tab': 'ADJUST',
        'src_tab': 'SRC_GENERAL',
        'tc_tab': 'TC_GENERAL',
        'scroll': 0.0,
        'content_h': 820.0,
        'edit_key': None,
        'edit_buf': '',
        'preview_loaded': None,
        'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.image_clip_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_image_clip_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.image_clip_ppg'
    bl_label = 'Image Clip Properties'
    image_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        return open_clip_ppg(context, self.image_name)


CLASSES = (
    OPENXSI_OT_clip_browse_file,
    OPENXSI_OT_image_clip_ppg_modal,
    OPENXSI_OT_image_clip_ppg,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_clip_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    _THUMB_CACHE.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
