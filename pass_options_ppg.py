"""Authentic Softimage 2015 SP2 Pass Options PPG ('Passes : <name> (Pass)').
Replaces the Blender popup in pass_manager.py with a scrollable GPU-rendered Softimage PPG
featuring Output | Movie | Archive | Slate | Pass Shaders tabs, token table, and live Blender wiring.
"""
import json
import re
from pathlib import Path

import bpy

PPG_FLAG = 'openxsi_pass_options_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> state dict
HITS = {}       # win_ptr -> Painter
MODALS = set()

FORMATS = ('pic', 'png', 'exr', 'tif', 'tga', 'jpg', 'mp4', 'mov')
CHANNELS = ('Main', 'Depth', 'Normal', 'Shadow', 'Diffuse', 'Glossy', 'Emit', 'Alpha')
RES_PRESETS = (
    ('4K', 3840, 2160),
    ('2K', 2048, 1080),
    ('HD 1080p', 1920, 1080),
    ('HD 720p', 1280, 720),
    ('NTSC', 720, 486),
    ('PAL', 720, 576),
    ('Square 1024', 1024, 1024),
)
MB_POS_MAP = (
    ('CENTER', 'Center on Frame'),
    ('START', 'Start on Frame'),
    ('END', 'End on Frame'),
)
TABS = (
    ('OUTPUT', 'Output'),
    ('MOVIE', 'Movie'),
    ('ARCHIVE', 'Archive'),
    ('SLATE', 'Slate'),
    ('SHADERS', 'Pass Shaders'),
)


def resolve_channel_filename(tpl, pass_name, channel='Main', frame=1, fmt='pic'):
    """Expand Softimage tokens: [Pass], [Framebuffer], [Frame], #### / #####."""
    s = (tpl or '[Pass]_[Framebuffer]').strip()
    s = re.sub(r'\[pass\]', pass_name or 'Pass', s, flags=re.I)
    s = re.sub(r'\[framebuffer\]', channel or 'Main', s, flags=re.I)
    if re.search(r'\[frame\]', s, flags=re.I):
        s = re.sub(r'\[frame\]', str(int(frame)), s, flags=re.I)
    elif '#' in s:
        s = re.sub(r'#+', lambda m: f'{int(frame):0{len(m.group(0))}d}', s, count=1)
    else:
        s = f'{s}.{int(frame)}'
    ext = fmt.lower().lstrip('.')
    if not s.lower().endswith('.' + ext):
        s = f'{s}.{ext}'
    return s


def _default_ui():
    return {
        'channels': [
            {'enabled': True, 'filename': '[Pass]_[Framebuffer]', 'format': 'pic', 'channel': 'Main'},
        ],
        'show_resolved': False,
        'selected_row': 0,
        'skip_rendered': False,
        'res_preset': '4K',
        'mb_override': False,
        'mb_offset': 0.0,
        'mb_deform': True,
        'field_override': False,
        'field_enable': False,
        'gamma_display': False,
        'selection_only': False,
        'movie_enable': False,
        'movie_codec': 'MP4 (H.264)',
        'movie_tpl': '[Pass].mp4',
        'movie_matte': True,
        'archive_dir': '',
    }


def load_ui(p):
    """Load persisted Pass Options UI metadata from pass IDProperty."""
    data = _default_ui()
    raw = p.get('openxsi_pass_ui', '') if p is not None else ''
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                data.update(loaded)
        except (ValueError, TypeError):
            pass
    if not isinstance(data.get('channels'), list):
        data['channels'] = _default_ui()['channels']
    return data


def save_ui(p, data):
    if p is not None:
        p['openxsi_pass_ui'] = json.dumps(data)


def _active_pass(context):
    import pass_manager as pm
    sc = context.scene
    pm.ensure(sc, context.view_layer)
    return pm.active(sc)


def _res_label_for(w, h):
    for name, pw, ph in RES_PRESETS:
        if int(w) == pw and int(h) == ph:
            return name
    return f'{int(w)}x{int(h)}'


def _mb_pos_label(code):
    for k, lbl in MB_POS_MAP:
        if k == code:
            return lbl
    return 'Center on Frame'


def _renderer_label(p):
    if p.use_scene_renderer:
        return 'Use Scene Render Options'
    return 'Cycles' if p.engine == 'CYCLES' else 'EEVEE'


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


def _set_title(win_ptr, title):
    win = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == win_ptr), None)
    if win is None or not win.screen:
        return
    win.screen['openxsi_ppg_title'] = title
    hwnd = win.screen.get('openxsi_settings_hwnd')
    if hwnd:
        try:
            import window_chrome
            _, types, user, _, _ = window_chrome._api()
            user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
            user.SetWindowTextW(hwnd, title)
            window_chrome.invalidate()
        except Exception:
            pass


def _commit_edit(sess, context):
    import pass_manager as pm
    ek = sess.get('edit_key')
    if not ek:
        return
    buf = sess.get('edit_buf', '')
    sc = context.scene
    p = _active_pass(context)
    ui = load_ui(p)

    try:
        if ek == 'pass_name':
            new_name = buf.strip()
            if new_name and p and new_name != p.name and new_name not in sc.view_layers:
                pm.capture(sc)
                layer = sc.view_layers.get(p.name)
                if layer is not None:
                    layer.name = new_name
                    p.name = new_name
                    sc.openxsi_pass_active = new_name
                    pm.apply(sc)
                    _set_title(sess['win_ptr'], f'Passes : {new_name} (Pass)')
        elif ek == 'row_filename':
            rows = ui['channels']
            idx = max(0, min(len(rows) - 1, int(ui.get('selected_row', 0)))) if rows else -1
            if idx >= 0 and buf.strip():
                rows[idx]['filename'] = buf.strip()
                save_ui(p, ui)
        elif ek in {'start', 'end', 'step'}:
            v = int(round(float(buf.strip())))
            if ek == 'step':
                v = max(1, min(100, v))
            target = sc.openxsi_pass_scene if (sess['tab'] == 'SCENE' or p.use_scene_frames) else p
            setattr(target, ek, v)
            if target == p and not p.use_scene_frames:
                if ek == 'start':
                    sc.frame_start = v
                elif ek == 'end':
                    sc.frame_end = v
                else:
                    sc.frame_step = v
        elif ek == 'mb_speed':
            v = max(0.0, min(2.0, float(buf.strip())))
            sc.render.motion_blur_shutter = v
        elif ek == 'mb_offset':
            ui['mb_offset'] = float(buf.strip())
            save_ui(p, ui)
        elif ek == 'movie_tpl':
            if buf.strip():
                ui['movie_tpl'] = buf.strip()
                save_ui(p, ui)
        elif ek == 'movie_fps':
            sc.render.fps = max(1, min(240, int(round(float(buf.strip())))))
        elif ek == 'archive_dir':
            ui['archive_dir'] = buf.strip()
            save_ui(p, ui)
        elif ek == 'slate_note':
            sc.render.stamp_note_text = buf
        elif ek in {'res_w', 'res_h', 'res_pct'}:
            v = int(round(float(buf.strip())))
            target = sc.openxsi_pass_scene if sess['tab'] == 'SCENE' else p
            if ek == 'res_w':
                target.width = max(4, min(65536, v))
            elif ek == 'res_h':
                target.height = max(4, min(65536, v))
            else:
                target.percentage = max(1, min(100, v))
            pm.apply(sc)
    except (ValueError, TypeError, RuntimeError) as err:
        sess['error'] = str(err)

    sess['edit_key'] = None
    sess['edit_buf'] = ''


def _draw_pass_options():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    import softimage_ppg as ppg

    sc = context.scene
    p = _active_pass(context)
    if p is None:
        return
    ui = load_ui(p)
    scale = float(context.preferences.system.ui_scale or 1.0)
    pt = ppg.Painter(context.region, scale)
    lw = pt.w / pt.s
    lh = pt.h / pt.s

    tab = sess['tab']
    header_title = 'Scene Render Options' if tab == 'SCENE' else p.name
    pt.background(header_title)

    # Fixed footer height & clip bounds for scrollable body
    footer_h = 34.0
    if tab in {'SCENE', 'VISIBILITY'}:
        body_top = 48.0
    else:
        body_top = pt.tabs(46, TABS, tab)
    body_bot = lh - footer_h
    body_h = max(60.0, body_bot - body_top)

    scroll_max = max(0.0, float(sess.get('content_h', body_h)) - body_h)
    scroll = max(0.0, min(scroll_max, float(sess.get('scroll', 0.0))))
    sess['scroll'] = scroll
    sess['body_top'] = body_top
    sess['body_bot'] = body_bot

    sb_w = 10.0 if scroll_max > 1.0 else 0.0
    gx = 6.0
    gw = lw - 12.0 - sb_w
    ix = gx + 8.0
    iw = gw - 16.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    # Clip scrollable region using GPU scissor
    import gpu
    prev_box = gpu.state.scissor_get() if hasattr(gpu.state, 'scissor_get') else None
    y_sc_bot = int(max(0, round((lh - body_bot) * pt.s)))
    y_sc_h = int(max(1, round((body_bot - body_top) * pt.s)))
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(0, y_sc_bot, int(pt.w), y_sc_h)

    y = body_top - scroll
    n_pre_hits = len(pt.hits)

    try:
        if tab == 'OUTPUT':
            # 1. Pass Name
            pt.group(gx, y, gw, 38, 'Pass Name')
            pt.text_field(ix, y + 15, iw, 'pass_name', '', eb if ek == 'pass_name' else p.name, box_x=ix, active=(ek == 'pass_name'))
            y += 44

            # 2. Pass Renderer
            pt.group(gx, y, gw, 38, 'Pass Renderer')
            pt.choice(ix, y + 15, iw, 'RENDERER', '', _renderer_label(p), box_x=ix)
            y += 44

            # 3. Render Channels Output
            rows = ui['channels']
            sel_idx = max(0, min(len(rows) - 1, int(ui.get('selected_row', 0)))) if rows else -1
            row_h = 18.0
            vis_rows = max(2, min(6, len(rows) + 1))
            tbl_h = 18.0 + vis_rows * row_h
            grp_h = 20.0 + tbl_h + 26.0
            pt.group(gx, y, gw, grp_h, 'Render Channels Output')

            tx, ty, tw = ix, y + 16, iw
            col_ck = 20.0
            col_fmt = 46.0
            col_ch = 56.0
            col_fn = max(80.0, tw - col_ck - col_fmt - col_ch)
            # Table frame & header
            pt.box(tx, ty, tw, tbl_h, (0.94, 0.94, 0.94, 1.0))
            pt.box(tx, ty, tw, 18, ppg.COLORS['btn'])
            pt.box(tx, ty + 18, tw, 1, ppg.COLORS['line'])
            pt.box(tx + col_ck, ty, 1, tbl_h, ppg.COLORS['group_border'])
            pt.box(tx + col_ck + col_fn, ty, 1, tbl_h, ppg.COLORS['group_border'])
            pt.box(tx + col_ck + col_fn + col_fmt, ty, 1, tbl_h, ppg.COLORS['group_border'])
            pt.text(tx + col_ck + 4, ty + 3, 'Filename', size=9.6, bold=True)
            pt.text(tx + col_ck + col_fn + 3, ty + 3, 'Format', size=9.6, bold=True)
            pt.text(tx + col_ck + col_fn + col_fmt + 3, ty + 3, 'Channel', size=9.6, bold=True)
            pt.box(tx, ty, tw, 1, ppg.COLORS['line'])
            pt.box(tx, ty + tbl_h - 1, tw, 1, ppg.COLORS['line'])
            pt.box(tx, ty, 1, tbl_h, ppg.COLORS['line'])
            pt.box(tx + tw - 1, ty, 1, tbl_h, ppg.COLORS['line'])

            for r_i, row in enumerate(rows[:6]):
                ry = ty + 18 + r_i * row_h
                if r_i == sel_idx:
                    pt.box(tx + 1, ry, tw - 2, row_h, (0.76, 0.81, 0.87, 1.0))
                pt.box(tx + 1, ry + row_h - 1, tw - 2, 1, (0.86, 0.86, 0.86, 1.0))
                # Checkbox
                cbx, cby = tx + 4, ry + 3
                pt.border_round(cbx, cby, 12, 12, ppg.COLORS['check_bg'], radius=2, border=ppg.COLORS['line'])
                if row.get('enabled', True):
                    pt.stroke([(cbx + 2.2, cby + 6.3), (cbx + 4.8, cby + 9.2), (cbx + 9.6, cby + 3.2)], width=1.6, color=ppg.COLORS['check_on'])
                pt.hits.append(('BTN', f'ROW_CK:{r_i}', tx, ry, tx + col_ck, ry + row_h, None))

                # Filename
                fn_raw = row.get('filename', '[Pass]_[Framebuffer]')
                if r_i == sel_idx and ek == 'row_filename':
                    pt.box(tx + col_ck + 1, ry + 1, col_fn - 2, row_h - 2, ppg.COLORS['entry_dark'])
                    pt.text(tx + col_ck + 4, ry + 3, (eb + '|')[:28], size=9.4, color=ppg.COLORS['entry_dark_ink'])
                else:
                    fn_disp = (
                        resolve_channel_filename(fn_raw, p.name, row.get('channel', 'Main'), sc.frame_current, row.get('format', 'pic'))
                        if ui.get('show_resolved') else fn_raw
                    )
                    pt.text(tx + col_ck + 4, ry + 3, fn_disp[:28], size=9.4, color=ppg.COLORS['ink'])
                pt.hits.append(('BTN', f'ROW_SEL:{r_i}', tx + col_ck, ry, tx + col_ck + col_fn, ry + row_h, None))

                # Format
                pt.text(tx + col_ck + col_fn + 4, ry + 3, str(row.get('format', 'pic')), size=9.4, color=ppg.COLORS['ink'])
                pt.hits.append(('BTN', f'ROW_FMT:{r_i}', tx + col_ck + col_fn, ry, tx + col_ck + col_fn + col_fmt, ry + row_h, None))

                # Channel
                pt.text(tx + col_ck + col_fn + col_fmt + 4, ry + 3, str(row.get('channel', 'Main')), size=9.4, color=ppg.COLORS['ink'])
                pt.hits.append(('BTN', f'ROW_CH:{r_i}', tx + col_ck + col_fn + col_fmt, ry, tx + tw, ry + row_h, None))

            # Bottom row: Show Resolved + Add... / Edit... / Remove
            by = ty + tbl_h + 5
            pt.checkbox(tx, by, 'SHOW_RESOLVED', 'Show Resolved', bool(ui.get('show_resolved')))
            bw_sm = 52.0
            rx = tx + tw - (bw_sm * 3 + 8)
            pt.button(rx, by - 1, bw_sm, 18, 'CH_ADD', 'Add...')
            pt.button(rx + bw_sm + 4, by - 1, bw_sm, 18, 'CH_EDIT', 'Edit...')
            pt.button(rx + 2 * (bw_sm + 4), by - 1, bw_sm, 18, 'CH_REM', 'Remove')
            y += grp_h + 6

            # 4. Pass Frames (left) + Skip Frames (right)
            skip_w = 88.0
            pf_w = gw - skip_w - 6.0
            pt.group(gx, y, pf_w, 40, 'Pass Frames')
            pf_label = 'Use Scene Render Options' if p.use_scene_frames else 'Frame Range'
            pt.choice(ix, y + 16, pf_w - 16, 'USE_SCENE_FRAMES', '', pf_label, box_x=ix)

            pt.group(gx + pf_w + 6, y, skip_w, 40, 'Skip Frames')
            pt.checkbox_right(gx + pf_w + 14, y + 15, skip_w - 16, 'SKIP_RENDERED', 'Skip', bool(ui.get('skip_rendered')), dot_leader=False)
            y += 45

            # 5. Start / End / Step mini boxes
            fr_en = not p.use_scene_frames
            fr_src = sc.openxsi_pass_scene if p.use_scene_frames else p
            mw = (gw - 12.0) / 3.0
            for idx_m, (m_key, m_lbl) in enumerate((('start', 'Start'), ('end', 'End'), ('step', 'Step'))):
                mx = gx + idx_m * (mw + 6.0)
                pt.group(mx, y, mw, 38, m_lbl)
                val_s = eb if ek == m_key else str(getattr(fr_src, m_key))
                pt.text_field(mx + 6, y + 15, mw - 12, m_key, '', val_s, box_x=mx + 6, active=(ek == m_key), enabled=fr_en)
            y += 44

            # 6. Pass Camera
            pt.group(gx, y, gw, 40, 'Pass Camera')
            cam_name = p.camera.name if p.camera else (sc.camera.name if sc.camera else '(none)')
            pt.choice(ix, y + 16, iw - 102, 'CAMERA', '', cam_name, box_x=ix)
            pt.button(ix + iw - 96, y + 16, 96, 18, 'INSPECT_CAM', 'Inspect Camera')
            y += 46

            # 7. Pass Output Resolution
            res_ov = not p.use_scene_resolution
            res_src = p if res_ov else sc.openxsi_pass_scene
            pt.group(gx, y, gw, 84, 'Pass Output Resolution')
            pt.checkbox_right(ix, y + 15, iw, 'RES_OVERRIDE', 'Override Scene Render Options', res_ov)
            res_lbl = ui.get('res_preset') if res_ov else _res_label_for(res_src.width, res_src.height)
            pt.choice(ix, y + 37, iw - 102, 'RES_PRESET', '', res_lbl, box_x=ix, enabled=res_ov)
            pt.button(ix + iw - 96, y + 37, 96, 18, 'RES_FORMATS', f'{res_src.width}x{res_src.height}')
            pt.button(ix, y + 60, 134, 18, 'UPDATE_FROM_CAM', 'Update From Camera')
            pt.text(ix + 144, y + 63, f'Scale: {res_src.percentage}%', size=9.4, color=ppg.COLORS['muted'])
            y += 90

            # 8. Pass Motion Blur
            mb_en = bool(sc.render.use_motion_blur)
            mb_ov = bool(ui.get('mb_override', False))
            mb_sub = mb_en and mb_ov
            pt.group(gx, y, gw, 102, 'Pass Motion Blur')
            pt.checkbox_right(ix, y + 15, iw, 'MB_ENABLE', 'Enable Motion Blur', mb_en)
            pt.checkbox_right(ix, y + 35, iw, 'MB_OVERRIDE', 'Override Scene Render Options', mb_ov, enabled=mb_en)
            half = (iw - 10.0) * 0.5
            spd_s = eb if ek == 'mb_speed' else f'{sc.render.motion_blur_shutter:.2f}'
            pt.text_field(ix, y + 57, half, 'mb_speed', 'Speed', spd_s, box_x=ix + 48, active=(ek == 'mb_speed'), enabled=mb_sub)
            pt.choice(ix + half + 10, y + 57, half, 'MB_POS', '', _mb_pos_label(sc.render.motion_blur_position), box_x=ix + half + 10, enabled=mb_sub)
            off_s = eb if ek == 'mb_offset' else f'{float(ui.get("mb_offset", 0.0)):g}'
            pt.text_field(ix, y + 79, half, 'mb_offset', 'Offset', off_s, box_x=ix + 48, active=(ek == 'mb_offset'), enabled=mb_sub)
            pt.checkbox_right(ix + half + 10, y + 79, half, 'MB_DEFORM', 'Deformation Blur', bool(ui.get('mb_deform', True)), enabled=mb_sub)
            y += 108

            # 9. Pass Field Rendering
            fld_ov = bool(ui.get('field_override', False))
            pt.group(gx, y, gw, 58, 'Pass Field Rendering')
            pt.checkbox_right(ix, y + 15, iw, 'FIELD_OV', 'Override Scene Render Options', fld_ov)
            pt.checkbox_right(ix, y + 36, iw, 'FIELD_EN', 'Enable Fields', bool(ui.get('field_enable', False)), enabled=fld_ov)
            y += 64

            # 10. Pass Crop Window
            pt.group(gx, y, gw, 38, 'Pass Crop Window')
            pt.checkbox_right(ix, y + 15, iw, 'CROP_EN', 'Enable Crop', bool(sc.render.use_border))
            y += 44

            # 11. Pass Gamma Correction
            pt.group(gx, y, gw, 38, 'Pass Gamma Correction')
            pt.checkbox_right(ix, y + 15, iw, 'GAMMA_DISP', 'Apply Display Gamma Correction', bool(ui.get('gamma_display', False)))
            y += 44

            # 12. Selection Rendering
            pt.group(gx, y, gw, 38, 'Selection Rendering')
            pt.checkbox_right(ix, y + 15, iw, 'SEL_ONLY', 'Render Selection Only', bool(ui.get('selection_only', False)))
            y += 46

        elif tab == 'MOVIE':
            pt.group(gx, y, gw, 150, 'Single-Video Pass Output')
            pt.checkbox_right(ix, y + 16, iw, 'MOV_EN', 'Encode Single Video on Render', bool(ui.get('movie_enable', False)))
            pt.choice(ix, y + 38, iw, 'MOV_CODEC', 'Format', ui.get('movie_codec', 'MP4 (H.264)'), box_x=ix + 96)
            pt.text_field(ix, y + 62, iw, 'movie_tpl', 'Filename', eb if ek == 'movie_tpl' else ui.get('movie_tpl', '[Pass].mp4'), box_x=ix + 96, active=(ek == 'movie_tpl'))
            pt.text_field(ix, y + 86, iw, 'movie_fps', 'FPS', eb if ek == 'movie_fps' else str(sc.render.fps), box_x=ix + 96, active=(ek == 'movie_fps'))
            pt.checkbox_right(ix, y + 112, iw, 'MOV_MATTE', 'Auto-Composite Matte Shadow + Reflection', bool(ui.get('movie_matte', True)))
            y += 158

            pt.button(gx, y, gw, 24, 'RENDER_MOVIE', 'Render Pass to Single Video File')
            y += 32
            pt.text(gx + 4, y, 'Wraps all pass frames into 1 playable .mp4 / .mov via Blender VSE.', size=9.2, color=ppg.COLORS['muted'])
            y += 22

        elif tab == 'ARCHIVE':
            pt.group(gx, y, gw, 134, 'Render Archive / Pass Export')
            ad = ui.get('archive_dir', '') or '(default: ./exports)'
            pt.text_field(ix, y + 18, iw, 'archive_dir', 'Export Dir', eb if ek == 'archive_dir' else ad, box_x=ix + 82, active=(ek == 'archive_dir'))
            pt.button(ix, y + 44, iw, 20, 'EXP_CURRENT', 'Export Current Pass (.pass.json)')
            pt.button(ix, y + 68, iw, 20, 'EXP_SELECTED', 'Export Selected Passes (.pass.json)')
            pt.button(ix, y + 92, iw, 20, 'EXP_ALL', 'Export All Passes (.pass.json)')
            y += 142

            pt.group(gx, y, gw, 50, 'Object Archive')
            pt.button(ix, y + 18, iw, 22, 'EXP_OBJ', 'Export Selected Object... (.fbx/.obj/.glb/.abc)')
            y += 58

        elif tab == 'SLATE':
            st_en = bool(sc.render.use_stamp)
            pt.group(gx, y, gw, 220, 'Render Slate / Metadata Burn-In')
            pt.checkbox_right(ix, y + 16, iw, 'SLATE_EN', 'Enable Slate / Stamp', st_en)
            pt.text_field(ix, y + 40, iw, 'slate_note', 'Note', eb if ek == 'slate_note' else sc.render.stamp_note_text, box_x=ix + 64, active=(ek == 'slate_note'), enabled=st_en)
            pt.checkbox_right(ix, y + 66, iw, 'ST_FRAME', 'Frame Number', bool(sc.render.use_stamp_frame), enabled=st_en)
            pt.checkbox_right(ix, y + 86, iw, 'ST_TIME', 'Timecode', bool(sc.render.use_stamp_time), enabled=st_en)
            pt.checkbox_right(ix, y + 106, iw, 'ST_CAM', 'Camera Name', bool(sc.render.use_stamp_camera), enabled=st_en)
            pt.checkbox_right(ix, y + 126, iw, 'ST_SCENE', 'Scene Name', bool(sc.render.use_stamp_scene), enabled=st_en)
            pt.checkbox_right(ix, y + 146, iw, 'ST_FILE', 'Filename', bool(sc.render.use_stamp_filename), enabled=st_en)
            pt.checkbox_right(ix, y + 166, iw, 'ST_RT', 'Render Time', bool(sc.render.use_stamp_render_time), enabled=st_en)
            pt.slider(ix, y + 190, iw, 'SLD:stamp_font_size', 'Font Size', float(sc.render.stamp_font_size), 8.0, 64.0, fmt='{:.0f}', box_x=ix + 92, val_w=38, enabled=st_en)
            y += 228

        elif tab == 'SHADERS':
            w_obj = sc.openxsi_pass_scene.world if p.use_scene_world else p.world
            env_items = []
            if w_obj is not None:
                env_meta = {}
                if w_obj.get('openxsi_native_environment'):
                    try:
                        env_meta = json.loads(w_obj['openxsi_native_environment'])
                    except (ValueError, TypeError):
                        env_meta = {}
                env_items.append(env_meta.get('name') or w_obj.name)

            sel_blue = (0.04, 0.48, 0.84, 1.0)
            list_bg = (0.23, 0.23, 0.23, 1.0)
            btn_col_w = 64.0
            list_w = max(120.0, iw - btn_col_w - 8.0)
            btn_x = ix + list_w + 8.0

            def _draw_shader_list(y_top, box_h, title, items, sel_idx, row_prefix, add_key, rem_key, show_inspect=False):
                pt.group(gx, y_top, gw, box_h, title)
                ly = y_top + 16.0
                lh_box = box_h - 24.0
                pt.box(ix, ly, list_w, lh_box, list_bg)
                pt.box(ix, ly, list_w, 1, ppg.COLORS['border_dark'])
                pt.box(ix, ly + lh_box - 1, list_w, 1, ppg.COLORS['bevel_hi'])
                pt.box(ix, ly, 1, lh_box, ppg.COLORS['border_dark'])
                pt.box(ix + list_w - 1, ly, 1, lh_box, ppg.COLORS['bevel_hi'])
                for r_i, label in enumerate(items[:4]):
                    ry = ly + 2.0 + r_i * 18.0
                    is_sel = (r_i == sel_idx)
                    if is_sel:
                        pt.box(ix + 1, ry, list_w - 2, 17, sel_blue)
                    pt.text(ix + 5, ry + 2, label[:30], size=9.8, color=(0.98, 0.98, 0.98, 1.0))
                    pt.hits.append(('BTN', f'{row_prefix}:{r_i}', ix + 1, ry, ix + list_w - 1, ry + 17, None))
                pt.button(btn_x, ly, btn_col_w, 20, add_key, 'Add')
                pt.button(btn_x, ly + 24, btn_col_w, 20, rem_key, 'Remove')
                if show_inspect and items:
                    pt.button(btn_x, ly + 50, btn_col_w, 20, 'ENV_INSPECT', 'Inspect')

            # 1. Environment (matches Softimage Pass Shaders layout; double-click opens Redshift_Environment PPG!)
            env_sel = int(sess.get('env_sel', 0)) if env_items else -1
            _draw_shader_list(y, 122.0, 'Environment', env_items, env_sel, 'ENV_ROW', 'ENV_ADD', 'ENV_REM', show_inspect=True)
            y += 128.0

            # 2. Output
            out_items = list(ui.get('output_shaders', []))
            out_sel = int(sess.get('out_sel', 0)) if out_items else -1
            _draw_shader_list(y, 108.0, 'Output', out_items, out_sel, 'OUT_ROW', 'OUT_ADD', 'OUT_REM')
            y += 114.0

            # 3. Volume
            vol_items = []
            try:
                import redshift_options_ppg as ro
                if ro.is_fog_enabled(sc):
                    vol_items.append('Redshift_VolumeScattering')
            except Exception:
                pass
            vol_sel = int(sess.get('vol_sel', 0)) if vol_items else -1
            _draw_shader_list(y, 108.0, 'Volume', vol_items, vol_sel, 'VOL_ROW', 'VOL_ADD', 'VOL_REM')
            y += 114.0

            # 4. Lens
            pt.group(gx, y, gw, 44.0, 'Lens')
            lens_lbl = str(ui.get('lens_mode', 'Use Only Camera Lens Shaders'))
            pt.choice(ix, y + 17.0, iw, 'LENS_MODE', '', lens_lbl, box_x=ix)
            y += 50.0

        elif tab == 'VISIBILITY':
            pt.button(gx, y, 120, 20, 'BACK_OUTPUT', '< Back to Output')
            y += 28
            pt.group(gx, y, gw, max(120, 26 + len(p.visibility) * 19), 'Object Visibility (Viewport / Render)')
            ry = y + 18
            for idx_v, row in enumerate(p.visibility[:40]):
                if not row.object:
                    continue
                pt.text(ix, ry + 2, row.object.name[:24], size=9.6, color=ppg.COLORS['ink'])
                pt.button(ix + iw - 96, ry, 44, 16, f'VIS_VP:{idx_v}', 'Eye' if row.viewport else 'Hid', active=bool(row.viewport))
                pt.button(ix + iw - 48, ry, 48, 16, f'VIS_RN:{idx_v}', 'Ren' if row.render else 'Off', active=bool(row.render))
                ry += 19
            y = ry + 14

        else:  # SCENE
            tgt = sc.openxsi_pass_scene
            pt.group(gx, y, gw, 42, 'Scene Renderer')
            pt.choice(ix, y + 16, iw, 'SC_ENGINE', 'Renderer', 'Cycles' if tgt.engine == 'CYCLES' else 'EEVEE', box_x=ix + 96)
            y += 48
            pt.group(gx, y, gw, 66, 'Scene Frame Settings')
            bw3 = (iw - 12.0) / 3.0
            for idx_m, (m_key, m_lbl) in enumerate((('start', 'Start'), ('end', 'End'), ('step', 'Step'))):
                mx = ix + idx_m * (bw3 + 6.0)
                pt.text_field(mx, y + 20, bw3, m_key, m_lbl, eb if ek == m_key else str(getattr(tgt, m_key)), box_x=mx + 34, active=(ek == m_key))
            y += 72
            pt.group(gx, y, gw, 68, 'Scene Output Resolution')
            pt.text_field(ix, y + 18, bw3, 'res_w', 'W', eb if ek == 'res_w' else str(tgt.width), box_x=ix + 20, active=(ek == 'res_w'))
            pt.text_field(ix + bw3 + 6, y + 18, bw3, 'res_h', 'H', eb if ek == 'res_h' else str(tgt.height), box_x=ix + bw3 + 26, active=(ek == 'res_h'))
            pt.text_field(ix + 2 * (bw3 + 6), y + 18, bw3, 'res_pct', '%', eb if ek == 'res_pct' else str(tgt.percentage), box_x=ix + 2 * (bw3 + 6) + 20, active=(ek == 'res_pct'))
            pt.button(ix, y + 42, iw, 18, 'OPEN_RS_OPT', 'Open Redshift Options (Cycles)...')
            y += 76
    finally:
        if prev_box is not None:
            gpu.state.scissor_set(*prev_box)
        gpu.state.scissor_test_set(False)

    # Clamp scrolled hit rects to [body_top, body_bot] so hidden controls never steal clicks
    kept = pt.hits[:n_pre_hits]
    for kind, key, x0, y0, x1, y1, meta in pt.hits[n_pre_hits:]:
        cy0 = max(body_top, y0)
        cy1 = min(body_bot, y1)
        if cy1 > cy0 + 1.0:
            kept.append((kind, key, x0, cy0, x1, cy1, meta))
    pt.hits = kept

    sess['content_h'] = (y + scroll) - body_top + 6.0

    # Scrollbar (only when content exceeds viewport)
    if scroll_max > 1.0:
        sb_x = lw - 11.0
        pt.box(sb_x, body_top, 9, body_h, ppg.COLORS['slider_track'])
        thumb_h = max(24.0, body_h * (body_h / max(1.0, sess['content_h'])))
        thumb_y = body_top + (scroll / scroll_max) * (body_h - thumb_h)
        pt.border_round(sb_x + 1, thumb_y, 7, thumb_h, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])

    # Fixed footer bar
    fy = lh - footer_h
    pt.box(0, fy, lw, footer_h, ppg.COLORS['toolbar'])
    pt.box(0, fy, lw, 1, ppg.COLORS['rule'])
    if sess.get('error'):
        pt.text(8, fy - 15, str(sess['error'])[:52], size=9.0, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        pt.text(8, fy - 15, str(sess['status'])[:52], size=9.0, color=(0.08, 0.28, 0.10, 1.0))
    bw4 = (lw - 24.0) / 4.0
    pt.button(6, fy + 6, bw4, 21, 'ACT_PREVIEW', 'Preview')
    pt.button(6 + bw4 + 4, fy + 6, bw4, 21, 'ACT_RENDER', 'Render Pass')
    pt.button(6 + 2 * (bw4 + 4), fy + 6, bw4, 21, 'ACT_VIS', 'Visibility')
    pt.button(6 + 3 * (bw4 + 4), fy + 6, bw4, 21, 'CLOSE', 'Close')

    HITS[wptr] = pt


def _ensure_rs_env_nodes(w_obj):
    if not w_obj or not w_obj.use_nodes or not w_obj.node_tree:
        return None
    nt = w_obj.node_tree
    if nt.nodes.get('Background/Refraction') and nt.nodes.get('Reflections') and nt.nodes.get('GI'):
        return nt
    tex_n = next((n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT'), None)
    if tex_n and tex_n.image:
        import native_pass_import as npi
        try:
            env = json.loads(w_obj.get('openxsi_native_environment') or '{}')
        except (ValueError, TypeError):
            env = {}
        env.setdefault('progid', 'Redshift.environment-environment.1.0')
        env.setdefault('name', 'Redshift_Environment')
        npi.build_environment_tree(w_obj, env, tex_n.image)
    return w_obj.node_tree


def _apply_slider(context, key, val):
    import math as _math
    sc = context.scene
    p = _active_pass(context)
    if key == 'SLD:stamp_font_size':
        sc.render.stamp_font_size = int(round(val))
    elif key in {'ENV_STRENGTH', 'ENV_BG', 'ENV_REFL', 'ENV_GI', 'ENV_ROTY'} and p:
        w_obj = sc.openxsi_pass_scene.world if p.use_scene_world else p.world
        nt = _ensure_rs_env_nodes(w_obj)
        if not nt:
            return
        if key == 'ENV_BG':
            n = nt.nodes.get('Background/Refraction')
            if n:
                n.inputs['Strength'].default_value = float(val)
        elif key in {'ENV_REFL', 'ENV_STRENGTH'}:
            n = nt.nodes.get('Reflections') or next((x for x in nt.nodes if x.type == 'BACKGROUND'), None)
            if n:
                n.inputs['Strength'].default_value = float(val)
        elif key == 'ENV_GI':
            n = nt.nodes.get('GI') or nt.nodes.get('Reflections')
            if n:
                n.inputs['Strength'].default_value = float(val)
        elif key == 'ENV_ROTY':
            mp_n = nt.nodes.get('Environment Transform') or next((x for x in nt.nodes if x.type == 'MAPPING'), None)
            if mp_n:
                cur = list(mp_n.inputs['Rotation'].default_value)
                cur[2] = _math.radians(float(val))
                mp_n.inputs['Rotation'].default_value = tuple(cur)


def _handle_click(context, sess, hit, mouse_x):
    import pass_manager as pm
    kind, key, x0, y0, x1, y1, meta = hit
    sc = context.scene
    p = _active_pass(context)
    ui = load_ui(p)
    win_ptr = sess['win_ptr']

    if kind == 'TAB':
        sess['tab'] = key
        sess['scroll'] = 0.0
        return True
    if kind == 'TEXT':
        sess['edit_key'] = key
        if key == 'pass_name':
            sess['edit_buf'] = p.name
        elif key in {'start', 'end', 'step'}:
            src = sc.openxsi_pass_scene if (sess['tab'] == 'SCENE' or p.use_scene_frames) else p
            sess['edit_buf'] = str(getattr(src, key))
        elif key == 'mb_speed':
            sess['edit_buf'] = f'{sc.render.motion_blur_shutter:.2f}'
        elif key == 'mb_offset':
            sess['edit_buf'] = f'{float(ui.get("mb_offset", 0.0)):g}'
        elif key == 'movie_tpl':
            sess['edit_buf'] = str(ui.get('movie_tpl', '[Pass].mp4'))
        elif key == 'movie_fps':
            sess['edit_buf'] = str(sc.render.fps)
        elif key == 'archive_dir':
            sess['edit_buf'] = str(ui.get('archive_dir', ''))
        elif key == 'slate_note':
            sess['edit_buf'] = str(sc.render.stamp_note_text)
        elif key in {'res_w', 'res_h', 'res_pct'}:
            src = sc.openxsi_pass_scene if sess['tab'] == 'SCENE' else p
            attr = {'res_w': 'width', 'res_h': 'height', 'res_pct': 'percentage'}[key]
            sess['edit_buf'] = str(getattr(src, attr))
        return True
    if kind == 'SLIDER':
        pt = HITS.get(win_ptr)
        if pt:
            vmin, vmax = meta
            t = max(0.0, min(1.0, (mouse_x / pt.s - x0) / max(1.0, x1 - x0)))
            _apply_slider(context, key, vmin + t * (vmax - vmin))
        return ('SLIDER', key, x0, x1, meta[0], meta[1])
    if kind == 'CHECK':
        if key == 'SHOW_RESOLVED':
            ui['show_resolved'] = not bool(ui.get('show_resolved'))
            save_ui(p, ui)
        elif key == 'SKIP_RENDERED':
            ui['skip_rendered'] = not bool(ui.get('skip_rendered'))
            sc.render.use_overwrite = not ui['skip_rendered']
            save_ui(p, ui)
        elif key == 'RES_OVERRIDE':
            p.use_scene_resolution = not p.use_scene_resolution
            pm.apply(sc)
        elif key == 'MB_ENABLE':
            sc.render.use_motion_blur = not sc.render.use_motion_blur
        elif key == 'MB_OVERRIDE':
            ui['mb_override'] = not bool(ui.get('mb_override'))
            save_ui(p, ui)
        elif key == 'MB_DEFORM':
            ui['mb_deform'] = not bool(ui.get('mb_deform', True))
            if hasattr(sc.cycles, 'use_motion_blur'):
                sc.cycles.use_motion_blur = ui['mb_deform']
            save_ui(p, ui)
        elif key == 'FIELD_OV':
            ui['field_override'] = not bool(ui.get('field_override'))
            save_ui(p, ui)
        elif key == 'FIELD_EN':
            ui['field_enable'] = not bool(ui.get('field_enable'))
            save_ui(p, ui)
        elif key == 'CROP_EN':
            sc.render.use_border = not sc.render.use_border
            sc.render.use_crop_to_border = sc.render.use_border
        elif key == 'GAMMA_DISP':
            ui['gamma_display'] = not bool(ui.get('gamma_display'))
            sc.view_settings.view_transform = 'AgX' if ui['gamma_display'] else 'Standard'
            save_ui(p, ui)
        elif key == 'SEL_ONLY':
            ui['selection_only'] = not bool(ui.get('selection_only'))
            save_ui(p, ui)
        elif key == 'MOV_EN':
            ui['movie_enable'] = not bool(ui.get('movie_enable'))
            save_ui(p, ui)
        elif key == 'MOV_MATTE':
            ui['movie_matte'] = not bool(ui.get('movie_matte', True))
            save_ui(p, ui)
        elif key == 'SLATE_EN':
            sc.render.use_stamp = not sc.render.use_stamp
        elif key == 'ST_FRAME':
            sc.render.use_stamp_frame = not sc.render.use_stamp_frame
        elif key == 'ST_TIME':
            sc.render.use_stamp_time = not sc.render.use_stamp_time
        elif key == 'ST_CAM':
            sc.render.use_stamp_camera = not sc.render.use_stamp_camera
        elif key == 'ST_SCENE':
            sc.render.use_stamp_scene = not sc.render.use_stamp_scene
        elif key == 'ST_FILE':
            sc.render.use_stamp_filename = not sc.render.use_stamp_filename
        elif key == 'ST_RT':
            sc.render.use_stamp_render_time = not sc.render.use_stamp_render_time
        elif key == 'ENV_SCENE':
            p.use_scene_world = not p.use_scene_world
            pm.apply(sc)
        elif key == 'ENV_GI_MATTE':
            w_obj = sc.openxsi_pass_scene.world if p.use_scene_world else p.world
            if w_obj:
                try:
                    em = json.loads(w_obj.get('openxsi_native_environment') or '{}')
                except (ValueError, TypeError):
                    em = {}
                ep = em.setdefault('parameters', {})
                ep['giAffectsMatteShadow'] = not bool(ep.get('giAffectsMatteShadow', False))
                w_obj['openxsi_native_environment'] = json.dumps(em)
        return True
    if kind == 'CHOICE':
        if key == 'RENDERER':
            if p.use_scene_renderer:
                p.use_scene_renderer = False; p.engine = 'CYCLES'
            elif p.engine == 'CYCLES':
                p.engine = 'BLENDER_EEVEE'
            else:
                p.use_scene_renderer = True
            pm.apply(sc)
        elif key == 'SC_ENGINE':
            sc.openxsi_pass_scene.engine = 'BLENDER_EEVEE' if sc.openxsi_pass_scene.engine == 'CYCLES' else 'CYCLES'
            pm.apply(sc)
        elif key == 'USE_SCENE_FRAMES':
            p.use_scene_frames = not p.use_scene_frames
        elif key == 'CAMERA':
            cams = [o for o in sc.objects if o.type == 'CAMERA']
            if cams:
                cur = cams.index(p.camera) if p.camera in cams else -1
                p.camera = cams[(cur + 1) % len(cams)]
                pm.apply(sc)
        elif key == 'RES_PRESET':
            names = [r[0] for r in RES_PRESETS]
            cur = names.index(ui.get('res_preset')) if ui.get('res_preset') in names else -1
            name, pw, ph = RES_PRESETS[(cur + 1) % len(RES_PRESETS)]
            ui['res_preset'] = name
            p.use_scene_resolution = False
            p.width = pw; p.height = ph
            save_ui(p, ui)
            pm.apply(sc)
        elif key == 'MB_POS':
            codes = [m[0] for m in MB_POS_MAP]
            cur = codes.index(sc.render.motion_blur_position) if sc.render.motion_blur_position in codes else 0
            sc.render.motion_blur_position = codes[(cur + 1) % len(codes)]
        elif key == 'MOV_CODEC':
            ui['movie_codec'] = 'QuickTime (ProRes)' if ui.get('movie_codec', 'MP4 (H.264)').startswith('MP4') else 'MP4 (H.264)'
            save_ui(p, ui)
        elif key == 'LENS_MODE':
            modes = ('Use Only Camera Lens Shaders', 'Use Pass Lens Shaders', 'Use Both')
            cur = ui.get('lens_mode', modes[0])
            ui['lens_mode'] = modes[(modes.index(cur) + 1) % len(modes)] if cur in modes else modes[0]
            save_ui(p, ui)
        elif key == 'ENV_WORLD':
            worlds = list(bpy.data.worlds)
            if worlds:
                cur = worlds.index(p.world) if p.world in worlds else -1
                p.world = worlds[(cur + 1) % len(worlds)]
                pm.apply(sc)
        elif key == 'ENV_PROJ':
            w_obj = sc.openxsi_pass_scene.world if p.use_scene_world else p.world
            if w_obj and w_obj.use_nodes and w_obj.node_tree:
                tex_n = next((n for n in w_obj.node_tree.nodes if n.type == 'TEX_ENVIRONMENT'), None)
                if tex_n:
                    tex_n.projection = 'MIRROR_BALL' if tex_n.projection == 'EQUIRECTANGULAR' else 'EQUIRECTANGULAR'
        elif key == 'MAT_OVERRIDE':
            mats = [None] + list(bpy.data.materials)
            cur_m = context.view_layer.material_override
            cur = mats.index(cur_m) if cur_m in mats else 0
            context.view_layer.material_override = mats[(cur + 1) % len(mats)]
        return True
    if kind == 'BTN':
        if key == 'CLOSE':
            _close_win(win_ptr)
            return 'CLOSE'
        if key == 'ACT_VIS':
            sess['tab'] = 'VISIBILITY' if sess['tab'] != 'VISIBILITY' else 'OUTPUT'
            sess['scroll'] = 0.0
        elif key == 'BACK_OUTPUT':
            sess['tab'] = 'OUTPUT'; sess['scroll'] = 0.0
        elif key == 'ACT_PREVIEW':
            bpy.ops.openxsi.pass_render('EXEC_DEFAULT', animation=False, write_frame=False)
        elif key == 'ACT_RENDER':
            if ui.get('movie_enable'):
                _run_pass_movie(context, p, ui, sess)
            else:
                bpy.ops.openxsi.pass_render('EXEC_DEFAULT', animation=True, write_frame=False)
        elif key == 'RENDER_MOVIE':
            _run_pass_movie(context, p, ui, sess)
        elif key == 'CH_ADD':
            rows = ui['channels']
            rows.append({'enabled': True, 'filename': '[pass].#####', 'format': 'png', 'channel': 'Main'})
            ui['selected_row'] = len(rows) - 1
            save_ui(p, ui)
        elif key == 'CH_EDIT':
            rows = ui['channels']
            if rows:
                idx = max(0, min(len(rows) - 1, int(ui.get('selected_row', 0))))
                sess['edit_key'] = 'row_filename'
                sess['edit_buf'] = str(rows[idx].get('filename', '[Pass]_[Framebuffer]'))
        elif key == 'CH_REM':
            rows = ui['channels']
            if rows:
                idx = max(0, min(len(rows) - 1, int(ui.get('selected_row', 0))))
                rows.pop(idx)
                ui['selected_row'] = max(0, min(len(rows) - 1, idx))
                save_ui(p, ui)
        elif key.startswith('ROW_CK:'):
            idx = int(key.split(':')[1])
            if 0 <= idx < len(ui['channels']):
                ui['channels'][idx]['enabled'] = not bool(ui['channels'][idx].get('enabled', True))
                save_ui(p, ui)
        elif key.startswith('ROW_SEL:'):
            idx = int(key.split(':')[1])
            ui['selected_row'] = idx
            save_ui(p, ui)
        elif key.startswith('ROW_FMT:'):
            idx = int(key.split(':')[1])
            if 0 <= idx < len(ui['channels']):
                cur = ui['channels'][idx].get('format', 'pic')
                ui['channels'][idx]['format'] = FORMATS[(FORMATS.index(cur) + 1) % len(FORMATS)] if cur in FORMATS else 'png'
                save_ui(p, ui)
        elif key.startswith('ROW_CH:'):
            idx = int(key.split(':')[1])
            if 0 <= idx < len(ui['channels']):
                cur = ui['channels'][idx].get('channel', 'Main')
                ui['channels'][idx]['channel'] = CHANNELS[(CHANNELS.index(cur) + 1) % len(CHANNELS)] if cur in CHANNELS else 'Main'
                save_ui(p, ui)
        elif key == 'INSPECT_CAM':
            cam = p.camera or sc.camera
            if cam:
                bpy.ops.object.select_all(action='DESELECT')
                cam.select_set(True)
                context.view_layer.objects.active = cam
                sess['status'] = f'Selected camera: {cam.name}'
        elif key == 'RES_FORMATS':
            names = [r[0] for r in RES_PRESETS]
            cur = names.index(ui.get('res_preset')) if ui.get('res_preset') in names else -1
            name, pw, ph = RES_PRESETS[(cur + 1) % len(RES_PRESETS)]
            ui['res_preset'] = name
            p.use_scene_resolution = False
            p.width = pw; p.height = ph
            save_ui(p, ui)
            pm.apply(sc)
        elif key == 'UPDATE_FROM_CAM':
            p.use_scene_resolution = False
            p.width = sc.render.resolution_x
            p.height = sc.render.resolution_y
            ui['res_preset'] = _res_label_for(p.width, p.height)
            save_ui(p, ui)
            sess['status'] = f'Updated from camera ({p.width}x{p.height})'
        elif key == 'EXP_CURRENT':
            d = ui.get('archive_dir') or ''
            bpy.ops.openxsi.export_passes('EXEC_DEFAULT', scope='CURRENT', directory=d)
            sess['status'] = 'Exported current pass manifest'
        elif key == 'EXP_SELECTED':
            d = ui.get('archive_dir') or ''
            bpy.ops.openxsi.export_passes('EXEC_DEFAULT', scope='SELECTED', directory=d)
            sess['status'] = 'Exported selected pass manifests'
        elif key == 'EXP_ALL':
            d = ui.get('archive_dir') or ''
            bpy.ops.openxsi.export_passes('EXEC_DEFAULT', scope='ALL', directory=d)
            sess['status'] = 'Exported all pass manifests'
        elif key == 'EXP_OBJ':
            bpy.ops.openxsi.export_selected_object('INVOKE_DEFAULT')
        elif key == 'ENV_ADD':
            import redshift_environment_ppg as rep
            rep.open_env_ppg(context, p.name)
            sess['status'] = 'Opened Redshift_Environment'
        elif key == 'ENV_REM':
            p.use_scene_world = False
            p.world = None
            sc.world = None
            sess['status'] = 'Removed pass environment shader'
        elif key == 'ENV_INSPECT':
            import redshift_environment_ppg as rep
            rep.open_env_ppg(context, p.name)
        elif key.startswith('ENV_ROW:'):
            import time as _time
            idx_e = int(key.split(':')[1])
            now = _time.monotonic()
            last = sess.get('_last_env_click')
            sess['env_sel'] = idx_e
            if (last and last[0] == idx_e and (now - last[1]) <= 0.45) or sess.get('_is_double_click'):
                sess['_last_env_click'] = None
                import redshift_environment_ppg as rep
                rep.open_env_ppg(context, p.name)
            else:
                sess['_last_env_click'] = (idx_e, now)
        elif key.startswith('OUT_ROW:'):
            sess['out_sel'] = int(key.split(':')[1])
        elif key == 'OUT_ADD':
            lst = list(ui.get('output_shaders', []))
            lst.append('Redshift_Output')
            ui['output_shaders'] = lst
            save_ui(p, ui)
            sess['out_sel'] = len(lst) - 1
        elif key == 'OUT_REM':
            lst = list(ui.get('output_shaders', []))
            si = int(sess.get('out_sel', 0))
            if 0 <= si < len(lst):
                lst.pop(si)
                ui['output_shaders'] = lst
                save_ui(p, ui)
        elif key.startswith('VOL_ROW:'):
            import time as _time
            idx_v = int(key.split(':')[1])
            now = _time.monotonic()
            last = sess.get('_last_vol_click')
            sess['vol_sel'] = idx_v
            if (last and last[0] == idx_v and (now - last[1]) <= 0.45) or sess.get('_is_double_click'):
                sess['_last_vol_click'] = None
                __import__('redshift_options_ppg').open_rs_options(context)
            else:
                sess['_last_vol_click'] = (idx_v, now)
        elif key == 'VOL_ADD':
            import redshift_options_ppg as ro
            ro.set_fog_enabled(sc, True)
            sess['vol_sel'] = 0
            sess['status'] = 'Added Redshift_VolumeScattering'
        elif key == 'VOL_REM':
            import redshift_options_ppg as ro
            ro.set_fog_enabled(sc, False)
            sess['status'] = 'Removed Volume shader'
        elif key == 'ENV_NEW':
            bpy.ops.openxsi.pass_environment('EXEC_DEFAULT', action='NEW')
        elif key == 'ENV_IMG':
            bpy.ops.openxsi.pass_environment('INVOKE_DEFAULT', action='IMAGE')
        elif key == 'ENV_EDIT':
            bpy.ops.openxsi.pass_environment('EXEC_DEFAULT', action='EDIT')
        elif key == 'MAT_OV_CLEAR':
            context.view_layer.material_override = None
        elif key == 'OPEN_RS_OPT':
            __import__('redshift_options_ppg').open_rs_options(context)
        elif key.startswith('VIS_VP:'):
            idx_v = int(key.split(':')[1])
            if 0 <= idx_v < len(p.visibility):
                p.visibility[idx_v].viewport = not p.visibility[idx_v].viewport
        elif key.startswith('VIS_RN:'):
            idx_v = int(key.split(':')[1])
            if 0 <= idx_v < len(p.visibility):
                p.visibility[idx_v].render = not p.visibility[idx_v].render
        return True
    return False


def _run_pass_movie(context, p, ui, sess):
    import redshift_options_ppg as ro
    sc = context.scene
    codec_lbl = ui.get('movie_codec', 'MP4 (H.264)')
    st = {
        'out_mode': 'ProRes Video (.mov)' if 'ProRes' in codec_lbl else 'Composite Video (.mp4)',
        'out_dir': ui.get('archive_dir') or ro.default_out_dir(),
        'name_tpl': ui.get('movie_tpl', '[Pass].mp4'),
        'start': int(sc.openxsi_pass_scene.start if p.use_scene_frames else p.start),
        'end': int(sc.openxsi_pass_scene.end if p.use_scene_frames else p.end),
        'step': int(sc.openxsi_pass_scene.step if p.use_scene_frames else p.step),
        'auto_matte': bool(ui.get('movie_matte', True)),
        'skip_existing': False,
    }
    try:
        out_p, n_f = ro.render_output(context, st, single_frame=False)
        sess['status'] = f'Saved video ({n_f}f): {Path(out_p).name}'
    except (ValueError, RuntimeError, OSError) as err:
        sess['error'] = str(err)


class OPENXSI_OT_pass_options_modal(bpy.types.Operator):
    bl_idname = 'openxsi.pass_options_modal'
    bl_label = 'Pass Options PPG Interaction'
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
        if win is None or sess is None or not win.screen or not win.screen.get(PPG_FLAG):
            import softimage_ppg as ppg
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        if self.drag:
            _, key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                pt = HITS.get(self.win_ptr)
                if pt:
                    t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                    _apply_slider(context, key, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.value == 'PRESS':
            delta = -32.0 if event.type == 'WHEELUPMOUSE' else 32.0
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

        if event.type == 'LEFTMOUSE' and event.value in {'PRESS', 'DOUBLE_CLICK'}:
            pt = HITS.get(self.win_ptr)
            hit = pt.hit_test(event.mouse_region_x, event.mouse_region_y) if pt else None
            if not hit:
                if sess.get('edit_key'):
                    _commit_edit(sess, context)
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            if sess.get('edit_key') and not (hit[0] == 'TEXT' and hit[1] == sess['edit_key']):
                _commit_edit(sess, context)
            sess['error'] = ''
            sess['status'] = ''
            sess['_is_double_click'] = (event.value == 'DOUBLE_CLICK')
            res = _handle_click(context, sess, hit, event.mouse_region_x)
            sess['_is_double_click'] = False
            if res == 'CLOSE':
                return {'FINISHED'}
            if isinstance(res, tuple) and res[0] == 'SLIDER':
                self.drag = res
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_pass_options(context, tab='OUTPUT'):
    import softimage_ppg as ppg
    p = _active_pass(context)
    if p is None:
        return {'CANCELLED'}
    tab = (tab or 'OUTPUT').upper()
    if tab not in {'OUTPUT', 'MOVIE', 'ARCHIVE', 'SLATE', 'SHADERS', 'VISIBILITY', 'SCENE'}:
        tab = 'OUTPUT'
    title = 'Scene Render Options' if tab == 'SCENE' else f'Passes : {p.name} (Pass)'
    height = 300 if tab == 'SCENE' else 680
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, title, 360, height)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = title
    SESSIONS[wptr] = {
        'win_ptr': wptr,
        'tab': tab,
        'scroll': 0.0,
        'content_h': 680.0,
        'edit_key': None,
        'edit_buf': '',
        'error': '',
        'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.pass_options_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_pass_options_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.pass_options_ppg'
    bl_label = 'Pass Options'

    tab: bpy.props.StringProperty(default='OUTPUT')

    def execute(self, context):
        return open_pass_options(context, self.tab)


CLASSES = (
    OPENXSI_OT_pass_options_modal,
    OPENXSI_OT_pass_options_ppg,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_pass_options, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)