"""Real point-cache I/O (.pc2, .mdd, .abc) and Softimage Shearing+SRT bake helper."""
from pathlib import Path
import struct
import tempfile
import bpy
from mathutils import Vector


def default_cache_dir():
    blend = bpy.data.filepath
    if blend:
        return str(Path(blend).resolve().parent / 'cache')
    return str(Path(tempfile.gettempdir()) / 'openxsi_cache')


def format_ext(fmt):
    if 'Alembic' in fmt or fmt == 'ABC':
        return '.abc'
    if 'MDD' in fmt or fmt == 'MDD':
        return '.mdd'
    return '.pc2'


def resolve_cache_path(base_dir, name_tpl, obj_name, version, fmt, frame=None):
    base = bpy.path.abspath(base_dir) if base_dir.startswith('//') else base_dir
    if not base:
        base = default_cache_dir()
    name = (name_tpl or '[object]_[version]').replace('[object]', bpy.path.clean_name(obj_name))
    name = name.replace('[version]', (version or 'v01').strip())
    if '[frame]' in name:
        name = name.replace('[frame]', f'{int(frame or 1):04d}')
    ext = format_ext(fmt)
    p = Path(base) / name
    if p.suffix.lower() != ext:
        p = p.with_suffix(ext)
    return str(p)


def decompose_shear(matrix):
    """Extract upper-triangular local shear (xy, xz, yz) via Gram-Schmidt."""
    c0 = Vector((matrix[0][0], matrix[1][0], matrix[2][0]))
    c1 = Vector((matrix[0][1], matrix[1][1], matrix[2][1]))
    c2 = Vector((matrix[0][2], matrix[1][2], matrix[2][2]))
    sx = c0.length
    if sx < 1e-8:
        return (0.0, 0.0, 0.0)
    u0 = c0 / sx
    sh_xy = u0.dot(c1)
    r1 = c1 - u0 * sh_xy
    sy = r1.length
    if sy < 1e-8:
        return (float(sh_xy / sx), 0.0, 0.0)
    u1 = r1 / sy
    sh_xz = u0.dot(c2)
    sh_yz = u1.dot(c2)
    return (float(sh_xy / sx), float(sh_xz / sx), float(sh_yz / sy))


def _iter_obj_fcurves(obj):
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


def bake_shear_and_srt(context, obj, start, end, step=1, interp='BEZIER',
                       paste_keys=False, apply_action=True, delete_action=False, action_name=''):
    """Bake object SRT + Scaling Orientation (Shear) custom properties over [start..end]."""
    sc = context.scene
    s_f, e_f = int(start), int(end)
    step = max(1, int(step))
    if s_f > e_f:
        raise ValueError('Start Frame must be <= End Frame')

    # Sample local shear across frame range BEFORE overwriting animation.
    orig_frame = sc.frame_current
    shear_samples = []
    depsgraph = context.evaluated_depsgraph_get()
    try:
        for f in range(s_f, e_f + 1, step):
            sc.frame_set(f)
            depsgraph.update()
            ev = obj.evaluated_get(depsgraph)
            if ev.parent:
                local_m = ev.parent.matrix_world.inverted_safe() @ ev.matrix_world
            else:
                local_m = ev.matrix_world
            shear_samples.append((f, decompose_shear(local_m)))
    finally:
        sc.frame_set(orig_frame)

    old_act = obj.animation_data.action if obj.animation_data else None
    old_slot = getattr(obj.animation_data, 'action_slot', None) if obj.animation_data else None
    for o in sc.objects:
        o.select_set(o == obj)
    context.view_layer.objects.active = obj

    res = bpy.ops.nla.bake(
        frame_start=s_f, frame_end=e_f, step=step,
        only_selected=True, visual_keying=True,
        clear_constraints=False, clear_parents=False,
        use_current_action=bool(paste_keys),
        bake_types={'OBJECT'}, channel_types={'LOCATION', 'ROTATION', 'SCALE'},
    )
    if res != {'FINISHED'}:
        raise RuntimeError('Plot bake did not complete')

    new_act = obj.animation_data.action if obj.animation_data else None
    if new_act is not None:
        if action_name:
            new_act.name = action_name
        # Keyframe Scaling Orientation (Shear) channels onto the plotted action.
        shear_props = ('xsi_shear_xy', 'xsi_shear_xz', 'xsi_shear_yz')
        for pname in shear_props:
            if pname not in obj:
                obj[pname] = 0.0
                try:
                    obj.id_properties_ui(pname).update(description='Softimage Scaling Orientation (Shear)')
                except (AttributeError, TypeError):
                    pass
        try:
            for f, (sxy, sxz, syz) in shear_samples:
                obj['xsi_shear_xy'] = sxy
                obj['xsi_shear_xz'] = sxz
                obj['xsi_shear_yz'] = syz
                for pname in shear_props:
                    obj.keyframe_insert(data_path=f'["{pname}"]', frame=f, group='Scaling Orientation (Shear)')
        finally:
            sc.frame_set(orig_frame)

        for fc in _iter_obj_fcurves(obj):
            for kp in fc.keyframe_points:
                kp.interpolation = interp
            fc.update()

        if delete_action and not apply_action:
            obj.animation_data.action = old_act
            if old_act and old_slot:
                obj.animation_data.action_slot = old_slot
            bpy.data.actions.remove(new_act)
        elif not apply_action:
            new_act.use_fake_user = True
            obj.animation_data.action = old_act
            if old_act and old_slot:
                obj.animation_data.action_slot = old_slot
    return new_act


def _sample_mesh_vertices(context, obj, start, end, step, global_space):
    sc = context.scene
    orig_frame = sc.frame_current
    frames = list(range(int(start), int(end) + 1, max(1, int(step))))
    if not frames:
        raise ValueError('Empty frame range')
    depsgraph = context.evaluated_depsgraph_get()
    samples = []
    n_verts = None
    try:
        for f in frames:
            sc.frame_set(f)
            depsgraph.update()
            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            try:
                if n_verts is None:
                    n_verts = len(me.vertices)
                elif len(me.vertices) != n_verts:
                    raise ValueError(f'{obj.name}: vertex count changed ({n_verts} -> {len(me.vertices)})')
                mw = ev.matrix_world if global_space else None
                buf = []
                if mw is not None:
                    for v in me.vertices:
                        co = mw @ v.co
                        buf.extend((co.x, co.y, co.z))
                else:
                    for v in me.vertices:
                        buf.extend((v.co.x, v.co.y, v.co.z))
                samples.append(buf)
            finally:
                ev.to_mesh_clear()
    finally:
        sc.frame_set(orig_frame)
    return frames, n_verts or 0, samples


def write_pc2(filepath, frames, n_verts, samples, step=1):
    """Write standard PointCache2 (.pc2) binary file readable by Blender MESH_CACHE."""
    p = Path(filepath)
    p.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack('<12siiffi', b'POINTCACHE2\x00', 1, int(n_verts), float(frames[0]), float(step), len(frames))
    with open(p, 'wb') as fh:
        fh.write(header)
        for buf in samples:
            fh.write(struct.pack(f'<{len(buf)}f', *buf))
    return str(p)


def write_mdd(filepath, frames, n_verts, samples, fps=24.0):
    """Write standard big-endian MDD binary file readable by Blender MESH_CACHE."""
    p = Path(filepath)
    p.parent.mkdir(parents=True, exist_ok=True)
    times = [(f - frames[0]) / max(1.0, float(fps)) for f in frames]
    with open(p, 'wb') as fh:
        fh.write(struct.pack('>ii', len(frames), int(n_verts)))
        fh.write(struct.pack(f'>{len(times)}f', *times))
        for buf in samples:
            fh.write(struct.pack(f'>{len(buf)}f', *buf))
    return str(p)


def dump_cache_header(filepath):
    """Return a concise summary string for .pc2, .mdd, or .abc cache files."""
    p = Path(filepath)
    if not p.is_file():
        return f'Missing: {p.name}'
    ext = p.suffix.lower()
    size_kb = p.stat().st_size / 1024.0
    if ext == '.pc2':
        with open(p, 'rb') as fh:
            data = fh.read(32)
        if len(data) < 32:
            return f'Invalid PC2 ({len(data)} bytes)'
        sig, ver, nverts, start, rate, nsamples = struct.unpack('<12siiffi', data)
        sig_s = sig.split(b'\x00', 1)[0].decode('ascii', errors='ignore')
        return f'{sig_s} v{ver} | {nverts} pts | {nsamples} frames | start={start:g} step={rate:g} | {size_kb:.1f} KB'
    if ext == '.mdd':
        with open(p, 'rb') as fh:
            data = fh.read(8)
        if len(data) < 8:
            return f'Invalid MDD ({len(data)} bytes)'
        nframes, nverts = struct.unpack('>ii', data)
        return f'MDD | {nverts} pts | {nframes} frames | {size_kb:.1f} KB'
    return f'{p.name} ({ext or "file"}) | {size_kb:.1f} KB'


def write_cache_objects(context, obj_names, base_dir, name_tpl, version, fmt, start, end, step=1, global_space=False):
    """Write real point cache files for the listed mesh objects."""
    sc = context.scene
    ext = format_ext(fmt)
    objs = [sc.objects.get(n) for n in obj_names]
    objs = [o for o in objs if o is not None and o.type == 'MESH']
    if not objs:
        raise ValueError('Add at least one mesh object to Objects List')
    s_f, e_f, stp = int(start), int(end), max(1, int(step))
    if s_f > e_f:
        raise ValueError('Start Frame must be <= End Frame')

    written = []
    if ext == '.abc':
        for o in sc.objects:
            o.select_set(o in objs)
        context.view_layer.objects.active = objs[0]
        target = resolve_cache_path(base_dir, name_tpl, objs[0].name if len(objs) == 1 else 'scene', version, fmt, s_f)
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        res = bpy.ops.wm.alembic_export(
            filepath=target, start=s_f, end=e_f,
            selected=True, as_background_job=False,
        )
        if res != {'FINISHED'}:
            raise RuntimeError('Alembic export did not complete')
        written.append(target)
        return written

    fps = float(sc.render.fps) / max(0.001, float(sc.render.fps_base or 1.0))
    for obj in objs:
        frames, n_verts, samples = _sample_mesh_vertices(context, obj, s_f, e_f, stp, bool(global_space))
        out = resolve_cache_path(base_dir, name_tpl, obj.name, version, fmt, s_f)
        if ext == '.mdd':
            written.append(write_mdd(out, frames, n_verts, samples, fps=fps))
        else:
            written.append(write_pc2(out, frames, n_verts, samples, step=stp))
    return written


def apply_cache_to_objects(context, cache_paths, obj_names, reset_transforms=False, start_frame=1):
    """Apply .pc2/.mdd via MESH_CACHE modifier or import .abc via Alembic."""
    sc = context.scene
    valid_paths = [p for p in cache_paths if p and Path(bpy.path.abspath(p)).is_file()]
    if not valid_paths:
        raise ValueError('No valid cache files in Cache List')
    applied = []
    abc_paths = [p for p in valid_paths if Path(p).suffix.lower() == '.abc']
    pc_paths = [p for p in valid_paths if Path(p).suffix.lower() in {'.pc2', '.mdd'}]

    for p in abc_paths:
        res = bpy.ops.wm.alembic_import(filepath=bpy.path.abspath(p), as_background_job=False)
        if res == {'FINISHED'}:
            applied.append(Path(p).name)

    if pc_paths:
        targets = [sc.objects.get(n) for n in obj_names]
        targets = [o for o in targets if o is not None and o.type == 'MESH']
        if not targets:
            raise ValueError('Add at least one mesh to Apply to Objects')
        for i, obj in enumerate(targets):
            cpath = bpy.path.abspath(pc_paths[min(i, len(pc_paths) - 1)])
            ext = Path(cpath).suffix.lower()
            if reset_transforms:
                obj.location = (0.0, 0.0, 0.0)
                obj.rotation_euler = (0.0, 0.0, 0.0)
                obj.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                obj.scale = (1.0, 1.0, 1.0)
            mod = next((m for m in obj.modifiers if m.type == 'MESH_CACHE' and m.name.startswith('OpenXSI Cache')), None)
            if mod is None:
                mod = obj.modifiers.new('OpenXSI Cache', 'MESH_CACHE')
            mod.cache_format = 'MDD' if ext == '.mdd' else 'PC2'
            mod.filepath = cpath
            mod.frame_start = float(start_frame)
            mod.deform_mode = 'OVERWRITE'
            applied.append(obj.name)
    return applied


def scene_cache_entries(context):
    """Collect all objects carrying a MESH_CACHE modifier or Alembic cache constraint."""
    entries = []
    for obj in context.scene.objects:
        for mod in obj.modifiers:
            if mod.type == 'MESH_CACHE':
                raw = mod.filepath or ''
                res = bpy.path.abspath(raw) if raw else ''
                valid = bool(res and Path(res).is_file())
                entries.append((obj.name, mod.name, raw, res, valid))
    return entries
