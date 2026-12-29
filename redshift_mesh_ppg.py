"""Softimage 2015 SP2 Redshift_Mesh_Parameters PPG + Blender 5.3 Cycles Adaptive Tessellation & True Displacement."""
import json
import bpy

PPG_FLAG = 'openxsi_rs_mesh_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(obj_name, title, error, status)
HITS = {}       # win_ptr -> Painter
MODALS = set()

DEFAULT_MESH = {
    'EnableSubdivision': True,
    'SubdivisionRule': 0,                 # 0 = Catmull-Clark + Loop, 1 = Catmull-Clark Only
    'ScreenSpaceAdaptive': True,
    'DoSmoothSubdivision': True,
    'MinTessellationLength': 4.0,
    'MaxTessellationSubdivs': 6,
    'OutOfFrustumTessellationFactor': 4.0,
    'EnableDisplacement': True,
    'MaxDisplacement': 1.0,
    'DisplacementScale': 1.0,
    'AutoBumpMapping': True,
}

SUBDIV_RULES = ('Catmull-Clark + Loop', 'Catmull-Clark Only')


def _to_bool(val, default):
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        low = val.strip().lower()
        if low in {'true', '1', 'yes', 'on'}:
            return True
        if low in {'false', '0', 'no', 'off'}:
            return False
    return default


def _to_num(val, default):
    try:
        return float(val)
    except (ValueError, TypeError):
        return float(default)


def has_fbx_mesh_params(obj):
    if obj is None or obj.type != 'MESH':
        return False
    if obj.get('openxsi_rs_mesh'):
        return True
    return any('redshift_mesh_parameters' in str(k).lower() for k in obj.keys())


def parse_fbx_mesh_params(obj):
    """Extract Softimage Redshift_Mesh_Parameters from FBX custom properties (even when Blender truncated keys to 63 chars)."""
    if obj is None or obj.type != 'MESH':
        return None
    found = False
    data = dict(DEFAULT_MESH)
    for k in obj.keys():
        kl = str(k).lower()
        idx = kl.find('redshift_mesh_parameters.')
        if idx < 0:
            continue
        found = True
        suffix = kl[idx + len('redshift_mesh_parameters.'):]
        val = obj[k]
        if not suffix:
            continue
        if suffix.startswith('enablesub'):
            data['EnableSubdivision'] = _to_bool(val, data['EnableSubdivision'])
        elif suffix.startswith('subdiv'):
            data['SubdivisionRule'] = int(round(_to_num(val, data['SubdivisionRule'])))
        elif suffix.startswith('screen'):
            data['ScreenSpaceAdaptive'] = _to_bool(val, data['ScreenSpaceAdaptive'])
        elif suffix.startswith('dosmooth'):
            data['DoSmoothSubdivision'] = _to_bool(val, data['DoSmoothSubdivision'])
        elif suffix.startswith('mintess'):
            data['MinTessellationLength'] = max(0.0, _to_num(val, data['MinTessellationLength']))
        elif suffix.startswith('maxtess'):
            data['MaxTessellationSubdivs'] = max(0, min(8, int(round(_to_num(val, data['MaxTessellationSubdivs'])))))
        elif suffix.startswith('outoffr'):
            data['OutOfFrustumTessellationFactor'] = max(0.0, _to_num(val, data['OutOfFrustumTessellationFactor']))
        elif suffix.startswith('enabledisp'):
            data['EnableDisplacement'] = _to_bool(val, data['EnableDisplacement'])
        elif suffix.startswith('maxdisp'):
            data['MaxDisplacement'] = max(0.0, _to_num(val, data['MaxDisplacement']))
        elif suffix.startswith('displace'):
            data['DisplacementScale'] = max(0.0, _to_num(val, data['DisplacementScale']))
        elif suffix.startswith('autobump'):
            data['AutoBumpMapping'] = _to_bool(val, data['AutoBumpMapping'])
    return data if found else None


def get_mesh_params(obj):
    if obj is None:
        return dict(DEFAULT_MESH)
    raw = obj.get('openxsi_rs_mesh')
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                out = dict(DEFAULT_MESH)
                out.update(loaded)
                return out
        except (ValueError, TypeError):
            pass
    parsed = parse_fbx_mesh_params(obj)
    if parsed is not None:
        return parsed
    return dict(DEFAULT_MESH)


def apply_mesh_parameters(scene, obj, params=None):
    """Apply Redshift_Mesh_Parameters onto a mesh using Blender 5.3 Cycles Adaptive Subdivision + True Displacement."""
    if obj is None or obj.type != 'MESH':
        return False
    mp = dict(DEFAULT_MESH)
    if params is None:
        mp.update(get_mesh_params(obj))
    else:
        mp.update(params)
    obj['openxsi_rs_mesh'] = json.dumps(mp, sort_keys=True)

    en_sub = bool(mp.get('EnableSubdivision', True))
    smooth = bool(mp.get('DoSmoothSubdivision', True))
    screen_adapt = bool(mp.get('ScreenSpaceAdaptive', True))
    min_edge = max(0.0, float(mp.get('MinTessellationLength', 4.0)))
    max_sub = max(0, min(8, int(round(float(mp.get('MaxTessellationSubdivs', 6))))))
    en_disp = bool(mp.get('EnableDisplacement', True))
    disp_scale = max(0.0, float(mp.get('DisplacementScale', 1.0)))
    auto_bump = bool(mp.get('AutoBumpMapping', True))

    mod_name = 'Redshift_Mesh_Parameters'
    mod = obj.modifiers.get(mod_name)
    if en_sub:
        if mod is None:
            mod = obj.modifiers.new(mod_name, 'SUBSURF')
        # Keep render-time tessellation at end of stack (after Armature!) without slowing down viewport interaction.
        mod.show_viewport = False
        mod.show_render = True
        mod.subdivision_type = 'CATMULL_CLARK' if smooth else 'SIMPLE'
        mod.levels = 0
        # Use Blender 5.3 native Adaptive Subdivision when min_edge > 0, or fixed levels when min_edge == 0.
        if hasattr(mod, 'use_adaptive_subdivision') and min_edge > 1e-4:
            mod.use_adaptive_subdivision = True
            if hasattr(mod, 'adaptive_space'):
                mod.adaptive_space = 'PIXEL' if screen_adapt else 'OBJECT'
            if hasattr(mod, 'adaptive_pixel_size') and screen_adapt:
                mod.adaptive_pixel_size = max(0.5, min_edge)
            if hasattr(mod, 'adaptive_object_edge_length') and not screen_adapt:
                mod.adaptive_object_edge_length = max(0.001, min_edge)
            mod.render_levels = min(max_sub, 4)
        else:
            if hasattr(mod, 'use_adaptive_subdivision'):
                mod.use_adaptive_subdivision = False
            mod.render_levels = min(max_sub, 3)
        if scene and hasattr(scene, 'cycles') and hasattr(scene.cycles, 'max_subdivisions'):
            scene.cycles.max_subdivisions = max(int(scene.cycles.max_subdivisions), max_sub)
    elif mod is not None:
        mod.show_render = False
        mod.show_viewport = False

    # Sync material displacement method (BOTH = True Displacement + Auto Bump, matching Redshift!) and scale.
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        dnode = next((n for n in mat.node_tree.nodes if n.type == 'DISPLACEMENT'), None)
        if dnode is None:
            continue
        if 'openxsi_base_disp_scale' not in dnode:
            dnode['openxsi_base_disp_scale'] = float(dnode.inputs['Scale'].default_value)
        base_s = float(dnode['openxsi_base_disp_scale'])
        if en_disp:
            # Redshift DisplacementScale multiplies shader displacement; clamp gently to MaxDisplacement safety.
            dnode.inputs['Scale'].default_value = base_s * disp_scale
            dnode.mute = False
            if hasattr(mat, 'displacement_method'):
                mat.displacement_method = 'BOTH' if (en_sub and auto_bump) else ('DISPLACEMENT' if en_sub else 'BUMP')
        else:
            dnode.mute = not auto_bump
            if hasattr(mat, 'displacement_method'):
                mat.displacement_method = 'BUMP'
    return True


def apply_scene_mesh_parameters(scene):
    """Auto-detect and apply Redshift_Mesh_Parameters across all meshes in the scene."""
    count = 0
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        if has_fbx_mesh_params(obj):
            if apply_mesh_parameters(scene, obj):
                count += 1
    return count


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


def _draw_mesh_ppg():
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
    obj = context.scene.objects.get(sess['obj_name'])
    if obj is None:
        return
    mp = get_mesh_params(obj)

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx, gw = 6, lw - 12
    ix, iw = gx + 8, gw - 16

    p.background('Redshift_Mesh_Parameters')
    y = 48

    # Exact Softimage 2015 SP2 Redshift_Mesh_Parameters layout (Tessellation + Displacement)
    p.group(gx, y, gw, 166, 'Tessellation')
    t_on = bool(mp.get('EnableSubdivision', True))
    p.checkbox_right(ix, y + 16, iw, 'CHK:EnableSubdivision', 'Enable', t_on)
    rule_idx = int(mp.get('SubdivisionRule', 0)) % len(SUBDIV_RULES)
    p.choice(ix, y + 36, iw, 'RULE', 'Subdivision Rule', SUBDIV_RULES[rule_idx], box_x=ix + 106, enabled=t_on)
    p.checkbox_right(ix, y + 58, iw, 'CHK:ScreenSpaceAdaptive', 'Screen Space Adaptive', bool(mp.get('ScreenSpaceAdaptive', True)), enabled=t_on)
    p.checkbox_right(ix, y + 77, iw, 'CHK:DoSmoothSubdivision', 'Smooth Subdivision', bool(mp.get('DoSmoothSubdivision', True)), enabled=t_on)
    p.slider(ix, y + 98, iw, 'SLD:MinTessellationLength', 'Minimum Edge Length', float(mp.get('MinTessellationLength', 4.0)), 0.0, 16.0, fmt='{:.1f}', box_x=ix + 148, val_w=40, enabled=t_on)
    p.slider(ix, y + 120, iw, 'SLD:MaxTessellationSubdivs', 'Maximum Subdivisions', float(mp.get('MaxTessellationSubdivs', 6)), 0.0, 8.0, fmt='{:.0f}', box_x=ix + 148, val_w=40, enabled=t_on)
    p.slider(ix, y + 142, iw, 'SLD:OutOfFrustumTessellationFactor', 'Out of Frustum Factor', float(mp.get('OutOfFrustumTessellationFactor', 4.0)), 0.0, 16.0, fmt='{:.1f}', box_x=ix + 148, val_w=40, enabled=t_on)
    y += 172

    p.group(gx, y, gw, 108, 'Displacement')
    d_on = bool(mp.get('EnableDisplacement', True))
    p.checkbox_right(ix, y + 16, iw, 'CHK:EnableDisplacement', 'Enable', d_on)
    p.slider(ix, y + 38, iw, 'SLD:MaxDisplacement', 'Maximum Displacement', float(mp.get('MaxDisplacement', 1.0)), 0.0, 10.0, fmt='{:.2f}', box_x=ix + 148, val_w=40, enabled=d_on)
    p.slider(ix, y + 60, iw, 'SLD:DisplacementScale', 'Displacement Scale', float(mp.get('DisplacementScale', 1.0)), 0.0, 10.0, fmt='{:.2f}', box_x=ix + 148, val_w=40, enabled=d_on)
    p.checkbox_right(ix, y + 83, iw, 'CHK:AutoBumpMapping', 'Enable Auto Bump Mapping', bool(mp.get('AutoBumpMapping', True)), enabled=d_on)
    y += 116

    bw = (gw - 8) * 0.60
    p.button(gx, y, bw, 22, 'APPLY_SEL', 'Apply To Selected Meshes')
    p.button(gx + bw + 8, y, gw - bw - 8, 22, 'CLOSE', 'Close')

    if sess.get('status'):
        p.text(10, (p.h / p.s) - 18, str(sess['status'])[:56], size=9.2, color=(0.08, 0.28, 0.10, 1.0))

    HITS[wptr] = p


class OPENXSI_OT_rs_mesh_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_mesh_ppg_modal'
    bl_label = 'Redshift Mesh Parameters Interaction'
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
        obj = context.scene.objects.get(sess['obj_name'])
        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        if self.drag and obj:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    mp = get_mesh_params(obj)
                    val = vmin + t * (vmax - vmin)
                    mp[key] = int(round(val)) if key == 'MaxTessellationSubdivs' else round(val, 2)
                    apply_mesh_parameters(context.scene, obj, mp)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit or not obj:
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            sess['status'] = ''
            mp = get_mesh_params(obj)
            if kind == 'CHECK' and key.startswith('CHK:'):
                pk = key[4:]
                mp[pk] = not bool(mp.get(pk, False))
                apply_mesh_parameters(context.scene, obj, mp)
            elif kind == 'CHOICE' and key == 'RULE':
                mp['SubdivisionRule'] = (int(mp.get('SubdivisionRule', 0)) + 1) % len(SUBDIV_RULES)
                apply_mesh_parameters(context.scene, obj, mp)
            elif kind == 'SLIDER' and key.startswith('SLD:'):
                pk = key[4:]
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                val = vmin + t * (vmax - vmin)
                mp[pk] = int(round(val)) if pk == 'MaxTessellationSubdivs' else round(val, 2)
                apply_mesh_parameters(context.scene, obj, mp)
                self.drag = (pk, x0, x1, vmin, vmax)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'APPLY_SEL':
                    n = 0
                    for sel in context.selected_objects:
                        if sel.type == 'MESH':
                            apply_mesh_parameters(context.scene, sel, mp)
                            n += 1
                    sess['status'] = f'Applied to {n} selected mesh(es)'
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_mesh_ppg(context, obj=None):
    import softimage_ppg as ppg
    obj = obj or context.view_layer.objects.active
    if obj is None or obj.type != 'MESH':
        return {'CANCELLED'}
    mp = get_mesh_params(obj)
    apply_mesh_parameters(context.scene, obj, mp)
    full_title = f'Scene_Root : {obj.name} : Redshift_Mesh_Parameters'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 348, 392)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {'obj_name': obj.name, 'title': full_title, 'error': '', 'status': ''}
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_mesh_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_mesh_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_mesh_ppg'
    bl_label = 'Redshift Mesh Parameters'

    object_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        obj = context.scene.objects.get(self.object_name) if self.object_name else context.view_layer.objects.active
        return open_mesh_ppg(context, obj)


CLASSES = (
    OPENXSI_OT_rs_mesh_ppg_modal,
    OPENXSI_OT_redshift_mesh_ppg,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_mesh_ppg, (), 'WINDOW', 'POST_PIXEL')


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
