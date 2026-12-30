"""Authentic Softimage 2015 SP2 Geometry Approximation PPG & +/- Interactive Subdivision.

Matches Softimage's Geometry Approximation property editor:
- 2-row Softimage tabs: Hardware Display | Surface | Surface Trim / Polygon Mesh | Displacement | Hair
- Polygon Mesh (default): Discontinuity (Automatic, Angle), Subdivision (OGL Level, Render Level, Rule),
  OGL Triangulation Update, Angle-based normals
- Live syncs Blender SUBSURF modifier levels / render_levels / subdivision_type & mesh smooth angle
- '+' (NUMPAD_PLUS / = / Shift+=) and '-' (NUMPAD_MINUS / -) adjust Subdivision OGL Level in real time
"""
import json
import math
import bpy

PPG_FLAG = 'openxsi_geom_approx_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}
HITS = {}
MODALS = set()
KEYMAPS = []

SUBDIV_MOD_NAME = 'Geometry Approximation'

DEFAULTS = {
    # Polygon Mesh
    'discont_auto': True,
    'discont_angle': 60.0,
    'ogl_level': 0,
    'render_level': 0,
    'subdiv_rule': 'Catmull-Clark',
    'ogl_triangulation': 'Skip during interaction & playback',
    'angle_based_normals': False,
    # Displacement
    'disp_method': 'Fine',
    'disp_length': 1.0,
    'disp_sharpness': 0.0,
    'disp_max': 1.0,
    'disp_view_dep': True,
    # Hardware Display
    'hw_subdiv': 0,
    'hw_view_approx': 'Parametric',
    # Surface / Surface Trim / Hair
    'surf_u_step': 4,
    'surf_v_step': 4,
    'surf_render_u': 4,
    'surf_render_v': 4,
    'trim_step': 4,
    'hair_ogl_pct': 100.0,
    'hair_render_steps': 1,
}

DD_OPTIONS = {
    'subdiv_rule': ('Catmull-Clark', 'Simple', 'XSI-Doo-Sabin'),
    'ogl_triangulation': ('Skip during interaction & playback', 'Always', 'Never'),
    'disp_method': ('Fine', 'Coarse'),
    'hw_view_approx': ('Parametric', 'Distance', 'Angle', 'Spatial'),
}


def _find_subsurf(obj):
    if obj is None or obj.type != 'MESH':
        return None
    mod = obj.modifiers.get(SUBDIV_MOD_NAME)
    if mod is not None and mod.type == 'SUBSURF':
        return mod
    return next((m for m in obj.modifiers if m.type == 'SUBSURF'), None)


def get_geom_approx(obj):
    d = dict(DEFAULTS)
    if obj is None:
        return d
    raw = obj.get('openxsi_geom_approx')
    if isinstance(raw, str) and raw:
        try:
            d.update(json.loads(raw))
        except Exception:
            pass
    sub = _find_subsurf(obj)
    if sub is not None:
        d['ogl_level'] = int(sub.levels) if sub.show_viewport else 0
        d['render_level'] = int(sub.render_levels) if sub.show_render else 0
        if sub.subdivision_type == 'SIMPLE':
            d['subdiv_rule'] = 'Simple'
        elif d.get('subdiv_rule') == 'Simple':
            d['subdiv_rule'] = 'Catmull-Clark'
    return d


def _apply_discontinuity(obj, auto_on, angle_deg):
    if obj is None or obj.type != 'MESH' or obj.data is None:
        return
    me = obj.data
    n_polys = len(me.polygons)
    if n_polys == 0:
        return
    if not auto_on:
        me.polygons.foreach_set('use_smooth', [False] * n_polys)
        me.update()
        return
    me.polygons.foreach_set('use_smooth', [True] * n_polys)
    # Mark edges sharper than discont_angle as sharp so Blender 5.3 respects Discontinuity Angle
    try:
        import bmesh
        if obj.mode == 'OBJECT':
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.edges.ensure_lookup_table()
            thresh = math.radians(max(0.0, min(180.0, float(angle_deg))))
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    ang = e.calc_face_angle(0.0)
                    e.smooth = (ang <= thresh)
                else:
                    e.smooth = True
            bm.to_mesh(me)
            bm.free()
    except Exception:
        pass
    me.update()


def apply_geom_approx(obj, data, update_discont=False):
    if obj is None:
        return
    d = dict(DEFAULTS)
    d.update(data)
    d['ogl_level'] = max(0, min(5, int(round(float(d['ogl_level'])))))
    d['render_level'] = max(0, min(5, int(round(float(d['render_level'])))))
    d['discont_angle'] = max(0.0, min(180.0, float(d['discont_angle'])))
    obj['openxsi_geom_approx'] = json.dumps(d)

    if obj.type == 'MESH':
        sub = _find_subsurf(obj)
        need_mod = (d['ogl_level'] > 0 or d['render_level'] > 0)
        if need_mod and sub is None:
            sub = obj.modifiers.new(SUBDIV_MOD_NAME, 'SUBSURF')
            try:
                __import__('construction_modes').mark(obj, sub, 'MODELING')
            except Exception:
                pass
        if sub is not None:
            sub.levels = d['ogl_level']
            sub.render_levels = d['render_level']
            sub.show_viewport = (d['ogl_level'] > 0)
            sub.show_render = (d['render_level'] > 0)
            sub.subdivision_type = 'SIMPLE' if d.get('subdiv_rule') == 'Simple' else 'CATMULL_CLARK'
        if update_discont:
            _apply_discontinuity(obj, bool(d['discont_auto']), float(d['discont_angle']))
        try:
            obj.update_tag()
        except Exception:
            pass
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()


def _selected_meshes(context):
    seen = set()
    meshes = []
    roots = list(getattr(context, 'selected_objects', ()))
    if not roots:
        act = getattr(context, 'object', None)
        if act is not None:
            roots = [act]
    for obj in roots:
        if obj.type == 'MESH' and not obj.library and obj.as_pointer() not in seen:
            seen.add(obj.as_pointer())
            meshes.append(obj)
        elif obj.type == 'EMPTY':
            for ch in obj.children_recursive:
                if ch.type == 'MESH' and not ch.library and ch.as_pointer() not in seen:
                    seen.add(ch.as_pointer())
                    meshes.append(ch)
    return meshes


def step_subdivision(context, delta):
    """Softimage '+' / '-' interactive Geometry Approximation Subdivision step."""
    meshes = _selected_meshes(context)
    if not meshes:
        return False
    last_lvl = 0
    for obj in meshes:
        d = get_geom_approx(obj)
        cur_ogl = int(d['ogl_level'])
        new_ogl = max(0, min(5, cur_ogl + int(delta)))
        d['ogl_level'] = new_ogl
        # Keep Render Level in sync when stepping up (matching Softimage's smooth preview expectation)
        if delta > 0 and int(d['render_level']) < new_ogl:
            d['render_level'] = new_ogl
        elif delta < 0 and int(d['render_level']) == cur_ogl:
            d['render_level'] = new_ogl
        apply_geom_approx(obj, d, update_discont=False)
        last_lvl = new_ogl
    try:
        names = meshes[0].name if len(meshes) == 1 else f'{len(meshes)} meshes'
        __import__('footer_controls').notice(context, f'{names}: Subdivision OGL Level = {last_lvl}')
    except Exception:
        pass
    return True


class OPENXSI_OT_subdiv_step(bpy.types.Operator):
    bl_idname = 'openxsi.subdiv_step'
    bl_label = 'Step Geometry Approximation Subdivision'
    bl_description = 'Softimage + / - interactive subdivision level adjustment'
    bl_options = {'REGISTER', 'UNDO'}

    delta: bpy.props.IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        if not context.area or context.area.type != 'VIEW_3D':
            return False
        try:
            if __import__('layout_state').is_toolbar(context.area):
                return False
        except Exception:
            pass
        if context.screen and any(context.screen.get(k) for k in (
            PPG_FLAG, 'openxsi_material_window', 'openxsi_shader_node_ppg_window',
            'openxsi_softimage_obj_ppg', 'openxsi_softimage_prompt_ppg', 'openxsi_generic_ppg_window',
        )):
            return False
        if context.mode not in {'OBJECT', 'EDIT_MESH'}:
            return False
        return bool(_selected_meshes(context))

    def execute(self, context):
        if step_subdivision(context, self.delta):
            return {'FINISHED'}
        return {'CANCELLED'}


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
    obj = ctx.scene.objects.get(sess.get('obj_name', ''))
    scale = float(ctx.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(ctx.region, scale)
    lw, lh = p.background('Geometry Approximation', help_topic='modeling-workflow')

    # Softimage 2-row tab bar (matches Autodesk Softimage 2015 SP2 Geometry Approximation PPG)
    cur_tab = sess.get('tab', 'POLY')
    y_tabs = p.tabs(44, [
        ('HW', 'Hardware Display'),
        ('SURF', 'Surface'),
        ('TRIM', 'Surface Trim'),
    ], cur_tab)
    y_tabs = p.tabs(y_tabs, [
        ('POLY', 'Polygon Mesh'),
        ('DISP', 'Displacement'),
        ('HAIR', 'Hair'),
    ], cur_tab)

    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 102.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    if obj is None:
        p.text(14, y_tabs + 14, 'Object no longer exists in scene.', size=10.5, color=ppg.COLORS['ink'])
        p.button(lw - 68, lh - 26, 60, 20, 'CLOSE', 'Close')
        HITS[wptr] = p
        return

    d = get_geom_approx(obj)
    y = y_tabs + 8.0

    if cur_tab == 'POLY':
        # Discontinuity group
        p.group(gx, y, gw, 64.0, 'Discontinuity')
        ry = y + 17.0
        p.checkbox_right(ix, ry, iw, 'CHK:discont_auto', 'Automatic', bool(d['discont_auto']))
        ry += 22.0
        p.slider(
            ix, ry, iw, 'SLD:discont_angle', 'Angle', float(d['discont_angle']), 0.0, 180.0,
            fmt='{:.0f}', box_x=bx, val_w=46.0,
            editing=(ek == 'SLD:discont_angle'), edit_text=eb,
            enabled=bool(d['discont_auto']), dot=True,
        )
        y += 72.0

        # Subdivision group
        p.group(gx, y, gw, 92.0, 'Subdivision')
        ry = y + 17.0
        p.slider(
            ix, ry, iw, 'SLD:ogl_level', 'OGL Level', float(d['ogl_level']), 0.0, 5.0,
            fmt='{:.0f}', box_x=bx, val_w=46.0,
            editing=(ek == 'SLD:ogl_level'), edit_text=eb, dot=True,
        )
        ry += 24.0
        p.slider(
            ix, ry, iw, 'SLD:render_level', 'Render Level', float(d['render_level']), 0.0, 5.0,
            fmt='{:.0f}', box_x=bx, val_w=46.0,
            editing=(ek == 'SLD:render_level'), edit_text=eb, dot=True,
        )
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:subdiv_rule', 'Subdivision Rule', str(d['subdiv_rule']), box_x=bx)
        y += 100.0

        # Bottom Softimage controls
        p.choice(ix, y, iw, 'DD:ogl_triangulation', 'OGL Triangulation', str(d['ogl_triangulation']), box_x=bx)
        y += 24.0
        p.checkbox_right(ix, y, iw, 'CHK:angle_based_normals', 'Angle-based normals (slower)', bool(d['angle_based_normals']))
        y += 24.0
        p.text(ix, y, 'Tip: Press + / - in 3D View to adjust OGL Level live.', size=9.2, color=ppg.COLORS['muted'])

    elif cur_tab == 'DISP':
        p.group(gx, y, gw, 144.0, 'Displacement Approximation')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'DD:disp_method', 'Method', str(d['disp_method']), box_x=bx)
        ry += 24.0
        p.slider(ix, ry, iw, 'SLD:disp_length', 'Length', float(d['disp_length']), 0.01, 10.0, fmt='{:.3f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:disp_length'), edit_text=eb, dot=True)
        ry += 24.0
        p.slider(ix, ry, iw, 'SLD:disp_sharpness', 'Sharpness', float(d['disp_sharpness']), 0.0, 1.0, fmt='{:.2f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:disp_sharpness'), edit_text=eb, dot=True)
        ry += 24.0
        p.slider(ix, ry, iw, 'SLD:disp_max', 'Max Displ.', float(d['disp_max']), 0.0, 100.0, fmt='{:.2f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:disp_max'), edit_text=eb, dot=True)
        ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CHK:disp_view_dep', 'View Dependent', bool(d['disp_view_dep']))

    elif cur_tab == 'HW':
        p.group(gx, y, gw, 78.0, 'Hardware Display')
        ry = y + 18.0
        p.slider(ix, ry, iw, 'SLD:hw_subdiv', 'Hardware Subdiv', float(d['hw_subdiv']), 0.0, 5.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:hw_subdiv'), edit_text=eb)
        ry += 24.0
        p.choice(ix, ry, iw, 'DD:hw_view_approx', 'View Method', str(d['hw_view_approx']), box_x=bx)

    elif cur_tab == 'SURF':
        p.group(gx, y, gw, 120.0, 'NURBS Surface Steps')
        ry = y + 18.0
        for pk, lbl in (('surf_u_step', 'OGL U Step'), ('surf_v_step', 'OGL V Step'), ('surf_render_u', 'Render U Step'), ('surf_render_v', 'Render V Step')):
            p.slider(ix, ry, iw, f'SLD:{pk}', lbl, float(d[pk]), 1.0, 32.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == f'SLD:{pk}'), edit_text=eb)
            ry += 24.0

    elif cur_tab == 'TRIM':
        p.group(gx, y, gw, 56.0, 'Surface Trim Curve')
        p.slider(ix, y + 18.0, iw, 'SLD:trim_step', 'Trim Step', float(d['trim_step']), 1.0, 32.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:trim_step'), edit_text=eb)

    elif cur_tab == 'HAIR':
        p.group(gx, y, gw, 78.0, 'Hair Approximation')
        ry = y + 18.0
        p.slider(ix, ry, iw, 'SLD:hair_ogl_pct', 'OGL Render %', float(d['hair_ogl_pct']), 1.0, 100.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:hair_ogl_pct'), edit_text=eb)
        ry += 24.0
        p.slider(ix, ry, iw, 'SLD:hair_render_steps', 'Render Steps', float(d['hair_render_steps']), 1.0, 16.0, fmt='{:.0f}', box_x=bx, val_w=46.0, editing=(ek == 'SLD:hair_render_steps'), edit_text=eb)

    # Footer bar
    p.box(0, lh - 28, lw, 28, ppg.COLORS['toolbar'])
    p.box(0, lh - 28, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 68, lh - 24, 60, 20, 'CLOSE', 'Close')

    # Active dropdown popup
    pop = sess.get('popup')
    if pop:
        pk, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        py_clamped = min(py, lh - ph - 30)
        p.border_round(px, py_clamped, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        cur_v = str(d.get(pk, ''))
        for idx, opt in enumerate(opts):
            oy = py_clamped + 2 + idx * 19
            if opt == cur_v:
                p.box(px + 2, oy, pw - 4, 18, ppg.COLORS['tab_active'])
                p.text(px + 6, oy + 2, opt, size=9.8, color=ppg.COLORS['ink'], bold=True)
            else:
                p.text(px + 6, oy + 2, opt, size=9.8, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pk}:{idx}', px, oy, px + pw, oy + 19, (pk, opt)))

    HITS[wptr] = p


_INT_FIELDS = {'ogl_level', 'render_level', 'hw_subdiv', 'surf_u_step', 'surf_v_step', 'surf_render_u', 'surf_render_v', 'trim_step', 'hair_render_steps'}


class OPENXSI_OT_geom_approx_modal(bpy.types.Operator):
    bl_idname = 'openxsi.geom_approx_modal'
    bl_label = 'Geometry Approximation Interaction'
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
        obj = context.scene.objects.get(sess.get('obj_name', ''))
        import softimage_ppg as ppg
        if not self.drag:
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _commit():
            ek = sess.get('edit_key')
            eb = (sess.get('edit_buf') or '').strip()
            bounds = sess.pop('edit_bounds', None)
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if ek and ek.startswith('SLD:') and eb and obj is not None:
                pk = ek[4:]
                try:
                    v = float(eb)
                    if bounds:
                        v = max(bounds[0], min(bounds[1], v))
                    d = get_geom_approx(obj)
                    d[pk] = int(round(v)) if pk in _INT_FIELDS else round(v, 3)
                    apply_geom_approx(obj, d, update_discont=(pk == 'discont_angle'))
                except ValueError:
                    pass

        if self.drag:
            pk, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p and obj is not None:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    d = get_geom_approx(obj)
                    d[pk] = int(round(val)) if pk in _INT_FIELDS else round(val, 2)
                    apply_geom_approx(obj, d, update_discont=(pk == 'discont_angle'))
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
            if kind == 'POP_OPT' and obj is not None:
                pk, val = meta
                d = get_geom_approx(obj)
                d[pk] = val
                apply_geom_approx(obj, d)
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            sess['popup'] = None
            if kind == 'BTN' and key == 'CLOSE':
                with context.temp_override(window=win):
                    bpy.ops.wm.window_close()
                return {'CANCELLED'}
            elif kind == 'TAB':
                sess['tab'] = key
            elif kind == 'CHECK' and key.startswith('CHK:') and obj is not None:
                pk = key[4:]
                d = get_geom_approx(obj)
                d[pk] = not bool(d.get(pk, False))
                apply_geom_approx(obj, d, update_discont=(pk == 'discont_auto'))
            elif kind == 'CHOICE' and key.startswith('DD:'):
                pk = key[3:]
                opts = DD_OPTIONS.get(pk)
                if opts:
                    sess['popup'] = (pk, x0, y1 + 1, max(160, x1 - x0), opts)
            elif kind == 'SLIDER_VAL' and key.startswith('SLD:'):
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER' and key.startswith('SLD:') and obj is not None:
                pk = key[4:]
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                val = vmin + t * (vmax - vmin)
                d = get_geom_approx(obj)
                d[pk] = int(round(val)) if pk in _INT_FIELDS else round(val, 2)
                apply_geom_approx(obj, d, update_discont=(pk == 'discont_angle'))
                self.drag = (pk, x0, x1, vmin, vmax)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_geom_approx_ppg(context, obj=None):
    if obj is None:
        obj = getattr(context, 'object', None)
    if obj is None:
        return {'CANCELLED'}
    wm = context.window_manager
    # Reuse existing window if already open
    for w in wm.windows:
        if w.screen and w.screen.get(PPG_FLAG):
            SESSIONS[w.as_pointer()] = {'obj_name': obj.name, 'tab': 'POLY', 'popup': None, 'edit_key': None, 'edit_buf': ''}
            w.screen['openxsi_ppg_title'] = f'{obj.name} : Geometry Approximation'
            hwnd_ex = w.screen.get('openxsi_settings_hwnd', 0)
            if hwnd_ex:
                try:
                    import window_chrome
                    _, wt, user, _, _ = window_chrome._api()
                    user.SetWindowTextW(hwnd_ex, f'{obj.name} : Geometry Approximation')
                    user.ShowWindow(hwnd_ex, 9)
                    user.SetForegroundWindow(hwnd_ex)
                except Exception:
                    pass
            w.screen.areas[0].tag_redraw()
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
    screen['openxsi_ppg_title'] = f'{obj.name} : Geometry Approximation'
    area = screen.areas[0]
    area.type = 'VIEW_3D'
    sp = area.spaces.active
    sp.show_region_ui = False
    sp.show_region_toolbar = False
    sp.show_region_header = False
    sp.show_region_hud = False
    sp.show_gizmo = False
    sp.overlay.show_overlays = False
    SESSIONS[win.as_pointer()] = {'obj_name': obj.name, 'tab': 'POLY', 'popup': None, 'edit_key': None, 'edit_buf': ''}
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
                user.SetWindowTextW(hwnd, f'{obj.name} : Geometry Approximation')
                import window_geometry as wg
                wg.apply_and_track('GeometryApproximation', hwnd, default_w=376, default_h=408)
                screen['openxsi_settings_hwnd'] = hwnd
                quit_guard.watch_editor(hwnd)
            except Exception:
                pass
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.geom_approx_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def _register_keymaps():
    kc = getattr(bpy.context.window_manager, 'keyconfigs', None)
    addon = kc.addon if kc else None
    if addon is None:
        return
    def _register_keymaps_inner():
        pass

    km = addon.keymaps.new(name='3D View', space_type='VIEW_3D')
    for key_type, shift_flag, delta in (
        ('NUMPAD_PLUS', False, 1),
        ('NUMPAD_MINUS', False, -1),
    ):
        kmi = km.keymap_items.new('openxsi.subdiv_step', key_type, 'PRESS', shift=shift_flag, ctrl=False, alt=False, head=True)
        kmi.properties.delta = delta
        KEYMAPS.append((km, kmi))
    # Main keyboard + / - for subdivision in Object Mode only (preserves Shift+= / Shift+- Grow/Shrink Selection in Edit Mesh)
    km_obj = addon.keymaps.new(name='Object Mode', space_type='EMPTY')
    for key_type, shift_flag, delta in (
        ('EQUAL', True, 1),
        ('EQUAL', False, 1),
        ('MINUS', False, -1),
    ):
        kmi = km_obj.keymap_items.new('openxsi.subdiv_step', key_type, 'PRESS', shift=shift_flag, ctrl=False, alt=False, head=True)
        kmi.properties.delta = delta
        KEYMAPS.append((km_obj, kmi))


def register():
    global DRAW_HANDLE
    bpy.utils.register_class(OPENXSI_OT_subdiv_step)
    bpy.utils.register_class(OPENXSI_OT_geom_approx_modal)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_all, (), 'WINDOW', 'POST_PIXEL')
    _register_keymaps()


def unregister():
    global DRAW_HANDLE
    for km, kmi in KEYMAPS:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    for cls in (OPENXSI_OT_geom_approx_modal, OPENXSI_OT_subdiv_step):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
