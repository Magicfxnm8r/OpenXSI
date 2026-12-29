"""Dedicated Softimage 2015 SP2 editors backed by real Blender UV, NLA, and Shape Keys:
- Texture Editor (Alt+7): Softimage-styled floating UV / Texture Editor with UV projection,
  relax, flip, rotate, pack, weld, and clip/projection switchers.
- Animation Mixer (Alt+0): Softimage-styled floating NLA Track & Action Clip mixer with
  timeline strip bars, Store Action, Add Track/Clip, Mute/Solo, Blend Mode, and Influence.
- Shape Manager: Softimage 3-tab (Create / Animate / Edit) Shape Key manager with live
  weight sliders, per-shape Keyframe buttons, Solo/Pin, Mirror, and Store From Mix.
Zero idle overhead when none of these editors are open.
"""
import bpy
import softimage_ppg as ppg

STATES = {}        # win_ptr -> dict(kind='MIXER'|'SHAPE'|'UV_TOOLS', ...)
UV_WINDOWS = {}    # win_ptr -> dict(painter=None, obj_name='')
DRAW_HANDLE = None
UV_DRAW_HANDLE = None
KEYMAPS = []


def _active_mesh(context):
    obj = context.active_object
    if obj and obj.type == 'MESH':
        return obj
    return next((o for o in context.selected_objects if o.type == 'MESH'), None)


def _find_main_3d(context, exclude_ptr=0):
    for w in context.window_manager.windows:
        if w.as_pointer() == exclude_ptr:
            continue
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg:
                    return w, a, reg
    return None, None, None


# ---------------------------------------------------------------------------
# 1. SOFTIMAGE TEXTURE EDITOR (Alt+7)
# ---------------------------------------------------------------------------

def _first_object_image(obj):
    if not obj or obj.type != 'MESH':
        return None
    for sl in obj.material_slots:
        mat = sl.material
        if mat and mat.use_nodes and mat.node_tree:
            for n in mat.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image:
                    return n.image
    return None


def _draw_texture_editor_chrome():
    if not UV_WINDOWS:
        return
    ctx = bpy.context
    win = ctx.window
    if not win:
        return
    st = UV_WINDOWS.get(win.as_pointer())
    if not st or not ctx.area or ctx.area.type != 'IMAGE_EDITOR' or not ctx.region or ctx.region.type != 'WINDOW':
        return
    p = ppg.Painter(ctx.region, ctx.preferences.system.ui_scale or 1.0)
    st['painter'] = p
    lw = p.w / p.s
    # Softimage Texture Editor top toolbar strip (32px) inside UV canvas
    bar_h = 28
    p.box(0, 0, lw, bar_h, ppg.COLORS['toolbar'])
    p.box(0, bar_h, lw, 1, ppg.COLORS['border_dark'])
    obj = _active_mesh(ctx)
    uv_name = (obj.data.uv_layers.active.name if (obj and obj.data.uv_layers.active) else '(no UV)')
    x = 6
    p.text(x, 7, f'UV: {uv_name[:16]}', size=10.5, bold=True)
    x += 116
    tools = [
        ('PLANAR', 'Planar', 46),
        ('CYL', 'Cyl', 32),
        ('SPHERE', 'Sphere', 46),
        ('CUBE', 'Cubic', 42),
        ('SMART', 'Smart', 44),
        ('RELAX', 'Relax', 42),
        ('PACK', 'Pack', 38),
        ('FLIP_H', 'FlipH', 40),
        ('FLIP_V', 'FlipV', 40),
        ('ROT90', 'Rot90', 44),
        ('WELD', 'Weld', 40),
        ('NEXT_UV', 'UV>', 34),
        ('NEXT_IMG', 'Clip>', 40),
    ]
    for tid, lbl, bw in tools:
        if x + bw > lw - 6:
            break
        p.button(x, 4, bw, 20, tid, lbl)
        x += bw + 3


def _run_uv_tool(context, win, tid):
    obj = _active_mesh(context)
    if obj is None:
        return
    w3, a3, r3 = _find_main_3d(context, exclude_ptr=win.as_pointer())
    uv_area = next((a for a in win.screen.areas if a.type == 'IMAGE_EDITOR'), None)
    uv_reg = next((r for r in uv_area.regions if r.type == 'WINDOW'), None) if uv_area else None
    if tid == 'NEXT_UV':
        uvs = obj.data.uv_layers
        if len(uvs) > 1:
            idx = (uvs.active_index + 1) % len(uvs)
            uvs.active_index = idx
        elif len(uvs) == 0:
            uvs.new(name='Texture_Projection')
        return
    if tid == 'NEXT_IMG' and uv_area:
        imgs = [im for im in bpy.data.images if im.source in {'FILE', 'GENERATED'} and not im.name.startswith('_OpenXSI_')]
        if imgs:
            cur = uv_area.spaces.active.image
            idx = (imgs.index(cur) + 1) % len(imgs) if cur in imgs else 0
            uv_area.spaces.active.image = imgs[idx]
        return
    if w3 is None or a3 is None:
        return
    prev_mode = obj.mode
    with context.temp_override(window=w3, area=a3, region=r3):
        bpy.context.view_layer.objects.active = obj
        if obj.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        try:
            if tid == 'PLANAR':
                bpy.ops.uv.project_from_view(orthographic=True, correct_aspect=True, scale_to_bounds=True)
            elif tid == 'CYL':
                bpy.ops.uv.cylinder_project(scale_to_bounds=True)
            elif tid == 'SPHERE':
                bpy.ops.uv.sphere_project(scale_to_bounds=True)
            elif tid == 'CUBE':
                bpy.ops.uv.cube_project(scale_to_bounds=True)
            elif tid == 'SMART':
                bpy.ops.uv.smart_project()
            elif uv_area and uv_reg:
                with context.temp_override(window=win, area=uv_area, region=uv_reg):
                    bpy.ops.uv.select_all(action='SELECT')
                    if tid == 'RELAX':
                        bpy.ops.uv.minimize_stretch(iterations=12)
                    elif tid == 'PACK':
                        bpy.ops.uv.pack_islands(margin=0.01)
                    elif tid == 'FLIP_H':
                        bpy.ops.transform.mirror(constraint_axis=(True, False, False))
                    elif tid == 'FLIP_V':
                        bpy.ops.transform.mirror(constraint_axis=(False, True, False))
                    elif tid == 'ROT90':
                        bpy.ops.transform.rotate(value=1.5707963)
                    elif tid == 'WELD':
                        bpy.ops.uv.remove_doubles(threshold=0.01)
        except Exception as err:
            try:
                __import__('footer_controls').notice(context, f'Texture Editor: {err}')
            except Exception:
                pass
        if prev_mode == 'OBJECT':
            # Keep Edit Mode UVs visible in Texture Editor if user prefers, or sync
            pass
    if uv_area:
        uv_area.tag_redraw()


class OPENXSI_OT_texture_editor_modal(bpy.types.Operator):
    bl_idname = 'openxsi.texture_editor_modal'
    bl_label = 'Texture Editor Toolbar'
    bl_options = {'INTERNAL'}
    win_ptr: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        self._ptr = int(self.win_ptr) if self.win_ptr.isdigit() else 0
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self._ptr), None)
        st = UV_WINDOWS.get(self._ptr)
        if win is None or st is None:
            UV_WINDOWS.pop(self._ptr, None)
            ppg.clear_pointer_state(self._ptr)
            return {'FINISHED'}
        area = next((a for a in win.screen.areas if a.type == 'IMAGE_EDITOR'), None)
        painter = st.get('painter')
        same = (context.window == win)
        ppg.update_pointer_state(self._ptr, area, painter, event, same_window=same)
        if not same or not area or not painter:
            return {'PASS_THROUGH'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            mx = event.mouse_x - painter.region.x
            my = event.mouse_y - painter.region.y
            hit = painter.hit_test(mx, my)
            if hit and hit[0] == 'BTN':
                _run_uv_tool(context, win, hit[1])
                area.tag_redraw()
                return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class OPENXSI_OT_texture_editor(bpy.types.Operator):
    bl_idname = 'openxsi.texture_editor'
    bl_label = 'Texture Editor'
    bl_description = 'Open the Softimage Texture Editor (Alt+7) for UV editing'

    def execute(self, context):
        if bpy.app.background:
            return {'FINISHED'}
        obj = _active_mesh(context)
        # Reuse existing Texture Editor window if open
        for w in context.window_manager.windows:
            if w.screen and w.screen.get('openxsi_texture_editor'):
                area = next((a for a in w.screen.areas if a.type == 'IMAGE_EDITOR'), None)
                if area and obj:
                    img = _first_object_image(obj)
                    if img:
                        area.spaces.active.image = img
                    area.tag_redraw()
                hwnd = w.screen.get('openxsi_settings_hwnd')
                if hwnd:
                    ppg._raise_window(hwnd)
                return {'FINISHED'}
        win, scr = ppg.open_ppg_window(context, 'openxsi_texture_editor', 'Texture Editor', 760, 620)
        if win is None:
            return {'CANCELLED'}
        area = scr.areas[0]
        area.type = 'IMAGE_EDITOR'
        area.ui_type = 'UV'
        sp = area.spaces.active
        sp.show_region_header = False
        sp.show_region_toolbar = False
        sp.show_region_ui = False
        sp.show_region_tool_header = False
        if obj:
            img = _first_object_image(obj)
            if img:
                sp.image = img
            # Show UVs immediately by entering Edit Mode with all faces selected if object is in Object mode
            w3, a3, r3 = _find_main_3d(context, exclude_ptr=win.as_pointer())
            if w3 and a3 and obj.mode == 'OBJECT':
                try:
                    with context.temp_override(window=w3, area=a3, region=r3):
                        bpy.context.view_layer.objects.active = obj
                        bpy.ops.object.mode_set(mode='EDIT')
                        bpy.ops.mesh.select_all(action='SELECT')
                except Exception:
                    pass
        ptr = win.as_pointer()
        UV_WINDOWS[ptr] = {'painter': None}
        reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
        with context.temp_override(window=win, area=area, region=reg):
            bpy.ops.openxsi.texture_editor_modal('INVOKE_DEFAULT', win_ptr=str(ptr))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# 2. SOFTIMAGE ANIMATION MIXER (Alt+0) — Backed by Blender NLA Tracks/Strips
# ---------------------------------------------------------------------------

def _draw_mixer_ppg(ctx, st, p):
    lw, lh = p.background('Animation Mixer')
    obj = ctx.active_object
    sc = ctx.scene
    y = 50
    gx, gw = 8, max(260, lw - 16)

    # Top Softimage Mixer command strip
    x = gx
    for bid, lbl, bw in (
        ('STORE_ACT', 'Store Action', 84),
        ('ADD_TRK', 'Add Track', 70),
        ('ADD_CLIP', 'Add Clip', 64),
        ('DUP_CLIP', 'Duplicate', 66),
        ('DEL_TRK', 'Del Track', 66),
        ('OPEN_NLA', 'Native NLA', 74),
    ):
        if x + bw > lw - 8:
            break
        p.button(x, y, bw, 20, bid, lbl)
        x += bw + 4
    y += 28

    if obj is None:
        p.group(gx, y, gw, 64, 'Selection')
        p.text(gx + 12, y + 26, 'Select an object to inspect or mix its Animation Clips (NLA tracks).', size=10.5)
        return

    adt = obj.animation_data
    tracks = list(adt.nla_tracks) if adt else []
    act_name = adt.action.name if (adt and adt.action) else '(none)'
    p.text(gx + 2, y, f'Object: {obj.name}   |   Active Action: {act_name}   |   Tracks: {len(tracks)}', size=10.5, bold=True)
    y += 18

    # Timeline ruler + track lanes
    f_start = sc.frame_start
    f_end = max(f_start + 1, sc.frame_end)
    lane_x = gx + 148
    lane_w = max(120, gw - 150)

    # Ruler bar
    p.box(gx, y, gw, 18, (0.36, 0.36, 0.36, 1.0))
    p.text(gx + 6, y + 3, 'Track / Controls', size=9.8, color=(0.92, 0.92, 0.92, 1.0), bold=True)
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        tx = lane_x + frac * (lane_w - 28)
        fr = int(round(f_start + frac * (f_end - f_start)))
        p.text(tx, y + 3, str(fr), size=9.2, color=(0.88, 0.88, 0.88, 1.0))
    y += 20

    row_h = 26
    sel_t = st.get('sel_track', 0)
    sel_s = st.get('sel_strip', 0)
    if not tracks:
        p.box(gx, y, gw, 44, (0.58, 0.57, 0.56, 1.0))
        p.text(gx + 10, y + 14, 'No Animation Mixer tracks yet. Click "Store Action" or "Add Track" to start mixing clips.', size=10.2)
        y += 50
    else:
        for ti, trk in enumerate(tracks[:10]):
            is_sel_t = (ti == sel_t)
            row_bg = (0.76, 0.75, 0.74, 1.0) if is_sel_t else (0.64, 0.63, 0.62, 1.0)
            p.box(gx, y, gw, row_h - 1, row_bg)
            p.box(gx, y + row_h - 1, gw, 1, ppg.COLORS['rule'])
            p.hits.append(('BTN', f'SEL_TRK_{ti}', gx, y, gx + 100, y + row_h, None))
            p.text(gx + 5, y + 6, trk.name[:14], size=10.0, bold=is_sel_t)
            # Mute & Solo micro buttons
            p.button(gx + 102, y + 3, 20, 18, f'MUTE_{ti}', 'M', active=bool(trk.mute))
            p.button(gx + 124, y + 3, 20, 18, f'SOLO_{ti}', 'S', active=bool(trk.is_solo))
            # Track timeline background
            p.box(lane_x, y + 2, lane_w, row_h - 5, (0.48, 0.47, 0.46, 1.0))
            for si, strip in enumerate(trk.strips):
                t0 = max(0.0, min(1.0, (strip.frame_start - f_start) / (f_end - f_start)))
                t1 = max(t0 + 0.03, min(1.0, (strip.frame_end - f_start) / (f_end - f_start)))
                sx0 = lane_x + t0 * lane_w
                sx1 = lane_x + t1 * lane_w
                is_sel_s = (is_sel_t and si == sel_s)
                scol = (0.34, 0.56, 0.78, 1.0) if is_sel_s else (0.44, 0.55, 0.45, 1.0)
                if strip.mute or trk.mute:
                    scol = (0.42, 0.42, 0.42, 1.0)
                p.border_round(sx0, y + 3, max(16, sx1 - sx0), row_h - 7, scol, radius=3, border=ppg.COLORS['border_dark'])
                p.text(sx0 + 4, y + 6, strip.name[:max(3, int((sx1 - sx0) // 6))], size=9.2, color=(0.98, 0.98, 0.98, 1.0))
                p.hits.append(('BTN', f'SEL_STRIP_{ti}_{si}', sx0, y + 2, sx1, y + row_h - 2, None))
            # Playhead line
            pf = max(0.0, min(1.0, (sc.frame_current - f_start) / (f_end - f_start)))
            p.box(lane_x + pf * lane_w, y, 1.5, row_h, (0.85, 0.15, 0.15, 1.0))
            y += row_h

    # Selected Clip Inspector group
    y += 8
    cur_strip = None
    if 0 <= sel_t < len(tracks) and 0 <= sel_s < len(tracks[sel_t].strips):
        cur_strip = tracks[sel_t].strips[sel_s]
    p.group(gx, y, gw, 114, f'Clip Properties: {cur_strip.name}' if cur_strip else 'Clip Properties')
    ix, iw = gx + 10, gw - 20
    bx = ix + 118
    if cur_strip is not None:
        ry = y + 20
        p.slider(ix, ry, iw, 'CLIP_START', 'Start Frame', float(cur_strip.frame_start), float(f_start), float(f_end), fmt='{:.1f}', box_x=bx); ry += 22
        p.slider(ix, ry, iw, 'CLIP_SCALE', 'Time Scale', float(cur_strip.scale), 0.1, 4.0, fmt='{:.2f}', box_x=bx); ry += 22
        p.slider(ix, ry, iw, 'CLIP_INFL', 'Weight / Influence', float(cur_strip.influence), 0.0, 1.0, fmt='{:.2f}', box_x=bx); ry += 22
        p.choice(ix, ry, iw, 'CLIP_BLEND', 'Blend Mode', str(cur_strip.blend_type), box_x=bx)
    else:
        p.text(ix, y + 26, 'Click any clip bar above to adjust its timing, weight, and blend mode.', size=10.2)


# ---------------------------------------------------------------------------
# 3. SOFTIMAGE SHAPE MANAGER — Backed by Blender Shape Keys
# ---------------------------------------------------------------------------

def _draw_shape_ppg(ctx, st, p):
    lw, lh = p.background('Shape Manager')
    y = p.tabs(50, [('Create', 'Create'), ('Animate', 'Animate'), ('Edit', 'Edit')], st.get('tab', 'Animate'))
    obj = _active_mesh(ctx)
    gx, gw = 10, max(240, lw - 20)
    ix, iw = gx + 10, gw - 20
    bx = ix + 128

    if obj is None:
        p.group(gx, y, gw, 64, 'Selection')
        p.text(ix, y + 26, 'Select a polygon mesh to manage Softimage Shape Keys.', size=10.5)
        return

    sk = obj.data.shape_keys
    keys = list(sk.key_blocks) if sk else []
    non_basis = [kb for kb in keys if kb != (keys[0] if keys else None)]
    tab = st.get('tab', 'Animate')

    if tab == 'Create':
        p.group(gx, y, gw, 118, f'Shape Creation — {obj.name}')
        ry = y + 22
        p.button(ix, ry, 130, 22, 'SHP_ADD', 'Store Shape Key')
        p.button(ix + 138, ry, 130, 22, 'SHP_MIX', 'Store From Mix')
        ry += 28
        p.button(ix, ry, 130, 22, 'SHP_DUP', 'Duplicate Active')
        p.button(ix + 138, ry, 130, 22, 'SHP_DEL', 'Delete Active')
        ry += 28
        p.button(ix, ry, 130, 22, 'SHP_ZERO', 'Reset All Weights')
        p.text(ix + 142, ry + 4, f'Total Shapes: {len(non_basis)}', size=10.2)
    elif tab == 'Animate':
        h_box = max(84, 52 + 25 * min(12, max(1, len(non_basis))))
        p.group(gx, y, gw, h_box, f'Shape Weights — {obj.name}')
        ry = y + 20
        p.button(ix, ry, 110, 20, 'SHP_KEY_ALL', 'Key All Shapes')
        p.button(ix + 118, ry, 110, 20, 'SHP_ZERO', 'Reset All to 0')
        ry += 26
        if not non_basis:
            p.text(ix, ry + 4, 'No shape keys yet. Switch to Create tab and click "Store Shape Key".', size=10.2)
        else:
            for idx, kb in enumerate(non_basis[:12]):
                p.slider(ix, ry, iw - 54, f'SHP_VAL_{idx}', kb.name[:16], float(kb.value), float(kb.slider_min), float(kb.slider_max), fmt='{:.3f}', box_x=bx)
                p.button(ix + iw - 50, ry, 22, 18, f'SHP_KEY_{idx}', 'K')
                p.button(ix + iw - 24, ry, 22, 18, f'SHP_MUTE_{idx}', 'M', active=bool(kb.mute))
                ry += 24
    else:
        p.group(gx, y, gw, 172, f'Edit Active Shape — {obj.name}')
        ry = y + 20
        act_kb = obj.active_shape_key
        p.text(ix, ry + 2, f'Active Shape: {act_kb.name if act_kb else "(none)"}', size=10.5, bold=True); ry += 24
        p.button(ix, ry, 92, 22, 'SHP_PREV', '< Prev')
        p.button(ix + 98, ry, 92, 22, 'SHP_NEXT', 'Next >')
        p.button(ix + 196, ry, 92, 22, 'SHP_MIRROR', 'Mirror X')
        ry += 28
        p.checkbox_right(ix, ry, iw, 'SHP_PIN', 'Solo / Pin Active Shape', bool(obj.show_only_shape_key)); ry += 24
        if act_kb:
            p.slider(ix, ry, iw, 'SHP_MIN', 'Slider Min', float(act_kb.slider_min), -2.0, 0.0, fmt='{:.2f}', box_x=bx); ry += 24
            p.slider(ix, ry, iw, 'SHP_MAX', 'Slider Max', float(act_kb.slider_max), 0.1, 5.0, fmt='{:.2f}', box_x=bx); ry += 24
        p.button(ix, ry, 136, 22, 'SHP_EDIT_MODE', 'Edit Mesh Points')


# ---------------------------------------------------------------------------
# 4. SOFTIMAGE CONSTRUCTION HISTORY OPERATOR STACK
# ---------------------------------------------------------------------------

_HISTORY_ADD_OPS = (
    ('SUBSURF', 'Subdiv'),
    ('MIRROR', 'Mirror'),
    ('BEVEL', 'Bevel'),
    ('SOLIDIFY', 'Solidify'),
    ('DISPLACE', 'Displace'),
    ('SMOOTH', 'Smooth'),
    ('WAVE', 'Wave'),
    ('LATTICE', 'Lattice'),
)


def _draw_history_ppg(ctx, st, p):
    import construction_modes as cm
    lw, lh = p.background('Construction History')
    obj = _active_mesh(ctx)
    sc = ctx.scene
    y = 50
    gx, gw = 10, max(260, lw - 20)
    ix, iw = gx + 10, gw - 20

    # Active Construction Mode switcher row
    cur_mode = getattr(sc, 'openxsi_construction_mode', 'MODELING')
    x = gx
    for mid, lbl, bw in (
        ('MODELING', 'Modeling', 72),
        ('SHAPE', 'Shape', 58),
        ('ANIMATION', 'Animation', 74),
        ('SECONDARY', 'Secondary', 78),
    ):
        p.button(x, y, bw, 20, f'HMODE_{mid}', lbl, active=(cur_mode == mid))
        x += bw + 4
    p.button(lw - 144, y, 64, 20, 'HFREEZE_M', 'FreezeM')
    p.button(lw - 76, y, 66, 20, 'HFREEZE_ALL', 'Freeze')
    y += 28

    if obj is None:
        p.group(gx, y, gw, 64, 'Selection')
        p.text(ix, y + 26, 'Select a polygon mesh to inspect its Softimage Construction History stack.', size=10.5)
        return

    # Quick Add Operator row (auto-tagged into active Construction Mode)
    p.group(gx, y, gw, 50, f'Add Operator into [{cm.LABELS.get(cur_mode, cur_mode)}]')
    ax = ix
    for mtype, mlbl in _HISTORY_ADD_OPS:
        bw = max(46, len(mlbl) * 7 + 10)
        if ax + bw > gx + gw - 8:
            break
        p.button(ax, y + 20, bw, 20, f'HADD_{mtype}', mlbl)
        ax += bw + 3
    y += 58

    # 4-Region Softimage Operator Stack
    mods = list(obj.modifiers)
    by_reg = {r: [] for r in cm.ORDER}
    for idx, m in enumerate(mods):
        r = cm.region(obj, m)
        by_reg.setdefault(r, []).append((idx, m))

    reg_colors = {
        'MODELING': (0.34, 0.44, 0.56, 1.0),
        'SHAPE': (0.48, 0.38, 0.56, 1.0),
        'ANIMATION': (0.34, 0.52, 0.38, 1.0),
        'SECONDARY': (0.56, 0.44, 0.30, 1.0),
    }
    for reg_key in cm.ORDER:
        items = by_reg.get(reg_key, [])
        # Region divider banner
        p.box(gx, y, gw, 18, reg_colors.get(reg_key, (0.4, 0.4, 0.4, 1.0)))
        p.text(gx + 8, y + 3, f'{cm.LABELS.get(reg_key, reg_key)}  ({len(items)})', size=10.0, color=(0.98, 0.98, 0.98, 1.0), bold=True)
        y += 20
        if not items:
            p.box(gx, y, gw, 18, (0.62, 0.61, 0.60, 1.0))
            p.text(gx + 14, y + 3, '(empty)', size=9.5, color=ppg.COLORS['muted'])
            y += 20
        else:
            for idx, m in items:
                p.box(gx, y, gw, 22, (0.72, 0.71, 0.70, 1.0))
                p.box(gx, y + 21, gw, 1, ppg.COLORS['rule'])
                p.text(gx + 10, y + 4, f'{m.name}  [{m.type}]'[:28], size=10.0)
                rx = gx + gw - 178
                p.button(rx, y + 2, 20, 18, f'HVIS_{idx}', 'V', active=bool(m.show_viewport)); rx += 23
                p.button(rx, y + 2, 20, 18, f'HREN_{idx}', 'R', active=bool(m.show_render)); rx += 23
                p.button(rx, y + 2, 20, 18, f'HUP_{idx}', '^'); rx += 23
                p.button(rx, y + 2, 20, 18, f'HDN_{idx}', 'v'); rx += 23
                p.button(rx, y + 2, 34, 18, f'HREG_{idx}', 'Reg>'); rx += 37
                p.button(rx, y + 2, 24, 18, f'HAPP_{idx}', 'OK'); rx += 27
                p.button(rx, y + 2, 18, 18, f'HDEL_{idx}', 'X')
                y += 23
        y += 4


def _draw_editors_ppg():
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
    if st['kind'] == 'MIXER':
        _draw_mixer_ppg(ctx, st, p)
    elif st['kind'] == 'SHAPE':
        _draw_shape_ppg(ctx, st, p)
    elif st['kind'] == 'HISTORY':
        _draw_history_ppg(ctx, st, p)


class OPENXSI_OT_softimage_editor_modal(bpy.types.Operator):
    bl_idname = 'openxsi.softimage_editor_modal'
    bl_label = 'Softimage Editor Modal'
    bl_options = {'INTERNAL'}
    win_ptr: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        self._ptr = int(self.win_ptr) if self.win_ptr.isdigit() else 0
        self._drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _apply_slider(self, context, st, key, val):
        if st['kind'] == 'MIXER':
            obj = context.active_object
            adt = obj.animation_data if obj else None
            tracks = list(adt.nla_tracks) if adt else []
            ti, si = st.get('sel_track', 0), st.get('sel_strip', 0)
            if 0 <= ti < len(tracks) and 0 <= si < len(tracks[ti].strips):
                strip = tracks[ti].strips[si]
                if key == 'CLIP_START':
                    delta = float(val) - strip.frame_start
                    strip.frame_start += delta
                    strip.frame_end += delta
                elif key == 'CLIP_SCALE':
                    strip.scale = max(0.05, float(val))
                elif key == 'CLIP_INFL':
                    strip.use_animated_influence = False
                    strip.influence = max(0.0, min(1.0, float(val)))
        elif st['kind'] == 'SHAPE':
            obj = _active_mesh(context)
            sk = obj.data.shape_keys if obj else None
            keys = list(sk.key_blocks) if sk else []
            non_basis = keys[1:] if len(keys) > 1 else []
            if key.startswith('SHP_VAL_'):
                idx = int(key.rsplit('_', 1)[1])
                if 0 <= idx < len(non_basis):
                    non_basis[idx].value = float(val)
            elif key == 'SHP_MIN' and obj and obj.active_shape_key:
                obj.active_shape_key.slider_min = min(float(val), obj.active_shape_key.slider_max - 0.05)
            elif key == 'SHP_MAX' and obj and obj.active_shape_key:
                obj.active_shape_key.slider_max = max(float(val), obj.active_shape_key.slider_min + 0.05)

    def _handle_mixer_btn(self, context, st, key):
        obj = context.active_object
        if key == 'OPEN_NLA':
            win, scr = ppg.open_ppg_window(context, 'openxsi_native_nla', 'Animation Mixer (NLA)', 860, 420)
            if win and scr.areas:
                scr.areas[0].type = 'NLA_EDITOR'
            return
        if obj is None:
            return
        adt = obj.animation_data or obj.animation_data_create()
        tracks = adt.nla_tracks
        if key == 'STORE_ACT':
            if adt.action is not None:
                act = adt.action
                trk = tracks.new()
                trk.name = act.name
                start = int(act.frame_range[0]) if act.frame_range[1] > act.frame_range[0] else context.scene.frame_start
                trk.strips.new(act.name, start, act)
                adt.action = None
                st['sel_track'] = len(tracks) - 1
                st['sel_strip'] = 0
            else:
                try:
                    __import__('footer_controls').notice(context, 'No active keyframes to store into an Action Clip')
                except Exception:
                    pass
        elif key == 'ADD_TRK':
            trk = tracks.new()
            trk.name = f'Track_{len(tracks)}'
            st['sel_track'] = len(tracks) - 1
            st['sel_strip'] = 0
        elif key == 'ADD_CLIP':
            if not tracks:
                trk = tracks.new(); trk.name = 'Track_1'
            else:
                trk = tracks[min(st.get('sel_track', 0), len(tracks) - 1)]
            act = adt.action or (bpy.data.actions[0] if bpy.data.actions else bpy.data.actions.new(f'{obj.name}_Clip'))
            trk.strips.new(act.name, context.scene.frame_current, act)
            st['sel_strip'] = len(trk.strips) - 1
        elif key == 'DUP_CLIP':
            ti, si = st.get('sel_track', 0), st.get('sel_strip', 0)
            if 0 <= ti < len(tracks) and 0 <= si < len(tracks[ti].strips):
                src = tracks[ti].strips[si]
                if src.action:
                    tracks[ti].strips.new(src.name + '_Copy', int(src.frame_end) + 1, src.action)
                    st['sel_strip'] = len(tracks[ti].strips) - 1
        elif key == 'DEL_TRK':
            ti = st.get('sel_track', 0)
            if 0 <= ti < len(tracks):
                tracks.remove(tracks[ti])
                st['sel_track'] = max(0, ti - 1)
                st['sel_strip'] = 0
        elif key.startswith('SEL_TRK_'):
            st['sel_track'] = int(key.rsplit('_', 1)[1]); st['sel_strip'] = 0
        elif key.startswith('SEL_STRIP_'):
            _, _, ti, si = key.split('_')
            st['sel_track'] = int(ti); st['sel_strip'] = int(si)
        elif key.startswith('MUTE_'):
            ti = int(key.rsplit('_', 1)[1])
            if 0 <= ti < len(tracks):
                tracks[ti].mute = not tracks[ti].mute
        elif key.startswith('SOLO_'):
            ti = int(key.rsplit('_', 1)[1])
            if 0 <= ti < len(tracks):
                tracks[ti].is_solo = not tracks[ti].is_solo

    def _handle_shape_btn(self, context, st, key):
        obj = _active_mesh(context)
        if obj is None:
            return
        sk = obj.data.shape_keys
        keys = list(sk.key_blocks) if sk else []
        non_basis = keys[1:] if len(keys) > 1 else []
        if key == 'SHP_ADD':
            if not keys:
                obj.shape_key_add(name='Basis', from_mix=False)
            kb = obj.shape_key_add(name=f'ShapeKey_{len(non_basis) + 1}', from_mix=False)
            obj.active_shape_key_index = len(obj.data.shape_keys.key_blocks) - 1
        elif key == 'SHP_MIX':
            if not keys:
                obj.shape_key_add(name='Basis', from_mix=False)
            obj.shape_key_add(name=f'ShapeMix_{len(non_basis) + 1}', from_mix=True)
            obj.active_shape_key_index = len(obj.data.shape_keys.key_blocks) - 1
        elif key == 'SHP_DUP' and obj.active_shape_key:
            src = obj.active_shape_key
            kb = obj.shape_key_add(name=src.name + '_Copy', from_mix=False)
            for i, v in enumerate(src.data):
                kb.data[i].co = v.co.copy()
            obj.active_shape_key_index = len(obj.data.shape_keys.key_blocks) - 1
        elif key == 'SHP_DEL' and obj.active_shape_key:
            obj.shape_key_remove(obj.active_shape_key)
        elif key == 'SHP_ZERO':
            for kb in non_basis:
                kb.value = 0.0
        elif key == 'SHP_KEY_ALL':
            fr = context.scene.frame_current
            for kb in non_basis:
                kb.keyframe_insert(data_path='value', frame=fr)
        elif key.startswith('SHP_KEY_'):
            idx = int(key.rsplit('_', 1)[1])
            if 0 <= idx < len(non_basis):
                non_basis[idx].keyframe_insert(data_path='value', frame=context.scene.frame_current)
        elif key.startswith('SHP_MUTE_'):
            idx = int(key.rsplit('_', 1)[1])
            if 0 <= idx < len(non_basis):
                non_basis[idx].mute = not non_basis[idx].mute
        elif key == 'SHP_PREV' and keys:
            obj.active_shape_key_index = (obj.active_shape_key_index - 1) % len(keys)
        elif key == 'SHP_NEXT' and keys:
            obj.active_shape_key_index = (obj.active_shape_key_index + 1) % len(keys)
        elif key == 'SHP_MIRROR' and obj.active_shape_key:
            w3, a3, r3 = _find_main_3d(context, exclude_ptr=self._ptr)
            if w3 and a3:
                with context.temp_override(window=w3, area=a3, region=r3):
                    bpy.context.view_layer.objects.active = obj
                    try:
                        bpy.ops.object.shape_key_mirror(use_topology=False)
                    except Exception:
                        pass
        elif key == 'SHP_EDIT_MODE':
            w3, a3, r3 = _find_main_3d(context, exclude_ptr=self._ptr)
            if w3 and a3:
                with context.temp_override(window=w3, area=a3, region=r3):
                    bpy.context.view_layer.objects.active = obj
                    bpy.ops.object.mode_set(mode='EDIT' if obj.mode == 'OBJECT' else 'OBJECT')

    def _handle_history_btn(self, context, st, key):
        import construction_modes as cm
        sc = context.scene
        if key.startswith('HMODE_'):
            sc.openxsi_construction_mode = key[6:]
            return
        obj = _active_mesh(context)
        if obj is None:
            return
        w3, a3, r3 = _find_main_3d(context, exclude_ptr=self._ptr)
        ov = {'window': w3, 'area': a3, 'region': r3} if (w3 and a3 and r3) else {}
        if key == 'HFREEZE_M':
            with context.temp_override(**ov):
                bpy.context.view_layer.objects.active = obj
                for m in list(obj.modifiers):
                    if cm.region(obj, m) == 'MODELING':
                        try: bpy.ops.object.modifier_apply(modifier=m.name)
                        except Exception: pass
            return
        if key == 'HFREEZE_ALL':
            with context.temp_override(**ov):
                bpy.context.view_layer.objects.active = obj
                for m in list(obj.modifiers):
                    try: bpy.ops.object.modifier_apply(modifier=m.name)
                    except Exception: pass
            return
        if key.startswith('HADD_'):
            mtype = key[5:]
            cur_mode = getattr(sc, 'openxsi_construction_mode', 'MODELING')
            m = obj.modifiers.new(name=mtype.title(), type=mtype)
            cm.mark(obj, m, cur_mode)
            if cm.managed(obj):
                cm.order(obj)
            return
        mods = list(obj.modifiers)
        if '_' not in key:
            return
        cmd, raw_i = key.split('_', 1)
        if not raw_i.isdigit():
            return
        idx = int(raw_i)
        if not (0 <= idx < len(mods)):
            return
        m = mods[idx]
        if cmd == 'HVIS':
            m.show_viewport = not m.show_viewport
        elif cmd == 'HREN':
            m.show_render = not m.show_render
        elif cmd == 'HUP' and idx > 0:
            obj.modifiers.move(idx, idx - 1)
        elif cmd == 'HDN' and idx < len(mods) - 1:
            obj.modifiers.move(idx, idx + 1)
        elif cmd == 'HREG':
            cur = cm.region(obj, m)
            nxt = cm.ORDER[(cm.ORDER.index(cur) + 1) % len(cm.ORDER)] if cur in cm.ORDER else 'MODELING'
            cm.mark(obj, m, nxt)
            if cm.managed(obj):
                cm.order(obj)
        elif cmd == 'HAPP':
            with context.temp_override(**ov):
                bpy.context.view_layer.objects.active = obj
                try: bpy.ops.object.modifier_apply(modifier=m.name)
                except Exception: pass
        elif cmd == 'HDEL':
            obj.modifiers.remove(m)

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self._ptr), None)
        st = STATES.get(self._ptr)
        if win is None or st is None:
            STATES.pop(self._ptr, None)
            ppg.clear_pointer_state(self._ptr)
            return {'FINISHED'}
        area = win.screen.areas[0] if win.screen.areas else None
        painter = st.get('painter')
        same = (context.window == win)
        ppg.update_pointer_state(self._ptr, area, painter, event, same_window=same)
        if not same:
            return {'PASS_THROUGH'}
        if event.type == 'ESC' and event.value == 'PRESS':
            STATES.pop(self._ptr, None)
            ppg.clear_pointer_state(self._ptr)
            with context.temp_override(window=win):
                bpy.ops.wm.window_close()
            return {'FINISHED'}
        if self._drag and event.type == 'MOUSEMOVE' and painter:
            key, x0, x1, vmin, vmax = self._drag
            lx = (event.mouse_x - painter.region.x) / painter.s
            t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
            self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
            if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        if self._drag and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._drag = None
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and painter:
            mx = event.mouse_x - painter.region.x
            my = event.mouse_y - painter.region.y
            hit = painter.hit_test(mx, my)
            if hit:
                kind, key, x0, y0, x1, y1, extra = hit
                if kind == 'TAB':
                    st['tab'] = key
                elif kind == 'CHECK' and key == 'SHP_PIN':
                    obj = _active_mesh(context)
                    if obj:
                        obj.show_only_shape_key = not obj.show_only_shape_key
                elif kind == 'CHOICE' and key == 'CLIP_BLEND':
                    obj = context.active_object
                    adt = obj.animation_data if obj else None
                    tracks = list(adt.nla_tracks) if adt else []
                    ti, si = st.get('sel_track', 0), st.get('sel_strip', 0)
                    if 0 <= ti < len(tracks) and 0 <= si < len(tracks[ti].strips):
                        strip = tracks[ti].strips[si]
                        modes = ['REPLACE', 'COMBINE', 'ADD', 'SUBTRACT', 'MULTIPLY']
                        strip.blend_type = modes[(modes.index(strip.blend_type) + 1) % len(modes)] if strip.blend_type in modes else 'REPLACE'
                elif kind == 'SLIDER':
                    vmin, vmax = extra
                    lx = mx / painter.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
                    self._drag = (key, x0, x1, vmin, vmax)
                elif kind == 'BTN':
                    if st['kind'] == 'MIXER':
                        self._handle_mixer_btn(context, st, key)
                    elif st['kind'] == 'SHAPE':
                        self._handle_shape_btn(context, st, key)
                    elif st['kind'] == 'HISTORY':
                        self._handle_history_btn(context, st, key)
                if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class OPENXSI_OT_animation_mixer(bpy.types.Operator):
    bl_idname = 'openxsi.animation_mixer'
    bl_label = 'Animation Mixer'
    bl_description = 'Open the Softimage Animation Mixer (Alt+0) for NLA tracks and action clips'

    def execute(self, context):
        if bpy.app.background:
            return {'FINISHED'}
        win, _ = ppg.open_ppg_window(context, 'openxsi_animation_mixer', 'Animation Mixer', 680, 460)
        if win is None:
            return {'CANCELLED'}
        ptr = win.as_pointer()
        is_new = ptr not in STATES
        STATES[ptr] = {'kind': 'MIXER', 'sel_track': 0, 'sel_strip': 0, 'painter': None}
        if win.screen.areas:
            win.screen.areas[0].tag_redraw()
        if is_new:
            reg = next((r for r in win.screen.areas[0].regions if r.type == 'WINDOW'), None)
            with context.temp_override(window=win, area=win.screen.areas[0], region=reg):
                bpy.ops.openxsi.softimage_editor_modal('INVOKE_DEFAULT', win_ptr=str(ptr))
        return {'FINISHED'}


class OPENXSI_OT_shape_manager(bpy.types.Operator):
    bl_idname = 'openxsi.shape_manager'
    bl_label = 'Shape Manager'
    bl_description = 'Open the Softimage Shape Manager for creating, animating, and editing Shape Keys'

    def execute(self, context):
        if bpy.app.background:
            return {'FINISHED'}
        win, _ = ppg.open_ppg_window(context, 'openxsi_shape_manager', 'Shape Manager', 460, 420)
        if win is None:
            return {'CANCELLED'}
        ptr = win.as_pointer()
        is_new = ptr not in STATES
        STATES[ptr] = {'kind': 'SHAPE', 'tab': 'Animate', 'painter': None}
        if win.screen.areas:
            win.screen.areas[0].tag_redraw()
        if is_new:
            reg = next((r for r in win.screen.areas[0].regions if r.type == 'WINDOW'), None)
            with context.temp_override(window=win, area=win.screen.areas[0], region=reg):
                bpy.ops.openxsi.softimage_editor_modal('INVOKE_DEFAULT', win_ptr=str(ptr))
        return {'FINISHED'}


class OPENXSI_OT_construction_history(bpy.types.Operator):
    bl_idname = 'openxsi.construction_history'
    bl_label = 'Construction History'
    bl_description = 'Open the Softimage 4-region Construction History Operator Stack'

    def execute(self, context):
        if bpy.app.background:
            return {'FINISHED'}
        win, _ = ppg.open_ppg_window(context, 'openxsi_construction_history', 'Construction History', 520, 480)
        if win is None:
            return {'CANCELLED'}
        ptr = win.as_pointer()
        is_new = ptr not in STATES
        STATES[ptr] = {'kind': 'HISTORY', 'painter': None}
        if win.screen.areas:
            win.screen.areas[0].tag_redraw()
        if is_new:
            reg = next((r for r in win.screen.areas[0].regions if r.type == 'WINDOW'), None)
            with context.temp_override(window=win, area=win.screen.areas[0], region=reg):
                bpy.ops.openxsi.softimage_editor_modal('INVOKE_DEFAULT', win_ptr=str(ptr))
        return {'FINISHED'}


_CLASSES = (
    OPENXSI_OT_texture_editor_modal,
    OPENXSI_OT_texture_editor,
    OPENXSI_OT_softimage_editor_modal,
    OPENXSI_OT_animation_mixer,
    OPENXSI_OT_shape_manager,
    OPENXSI_OT_construction_history,
)


def register():
    global DRAW_HANDLE, UV_DRAW_HANDLE
    for cls in _CLASSES:
        if not hasattr(bpy.types, cls.__name__):
            bpy.utils.register_class(cls)
    if not bpy.app.background:
        if DRAW_HANDLE is None:
            DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_editors_ppg, (), 'WINDOW', 'POST_PIXEL')
        if UV_DRAW_HANDLE is None:
            UV_DRAW_HANDLE = bpy.types.SpaceImageEditor.draw_handler_add(_draw_texture_editor_chrome, (), 'WINDOW', 'POST_PIXEL')
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.get('Window') or kc.keymaps.new(name='Window', space_type='EMPTY')
        k1 = km.keymap_items.new('openxsi.texture_editor', 'SEVEN', 'PRESS', alt=True, head=True)
        k2 = km.keymap_items.new('openxsi.animation_mixer', 'ZERO', 'PRESS', alt=True, head=True)
        KEYMAPS.extend([(km, k1), (km, k2)])
    try:
        import menu_system
        menu_system.COMMANDS['View/Rendering/Texturing/Texture Editor'] = ('openxsi.texture_editor', {})
        menu_system.COMMANDS['View/Animation/Animation Mixer'] = ('openxsi.animation_mixer', {})
        menu_system.COMMANDS['View/Animation/Shape Manager'] = ('openxsi.shape_manager', {})
        menu_system.COMMANDS['Animate/Deform/Shape/Shape Manager...'] = ('openxsi.shape_manager', {})
        menu_system.COMMANDS['View/General/Construction History'] = ('openxsi.construction_history', {})
        menu_system.COMMANDS['Edit/Construction History...'] = ('openxsi.construction_history', {})
    except Exception:
        pass


def unregister():
    global DRAW_HANDLE, UV_DRAW_HANDLE
    for km, item in KEYMAPS:
        try:
            km.keymap_items.remove(item)
        except Exception:
            pass
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    if UV_DRAW_HANDLE is not None:
        bpy.types.SpaceImageEditor.draw_handler_remove(UV_DRAW_HANDLE, 'WINDOW')
        UV_DRAW_HANDLE = None
    STATES.clear()
    UV_WINDOWS.clear()
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
