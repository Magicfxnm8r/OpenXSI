"""Autodesk Softimage 2015 SP2 Object Pivot system.

Matches transforms_WorkingwithObjectPivots.htm:
- Animatable Object Pivot offset (Translation, Rotation, Scaling in Softimage Y-up space)
- Automatic Pivot Compensation (exact composite matrix M = T * C * P * R * S * P^-1)
  so changing the pivot pose never jumps the object in world space
- Active toggle (on/off without jumping the object)
- Reset Pivot button
- Single-click Constant-interpolation Pivot Keying (keys Pivot + all 3 Compensation channels
  for rolling-cube style pivot animation)
- Live frame_change_post evaluator for animated pivots / rolling-cube playback
- 3D Viewport Object Pivot indicator: RGB axes (desaturated when inactive) + white circle + black bull's-eye
  controlled via Camera Visibility (Shift+S) -> Object Pivots
"""
import math
import bpy
import gpu
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader
from mathutils import Vector, Matrix, Euler

DRAW_HANDLE = None
DRAW_PIXEL_HANDLE = None
_UPDATING = False


def _to_b_pos(v):
    import coordinates as co
    return co.to_blender(v)


def _to_x_pos(v):
    import coordinates as co
    return co.to_xsi(v)


def _to_b_rot_mat(deg_xyz):
    import coordinates as co
    e = Euler((math.radians(deg_xyz[0]), math.radians(deg_xyz[1]), math.radians(deg_xyz[2])), 'XYZ')
    return co.rotation_blender(e.to_matrix())


def _to_x_rot_deg(mat3):
    import coordinates as co
    e = co.C.transposed() @ mat3 @ co.C
    eu = e.to_euler('XYZ')
    return (math.degrees(eu.x), math.degrees(eu.y), math.degrees(eu.z))


def _to_b_scl(s_xyz):
    # XSI (x, y, z) -> Blender (x, z, y)
    return Vector((float(s_xyz[0]), float(s_xyz[2]), float(s_xyz[1])))


def _to_x_scl(s_b):
    return (float(s_b[0]), float(s_b[2]), float(s_b[1]))


def _compose_b(pos_x, rot_deg_x, scl_x):
    t = _to_b_pos(pos_x)
    r = _to_b_rot_mat(rot_deg_x).to_quaternion()
    s = _to_b_scl(scl_x)
    return Matrix.LocRotScale(t, r, s)


def _decompose_to_x(mat4):
    t, q, s = mat4.decompose()
    return (tuple(_to_x_pos(t)), _to_x_rot_deg(q.to_matrix()), _to_x_scl(s))


def has_pivot(obj):
    if obj is None:
        return False
    p = getattr(obj, 'openxsi_pivot_pos', (0.0, 0.0, 0.0))
    r = getattr(obj, 'openxsi_pivot_rot', (0.0, 0.0, 0.0))
    s = getattr(obj, 'openxsi_pivot_scl', (1.0, 1.0, 1.0))
    return (
        any(abs(v) > 1e-6 for v in p)
        or any(abs(v) > 1e-6 for v in r)
        or any(abs(v - 1.0) > 1e-6 for v in s)
    )


def has_comp(obj):
    if obj is None:
        return False
    p = getattr(obj, 'openxsi_pivot_comp_pos', (0.0, 0.0, 0.0))
    r = getattr(obj, 'openxsi_pivot_comp_rot', (0.0, 0.0, 0.0))
    s = getattr(obj, 'openxsi_pivot_comp_scl', (1.0, 1.0, 1.0))
    return (
        any(abs(v) > 1e-6 for v in p)
        or any(abs(v) > 1e-6 for v in r)
        or any(abs(v - 1.0) > 1e-6 for v in s)
    )


def pivot_local_blender(obj):
    if obj is None:
        return Vector((0.0, 0.0, 0.0))
    return _to_b_pos(getattr(obj, 'openxsi_pivot_pos', (0.0, 0.0, 0.0)))


def pivot_world(obj):
    """World-space position of obj's Object Pivot."""
    if obj is None:
        return Vector((0.0, 0.0, 0.0))
    return obj.matrix_world @ pivot_local_blender(obj)


def pivot_matrix_b(obj):
    return _compose_b(
        getattr(obj, 'openxsi_pivot_pos', (0.0, 0.0, 0.0)),
        getattr(obj, 'openxsi_pivot_rot', (0.0, 0.0, 0.0)),
        getattr(obj, 'openxsi_pivot_scl', (1.0, 1.0, 1.0)),
    )


def comp_matrix_b(obj):
    return _compose_b(
        getattr(obj, 'openxsi_pivot_comp_pos', (0.0, 0.0, 0.0)),
        getattr(obj, 'openxsi_pivot_comp_rot', (0.0, 0.0, 0.0)),
        getattr(obj, 'openxsi_pivot_comp_scl', (1.0, 1.0, 1.0)),
    )


def effective_manipulation_pivot(context, obj=None):
    """Return the Softimage manipulation pivot in Object Mode, or None if overridden/not applicable.

    Per Softimage docs:
    - Never used in Component Mode (Edit Mode).
    - Overridden by temporary Tool Pivot (CURSOR), Ref mode, or COG on multi-selection.
    - Otherwise returns active object's pivot_world when Active and non-default.
    """
    if obj is None:
        obj = getattr(context, 'active_object', None)
    if obj is None or obj.mode != 'OBJECT':
        return None
    sc = getattr(context, 'scene', None)
    if sc is None:
        return None
    if sc.tool_settings.transform_pivot_point == 'CURSOR':
        return None
    try:
        if __import__('coordinates').orientation_kind(context) == 'REF':
            return None
    except Exception:
        pass
    sel = [o for o in context.selected_objects if o.visible_get()]
    if len(sel) > 1 and sc.tool_settings.transform_pivot_point == 'MEDIAN_POINT':
        # COG ON with multiple selected objects: median of each object's active pivot/center
        pts = [pivot_world(o) if (getattr(o, 'openxsi_pivot_active', True) and has_pivot(o)) else o.matrix_world.translation.copy() for o in sel]
        return sum(pts, Vector()) / len(pts)
    if getattr(obj, 'openxsi_pivot_active', True) and has_pivot(obj):
        return pivot_world(obj)
    return None


def _ensure_local_srt_synced(obj):
    """Initialize openxsi_piv_loc_* from obj's current Blender transform if not yet initialized."""
    if not obj.get('openxsi_piv_srt_init'):
        t, r, s = _decompose_to_x(obj.matrix_basis)
        obj.openxsi_piv_loc_pos = t
        obj.openxsi_piv_loc_rot = r
        obj.openxsi_piv_loc_scl = s
        obj['openxsi_piv_srt_init'] = True


def _local_srt_matrices_b(obj):
    _ensure_local_srt_synced(obj)
    t_m = Matrix.Translation(_to_b_pos(obj.openxsi_piv_loc_pos))
    r_m = _to_b_rot_mat(obj.openxsi_piv_loc_rot).to_4x4()
    s_b = _to_b_scl(obj.openxsi_piv_loc_scl)
    s_m = Matrix.Diagonal((s_b.x, s_b.y, s_b.z, 1.0))
    return t_m, r_m, s_m


def evaluate_object_pivot(obj):
    """Evaluate Softimage composite matrix M_basis = T_loc * C * P * R_loc * S_loc * P^-1 onto obj."""
    global _UPDATING
    if _UPDATING or obj is None:
        return
    if not obj.get('openxsi_piv_srt_init'):
        return
    if not (has_pivot(obj) or has_comp(obj)):
        return
    _UPDATING = True
    try:
        t_m, r_m, s_m = _local_srt_matrices_b(obj)
        if getattr(obj, 'openxsi_pivot_active', True):
            p_m = pivot_matrix_b(obj)
            c_m = comp_matrix_b(obj)
            p_inv = p_m.inverted_safe()
            mat = t_m @ c_m @ p_m @ r_m @ s_m @ p_inv
        else:
            mat = t_m @ r_m @ s_m
        loc, rot_q, scl = mat.decompose()
        obj.location = loc
        if obj.rotation_mode == 'QUATERNION':
            obj.rotation_quaternion = rot_q
        elif obj.rotation_mode == 'AXIS_ANGLE':
            ax, ang = rot_q.to_axis_angle()
            obj.rotation_axis_angle = (ang, *ax)
        else:
            obj.rotation_euler = rot_q.to_euler(obj.rotation_mode)
        obj.scale = scl
    finally:
        _UPDATING = False


def sync_local_srt_from_object(obj):
    """Back-compute T_loc, R_loc, S_loc from obj.matrix_basis after interactive viewport manipulation."""
    if obj is None or not obj.get('openxsi_piv_srt_init'):
        return
    m_cur = obj.matrix_basis.copy()
    if getattr(obj, 'openxsi_pivot_active', True) and (has_pivot(obj) or has_comp(obj)):
        p_m = pivot_matrix_b(obj)
        c_m = comp_matrix_b(obj)
        # Solve: T_loc * C * P * R_loc * S_loc * P^-1 = m_cur
        # Given R_loc * S_loc from linear part of (C * P)^-1 * m_cur * P:
        # Notice linear part of M = (C*P)_3x3 * (R_loc * S_loc) * P_3x3^-1
        # So RS_mat = (C*P)_3x3^-1 * M_3x3 * P_3x3
        cp = c_m @ p_m
        rs3 = cp.to_3x3().inverted_safe() @ m_cur.to_3x3() @ p_m.to_3x3()
        rs4 = rs3.to_4x4()
        _, rq, sv = rs4.decompose()
        # Then T_loc * (C * P * RS * P^-1) = m_cur => T_loc = m_cur * (C * P * RS * P^-1)^-1
        tail = cp @ rs4 @ p_m.inverted_safe()
        t_mat = m_cur @ tail.inverted_safe()
        obj.openxsi_piv_loc_pos = tuple(_to_x_pos(t_mat.translation))
        obj.openxsi_piv_loc_rot = _to_x_rot_deg(rq.to_matrix())
        obj.openxsi_piv_loc_scl = _to_x_scl(sv)
    else:
        t, r, s = _decompose_to_x(m_cur)
        obj.openxsi_piv_loc_pos = t
        obj.openxsi_piv_loc_rot = r
        obj.openxsi_piv_loc_scl = s


def set_pivot_pose(obj, pos=None, rot=None, scl=None):
    """Change the Object Pivot pose with automatic Softimage Pivot Compensation (zero world-space jump)."""
    if obj is None:
        return
    _ensure_local_srt_synced(obj)
    m_before = obj.matrix_basis.copy()
    t_m, r_m, s_m = _local_srt_matrices_b(obj)

    if pos is not None:
        obj.openxsi_pivot_pos = tuple(float(v) for v in pos)
    if rot is not None:
        obj.openxsi_pivot_rot = tuple(float(v) for v in rot)
    if scl is not None:
        obj.openxsi_pivot_scl = tuple(max(1e-4, float(v)) for v in scl)

    if getattr(obj, 'openxsi_pivot_comp_active', True) and getattr(obj, 'openxsi_pivot_active', True):
        p_new = pivot_matrix_b(obj)
        rs_m = r_m @ s_m
        # Exact closed-form Softimage Pivot Compensation:
        # C_new = T_loc^-1 * M_before * P_new * (R_loc * S_loc)^-1 * P_new^-1
        c_new = t_m.inverted_safe() @ m_before @ p_new @ rs_m.inverted_safe() @ p_new.inverted_safe()
        cp, cr, cs = _decompose_to_x(c_new)
        obj.openxsi_pivot_comp_pos = cp
        obj.openxsi_pivot_comp_rot = cr
        obj.openxsi_pivot_comp_scl = cs

    evaluate_object_pivot(obj)


def set_local_transform_around_pivot(obj, kind, idx, value):
    """Edit Local Transform (Pos/Rot/Scl) in Ctrl+K PPG so Rot/Scl naturally occur around active Object Pivot."""
    _ensure_local_srt_synced(obj)
    if kind == 'pos':
        v = list(obj.openxsi_piv_loc_pos)
        v[idx] = float(value)
        obj.openxsi_piv_loc_pos = tuple(v)
    elif kind == 'rot':
        v = list(obj.openxsi_piv_loc_rot)
        v[idx] = float(value)
        obj.openxsi_piv_loc_rot = tuple(v)
    else:
        v = list(obj.openxsi_piv_loc_scl)
        v[idx] = float(value)
        obj.openxsi_piv_loc_scl = tuple(v)
    evaluate_object_pivot(obj)


def set_pivot_active(obj, active):
    """Toggle Pivot Active on/off WITHOUT jumping the object in global space (matches Softimage docs)."""
    if obj is None:
        return
    active = bool(active)
    if bool(getattr(obj, 'openxsi_pivot_active', True)) == active:
        return
    _ensure_local_srt_synced(obj)
    m_before = obj.matrix_basis.copy()
    obj.openxsi_pivot_active = active
    # Adjust Local Transform values so object remains at exact same world pose!
    sync_local_srt_from_object(obj)
    # Restore exact matrix_basis (no jump)
    loc, rot_q, scl = m_before.decompose()
    obj.location = loc
    if obj.rotation_mode == 'QUATERNION':
        obj.rotation_quaternion = rot_q
    elif obj.rotation_mode == 'AXIS_ANGLE':
        ax, ang = rot_q.to_axis_angle()
        obj.rotation_axis_angle = (ang, *ax)
    else:
        obj.rotation_euler = rot_q.to_euler(obj.rotation_mode)
    obj.scale = scl


def reset_pivot(obj):
    """Reset Pivot Scaling, Rotation, Translation and Compensation back to defaults (at object center)."""
    if obj is None:
        return
    m_before = obj.matrix_basis.copy()
    obj.openxsi_pivot_pos = (0.0, 0.0, 0.0)
    obj.openxsi_pivot_rot = (0.0, 0.0, 0.0)
    obj.openxsi_pivot_scl = (1.0, 1.0, 1.0)
    obj.openxsi_pivot_comp_pos = (0.0, 0.0, 0.0)
    obj.openxsi_pivot_comp_rot = (0.0, 0.0, 0.0)
    obj.openxsi_pivot_comp_scl = (1.0, 1.0, 1.0)
    # Sync local SRT to current object center pose without moving object
    t, r, s = _decompose_to_x(m_before)
    obj.openxsi_piv_loc_pos = t
    obj.openxsi_piv_loc_rot = r
    obj.openxsi_piv_loc_scl = s
    obj['openxsi_piv_srt_init'] = True


def _iter_fcurves(obj):
    adt = getattr(obj, 'animation_data', None)
    if not adt or not adt.action:
        return
    act = adt.action
    if hasattr(act, 'layers'):
        for layer in act.layers:
            for strip in getattr(layer, 'strips', []):
                for bag in getattr(strip, 'channelbags', []):
                    yield from getattr(bag, 'fcurves', ())
    elif hasattr(act, 'fcurves'):
        yield from act.fcurves


def _set_key_constant(obj, data_path, frame):
    for fc in _iter_fcurves(obj):
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.05:
                    kp.interpolation = 'CONSTANT'


def key_pivot(obj, frame, channels='ALL'):
    """Key Pivot + matching Compensation channels with CONSTANT interpolation (Softimage rolling-cube workflow)."""
    if obj is None:
        return 0
    _ensure_local_srt_synced(obj)
    groups = {
        'POS': ('openxsi_pivot_pos', 'openxsi_pivot_comp_pos'),
        'ROT': ('openxsi_pivot_rot', 'openxsi_pivot_comp_rot'),
        'SCL': ('openxsi_pivot_scl', 'openxsi_pivot_comp_scl'),
    }
    selected = list(groups.values()) if channels == 'ALL' else [groups[channels]]
    count = 0
    for piv_dp, comp_dp in selected:
        for dp in (piv_dp, comp_dp):
            try:
                obj.keyframe_insert(data_path=dp, frame=frame, group='Object Pivot')
                _set_key_constant(obj, dp, frame)
                count += 3
            except Exception:
                pass
    # Also ensure local SRT is keyed at this frame if local SRT already has animation
    for dp in ('openxsi_piv_loc_pos', 'openxsi_piv_loc_rot', 'openxsi_piv_loc_scl'):
        try:
            obj.keyframe_insert(data_path=dp, frame=frame, group='Local Transform (Pivot)')
        except Exception:
            pass
    return count


def key_local_srt(obj, frame):
    """Key pre-pivot Local SRT channels for smooth arc playback around the Object Pivot."""
    if obj is None:
        return
    _ensure_local_srt_synced(obj)
    for dp in ('openxsi_piv_loc_pos', 'openxsi_piv_loc_rot', 'openxsi_piv_loc_scl'):
        try:
            obj.keyframe_insert(data_path=dp, frame=frame, group='Local Transform (Pivot)')
        except Exception:
            pass


def _has_pivot_animation(obj):
    for fc in _iter_fcurves(obj):
        if fc.data_path.startswith(('openxsi_pivot_', 'openxsi_piv_loc_')):
            return True
    return False


@persistent
def _on_frame_change(scene, depsgraph=None):
    for obj in scene.objects:
        if obj.get('openxsi_piv_srt_init') and _has_pivot_animation(obj):
            evaluate_object_pivot(obj)


def _notice(context, msg):
    try:
        __import__('footer_controls').notice(context, msg)
    except Exception:
        pass


class OPENXSI_OT_object_pivot_action(bpy.types.Operator):
    bl_idname = 'openxsi.object_pivot_action'
    bl_label = 'Object Pivot Action'
    bl_description = 'Manage Softimage Object Pivot pose, compensation, keying and display'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty()

    def execute(self, context):
        sc = context.scene
        obj = context.active_object
        act = self.action
        if act == 'TOGGLE_DISPLAY':
            sc.openxsi_show_object_pivots = not sc.openxsi_show_object_pivots
            _notice(context, 'Display Object Pivots: ' + ('ON' if sc.openxsi_show_object_pivots else 'OFF'))
        elif act == 'RESET' and obj:
            reset_pivot(obj)
            _notice(context, f'Reset Object Pivot on {obj.name}')
        elif act == 'TOGGLE_ACTIVE' and obj:
            set_pivot_active(obj, not obj.openxsi_pivot_active)
            _notice(context, f'Object Pivot Active: {"ON" if obj.openxsi_pivot_active else "OFF"}')
        elif act == 'TOGGLE_COMP' and obj:
            obj.openxsi_pivot_comp_active = not obj.openxsi_pivot_comp_active
            _notice(context, f'Compensate Pivot: {"ON" if obj.openxsi_pivot_comp_active else "OFF"}')
        elif act == 'SET_TO_CURSOR' and obj:
            local_b = obj.matrix_world.inverted_safe() @ sc.cursor.location
            set_pivot_pose(obj, pos=_to_x_pos(local_b))
            sc.openxsi_show_object_pivots = True
            _notice(context, f'Set {obj.name} Object Pivot to 3D Cursor (compensated)')
        elif act in {'KEY_POS', 'KEY_ROT', 'KEY_SCL', 'KEY_ALL'} and obj:
            ch = act[4:]
            n = key_pivot(obj, sc.frame_current, channels=ch)
            _notice(context, f'Keyed Object Pivot + Compensation ({ch}, Constant) at frame {sc.frame_current}')
        elif act == 'OPEN_PIVOT_PPG' and obj:
            __import__('softimage_submenus').open_object_ppg(context, obj, 'PIVOT')
        for a in context.screen.areas:
            a.tag_redraw()
        return {'FINISHED'}


def _is_real_viewport(ctx):
    area = getattr(ctx, 'area', None)
    if not area or area.type != 'VIEW_3D':
        return False
    scn = getattr(ctx, 'screen', None)
    if scn:
        if scn.get('openxsi_ppg_title') or scn.get('openxsi_material_manager') or scn.get('openxsi_material_window') or scn.get('openxsi_primitive_window') or scn.get('openxsi_floating_menu'):
            return False
    try:
        if __import__('layout_state').is_toolbar(area):
            return False
        if __import__('xsi_explorer').state(area):
            return False
    except Exception:
        pass
    return True


def _draw_object_pivots_3d():
    """Draw Softimage's 3D RGB Object Pivot axis indicators (desaturated when inactive)."""
    ctx = bpy.context
    if not _is_real_viewport(ctx):
        return
    area = ctx.area
    sc = ctx.scene
    if not sc or not getattr(sc, 'openxsi_show_object_pivots', False):
        return
    rv = area.spaces.active.region_3d
    if rv is None:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    prev_depth = gpu.state.depth_test_get()
    prev_lw = gpu.state.line_width_get()
    try:
        axis_len = max(0.12, min(1.8, float(getattr(rv, 'view_distance', 10.0)) * 0.085))
        gpu.state.depth_test_set('NONE')
        gpu.state.line_width_set(2.0)
        for obj in sc.objects:
            if not obj.visible_get() or obj.type in {'CAMERA', 'LIGHT'}:
                continue
            if not (obj.select_get() or has_pivot(obj)):
                continue
            pw = pivot_world(obj)
            active = bool(getattr(obj, 'openxsi_pivot_active', True))
            rot_m = (obj.matrix_world.to_3x3().normalized() @ _to_b_rot_mat(obj.openxsi_pivot_rot)) if has_pivot(obj) else obj.matrix_world.to_3x3().normalized()
            if active:
                cols = ((0.96, 0.16, 0.14, 1.0), (0.18, 0.90, 0.24, 1.0), (0.16, 0.42, 0.98, 1.0))
            else:
                cols = ((0.64, 0.46, 0.46, 0.85), (0.48, 0.62, 0.49, 0.85), (0.47, 0.52, 0.64, 0.85))
            dirs = (rot_m @ Vector((1, 0, 0)), rot_m @ Vector((0, 0, 1)), rot_m @ Vector((0, -1, 0)))
            for d, col in zip(dirs, cols):
                batch = batch_for_shader(shader, 'LINES', {'pos': [pw, pw + d.normalized() * axis_len]})
                shader.bind()
                shader.uniform_float('color', col)
                batch.draw(shader)
    finally:
        gpu.state.depth_test_set(prev_depth)
        gpu.state.line_width_set(prev_lw)


def _draw_object_pivots_2d():
    """Draw Softimage's white circle + black bull's-eye marker at each Object Pivot in screen space."""
    ctx = bpy.context
    if not _is_real_viewport(ctx):
        return
    area = ctx.area
    sc = ctx.scene
    if not sc or not getattr(sc, 'openxsi_show_object_pivots', False):
        return
    rv = area.spaces.active.region_3d
    region = ctx.region
    if rv is None or region is None:
        return
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    pivots_2d = []
    for obj in sc.objects:
        if not obj.visible_get() or obj.type in {'CAMERA', 'LIGHT'}:
            continue
        if not (obj.select_get() or has_pivot(obj)):
            continue
        p2 = location_3d_to_region_2d(region, rv, pivot_world(obj))
        if p2 is not None:
            pivots_2d.append((p2.x, p2.y, bool(getattr(obj, 'openxsi_pivot_active', True))))
    if not pivots_2d:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    prev_lw = gpu.state.line_width_get()
    try:
        segs = 20
        for cx, cy, active in pivots_2d:
            ring = [(cx + 6.5 * math.cos(2 * math.pi * i / segs), cy + 6.5 * math.sin(2 * math.pi * i / segs)) for i in range(segs + 1)]
            gpu.state.line_width_set(2.0)
            b_ring = batch_for_shader(shader, 'LINE_STRIP', {'pos': ring})
            shader.bind()
            shader.uniform_float('color', (0.98, 0.98, 0.98, 1.0) if active else (0.72, 0.72, 0.72, 0.9))
            b_ring.draw(shader)
            disc = [(cx, cy)] + [(cx + 2.8 * math.cos(2 * math.pi * i / segs), cy + 2.8 * math.sin(2 * math.pi * i / segs)) for i in range(segs + 1)]
            b_disc = batch_for_shader(shader, 'TRI_FAN', {'pos': disc})
            shader.bind()
            shader.uniform_float('color', (0.04, 0.04, 0.04, 1.0))
            b_disc.draw(shader)
    finally:
        gpu.state.line_width_set(prev_lw)


def register():
    global DRAW_HANDLE, DRAW_PIXEL_HANDLE
    bpy.types.Scene.openxsi_show_object_pivots = bpy.props.BoolProperty(
        name='Object Pivots',
        description='Display Softimage Object Pivot indicators (RGB axes + white circle + black bull\'s-eye)',
        default=False,
    )
    bpy.types.Object.openxsi_pivot_active = bpy.props.BoolProperty(name='Pivot Active', default=True)
    bpy.types.Object.openxsi_pivot_comp_active = bpy.props.BoolProperty(name='Compensate Pivot', default=True)
    bpy.types.Object.openxsi_pivot_pos = bpy.props.FloatVectorProperty(name='Pivot Translation', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_pivot_rot = bpy.props.FloatVectorProperty(name='Pivot Rotation', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_pivot_scl = bpy.props.FloatVectorProperty(name='Pivot Scaling', size=3, default=(1.0, 1.0, 1.0), subtype='XYZ')
    bpy.types.Object.openxsi_pivot_comp_pos = bpy.props.FloatVectorProperty(name='Pivot Comp Translation', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_pivot_comp_rot = bpy.props.FloatVectorProperty(name='Pivot Comp Rotation', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_pivot_comp_scl = bpy.props.FloatVectorProperty(name='Pivot Comp Scaling', size=3, default=(1.0, 1.0, 1.0), subtype='XYZ')
    bpy.types.Object.openxsi_piv_loc_pos = bpy.props.FloatVectorProperty(name='Local Translation (Pivot)', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_piv_loc_rot = bpy.props.FloatVectorProperty(name='Local Rotation (Pivot)', size=3, default=(0.0, 0.0, 0.0), subtype='XYZ')
    bpy.types.Object.openxsi_piv_loc_scl = bpy.props.FloatVectorProperty(name='Local Scaling (Pivot)', size=3, default=(1.0, 1.0, 1.0), subtype='XYZ')

    bpy.utils.register_class(OPENXSI_OT_object_pivot_action)
    if _on_frame_change not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_on_frame_change)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_object_pivots_3d, (), 'WINDOW', 'POST_VIEW')
    if not bpy.app.background and DRAW_PIXEL_HANDLE is None:
        DRAW_PIXEL_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_object_pivots_2d, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE, DRAW_PIXEL_HANDLE
    if DRAW_PIXEL_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_PIXEL_HANDLE, 'WINDOW')
        DRAW_PIXEL_HANDLE = None
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    if _on_frame_change in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_on_frame_change)
    bpy.utils.unregister_class(OPENXSI_OT_object_pivot_action)
    if hasattr(bpy.types.Scene, 'openxsi_show_object_pivots'):
        delattr(bpy.types.Scene, 'openxsi_show_object_pivots')
    for attr in (
        'openxsi_pivot_active', 'openxsi_pivot_comp_active',
        'openxsi_pivot_pos', 'openxsi_pivot_rot', 'openxsi_pivot_scl',
        'openxsi_pivot_comp_pos', 'openxsi_pivot_comp_rot', 'openxsi_pivot_comp_scl',
        'openxsi_piv_loc_pos', 'openxsi_piv_loc_rot', 'openxsi_piv_loc_scl',
    ):
        if hasattr(bpy.types.Object, attr):
            delattr(bpy.types.Object, attr)
