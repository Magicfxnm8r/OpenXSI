"""Authentic Softimage 2015 SP2 PPG window renderer for the Model menu operators:
- openxsi.modeling_complete   (71 routes)
- openxsi.modeling_workbench  (49 routes)
- openxsi.polygon_command     (43 routes)
- openxsi.menu_equivalent     (33 routes)
- openxsi.construction_refine (22 routes)
- openxsi.model_reference     (13 routes)
Total: 231+ Model menu routes rendered in authentic Softimage 2015 SP2 PPG chrome
instead of Blender invoke_props_dialog popups, while executing the real operators.
"""
import math
import bpy

PPG_FLAG = 'openxsi_model_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(op_id, title, state, fields, notes, scroll, edit_key, edit_buf, error, status)
HITS = {}       # win_ptr -> Painter
MODALS = set()
_ORIG_INVOKE = {}

TARGET_OPS = (
    ('OPENXSI_OT_modeling_complete', 'openxsi.modeling_complete', 'Model'),
    ('OPENXSI_OT_modeling_workbench', 'openxsi.modeling_workbench', 'Model'),
    ('OPENXSI_OT_polygon_command', 'openxsi.polygon_command', 'Polygon Mesh'),
    ('OPENXSI_OT_menu_equivalent', 'openxsi.menu_equivalent', 'Model'),
    ('OPENXSI_OT_construction_refine', 'openxsi.construction_refine', 'Construction'),
    ('OPENXSI_OT_model_reference', 'openxsi.model_reference', 'Model Reference'),
)

# Commands that run immediately with no dialog (preserve exact original behavior)
_IMMEDIATE_POLY = {
    'Add/Edit Polygon Tool', 'Knife Tool', 'Split Polygon Tool', 'Add Smooth Edge Loop Tool',
    'Delete Components', 'Weld Point Tool', 'Collapse Components', 'Disconnect Components',
    'Duplicate Polygons', 'Invert Polygons', 'Spin Edges', 'Quadrangulate', 'Triangulate',
    'Dissolve Components', 'Dissolve and Clean Adjacent Vertices', 'Add Edge Tool',
    'Apply Slice Between Two Vertices', 'Split Edges (with split control)', 'Bridge Polygons',
    'Bridge Boundary Points/Edges', 'Weld Points To Target', 'Turn Polygon Internal Edges',
}


class _RecLayout:
    """Minimal UILayout recorder that captures labels and prop() calls from an operator's draw()."""
    def __init__(self, out_fields, out_notes, rna_props, enabled=True):
        self._fields = out_fields
        self._notes = out_notes
        self._rna = rna_props
        self._enabled = enabled
        self._seen = set()

    @property
    def enabled(self):
        return self._enabled

    @enabled.setter
    def enabled(self, v):
        self._enabled = bool(v)

    def _sub(self):
        return _RecLayout(self._fields, self._notes, self._rna, self._enabled)

    def box(self): return self._sub()
    def row(self, **_kw): return self._sub()
    def column(self, **_kw): return self._sub()
    def split(self, **_kw): return self._sub()
    def separator(self, **_kw): pass
    def operator(self, *_a, **_kw): pass
    def template_list(self, *_a, **_kw): pass

    def label(self, text='', **_kw):
        t = str(text).strip()
        if t and len(self._notes) < 8:
            self._notes.append(t)

    def prop(self, _data, prop_id, text=None, **_kw):
        p = self._rna.get(prop_id)
        if p is None or prop_id in self._seen:
            return
        self._seen.add(prop_id)
        lbl = text if (text is not None and text != '') else (p.name or prop_id.replace('_', ' ').title())
        self._fields.append(_field_spec_from_rna(p, prop_id, lbl, self._enabled))

    def prop_search(self, data, prop_id, _search_data, _search_prop, text=None, **_kw):
        self.prop(data, prop_id, text=text)


def _field_spec_from_rna(p, prop_id, label, enabled=True):
    pt = p.type
    if pt == 'BOOLEAN':
        return {'kind': 'BOOL', 'key': prop_id, 'label': label, 'enabled': enabled}
    if pt == 'INT':
        mn = int(p.hard_min) if getattr(p, 'hard_min', -1e9) > -1e8 else 0
        mx = int(p.hard_max) if getattr(p, 'hard_max', 1e9) < 1e8 else max(mn + 100, 100)
        return {'kind': 'INT', 'key': prop_id, 'label': label, 'min': mn, 'max': mx, 'enabled': enabled}
    if pt == 'FLOAT':
        if getattr(p, 'is_array', False):
            return {'kind': 'VEC', 'key': prop_id, 'label': label, 'len': int(p.array_length), 'enabled': enabled}
        mn = float(p.hard_min) if getattr(p, 'hard_min', -1e9) > -1e8 else -100.0
        mx = float(p.hard_max) if getattr(p, 'hard_max', 1e9) < 1e8 else 100.0
        # Keep slider ranges practical when hard_max is huge
        if mx - mn > 500.0:
            mn, mx = max(mn, -10.0), min(mx, 10.0)
        return {'kind': 'FLOAT', 'key': prop_id, 'label': label, 'min': mn, 'max': mx, 'enabled': enabled}
    if pt == 'ENUM':
        items = [(it.identifier, it.name or it.identifier) for it in p.enum_items]
        return {'kind': 'ENUM', 'key': prop_id, 'label': label, 'items': items, 'enabled': enabled}
    return {'kind': 'STRING', 'key': prop_id, 'label': label, 'enabled': enabled}


class _OpProxy:
    def __init__(self, real_op, layout):
        object.__setattr__(self, '_real', real_op)
        object.__setattr__(self, 'layout', layout)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, '_real'), name)

    def __setattr__(self, name, val):
        setattr(object.__getattribute__(self, '_real'), name, val)


def _normalize_op_id(op_id):
    if '.' in op_id:
        return op_id
    if '_OT_' in op_id:
        mod_name, op_name = op_id.split('_OT_', 1)
        return f'{mod_name.lower()}.{op_name}'
    return op_id


def _op_rna_props(op_id):
    mod_name, op_name = _normalize_op_id(op_id).split('.', 1)
    fn = getattr(getattr(bpy.ops, mod_name), op_name)
    skip = {'rna_type', 'properties', 'has_reports', 'layout', 'options', 'macros'}
    return {
        p.identifier: p
        for p in fn.get_rna_type().properties
        if p.identifier not in skip and not p.identifier.startswith('bl_')
    }


def extract_dialog_spec(op_self, context, draw_fn=None):
    """Capture fields, current values, and notes directly from the operator's real draw() method."""
    rna_props = _op_rna_props(op_self.bl_idname)
    fields, notes = [], []
    layout = _RecLayout(fields, notes, rna_props)
    proxy = _OpProxy(op_self, layout)
    fn = draw_fn if draw_fn is not None else getattr(type(op_self), 'draw', None)
    if fn is not None:
        try:
            fn(proxy, context)
        except Exception:
            pass
    # Deduplicate & ensure every prop recorded has its value captured
    seen = set()
    uniq_fields = []
    for f in fields:
        if f['key'] not in seen:
            seen.add(f['key'])
            uniq_fields.append(f)
    if not uniq_fields:
        for pid, p in rna_props.items():
            if pid in {'command', 'action', 'filter_glob'}:
                continue
            uniq_fields.append(_field_spec_from_rna(p, pid, p.name or pid.replace('_', ' ').title(), True))
    state = {}
    for pid, p in rna_props.items():
        try:
            val = getattr(op_self, pid)
            if p.type == 'FLOAT' and getattr(p, 'is_array', False):
                state[pid] = tuple(float(x) for x in val)
            elif p.type in {'INT', 'FLOAT', 'BOOLEAN', 'STRING', 'ENUM'}:
                state[pid] = val
        except Exception:
            pass
    return uniq_fields, notes, state


def _title_for_op(op_self, prefix):
    op_id = _normalize_op_id(op_self.bl_idname)
    cmd = getattr(op_self, 'command', '') or getattr(op_self, 'action', '')
    if not cmd:
        return f'{prefix} : {op_self.bl_label}'
    try:
        if op_id == 'openxsi.modeling_complete':
            import modeling_completion as mc
            r = mc.RECIPES.get(cmd, {})
            lbl = r.get('path', cmd).rsplit('/', 1)[-1]
            return f'Model : {lbl}'
        if op_id == 'openxsi.modeling_workbench':
            import modeling_workbench as mw
            s = mw.RECIPES.get(cmd, {})
            return f"Model : {s.get('label', cmd)}"
        if op_id == 'openxsi.polygon_command':
            import polygon_tools as pt
            return f'Polygon Mesh : {pt.TOOLS[int(cmd[1:])]}'
        if op_id == 'openxsi.menu_equivalent':
            import menu_equivalents as me
            r = me.RECIPES.get(cmd, {})
            lbl = r.get('label', cmd).rsplit('/', 1)[-1]
            return f'Model : {lbl}'
        if op_id == 'openxsi.construction_refine':
            return f"Construction : {cmd.rsplit('/', 1)[-1]}"
        if op_id == 'openxsi.model_reference':
            return f"Model Reference : {cmd.replace('_', ' ').title()}"
    except Exception:
        pass
    return f'{prefix} : {cmd}'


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


def _commit_edit(sess):
    ek = sess.get('edit_key')
    if not ek:
        return
    f = next((x for x in sess['fields'] if x['key'] == ek), None)
    buf = sess.get('edit_buf', '')
    if f is not None:
        try:
            if f['kind'] == 'INT':
                v = int(round(float(buf.strip())))
                sess['state'][ek] = max(f['min'], min(f['max'], v))
            elif f['kind'] == 'FLOAT':
                v = float(buf.strip())
                if math.isfinite(v):
                    sess['state'][ek] = max(f['min'], min(f['max'], v))
            elif f['kind'] == 'VEC':
                parts = [float(s.strip()) for s in buf.replace('(', '').replace(')', '').split(',')]
                if len(parts) == f['len'] and all(math.isfinite(v) for v in parts):
                    sess['state'][ek] = tuple(parts)
            else:
                sess['state'][ek] = buf
        except (ValueError, TypeError):
            pass
    sess['edit_key'] = None
    sess['edit_buf'] = ''


def _execute_session(context, sess):
    mod_name, op_name = sess['op_id'].split('.', 1)
    op_fn = getattr(getattr(bpy.ops, mod_name), op_name)
    kwargs = {}
    for k, v in sess['state'].items():
        if v is None:
            continue
        kwargs[k] = v
    # Execute in the main 3D view window (not inside the floating PPG window)
    main_win = next((w for w in context.window_manager.windows if not (w.screen and w.screen.get(PPG_FLAG))), context.window)
    main_area = next((a for a in main_win.screen.areas if a.type == 'VIEW_3D'), main_win.screen.areas[0])
    main_reg = next((r for r in main_area.regions if r.type == 'WINDOW'), main_area.regions[0])
    with context.temp_override(window=main_win, area=main_area, region=main_reg):
        return op_fn('EXEC_DEFAULT', **kwargs)


def _draw_model_ppg():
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
    pt = ppg.Painter(context.region, scale)
    lw, lh = pt.w / pt.s, pt.h / pt.s
    pt.background(sess['title'].split(' : ', 1)[-1])

    body_top = 48.0
    footer_h = 34.0
    body_bot = lh - footer_h
    body_h = max(60.0, body_bot - body_top)
    scroll_max = max(0.0, float(sess.get('content_h', body_h)) - body_h)
    scroll = max(0.0, min(scroll_max, float(sess.get('scroll', 0.0))))
    sess['scroll'] = scroll
    sb_w = 10.0 if scroll_max > 1.0 else 0.0
    gx, gw = 6.0, lw - 12.0 - sb_w
    ix, iw = gx + 8.0, gw - 16.0
    ek, eb = sess.get('edit_key'), sess.get('edit_buf', '')

    import gpu
    prev_box = gpu.state.scissor_get() if hasattr(gpu.state, 'scissor_get') else None
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(0, int(max(0, round((lh - body_bot) * pt.s))), int(pt.w), int(max(1, round(body_h * pt.s))))
    n_pre = len(pt.hits)
    y = body_top - scroll

    try:
        # Parameters group
        fields = sess['fields']
        grp_h = max(44.0, 24.0 + len(fields) * 24.0)
        pt.group(gx, y, gw, grp_h, 'Parameters')
        fy = y + 18.0
        for f in fields:
            k, kind, en = f['key'], f['kind'], bool(f.get('enabled', True))
            lbl = f['label'][:44] if kind == 'BOOL' else f['label'][:22]
            val = sess['state'].get(k)
            if kind == 'BOOL':
                pt.checkbox_right(ix, fy + 1, iw, f'CHK:{k}', lbl, bool(val), enabled=en)
            elif kind == 'ENUM':
                items = f['items']
                shown = next((nm for ident, nm in items if ident == val), str(val))
                pt.choice(ix, fy, iw, f'EN:{k}', lbl, shown[:22], box_x=ix + 126, enabled=en)
            elif kind == 'FLOAT':
                fval = float(val) if val is not None else 0.0
                pt.slider(ix, fy + 1, iw, f'SLD:{k}', lbl, fval, f['min'], f['max'], fmt='{:.3f}', box_x=ix + 126, val_w=48, enabled=en)
            elif kind == 'INT':
                ival = float(val) if val is not None else 0.0
                pt.slider(ix, fy + 1, iw, f'INT:{k}', lbl, ival, float(f['min']), float(f['max']), fmt='{:.0f}', box_x=ix + 126, val_w=44, enabled=en)
            elif kind == 'VEC':
                txt = eb if ek == k else ', '.join(f'{float(x):.2f}' for x in (val or (0, 0, 0)))
                pt.text_field(ix, fy, iw, k, lbl, txt, box_x=ix + 126, active=(ek == k), enabled=en)
            else:
                txt = eb if ek == k else str(val or '')
                pt.text_field(ix, fy, iw, k, lbl, txt, box_x=ix + 126, active=(ek == k), enabled=en)
            fy += 24.0
        y += grp_h + 6.0

        # Operator Notes group (only if draw() had label notes)
        if sess['notes']:
            n_lines = sess['notes'][:5]
            nh = 20.0 + len(n_lines) * 14.0
            pt.group(gx, y, gw, nh, 'Notes')
            ny = y + 16.0
            for ln in n_lines:
                pt.text(ix, ny, ln[:52], size=9.2, color=ppg.COLORS['muted'])
                ny += 14.0
            y += nh + 6.0
    finally:
        if prev_box is not None:
            gpu.state.scissor_set(*prev_box)
        gpu.state.scissor_test_set(False)

    kept = pt.hits[:n_pre]
    for kind, key, x0, y0, x1, y1, meta in pt.hits[n_pre:]:
        cy0, cy1 = max(body_top, y0), min(body_bot, y1)
        if cy1 > cy0 + 1.0:
            kept.append((kind, key, x0, cy0, x1, cy1, meta))
    pt.hits = kept
    sess['content_h'] = (y + scroll) - body_top + 6.0

    if scroll_max > 1.0:
        sb_x = lw - 11.0
        pt.box(sb_x, body_top, 9, body_h, ppg.COLORS['slider_track'])
        th = max(24.0, body_h * (body_h / max(1.0, sess['content_h'])))
        ty = body_top + (scroll / scroll_max) * (body_h - th)
        pt.border_round(sb_x + 1, ty, 7, th, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])

    foot_y = lh - footer_h
    pt.box(0, foot_y, lw, footer_h, ppg.COLORS['toolbar'])
    pt.box(0, foot_y, lw, 1, ppg.COLORS['rule'])
    if sess.get('error'):
        pt.text(8, foot_y - 15, str(sess['error'])[:52], size=9.0, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        pt.text(8, foot_y - 15, str(sess['status'])[:52], size=9.0, color=(0.08, 0.28, 0.10, 1.0))
    bw3 = (lw - 20.0) / 3.0
    pt.button(6, foot_y + 6, bw3, 21, 'APPLY', 'Apply')
    pt.button(6 + bw3 + 4, foot_y + 6, bw3, 21, 'OK', 'OK')
    pt.button(6 + 2 * (bw3 + 4), foot_y + 6, bw3, 21, 'CLOSE', 'Close')
    HITS[wptr] = pt


class OPENXSI_OT_model_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.model_ppg_modal'
    bl_label = 'Model PPG Interaction'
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
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                pt = HITS.get(self.win_ptr)
                if pt:
                    t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    pk = key[4:]
                    sess['state'][pk] = int(round(val)) if key.startswith('INT:') else float(val)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.value == 'PRESS':
            sess['scroll'] = max(0.0, float(sess.get('scroll', 0.0)) + (-28.0 if event.type == 'WHEELUPMOUSE' else 28.0))
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit(sess); area.tag_redraw(); return {'RUNNING_MODAL'}
            if event.type == 'ESC':
                sess['edit_key'] = None; sess['edit_buf'] = ''; area.tag_redraw(); return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                sess['edit_buf'] = sess.get('edit_buf', '')[:-1]; area.tag_redraw(); return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                sess['edit_buf'] = sess.get('edit_buf', '') + event.unicode; area.tag_redraw(); return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            pt = HITS.get(self.win_ptr)
            hit = pt.hit_test(event.mouse_region_x, event.mouse_region_y) if pt else None
            if not hit:
                if sess.get('edit_key'):
                    _commit_edit(sess); area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'TEXT' and key == sess['edit_key']):
                _commit_edit(sess)
            sess['error'] = ''; sess['status'] = ''
            if kind == 'CHECK' and key.startswith('CHK:'):
                pk = key[4:]
                sess['state'][pk] = not bool(sess['state'].get(pk))
            elif kind == 'CHOICE' and key.startswith('EN:'):
                pk = key[3:]
                f = next((x for x in sess['fields'] if x['key'] == pk), None)
                if f and f['items']:
                    ids = [it[0] for it in f['items']]
                    cur = sess['state'].get(pk)
                    idx = ids.index(cur) if cur in ids else -1
                    sess['state'][pk] = ids[(idx + 1) % len(ids)]
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / pt.s - x0) / max(1.0, x1 - x0)))
                val = vmin + t * (vmax - vmin)
                pk = key[4:]
                sess['state'][pk] = int(round(val)) if key.startswith('INT:') else float(val)
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'TEXT':
                sess['edit_key'] = key
                cur = sess['state'].get(key)
                sess['edit_buf'] = ', '.join(f'{float(x):.2f}' for x in cur) if isinstance(cur, tuple) else str(cur or '')
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr); return {'FINISHED'}
                if key in {'APPLY', 'OK'}:
                    try:
                        res = _execute_session(context, sess)
                        if res == {'FINISHED'}:
                            sess['status'] = 'Applied'
                            if key == 'OK':
                                _close_win(self.win_ptr); return {'FINISHED'}
                        else:
                            sess['error'] = 'Cancelled / requirements not met'
                    except (ValueError, RuntimeError, TypeError) as err:
                        sess['error'] = str(err)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_model_ppg(context, op_self, prefix='Model'):
    import softimage_ppg as ppg
    fields, notes, state = extract_dialog_spec(op_self, context)
    # Keep command/action hidden from UI widgets (they stay in state for execute())
    fields = [f for f in fields if f['key'] not in {'command', 'action', 'filter_glob'}]
    title = _title_for_op(op_self, prefix)
    est_h = min(560, max(200, 128 + len(fields) * 24 + (26 + min(5, len(notes)) * 14 if notes else 0)))
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, title, 360, est_h)
    if win is None or screen is None:
        return None
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = title
    SESSIONS[wptr] = {
        'win_ptr': wptr,
        'op_id': _normalize_op_id(op_self.bl_idname),
        'title': title,
        'state': state,
        'fields': fields,
        'notes': notes,
        'scroll': 0.0,
        'content_h': est_h,
        'edit_key': None,
        'edit_buf': '',
        'error': '',
        'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.model_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def _make_invoke_wrapper(cls_name, prefix, orig_invoke):
    def _wrapped_invoke(self, context, event):
        if bpy.app.background:
            return orig_invoke(self, context, event)
        # Preserve immediate no-dialog polygon commands
        if cls_name == 'OPENXSI_OT_polygon_command':
            try:
                import polygon_tools as pt
                label = pt.TOOLS[int(self.command[1:])]
                if label in _IMMEDIATE_POLY:
                    return self.execute(context)
            except Exception:
                pass
        # Preserve immediate TEXT_MESH or CLUSTER_NEW routes
        if cls_name == 'OPENXSI_OT_modeling_complete':
            import modeling_completion as mc
            r = mc.RECIPES.get(self.command)
            if not r or not mc.available(r, context):
                return {'CANCELLED'}
            if r.get('kind') == 'TEXT_MESH':
                return orig_invoke(self, context, event)
        if cls_name == 'OPENXSI_OT_modeling_workbench':
            import modeling_workbench as mw
            s = mw.RECIPES.get(self.command)
            if not s or not mw.available(s, context):
                return {'CANCELLED'}
        if cls_name == 'OPENXSI_OT_menu_equivalent':
            import menu_equivalents as me
            r = me.RECIPES.get(self.command)
            if r is None or not me.available(r, context):
                return {'CANCELLED'}
            if r.get('kind') == 'CLUSTER_NEW':
                return orig_invoke(self, context, event)
        res = open_model_ppg(context, self, prefix=prefix)
        return res if res is not None else orig_invoke(self, context, event)
    return _wrapped_invoke


def register():
    global DRAW_HANDLE
    bpy.utils.register_class(OPENXSI_OT_model_ppg_modal)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_model_ppg, (), 'WINDOW', 'POST_PIXEL')
    for cls_name, _op_id, prefix in TARGET_OPS:
        cls = getattr(bpy.types, cls_name, None)
        if cls is not None and cls_name not in _ORIG_INVOKE:
            _ORIG_INVOKE[cls_name] = cls.invoke
            cls.invoke = _make_invoke_wrapper(cls_name, prefix, cls.invoke)


def unregister():
    global DRAW_HANDLE
    for cls_name, orig in _ORIG_INVOKE.items():
        cls = getattr(bpy.types, cls_name, None)
        if cls is not None:
            cls.invoke = orig
    _ORIG_INVOKE.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    bpy.utils.unregister_class(OPENXSI_OT_model_ppg_modal)