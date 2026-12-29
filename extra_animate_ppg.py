"""Softimage 2015 SP2 PPG window renderer for animate_expansion.py and animation451.py dialogs."""
import json
import math
import bpy

PPG_FLAG = 'openxsi_extra_animate_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # window_ptr -> dict(source, title, obj_name, route, state, fields, notes, edit_key, edit_buf, error)
HITS = {}       # window_ptr -> Painter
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


def _scene_objs(context):
    return [o.name for o in context.scene.objects]


def _scene_actions(_context):
    return [a.name for a in bpy.data.actions]


def _obj_vgroups(context):
    o = context.view_layer.objects.active
    return [g.name for g in o.vertex_groups] if (o and o.type == 'MESH') else []


def _parse_val(spec, raw, fallback):
    kind = spec[0]
    if kind == 'INT':
        try:
            val = int(round(float(str(raw).strip())))
            if len(spec) >= 5:
                val = max(spec[3], min(spec[4], val))
            return val
        except (ValueError, TypeError):
            return fallback
    if kind == 'FLOAT':
        try:
            v = float(str(raw).strip())
            return v if math.isfinite(v) else fallback
        except (ValueError, TypeError):
            return fallback
    if kind == 'VEC3':
        try:
            parts = [float(p.strip()) for p in str(raw).replace('(', '').replace(')', '').split(',')]
            if len(parts) == 3 and all(math.isfinite(v) for v in parts):
                return tuple(parts)
        except (ValueError, TypeError):
            pass
        return fallback
    return str(raw)


def _commit_edit(sess):
    key = sess.get('edit_key')
    if not key:
        return
    spec = next((f for f in sess['fields'] if f[1] == key), None)
    if spec is not None:
        sess['state'][key] = _parse_val(spec, sess.get('edit_buf', ''), sess['state'].get(key))
    sess['edit_key'] = None
    sess['edit_buf'] = ''


def _build_expand_spec(context, spec):
    import animate_expansion as ae
    o = context.view_layer.objects.active
    sc = context.scene
    a = spec['action']
    state = dict(ae.DEFAULTS)
    state['name'] = spec['path'].rsplit('/', 1)[-1].replace('...', '').replace(' - ', ' ')[:63]
    state['start'] = sc.frame_start
    state['end'] = sc.frame_end
    if a == 'PROXY_REMOVE':
        state['name'] = next(iter(ae.load(o, ae.PROXIES, {})), state['name'])
    elif a == 'POSE_APPLY':
        state['name'] = next(iter(ae.load(o, ae.POSES, {})), state['name'])
    elif a == 'LIMIT_MIN':
        state['angle'] = -math.pi / 2.0
    elif a == 'LIMIT_MAX':
        state['angle'] = math.pi / 2.0
    elif a == 'SET_EDIT':
        sets = ae.load(o, ae.SETS, [])
        proxies = ae.load(o, ae.PROXIES, {})
        if sets and sets[0] in o:
            state['name'] = sets[0]
            state['parameter'] = next(iter(o[state['name']]), 'Value')
            state['value'] = float(o[state['name']].get(state['parameter'], 0.0))
        elif proxies:
            state['name'] = next(iter(proxies))
            ref = proxies[state['name']]
            target = o.get(ref['ref'])
            if target:
                state['value'] = ae.read(target, (ref['path'], ref['index']))
    if a in {'EXPR_NEW', 'EXPR_EDIT', 'PROXY_NEW', 'TRAJECTORY'} and not state['source']:
        others = [x.name for x in sc.objects if x != o]
        state['source'] = others[0] if others else (o.name if o else '')
    if a in {'WEIGHT_EDIT', 'SHAPE_MASK'} and o and o.type == 'MESH' and o.vertex_groups:
        state['group'] = o.vertex_groups[0].name

    fields = []
    notes = []
    if a in {'SET_NEW', 'PROXY_NEW', 'PROXY_REMOVE', 'STORE', 'TEMPLATE', 'CHAIN_CURVE',
             'POSE_STORE', 'POSE_APPLY', 'SYMMETRY', 'CONTROL_SPLINES', 'BOUND_BOX',
             'BOUND_SPHERE', 'PATH_CONVERT', 'PLOT'}:
        fields.append(('TEXT', 'name', 'Name'))
    if a == 'SET_NEW':
        fields.append(('TEXT', 'parameter', 'Parameter'))
        fields.append(('FLOAT', 'value', 'Initial Value'))
    if a in {'EXPR_NEW', 'EXPR_EDIT', 'PROXY_NEW'}:
        fields.append(('CHOICE', 'source', 'Source Object', _scene_objs))
        fields.append(('TEXT', 'source_path', 'Source Parameter'))
        if a != 'PROXY_NEW':
            fields.append(('TEXT', 'destination', 'Destination Param'))
            fields.append(('FLOAT', 'factor', 'Scale'))
            fields.append(('FLOAT', 'offset', 'Offset'))
    if a in {'RANDOM', 'BRACKET', 'TEMPLATE'} or (a in {'STORE', 'PLOT'} and spec.get('scope') == 'MARKED'):
        fields.append(('TEXT', 'paths', 'Marked Paths'))
    if a in {'STORE', 'PLOT'} and spec.get('scope') == 'KEYABLE':
        fields.append(('TEXT', 'keyable', 'Keyable Paths'))
    if a == 'RANDOM':
        fields.append(('INT', 'seed', 'Random Seed', -999999, 999999))
        if not spec.get('relative'):
            fields.append(('FLOAT', 'low', 'Absolute Minimum'))
            fields.append(('FLOAT', 'high', 'Absolute Maximum'))
    if a in {'BRACKET', 'PATH_CONVERT', 'PLOT'}:
        fields.append(('INT', 'start', 'Start Frame', -100000, 100000))
        fields.append(('INT', 'end', 'End Frame', -100000, 100000))
        fields.append(('INT', 'step', 'Step Value', 1, 1000))
    if a == 'TRAJECTORY':
        fields.append(('CHOICE', 'source', 'Target Curve', lambda ctx: [x.name for x in ctx.scene.objects if x.type == 'CURVE']))
    if a == 'PATH_RETIME':
        fields.append(('INT', 'start', 'Start / Pivot', -100000, 100000))
        fields.append(('FLOAT', 'time_scale', 'Time Scale'))
        fields.append(('FLOAT', 'time_offset', 'Time Offset'))
    if a == 'CHAIN_CURVE':
        fields.append(('INT', 'count', 'Bones', 2, 64))
    if a in {'LIMIT_MIN', 'LIMIT_MAX'}:
        fields.append(('CHOICE', 'axis', 'Axis', lambda _ctx: ['X', 'Y', 'Z']))
        fields.append(('FLOAT', 'angle', 'Angle (rad)'))
    if a == 'WEIGHT_SMOOTH':
        fields.append(('INT', 'iterations', 'Iterations', 1, 20))
        fields.append(('FLOAT', 'strength', 'Strength'))
    if a in {'WEIGHT_EDIT', 'SHAPE_MASK'}:
        fields.append(('CHOICE', 'group', 'Vertex Group', _obj_vgroups))
    if a == 'WEIGHT_EDIT':
        fields.append(('FLOAT', 'weight', 'Weight'))
    if a == 'SET_EDIT':
        fields.append(('TEXT', 'name', 'Set or Proxy Name'))
        fields.append(('TEXT', 'parameter', 'Parameter Name'))
        fields.append(('FLOAT', 'value', 'New Value'))
        notes.append('Proxy edits update the real source parameter on OK.')
        try:
            for nm in ae.load(o, ae.SETS, [])[:3]:
                if nm in o:
                    for k, v in list(o[nm].items())[:2]:
                        notes.append(f'{nm} / {k} = {v}')
            for nm, ref in list(ae.load(o, ae.PROXIES, {}).items())[:3]:
                notes.append(f'Proxy: {nm} -> {ref["path"]}')
        except (ValueError, TypeError, KeyError):
            notes.append('Stored parameter reference needs repair.')
    if a in {'BRACKET', 'CHAIN_REPORT', 'TEMPLATE'}:
        notes.append('Results are retained on scene after confirmation.')
    if a in {'PATH_KEY', 'PATH_LOCKED', 'PATH_RETIME'}:
        notes.append('Requires one fixed-position Follow Path constraint.')
    return state, fields, notes


def _build_451_spec(context, path):
    sc = context.scene
    o = context.view_layer.objects.active
    label = path.split('/')[-1]
    state = {
        'path': path,
        'name': 'Animation',
        'amount': 0.25,
        'height': 2.0,
        'radius': 0.001,
        'offset': (0.0, 0.0, 0.0),
        'seed': 1,
        'start': sc.frame_start,
        'end': sc.frame_end,
        'step': 1,
        'channels': 'location[0]',
        'action_name': bpy.data.actions[0].name if bpy.data.actions else '',
        'target_name': next((x.name for x in sc.objects if x != o), ''),
        'rig_name': next((x.name for x in sc.objects if x.type == 'ARMATURE'), ''),
        'bone': '',
        'group': (o.vertex_groups[0].name if (o and o.type == 'MESH' and o.vertex_groups) else ''),
        'bias': 0.0,
        'axis': 'X',
        'time_scale': 1.0,
        'reference_mode': 'LOCAL',
        'edit_shapes': False,
        'show_only': False,
        'property_type': 'FLOAT',
        'integer': 0,
        'boolean': False,
        'text': '',
        'keywords': '',
        'attribute_name': 'ice_id',
        'filepath': '',
    }
    fields = []
    notes = []
    if path.startswith('Model/') or label in {'Biped Guide', 'Biped Dog Leg Guide', 'Quadruped Guide'}:
        fields.append(('FLOAT', 'height', 'Character Height'))
    elif '/Actions/Store/' in path:
        fields += [
            ('TEXT', 'name', 'Action Name'),
            ('TEXT', 'channels', 'Numeric Channels'),
            ('INT', 'start', 'Start Frame', -10000, 10000),
            ('INT', 'end', 'End Frame', -10000, 10000),
            ('INT', 'step', 'Frame Step', 1, 1000),
        ]
        notes.append('Captures evaluated numeric samples across range.')
    elif label in {'Paste Action...', 'Reconnect Animation Mixer'}:
        fields += [
            ('CHOICE', 'action_name', 'Source Action', _scene_actions),
            ('INT', 'start', 'Start Frame', -10000, 10000),
            ('FLOAT', 'time_scale', 'Clip Time Scale'),
        ]
    elif label == 'Custom Property Wizard':
        fields += [
            ('TEXT', 'name', 'Property Name'),
            ('CHOICE', 'property_type', 'Property Type', lambda _c: ['FLOAT', 'INT', 'BOOL', 'TEXT']),
            ('FLOAT', 'amount', 'Float Value'),
            ('INT', 'integer', 'Integer Value', -1000000, 1000000),
            ('BOOL', 'boolean', 'Boolean Value'),
            ('TEXT', 'text', 'Text / Description'),
        ]
    elif label == 'New DisplayInfo from Marked Parameters':
        fields.append(('TEXT', 'channels', 'Numeric Channels'))
    elif path.startswith('Display/'):
        if label == 'Unselected Tag Points':
            fields.append(('CHOICE', 'group', 'Vertex Group', _obj_vgroups))
        else:
            key = 'keywords' if label == 'User Keywords' else 'attribute_name'
            lbl = 'Object Keywords' if label == 'User Keywords' else 'Point Attribute'
            fields.append(('TEXT', key, lbl))
    elif '/Create/Character/' in path:
        if label in {'Center of Gravity', 'Left Foot', 'Right Foot'}:
            fields.append(('TEXT', 'bone', 'Bone Name'))
        elif label == 'Biped - Define Step Marks':
            fields += [
                ('INT', 'start', 'Start Frame', -10000, 10000),
                ('INT', 'end', 'End Frame', -10000, 10000),
                ('INT', 'step', 'Frame Step', 1, 1000),
            ]
        elif label == 'Biped - Deform Motion':
            fields.append(('VEC3', 'offset', 'Offset (X,Y,Z)'))
    elif '/Deform/Shape/' in path:
        if label == 'Preferences...':
            fields += [
                ('CHOICE', 'reference_mode', 'Reference Mode', lambda _c: ['LOCAL', 'OBJECT', 'ABSOLUTE']),
                ('BOOL', 'edit_shapes', 'Edit Shapes'),
                ('BOOL', 'show_only', 'Show Only Active Shape'),
            ]
        elif label == 'Convert Shape Reference Mode...':
            fields.append(('CHOICE', 'reference_mode', 'Reference Mode', lambda _c: ['LOCAL', 'OBJECT', 'ABSOLUTE']))
        else:
            fields.append(('TEXT', 'name', 'Shape Name'))
            if label.startswith('Link '):
                fields.append(('CHOICE', 'target_name', 'Target / Driver', _scene_objs))
                fields.append(('TEXT', 'channels' if label == 'Link Deform with...' else 'bone',
                               'Channels' if label == 'Link Deform with...' else 'Bone'))
                fields.append(('FLOAT', 'amount', 'Scale'))
                fields.append(('FLOAT', 'bias', 'Source Offset'))
                if 'Orientation' in label:
                    fields.append(('CHOICE', 'axis', 'Rotation Axis', lambda _c: ['X', 'Y', 'Z']))
    elif '/Envelope/' in path:
        if label in {'Exclusive', 'Inclusive', 'Limit'}:
            fields.append(('CHOICE', 'target_name', 'Volume Object', _scene_objs))
            fields.append(('TEXT', 'group', 'Deformer Group(s)'))
        elif label in {'Reassign Locally', 'Remove Deformers'}:
            fields.append(('TEXT', 'group', 'Deformer Group(s)'))
        elif label == 'Create Symmetry Mapping Template':
            fields.append(('FLOAT', 'radius', 'Symmetry Tolerance'))
        elif label in {'Reset Actor', 'Set Reference Poses'}:
            fields.append(('CHOICE', 'rig_name', 'Armature', lambda ctx: [x.name for x in ctx.scene.objects if x.type == 'ARMATURE']))
    elif '/Deform/' in path:
        if label in {'by Surface', 'by Spine', 'Footprints (ice)'}:
            fields.append(('CHOICE', 'target_name', 'Target Object', _scene_objs))
        fields.append(('FLOAT', 'amount', 'Strength / Scale'))
        if label == 'Footprints (ice)':
            fields.append(('FLOAT', 'radius', 'Radius'))
        if label == 'Shape Jitter':
            fields.append(('INT', 'seed', 'Seed', 0, 999999))
        if label == 'Fold':
            fields.append(('VEC3', 'offset', 'Fold Pivot (X,Y,Z)'))
    return state, fields, notes


def _execute_session(context, sess):
    if sess['source'] == 'EXPAND':
        import animate_expansion as ae
        res = ae.execute(context, sess['route'], sess['state'])
        if isinstance(res, (str, int, float, list, dict)):
            context.scene[ae.REPORT] = json.dumps(res, allow_nan=False)
        return True
    else:
        import animation451 as a451
        class _Proxy:
            pass
        op = _Proxy()
        for k, v in sess['state'].items():
            setattr(op, k, v)
        a451.dispatch(context, op)
        return True


def _format_val(spec, val):
    if spec[0] == 'VEC3' and isinstance(val, (tuple, list)):
        return ', '.join(f'{float(x):.2f}' for x in val)
    if spec[0] == 'FLOAT':
        try:
            return f'{float(val):.4g}'
        except (ValueError, TypeError):
            return str(val)
    return str(val)


def _draw_extra_ppg():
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
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    fields = sess['fields']
    notes = sess['notes']

    p.background(sess['heading'])
    y = 48
    body_h = 20 + max(1, len(fields)) * 23 + (len(notes) * 16 + 4 if notes else 0)
    p.group(gx, y, gw, body_h, 'Parameters')
    fy = y + 18
    if not fields:
        p.text(ix, fy + 2, 'Click OK to run on the active selection.', size=10.0, color=ppg.COLORS['muted'])
        fy += 23
    ptype = st.get('property_type', 'FLOAT')
    is_wizard = (sess['source'] == 'A451' and sess.get('heading') == 'Custom Property Wizard')
    for spec in fields:
        kind, key, label = spec[0], spec[1], spec[2]
        en = True
        if is_wizard and key in {'amount', 'integer', 'boolean', 'text'}:
            en = (key == {'FLOAT': 'amount', 'INT': 'integer', 'BOOL': 'boolean', 'TEXT': 'text'}.get(ptype))
        if kind == 'BOOL':
            p.checkbox_right(ix, fy, iw, f'BOOL:{key}', label, bool(st.get(key)), enabled=en)
        elif kind == 'CHOICE':
            val = str(st.get(key, '') or '(none)')
            p.choice(ix, fy, iw, f'CH:{key}', label, val[:28], box_x=ix + 128, enabled=en)
        else:
            shown = eb if ek == key else _format_val(spec, st.get(key, ''))
            p.text_field(ix, fy, iw, key, label, shown, box_x=ix + 128, active=(ek == key), enabled=en)
        fy += 23
    for note in notes:
        p.text(ix, fy + 2, note[:62], size=9.2, color=ppg.COLORS['muted'])
        fy += 16

    y += body_h + 8
    bw = (gw - 8) * 0.5
    p.button(gx, y, bw, 21, 'OK', 'OK')
    p.button(gx + bw + 8, y, bw, 21, 'CANCEL', 'Cancel')
    if sess.get('error'):
        p.text(10, (p.h / p.s) - 18, str(sess['error'])[:62], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    HITS[wptr] = p


class OPENXSI_OT_extra_animate_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.extra_animate_ppg_modal'
    bl_label = 'Extra Animate PPG Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, _event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in MODALS:
            return {'CANCELLED'}
        MODALS.add(self.win_ptr)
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
            kind, key, *_ = hit
            if sess.get('edit_key') and not (kind == 'TEXT' and key == sess['edit_key']):
                _commit_edit(sess)
            sess['error'] = ''
            st = sess['state']
            if kind == 'TEXT':
                spec = next((f for f in sess['fields'] if f[1] == key), None)
                sess['edit_key'] = key
                sess['edit_buf'] = _format_val(spec, st.get(key, '')) if spec else str(st.get(key, ''))
            elif kind == 'CHECK' and key.startswith('BOOL:'):
                bk = key[5:]
                st[bk] = not bool(st.get(bk))
            elif kind == 'CHOICE' and key.startswith('CH:'):
                ck = key[3:]
                spec = next((f for f in sess['fields'] if f[1] == ck and f[0] == 'CHOICE'), None)
                if spec:
                    opts = list(spec[3](context))
                    if opts:
                        cur = st.get(ck, '')
                        st[ck] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
            elif kind == 'BTN':
                if key == 'CANCEL':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'OK':
                    try:
                        _execute_session(context, sess)
                        _close_win(self.win_ptr)
                        return {'FINISHED'}
                    except (ValueError, RuntimeError, TypeError, KeyError, OSError, AttributeError) as err:
                        sess['error'] = str(err)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def _open(context, source, route, heading, state, fields, notes):
    import softimage_ppg as ppg
    obj = context.view_layer.objects.active
    full_title = f'Scene_Root : {obj.name if obj else "Scene"} : {heading}'
    body_h = 20 + max(1, len(fields)) * 23 + (len(notes) * 16 + 4 if notes else 0)
    height = max(168, 48 + body_h + 8 + 21 + 26)
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 396, height)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'source': source,
        'route': route,
        'heading': heading,
        'obj_name': obj.name if obj else '',
        'state': state,
        'fields': fields,
        'notes': notes,
        'edit_key': None,
        'edit_buf': '',
        'error': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.extra_animate_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def open_expand(context, command):
    import animate_expansion as ae
    spec = ae.ROUTES.get(command)
    if not spec:
        return {'CANCELLED'}
    heading = spec['path'].rsplit('/', 1)[-1].replace('...', '')
    state, fields, notes = _build_expand_spec(context, spec)
    return _open(context, 'EXPAND', spec, heading, state, fields, notes)


def open_451(context, path):
    heading = path.rsplit('/', 1)[-1].replace('...', '')
    state, fields, notes = _build_451_spec(context, path)
    return _open(context, 'A451', path, heading, state, fields, notes)


CLASSES = (OPENXSI_OT_extra_animate_ppg_modal,)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_extra_ppg, (), 'WINDOW', 'POST_PIXEL')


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
