"""Universal Softimage 2015 PPG dialog for Blender operators.

Replaces Blender-styled invoke_props_dialog / invoke_popup windows with an
authentic floating Softimage PPG that introspects an operator's RNA properties
(Bool, Int, Float, String, Enum, FloatVector) and executes the real operator
with full Undo support on OK / Apply.
Zero idle overhead when no dialog window is open.
"""
import bpy
import softimage_ppg as ppg

STATES = {}       # win_ptr -> dict
DRAW_HANDLE = None
_FLAG = 'openxsi_generic_op_ppg'


def _introspect_props(op):
    """Extract editable RNA properties from a Blender Operator instance."""
    items = []
    props_obj = getattr(op, 'properties', op)
    rna = props_obj.bl_rna
    for prop in rna.properties:
        ident = prop.identifier
        if ident == 'rna_type' or ident.startswith('bl_') or getattr(prop, 'is_hidden', False) or prop.is_readonly:
            continue
        ptype = prop.type
        if ptype not in {'BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'}:
            continue
        label = prop.name or ident.replace('_', ' ').title()
        val = getattr(props_obj, ident)
        spec = {
            'id': ident,
            'label': label,
            'type': ptype,
            'value': val,
        }
        if ptype in {'INT', 'FLOAT'}:
            is_arr = getattr(prop, 'is_array', False)
            if is_arr:
                spec['is_array'] = True
                spec['size'] = int(getattr(prop, 'array_length', len(val)))
                spec['value'] = [float(v) for v in val]
                spec['is_color'] = (getattr(prop, 'subtype', '') in {'COLOR', 'COLOR_GAMMA'} and spec['size'] >= 3)
            else:
                spec['value'] = int(val) if ptype == 'INT' else float(val)
            lo = getattr(prop, 'soft_min', getattr(prop, 'hard_min', 0))
            hi = getattr(prop, 'soft_max', getattr(prop, 'hard_max', 100))
            if hi <= lo:
                hi = lo + 10
            # Keep sensible slider bounds for unbounded properties
            if ptype == 'INT':
                lo = max(-10000, int(lo))
                hi = min(10000, int(hi))
            else:
                lo = max(-1000.0, float(lo))
                hi = min(1000.0, float(hi))
            spec['min'] = lo
            spec['max'] = hi
        elif ptype == 'ENUM':
            spec['items'] = [(it.identifier, it.name) for it in prop.enum_items]
            spec['value'] = str(val)
        elif ptype == 'STRING':
            spec['value'] = str(val or '')
        elif ptype == 'BOOLEAN':
            spec['value'] = bool(val)
        items.append(spec)
    return items


def _op_idname_to_callable(bl_idname):
    if '_OT_' in bl_idname:
        mod, _, name = bl_idname.partition('_OT_')
        mod = mod.lower()
    elif '.' in bl_idname:
        mod, _, name = bl_idname.partition('.')
    else:
        return None
    ns = getattr(bpy.ops, mod, None)
    return getattr(ns, name, None) if ns else None


def _draw_generic_ppg():
    if not STATES:
        return
    ctx = bpy.context
    win = ctx.window
    if not win:
        return
    st = STATES.get(win.as_pointer())
    if not st or not ctx.region or ctx.region.type != 'WINDOW':
        return
    p = ppg.Painter(ctx.region, ctx.preferences.system.ui_scale or 1.0)
    st['painter'] = p
    lw, lh = p.background(st['title'])
    scroll = st.get('scroll', 0.0)
    y = 54 - scroll
    gx, gw = 10, max(200, lw - 20)
    props = st['props']

    # Calculate group box height
    body_h = 26
    for sp in props:
        if sp.get('is_color'):
            body_h += 44
        elif sp.get('is_array'):
            body_h += 22 * min(3, sp.get('size', 3))
        else:
            body_h += 24
    p.group(gx, y, gw, max(54, body_h), st['section'])
    ry = y + 20
    ix, iw = gx + 10, gw - 20
    bx = ix + min(145, max(95, int(iw * 0.40)))

    for sp in props:
        pid = sp['id']
        lbl = sp['label']
        pt = sp['type']
        if pt == 'BOOLEAN':
            p.checkbox_right(ix, ry, iw, pid, lbl, bool(sp['value']))
            ry += 22
        elif pt == 'ENUM':
            cur = sp['value']
            disp = next((n for i, n in sp['items'] if i == cur), cur)
            p.choice(ix, ry, iw, pid, lbl, disp, box_x=bx)
            ry += 24
        elif pt == 'STRING':
            is_ed = (st.get('edit_key') == pid)
            txt = st['edit_buf'] if is_ed else sp['value']
            p.text_field(ix, ry, iw, pid, lbl, txt, box_x=bx, active=is_ed)
            ry += 24
        elif pt in {'INT', 'FLOAT'} and sp.get('is_color'):
            p.rgb_color(ix, ry, iw, lbl, sp['value'][:3], key_prefix='COL_' + pid)
            ry += 44
        elif pt in {'INT', 'FLOAT'} and sp.get('is_array'):
            axes = ('X', 'Y', 'Z', 'W')
            for ci in range(min(3, sp.get('size', 3))):
                ck = f'{pid}__{ci}'
                is_ed = (st.get('edit_key') == ck)
                p.slider(
                    ix, ry, iw, ck, f'{lbl} {axes[ci]}', float(sp['value'][ci]),
                    sp['min'], sp['max'], fmt='{:.3f}', box_x=bx,
                    editing=is_ed, edit_text=st.get('edit_buf', ''),
                )
                ry += 21
        elif pt in {'INT', 'FLOAT'}:
            is_ed = (st.get('edit_key') == pid)
            fmt = '{:.0f}' if pt == 'INT' else '{:.3f}'
            p.slider(
                ix, ry, iw, pid, lbl, float(sp['value']),
                sp['min'], sp['max'], fmt=fmt, box_x=bx,
                editing=is_ed, edit_text=st.get('edit_buf', ''),
            )
            ry += 23

    if not props:
        p.text(ix, ry + 2, st.get('subtitle') or 'Confirm to run this command.', size=10.5)
        ry += 24

    # Footer bar with Softimage OK / Apply / Cancel buttons
    fy = max(y + max(54, body_h) + 10, lh - 34)
    p.box(0, fy - 6, lw, lh - (fy - 6), ppg.COLORS['bg'])
    p.box(0, fy - 6, lw, 1, ppg.COLORS['rule'])
    bw = 74
    rx = lw - 10 - bw
    p.button(rx, fy, bw, 22, '__CANCEL__', 'Cancel')
    rx -= bw + 8
    p.button(rx, fy, bw, 22, '__APPLY__', 'Apply')
    rx -= bw + 8
    p.button(rx, fy, bw, 22, '__OK__', st.get('confirm_text') or 'OK')
    st['max_scroll'] = max(0.0, (y + scroll + body_h + 64) - lh)


def _execute_state(context, st):
    fn = _op_idname_to_callable(st['bl_idname'])
    if fn is None:
        return False
    kwargs = {}
    for sp in st['props']:
        if sp.get('is_array'):
            kwargs[sp['id']] = tuple(sp['value'])
        else:
            kwargs[sp['id']] = sp['value']
    # Execute in the originating main window/3D viewport so operator context is valid
    src_win = next((w for w in context.window_manager.windows if w.as_pointer() == st.get('origin_win')), None)
    if src_win is None:
        src_win = next((w for w in context.window_manager.windows if w.as_pointer() != st.get('win_ptr')), context.window)
    src_area = next((a for a in src_win.screen.areas if a.as_pointer() == st.get('origin_area')), None) if src_win else None
    if src_area is None and src_win:
        src_area = next((a for a in src_win.screen.areas if a.type == 'VIEW_3D'), src_win.screen.areas[0] if src_win.screen.areas else None)
    src_reg = next((r for r in src_area.regions if r.type == 'WINDOW'), None) if src_area else None
    ov = {}
    if src_win:
        ov['window'] = src_win
        ov['screen'] = src_win.screen
    if src_area:
        ov['area'] = src_area
    if src_reg:
        ov['region'] = src_reg
    try:
        with context.temp_override(**ov):
            fn('EXEC_DEFAULT', True, **kwargs)
        return True
    except Exception as err:
        try:
            __import__('footer_controls').notice(context, f'{st["title"]}: {err}')
        except Exception:
            pass
        return False


class OPENXSI_OT_generic_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.generic_ppg_modal'
    bl_label = 'Softimage Operator PPG'
    bl_options = {'INTERNAL'}
    win_ptr: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        self._ptr = int(self.win_ptr) if self.win_ptr.isdigit() else 0
        self._drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _find_prop(self, st, key):
        for sp in st['props']:
            if sp['id'] == key:
                return sp, None
            if sp.get('is_array') and key.startswith(sp['id'] + '__'):
                try:
                    return sp, int(key.rsplit('__', 1)[1])
                except ValueError:
                    pass
            if sp.get('is_color') and key.startswith('COL_' + sp['id'] + '_'):
                ch = key[-1]
                if ch in ('R', 'G', 'B'):
                    return sp, {'R': 0, 'G': 1, 'B': 2}[ch]
        return None, None

    def _commit_text(self, st):
        ek = st.get('edit_key')
        if not ek:
            return
        sp, idx = self._find_prop(st, ek)
        buf = st.get('edit_buf', '')
        if sp is not None:
            if sp['type'] == 'STRING':
                sp['value'] = buf
            else:
                try:
                    fv = float(buf)
                    if idx is not None:
                        sp['value'][idx] = fv
                    else:
                        sp['value'] = int(round(fv)) if sp['type'] == 'INT' else fv
                except ValueError:
                    pass
        st['edit_key'] = None
        st['edit_buf'] = ''

    def _close_win(self, context, win):
        STATES.pop(self._ptr, None)
        ppg.clear_pointer_state(self._ptr)
        if win is not None:
            try:
                with context.temp_override(window=win):
                    bpy.ops.wm.window_close()
            except Exception:
                pass

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self._ptr), None)
        st = STATES.get(self._ptr)
        if win is None or st is None:
            STATES.pop(self._ptr, None)
            ppg.clear_pointer_state(self._ptr)
            return {'FINISHED'}
        area = win.screen.areas[0] if win.screen.areas else None
        painter = st.get('painter')
        same_win = (context.window == win)
        ppg.update_pointer_state(self._ptr, area, painter, event, same_window=same_win)
        if not same_win:
            return {'PASS_THROUGH'}

        # Keyboard text/numeric editing
        if st.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                self._commit_text(st)
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'ESC':
                st['edit_key'] = None; st['edit_buf'] = ''
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                st['edit_buf'] = st['edit_buf'][:-1]
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                st['edit_buf'] += event.unicode
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS':
            self._close_win(context, win)
            return {'FINISHED'}
        if event.type in {'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS':
            _execute_state(context, st)
            self._close_win(context, win)
            return {'FINISHED'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and st.get('max_scroll', 0) > 0:
            delta = -24.0 if event.type == 'WHEELUPMOUSE' else 24.0
            st['scroll'] = max(0.0, min(st['max_scroll'], st.get('scroll', 0.0) + delta))
            if area: area.tag_redraw()
            return {'RUNNING_MODAL'}

        if self._drag and event.type == 'MOUSEMOVE' and painter:
            key, x0, x1, vmin, vmax = self._drag
            lx = (event.mouse_x - painter.region.x) / painter.s
            t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
            val = vmin + t * (vmax - vmin)
            sp, idx = self._find_prop(st, key)
            if sp is not None:
                if idx is not None and key.startswith('COL_'):
                    kp = key.rsplit('_', 1)[0]
                    sp['value'][:3] = list(ppg.apply_color_channel(sp['value'][:3], kp, idx, val))
                elif idx is not None:
                    sp['value'][idx] = val
                else:
                    sp['value'] = int(round(val)) if sp['type'] == 'INT' else val
                if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        if self._drag and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._drag = None
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and painter:
            mx = event.mouse_x - painter.region.x
            my = event.mouse_y - painter.region.y
            hit = painter.hit_test(mx, my)
            if hit is None:
                self._commit_text(st)
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            kind, key, x0, y0, x1, y1, extra = hit
            if kind == 'BTN':
                if key == '__CANCEL__':
                    self._close_win(context, win)
                    return {'FINISHED'}
                if key == '__APPLY__':
                    self._commit_text(st)
                    _execute_state(context, st)
                    return {'RUNNING_MODAL'}
                if key == '__OK__':
                    self._commit_text(st)
                    _execute_state(context, st)
                    self._close_win(context, win)
                    return {'FINISHED'}
            elif kind == 'CHECK':
                sp, _ = self._find_prop(st, key)
                if sp is not None:
                    sp['value'] = not bool(sp['value'])
            elif kind == 'CHOICE':
                sp, _ = self._find_prop(st, key)
                if sp is not None and sp.get('items'):
                    ids = [i for i, _ in sp['items']]
                    idx = (ids.index(sp['value']) + 1) % len(ids) if sp['value'] in ids else 0
                    sp['value'] = ids[idx]
            elif kind == 'TEXT':
                self._commit_text(st)
                sp, _ = self._find_prop(st, key)
                if sp is not None:
                    st['edit_key'] = key
                    st['edit_buf'] = str(sp['value'])
            elif kind == 'SLIDER_VAL':
                self._commit_text(st)
                sp, idx = self._find_prop(st, key)
                if sp is not None:
                    cur = sp['value'][idx] if idx is not None else sp['value']
                    st['edit_key'] = key
                    st['edit_buf'] = f'{cur:.3g}' if isinstance(cur, float) else str(cur)
            elif kind == 'SLIDER':
                self._commit_text(st)
                vmin, vmax = extra
                lx = mx / painter.s
                t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                val = vmin + t * (vmax - vmin)
                sp, idx = self._find_prop(st, key)
                if sp is not None:
                    if idx is not None and key.startswith('COL_'):
                        kp = key.rsplit('_', 1)[0]
                        sp['value'][:3] = list(ppg.apply_color_channel(sp['value'][:3], kp, idx, val))
                    elif idx is not None:
                        sp['value'][idx] = val
                    else:
                        sp['value'] = int(round(val)) if sp['type'] == 'INT' else val
                self._drag = (key, x0, x1, vmin, vmax)
            if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_operator_ppg(context, op, title=None, width=420, confirm_text='OK', subtitle=''):
    """Open an authentic floating Softimage PPG for any Blender Operator."""
    if bpy.app.background:
        return context.window_manager.invoke_props_dialog(op, width=width)
    props = _introspect_props(op)
    ttl = title or getattr(op, 'bl_label', '') or 'Properties'
    est_h = 118 + sum(44 if sp.get('is_color') else (66 if sp.get('is_array') else 24) for sp in props)
    height = max(175, min(620, est_h))
    origin_win = context.window.as_pointer() if context.window else 0
    origin_area = context.area.as_pointer() if context.area else 0
    win, _ = ppg.open_ppg_window(context, _FLAG, ttl, width, height)
    if win is None:
        return context.window_manager.invoke_props_dialog(op, width=width)
    ptr = win.as_pointer()
    is_new = ptr not in STATES
    STATES[ptr] = {
        'title': ttl,
        'section': ttl,
        'bl_idname': op.bl_idname,
        'props': props,
        'confirm_text': confirm_text,
        'subtitle': subtitle,
        'origin_win': origin_win,
        'origin_area': origin_area,
        'win_ptr': ptr,
        'scroll': 0.0,
        'max_scroll': 0.0,
        'edit_key': None,
        'edit_buf': '',
        'painter': None,
    }
    if win.screen.areas:
        win.screen.areas[0].tag_redraw()
    if is_new:
        reg = next((r for r in win.screen.areas[0].regions if r.type == 'WINDOW'), None) if win.screen.areas else None
        with context.temp_override(window=win, area=win.screen.areas[0], region=reg):
            bpy.ops.openxsi.generic_ppg_modal('INVOKE_DEFAULT', win_ptr=str(ptr))
    return {'FINISHED'}


def register():
    global DRAW_HANDLE
    if not hasattr(bpy.types, OPENXSI_OT_generic_ppg_modal.__name__):
        bpy.utils.register_class(OPENXSI_OT_generic_ppg_modal)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_generic_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    STATES.clear()
    try:
        bpy.utils.unregister_class(OPENXSI_OT_generic_ppg_modal)
    except Exception:
        pass
