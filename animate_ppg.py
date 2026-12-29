"""Authentic Softimage 2015 SP2 PPG windows for Animate toolbar dialogs:
Store Action, Plot to Action, Set Envelope, Shape Manager, and Apply Path.
"""
import bpy

PPG_FLAG = 'openxsi_animate_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # window_ptr -> dict(kind, title, obj_name, command, state, edit_key, edit_buf, error)
HITS = {}       # window_ptr -> Painter
MODALS = set()


def _rotation_path(obj):
    if obj.rotation_mode == 'QUATERNION':
        return 'rotation_quaternion'
    if obj.rotation_mode == 'AXIS_ANGLE':
        return 'rotation_axis_angle'
    return 'rotation_euler'


def _iter_fcurves(obj):
    adt = getattr(obj, 'animation_data', None)
    if not adt or not adt.action:
        return
    act = adt.action
    if hasattr(act, 'layers') and getattr(adt, 'action_slot', None):
        for layer in act.layers:
            for strip in getattr(layer, 'strips', []):
                bag = strip.channelbag(adt.action_slot) if hasattr(strip, 'channelbag') else None
                if bag:
                    yield from bag.fcurves
    elif hasattr(act, 'fcurves'):
        yield from act.fcurves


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


def _parse_int(val, fallback):
    try:
        return int(round(float(str(val).strip())))
    except (ValueError, TypeError):
        return fallback


def _commit_edit(sess):
    key = sess.get('edit_key')
    if not key:
        return
    buf = sess.get('edit_buf', '')
    st = sess['state']
    if key in {'start', 'end', 'step', 'clip_offset'}:
        val = _parse_int(buf, st.get(key, 1))
        if key == 'step':
            val = max(1, min(100, val))
        st[key] = val
    else:
        st[key] = buf.strip() or st.get(key, '')
    sess['edit_key'] = None
    sess['edit_buf'] = ''


def _execute_dialog(context, sess):
    kind = sess['kind']
    st = sess['state']
    sc = context.scene
    obj = sc.objects.get(sess['obj_name']) or context.view_layer.objects.active
    if obj is None:
        raise ValueError('No active object selected')

    if kind == 'STORE_ACTION':
        name = (st.get('action_name') or (obj.name + ' Action')).strip()
        cmd = sess['command']
        adt = obj.animation_data_create()
        if cmd == 'STORE_CURVES':
            if not adt.action:
                raise ValueError('Active object has no action/FCurves to store')
            action = adt.action.copy()
            action.name = name
            action.use_fake_user = True
            if st.get('mode') == 'KEYS':
                lo, hi = float(st['start']), float(st['end'])
                for fc in _iter_fcurves(obj):
                    pass
                # Trim copied action keyframes to Default In..Out when Copy/Cut Keys is chosen.
                if hasattr(action, 'layers'):
                    for layer in action.layers:
                        for strip in getattr(layer, 'strips', []):
                            for slot in action.slots:
                                bag = strip.channelbag(slot) if hasattr(strip, 'channelbag') else None
                                if not bag:
                                    continue
                                for fc in bag.fcurves:
                                    for kp in reversed(list(fc.keyframe_points)):
                                        if kp.co.x < lo - 1e-4 or kp.co.x > hi + 1e-4:
                                            fc.keyframe_points.remove(kp)
                                    fc.update()
        else:
            old_act = adt.action
            old_slot = getattr(adt, 'action_slot', None)
            action = bpy.data.actions.new(name)
            adt.action = action
            try:
                for path in ('location', _rotation_path(obj), 'scale'):
                    obj.keyframe_insert(data_path=path, frame=sc.frame_current)
                action.use_fake_user = True
            finally:
                adt.action = old_act
                if old_act and old_slot:
                    adt.action_slot = old_slot
        if st.get('add_clip'):
            track = adt.nla_tracks.new()
            track.name = action.name
            start_f = int(st.get('clip_offset', st.get('start', sc.frame_start)))
            track.strips.new(action.name, start_f, action)
        if st.get('remove_orig'):
            adt.action = None
        return True

    if kind == 'PLOT_ACTION':
        s_f = int(st['start'])
        e_f = int(st['end'])
        step = max(1, int(st['step']))
        if s_f > e_f:
            raise ValueError('Start Frame must be <= End Frame')
        cmd = sess['command']
        interp_map = {'Spline': 'BEZIER', 'Linear': 'LINEAR', 'Constant': 'CONSTANT'}
        interp = 'LINEAR' if st.get('fc_kind') == 'Raw Data' else interp_map.get(st.get('interp', 'Spline'), 'BEZIER')
        if cmd == 'BAKE_SRT_SHEAR':
            import cache_manager_io as cio
            cio.bake_shear_and_srt(
                context, obj, s_f, e_f, step=step, interp=interp,
                paste_keys=bool(st.get('paste_keys')),
                apply_action=bool(st.get('apply_action')),
                delete_action=bool(st.get('delete_action')),
                action_name=st.get('action_name', ''),
            )
            return True
        ch_types = {'LOCATION'} if cmd == 'BAKE_POSITION' else ({'ROTATION'} if cmd == 'BAKE_ROTATION' else {'LOCATION', 'ROTATION', 'SCALE'})
        old_act = obj.animation_data.action if obj.animation_data else None
        old_slot = getattr(obj.animation_data, 'action_slot', None) if obj.animation_data else None
        for o in sc.objects:
            o.select_set(o == obj)
        bpy.context.view_layer.objects.active = obj
        res = bpy.ops.nla.bake(
            frame_start=s_f, frame_end=e_f, step=step,
            only_selected=True, visual_keying=True,
            clear_constraints=False, clear_parents=False,
            use_current_action=bool(st.get('paste_keys')),
            bake_types={'OBJECT'}, channel_types=ch_types,
        )
        if res != {'FINISHED'}:
            raise RuntimeError('Plot bake did not complete')
        new_act = obj.animation_data.action if obj.animation_data else None
        if new_act is not None:
            if st.get('action_name'):
                new_act.name = st['action_name']
            for fc in _iter_fcurves(obj):
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                fc.update()
            if st.get('delete_action') and not st.get('apply_action'):
                obj.animation_data.action = old_act
                if old_act and old_slot:
                    obj.animation_data.action_slot = old_slot
                bpy.data.actions.remove(new_act)
            elif not st.get('apply_action'):
                new_act.use_fake_user = True
                obj.animation_data.action = old_act
                if old_act and old_slot:
                    obj.animation_data.action_slot = old_slot
        return True

    if kind == 'SET_ENVELOPE':
        meshes = [o for o in context.selected_objects if o.type == 'MESH']
        arm = obj if obj.type == 'ARMATURE' else next((o for o in context.selected_objects if o.type == 'ARMATURE'), None)
        if not arm or not meshes:
            raise ValueError('Select mesh(es) and an active armature')
        existing = {o: {m.persistent_uid for m in o.modifiers} for o in meshes}
        bar = __import__('main_menu_bar')
        prev = bar.BUSY
        bar.BUSY = True
        try:
            bpy.context.view_layer.objects.active = arm
            res = bpy.ops.object.parent_set(type='ARMATURE_AUTO' if st.get('auto_reassign', True) else 'ARMATURE_NAME')
            if res == {'FINISHED'}:
                cm = __import__('construction_modes')
                ck = 'ANIMATION' if st.get('apply_anim_region', True) else sc.openxsi_construction_mode
                for o in meshes:
                    for m in o.modifiers:
                        if m.type == 'ARMATURE' and m.persistent_uid not in existing[o]:
                            cm.mark(o, m, ck)
                    cm.order(o)
                if st.get('apply_anim_region', True) and sc.openxsi_construction_auto_update:
                    sc.openxsi_construction_mode = 'ANIMATION'
            return res == {'FINISHED'}
        finally:
            bar.BUSY = prev

    if kind == 'APPLY_PATH':
        t_name = st.get('target', '')
        target = sc.objects.get(t_name)
        if target is None or target.type != 'CURVE' or target == obj:
            raise ValueError('Choose a valid target Curve object')
        s_f = int(st['start'])
        e_f = int(st['end'])
        if s_f > e_f:
            raise ValueError('Start Frame must be <= End Frame')
        con = obj.constraints.new('FOLLOW_PATH')
        con.target = target
        con.use_fixed_location = True
        con.use_curve_follow = bool(st.get('tangent', True))
        dp = f'constraints["{con.name}"].offset_factor'
        con.offset_factor = 0.0
        obj.keyframe_insert(data_path=dp, frame=s_f)
        con.offset_factor = 1.0
        obj.keyframe_insert(data_path=dp, frame=e_f)
        interp = 'LINEAR' if st.get('linear', True) else 'BEZIER'
        for fc in _iter_fcurves(obj):
            if fc.data_path == dp:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
                fc.update()
        return True

    return True


def _draw_footer_btns(p, gx, gw, y, ok_label='OK', cancel_label='Cancel'):
    bw = (gw - 8) * 0.5
    p.button(gx, y, bw, 21, 'OK', ok_label)
    p.button(gx + bw + 8, y, bw, 21, 'CANCEL', cancel_label)


def _draw_animate_ppg():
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

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx, gw = 6, lw - 12
    ix, iw = gx + 8, gw - 16
    st = sess['state']
    kind = sess['kind']
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    def field_val(k):
        return eb if ek == k else str(st.get(k, ''))

    hdr = {'STORE_ACTION': 'Store Action',
           'PLOT_ACTION': 'Plot to Action (Shearing & SRT)' if sess['command'] == 'BAKE_SRT_SHEAR' else 'Plot to Action',
           'SET_ENVELOPE': 'Set Envelope', 'SHAPE_MANAGER': 'Shape Manager',
           'APPLY_PATH': 'Apply Path', 'CACHE_MANAGER': 'Cache Manager'}.get(kind, 'Animate')
    p.background(hdr)
    y = 48

    if kind == 'STORE_ACTION':
        obj = context.scene.objects.get(sess['obj_name'])
        n_items = sum(1 for _ in _iter_fcurves(obj)) if (obj and sess['command'] == 'STORE_CURVES') else 9
        p.group(gx, y, gw, 82, 'Original Animation')
        is_keys = (st['mode'] == 'KEYS')
        p.radio(ix, y + 16, 'MODE_FCURVES', 'Copy/Cut Entire Fcurves', not is_keys)
        p.radio(ix, y + 34, 'MODE_KEYS', 'Copy/Cut Keys', is_keys)
        p.checkbox_right(ix, y + 51, iw, 'RIPPLE', 'Ripple Keys', bool(st['ripple']), enabled=(is_keys and bool(st['remove_orig'])))
        p.checkbox_right(ix, y + 66, iw, 'LAYERS', 'Include Animation Layers', bool(st['layers']))
        y += 88

        p.group(gx, y, gw, 82, 'New Source')
        p.text_field(ix, y + 16, iw, 'action_name', 'Action Name', field_val('action_name'), box_x=ix + 112, active=(ek == 'action_name'))
        p.text(ix, y + 39, 'Number of Items', size=10.5, color=ppg.COLORS['muted'])
        p.dots(ix + 96, ix + 112, y + 47)
        p.text(ix + 116, y + 39, str(n_items), size=10.5, bold=True)
        p.text_field(ix, y + 57, iw * 0.5 - 4, 'start', 'Default In', field_val('start'), box_x=ix + 70, active=(ek == 'start'))
        p.text_field(ix + iw * 0.5 + 4, y + 57, iw * 0.5 - 4, 'end', 'Out', field_val('end'), box_x=ix + iw * 0.5 + 34, active=(ek == 'end'))
        y += 88

        p.group(gx, y, gw, 76, 'Once Done Creating the Source')
        p.checkbox_right(ix, y + 16, iw, 'REMOVE_ORIG', 'Remove Original Animation', bool(st['remove_orig']))
        p.checkbox_right(ix, y + 34, iw, 'ADD_CLIP', 'Add Source as a Clip in the Mixer', bool(st['add_clip']))
        p.text_field(ix, y + 51, iw, 'clip_offset', 'Clip Offset', field_val('clip_offset'), box_x=ix + 112, active=(ek == 'clip_offset'), enabled=bool(st['add_clip']))
        y += 84
        _draw_footer_btns(p, gx, gw, y)

    elif kind == 'PLOT_ACTION':
        p.text_field(ix, y, iw, 'action_name', 'Action Name', field_val('action_name'), box_x=ix + 102, active=(ek == 'action_name'))
        y += 24
        p.group(gx, y, gw, 78, 'Time Span Options')
        p.text_field(ix, y + 16, iw, 'start', 'Start Frame', field_val('start'), box_x=ix + 112, active=(ek == 'start'))
        p.text_field(ix, y + 36, iw, 'end', 'End Frame', field_val('end'), box_x=ix + 112, active=(ek == 'end'))
        p.text_field(ix, y + 56, iw, 'step', 'Step Value', field_val('step'), box_x=ix + 112, active=(ek == 'step'))
        y += 84

        p.group(gx, y, gw, 126, 'Fcurve Options')
        p.choice(ix, y + 16, iw, 'FC_KIND', 'Kind of Fcurve', st['fc_kind'], box_x=ix + 112)
        p.choice(ix, y + 37, iw, 'INTERP', 'Interpolation', st['interp'], box_x=ix + 112, enabled=(st['fc_kind'] == 'Standard'))
        p.checkbox_right(ix, y + 59, iw, 'CONT_ROT', 'Process rotations to ensure continuity', bool(st['cont_rot']))
        p.checkbox_right(ix, y + 78, iw, 'FIT_CURVE', 'Fit Plotted Values with an Fcurve', bool(st['fit_curve']))
        p.slider(ix, y + 99, iw, 'FIT_TOL', 'Fit Tolerance', float(st['fit_tol']), 0.01, 2.0, box_x=ix + 112, val_w=42, enabled=bool(st['fit_curve']), dot=False)
        y += 132

        p.group(gx, y, gw, 76, 'Plotted Action')
        p.checkbox_right(ix, y + 16, iw, 'APPLY_ACT', 'Apply plotted animation to object', bool(st['apply_action']))
        p.checkbox_right(ix, y + 35, iw, 'PASTE_KEYS', 'Apply using paste keys rather than replace curve', bool(st['paste_keys']))
        p.checkbox_right(ix, y + 54, iw, 'DELETE_ACT', 'Delete plotted action', bool(st['delete_action']))
        y += 84
        _draw_footer_btns(p, gx, gw, y)

    elif kind == 'SET_ENVELOPE':
        meshes = [o.name for o in context.selected_objects if o.type == 'MESH']
        p.group(gx, y, gw, 44, 'When Adding Deformers')
        p.checkbox_right(ix, y + 18, iw, 'AUTO_REASSIGN', 'Automatically Reassign Envelope', bool(st['auto_reassign']))
        y += 50
        p.group(gx, y, gw, 62, 'Construction Mode')
        p.checkbox_right(ix, y + 18, iw, 'ANIM_REG', 'Apply in Animation region', bool(st['apply_anim_region']))
        p.text(ix, y + 38, f'Target meshes: {", ".join(meshes[:3]) or "(none)"}', size=10.0, color=ppg.COLORS['muted'])
        y += 70
        _draw_footer_btns(p, gx, gw, y, ok_label='Apply Envelope', cancel_label='Cancel')

    elif kind == 'SHAPE_MANAGER':
        obj = context.scene.objects.get(sess['obj_name'])
        p.group(gx, y, gw, 66, 'Store Shape Key')
        p.text_field(ix, y + 16, iw, 'shape_name', 'Shape Name', field_val('shape_name'), box_x=ix + 88, active=(ek == 'shape_name'))
        bw2 = (iw - 6) * 0.5
        p.button(ix, y + 40, bw2, 19, 'STORE_SHAPE', 'Store Shape')
        p.button(ix + bw2 + 6, y + 40, bw2, 19, 'STORE_KEY', 'Store & Key')
        y += 72

        keys = []
        if obj and obj.type == 'MESH' and obj.data.shape_keys:
            keys = [k for k in obj.data.shape_keys.key_blocks[1:]]
        p.group(gx, y, gw, 182, f'Animate Shapes ({len(keys)})')
        if not keys:
            p.text(ix, y + 26, 'No shape keys yet. Use Store Shape above.', size=10.5, color=ppg.COLORS['muted'])
        else:
            offset = int(st.get('scroll', 0))
            visible = keys[offset:offset + 6]
            for i, kb in enumerate(visible):
                ry = y + 18 + i * 25
                p.slider(ix, ry, iw - 38, f'SK:{kb.name}', kb.name[:14], float(kb.value), 0.0, 1.0, box_x=ix + 96, val_w=40)
                p.button(ix + iw - 34, ry, 34, 17, f'KEY_SK:{kb.name}', 'Key')
            if len(keys) > 6:
                p.button(ix, y + 160, 44, 17, 'SCROLL_UP', 'Prev')
                p.button(ix + 48, y + 160, 44, 17, 'SCROLL_DN', 'Next')
        y += 190
        bw_c = (gw - 8) * 0.5
        p.button(gx, y, bw_c, 21, 'RESET_SHAPES', 'Reset All to 0')
        p.button(gx + bw_c + 8, y, bw_c, 21, 'CANCEL', 'Close')

    elif kind == 'APPLY_PATH':
        curves = [o.name for o in context.scene.objects if o.type == 'CURVE']
        if not st.get('target') and curves:
            st['target'] = curves[0]
        p.group(gx, y, gw, 44, 'Path Curve')
        p.choice(ix, y + 17, iw, 'TARGET_CURVE', 'Target Curve', st.get('target') or '(no curves in scene)', box_x=ix + 96)
        y += 50
        p.group(gx, y, gw, 102, 'Path Options')
        p.text_field(ix, y + 16, iw, 'start', 'Start Frame', field_val('start'), box_x=ix + 112, active=(ek == 'start'))
        p.text_field(ix, y + 37, iw, 'end', 'End Frame', field_val('end'), box_x=ix + 112, active=(ek == 'end'))
        p.checkbox_right(ix, y + 60, iw, 'LINEAR', 'Linear', bool(st['linear']))
        p.checkbox_right(ix, y + 79, iw, 'TANGENT', 'Tangent', bool(st['tangent']))
        y += 110
        _draw_footer_btns(p, gx, gw, y)

    elif kind == 'CACHE_MANAGER':
        import cache_manager_io as cio
        y = p.tabs(y - 2, [('READ', 'Read'), ('WRITE', 'Write'), ('SIM', 'Simulation')], st['tab'])
        tab = st['tab']
        if tab == 'WRITE':
            p.group(gx, y, gw, 128, 'Caching Files')
            p.text_field(ix, y + 16, iw - 28, 'cache_path', 'Path',
                         eb if ek == 'cache_path' else ('...' + st['cache_path'][-26:] if len(st['cache_path']) > 29 else st['cache_path']),
                         box_x=ix + 78, active=(ek == 'cache_path'))
            p.button(ix + iw - 24, y + 16, 24, 18, 'BROWSE_WRITE', '...')
            p.text_field(ix, y + 37, iw, 'file_name', 'File Name', field_val('file_name'), box_x=ix + 78, active=(ek == 'file_name'))
            p.text_field(ix, y + 58, iw * 0.45, 'version', 'Version', field_val('version'), box_x=ix + 78, active=(ek == 'version'))
            p.choice(ix + iw * 0.48, y + 58, iw * 0.52, 'CACHE_FMT', 'Format', st['format'], box_x=ix + iw * 0.48 + 52)
            preview_obj = st['write_objs'][0] if st['write_objs'] else (sess['obj_name'] or 'Object')
            resolved = cio.resolve_cache_path(st['cache_path'], st['file_name'], preview_obj, st['version'], st['format'], st['start'])
            r_disp = ('...' + resolved[-46:]) if len(resolved) > 49 else resolved
            p.text(ix, y + 81, f'Resolved: {r_disp}', size=9.2, color=ppg.COLORS['muted'])
            p.button(ix, y + 99, iw, 21, 'WRITE_CACHE', 'Write Cache')
            y += 134

            p.group(gx, y, gw, 106, f'Objects List ({len(st["write_objs"])})')
            p.border_round(ix, y + 16, iw - 74, 80, ppg.COLORS['entry'], radius=2, border=ppg.COLORS['line'])
            sel_wi = int(st.get('sel_write_idx', 0))
            for i, nm in enumerate(st['write_objs'][:5]):
                ry = y + 18 + i * 15
                if i == sel_wi:
                    p.box(ix + 2, ry, iw - 78, 14, (0.49, 0.58, 0.68, 1.0))
                p.text(ix + 6, ry + 1, nm[:32], size=9.8, color=ppg.COLORS['ink'])
                p.hits.append(('BTN', f'SEL_WO:{i}', ix + 2, ry, ix + iw - 76, ry + 14, None))
            p.button(ix + iw - 68, y + 16, 68, 20, 'ADD_WO', 'Add Sel')
            p.button(ix + iw - 68, y + 40, 68, 20, 'REM_WO', 'Remove')
            p.button(ix + iw - 68, y + 64, 68, 20, 'CLR_WO', 'Clear')
            y += 112

            p.group(gx, y, gw, 94, 'Additional Options')
            p.text_field(ix, y + 18, iw * 0.31, 'start', 'Start', field_val('start'), box_x=ix + 38, active=(ek == 'start'))
            p.text_field(ix + iw * 0.34, y + 18, iw * 0.30, 'end', 'End', field_val('end'), box_x=ix + iw * 0.34 + 34, active=(ek == 'end'))
            p.text_field(ix + iw * 0.67, y + 18, iw * 0.33, 'step', 'Step', field_val('step'), box_x=ix + iw * 0.67 + 36, active=(ek == 'step'))
            p.checkbox_right(ix, y + 46, iw, 'GLOBAL_SPACE', 'Baked Animation - All Transforms (Global Space)', bool(st['global_space']))
            p.text(ix, y + 69, 'Tokens: [object]  [version]  [frame]', size=9.2, color=ppg.COLORS['muted'])
            y += 102

        elif tab == 'READ':
            p.group(gx, y, gw, 118, f'Cache List ({len(st["read_files"])})')
            p.border_round(ix, y + 16, iw - 74, 70, ppg.COLORS['entry'], radius=2, border=ppg.COLORS['line'])
            sel_ri = int(st.get('sel_read_idx', 0))
            for i, fp in enumerate(st['read_files'][:4]):
                ry = y + 18 + i * 16
                if i == sel_ri:
                    p.box(ix + 2, ry, iw - 78, 15, (0.49, 0.58, 0.68, 1.0))
                lbl = ('...' + fp[-34:]) if len(fp) > 37 else fp
                p.text(ix + 6, ry + 1, lbl, size=9.5, color=ppg.COLORS['ink'])
                p.hits.append(('BTN', f'SEL_RF:{i}', ix + 2, ry, ix + iw - 76, ry + 15, None))
            p.button(ix + iw - 68, y + 16, 68, 20, 'BROWSE_READ', 'Add File...')
            p.button(ix + iw - 68, y + 40, 68, 20, 'REM_RF', 'Remove')
            p.button(ix + iw - 68, y + 64, 68, 20, 'CLR_RF', 'Clear')
            p.button(ix, y + 91, (iw - 6) * 0.5, 20, 'DUMP_HDR', 'Dump Header')
            p.button(ix + (iw - 6) * 0.5 + 6, y + 91, (iw - 6) * 0.5, 20, 'APPLY_ALL', 'Apply All')
            y += 124

            p.group(gx, y, gw, 102, f'Apply to Objects ({len(st["read_objs"])})')
            p.border_round(ix, y + 16, iw - 74, 56, ppg.COLORS['entry'], radius=2, border=ppg.COLORS['line'])
            sel_ro = int(st.get('sel_read_obj_idx', 0))
            for i, nm in enumerate(st['read_objs'][:3]):
                ry = y + 18 + i * 17
                if i == sel_ro:
                    p.box(ix + 2, ry, iw - 78, 15, (0.49, 0.58, 0.68, 1.0))
                p.text(ix + 6, ry + 1, nm[:32], size=9.8, color=ppg.COLORS['ink'])
                p.hits.append(('BTN', f'SEL_RO:{i}', ix + 2, ry, ix + iw - 76, ry + 15, None))
            p.button(ix + iw - 68, y + 16, 68, 18, 'ADD_RO', 'Add Sel')
            p.button(ix + iw - 68, y + 36, 68, 18, 'REM_RO', 'Remove')
            p.button(ix + iw - 68, y + 56, 68, 18, 'CLR_RO', 'Clear')
            p.checkbox_right(ix, y + 78, iw, 'RESET_XFORM', 'Reset Animation - All Transforms', bool(st['reset_xform']))
            y += 108

            entries = cio.scene_cache_entries(context)
            p.group(gx, y, gw, 96, f'Scene Animation Cache Path ({len(entries)})')
            p.border_round(ix, y + 16, iw, 50, ppg.COLORS['entry'], radius=2, border=ppg.COLORS['line'])
            if not entries:
                p.text(ix + 6, y + 32, 'No Mesh Cache modifiers in scene.', size=9.5, color=ppg.COLORS['muted'])
            else:
                for i, (oname, _mname, _raw, res, valid) in enumerate(entries[:3]):
                    ry = y + 18 + i * 15
                    bg_c = (0.76, 0.76, 0.76, 1.0) if valid else (0.86, 0.56, 0.56, 1.0)
                    p.box(ix + 2, ry, iw - 4, 14, bg_c)
                    tag = 'OK' if valid else 'MISSING'
                    tail = ('...' + res[-19:]) if len(res) > 22 else res
                    p.text(ix + 6, ry + 1, f'{oname[:18]} | {tag} | {tail}', size=9.0, color=ppg.COLORS['ink'])
            bw2 = (iw - 6) * 0.5
            p.button(ix, y + 70, bw2, 20, 'SEL_CACHED', 'Select Scene Objects')
            p.button(ix + bw2 + 6, y + 70, bw2, 20, 'DEL_CACHED', 'Delete Sources/Clips')
            y += 104

        else:  # SIM
            sc = context.scene
            fps = float(sc.render.fps) / max(0.001, float(sc.render.fps_base or 1.0))
            p.group(gx, y, gw, 110, 'Simulation Time Control')
            for idx, (lbl, val) in enumerate((
                ('Start Frame', str(sc.frame_start)),
                ('End Frame', str(sc.frame_end)),
                ('Current Frame', str(sc.frame_current)),
                ('Frame Rate (FPS)', f'{fps:.2f}'),
            )):
                ry = y + 18 + idx * 21
                p.text(ix, ry + 2, lbl, size=10.5)
                p.dots(ix + p._text_w(lbl, size=10.5) + 4, ix + 136, ry + 10)
                p.text(ix + 142, ry + 2, val, size=10.5, bold=True)
            y += 116
            obj = sc.objects.get(sess['obj_name'])
            sim_types = {'CLOTH', 'SOFT_BODY', 'FLUID', 'COLLISION', 'PARTICLE_SYSTEM'}
            mods = [f'{m.name} ({m.type})' for m in (obj.modifiers if obj else []) if m.type in sim_types]
            p.group(gx, y, gw, 126, f'Active Object Simulations ({len(mods)})')
            if not mods:
                p.text(ix, y + 24, 'No Cloth / SoftBody / Fluid / Particle modifiers on active object.', size=9.6, color=ppg.COLORS['muted'])
            else:
                for i, label in enumerate(mods[:5]):
                    p.text(ix, y + 20 + i * 18, label[:44], size=10.0)
            y += 132
            bw2 = (gw - 8) * 0.5
            p.button(gx, y, bw2, 22, 'SIM_BAKE_ALL', 'Bake All Dynamics')
            p.button(gx + bw2 + 8, y, bw2, 22, 'SIM_FREE_ALL', 'Free All Bakes')
            y += 88

        p.button(gx, (p.h / p.s) - 34, gw, 21, 'CANCEL', 'Close')

    if sess.get('error'):
        p.text(10, (p.h / p.s) - 52 if kind == 'CACHE_MANAGER' else (p.h / p.s) - 18, str(sess['error'])[:66], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        p.text(10, (p.h / p.s) - 52 if kind == 'CACHE_MANAGER' else (p.h / p.s) - 18, str(sess['status'])[:66], size=9.2, color=(0.08, 0.28, 0.10, 1.0))

    HITS[wptr] = p


class OPENXSI_OT_animate_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.animate_ppg_modal'
    bl_label = 'Animate PPG Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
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
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        st = sess['state']

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    lx = event.mouse_region_x / p.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    if key == 'FIT_TOL':
                        st['fit_tol'] = val
                    elif key.startswith('SK:'):
                        obj = context.scene.objects.get(sess['obj_name'])
                        kb = obj.data.shape_keys.key_blocks.get(key[3:]) if (obj and obj.data.shape_keys) else None
                        if kb:
                            kb.value = val
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit(sess)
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
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                if sess.get('edit_key'):
                    _commit_edit(sess)
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'TEXT' and key == sess['edit_key']):
                _commit_edit(sess)
            sess['error'] = ''

            if kind == 'TEXT':
                sess['edit_key'] = key
                sess['edit_buf'] = str(st.get(key, ''))
            elif kind == 'SLIDER':
                vmin, vmax = meta
                lx = event.mouse_region_x / p.s
                t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                val = vmin + t * (vmax - vmin)
                if key == 'FIT_TOL':
                    st['fit_tol'] = val
                elif key.startswith('SK:'):
                    obj = context.scene.objects.get(sess['obj_name'])
                    kb = obj.data.shape_keys.key_blocks.get(key[3:]) if (obj and obj.data.shape_keys) else None
                    if kb:
                        kb.value = val
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'TAB':
                st['tab'] = key
            elif kind == 'RADIO':
                st['mode'] = 'FCURVES' if key == 'MODE_FCURVES' else 'KEYS'
            elif kind == 'CHECK':
                cmap = {
                    'RIPPLE': 'ripple', 'LAYERS': 'layers', 'REMOVE_ORIG': 'remove_orig',
                    'ADD_CLIP': 'add_clip', 'CONT_ROT': 'cont_rot', 'FIT_CURVE': 'fit_curve',
                    'APPLY_ACT': 'apply_action', 'PASTE_KEYS': 'paste_keys', 'DELETE_ACT': 'delete_action',
                    'AUTO_REASSIGN': 'auto_reassign', 'ANIM_REG': 'apply_anim_region',
                    'LINEAR': 'linear', 'TANGENT': 'tangent',
                    'GLOBAL_SPACE': 'global_space', 'RESET_XFORM': 'reset_xform',
                }
                if key in cmap:
                    st[cmap[key]] = not bool(st.get(cmap[key]))
            elif kind == 'CHOICE':
                if key == 'FC_KIND':
                    opts = ('Standard', 'Boolean', 'Integer', 'Raw Data')
                    st['fc_kind'] = opts[(opts.index(st['fc_kind']) + 1) % len(opts)]
                elif key == 'INTERP':
                    opts = ('Spline', 'Linear', 'Constant')
                    st['interp'] = opts[(opts.index(st['interp']) + 1) % len(opts)]
                elif key == 'TARGET_CURVE':
                    curves = [o.name for o in context.scene.objects if o.type == 'CURVE']
                    if curves:
                        cur = st.get('target', '')
                        st['target'] = curves[(curves.index(cur) + 1) % len(curves)] if cur in curves else curves[0]
                elif key == 'CACHE_FMT':
                    opts = ('PointCache2 (.pc2)', 'Alembic (.abc)', 'MDD (.mdd)')
                    st['format'] = opts[(opts.index(st['format']) + 1) % len(opts)]
            elif kind == 'BTN':
                sess['status'] = ''
                if key == 'CANCEL':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'OK':
                    try:
                        _execute_dialog(context, sess)
                        _close_win(self.win_ptr)
                        return {'FINISHED'}
                    except (ValueError, RuntimeError, TypeError) as err:
                        sess['error'] = str(err)
                elif key in {'BROWSE_WRITE', 'BROWSE_READ'}:
                    bpy.ops.openxsi.cache_browse('INVOKE_DEFAULT', win_ptr=str(self.win_ptr), mode=('WRITE' if key == 'BROWSE_WRITE' else 'READ'))
                elif key == 'ADD_WO':
                    for o in context.selected_objects:
                        if o.type == 'MESH' and o.name not in st['write_objs']:
                            st['write_objs'].append(o.name)
                elif key == 'REM_WO' and st['write_objs']:
                    idx = min(int(st.get('sel_write_idx', 0)), len(st['write_objs']) - 1)
                    st['write_objs'].pop(idx)
                    st['sel_write_idx'] = max(0, idx - 1)
                elif key == 'CLR_WO':
                    st['write_objs'].clear()
                    st['sel_write_idx'] = 0
                elif key.startswith('SEL_WO:'):
                    st['sel_write_idx'] = int(key[7:])
                elif key == 'ADD_RO':
                    for o in context.selected_objects:
                        if o.type == 'MESH' and o.name not in st['read_objs']:
                            st['read_objs'].append(o.name)
                elif key == 'REM_RO' and st['read_objs']:
                    idx = min(int(st.get('sel_read_obj_idx', 0)), len(st['read_objs']) - 1)
                    st['read_objs'].pop(idx)
                    st['sel_read_obj_idx'] = max(0, idx - 1)
                elif key == 'CLR_RO':
                    st['read_objs'].clear()
                    st['sel_read_obj_idx'] = 0
                elif key.startswith('SEL_RO:'):
                    st['sel_read_obj_idx'] = int(key[7:])
                elif key == 'REM_RF' and st['read_files']:
                    idx = min(int(st.get('sel_read_idx', 0)), len(st['read_files']) - 1)
                    st['read_files'].pop(idx)
                    st['sel_read_idx'] = max(0, idx - 1)
                elif key == 'CLR_RF':
                    st['read_files'].clear()
                    st['sel_read_idx'] = 0
                elif key.startswith('SEL_RF:'):
                    st['sel_read_idx'] = int(key[7:])
                elif key == 'WRITE_CACHE':
                    import cache_manager_io as cio
                    try:
                        written = cio.write_cache_objects(
                            context, st['write_objs'], st['cache_path'], st['file_name'],
                            st['version'], st['format'], st['start'], st['end'], st['step'], st['global_space'],
                        )
                        for pth in written:
                            if pth not in st['read_files']:
                                st['read_files'].append(pth)
                        sess['status'] = f'Wrote {len(written)} cache file(s): {written[0].rsplit(chr(92), 1)[-1]}'
                    except (OSError, ValueError, RuntimeError, TypeError) as err:
                        sess['error'] = str(err)
                elif key == 'APPLY_ALL':
                    import cache_manager_io as cio
                    try:
                        applied = cio.apply_cache_to_objects(
                            context, st['read_files'], st['read_objs'],
                            reset_transforms=bool(st['reset_xform']),
                            start_frame=int(st['start']),
                        )
                        sess['status'] = f'Applied cache to: {", ".join(applied[:3])}'
                    except (OSError, ValueError, RuntimeError, TypeError) as err:
                        sess['error'] = str(err)
                elif key == 'DUMP_HDR':
                    import cache_manager_io as cio
                    if st['read_files']:
                        idx = min(int(st.get('sel_read_idx', 0)), len(st['read_files']) - 1)
                        sess['status'] = cio.dump_cache_header(st['read_files'][idx])
                    else:
                        sess['error'] = 'No cache file selected in Cache List'
                elif key == 'SEL_CACHED':
                    import cache_manager_io as cio
                    names = {oname for oname, *_ in cio.scene_cache_entries(context)}
                    for o in context.scene.objects:
                        o.select_set(o.name in names)
                    sess['status'] = f'Selected {len(names)} cached object(s)'
                elif key == 'DEL_CACHED':
                    removed = 0
                    for o in list(context.scene.objects):
                        for m in list(o.modifiers):
                            if m.type == 'MESH_CACHE':
                                o.modifiers.remove(m)
                                removed += 1
                    sess['status'] = f'Deleted {removed} cache modifier(s)'
                elif key == 'SIM_BAKE_ALL':
                    try:
                        bpy.ops.ptcache.bake_all(bake=True)
                        sess['status'] = 'Baked all dynamics caches'
                    except RuntimeError as err:
                        sess['error'] = str(err)
                elif key == 'SIM_FREE_ALL':
                    try:
                        bpy.ops.ptcache.free_bake_all()
                        sess['status'] = 'Freed all dynamics bakes'
                    except RuntimeError as err:
                        sess['error'] = str(err)
                elif key in {'STORE_SHAPE', 'STORE_KEY'}:
                    obj = context.scene.objects.get(sess['obj_name'])
                    if obj and obj.type == 'MESH':
                        if not obj.data.shape_keys:
                            obj.shape_key_add(name='Basis', from_mix=False)
                        sname = (st.get('shape_name') or 'Shape').strip()
                        kb = obj.shape_key_add(name=sname, from_mix=True)
                        if key == 'STORE_KEY':
                            kb.value = 1.0
                            kb.keyframe_insert(data_path='value', frame=context.scene.frame_current)
                elif key.startswith('KEY_SK:'):
                    obj = context.scene.objects.get(sess['obj_name'])
                    kb = obj.data.shape_keys.key_blocks.get(key[7:]) if (obj and obj.data.shape_keys) else None
                    if kb:
                        kb.keyframe_insert(data_path='value', frame=context.scene.frame_current)
                elif key == 'RESET_SHAPES':
                    obj = context.scene.objects.get(sess['obj_name'])
                    if obj and obj.data.shape_keys:
                        for kb in obj.data.shape_keys.key_blocks[1:]:
                            kb.value = 0.0
                elif key == 'SCROLL_UP':
                    st['scroll'] = max(0, int(st.get('scroll', 0)) - 1)
                elif key == 'SCROLL_DN':
                    st['scroll'] = int(st.get('scroll', 0)) + 1
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def _open(context, kind, command, title, width, height, init_state):
    import softimage_ppg as ppg
    obj = context.view_layer.objects.active
    full_title = f'Scene_Root : {obj.name if obj else "Scene"} : {title}'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, width, height)
    if win is None or screen is None:
        return {'CANCELLED'}
    # Force-refresh title & size when reusing the single Animate PPG window across different dialogs.
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'kind': kind,
        'title': full_title,
        'command': command,
        'obj_name': obj.name if obj else '',
        'state': dict(init_state),
        'edit_key': None,
        'edit_buf': '',
        'error': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.animate_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def open_store_action(context, command):
    obj = context.view_layer.objects.active
    sc = context.scene
    return _open(context, 'STORE_ACTION', command, 'Store Action', 362, 342, {
        'mode': 'FCURVES', 'ripple': False, 'layers': False,
        'action_name': (obj.name if obj else 'Object') + ' Action',
        'start': sc.frame_start, 'end': sc.frame_end,
        'remove_orig': False, 'add_clip': False, 'clip_offset': sc.frame_start,
    })


def open_plot_action(context, command):
    obj = context.view_layer.objects.active
    sc = context.scene
    return _open(context, 'PLOT_ACTION', command, 'Plot to Action', 376, 408, {
        'action_name': (obj.name if obj else 'Object') + ' Plotted',
        'start': sc.frame_start, 'end': sc.frame_end, 'step': 1,
        'fc_kind': 'Standard', 'interp': 'Spline',
        'cont_rot': True, 'fit_curve': False, 'fit_tol': 0.1,
        'apply_action': True, 'paste_keys': False, 'delete_action': False,
    })


def open_set_envelope(context):
    return _open(context, 'SET_ENVELOPE', 'ENVELOPE_SET', 'Set Envelope', 356, 208, {
        'auto_reassign': True, 'apply_anim_region': True,
    })


def open_shape_manager(context):
    return _open(context, 'SHAPE_MANAGER', 'SHAPE_MANAGER', 'Shape Manager', 368, 358, {
        'shape_name': 'Shape', 'scroll': 0,
    })


def open_apply_path(context):
    sc = context.scene
    curves = [o.name for o in sc.objects if o.type == 'CURVE']
    return _open(context, 'APPLY_PATH', 'PATH', 'Apply Path', 356, 252, {
        'target': curves[0] if curves else '',
        'start': sc.frame_start, 'end': sc.frame_end,
        'linear': True, 'tangent': True,
    })


def open_cache_manager(context):
    import cache_manager_io as cio
    sc = context.scene
    sel_meshes = [o.name for o in context.selected_objects if o.type == 'MESH']
    return _open(context, 'CACHE_MANAGER', 'CACHE_MANAGER', 'Cache Manager', 440, 512, {
        'tab': 'WRITE',
        'cache_path': cio.default_cache_dir(),
        'file_name': '[object]_[version]',
        'version': 'v01',
        'format': 'PointCache2 (.pc2)',
        'write_objs': list(sel_meshes),
        'sel_write_idx': 0,
        'read_files': [],
        'sel_read_idx': 0,
        'read_objs': list(sel_meshes),
        'sel_read_obj_idx': 0,
        'start': sc.frame_start,
        'end': sc.frame_end,
        'step': 1,
        'global_space': False,
        'reset_xform': False,
    })


class OPENXSI_OT_cache_browse(bpy.types.Operator):
    bl_idname = 'openxsi.cache_browse'
    bl_label = 'Browse Cache Path'
    bl_options = {'INTERNAL'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    filter_glob: bpy.props.StringProperty(default='*.pc2;*.mdd;*.abc', options={'HIDDEN'})
    win_ptr: bpy.props.StringProperty(options={'HIDDEN'})
    mode: bpy.props.StringProperty(default='READ', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        ptr = int(self.win_ptr) if self.win_ptr else 0
        sess = SESSIONS.get(ptr)
        if sess:
            st = sess['state']
            if self.mode == 'WRITE':
                if self.directory:
                    st['cache_path'] = self.directory.rstrip('\\/')
            else:
                if self.filepath and self.filepath not in st['read_files']:
                    st['read_files'].append(self.filepath)
            win = next((w for w in context.window_manager.windows if w.as_pointer() == ptr), None)
            if win and win.screen and win.screen.areas:
                win.screen.areas[0].tag_redraw()
        return {'FINISHED'}


CLASSES = (OPENXSI_OT_animate_ppg_modal, OPENXSI_OT_cache_browse)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_animate_ppg, (), 'WINDOW', 'POST_PIXEL')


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
