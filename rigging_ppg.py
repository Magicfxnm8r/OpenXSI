"""Authentic Softimage 2015 SP2 Rigging, Constraints & Kinematic Chain PPGs.

Provides GPU-rendered Softimage PPGs for:
  1. Constraint Editor (`Add Constraint` + `Active Constraints` inspector with CnsComp offset preservation)
  2. Kinematic Chain & Joint Properties (`Ctrl+R` / `Inspect Chain Properties`: FK/IK Blend, 2D/3D joints, Up Vector, Limits)
  3. Create Skeleton Chain PPG (`2D Chain` / `3D Chain` with live IK solver & tip Effector)
"""
import math
import bpy
from mathutils import Vector

CON_FLAG = 'openxsi_softimage_constraint_ppg'
CHAIN_FLAG = 'openxsi_softimage_chain_ppg'
NEW_CHAIN_FLAG = 'openxsi_softimage_new_chain_ppg'

DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict
HITS = {}       # win_ptr -> Painter
MODALS = set()

CONSTRAINT_TYPES = [
    ('COPY_LOCATION', 'Position'),
    ('COPY_ROTATION', 'Orientation'),
    ('COPY_SCALE', 'Scaling'),
    ('POSE', 'Pose'),
    ('TRACK_TO', 'Direction'),
    ('UP_VECTOR', 'Up Vector'),
    ('LIMIT_DISTANCE', 'Distance'),
    ('SHRINKWRAP', 'Surface'),
    ('FOLLOW_PATH', 'Curve (Path)'),
    ('OBJ_TO_CLUSTER', 'Object to Cluster'),
    ('TWO_POINTS', 'Two Points'),
]
CONSTRAINT_LABELS = dict(CONSTRAINT_TYPES)
TRACK_AXES = ('TRACK_NEGATIVE_Z', 'TRACK_Z', 'TRACK_X', 'TRACK_NEGATIVE_X', 'TRACK_Y', 'TRACK_NEGATIVE_Y')
UP_AXES = ('UP_Y', 'UP_X', 'UP_Z')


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


def _tag_all(scene):
    for w in bpy.context.window_manager.windows:
        if w.scene == scene and w.screen:
            for a in w.screen.areas:
                a.tag_redraw()


def _resolve_owner(context, sess):
    """Return (owner_obj, constraint_holder, owner_label) for Object or Pose Bone."""
    sc = context.scene
    obj = sc.objects.get(sess.get('obj_name', '')) or context.active_object
    if obj is None:
        return None, None, ''
    bname = sess.get('bone_name', '')
    if obj.type == 'ARMATURE' and bname and obj.pose and bname in obj.pose.bones:
        pb = obj.pose.bones[bname]
        return obj, pb, f'{obj.name}.{pb.name}'
    return obj, obj, obj.name


def _find_chain_ik(arm_obj):
    """Find the IK constraint and bone on an armature chain."""
    if not arm_obj or arm_obj.type != 'ARMATURE' or not arm_obj.pose:
        return None, None
    for pb in reversed(list(arm_obj.pose.bones)):
        for con in pb.constraints:
            if con.type == 'IK':
                return pb, con
    return None, None


def _chain_bones(arm_obj):
    if not arm_obj or arm_obj.type != 'ARMATURE' or not arm_obj.pose:
        return []
    return [pb for pb in arm_obj.pose.bones if not pb.name.lower().startswith(('eff', 'root'))]


def _is_2d_chain(arm_obj):
    bones = _chain_bones(arm_obj)
    if len(bones) < 2:
        return bool(arm_obj and arm_obj.get('openxsi_chain_kind', '2D') == '2D')
    return any(pb.lock_ik_x and pb.lock_ik_z for pb in bones[1:])


def _set_chain_2d(arm_obj, is_2d):
    bones = _chain_bones(arm_obj)
    arm_obj['openxsi_chain_kind'] = '2D' if is_2d else '3D'
    for idx, pb in enumerate(bones):
        if idx == 0:
            # Softimage: first joint at root is always a free ball joint
            pb.lock_ik_x = False
            pb.lock_ik_y = False
            pb.lock_ik_z = False
        else:
            # 2D chain: intermediate joints hinge on local Y (or Z in XSI); 3D chain: free ball joints
            pb.lock_ik_x = bool(is_2d)
            pb.lock_ik_y = False
            pb.lock_ik_z = bool(is_2d)


def create_xsi_skeleton_chain(context, chain_kind='2D', count=3, length=3.0, add_ik=True, enter_pose=True):
    """Create an authentic Softimage 2D or 3D IK chain: root + connected bones + independent tip eff."""
    count = max(1, min(64, int(count)))
    length = max(0.05, float(length))
    seg = length / count
    is_2d = (str(chain_kind).upper() != '3D')

    if context.mode != 'OBJECT':
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except Exception:
            pass

    bpy.ops.object.armature_add(enter_editmode=True, location=context.scene.cursor.location)
    arm = context.active_object
    arm.name = 'chain_2d' if is_2d else 'chain_3d'
    arm['openxsi_chain_kind'] = '2D' if is_2d else '3D'
    ebones = arm.data.edit_bones

    # Root bone (matches Softimage chain root null at chain origin)
    root_b = ebones[0]
    root_b.name = 'root'
    root_b.head = Vector((0.0, 0.0, 0.0))
    root_b.tail = Vector((0.0, 0.0, min(0.25, seg * 0.3)))
    root_b.use_deform = False

    # Build chain bones along +X with a subtle pre-bend for 2D chains so IK resolves cleanly on the resolution plane
    prev = None
    cur_pos = Vector((0.0, 0.0, 0.0))
    bend_step = 0.06 if (is_2d and count >= 2) else 0.0
    for i in range(count):
        b = ebones.new('Bone' if i == 0 else f'Bone{i}')
        b.head = cur_pos.copy()
        # Subtle zigzag in +Z for 2D chain gives deterministic hinge resolution plane
        z_off = (seg * bend_step) if (i % 2 == 0) else (-seg * bend_step)
        cur_pos = cur_pos + Vector((seg, 0.0, z_off))
        b.tail = cur_pos.copy()
        if prev is None:
            b.parent = root_b
            b.use_connect = False
        else:
            b.parent = prev
            b.use_connect = True
        prev = b

    # Independent Effector bone parented to root (NOT tip bone -> zero dependency cycle!)
    eff = ebones.new('eff')
    eff.head = prev.tail.copy()
    eff.tail = eff.head + Vector((max(0.08, seg * 0.25), 0.0, 0.0))
    eff.parent = root_b
    eff.use_connect = False
    eff.use_deform = False
    last_bone_name = prev.name

    bpy.ops.object.mode_set(mode='OBJECT')
    arm.show_in_front = True

    import xsi_bone_widgets
    xsi_bone_widgets.apply_xsi_chain_widgets(arm, add_effector=False, axis_mode='Y')

    if add_ik and arm.pose and last_bone_name in arm.pose.bones:
        last_pb = arm.pose.bones[last_bone_name]
        ik = last_pb.constraints.new('IK')
        ik.name = 'Softimage_IK'
        ik.target = arm
        ik.subtarget = 'eff'
        ik.chain_count = count
        ik.use_tail = True
        ik.influence = 1.0
        _set_chain_2d(arm, is_2d)

    if enter_pose:
        try:
            bpy.ops.object.mode_set(mode='POSE')
            for pb in arm.pose.bones:
                if hasattr(pb, 'select'):
                    pb.select = (pb.name == 'eff')
                elif hasattr(pb.bone, 'select'):
                    pb.bone.select = (pb.name == 'eff')
            if 'eff' in arm.data.bones:
                arm.data.bones.active = arm.data.bones['eff']
        except Exception:
            pass
    _tag_all(context.scene)
    return arm


def apply_softimage_constraint(context, holder, owner_obj, kind, target_name, *,
                               target2_name='', subtarget='', maintain_offset=False,
                               influence=1.0, active=True, distance=0.0,
                               track_axis='TRACK_NEGATIVE_Z', up_axis='UP_Y'):
    """Create a Softimage-equivalent Blender constraint with full CnsComp offset compensation."""
    sc = context.scene
    target = sc.objects.get(target_name) if target_name else None
    if target is None or (holder is owner_obj and target == owner_obj):
        raise ValueError('Choose a different target object in the scene')

    if kind == 'UP_VECTOR':
        # Attach as pole target on active IK constraint or Up Vector on TRACK_TO
        ik = next((c for c in holder.constraints if c.type == 'IK'), None)
        if ik is not None:
            ik.pole_target = target
            ik.pole_subtarget = subtarget if (target.type == 'ARMATURE' and subtarget) else ''
            return ik
        tr = next((c for c in holder.constraints if c.type == 'TRACK_TO'), None)
        if tr is not None:
            # Add Damped/Locked Track up vector companion
            lt = holder.constraints.new('LOCKED_TRACK')
            lt.name = 'Softimage Up Vector'
            lt.target = target
            lt.track_axis = 'TRACK_Y'
            lt.lock_axis = 'LOCK_Z'
            lt.influence = influence
            lt.mute = not active
            return lt
        # Otherwise create a Locked Track up-vector constraint directly
        con = holder.constraints.new('LOCKED_TRACK')
        con.name = 'Softimage Up Vector'
        con.target = target
        con.track_axis = 'TRACK_Y'
        con.lock_axis = 'LOCK_Z'
        con.influence = influence
        con.mute = not active
        return con

    if kind == 'TWO_POINTS':
        target2 = sc.objects.get(target2_name) if target2_name else None
        if target2 is None or target2 == owner_obj:
            raise ValueError('Choose a second target object for Two Points constraint')
        c1 = holder.constraints.new('COPY_LOCATION')
        c1.name = 'Softimage TwoPoints A'
        c1.target = target
        c1.influence = influence
        c1.mute = not active
        c2 = holder.constraints.new('COPY_LOCATION')
        c2.name = 'Softimage TwoPoints B'
        c2.target = target2
        c2.influence = 0.5 * influence
        c2.mute = not active
        return c2

    if kind == 'POSE':
        if maintain_offset:
            con = holder.constraints.new('CHILD_OF')
            con.name = 'Softimage Pose (CnsComp)'
            con.target = target
            if target.type == 'ARMATURE' and subtarget:
                con.subtarget = subtarget
            # Exact world-space inverse matrix preserves current pose offset!
            if holder is owner_obj:
                con.inverse_matrix = target.matrix_world.inverted()
            else:
                # Pose bone inverse
                con.inverse_matrix = target.matrix_world.inverted()
            con.influence = influence
            con.mute = not active
            return con
        con = holder.constraints.new('COPY_TRANSFORMS')
        con.name = 'Softimage Pose'
        con.target = target
        if target.type == 'ARMATURE' and subtarget:
            con.subtarget = subtarget
        con.influence = influence
        con.mute = not active
        return con

    if kind == 'OBJ_TO_CLUSTER':
        con = holder.constraints.new('COPY_LOCATION')
        con.name = 'Softimage Object to Cluster'
        con.target = target
        if subtarget:
            con.subtarget = subtarget
        elif target.type == 'MESH' and target.vertex_groups:
            con.subtarget = target.vertex_groups[0].name
        con.use_offset = bool(maintain_offset)
        con.influence = influence
        con.mute = not active
        return con

    if kind == 'LIMIT_DISTANCE':
        con = holder.constraints.new('LIMIT_DISTANCE')
        con.name = 'Softimage Distance'
        con.target = target
        if target.type == 'ARMATURE' and subtarget:
            con.subtarget = subtarget
        con.limit_mode = 'LIMITDIST_ONSURFACE'
        if maintain_offset:
            p_src = owner_obj.matrix_world.translation if holder is owner_obj else (owner_obj.matrix_world @ holder.head)
            con.distance = (p_src - target.matrix_world.translation).length
        else:
            con.distance = max(0.0, float(distance))
        con.influence = influence
        con.mute = not active
        return con

    if kind == 'SHRINKWRAP':
        if target.type != 'MESH':
            raise ValueError('Surface constraint requires a Mesh target')
        con = holder.constraints.new('SHRINKWRAP')
        con.name = 'Softimage Surface'
        con.target = target
        con.shrinkwrap_type = 'NEAREST_SURFACE'
        con.influence = influence
        con.mute = not active
        return con

    if kind == 'FOLLOW_PATH':
        if target.type != 'CURVE':
            raise ValueError('Curve (Path) constraint requires a Curve target')
        con = holder.constraints.new('FOLLOW_PATH')
        con.name = 'Softimage Path'
        con.target = target
        con.use_fixed_location = True
        con.use_curve_follow = True
        con.influence = influence
        con.mute = not active
        return con

    # COPY_LOCATION / COPY_ROTATION / COPY_SCALE / TRACK_TO
    con = holder.constraints.new(kind)
    con.name = f'Softimage {CONSTRAINT_LABELS.get(kind, kind)}'
    con.target = target
    if target.type == 'ARMATURE' and subtarget:
        con.subtarget = subtarget
    if kind == 'COPY_LOCATION' and maintain_offset:
        # Preserve exact world translation delta via offset
        if holder is owner_obj:
            delta = owner_obj.matrix_world.translation - target.matrix_world.translation
            con.use_offset = True
            owner_obj.location = delta
        else:
            con.use_offset = True
    elif kind == 'COPY_ROTATION' and maintain_offset:
        con.mix_mode = 'ADD'
    elif kind == 'COPY_SCALE' and maintain_offset:
        con.use_offset = True
    elif kind == 'TRACK_TO':
        con.track_axis = track_axis
        con.up_axis = up_axis
    con.influence = influence
    con.mute = not active
    return con


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def _draw_all():
    context = bpy.context
    if not context.screen or not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    kind = sess.get('kind')
    if kind == 'CONSTRAINT' and context.screen.get(CON_FLAG):
        _draw_constraint_ppg(context, wptr, sess)
    elif kind == 'CHAIN' and context.screen.get(CHAIN_FLAG):
        _draw_chain_ppg(context, wptr, sess)
    elif kind == 'NEW_CHAIN' and context.screen.get(NEW_CHAIN_FLAG):
        _draw_new_chain_ppg(context, wptr, sess)


def _draw_popup(p, sess, lw, lh):
    import softimage_ppg as ppg
    pop = sess.get('popup')
    if not pop:
        return
    pop_kind, px, py, pw, opts = pop
    row_h = 18.0
    max_vis = min(10, len(opts))
    ph = max(22.0, max_vis * row_h + 6.0)
    if py + ph > lh - 6:
        py = max(26.0, lh - ph - 6.0)
    p.box(px, py, pw, ph, ppg.COLORS['bevel_hi'])
    p.box(px + 1, py + 1, pw - 2, ph - 2, ppg.COLORS['tab_active'])
    p.box(px, py, pw, 1, ppg.COLORS['border_dark'])
    p.box(px, py + ph - 1, pw, 1, ppg.COLORS['border_dark'])
    p.box(px, py, 1, ph, ppg.COLORS['border_dark'])
    p.box(px + pw - 1, py, 1, ph, ppg.COLORS['border_dark'])
    if not opts:
        p.text(px + 8, py + 5, '(None available)', size=9.8, color=ppg.COLORS['muted'])
        return
    for idx, item in enumerate(opts[:10]):
        val, lbl = item if isinstance(item, tuple) else (item, str(item))
        ry = py + 3.0 + idx * row_h
        p.text(px + 8, ry + 2, str(lbl)[:32], size=10.0, color=ppg.COLORS['ink'])
        p.hits.append(('POP_OPT', f'{pop_kind}:{idx}', px + 2, ry, px + pw - 2, ry + row_h, (pop_kind, val)))


def _draw_constraint_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='constraints')
    tabs = [('ADD', 'Add Constraint'), ('ACTIVE', 'Active Constraints')]
    cur_tab = sess.get('tab', 'ADD')
    p.tabs(28, tabs, cur_tab)
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 114.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    owner_obj, holder, owner_lbl = _resolve_owner(context, sess)
    if holder is None:
        p.text(14, 64, 'No active object or pose bone selected.', size=10.5, color=ppg.COLORS['ink'])
        p.button(lw - 68, lh - 26, 60, 20, 'CLOSE', 'Close')
        HITS[wptr] = p
        return

    if cur_tab == 'ADD':
        ckind = sess.get('con_kind', 'COPY_LOCATION')
        y = 54.0
        p.group(gx, y, gw, 126.0, f'Constrain: {owner_lbl[:28]}')
        ry = y + 18.0
        p.choice(ix, ry, iw, 'CON:KIND', 'Constraint Type', CONSTRAINT_LABELS.get(ckind, ckind), box_x=bx)
        ry += 24.0
        t_lbl = sess.get('target', '') or '(Pick Target)'
        p.choice(ix, ry, iw, 'CON:TARGET', 'Constraining Obj', t_lbl, box_x=bx)
        ry += 24.0
        if ckind == 'TWO_POINTS':
            t2_lbl = sess.get('target2', '') or '(Pick 2nd Target)'
            p.choice(ix, ry, iw, 'CON:TARGET2', '2nd Target Obj', t2_lbl, box_x=bx)
            ry += 24.0
        else:
            st_lbl = sess.get('subtarget', '') or '(None / Object Center)'
            lbl_sub = 'Cluster (VGroup)' if ckind == 'OBJ_TO_CLUSTER' else 'Subtarget (Bone)'
            p.choice(ix, ry, iw, 'CON:SUBTARGET', lbl_sub, st_lbl, box_x=bx)
            ry += 24.0
        p.checkbox_right(ix, ry, iw, 'CON:OFFSET', 'Maintain Offset (CnsComp)', bool(sess.get('maintain_offset', False)))

        y += 134.0
        extra_h = 104.0 if ckind in {'TRACK_TO', 'LIMIT_DISTANCE'} else 76.0
        p.group(gx, y, gw, extra_h, 'Blending & Options')
        ry = y + 18.0
        p.checkbox_right(ix, ry, iw, 'CON:ACTIVE', 'Active', bool(sess.get('active', True)))
        ry += 22.0
        p.slider(ix, ry, iw, 'CON:INFL', 'Blend Weight', float(sess.get('influence', 1.0)), 0.0, 1.0,
                 fmt='{:.3f}', box_x=bx, editing=(ek == 'CON:INFL'), edit_text=eb, dot=True)
        if ckind == 'LIMIT_DISTANCE':
            ry += 24.0
            p.slider(ix, ry, iw, 'CON:DIST', 'Distance', float(sess.get('distance', 2.0)), 0.0, 20.0,
                     fmt='{:.3f}', box_x=bx, editing=(ek == 'CON:DIST'), edit_text=eb, dot=True)
        elif ckind == 'TRACK_TO':
            ry += 24.0
            p.choice(ix, ry, iw, 'CON:TRACK', 'Track / Up Axis',
                     f'{sess.get("track_axis", "TRACK_NEGATIVE_Z")[6:]} / {sess.get("up_axis", "UP_Y")[3:]}', box_x=bx)
        if sess.get('notice'):
            p.text(gx + 4, lh - 46, str(sess['notice'])[:56], size=9.5, color=(0.12, 0.34, 0.14, 1.0))

        p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
        p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
        p.button(8, lh - 25, 114, 21, 'CON_APPLY', 'Apply Constraint')
        p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Close')
    else:
        y = 54.0
        cons = list(holder.constraints)
        p.group(gx, y, gw, lh - 92.0, f'Constraints on {owner_lbl[:26]} ({len(cons)})')
        ry = y + 18.0
        if not cons:
            p.text(ix, ry + 8, 'No constraints applied.', size=10.2, color=ppg.COLORS['muted'])
        for c_idx, con in enumerate(cons[:8]):
            t_name = con.target.name if getattr(con, 'target', None) else '(none)'
            p.checkbox(ix, ry + 1, f'CMUTE:{c_idx}', '', not con.mute)
            p.text(ix + 18, ry + 2, f'{con.name[:16]} -> {t_name[:12]}', size=9.6, color=ppg.COLORS['ink'])
            p.button(ix + iw - 22, ry, 22, 16, f'CDEL:{c_idx}', 'X')
            ry += 19.0
            p.slider(ix + 18, ry, iw - 22, f'CINFL:{c_idx}', 'Weight', float(con.influence), 0.0, 1.0,
                     fmt='{:.2f}', box_x=ix + 76, editing=(ek == f'CINFL:{c_idx}'), edit_text=eb, dot=True)
            ry += 22.0
            if ry > lh - 64:
                break

        p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
        p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
        p.button(8, lh - 25, 128, 21, 'CON_RELAX_ALL', 'Remove All (Relax)')
        p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Close')

    _draw_popup(p, sess, lw, lh)
    HITS[wptr] = p


def _draw_chain_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    sc = context.scene
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='skeletons-ik')
    tabs = [('CHAIN', 'Kinematic Chain'), ('JOINT', 'Kinematic Joint')]
    cur_tab = sess.get('tab', 'CHAIN')
    p.tabs(28, tabs, cur_tab)
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 112.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    arm = sc.objects.get(sess.get('arm_name', ''))
    if arm is None or arm.type != 'ARMATURE':
        p.text(14, 64, 'Armature chain no longer exists.', size=10.5, color=ppg.COLORS['ink'])
        p.button(lw - 68, lh - 26, 60, 20, 'CLOSE', 'Close')
        HITS[wptr] = p
        return

    ik_pb, ik_con = _find_chain_ik(arm)
    bones = _chain_bones(arm)
    is_2d = _is_2d_chain(arm)

    if cur_tab == 'CHAIN':
        y = 54.0
        p.group(gx, y, gw, 114.0, f'Chain: {arm.name} ({len(bones)} bones)')
        ry = y + 18.0
        p.radio(ix, ry, 'CH:MODE_2D', '2D Chain (Hinge Joints)', is_2d)
        p.radio(ix + 178, ry, 'CH:MODE_3D', '3D Chain (Ball Joints)', not is_2d)
        ry += 24.0
        if ik_con is not None:
            p.slider(ix, ry, iw, 'CH:BLEND', 'FK / IK Blend', float(ik_con.influence), 0.0, 1.0,
                     fmt='{:.3f}', box_x=bx, editing=(ek == 'CH:BLEND'), edit_text=eb, dot=True)
            ry += 22.0
            p.slider(ix, ry, iw, 'CH:COUNT', 'Chain Length', float(ik_con.chain_count), 1.0, max(1.0, float(len(bones))),
                     fmt='{:.0f}', box_x=bx, editing=(ek == 'CH:COUNT'), edit_text=eb)
            ry += 22.0
            p.checkbox_right(ix, ry, iw, 'CH:STRETCH', 'Allow IK Stretch', bool(getattr(ik_con, 'use_stretch', False)))
        else:
            p.text(ix, ry + 6, 'No IK solver on chain (pure FK).', size=10.0, color=ppg.COLORS['muted'])
            p.button(ix, ry + 26, 132, 20, 'CH_ADD_IK', 'Add IK Solver')

        y += 122.0
        p.group(gx, y, gw, 82.0, 'Resolution Plane / Up Vector')
        ry = y + 18.0
        pole_lbl = ik_con.pole_target.name if (ik_con and ik_con.pole_target) else '(None)'
        p.choice(ix, ry, iw, 'CH:POLE', 'Up Vector Target', pole_lbl, box_x=bx)
        ry += 24.0
        pole_deg = math.degrees(ik_con.pole_angle) if ik_con else 0.0
        p.slider(ix, ry, iw, 'CH:POLE_ANG', 'Pole Roll Angle', pole_deg, -180.0, 180.0,
                 fmt='{:.1f}', box_x=bx, editing=(ek == 'CH:POLE_ANG'), edit_text=eb, enabled=(ik_con is not None))

        y += 90.0
        p.group(gx, y, gw, 50.0, 'Pose & Keying')
        bw = (iw - 12.0) / 3.0
        p.button(ix, y + 18, bw, 22, 'CH_RESET', 'Reset Pose')
        p.button(ix + bw + 6, y + 18, bw, 22, 'CH_KEY_IK', 'Key Effector')
        p.button(ix + 2 * (bw + 6), y + 18, bw, 22, 'CH_KEY_FK', 'Key Bones FK')
    else:
        y = 54.0
        bname = sess.get('bone_name') or (bones[0].name if bones else '')
        pb = arm.pose.bones.get(bname) if bname else (bones[0] if bones else None)
        p.group(gx, y, gw, 52.0, 'Active Joint')
        p.choice(ix, y + 18, iw, 'JT:BONE', 'Chain Bone', pb.name if pb else '(None)', box_x=bx)
        y += 60.0
        if pb is not None:
            p.group(gx, y, gw, 92.0, 'IK Axis Locks & Stiffness')
            ry = y + 18.0
            for idx_a, (ax, lock_attr, stiff_attr) in enumerate((
                ('X', 'lock_ik_x', 'ik_stiffness_x'),
                ('Y', 'lock_ik_y', 'ik_stiffness_y'),
                ('Z', 'lock_ik_z', 'ik_stiffness_z'),
            )):
                p.checkbox(ix, ry + 1, f'JT:LOCK:{lock_attr}', f'Lock {ax}', bool(getattr(pb, lock_attr, False)))
                p.slider(ix + 68, ry, iw - 68, f'JT:STIFF:{stiff_attr}', 'Stiffness', float(getattr(pb, stiff_attr, 0.0)),
                         0.0, 0.99, fmt='{:.2f}', box_x=ix + 128, editing=(ek == f'JT:STIFF:{stiff_attr}'), edit_text=eb)
                ry += 22.0
            y += 100.0
            p.group(gx, y, gw, 96.0, 'Preferred Bend Limits (Y Axis)')
            ry = y + 18.0
            p.checkbox_right(ix, ry, iw, 'JT:USE_LIM', 'Enable Y Rotation Limits', bool(pb.use_ik_limit_y))
            ry += 22.0
            p.slider(ix, ry, iw, 'JT:MIN_Y', 'Min Angle (deg)', math.degrees(pb.ik_min_y), -180.0, 0.0,
                     fmt='{:.1f}', box_x=bx, editing=(ek == 'JT:MIN_Y'), edit_text=eb, enabled=bool(pb.use_ik_limit_y))
            ry += 22.0
            p.slider(ix, ry, iw, 'JT:MAX_Y', 'Max Angle (deg)', math.degrees(pb.ik_max_y), 0.0, 180.0,
                     fmt='{:.1f}', box_x=bx, editing=(ek == 'JT:MAX_Y'), edit_text=eb, enabled=bool(pb.use_ik_limit_y))

    p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
    p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Close')
    _draw_popup(p, sess, lw, lh)
    HITS[wptr] = p


def _draw_new_chain_ppg(context, wptr, sess):
    import softimage_ppg as ppg
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.w / p.s, p.h / p.s
    p.background(help_topic='skeletons-ik')
    gx, gw = 8.0, lw - 16.0
    ix, iw = gx + 8.0, gw - 16.0
    bx = ix + 106.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    is_2d = (sess.get('chain_kind', '2D') == '2D')

    p.group(gx, 32.0, gw, 146.0, 'Create Skeleton Chain')
    ry = 50.0
    p.radio(ix, ry, 'NC:2D', '2D Chain (Hinge)', is_2d)
    p.radio(ix + 148, ry, 'NC:3D', '3D Chain (Ball)', not is_2d)
    ry += 24.0
    p.slider(ix, ry, iw, 'NC:COUNT', 'Bone Count', float(sess.get('count', 3)), 1.0, 12.0,
             fmt='{:.0f}', box_x=bx, editing=(ek == 'NC:COUNT'), edit_text=eb)
    ry += 24.0
    p.slider(ix, ry, iw, 'NC:LENGTH', 'Total Length', float(sess.get('length', 3.0)), 0.2, 20.0,
             fmt='{:.2f}', box_x=bx, editing=(ek == 'NC:LENGTH'), edit_text=eb)
    ry += 24.0
    p.checkbox_right(ix, ry, iw, 'NC:IK', 'Attach Live IK Solver & Effector', bool(sess.get('add_ik', True)))
    ry += 20.0
    p.checkbox_right(ix, ry, iw, 'NC:POSE', 'Enter Pose Mode on Effector', bool(sess.get('enter_pose', True)))

    p.box(0, lh - 30, lw, 30, ppg.COLORS['toolbar'])
    p.box(0, lh - 30, lw, 1, ppg.COLORS['rule'])
    p.button(lw - 164, lh - 25, 90, 21, 'NC_CREATE', 'Create Chain')
    p.button(lw - 68, lh - 25, 60, 21, 'CLOSE', 'Cancel')
    HITS[wptr] = p


# ---------------------------------------------------------------------------
# Modal Operator
# ---------------------------------------------------------------------------
class OPENXSI_OT_rigging_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rigging_ppg_modal'
    bl_label = 'Softimage Rigging PPG Interaction'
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
        if win is None or sess is None or not win.screen:
            import softimage_ppg as ppg
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        skind = sess.get('kind')
        sc = context.scene

        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _apply_slider(key_s, val):
            if skind == 'CONSTRAINT':
                if key_s == 'CON:INFL':
                    sess['influence'] = max(0.0, min(1.0, val))
                elif key_s == 'CON:DIST':
                    sess['distance'] = max(0.0, val)
                elif key_s.startswith('CINFL:'):
                    _, holder, _ = _resolve_owner(context, sess)
                    idx = int(key_s.split(':')[1])
                    if holder and 0 <= idx < len(holder.constraints):
                        holder.constraints[idx].influence = max(0.0, min(1.0, val))
                        _tag_all(sc)
            elif skind == 'CHAIN':
                arm = sc.objects.get(sess.get('arm_name', ''))
                if arm:
                    _, ik_con = _find_chain_ik(arm)
                    if key_s == 'CH:BLEND' and ik_con:
                        ik_con.influence = max(0.0, min(1.0, val))
                    elif key_s == 'CH:COUNT' and ik_con:
                        ik_con.chain_count = max(1, int(round(val)))
                    elif key_s == 'CH:POLE_ANG' and ik_con:
                        ik_con.pole_angle = math.radians(val)
                    elif key_s.startswith('JT:STIFF:'):
                        pb = arm.pose.bones.get(sess.get('bone_name', ''))
                        if pb:
                            setattr(pb, key_s.split(':')[2], max(0.0, min(0.99, val)))
                    elif key_s in {'JT:MIN_Y', 'JT:MAX_Y'}:
                        pb = arm.pose.bones.get(sess.get('bone_name', ''))
                        if pb:
                            if key_s == 'JT:MIN_Y':
                                pb.ik_min_y = math.radians(max(-180.0, min(0.0, val)))
                            else:
                                pb.ik_max_y = math.radians(max(0.0, min(180.0, val)))
                    _tag_all(sc)
            elif skind == 'NEW_CHAIN':
                if key_s == 'NC:COUNT':
                    sess['count'] = max(1, min(64, int(round(val))))
                elif key_s == 'NC:LENGTH':
                    sess['length'] = max(0.05, val)

        def _commit_edit():
            ek = sess.get('edit_key')
            eb = (sess.get('edit_buf') or '').strip()
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if ek and eb:
                try:
                    _apply_slider(ek, float(eb))
                except ValueError:
                    pass

        if self.drag:
            key_d, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    if event.shift:
                        dx = (event.mouse_x - getattr(self, '_drag_last_x', event.mouse_x)) / max(1.0, p.s * (x1 - x0))
                        t = max(0.0, min(1.0, getattr(self, '_drag_t', 0.0) + dx * 0.1))
                    else:
                        t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    self._drag_last_x = event.mouse_x
                    self._drag_t = t
                    _apply_slider(key_d, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type == 'TAB':
                cur_ek = sess.get('edit_key')
                _commit_edit()
                p = HITS.get(self.win_ptr)
                if p:
                    fields = [h for h in p.hits if h[0] == 'SLIDER_VAL']
                    idx_f = next((i for i, h in enumerate(fields) if h[1] == cur_ek), -1)
                    if fields and idx_f >= 0:
                        nxt = fields[(idx_f + (-1 if event.shift else 1)) % len(fields)]
                        sess['edit_key'] = nxt[1]
                        sess['edit_buf'] = f'{nxt[6][2]:g}'
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit()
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
            if skind == 'NEW_CHAIN':
                _close_win(self.win_ptr)
                return {'FINISHED'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                if sess.get('popup'):
                    sess['popup'] = None
                    area.tag_redraw()
                if sess.get('edit_key'):
                    _commit_edit()
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'SLIDER_VAL' and key == sess['edit_key']):
                _commit_edit()

            if kind == 'POP_OPT':
                pk, val = meta
                if pk == 'CON_KIND':
                    sess['con_kind'] = val
                elif pk == 'CON_TARGET':
                    sess['target'] = val
                    sess['subtarget'] = ''
                elif pk == 'CON_TARGET2':
                    sess['target2'] = val
                elif pk == 'CON_SUB':
                    sess['subtarget'] = val
                elif pk == 'CON_TRACK':
                    sess['track_axis'], sess['up_axis'] = val
                elif pk == 'CH_POLE':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    _, ik_con = _find_chain_ik(arm)
                    if ik_con:
                        ik_con.pole_target = sc.objects.get(val) if val else None
                        _tag_all(sc)
                elif pk == 'JT_BONE':
                    sess['bone_name'] = val
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}

            if sess.get('popup'):
                sess['popup'] = None

            if kind == 'TAB':
                sess['tab'] = key
            elif kind == 'SLIDER_VAL':
                _, _, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                self._drag_last_x = event.mouse_x
                self._drag_t = t
                self.drag = (key, x0, x1, vmin, vmax)
                _apply_slider(key, vmin + t * (vmax - vmin))
            elif kind == 'RADIO':
                if key == 'CH:MODE_2D':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    if arm:
                        _set_chain_2d(arm, True)
                        _tag_all(sc)
                elif key == 'CH:MODE_3D':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    if arm:
                        _set_chain_2d(arm, False)
                        _tag_all(sc)
                elif key == 'NC:2D':
                    sess['chain_kind'] = '2D'
                elif key == 'NC:3D':
                    sess['chain_kind'] = '3D'
            elif kind == 'CHOICE':
                pw = max(145.0, x1 - x0)
                if key == 'CON:KIND':
                    sess['popup'] = ('CON_KIND', x0, y1 + 1, pw, CONSTRAINT_TYPES)
                elif key in {'CON:TARGET', 'CON:TARGET2'}:
                    owner_obj, _, _ = _resolve_owner(context, sess)
                    opts = [(o.name, o.name) for o in sc.objects if o != owner_obj]
                    sess['popup'] = ('CON_TARGET' if key == 'CON:TARGET' else 'CON_TARGET2', x0, y1 + 1, pw, opts)
                elif key == 'CON:SUBTARGET':
                    tgt = sc.objects.get(sess.get('target', ''))
                    opts = [('', '(None)')]
                    if tgt and tgt.type == 'ARMATURE':
                        opts += [(b.name, b.name) for b in tgt.data.bones]
                    elif tgt and tgt.type == 'MESH':
                        opts += [(vg.name, vg.name) for vg in tgt.vertex_groups]
                    sess['popup'] = ('CON_SUB', x0, y1 + 1, pw, opts)
                elif key == 'CON:TRACK':
                    opts = [((ta, ua), f'{ta[6:]} / {ua[3:]}') for ta in ('TRACK_NEGATIVE_Z', 'TRACK_Z', 'TRACK_X', 'TRACK_Y') for ua in ('UP_Y', 'UP_Z')]
                    sess['popup'] = ('CON_TRACK', x0, y1 + 1, pw, opts)
                elif key == 'CH:POLE':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    opts = [('', '(None)')] + [(o.name, o.name) for o in sc.objects if o != arm]
                    sess['popup'] = ('CH_POLE', x0, y1 + 1, pw, opts)
                elif key == 'JT:BONE':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    opts = [(pb.name, pb.name) for pb in _chain_bones(arm)]
                    sess['popup'] = ('JT_BONE', x0, y1 + 1, pw, opts)
            elif kind == 'CHECK':
                if key == 'CON:OFFSET':
                    sess['maintain_offset'] = not bool(sess.get('maintain_offset', False))
                elif key == 'CON:ACTIVE':
                    sess['active'] = not bool(sess.get('active', True))
                elif key.startswith('CMUTE:'):
                    _, holder, _ = _resolve_owner(context, sess)
                    idx = int(key.split(':')[1])
                    if holder and 0 <= idx < len(holder.constraints):
                        holder.constraints[idx].mute = not holder.constraints[idx].mute
                        _tag_all(sc)
                elif key == 'CH:STRETCH':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    _, ik_con = _find_chain_ik(arm)
                    if ik_con:
                        ik_con.use_stretch = not ik_con.use_stretch
                        _tag_all(sc)
                elif key.startswith('JT:LOCK:'):
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    pb = arm.pose.bones.get(sess.get('bone_name', '')) if arm else None
                    attr = key.split(':')[2]
                    if pb:
                        setattr(pb, attr, not bool(getattr(pb, attr, False)))
                        _tag_all(sc)
                elif key == 'JT:USE_LIM':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    pb = arm.pose.bones.get(sess.get('bone_name', '')) if arm else None
                    if pb:
                        pb.use_ik_limit_y = not pb.use_ik_limit_y
                        _tag_all(sc)
                elif key == 'NC:IK':
                    sess['add_ik'] = not bool(sess.get('add_ik', True))
                elif key == 'NC:POSE':
                    sess['enter_pose'] = not bool(sess.get('enter_pose', True))
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'CON_APPLY':
                    owner_obj, holder, _ = _resolve_owner(context, sess)
                    if holder is not None:
                        try:
                            apply_softimage_constraint(
                                context, holder, owner_obj,
                                sess.get('con_kind', 'COPY_LOCATION'),
                                sess.get('target', ''),
                                target2_name=sess.get('target2', ''),
                                subtarget=sess.get('subtarget', ''),
                                maintain_offset=bool(sess.get('maintain_offset', False)),
                                influence=float(sess.get('influence', 1.0)),
                                active=bool(sess.get('active', True)),
                                distance=float(sess.get('distance', 2.0)),
                                track_axis=sess.get('track_axis', 'TRACK_NEGATIVE_Z'),
                                up_axis=sess.get('up_axis', 'UP_Y'),
                            )
                            sess['notice'] = f'Applied {CONSTRAINT_LABELS.get(sess.get("con_kind"), "")} constraint'
                            sess['tab'] = 'ACTIVE'
                            _tag_all(sc)
                        except ValueError as err:
                            sess['notice'] = str(err)
                elif key.startswith('CDEL:'):
                    _, holder, _ = _resolve_owner(context, sess)
                    idx = int(key.split(':')[1])
                    if holder and 0 <= idx < len(holder.constraints):
                        holder.constraints.remove(holder.constraints[idx])
                        _tag_all(sc)
                elif key == 'CON_RELAX_ALL':
                    _, holder, _ = _resolve_owner(context, sess)
                    if holder:
                        for c_item in list(holder.constraints):
                            holder.constraints.remove(c_item)
                        _tag_all(sc)
                elif key == 'CH_ADD_IK':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    bones = _chain_bones(arm)
                    if arm and bones:
                        ik = bones[-1].constraints.new('IK')
                        ik.name = 'Softimage_IK'
                        ik.chain_count = len(bones)
                        if 'eff' in arm.pose.bones:
                            ik.target = arm
                            ik.subtarget = 'eff'
                        _tag_all(sc)
                elif key == 'CH_RESET':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    if arm and arm.pose:
                        for pb in arm.pose.bones:
                            pb.location = (0.0, 0.0, 0.0)
                            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                            pb.rotation_euler = (0.0, 0.0, 0.0)
                            pb.scale = (1.0, 1.0, 1.0)
                        _tag_all(sc)
                elif key == 'CH_KEY_IK':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    eff_pb = arm.pose.bones.get('eff') if (arm and arm.pose) else None
                    if eff_pb:
                        eff_pb.keyframe_insert('location', frame=sc.frame_current, group='eff')
                        _tag_all(sc)
                elif key == 'CH_KEY_FK':
                    arm = sc.objects.get(sess.get('arm_name', ''))
                    for pb in _chain_bones(arm):
                        dp = 'rotation_quaternion' if pb.rotation_mode == 'QUATERNION' else 'rotation_euler'
                        pb.keyframe_insert(dp, frame=sc.frame_current, group=pb.name)
                    _tag_all(sc)
                elif key == 'NC_CREATE':
                    ck = sess.get('chain_kind', '2D')
                    cnt = int(sess.get('count', 3))
                    lng = float(sess.get('length', 3.0))
                    aik = bool(sess.get('add_ik', True))
                    ep = bool(sess.get('enter_pose', True))
                    _close_win(self.win_ptr)
                    def _do_create():
                        wm = bpy.context.window_manager
                        main_w = next((w for w in wm.windows if w.screen and w.screen.get('openxsi_left_toolbar')), wm.windows[0])
                        v3d = next((a for a in main_w.screen.areas if a.type == 'VIEW_3D'), main_w.screen.areas[0])
                        reg = next(r for r in v3d.regions if r.type == 'WINDOW')
                        with bpy.context.temp_override(window=main_w, screen=main_w.screen, area=v3d, region=reg):
                            create_xsi_skeleton_chain(bpy.context, ck, cnt, lng, aik, ep)
                        return None
                    bpy.app.timers.register(_do_create, first_interval=0.02)
                    return {'FINISHED'}

            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


# ---------------------------------------------------------------------------
# Public Open Helpers & Operators
# ---------------------------------------------------------------------------
def _spawn(context, flag, title, width, height, sess_dict):
    import softimage_ppg as ppg
    win, screen = ppg.open_ppg_window(context, flag, title, width, height)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    SESSIONS[wptr] = sess_dict
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rigging_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


def open_constraint_ppg(context, kind='COPY_LOCATION', tab='ADD'):
    obj = context.active_object
    if obj is None:
        return {'CANCELLED'}
    bone_name = ''
    if obj.type == 'ARMATURE' and context.mode == 'POSE' and context.active_pose_bone:
        bone_name = context.active_pose_bone.name
    others = [o for o in context.selected_objects if o != obj]
    if not others:
        others = [o for o in context.scene.objects if o != obj]
    tgt1 = others[0].name if others else ''
    tgt2 = others[1].name if len(others) > 1 else ''
    if kind == 'COPY_TRANSFORMS':
        kind = 'POSE'
    cns_comp = bool(getattr(context.scene, 'openxsi_cns_comp', False))
    lbl = f'{obj.name}.{bone_name}' if bone_name else obj.name
    return _spawn(
        context, CON_FLAG, f'{lbl} : Constraints', 392, 360,
        {
            'kind': 'CONSTRAINT',
            'obj_name': obj.name,
            'bone_name': bone_name,
            'tab': tab,
            'con_kind': kind,
            'target': tgt1,
            'target2': tgt2,
            'subtarget': '',
            'maintain_offset': cns_comp,
            'influence': 1.0,
            'active': True,
            'distance': 2.0,
            'track_axis': 'TRACK_NEGATIVE_Z',
            'up_axis': 'UP_Y',
            'notice': '',
            'popup': None,
            'edit_key': None,
            'edit_buf': '',
        },
    )


def open_chain_ppg(context, arm_obj=None, tab='CHAIN'):
    arm = arm_obj or context.active_object
    if arm is None or arm.type != 'ARMATURE':
        return {'CANCELLED'}
    bones = _chain_bones(arm)
    active_bn = ''
    if context.active_pose_bone and context.active_pose_bone.name in {b.name for b in bones}:
        active_bn = context.active_pose_bone.name
    elif bones:
        active_bn = bones[0].name
    return _spawn(
        context, CHAIN_FLAG, f'{arm.name} : Kinematic Chain', 402, 368,
        {
            'kind': 'CHAIN',
            'arm_name': arm.name,
            'bone_name': active_bn,
            'tab': tab,
            'popup': None,
            'edit_key': None,
            'edit_buf': '',
        },
    )


def open_create_chain_ppg(context, chain_kind='2D'):
    return _spawn(
        context, NEW_CHAIN_FLAG, f'Create {chain_kind} Skeleton Chain', 360, 224,
        {
            'kind': 'NEW_CHAIN',
            'chain_kind': '3D' if str(chain_kind).upper() == '3D' else '2D',
            'count': 3,
            'length': 3.0,
            'add_ik': True,
            'enter_pose': True,
            'popup': None,
            'edit_key': None,
            'edit_buf': '',
        },
    )


class OPENXSI_OT_inspect_chain(bpy.types.Operator):
    bl_idname = 'openxsi.inspect_chain'
    bl_label = 'Inspect Chain Properties'
    bl_description = 'Open Softimage Kinematic Chain & Joint Properties PPG (Ctrl+R)'

    @classmethod
    def poll(cls, context):
        return bool(context.active_object and context.active_object.type == 'ARMATURE')

    def execute(self, context):
        return open_chain_ppg(context, context.active_object)


class OPENXSI_OT_relax_constraints(bpy.types.Operator):
    bl_idname = 'openxsi.relax_constraints'
    bl_label = 'Remove All Constraints (Relax)'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.active_object)

    def execute(self, context):
        obj = context.active_object
        holder = context.active_pose_bone if (obj.type == 'ARMATURE' and context.mode == 'POSE' and context.active_pose_bone) else obj
        count = len(holder.constraints)
        for con in list(holder.constraints):
            holder.constraints.remove(con)
        _tag_all(context.scene)
        self.report({'INFO'}, f'Removed {count} constraint(s) from {holder.name}')
        return {'FINISHED'}


_KEYMAPS = []


def register():
    global DRAW_HANDLE
    bpy.utils.register_class(OPENXSI_OT_rigging_ppg_modal)
    bpy.utils.register_class(OPENXSI_OT_inspect_chain)
    bpy.utils.register_class(OPENXSI_OT_relax_constraints)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_all, (), 'WINDOW', 'POST_PIXEL')
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name, sp in (('3D View', 'VIEW_3D'), ('Pose', 'EMPTY')):
            km = kc.keymaps.get(name) or kc.keymaps.new(name=name, space_type=sp)
            kmi = km.keymap_items.new('openxsi.inspect_chain', 'R', 'PRESS', ctrl=True, head=True)
            _KEYMAPS.append((km, kmi))


def unregister():
    global DRAW_HANDLE
    for km, kmi in _KEYMAPS:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    bpy.utils.unregister_class(OPENXSI_OT_relax_constraints)
    bpy.utils.unregister_class(OPENXSI_OT_inspect_chain)
    bpy.utils.unregister_class(OPENXSI_OT_rigging_ppg_modal)
