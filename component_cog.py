"""Softimage Component COG, Independent Local Components, Uni/Vol Scale, and Reference Frames."""
import math
import bmesh
from mathutils import Vector, Matrix


def _cog_off(c):
    return c.scene.tool_settings.transform_pivot_point == 'INDIVIDUAL_ORIGINS'


def _indep_local(c):
    return bool(getattr(c.scene, 'openxsi_comp_indep_local', False))


def needed(c):
    o = c.active_object
    if not (o and o.type == 'MESH' and o.mode == 'EDIT'):
        return False
    return _cog_off(c)


def islands(bm, selected):
    graph = {i: set() for i in selected}
    for edge in bm.edges:
        if 'VERT' not in bm.select_mode and not edge.select:
            continue
        a, b = (v.index for v in edge.verts)
        if not edge.hide and a in graph and b in graph:
            graph[a].add(b)
            graph[b].add(a)
    result = []
    remaining = set(selected)
    while remaining:
        group = {remaining.pop()}
        pending = list(group)
        while pending:
            for i in graph[pending.pop()] & remaining:
                remaining.remove(i)
                group.add(i)
                pending.append(i)
        result.append(group)
    return result


def individual_groups(bm, selected, mode_flags):
    """Split adjacent selected components into individual per-component vertex sets (Indep Local = ON)."""
    groups = []
    if mode_flags[2]:  # FACE
        for f in bm.faces:
            if f.select and not f.hide:
                g = {v.index for v in f.verts if v.index in selected}
                if g:
                    groups.append((g, f.normal.copy()))
    elif mode_flags[1]:  # EDGE
        for e in bm.edges:
            if e.select and not e.hide:
                g = {v.index for v in e.verts if v.index in selected}
                if g:
                    n = (e.verts[0].normal + e.verts[1].normal)
                    groups.append((g, n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))))
    else:  # VERT
        for v in bm.verts:
            if v.select and not v.hide and v.index in selected:
                groups.append(({v.index}, v.normal.copy()))
    return groups


def _basis_from_normal(obj, normal):
    if normal.length_squared < 1e-12:
        return None
    y = (obj.matrix_world.to_3x3().inverted_safe().transposed() @ normal).normalized()
    up = (obj.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    x = up.cross(y)
    if x.length_squared < 1e-12:
        reference = obj.matrix_world.to_3x3() @ Vector((1, 0, 0))
        x = reference - y * reference.dot(y)
    if x.length_squared < 1e-12:
        return None
    x.normalize()
    z = x.cross(y).normalized()
    x = y.cross(z).normalized()
    return Matrix((x, y, z)).transposed()


def active_frame(c):
    obj = c.active_object
    if not obj or obj.type != 'MESH' or obj.mode != 'EDIT':
        return None
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    selected = {v.index for v in bm.verts if v.select and not v.hide}
    if not selected:
        return None
    groups = islands(bm, selected)
    if not groups:
        return None
    face = bm.faces.active
    seed = face.verts[0].index if face and face.select and not face.hide else min(selected)
    group = next((g for g in groups if seed in g), groups[0])
    pivot = sum((obj.matrix_world @ bm.verts[i].co for i in group), Vector()) / len(group)
    return pivot, __import__('coordinates').component_basis(c, group)


def preview_frames(c, max_frames=96):
    """Return list of (pivot_world, basis_3x3) for Softimage Cluster Reference Frame / Multi-Axes drawing."""
    import coordinates as co
    obj = c.active_object
    if not obj or obj.type != 'MESH' or obj.mode != 'EDIT':
        return []
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    selected = {v.index for v in bm.verts if v.select and not v.hide}
    if not selected:
        return []

    cog_on = not _cog_off(c)
    local_mode = co.orientation_kind(c) == 'LOCAL'
    indep = _indep_local(c)

    # Softimage rule: when COG is ON, it ALWAYS takes precedence -> single cluster reference frame!
    if cog_on or not local_mode or max_frames <= 1:
        pivot = sum((obj.matrix_world @ bm.verts[i].co for i in selected), Vector()) / len(selected)
        b = co.component_basis(c, selected) if local_mode else co.basis(c)
        return [(pivot, b)] if b is not None else []

    if indep:
        out = []
        for g, nrm in individual_groups(bm, selected, c.scene.tool_settings.mesh_select_mode)[:max_frames]:
            pivot = sum((obj.matrix_world @ bm.verts[i].co for i in g), Vector()) / len(g)
            b = _basis_from_normal(obj, nrm) or co.component_basis(c, g)
            if b is not None:
                out.append((pivot, b))
        return out

    out = []
    for g in islands(bm, selected)[:max_frames]:
        pivot = sum((obj.matrix_world @ bm.verts[i].co for i in g), Vector()) / len(g)
        b = co.component_basis(c, g)
        if b is not None:
            out.append((pivot, b))
    return out


def frames(c, records):
    import coordinates as co
    local = co.orientation_kind(c) == 'LOCAL'
    indep = local and _indep_local(c)
    result = []
    for record in records:
        obj, points, weights, selected = record
        if not selected:
            continue
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        bm.normal_update()

        if indep:
            # Softimage Transform Components Independently in Local Mode = ON:
            # Each selected component transforms along its own individual local frame.
            ind_list = individual_groups(bm, selected, c.scene.tool_settings.mesh_select_mode)
            if ind_list:
                for g, nrm in ind_list:
                    pivot = sum((points[k] for k in g), Vector()) / len(g)
                    axes = _basis_from_normal(obj, nrm) or co.component_basis(c, g)
                    if axes is None:
                        axes = obj.matrix_world.to_3x3().normalized() @ co.C
                    scoped = (obj, points, [weights[i] if i in g else 0.0 for i in range(len(weights))], g)
                    result.append((scoped, pivot, axes))
                continue

        groups = islands(bm, selected) if local else [selected]
        # Nearest selected island owns each influenced vertex, avoiding overlapping writes.
        from mathutils.kdtree import KDTree
        tree = KDTree(len(selected))
        for j, group in enumerate(groups):
            for k in group:
                tree.insert(points[k], j)
        tree.balance()
        owners = [tree.find(point)[1] for point in points]
        previous = c.view_layer.objects.active
        try:
            c.view_layer.objects.active = obj
            for j, group in enumerate(groups):
                pivot = sum((points[k] for k in group), Vector()) / len(group) if local else obj.matrix_world.translation.copy()
                axes = co.component_basis(c, group) if local else co.basis(c)
                if axes is None:
                    axes = obj.matrix_world.to_3x3().normalized() @ co.C
                scoped = (obj, points, [w if owners[i] == j else 0.0 for i, w in enumerate(weights)], group)
                result.append((scoped, pivot, axes))
        finally:
            c.view_layer.objects.active = previous
    return result


def scale_matrix(axes, mask, factor, uni=False, vol=False):
    """Build 3x3 scale matrix in world space along `axes`, supporting Softimage Uni & Vol modifiers."""
    f = max(1e-4, float(factor))
    active_idx = [i for i in range(3) if mask[i]]
    if not active_idx:
        return Matrix.Identity(3)
    scales = [1.0, 1.0, 1.0]
    if vol and len(active_idx) in (1, 2):
        # Preserve bounding-box volume: product of all 3 local scales == 1.0
        comp = (1.0 / math.sqrt(f)) if len(active_idx) == 1 else (1.0 / (f * f))
        for i in range(3):
            scales[i] = f if i in active_idx else comp
    else:
        for i in active_idx:
            scales[i] = f
    diag = Matrix.Diagonal((scales[0], scales[1], scales[2]))
    return axes @ diag @ axes.transposed()


def matrix(tool, pivot, axes, mask, amount, uni=False, vol=False):
    active = [axes.col[i] for i in range(3) if mask[i]]
    if tool == 'TRANSLATE':
        return Matrix.Translation(axes @ amount)
    if tool == 'ROTATE':
        if isinstance(amount, tuple):
            angle, relative_axis = amount
            axis = axes @ relative_axis
        else:
            angle = amount
            axis = active[0] if len(active) == 1 else axes.col[1]
        value = Matrix.Rotation(angle, 4, axis)
    else:
        value = scale_matrix(axes, mask, amount, uni=uni, vol=vol).to_4x4()
    return Matrix.Translation(pivot) @ value @ Matrix.Translation(-pivot)


def apply(frames_list, tool, mask, amount, uni=False, vol=False):
    """Apply per-frame transforms cleanly (averaging shared verts when transforming independently)."""
    if not frames_list:
        return
    # Detect whether multiple frames touch overlapping vertices (Indep Local = ON on adjacent faces/edges)
    seen_verts = set()
    has_overlap = False
    for record, _pivot, _axes in frames_list:
        sel = record[3]
        if seen_verts & sel:
            has_overlap = True
            break
        seen_verts |= sel

    if not has_overlap:
        from proportional_transform import apply as deform
        for record, pivot, axes in frames_list:
            deform([record], matrix(tool, pivot, axes, mask, amount, uni=uni, vol=vol))
        return

    # Overlapping adjacent components in Indep Local mode: apply sequentially onto live edit mesh
    # (matches Softimage docs: "each component is transformed separately according to its individual
    # reference frame, one after the other").
    obj_accum = {}
    for record, pivot, axes in frames_list:
        obj, points, weights, sel = record
        m = matrix(tool, pivot, axes, mask, amount, uni=uni, vol=vol)
        acc = obj_accum.setdefault(obj, {})
        for idx in sel:
            w = weights[idx]
            if w <= 0.0:
                continue
            p = points[idx]
            delta = (m @ p - p) * w
            prev_d, cnt = acc.get(idx, (Vector((0, 0, 0)), 0))
            acc[idx] = (prev_d + delta, cnt + 1)
    for obj, acc in obj_accum.items():
        inv = obj.matrix_world.inverted_safe()
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        # Look up initial points from first frame belonging to obj
        pts = next(r[1] for r, _, _ in frames_list if r[0] == obj)
        for idx, (sum_d, cnt) in acc.items():
            bm.verts[idx].co = inv @ (pts[idx] + sum_d / max(1, cnt))
        bmesh.update_edit_mesh(obj.data, loop_triangles=True, destructive=False)
