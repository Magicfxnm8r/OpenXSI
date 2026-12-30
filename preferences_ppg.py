"""Authentic Autodesk Softimage 2015 SP2 Preferences Explorer Window.

Matches Softimage 2015's Preference Reference (prefref_cover.htm / ds1045.htm):
- Left expandable tree:
    Preferences
      [+] Editors (Animation Editor, Animation Mixer, Explorer, Material Manager, Render Tree, Texture Editor)
      [+] Commands (Duplicate Options, Transform Group)
      [+] Tools (Camera, Selection, Snapping, Transform)
      Animation, Data Management, Display, General, Interaction, Modeling,
      Rendering, Scene Colors, Scripting, Shaderball, Time, Units, ViewCube
- Selecting a folder (Preferences / Editors / Commands / Tools) shows Softimage's
  Category | Name | Value summary grid on the right.
- Selecting any category displays its live Softimage PPG on the right.
"""
import json
from pathlib import Path
import bpy

PPG_FLAG = 'openxsi_preferences_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}
HITS = {}
MODALS = set()

# Expandable tree model mirroring Softimage 2015's Preferences Explorer
TREE_FOLDERS = (
    ('EDITORS', 'Editors', (
        ('ED_ANIM', 'Animation Editor'),
        ('ED_MIXER', 'Animation Mixer'),
        ('ED_EXPLORER', 'XSI Explorer'),
        ('ED_MATMAN', 'Material Manager'),
        ('ED_RTREE', 'Render Tree'),
        ('ED_TEXED', 'Texture Editor'),
    )),
    ('COMMANDS', 'Commands', (
        ('CMD_DUP', 'Duplicate Options'),
        ('CMD_XFORM', 'Transform Group'),
    )),
    ('TOOLS', 'Tools', (
        ('TOOL_CAM', 'Camera'),
        ('TOOL_SEL', 'Selection'),
        ('TOOL_SNAP', 'Snapping'),
        ('TOOL_XFORM', 'Transform'),
    )),
)

TOP_CATEGORIES = (
    ('ANIMATION', 'Animation'),
    ('DATA', 'Data Management'),
    ('DISPLAY', 'Display'),
    ('GENERAL', 'General'),
    ('INTERACTION', 'Interaction'),
    ('MODELING', 'Modeling'),
    ('RENDERING', 'Rendering'),
    ('SCENE_COLORS', 'Scene Colors'),
    ('SCRIPTING', 'Scripting'),
    ('SHADERBALL', 'Shaderball'),
    ('TIME', 'Time'),
    ('UNITS', 'Units'),
    ('VIEWCUBE', 'ViewCube'),
)

ALL_CAT_LABELS = {'ROOT': 'Preferences'}
for _fk, _fl, _ch in TREE_FOLDERS:
    ALL_CAT_LABELS[_fk] = _fl
    for _ck, _cl in _ch:
        ALL_CAT_LABELS[_ck] = _cl
for _ck, _cl in TOP_CATEGORIES:
    ALL_CAT_LABELS[_ck] = _cl

INTERP_OPTS = ('BEZIER', 'LINEAR', 'CONSTANT')
HANDLE_OPTS = ('AUTO_CLAMPED', 'AUTO', 'VECTOR', 'FREE')
COMPUTE_OPTS = ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'NONE')
VP_AA_OPTS = ('OFF', 'FXAA', '5', '8', '11', '16', '32')
ANISO_OPTS = ('FILTER_0', 'FILTER_2', 'FILTER_4', 'FILTER_8', 'FILTER_16')
COLOR_SPACE_OPTS = ('RGB', 'HLS', 'HSV')
UNIT_SYSTEM_OPTS = ('METRIC', 'IMPERIAL', 'NONE')
VC_POS_OPTS = ('Top Right', 'Top Left', 'Bottom Right', 'Bottom Left')
VC_SIZE_OPTS = ('Tiny', 'Small', 'Normal', 'Large')
SB_BG_OPTS = ('Checkered Gray', 'Neutral Gray', 'Dark Studio')
SB_SHAPE_OPTS = ('Softimage Apple', 'Sphere', 'Cube')

# Persistent OpenXSI-specific preferences (Units Color Space, ViewCube, Shaderball, etc.)
_XSI_PREFS_DEFAULT = {
    'color_space': 'RGB',
    'viewcube_show': True,
    'viewcube_pos': 'Top Right',
    'viewcube_size': 'Normal',
    'viewcube_opacity': 50,
    'viewcube_fit': True,
    'viewcube_animate': True,
    'shaderball_shape': 'Softimage Apple',
    'shaderball_bg': 'Checkered Gray',
    'shaderball_samples': 16,
    'script_language': 'Python',
    'script_log_commands': True,
    'dup_keep_parent': True,
    'dup_share_materials': True,
    'sel_highlight_hover': True,
    'explorer_auto_expand': True,
}
_XSI_PREFS_CACHE = None


def _prefs_file():
    try:
        return __import__('project_manager').registry_path().with_name('openxsi-user-prefs.json')
    except Exception:
        return Path(__file__).resolve().parent / 'profile' / 'openxsi-user-prefs.json'


def load_xsi_prefs():
    global _XSI_PREFS_CACHE
    d = dict(_XSI_PREFS_DEFAULT)
    p = _prefs_file()
    try:
        if p.is_file():
            d.update(json.loads(p.read_text(encoding='utf-8')))
    except Exception:
        pass
    _XSI_PREFS_CACHE = d
    try:
        __import__('softimage_ppg').set_default_color_mode(d.get('color_space', 'RGB'))
    except Exception:
        pass
    return d


def save_xsi_prefs(d):
    global _XSI_PREFS_CACHE
    _XSI_PREFS_CACHE = dict(d)
    try:
        __import__('softimage_ppg').set_default_color_mode(d.get('color_space', 'RGB'))
    except Exception:
        pass
    p = _prefs_file()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, indent=2), encoding='utf-8')
        return True
    except Exception:
        return False


def _load_data_state():
    st = {
        'policy_mode': 'ADD',
        'auto_update': True,
        'auto_import': False,
        'auto_export': False,
        'list_file': '',
        'auto_sources': False,
        'user_lists': '',
        'workgroup_lists': '',
        'factory_lists': '',
    }
    try:
        import project_manager as pm
        import project_add_policy as add_policy
        import project_list_sync as list_sync
        st['policy_mode'] = add_policy.read(pm.policy_path())
        cfg = list_sync.read(pm.registry_path())
        st['auto_import'] = bool(cfg.get('auto_import', False))
        st['auto_export'] = bool(cfg.get('auto_export', False))
        st['list_file'] = str(cfg.get('file', '') or '')
        st['auto_sources'] = bool(cfg.get('auto_sources', False))
        srcs = cfg.get('source_dirs', {}) or {}
        st['user_lists'] = str(srcs.get('U', '') or '')
        st['workgroup_lists'] = str(srcs.get('W', '') or '')
        st['factory_lists'] = str(srcs.get('F', '') or '')
    except Exception:
        pass
    try:
        st['auto_update'] = bool(__import__('modeling_preferences').read())
    except Exception:
        pass
    return st


def _save_all(sess, context):
    ds = sess.get('data_state') or {}
    xp = sess.get('xsi_prefs') or load_xsi_prefs()
    saved = save_xsi_prefs(xp)
    try:
        __import__('modeling_preferences').write(bool(ds.get('auto_update', True)))
        saved = True
    except Exception:
        pass
    try:
        import project_manager as pm
        import project_add_policy as add_policy
        import project_list_sync as list_sync
        list_sync.write(pm.registry_path(), {
            'auto_import': bool(ds.get('auto_import', False)),
            'auto_export': bool(ds.get('auto_export', False)),
            'file': bpy.path.abspath(ds.get('list_file', '')) if ds.get('list_file') else '',
            'auto_sources': bool(ds.get('auto_sources', False)),
            'source_dirs': {
                'U': bpy.path.abspath(ds.get('user_lists', '')) if ds.get('user_lists') else '',
                'W': bpy.path.abspath(ds.get('workgroup_lists', '')) if ds.get('workgroup_lists') else '',
                'F': bpy.path.abspath(ds.get('factory_lists', '')) if ds.get('factory_lists') else '',
            },
        })
        add_policy.write(pm.policy_path(), str(ds.get('policy_mode', 'ADD')))
        pm.sync_export()
        saved = True
    except Exception:
        pass
    try:
        bpy.ops.wm.save_userpref()
        saved = True
    except Exception:
        pass
    if saved:
        try:
            __import__('footer_controls').notice(context, 'OpenXSI Preferences saved')
        except Exception:
            pass
    return saved


def _cycles_prefs():
    try:
        addon = bpy.context.preferences.addons.get('cycles')
        return addon.preferences if addon else None
    except Exception:
        return None


def _summary_rows(context, sess, folder_key):
    """Build Softimage Category | Name | Value summary rows for a folder node."""
    prefs = context.preferences
    sc = context.scene
    ds = sess.get('data_state') or {}
    xp = sess.get('xsi_prefs') or load_xsi_prefs()
    cp = _cycles_prefs()
    all_rows = [
        ('animation', 'autokey', str(bool(sc.tool_settings.use_keyframe_insert_auto))),
        ('animation', 'default_interp', str(prefs.edit.keyframe_new_interpolation_type)),
        ('animation', 'default_handle', str(prefs.edit.keyframe_new_handle_type)),
        ('animation', 'key_insert_needed', str(bool(prefs.edit.use_keyframe_insert_needed))),
        ('data_management', 'unlisted_project_policy', str(ds.get('policy_mode', 'ADD'))),
        ('data_management', 'auto_import_lists', str(bool(ds.get('auto_import', False)))),
        ('data_management', 'auto_export_lists', str(bool(ds.get('auto_export', False)))),
        ('display', 'viewport_aa', str(prefs.system.viewport_aa)),
        ('display', 'anisotropic_filter', str(prefs.system.anisotropic_filter)),
        ('display', 'text_antialiasing', str(bool(prefs.view.use_text_antialiasing))),
        ('general', 'undo_steps', str(int(prefs.edit.undo_steps))),
        ('general', 'global_undo', str(bool(prefs.edit.use_global_undo))),
        ('general', 'ui_scale', f'{prefs.view.ui_scale:.2f}'),
        ('general', 'auto_save_minutes', str(int(prefs.filepaths.auto_save_time))),
        ('interaction', 'orbit_around_selection', str(bool(prefs.inputs.use_rotate_around_active))),
        ('interaction', 'zoom_to_mouse', str(bool(prefs.inputs.use_zoom_to_mouse))),
        ('interaction', 'auto_perspective', str(bool(prefs.inputs.use_auto_perspective))),
        ('modeling', 'construction_auto_update', str(bool(ds.get('auto_update', True)))),
        ('rendering', 'compute_device', str(cp.compute_device_type) if cp else 'NONE'),
        ('rendering', 'scene_device', str(sc.cycles.device) if hasattr(sc, 'cycles') else 'CPU'),
        ('rendering', 'preview_percent', f"{int(getattr(sc, 'openxsi_preview_percent', 50) or 50)}%"),
        ('shaderball', 'shape', str(xp.get('shaderball_shape', 'Softimage Apple'))),
        ('time', 'frame_rate_fps', f'{sc.render.fps / max(0.001, sc.render.fps_base):.2f}'),
        ('time', 'frame_range', f'{sc.frame_start} - {sc.frame_end}'),
        ('units', 'color_space', str(xp.get('color_space', 'RGB'))),
        ('units', 'length_system', str(sc.unit_settings.system)),
        ('viewcube', 'show_viewcube', str(bool(xp.get('viewcube_show', True)))),
        ('viewcube', 'inactive_opacity', f"{int(xp.get('viewcube_opacity', 50))}%"),
    ]
    if folder_key == 'EDITORS':
        return [
            ('animation_editor', 'default_interp', str(prefs.edit.keyframe_new_interpolation_type)),
            ('material_manager', 'shaderball_shape', str(xp.get('shaderball_shape', 'Softimage Apple'))),
            ('material_manager', 'shaderball_bg', str(xp.get('shaderball_bg', 'Checkered Gray'))),
            ('xsi_explorer', 'auto_expand', str(bool(xp.get('explorer_auto_expand', True)))),
            ('render_tree', 'node_grid_snap', 'True'),
            ('texture_editor', 'uv_live_unwrap', 'False'),
        ]
    if folder_key == 'COMMANDS':
        return [
            ('duplicate', 'keep_parent', str(bool(xp.get('dup_keep_parent', True)))),
            ('duplicate', 'share_materials', str(bool(xp.get('dup_share_materials', True)))),
            ('transform_group', 'pivot_mode', 'Center'),
        ]
    if folder_key == 'TOOLS':
        return [
            ('camera', 'orbit_around_selection', str(bool(prefs.inputs.use_rotate_around_active))),
            ('camera', 'smooth_view_ms', str(int(prefs.view.smooth_view))),
            ('selection', 'highlight_hover', str(bool(xp.get('sel_highlight_hover', True)))),
            ('snapping', 'snap_enabled', str(bool(sc.tool_settings.use_snap))),
            ('transform', 'drag_threshold_px', str(int(prefs.inputs.drag_threshold))),
        ]
    return all_rows


def _tree_items(expanded):
    """Flatten visible left-pane tree rows as (key, label, depth, is_folder)."""
    rows = [('ROOT', 'Preferences (Application)', 0, True)]
    if 'ROOT' in expanded:
        for fk, fl, children in TREE_FOLDERS:
            rows.append((fk, fl, 1, True))
            if fk in expanded:
                for ck, cl in children:
                    rows.append((ck, cl, 2, False))
        for ck, cl in TOP_CATEGORIES:
            rows.append((ck, cl, 1, False))
    return rows


def _draw_tree_icon(p, x, y, is_folder):
    if is_folder:
        # Softimage folder icon
        p.box(x, y + 3, 12, 9, (0.85, 0.84, 0.81, 1.0))
        p.box(x, y + 1, 6, 3, (0.85, 0.84, 0.81, 1.0))
        p.box(x, y + 1, 6, 1, (0.35, 0.35, 0.35, 1.0))
        p.box(x, y + 3, 12, 1, (0.35, 0.35, 0.35, 1.0))
        p.box(x, y + 12, 12, 1, (0.35, 0.35, 0.35, 1.0))
        p.box(x, y + 1, 1, 12, (0.35, 0.35, 0.35, 1.0))
        p.box(x + 12, y + 3, 1, 10, (0.35, 0.35, 0.35, 1.0))
    else:
        # Softimage shaded cylindrical property icon
        p.box(x + 1, y + 1, 9, 11, (0.35, 0.35, 0.35, 1.0))
        p.box(x + 2, y + 2, 2, 9, (0.45, 0.45, 0.45, 1.0))
        p.box(x + 4, y + 2, 3, 9, (0.82, 0.82, 0.82, 1.0))
        p.box(x + 7, y + 2, 2, 9, (0.58, 0.58, 0.58, 1.0))


def _draw_all():
    ctx = bpy.context
    win = ctx.window
    if win is None or not ctx.screen or not ctx.screen.get(PPG_FLAG):
        return
    if ctx.region.type != 'WINDOW':
        return
    wptr = win.as_pointer()
    sess = SESSIONS.get(wptr)
    if sess is None:
        return
    import softimage_ppg as ppg
    prefs = ctx.preferences
    sc = ctx.scene
    scale = float(prefs.system.ui_scale or 1.0)
    p = ppg.Painter(ctx.region, scale)
    cat = sess.get('category', 'GENERAL')
    cat_label = ALL_CAT_LABELS.get(cat, 'Preferences')
    lw = p.w / p.s
    lh = p.h / p.s
    p.box(0, 0, lw, lh, ppg.COLORS['bg'])

    tree_w = 196.0
    body_top = 0.0
    body_bot = lh
    body_h = max(120.0, body_bot - body_top)

    # Left Softimage Preferences Explorer Tree (full height, no top toolbar or bottom footer)
    p.box(0, body_top, tree_w, body_h, (0.69, 0.68, 0.66, 1.0))
    p.box(tree_w, body_top, 1, body_h, ppg.COLORS['line'])
    p.box(tree_w + 1, body_top, 1, body_h, ppg.COLORS['bevel_hi'])

    expanded = sess.setdefault('expanded', {'ROOT'})
    t_rows = _tree_items(expanded)
    row_h = 19.0
    t_max_scr = max(0.0, len(t_rows) * row_h + 10.0 - body_h)
    sess['tree_max_scroll'] = t_max_scr
    t_scr = max(0.0, min(t_max_scr, float(sess.get('tree_scroll', 0.0))))
    sess['tree_scroll'] = t_scr

    for idx, (rk, rlbl, depth, is_folder) in enumerate(t_rows):
        ry = body_top + 6.0 + idx * row_h - t_scr
        if ry + row_h < body_top or ry > body_bot - 2:
            continue
        ix_row = 6.0 + depth * 14.0
        is_sel = (rk == cat)
        if is_sel:
            p.box(2, ry, tree_w - 4, row_h - 1, (0.24, 0.39, 0.56, 1.0))
        if is_folder:
            # [+]/[-] expander box
            bx_e, by_e = ix_row, ry + 4.0
            p.box(bx_e, by_e, 9, 9, (0.85, 0.85, 0.85, 1.0))
            p.box(bx_e, by_e, 9, 1, ppg.COLORS['line'])
            p.box(bx_e, by_e + 8, 9, 1, ppg.COLORS['line'])
            p.box(bx_e, by_e, 1, 9, ppg.COLORS['line'])
            p.box(bx_e + 8, by_e, 1, 9, ppg.COLORS['line'])
            p.box(bx_e + 2, by_e + 4, 5, 1, ppg.COLORS['ink'])
            if rk not in expanded:
                p.box(bx_e + 4, by_e + 2, 1, 5, ppg.COLORS['ink'])
            p.hits.append(('TREE_EXP', rk, bx_e - 2, ry, bx_e + 11, ry + row_h, None))
            _draw_tree_icon(p, ix_row + 12, ry + 2.0, True)
            lbl_x = ix_row + 28
        else:
            _draw_tree_icon(p, ix_row + 10, ry + 2.0, False)
            lbl_x = ix_row + 24
        p.text(lbl_x, ry + 3, rlbl, size=10.0, bold=is_sel, color=(1.0, 1.0, 1.0, 1.0) if is_sel else ppg.COLORS['ink'])
        p.hits.append(('CAT', rk, lbl_x - 14, ry, tree_w - 3, ry + row_h, None))

    # Right Pane (starts directly at top with Softimage "▼ Preferences   [?]" header)
    gx = tree_w + 10.0
    gw = max(260.0, lw - gx - 10.0)
    ix = gx + 8.0
    iw = gw - 16.0
    bx = ix + 152.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    ds = sess.setdefault('data_state', _load_data_state())
    xp = sess.setdefault('xsi_prefs', load_xsi_prefs())

    # Right-pane collapsible section header + [?] help icon (matching Softimage Preferences)
    p.poly([(gx, 10.0), (gx + 6.0, 10.0), (gx + 3.0, 15.0)], ppg.COLORS['ink'])
    p.text(gx + 10.0, 6.0, cat_label if cat != 'ROOT' else 'Preferences', size=11.0, bold=True)
    p.border_round(lw - 22.0, 5.0, 14.0, 14.0, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
    p.text(lw - 18.0, 6.0, '?', size=10.0, color=ppg.COLORS['muted'], bold=True)
    p.hits.append(('HELP', 'interface-overview', lw - 22.0, 5.0, lw - 8.0, 19.0, None))
    y = 26.0

    # Folder summary grid (exact Softimage Category | Name | Value table!)
    if cat in {'ROOT', 'EDITORS', 'COMMANDS', 'TOOLS'}:
        srows = _summary_rows(ctx, sess, cat)
        col1 = gx + gw * 0.34
        col2 = gx + gw * 0.72
        rh = 18.0
        # Table header
        p.box(gx, y, gw, rh, ppg.COLORS['toolbar'])
        p.box(gx, y, gw, 1, ppg.COLORS['line'])
        p.box(gx, y + rh, gw, 1, ppg.COLORS['line'])
        p.box(gx, y, 1, rh, ppg.COLORS['line'])
        p.box(col1, y, 1, rh, ppg.COLORS['line'])
        p.box(col2, y, 1, rh, ppg.COLORS['line'])
        p.box(gx + gw - 1, y, 1, rh, ppg.COLORS['line'])
        p.text(gx + 6, y + 3, 'Category', size=9.8, bold=True)
        p.text(col1 + 6, y + 3, 'Name', size=9.8, bold=True)
        p.text(col2 + 6, y + 3, 'Value', size=9.8, bold=True)
        y += rh
        max_rows = int((body_bot - y - 4) // rh)
        g_scr = max(0, min(max(0, len(srows) - max_rows), int(sess.get('grid_scroll', 0))))
        sess['grid_scroll'] = g_scr
        sess['grid_max_scroll'] = max(0, len(srows) - max_rows)
        for i_r, (c_name, p_name, v_str) in enumerate(srows[g_scr:g_scr + max_rows]):
            ry = y + i_r * rh
            bg_c = (0.76, 0.75, 0.73, 1.0) if (i_r % 2 == 0) else (0.72, 0.71, 0.69, 1.0)
            p.box(gx, ry, gw, rh, bg_c)
            p.box(gx, ry + rh, gw, 1, (0.50, 0.49, 0.48, 1.0))
            p.box(gx, ry, 1, rh, (0.50, 0.49, 0.48, 1.0))
            p.box(col1, ry, 1, rh, (0.50, 0.49, 0.48, 1.0))
            p.box(col2, ry, 1, rh, (0.50, 0.49, 0.48, 1.0))
            p.box(gx + gw - 1, ry, 1, rh, (0.50, 0.49, 0.48, 1.0))
            p.text(gx + 6, ry + 3, c_name, size=9.4)
            p.text(col1 + 6, ry + 3, p_name, size=9.4)
            p.text(col2 + 6, ry + 3, v_str[:22], size=9.4)

    elif cat == 'GENERAL':
        p.group(gx, y, gw, 92.0, 'Undo & Interface')
        ry = y + 18.0
        p.slider(ix, ry, iw, 'PREF:undo_steps', 'Undo Levels', float(prefs.edit.undo_steps), 0.0, 256.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:undo_steps'), edit_text=eb)
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:use_global_undo', 'Global Undo', bool(prefs.edit.use_global_undo))
        ry += 23.0
        p.slider(ix, ry, iw, 'PREF:ui_scale', 'Interface Scale', float(prefs.view.ui_scale), 0.75, 2.0, fmt='{:.2f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:ui_scale'), edit_text=eb)
        y += 100.0

        p.group(gx, y, gw, 116.0, 'Auto-Save & Files')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:show_tooltips', 'Show Tooltips', bool(prefs.view.show_tooltips))
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_save', 'Auto-Save Temporary Files', bool(prefs.filepaths.use_auto_save_temporary_files))
        ry += 23.0
        p.slider(ix, ry, iw, 'PREF:auto_save_time', 'Auto-Save Timer (min)', float(prefs.filepaths.auto_save_time), 1.0, 60.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:auto_save_time'), edit_text=eb, enabled=bool(prefs.filepaths.use_auto_save_temporary_files))
        ry += 23.0
        p.slider(ix, ry, iw, 'PREF:save_version', 'Save Versions', float(prefs.filepaths.save_version), 0.0, 32.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:save_version'), edit_text=eb)

    elif cat in {'INTERACTION', 'TOOL_CAM'}:
        p.group(gx, y, gw, 72.0, 'Interaction Model')
        ry = y + 18.0
        p.text(ix, ry + 2, 'Softimage 2015 Navigation (O Orbit, Z Pan/Zoom, V/C/X SRT)', size=9.6, bold=True)
        ry += 24.0
        p.button(ix, ry, 186, 20, 'TOGGLE_WS', 'Switch Blender / OpenXSI')
        y += 80.0

        p.group(gx, y, gw, 162.0, 'Camera & Viewport Interaction')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:orbit_sel', 'Orbit Around Selection', bool(prefs.inputs.use_rotate_around_active))
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:zoom_mouse', 'Zoom to Mouse Position', bool(prefs.inputs.use_zoom_to_mouse))
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_persp', 'Auto Perspective', bool(prefs.inputs.use_auto_perspective))
        ry += 23.0
        p.slider(ix, ry, iw, 'PREF:smooth_view', 'Smooth View (ms)', float(prefs.view.smooth_view), 0.0, 1000.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:smooth_view'), edit_text=eb)
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:emu_3btn', 'Emulate 3 Button Mouse', bool(prefs.inputs.use_mouse_emulate_3_button))
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:emu_numpad', 'Emulate Numpad', bool(prefs.inputs.use_emulate_numpad))

    elif cat == 'DATA':
        p.group(gx, y, gw, 76.0, 'Unlisted Project Policy')
        ry = y + 18.0
        policy_labels = {'ADD': 'Always Add', 'ASK': 'Ask User', 'IGNORE': 'Do Not Add'}
        cur_p = policy_labels.get(ds.get('policy_mode', 'ADD'), str(ds.get('policy_mode', 'ADD')))
        p.choice(ix, ry, iw, 'DD:policy_mode', 'On Opening Unlisted Project', cur_p, box_x=bx)
        ry += 24.0
        p.text(ix, ry + 2, 'Controls how OpenXSI handles scenes opened outside your project list.', size=9.2, color=ppg.COLORS['muted'])
        y += 84.0

        p.group(gx, y, gw, 166.0, 'Project Lists & Auto Sync')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_import', 'Enable Auto-Import at Startup', bool(ds.get('auto_import', False)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_export', 'Enable Auto-Export on Change', bool(ds.get('auto_export', False)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_sources', 'Import List Directories at Startup', bool(ds.get('auto_sources', False)))
        ry += 24.0
        for tk, tlbl in (('list_file', 'Sync File'), ('user_lists', 'User Data Dir'), ('workgroup_lists', 'Workgroup Dir')):
            p.text(ix, ry + 2, tlbl, size=9.6, color=ppg.COLORS['ink'])
            tval = (eb + '|') if ek == f'TXT:{tk}' else (ds.get(tk, '') or '(not set)')
            p.capsule(bx - 40, ry, iw - (bx - 40 - ix), 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=5)
            p.text(bx - 34, ry + 2, tval[-36:], size=9.2, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('TXT', f'TXT:{tk}', bx - 40, ry, ix + iw, ry + 18, ds.get(tk, '')))
            ry += 22.0

    elif cat in {'MODELING', 'TOOL_XFORM', 'TOOL_SEL', 'TOOL_SNAP', 'CMD_DUP', 'CMD_XFORM'}:
        p.group(gx, y, gw, 92.0, 'Modeling & Construction Modes')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_update', 'Construction Mode - Enable Auto Update', bool(ds.get('auto_update', True)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:dup_parent', 'Duplicate: Keep Parent Hierarchy', bool(xp.get('dup_keep_parent', True)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:dup_mats', 'Duplicate: Share Materials', bool(xp.get('dup_share_materials', True)))
        y += 100.0

        p.group(gx, y, gw, 162.0, 'Transform, Selection & Snapping Tools')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:use_drag_imm', 'Release Confirms Drag', bool(prefs.inputs.use_drag_immediately))
        ry += 23.0
        p.slider(ix, ry, iw, 'PREF:drag_thresh', 'Drag Threshold (px)', float(prefs.inputs.drag_threshold), 1.0, 30.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:drag_thresh'), edit_text=eb)
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:snap_on', 'Enable Viewport Snapping', bool(sc.tool_settings.use_snap))
        ry += 23.0
        p.checkbox_right(ix, ry, iw, 'CHK:sel_hover', 'Pre-Selection Highlight', bool(xp.get('sel_highlight_hover', True)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:show_multi_axes', 'Show Multiple Transformation Axes', bool(getattr(sc, 'openxsi_show_multi_axes', xp.get('show_multi_axes', False))))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:comp_indep_local', 'Transform Components Independently in Local Mode', bool(getattr(sc, 'openxsi_comp_indep_local', xp.get('comp_indep_local', False))))

    elif cat == 'RENDERING':
        cp = _cycles_prefs()
        p.group(gx, y, gw, 118.0, 'Cycles GPU / Compute Engine')
        ry = y + 18.0
        cur_ct = str(cp.compute_device_type) if cp else 'NONE'
        p.choice(ix, ry, iw, 'DD:compute_type', 'Compute Device Type', cur_ct, box_x=bx)
        ry += 24.0
        cur_rd = str(sc.cycles.device) if hasattr(sc, 'cycles') else 'CPU'
        p.choice(ix, ry, iw, 'DD:render_device', 'Scene Render Device', cur_rd, box_x=bx)
        ry += 24.0
        cur_pct = int(getattr(sc, 'openxsi_preview_percent', 50) or 50)
        p.slider(ix, ry, iw, 'PREF:preview_pct', 'Default Preview Size (%)', float(cur_pct), 5.0, 100.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:preview_pct'), edit_text=eb)
        ry += 22.0
        p.text(ix, ry + 2, f'Active Render Engine: {sc.render.engine}', size=9.4, color=ppg.COLORS['muted'])
        y += 126.0

        devs = []
        if cp:
            try:
                cp.get_devices()
                devs = [d for d in cp.devices if d.type == cp.compute_device_type or cp.compute_device_type == 'NONE'][:5]
            except Exception:
                devs = []
        gh = max(56.0, 26.0 + max(1, len(devs)) * 22.0)
        p.group(gx, y, gw, gh, 'Detected GPU / Compute Devices')
        ry = y + 18.0
        if not devs:
            p.text(ix, ry + 2, 'No GPU devices listed for selected compute type (using CPU).', size=9.4, color=ppg.COLORS['muted'])
        else:
            for idx_d, dev in enumerate(devs):
                p.checkbox_right(ix, ry, iw, f'DEV:{idx_d}', f'{dev.name} ({dev.type})'[:46], bool(dev.use))
                ry += 22.0

    elif cat in {'DISPLAY', 'SCENE_COLORS'}:
        p.group(gx, y, gw, 118.0, 'Viewport Display Quality')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:vp_aa', 'Viewport Anti-Aliasing', str(prefs.system.viewport_aa), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:aniso', 'Anisotropic Filtering', str(prefs.system.anisotropic_filter), box_x=bx)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:text_aa', 'Text Anti-Aliasing', bool(prefs.view.use_text_antialiasing))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:show_gizmo', 'Show Navigation Gizmos', bool(prefs.view.show_navigate_ui))
        y += 126.0
        p.group(gx, y, gw, 64.0, 'Scene Colors & Theme')
        p.text(ix, y + 20, 'Active Palette: Autodesk Softimage 2015 SP2 (Light Neutral Slate)', size=9.6)
        p.text(ix, y + 40, 'Wireframe selection highlights white; open-edge blue shows on selection.', size=9.2, color=ppg.COLORS['muted'])

    elif cat in {'ANIMATION', 'ED_ANIM', 'ED_MIXER'}:
        p.group(gx, y, gw, 118.0, 'Animation & FCurve Defaults')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:interp', 'Default Interpolation', str(prefs.edit.keyframe_new_interpolation_type), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:handle', 'Default Handle Type', str(prefs.edit.keyframe_new_handle_type), box_x=bx)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_key', 'Auto Keyframing (Scene)', bool(sc.tool_settings.use_keyframe_insert_auto))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:key_needed', 'Only Insert Needed Keys', bool(prefs.edit.use_keyframe_insert_needed))

    elif cat == 'UNITS':
        p.group(gx, y, gw, 92.0, 'Color Space (Softimage Units Preferences)')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:color_space', 'Default Color Space', str(xp.get('color_space', 'RGB')), box_x=bx)
        ry += 26.0
        p.text(ix, ry, 'Sets the default RGB / HLS / HSV mode for newly opened PPGs.', size=9.3, color=ppg.COLORS['muted'])
        ry += 18.0
        p.text(ix, ry, 'You can always click the RGB/HLS/HSV badge below any color swatch.', size=9.3, color=ppg.COLORS['muted'])
        y += 100.0
        p.group(gx, y, gw, 78.0, 'Scene Length Units')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:unit_sys', 'Unit System', str(sc.unit_settings.system), box_x=bx)
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:unit_scale', 'Unit Scale', float(sc.unit_settings.scale_length), 0.001, 100.0, fmt='{:.3f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:unit_scale'), edit_text=eb)

    elif cat == 'VIEWCUBE':
        p.group(gx, y, gw, 168.0, 'ViewCube Display & Behavior')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:vc_show', 'Show the ViewCube', bool(xp.get('viewcube_show', True)))
        ry += 23.0
        p.choice(ix, ry, iw, 'DD:vc_pos', 'On-screen Position', str(xp.get('viewcube_pos', 'Top Right')), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:vc_size', 'ViewCube Size', str(xp.get('viewcube_size', 'Normal')), box_x=bx)
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:vc_opacity', 'Inactive Opacity (%)', float(xp.get('viewcube_opacity', 50)), 0.0, 100.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:vc_opacity'), edit_text=eb)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:vc_fit', 'Fit-to-View on View Change', bool(xp.get('viewcube_fit', True)))
        ry += 22.0
        p.checkbox_right(ix, ry, iw, 'CHK:vc_anim', 'Use Animated Transitions', bool(xp.get('viewcube_animate', True)))

    elif cat in {'SHADERBALL', 'ED_MATMAN', 'ED_RTREE'}:
        p.group(gx, y, gw, 100.0, 'Material Manager Shaderball Preferences')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:sb_shape', 'Shaderball Geometry', str(xp.get('shaderball_shape', 'Softimage Apple')), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:sb_bg', 'Shaderball Background', str(xp.get('shaderball_bg', 'Checkered Gray')), box_x=bx)
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:sb_samples', 'Cycles Preview Samples', float(xp.get('shaderball_samples', 16)), 4.0, 64.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:sb_samples'), edit_text=eb)

    elif cat == 'TIME':
        p.group(gx, y, gw, 118.0, 'Scene Time & Frame Rate')
        ry = y + 18.0
        cur_fps = float(sc.render.fps) / max(0.001, float(sc.render.fps_base))
        p.slider(ix, ry, iw, 'PREF:fps', 'Frame Rate (fps)', cur_fps, 1.0, 120.0, fmt='{:.2f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:fps'), edit_text=eb)
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:frame_start', 'Frame In', float(sc.frame_start), -1000.0, 10000.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:frame_start'), edit_text=eb)
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:frame_end', 'Frame Out', float(sc.frame_end), -1000.0, 10000.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:frame_end'), edit_text=eb)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:audio_scrub', 'Audio Scrubbing', bool(sc.use_audio_scrub))

    elif cat in {'SCRIPTING', 'ED_EXPLORER', 'ED_TEXED'}:
        p.group(gx, y, gw, 92.0, 'Scripting & Editors')
        ry = y + 18.0
        p.text(ix, ry + 2, 'Active Scripting Language:  Python 3 (Blender 5.3 / OpenXSI API)', size=9.6, bold=True)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:script_log', 'Log Commands to History Bar', bool(xp.get('script_log_commands', True)))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:exp_auto', 'XSI Explorer Auto-Expand Active Object', bool(xp.get('explorer_auto_expand', True)))

    # Dropdown popup
    pop = sess.get('popup')
    if pop:
        pk, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        py_c = min(py, body_bot - ph - 4)
        p.border_round(px, py_c, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        for idx, opt in enumerate(opts):
            oy = py_c + 2 + idx * 19
            lbl = opt[1] if isinstance(opt, tuple) else str(opt)
            val = opt[0] if isinstance(opt, tuple) else opt
            p.text(px + 6, oy + 2, lbl, size=9.6, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pk}:{idx}', px, oy, px + pw, oy + 19, (pk, val)))

    HITS[wptr] = p


class OPENXSI_OT_preferences_modal(bpy.types.Operator):
    bl_idname = 'openxsi.preferences_modal'
    bl_label = 'OpenXSI Preferences Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, _event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in MODALS:
            return {'CANCELLED'}
        MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _apply_slider(self, context, sess, pk, val):
        prefs = context.preferences
        sc = context.scene
        xp = sess.setdefault('xsi_prefs', load_xsi_prefs())
        if pk == 'undo_steps':
            prefs.edit.undo_steps = max(0, min(256, int(round(val))))
        elif pk == 'ui_scale':
            prefs.view.ui_scale = max(0.75, min(2.0, round(val, 2)))
        elif pk == 'auto_save_time':
            prefs.filepaths.auto_save_time = max(1, min(60, int(round(val))))
        elif pk == 'save_version':
            prefs.filepaths.save_version = max(0, min(32, int(round(val))))
        elif pk == 'smooth_view':
            prefs.view.smooth_view = max(0, min(1000, int(round(val))))
        elif pk == 'drag_thresh':
            prefs.inputs.drag_threshold = max(1, min(30, int(round(val))))
        elif pk == 'preview_pct':
            try:
                sc.openxsi_preview_percent = max(5, min(100, int(round(val))))
            except Exception:
                pass
        elif pk == 'unit_scale':
            sc.unit_settings.scale_length = max(0.001, min(100.0, round(val, 3)))
        elif pk == 'vc_opacity':
            xp['viewcube_opacity'] = max(0, min(100, int(round(val))))
        elif pk == 'sb_samples':
            xp['shaderball_samples'] = max(4, min(64, int(round(val))))
        elif pk == 'fps':
            sc.render.fps = max(1, min(120, int(round(val))))
            sc.render.fps_base = 1.0
        elif pk == 'frame_start':
            sc.frame_start = int(round(val))
        elif pk == 'frame_end':
            sc.frame_end = int(round(val))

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
        import softimage_ppg as ppg
        if not self.drag:
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _commit():
            ek = sess.get('edit_key')
            eb = sess.get('edit_buf', '')
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if not ek:
                return
            if ek.startswith('TXT:'):
                sess.setdefault('data_state', _load_data_state())[ek[4:]] = eb.strip()
                _save_all(sess, context)
            elif ek.startswith('PREF:') and eb.strip():
                try:
                    self._apply_slider(context, sess, ek[5:], float(eb.strip()))
                    _save_all(sess, context)
                except ValueError:
                    pass

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and not sess.get('popup'):
            p = HITS.get(self.win_ptr)
            lx = (event.mouse_region_x / p.s) if p else 0
            step = -1 if event.type == 'WHEELUPMOUSE' else 1
            if lx <= 198:
                sess['tree_scroll'] = max(0.0, min(float(sess.get('tree_max_scroll', 0.0)), float(sess.get('tree_scroll', 0.0)) + step * 28.0))
            elif sess.get('category') in {'ROOT', 'EDITORS', 'COMMANDS', 'TOOLS'}:
                sess['grid_scroll'] = max(0, min(int(sess.get('grid_max_scroll', 0)), int(sess.get('grid_scroll', 0)) + step * 2))
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if self.drag:
            pk, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, sess, pk, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                _save_all(sess, context)
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit()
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

        if event.type == 'ESC' and event.value == 'PRESS':
            if sess.get('popup'):
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            with context.temp_override(window=win):
                bpy.ops.wm.window_close()
            return {'CANCELLED'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            _commit()
            if not hit:
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            kind, key, x0, y0, x1, y1, meta = hit
            prefs = context.preferences
            sc = context.scene
            ds = sess.setdefault('data_state', _load_data_state())
            xp = sess.setdefault('xsi_prefs', load_xsi_prefs())

            if kind == 'POP_OPT':
                pk, val = meta
                if pk == 'policy_mode':
                    ds['policy_mode'] = val
                elif pk == 'compute_type':
                    cp = _cycles_prefs()
                    if cp:
                        try:
                            cp.compute_device_type = val
                            cp.get_devices()
                        except Exception:
                            pass
                elif pk == 'render_device' and hasattr(sc, 'cycles'):
                    sc.cycles.device = val
                elif pk == 'vp_aa':
                    prefs.system.viewport_aa = val
                elif pk == 'aniso':
                    prefs.system.anisotropic_filter = val
                elif pk == 'interp':
                    prefs.edit.keyframe_new_interpolation_type = val
                elif pk == 'handle':
                    prefs.edit.keyframe_new_handle_type = val
                elif pk == 'color_space':
                    xp['color_space'] = val
                    ppg.set_default_color_mode(val)
                elif pk == 'unit_sys':
                    sc.unit_settings.system = val
                elif pk == 'vc_pos':
                    xp['viewcube_pos'] = val
                elif pk == 'vc_size':
                    xp['viewcube_size'] = val
                elif pk == 'sb_shape':
                    xp['shaderball_shape'] = val
                elif pk == 'sb_bg':
                    xp['shaderball_bg'] = val
                _save_all(sess, context)
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}

            sess['popup'] = None
            if kind == 'HELP':
                try:
                    __import__('openxsi_docs').open_topic(key or 'interface-overview')
                except Exception:
                    pass
                return {'RUNNING_MODAL'}
            elif kind == 'TREE_EXP':
                exp = sess.setdefault('expanded', {'ROOT'})
                if key in exp:
                    exp.remove(key)
                else:
                    exp.add(key)
            elif kind == 'CAT':
                sess['category'] = key
                sess['grid_scroll'] = 0
            elif kind == 'BTN':
                if key == 'CLOSE':
                    with context.temp_override(window=win):
                        bpy.ops.wm.window_close()
                    return {'CANCELLED'}
                if key == 'SAVE_PREFS':
                    _save_all(sess, context)
                elif key == 'NATIVE_PREFS':
                    with context.temp_override(window=win):
                        bpy.ops.wm.window_close()
                    try:
                        bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
                    except Exception:
                        pass
                    return {'CANCELLED'}
                elif key == 'TOGGLE_WS':
                    with context.temp_override(window=win):
                        bpy.ops.wm.window_close()
                    try:
                        bpy.app.timers.register(lambda: (bpy.ops.openxsi.toggle_workspace(), None)[1], first_interval=0.1)
                    except Exception:
                        pass
                    return {'CANCELLED'}
            elif kind == 'CHECK':
                if key == 'CHK:use_global_undo':
                    prefs.edit.use_global_undo = not prefs.edit.use_global_undo
                elif key == 'CHK:show_tooltips':
                    prefs.view.show_tooltips = not prefs.view.show_tooltips
                elif key == 'CHK:auto_save':
                    prefs.filepaths.use_auto_save_temporary_files = not prefs.filepaths.use_auto_save_temporary_files
                elif key == 'CHK:orbit_sel':
                    prefs.inputs.use_rotate_around_active = not prefs.inputs.use_rotate_around_active
                elif key == 'CHK:zoom_mouse':
                    prefs.inputs.use_zoom_to_mouse = not prefs.inputs.use_zoom_to_mouse
                elif key == 'CHK:auto_persp':
                    prefs.inputs.use_auto_perspective = not prefs.inputs.use_auto_perspective
                elif key == 'CHK:emu_3btn':
                    prefs.inputs.use_mouse_emulate_3_button = not prefs.inputs.use_mouse_emulate_3_button
                elif key == 'CHK:emu_numpad':
                    prefs.inputs.use_emulate_numpad = not prefs.inputs.use_emulate_numpad
                elif key == 'CHK:auto_import':
                    ds['auto_import'] = not bool(ds.get('auto_import', False))
                elif key == 'CHK:auto_export':
                    ds['auto_export'] = not bool(ds.get('auto_export', False))
                elif key == 'CHK:auto_sources':
                    ds['auto_sources'] = not bool(ds.get('auto_sources', False))
                elif key == 'CHK:auto_update':
                    ds['auto_update'] = not bool(ds.get('auto_update', True))
                    try:
                        __import__('modeling_preferences').write(ds['auto_update'])
                    except Exception:
                        pass
                elif key == 'CHK:use_drag_imm':
                    prefs.inputs.use_drag_immediately = not prefs.inputs.use_drag_immediately
                elif key == 'CHK:text_aa':
                    prefs.view.use_text_antialiasing = not prefs.view.use_text_antialiasing
                elif key == 'CHK:show_gizmo':
                    prefs.view.show_navigate_ui = not prefs.view.show_navigate_ui
                elif key == 'CHK:auto_key':
                    sc.tool_settings.use_keyframe_insert_auto = not sc.tool_settings.use_keyframe_insert_auto
                elif key == 'CHK:key_needed':
                    prefs.edit.use_keyframe_insert_needed = not prefs.edit.use_keyframe_insert_needed
                elif key == 'CHK:snap_on':
                    sc.tool_settings.use_snap = not sc.tool_settings.use_snap
                elif key == 'CHK:audio_scrub':
                    sc.use_audio_scrub = not sc.use_audio_scrub
                elif key == 'CHK:vc_show':
                    xp['viewcube_show'] = not bool(xp.get('viewcube_show', True))
                elif key == 'CHK:vc_fit':
                    xp['viewcube_fit'] = not bool(xp.get('viewcube_fit', True))
                elif key == 'CHK:vc_anim':
                    xp['viewcube_animate'] = not bool(xp.get('viewcube_animate', True))
                elif key == 'CHK:dup_parent':
                    xp['dup_keep_parent'] = not bool(xp.get('dup_keep_parent', True))
                elif key == 'CHK:dup_mats':
                    xp['dup_share_materials'] = not bool(xp.get('dup_share_materials', True))
                elif key == 'CHK:sel_hover':
                    xp['sel_highlight_hover'] = not bool(xp.get('sel_highlight_hover', True))
                elif key == 'CHK:show_multi_axes':
                    nxt = not bool(getattr(sc, 'openxsi_show_multi_axes', xp.get('show_multi_axes', False)))
                    xp['show_multi_axes'] = nxt
                    if hasattr(sc, 'openxsi_show_multi_axes'):
                        sc.openxsi_show_multi_axes = nxt
                elif key == 'CHK:comp_indep_local':
                    nxt = not bool(getattr(sc, 'openxsi_comp_indep_local', xp.get('comp_indep_local', False)))
                    xp['comp_indep_local'] = nxt
                    if hasattr(sc, 'openxsi_comp_indep_local'):
                        sc.openxsi_comp_indep_local = nxt
                elif key == 'CHK:script_log':
                    xp['script_log_commands'] = not bool(xp.get('script_log_commands', True))
                elif key == 'CHK:exp_auto':
                    xp['explorer_auto_expand'] = not bool(xp.get('explorer_auto_expand', True))
                elif key.startswith('DEV:'):
                    cp = _cycles_prefs()
                    if cp:
                        try:
                            cp.get_devices()
                            devs = [d for d in cp.devices if d.type == cp.compute_device_type or cp.compute_device_type == 'NONE']
                            di = int(key[4:])
                            if 0 <= di < len(devs):
                                devs[di].use = not devs[di].use
                        except Exception:
                            pass
                _save_all(sess, context)
            elif kind == 'CHOICE' and key.startswith('DD:'):
                pk = key[3:]
                opts_map = {
                    'policy_mode': [('ADD', 'Always Add'), ('ASK', 'Ask User'), ('IGNORE', 'Do Not Add')],
                    'compute_type': list(COMPUTE_OPTS),
                    'render_device': ['GPU', 'CPU'],
                    'vp_aa': list(VP_AA_OPTS),
                    'aniso': list(ANISO_OPTS),
                    'interp': list(INTERP_OPTS),
                    'handle': list(HANDLE_OPTS),
                    'color_space': list(COLOR_SPACE_OPTS),
                    'unit_sys': list(UNIT_SYSTEM_OPTS),
                    'vc_pos': list(VC_POS_OPTS),
                    'vc_size': list(VC_SIZE_OPTS),
                    'sb_shape': list(SB_SHAPE_OPTS),
                    'sb_bg': list(SB_BG_OPTS),
                }
                if pk in opts_map:
                    sess['popup'] = (pk, x0, y1 + 1, max(140, x1 - x0), opts_map[pk])
            elif kind == 'TXT':
                sess['edit_key'] = key
                sess['edit_buf'] = str(meta or '')
            elif kind == 'SLIDER_VAL' and key.startswith('PREF:'):
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
            elif kind == 'SLIDER' and key.startswith('PREF:'):
                pk = key[5:]
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                self._apply_slider(context, sess, pk, vmin + t * (vmax - vmin))
                self.drag = (pk, x0, x1, vmin, vmax)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_preferences_ppg(context, category='ROOT'):
    cat = category if category in ALL_CAT_LABELS else 'ROOT'
    wm = context.window_manager
    base_sess = {
        'category': cat,
        'expanded': {'ROOT'},
        'tree_scroll': 0.0,
        'grid_scroll': 0,
        'popup': None,
        'edit_key': None,
        'edit_buf': '',
        'data_state': _load_data_state(),
        'xsi_prefs': load_xsi_prefs(),
    }
    for w in wm.windows:
        if w.screen and w.screen.get(PPG_FLAG):
            SESSIONS[w.as_pointer()] = base_sess
            hwnd_ex = w.screen.get('openxsi_settings_hwnd', 0)
            if hwnd_ex:
                try:
                    import window_chrome
                    _, _, user, _, _ = window_chrome._api()
                    user.ShowWindow(hwnd_ex, 9)
                    user.SetForegroundWindow(hwnd_ex)
                except Exception:
                    pass
            w.screen.areas[0].tag_redraw()
            return {'FINISHED'}
    if bpy.app.background:
        return {'FINISHED'}
    import sys
    from sphere_window import native_windows
    before = {w.as_pointer() for w in wm.windows}
    native_before = native_windows() if sys.platform == 'win32' else set()
    src_area = max((a for a in context.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height, default=context.screen.areas[0])
    src_reg = next(r for r in src_area.regions if r.type == 'WINDOW')
    with context.temp_override(area=src_area, region=src_reg):
        bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    win = next((w for w in wm.windows if w.as_pointer() not in before), None)
    if win is None:
        return {'CANCELLED'}
    screen = win.screen
    for k in list(screen.keys()):
        if k.startswith('openxsi_'):
            del screen[k]
    screen[PPG_FLAG] = True
    screen['openxsi_ppg_title'] = 'Preferences'
    area = screen.areas[0]
    area.type = 'VIEW_3D'
    sp = area.spaces.active
    sp.show_region_ui = False
    sp.show_region_toolbar = False
    sp.show_region_header = False
    sp.show_region_hud = False
    sp.show_gizmo = False
    sp.overlay.show_overlays = False
    SESSIONS[win.as_pointer()] = base_sess
    if sys.platform == 'win32':
        handles = native_windows() - native_before
        if len(handles) == 1:
            try:
                import window_chrome, quit_guard
                ct, wt, user, _dwm, _cb = window_chrome._api()
                hwnd = next(iter(handles))
                user.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.UINT]
                user.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
                rc = wt.RECT()
                user.GetWindowRect(hwnd, ct.byref(rc))
                user.SetWindowTextW(hwnd, 'Preferences')
                import window_geometry as wg
                wg.apply_and_track('Preferences', hwnd, default_w=640, default_h=440)
                screen['openxsi_settings_hwnd'] = hwnd
                quit_guard.watch_editor(hwnd)
            except Exception:
                pass
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.preferences_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_preferences_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.preferences_ppg'
    bl_label = 'Preferences'
    bl_description = 'Open Softimage-style OpenXSI Preferences Explorer'

    category: bpy.props.StringProperty(default='ROOT')

    def execute(self, context):
        return open_preferences_ppg(context, category=self.category)


def register():
    global DRAW_HANDLE
    load_xsi_prefs()
    bpy.utils.register_class(OPENXSI_OT_preferences_modal)
    bpy.utils.register_class(OPENXSI_OT_preferences_ppg)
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
    for cls in (OPENXSI_OT_preferences_ppg, OPENXSI_OT_preferences_modal):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
