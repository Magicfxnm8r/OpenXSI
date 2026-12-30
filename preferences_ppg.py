"""Authentic Autodesk Softimage 2015 SP2 User Preferences PPG.

Replaces Blender's native Preferences popup for File > Preferences... (and Animation/Explorer/Right-Panel
Preferences entries) with a Softimage-styled two-pane Preferences window backed by live Blender,
Cycles GPU, Modeling, and Project Data Management preferences.
"""
import bpy

PPG_FLAG = 'openxsi_preferences_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}
HITS = {}
MODALS = set()

CATEGORIES = (
    ('GENERAL', 'General'),
    ('INTERACTION', 'Interaction'),
    ('DATA', 'Data Management'),
    ('MODELING', 'Tools (Modeling)'),
    ('RENDERING', 'Rendering'),
    ('DISPLAY', 'Display'),
    ('ANIMATION', 'Animation'),
)

INTERP_OPTS = ('BEZIER', 'LINEAR', 'CONSTANT')
HANDLE_OPTS = ('AUTO_CLAMPED', 'AUTO', 'VECTOR', 'FREE')
COMPUTE_OPTS = ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'NONE')
VP_AA_OPTS = ('OFF', 'FXAA', '5', '8', '11', '16', '32')
ANISO_OPTS = ('FILTER_0', 'FILTER_2', 'FILTER_4', 'FILTER_8', 'FILTER_16')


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


def _save_data_state(sess, context):
    ds = sess.get('data_state') or {}
    saved_any = False
    try:
        __import__('modeling_preferences').write(bool(ds.get('auto_update', True)))
        saved_any = True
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
        saved_any = True
    except Exception:
        pass
    try:
        bpy.ops.wm.save_userpref()
        saved_any = True
    except Exception:
        pass
    if saved_any:
        try:
            __import__('footer_controls').notice(context, 'OpenXSI Preferences saved')
        except Exception:
            pass
    return saved_any


def _cycles_prefs():
    try:
        addon = bpy.context.preferences.addons.get('cycles')
        return addon.preferences if addon else None
    except Exception:
        return None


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
    cat_label = dict(CATEGORIES).get(cat, 'General')
    lw, lh = p.background(f'Preferences : {cat_label}', help_topic='interface-overview')

    # Left Softimage Category Tree pane
    tree_w = 148.0
    body_top = 45.0
    body_bot = lh - 32.0
    p.box(0, body_top, tree_w, body_bot - body_top, ppg.COLORS['entry'])
    p.box(tree_w, body_top, 1, body_bot - body_top, ppg.COLORS['line'])
    p.box(0, body_top, tree_w, 18, ppg.COLORS['toolbar'])
    p.box(0, body_top + 18, tree_w, 1, ppg.COLORS['rule'])
    p.text(8, body_top + 3, 'Preferences', size=10.2, bold=True, color=ppg.COLORS['ink'])

    ty = body_top + 22.0
    for ckey, clbl in CATEGORIES:
        is_sel = (ckey == cat)
        if is_sel:
            p.box(2, ty, tree_w - 4, 20, (0.24, 0.39, 0.56, 1.0))
            p.text(12, ty + 3, clbl, size=10.2, bold=True, color=(1.0, 1.0, 1.0, 1.0))
        else:
            p.text(12, ty + 3, clbl, size=10.2, color=ppg.COLORS['ink'])
        p.hits.append(('CAT', ckey, 2, ty, tree_w - 2, ty + 20, None))
        ty += 21.0

    # Right Settings Pane
    gx = tree_w + 10.0
    gw = max(240.0, lw - gx - 10.0)
    ix = gx + 8.0
    iw = gw - 16.0
    bx = ix + 148.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    ds = sess.setdefault('data_state', _load_data_state())
    y = body_top + 6.0

    if cat == 'GENERAL':
        p.group(gx, y, gw, 92.0, 'Undo & Interface')
        ry = y + 18.0
        p.slider(ix, ry, iw, 'PREF:undo_steps', 'Undo Steps', float(prefs.edit.undo_steps), 0.0, 256.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:undo_steps'), edit_text=eb)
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

    elif cat == 'INTERACTION':
        p.group(gx, y, gw, 72.0, 'Interaction Model')
        ry = y + 18.0
        p.text(ix, ry + 2, 'Active Navigation:  Softimage 2015 (O Orbit, Z Pan/Zoom, V/C/X SRT)', size=9.8, bold=True, color=ppg.COLORS['ink'])
        ry += 24.0
        p.button(ix, ry, 180, 20, 'TOGGLE_WS', 'Switch Blender / OpenXSI')
        y += 80.0

        p.group(gx, y, gw, 162.0, 'Viewport Navigation & Input')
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
        p.text(ix, ry + 2, 'Controls how OpenXSI handles scenes opened from outside your project list.', size=9.2, color=ppg.COLORS['muted'])
        y += 84.0

        p.group(gx, y, gw, 166.0, 'Project Lists & Sync')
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

    elif cat == 'MODELING':
        p.group(gx, y, gw, 92.0, 'Construction History & Modeling')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_update', 'Construction Mode - Enable Auto Update', bool(ds.get('auto_update', True)))
        ry += 22.0
        p.text(ix, ry + 2, 'Automatically updates active Construction Mode after topology, shapes, and envelopes.', size=9.2, color=ppg.COLORS['muted'])
        ry += 22.0
        p.text(ix, ry + 2, 'Tip: Press + / - in 3D View to live-step Geometry Approximation Subdivision.', size=9.2, color=ppg.COLORS['muted'])
        y += 100.0

        p.group(gx, y, gw, 76.0, 'Mesh Editing Defaults')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CHK:use_drag_imm', 'Release Confirms Drag', bool(prefs.inputs.use_drag_immediately))
        ry += 24.0
        p.slider(ix, ry, iw, 'PREF:drag_thresh', 'Drag Threshold (px)', float(prefs.inputs.drag_threshold), 1.0, 30.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'PREF:drag_thresh'), edit_text=eb)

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
        p.group(gx, y, gw, gh, 'Detected Hardware Devices')
        ry = y + 18.0
        if not devs:
            p.text(ix, ry + 2, 'No GPU devices listed for selected compute type (using CPU).', size=9.4, color=ppg.COLORS['muted'])
        else:
            for idx_d, dev in enumerate(devs):
                p.checkbox_right(ix, ry, iw, f'DEV:{idx_d}', f'{dev.name} ({dev.type})'[:46], bool(dev.use))
                ry += 22.0

    elif cat == 'DISPLAY':
        p.group(gx, y, gw, 118.0, 'Viewport Quality & Text')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:vp_aa', 'Viewport Anti-Aliasing', str(prefs.system.viewport_aa), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:aniso', 'Anisotropic Filtering', str(prefs.system.anisotropic_filter), box_x=bx)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:text_aa', 'Text Anti-Aliasing', bool(prefs.view.use_text_antialiasing))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:show_gizmo', 'Show Viewport Gizmos', bool(prefs.view.show_navigate_ui))

    elif cat == 'ANIMATION':
        p.group(gx, y, gw, 118.0, 'FCurve & Keyframing Defaults')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:interp', 'Default Interpolation', str(prefs.edit.keyframe_new_interpolation_type), box_x=bx)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:handle', 'Default Handle Type', str(prefs.edit.keyframe_new_handle_type), box_x=bx)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:auto_key', 'Auto Keyframing (Scene)', bool(sc.tool_settings.use_keyframe_insert_auto))
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:key_needed', 'Only Insert Needed Keys', bool(prefs.edit.use_keyframe_insert_needed))

    # Footer Bar
    p.box(0, body_bot, lw, lh - body_bot, ppg.COLORS['toolbar'])
    p.box(0, body_bot, lw, 1, ppg.COLORS['rule'])
    p.button(8, body_bot + 5, 138, 22, 'NATIVE_PREFS', 'Blender Preferences...')
    p.button(lw - 196, body_bot + 5, 118, 22, 'SAVE_PREFS', 'Save Preferences')
    p.button(lw - 70, body_bot + 5, 62, 22, 'CLOSE', 'Close')

    # Dropdown popup
    pop = sess.get('popup')
    if pop:
        pk, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        py_c = min(py, body_bot - ph - 2)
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

    def _apply_slider(self, context, pk, val):
        prefs = context.preferences
        sc = context.scene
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
            elif ek.startswith('PREF:') and eb.strip():
                try:
                    self._apply_slider(context, ek[5:], float(eb.strip()))
                except ValueError:
                    pass

        if self.drag:
            pk, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, pk, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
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
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}

            sess['popup'] = None
            if kind == 'CAT':
                sess['category'] = key
            elif kind == 'BTN':
                if key == 'CLOSE':
                    with context.temp_override(window=win):
                        bpy.ops.wm.window_close()
                    return {'CANCELLED'}
                if key == 'SAVE_PREFS':
                    _save_data_state(sess, context)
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
                self._apply_slider(context, pk, vmin + t * (vmax - vmin))
                self.drag = (pk, x0, x1, vmin, vmax)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_preferences_ppg(context, category='GENERAL'):
    cat = category if category in dict(CATEGORIES) else 'GENERAL'
    wm = context.window_manager
    for w in wm.windows:
        if w.screen and w.screen.get(PPG_FLAG):
            SESSIONS[w.as_pointer()] = {'category': cat, 'popup': None, 'edit_key': None, 'edit_buf': '', 'data_state': _load_data_state()}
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
    SESSIONS[win.as_pointer()] = {'category': cat, 'popup': None, 'edit_key': None, 'edit_buf': '', 'data_state': _load_data_state()}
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
                user.SetWindowPos(hwnd, None, rc.left, rc.top, 600, 390, 0x0004 | 0x0010)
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
    bl_description = 'Open Softimage-style OpenXSI User Preferences PPG'

    category: bpy.props.StringProperty(default='GENERAL')

    def execute(self, context):
        return open_preferences_ppg(context, category=self.category)


def register():
    global DRAW_HANDLE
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
