"""Build a separate Blender scene from the Softimage worker's FBX output."""
import json
import os
from pathlib import Path
import bpy,sys
HERE=Path(__file__).resolve().parent
BASE=HERE/'base'
sys.path.insert(0,str(BASE));sys.path.insert(0,str(HERE))
import scn_materials
from math import pi
import re
from xml.etree import ElementTree
from mathutils import Matrix


def camera_interests(camera):
    if camera.parent is None:
        return []
    return [obj for obj in camera.parent.children if obj.type == 'EMPTY'
            and re.fullmatch(r'Camera_Interest\d*(?:\.\d+)?', obj.name)]


def prepare_cameras(scene, source):
    cameras = [obj for obj in scene.objects if obj.type == 'CAMERA']
    try:
        toc = ElementTree.parse(source.with_suffix('.scntoc'))
        current = toc.findtext(".//Param[@name='Passes.current']", '')
        for render_pass in toc.findall('./Passes/Pass'):
            if current == 'Passes.' + render_pass.get('name', ''):
                camera = scene.objects.get(render_pass.findtext('Camera', '').strip())
                if camera in cameras:
                    scene.camera = camera
                break
    except (OSError, ElementTree.ParseError):
        pass
    if scene.camera is None and cameras:
        scene.camera = cameras[0]

    # Keep hidden rig controls out of view without disabling their transforms.
    rig = set(cameras)
    for camera in cameras:
        rig.update(camera_interests(camera))
        parent = camera.parent
        while parent:
            rig.add(parent)
            parent = parent.parent
    hidden = [obj for obj in rig if obj.hide_viewport]
    for obj in hidden:
        obj.hide_viewport = False
    bpy.context.view_layer.update()
    return hidden


def repair_camera_axes(scene):
    """Correct sideways FBX cameras when a Softimage interest verifies the axis."""
    for camera in scene.objects:
        if camera.type != 'CAMERA' or camera.parent is None or camera.animation_data or camera.constraints:
            continue
        interests = camera_interests(camera)
        if len(interests) != 1:
            continue
        direction = interests[0].matrix_world.translation - camera.matrix_world.translation
        if not direction.length_squared:
            continue
        direction.normalize()
        rotation = camera.matrix_world.to_quaternion()
        right, _, backward = rotation.to_matrix().col
        sideways = direction.dot(right)
        if abs(sideways) > .995 and abs(direction.dot(backward)) < .05:
            angle = -pi / 2 if sideways > 0 else pi / 2
            camera.matrix_basis = camera.matrix_basis @ Matrix.Rotation(angle, 4, 'Y')
            print('Corrected Softimage camera axis:', camera.name, flush=True)
    bpy.context.view_layer.update()

bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for material in list(bpy.data.materials):
    if material.users == 0:
        bpy.data.materials.remove(material)
result = bpy.ops.wm.fbx_import(filepath=os.environ['OPENXSI_SCN_FBX'], global_scale=100.0, anim_offset=0.0)
if result != {'FINISHED'} or not bpy.context.scene.objects:
    raise RuntimeError('FBX import did not produce a scene')
scene = bpy.context.scene
scene.world = None
source = Path(os.environ['OPENXSI_SCN_SOURCE'])
hidden_rig_objects = prepare_cameras(scene, source)
repair_camera_axes(scene)
for obj in hidden_rig_objects:
    for layer in scene.view_layers:
        if obj.name in layer.objects:
            obj.hide_set(True, view_layer=layer)
scn_materials.restore(scene, os.environ['OPENXSI_SCN_FBX'], source)
try:
    import material_manager as _mm_pre
    _merged_pre = _mm_pre.consolidate_imported_materials(scene)
    if _merged_pre:
        print('OPENXSI CONSOLIDATED MATERIALS:', _merged_pre, flush=True)
except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
    print('OPENXSI PRE-PASS CONSOLIDATION UNAVAILABLE: ' + str(error), flush=True)
scn_materials.snapshot_base_materials(scene)
# Configure Cycles denoiser & direct subsample clamp to match Redshift 3.0.67 defaults on every .scn import
try:
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.cycles.sample_clamp_direct = 16.0
    scene.cycles.sample_clamp_indirect = 10.0
except (AttributeError, TypeError, ValueError):
    pass
scene['openxsi_softimage_source'] = str(source)
try:
    import json
    metadata_path = Path(os.environ['OPENXSI_SCN_FBX'] + '.json')
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    scene['openxsi_source_hierarchy'] = json.dumps(metadata.get('hierarchy', []))
    if 'mixer' in metadata:
        scene['openxsi_source_mixer'] = json.dumps(metadata['mixer'])
except (OSError, ValueError):
    pass
target = Path(os.environ['OPENXSI_SCN_BLEND'])
pass_receipt = Path(os.environ['OPENXSI_SCN_FBX'] + '.passes.json')
if pass_receipt.is_file():
    import json
    record = json.loads(pass_receipt.read_text(encoding='utf-8'))
    if record.get('passed') and record.get('passes'):
        import native_pass_import
        import pass_manager
        pass_manager.register()
        scene.render.engine = 'CYCLES'
        names = native_pass_import.restore(scene, record, target.parent / 'renders', automatic=True)
        print('OPENXSI PASSES: ' + ', '.join(names), flush=True)
    else:
        print('OPENXSI PASS CAPTURE UNAVAILABLE: ' + record.get('error', 'No native pass records'), flush=True)

def _resolve_rotoscope_path(raw_path, source):
    if not raw_path:
        return None
    return scn_materials.resolve_media_path(raw_path, source)


def _convert_rotoscope_to_png(img, img_path, out_dir):
    """Convert PSD / float TIFF / EXR rotoscopes to an 8-bit sRGB PNG without double-gamma."""
    out_png = out_dir / (img_path.stem + '_roto.png')
    ext = img_path.suffix.lower()
    # Blender 5.3 loads Photoshop PSD float pixels with sRGB values tagged as Linear Rec.709;
    # saving with Raw preserves exact sRGB bytes (matching Softimage) without double-gamma.
    # True scene-linear HDR formats (.exr/.hdr) still need Standard linear->sRGB encoding.
    save_vt = 'Raw' if ext == '.psd' else 'Standard'
    scene = bpy.context.scene
    prev_vt = scene.view_settings.view_transform
    prev_look = scene.view_settings.look
    prev_exp = scene.view_settings.exposure
    prev_gamma = scene.view_settings.gamma
    prev_fmt = scene.render.image_settings.file_format
    prev_mode = scene.render.image_settings.color_mode
    prev_depth = scene.render.image_settings.color_depth
    try:
        has_alpha = False
        if img.channels >= 4:
            import numpy as np
            buf = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(buf)
            has_alpha = bool(np.any(buf[3::4] < 0.999))
        scene.view_settings.view_transform = save_vt
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = 0.0
        scene.view_settings.gamma = 1.0
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGBA' if has_alpha else 'RGB'
        scene.render.image_settings.color_depth = '8'
        img.save_render(str(out_png), scene=scene)
    finally:
        scene.view_settings.view_transform = prev_vt
        scene.view_settings.look = prev_look
        scene.view_settings.exposure = prev_exp
        scene.view_settings.gamma = prev_gamma
        scene.render.image_settings.file_format = prev_fmt
        scene.render.image_settings.color_mode = prev_mode
        scene.render.image_settings.color_depth = prev_depth
    if out_png.is_file() and out_png.stat().st_size > 0:
        png_img = bpy.data.images.load(str(out_png), check_existing=False)
        png_img.colorspace_settings.name = 'sRGB'
        bpy.data.images.remove(img)
        return png_img, out_png
    return img, img_path


def _apply_camera_rotoscope(cam, roto, source):
    raw_path = roto.get('file_path', '')
    img_path = _resolve_rotoscope_path(raw_path, source)
    if img_path is None:
        print('OPENXSI ROTOSCOPE FILE NOT FOUND:', raw_path, flush=True)
        return False
    img = bpy.data.images.load(str(img_path), check_existing=True)
    ext = img_path.suffix.lower()
    if ext in {'.mov', '.mp4', '.avi', '.mkv', '.webm', '.mpg', '.mpeg', '.wmv'}:
        img.source = 'MOVIE'
    elif img.source == 'FILE' and min(img.size) > 0:
        if ext in {'.psd', '.tif', '.tiff', '.exr'} or (img.is_float and img.depth > 32):
            try:
                out_dir = Path(os.environ['OPENXSI_SCN_BLEND']).parent if 'OPENXSI_SCN_BLEND' in os.environ else img_path.parent
                img, img_path = _convert_rotoscope_to_png(img, img_path, out_dir)
                print('OPENXSI ROTOSCOPE CONVERTED TO PNG:', img_path.name, flush=True)
            except (OSError, RuntimeError) as err:
                print('OPENXSI ROTOSCOPE PNG CONVERT SKIPPED:', err, flush=True)
        try:
            img.pack()
        except RuntimeError:
            pass
    bg = cam.data.background_images.new()
    bg.source = 'IMAGE'
    bg.image = img
    bg.display_depth = 'BACK'
    bg.use_camera_clip = False
    placement = int(roto.get('placement', 0) or 0)
    bg.frame_method = {0: 'FIT', 1: 'CROP', 2: 'STRETCH'}.get(placement, 'FIT')
    bg.alpha = 1.0
    bg.scale = float(roto.get('scale', 1.0) or 1.0)
    enabled = bool(roto.get('enabled', True))
    bg.show_background_image = enabled
    cam.data.show_background_images = enabled
    cam['openxsi_rotoscope_source'] = str(img_path)
    print('OPENXSI ROTOSCOPE RESTORED:', cam.name, '->', img_path.name, flush=True)
    return True


def _get_or_create_rot_fcurve(obj, axis):
    from bpy_extras import anim_utils
    adt = obj.animation_data or obj.animation_data_create()
    if adt.action is None:
        adt.action = bpy.data.actions.new(obj.name + '_Action')
    action = adt.action
    if hasattr(action, 'layers'):
        slot = adt.action_slot
        if slot is None:
            slot = action.slots.new(id_type='OBJECT', name=obj.name)
            adt.action_slot = slot
        bag = anim_utils.action_ensure_channelbag_for_slot(action, slot)
        fc = bag.fcurves.find('rotation_euler', index=axis)
        if fc is None:
            fc = bag.fcurves.new('rotation_euler', index=axis)
        return fc
    fc = action.fcurves.find('rotation_euler', index=axis)
    if fc is None:
        fc = action.fcurves.new('rotation_euler', index=axis)
    return fc


def _get_or_create_pose_fcurve(obj, data_path, axis):
    from bpy_extras import anim_utils
    adt = obj.animation_data or obj.animation_data_create()
    if adt.action is None:
        adt.action = bpy.data.actions.new(obj.name + '_Action')
    action = adt.action
    if hasattr(action, 'layers'):
        slot = adt.action_slot
        if slot is None:
            slot = action.slots.new(id_type='OBJECT', name=obj.name)
            adt.action_slot = slot
        bag = anim_utils.action_ensure_channelbag_for_slot(action, slot)
        fc = bag.fcurves.find(data_path, index=axis)
        if fc is None:
            fc = bag.fcurves.new(data_path, index=axis)
        return fc
    fc = action.fcurves.find(data_path, index=axis)
    if fc is None:
        fc = action.fcurves.new(data_path, index=axis)
    return fc


def _ensure_xsi_bone_widgets():
    """Shared Softimage +X bone prism & effector star helper meshes."""
    import xsi_bone_widgets
    return xsi_bone_widgets.ensure_xsi_bone_widgets()


def restore_native_skeletons(scene, skel_json_path):
    """Bake Softimage's exact solved IK/constraint bone world matrices onto matching Blender pose bones."""
    path = Path(skel_json_path)
    if not path.is_file():
        return 0
    payload = json.loads(path.read_text(encoding='utf-8'))
    if payload.get('matrix_space') != 'Softimage world':
        raise ValueError('Unsupported skeleton capture matrix_space: ' + repr(payload.get('matrix_space')))
    frames = [int(f) for f in (payload.get('frames') or [])]
    chains = payload.get('chains') or []
    if not frames or not chains:
        return 0

    axis = Matrix.Rotation(pi / 2.0, 4, 'X')
    def _xsi_mat(raw):
        return axis @ Matrix([raw[i:i + 4] for i in range(0, 16, 4)]).transposed()

    def _find_arm(entry):
        fn = entry.get('full_name', '')
        nm = entry.get('name', '')
        for cand in (fn.replace('.', ':'), nm, fn.split('.')[-1] if fn else ''):
            if not cand:
                continue
            obj = scene.objects.get(cand)
            if obj is not None and obj.type == 'ARMATURE':
                return obj
        return None

    def _find_pb(arm, node):
        fn = node.get('full_name', '')
        nm = node.get('name', '')
        for cand in (fn.replace('.', ':'), nm, fn.split('.')[-1] if fn else ''):
            if cand and cand in arm.pose.bones:
                return arm.pose.bones[cand]
        return None

    # Resolve all matched armatures. Blender's wm.fbx_import preserves Softimage's exact
    # bone axes (Q = I on root bones), so we drive each pose bone directly from M_xsi(f)
    # without inheriting FBX's broken pre-IK frame-1 offset.
    ref_frame = frames[0]
    scene.frame_set(ref_frame)
    bpy.context.view_layer.update()

    matched = []
    for ch in chains:
        arm = _find_arm(ch)
        if arm is None or arm.pose is None:
            continue
        bone_entries = []
        for node in ch.get('nodes') or []:
            pb = _find_pb(arm, node)
            samples = node.get('samples') or []
            if pb is None or len(samples) != len(frames):
                continue
            pb.rotation_mode = 'QUATERNION'
            b = pb.bone
            rest_rel = (b.parent.matrix_local.inverted_safe() @ b.matrix_local) if b.parent else b.matrix_local.copy()
            bone_entries.append({
                'pb': pb,
                'name': pb.name,
                'role': node.get('role', 'BONE'),
                'parent_name': pb.parent.name if pb.parent else None,
                'samples': samples,
                'rest_rel_inv': rest_rel.inverted_safe(),
                'prev_quat': None,
                'locs': [],
                'quats': [],
                'scls': [],
            })
        if bone_entries:
            matched.append((arm, bone_entries))

    if not matched:
        return 0

    # Sample arm.matrix_world once per frame and compute exact closed-form pose_bone matrix_basis.
    for fi, f in enumerate(frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        for arm, bone_entries in matched:
            arm_mw_inv = arm.matrix_world.inverted_safe()
            targets_arm = {}
            for be in bone_entries:
                m_target_w = _xsi_mat(be['samples'][fi])
                m_target_a = arm_mw_inv @ m_target_w
                targets_arm[be['name']] = m_target_a
                parent_a = targets_arm.get(be['parent_name']) if be['parent_name'] else None
                if parent_a is not None:
                    m_pose_local = parent_a.inverted_safe() @ m_target_a
                else:
                    m_pose_local = m_target_a
                m_basis = be['rest_rel_inv'] @ m_pose_local
                loc, quat, scl = m_basis.decompose()
                if be['prev_quat'] is not None:
                    quat.make_compatible(be['prev_quat'])
                be['prev_quat'] = quat.copy()
                be['locs'].append(tuple(loc))
                be['quats'].append(tuple(quat))
                be['scls'].append(tuple(scl))

    # Write linear/bezier FCurves directly in bulk (fast & exact per-frame evaluation).
    n_keys = len(frames)
    restored_chains = 0
    for arm, bone_entries in matched:
        arm.animation_data_clear()
        for be in bone_entries:
            bname = be['name'].replace('"', '\\"')
            loc_path = f'pose.bones["{bname}"].location'
            quat_path = f'pose.bones["{bname}"].rotation_quaternion'
            scl_path = f'pose.bones["{bname}"].scale'
            for ax in range(3):
                fc = _get_or_create_pose_fcurve(arm, loc_path, ax)
                fc.keyframe_points.clear()
                fc.keyframe_points.add(n_keys)
                for kp, f, val in zip(fc.keyframe_points, frames, be['locs']):
                    kp.co = (float(f), float(val[ax]))
                    kp.interpolation = 'LINEAR'
                fc.update()
            for ax in range(4):
                fc = _get_or_create_pose_fcurve(arm, quat_path, ax)
                fc.keyframe_points.clear()
                fc.keyframe_points.add(n_keys)
                for kp, f, val in zip(fc.keyframe_points, frames, be['quats']):
                    kp.co = (float(f), float(val[ax]))
                    kp.interpolation = 'LINEAR'
                fc.update()
            # Only write scale curves if scale deviates meaningfully from (1, 1, 1).
            if any(abs(s[ax] - 1.0) > 1e-4 for s in be['scls'] for ax in range(3)):
                for ax in range(3):
                    fc = _get_or_create_pose_fcurve(arm, scl_path, ax)
                    fc.keyframe_points.clear()
                    fc.keyframe_points.add(n_keys)
                    for kp, f, val in zip(fc.keyframe_points, frames, be['scls']):
                        kp.co = (float(f), float(val[ax]))
                        kp.interpolation = 'LINEAR'
                    fc.update()
        # Replace Blender's sideways FBX bone wedges and giant phantom effector tail bones
        # with exact Softimage +X bone prisms and compact tip-star effectors (zero rest-pose change).
        bone_shape, eff_shape = _ensure_xsi_bone_widgets()
        if hasattr(arm.data, 'show_bone_colors'):
            arm.data.show_bone_colors = True
        for idx, be in enumerate(bone_entries):
            pb = be['pb']
            pb.use_custom_shape_bone_size = False
            if be.get('role') == 'EFF':
                pb.custom_shape = eff_shape
                pb.custom_shape_scale_xyz = (0.24, 0.24, 0.24)
                if hasattr(pb, 'color'):
                    pb.color.palette = 'CUSTOM'
                    pb.color.custom.normal = (0.35, 0.90, 0.85)
                    pb.color.custom.select = (1.0, 1.0, 1.0)
                    pb.color.custom.active = (1.0, 1.0, 1.0)
            else:
                pb.custom_shape = bone_shape
                blen = float(pb.bone.length)
                if idx + 1 < len(bone_entries):
                    m0 = _xsi_mat(be['samples'][0])
                    m1 = _xsi_mat(bone_entries[idx + 1]['samples'][0])
                    local_dist = (m0.inverted_safe() @ m1).translation.length
                    if local_dist > 1e-4:
                        blen = local_dist
                thick = max(0.35, min(1.8, blen * 0.65))
                pb.custom_shape_scale_xyz = (blen, thick, thick)
                if hasattr(pb, 'color'):
                    pb.color.palette = 'CUSTOM'
                    pb.color.custom.normal = (0.85, 0.16, 0.78)
                    pb.color.custom.select = (1.0, 1.0, 1.0)
                    pb.color.custom.active = (1.0, 1.0, 1.0)
        restored_chains += 1
        print(f"OPENXSI SKELETON RESTORED: {arm.name} ({len(bone_entries)} bones, {n_keys} frames)", flush=True)

    scene.frame_set(ref_frame)
    bpy.context.view_layer.update()
    return restored_chains


def restore_native_rotations(scene, anim_json_path):
    """Restore unwrapped Softimage local rotation FCurves & extrapolation dropped by FBX."""
    import math
    path = Path(anim_json_path)
    if not path.is_file():
        return 0
    payload = json.loads(path.read_text(encoding='utf-8'))
    f_in = payload.get('frame_in')
    f_out = payload.get('frame_out')
    fps = payload.get('fps')
    if isinstance(f_in, (int, float)) and isinstance(f_out, (int, float)) and f_out >= f_in:
        scene.frame_start = int(round(f_in))
        scene.frame_end = int(round(f_out))
    if isinstance(fps, (int, float)) and fps > 0:
        scene.render.fps = int(round(fps))

    restored = 0
    for entry in payload.get('objects', []):
        full_name = entry.get('full_name', '')
        name = entry.get('name', '')
        obj = (
            scene.objects.get(full_name.replace('.', ':'))
            or scene.objects.get(name)
            or scene.objects.get(full_name.split('.')[-1] if full_name else '')
        )
        if obj is None or obj.type == 'CAMERA':
            continue
        if obj.rotation_mode in {'QUATERNION', 'AXIS_ANGLE'}:
            obj.rotation_mode = 'XYZ'
        for curve in entry.get('curves', []):
            keys = curve.get('keys') or []
            if not keys:
                continue
            axis = int(curve['axis'])
            fc = _get_or_create_rot_fcurve(obj, axis)
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(keys))
            for kp, k in zip(fc.keyframe_points, keys):
                fx = float(k['frame'])
                vy = float(k['value_deg'])
                kp.co = (fx, math.radians(vy))
                kp.interpolation = k.get('interpolation', 'BEZIER')
                if kp.interpolation == 'BEZIER':
                    ltan = k.get('ltan')
                    rtan = k.get('rtan')
                    if ltan and rtan and len(ltan) == 2 and len(rtan) == 2:
                        kp.handle_left_type = 'FREE'
                        kp.handle_right_type = 'FREE'
                        kp.handle_left = (fx + float(ltan[0]), math.radians(vy + float(ltan[1])))
                        kp.handle_right = (fx + float(rtan[0]), math.radians(vy + float(rtan[1])))
                    else:
                        kp.handle_left_type = 'AUTO_CLAMPED'
                        kp.handle_right_type = 'AUTO_CLAMPED'
            fc.extrapolation = curve.get('extrapolation', 'CONSTANT')
            fc.update()
            restored += 1
            print(
                f"OPENXSI ROTATION RESTORED: {obj.name}[{axis}] "
                f"({len(keys)} keys, extrap={fc.extrapolation})",
                flush=True,
            )
    if restored:
        scene.frame_set(scene.frame_current)
        bpy.context.view_layer.update()
    return restored


def apply_shadow_catcher_partitions(scene, pass_receipt_path):
    """Apply Softimage Redshift_Matte_Parameters (object -> partition -> pass override) and fallback shadow-catcher partitions."""
    path = Path(pass_receipt_path)
    if not path.is_file():
        return 0
    import redshift_cycles
    record = json.loads(path.read_text(encoding='utf-8'))
    obj_props = record.get('object_properties', {})
    marked = 0
    handled = set()
    keywords = ('shadow_catcher', 'shadowcatcher', 'matte')
    passes = record.get('passes', [])
    active_pass = None
    cur_name = str(record.get('current', '')).split('.')[-1]
    if cur_name:
        active_pass = next((p for p in passes if p.get('name') == cur_name), None)
    if active_pass is None and passes:
        active_pass = passes[0]

    candidates = set(obj_props.keys())
    if active_pass:
        for part in active_pass.get('partitions', []):
            candidates.update(part.get('members', []))
    for obj_name in sorted(candidates):
        obj = scene.objects.get(obj_name)
        if obj is None or obj.type != 'MESH':
            continue
        mparams = redshift_cycles.resolve_matte_parameters(active_pass, obj_name, obj_props)
        if mparams is not None:
            if redshift_cycles.apply_matte_parameters(scene, obj, mparams):
                handled.add(obj_name)
                marked += 1
                print(f'OPENXSI REDSHIFT MATTE: {obj.name} matte={redshift_cycles._mp(mparams, "MatteEnable")} shadow={redshift_cycles._mp(mparams, "MatteShadowEnable")} refl={redshift_cycles._mp(mparams, "MatteReflectionScale")}', flush=True)

    for pdata in passes:
        for part in pdata.get('partitions', []):
            pname = str(part.get('name', '')).lower()
            if not any(k in pname for k in keywords):
                continue
            for member in part.get('members', []):
                if member in handled:
                    continue
                obj = scene.objects.get(member)
                if obj is None or obj.type != 'MESH':
                    continue
                if hasattr(obj, 'is_shadow_catcher'):
                    obj.is_shadow_catcher = True
                obj['openxsi_shadow_catcher'] = True
                marked += 1
                print(f'OPENXSI SHADOW CATCHER: {obj.name} (from partition {part.get("name")})', flush=True)
    return marked


def restore_native_cameras(scene, cameras_json_path, source=None):
    """Restore static or animated cameras from Softimage world-space capture."""
    path = Path(cameras_json_path)
    if not path.is_file():
        return 0
    payload = json.loads(path.read_text(encoding='utf-8'))
    if payload.get('matrix_space') != 'Softimage world':
        raise ValueError('Unsupported camera capture matrix_space: ' + repr(payload.get('matrix_space')))
    axis = Matrix.Rotation(pi / 2.0, 4, 'X')
    restored = 0
    for entry in payload.get('cameras', []):
        samples = entry.get('samples') or []
        if not samples:
            continue
        name = entry.get('name', '')
        full_name = entry.get('full_name', '')
        cam = scene.objects.get(name)
        if cam is None or cam.type != 'CAMERA':
            short_name = full_name.split('.')[-1] if full_name else ''
            cam = scene.objects.get(short_name) if short_name else None
        if cam is None or cam.type != 'CAMERA':
            continue
        cam.animation_data_clear()
        for con in list(cam.constraints):
            cam.constraints.remove(con)
        cam.parent = None
        cam.rotation_mode = 'QUATERNION'
        if not entry.get('animated') or len(samples) == 1:
            raw = samples[0]['matrix']
            if len(raw) != 16:
                raise ValueError(f'Invalid camera matrix length for {cam.name}: {len(raw)}')
            matrix = axis @ Matrix([raw[i:i + 4] for i in range(0, 16, 4)]).transposed()
            location, rotation, scale = matrix.decompose()
            cam.location, cam.rotation_quaternion, cam.scale = location, rotation, scale
        else:
            prev_quat = None
            for row in samples:
                raw = row['matrix']
                if len(raw) != 16:
                    raise ValueError(f'Invalid camera matrix length for {cam.name} at frame {row.get("frame")}: {len(raw)}')
                matrix = axis @ Matrix([raw[i:i + 4] for i in range(0, 16, 4)]).transposed()
                location, rotation, scale = matrix.decompose()
                if prev_quat is not None:
                    rotation.make_compatible(prev_quat)
                prev_quat = rotation.copy()
                cam.location, cam.rotation_quaternion, cam.scale = location, rotation, scale
                for channel in ('location', 'rotation_quaternion', 'scale'):
                    cam.keyframe_insert(channel, frame=row['frame'])
        roto = entry.get('rotoscope')
        if roto:
            try:
                _apply_camera_rotoscope(cam, roto, source)
            except (OSError, RuntimeError, ValueError, TypeError) as err:
                print('OPENXSI ROTOSCOPE RESTORE UNAVAILABLE:', cam.name, err, flush=True)
        cam['openxsi_native_camera'] = True
        restored += 1
    if restored:
        scene['openxsi_imported_camera'] = True
        scene.frame_set(scene.frame_current)
        bpy.context.view_layer.update()
    return restored


import scn_fabric_shaver
shaver_restored = scn_fabric_shaver.restore(scene, source)
if shaver_restored:
    if hasattr(scene, 'openxsi_passes') and scene.openxsi_passes.get('cutaway_clean'):
        scene.openxsi_pass_active = 'cutaway_clean'
        pass_manager.apply(scene)
    import scn_fabric_shaver_look
    # Legacy Cycles demo look override disabled: preserve authentic imported Softimage/Redshift materials.
    scene.frame_set(250)
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
if not shaver_restored:
    try:
        cameras_restored = restore_native_cameras(scene, os.environ['OPENXSI_SCN_FBX'] + '.cameras.json', source=source)
        if cameras_restored:
            print('OPENXSI NATIVE CAMERAS RESTORED:', cameras_restored, flush=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('OPENXSI CAMERA RESTORE UNAVAILABLE: ' + str(error), flush=True)
    try:
        rotations_restored = restore_native_rotations(scene, os.environ['OPENXSI_SCN_FBX'] + '.anim.json')
        if rotations_restored:
            print('OPENXSI NATIVE ROTATIONS RESTORED:', rotations_restored, flush=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('OPENXSI ROTATION RESTORE UNAVAILABLE: ' + str(error), flush=True)
    try:
        skeletons_restored = restore_native_skeletons(scene, os.environ['OPENXSI_SCN_FBX'] + '.skel.json')
        if skeletons_restored:
            print('OPENXSI NATIVE SKELETONS RESTORED:', skeletons_restored, flush=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('OPENXSI SKELETON RESTORE UNAVAILABLE: ' + str(error), flush=True)
try:
    apply_shadow_catcher_partitions(scene, os.environ['OPENXSI_SCN_FBX'] + '.passes.json')
except (OSError, ValueError, KeyError, TypeError) as error:
    print('OPENXSI SHADOW CATCHER CHECK UNAVAILABLE: ' + str(error), flush=True)
import scn_lights
scn_lights.restore(scene)
try:
    import material_manager as _mm_imp
    _merged_m = _mm_imp.consolidate_imported_materials(scene)
    if _merged_m:
        print('OPENXSI CONSOLIDATED REDSHIFT MATERIALS:', _merged_m, flush=True)
except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
    print('OPENXSI MATERIAL CONSOLIDATION UNAVAILABLE: ' + str(error), flush=True)
try:
    scn_materials.apply_pass_materials(scene)
except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
    print('OPENXSI PASS MATERIALS UNAVAILABLE: ' + str(error), flush=True)
try:
    import redshift_mesh_ppg
    _rs_mesh_n = redshift_mesh_ppg.apply_scene_mesh_parameters(scene)
    if _rs_mesh_n:
        print('OPENXSI REDSHIFT MESH PARAMS APPLIED:', _rs_mesh_n, flush=True)
except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
    print('OPENXSI REDSHIFT MESH PARAMS UNAVAILABLE: ' + str(error), flush=True)
import scn_ice_cache
import scn_fabric_particles
procedural_particles = False
try:
    # An explicitly supplied scene-adjacent cache takes precedence over the approximation.
    adjacent = source.with_suffix('.ice-cache')
    explicit_cache = any(adjacent.glob('pointcloud_AnimTake1_*.icecache'))
    if not explicit_cache:
        procedural_particles = scn_fabric_particles.restore(scene, source)
    if procedural_particles:
        scene['openxsi_ice_procedural'] = 'Fabric Shaver particles rebuilt from the imported emitter animation.'
    else:
        scn_ice_cache.restore(scene, source)
except (AssertionError, OSError, ValueError, scn_ice_cache.struct.error) as error:
    scene['openxsi_ice_cache_error'] = str(error)
    print('OPENXSI ICE CACHE UNAVAILABLE: ' + str(error), flush=True)

ice_inventory = Path(os.environ['OPENXSI_SCN_FBX'] + '.ice.json')
if ice_inventory.is_file():
    try:
        trees = json.loads(ice_inventory.read_text(encoding='utf-8'))
        native_graphs = [row for row in trees if 'root' in row and 'nodes' in row]
        if native_graphs:
            scene['openxsi_native_ice_graphs'] = json.dumps(native_graphs)
        for row in trees:
            if row.get('graph_error'):
                print('OPENXSI ICE GRAPH UNAVAILABLE: ' + row['graph_error'], flush=True)
        has_playback = scene.objects.get('pointcloud | ICE Cache Playback') is not None
        untranslated = [row for row in trees
                        if not ((has_playback or procedural_particles) and row['object'] == 'pointcloud')]
        if untranslated:
            scene['openxsi_untranslated_ice'] = json.dumps(untranslated)
            scn_ice_cache.restore_native_particles(scene)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('OPENXSI ICE INVENTORY UNAVAILABLE: ' + str(error), flush=True)

def _iter_obj_fcurves(obj):
    adt = getattr(obj, 'animation_data', None)
    if not adt or not adt.action:
        return
    if hasattr(adt.action, 'layers') and getattr(adt, 'action_slot', None):
        for layer in adt.action.layers:
            for strip in getattr(layer, 'strips', []):
                bag = strip.channelbag(adt.action_slot)
                if bag:
                    yield from bag.fcurves
    elif hasattr(adt.action, 'fcurves'):
        yield from adt.action.fcurves

def restore_fcurve_extrapolation(scene):
    """Restore Softimage Linear extrapolation on continuous rotation ramps dropped by FBX."""
    end_frame = getattr(scene, 'frame_end', 100)
    for obj in scene.objects:
        is_spinner = any(k in obj.name.lower() for k in ('spin', 'blade', 'rotor', 'wheel', 'fan', 'propeller'))
        for fc in _iter_obj_fcurves(obj):
            if fc.data_path != 'rotation_euler' or len(fc.keyframe_points) < 2:
                continue
            kps = fc.keyframe_points
            first_x, last_x = kps[0].co.x, kps[-1].co.x
            first_y, last_y = kps[0].co.y, kps[-1].co.y
            if last_x <= first_x or abs(last_y - first_y) < 1e-4 or last_x >= end_frame - 1:
                continue
            total_slope = (last_y - first_y) / (last_x - first_x)
            steady = all(
                (kps[i].co.x - kps[i - 1].co.x) > 1e-5 and
                abs(((kps[i].co.y - kps[i - 1].co.y) / (kps[i].co.x - kps[i - 1].co.x)) - total_slope) <= max(1e-3, abs(total_slope) * 0.05)
                for i in range(1, len(kps))
            )
            if steady or (is_spinner and len(kps) == 2):
                fc.extrapolation = 'LINEAR'
                fc.update()
                print(f'OPENXSI EXTRAPOLATION: set LINEAR on {obj.name} ({fc.data_path}[{fc.array_index}])', flush=True)

def snap_fbx_tick_noise(scene, tol=1e-3):
    """Snap sub-milliframe FBX tick rounding noise (e.g. 0.999999 at 29.97 fps) to exact integer frames."""
    snapped = 0
    for obj in scene.objects:
        for fc in _iter_obj_fcurves(obj):
            changed = False
            for kp in fc.keyframe_points:
                nearest = float(round(kp.co.x))
                delta = nearest - kp.co.x
                if 0.0 < abs(delta) < tol:
                    kp.co.x = nearest
                    kp.handle_left.x += delta
                    kp.handle_right.x += delta
                    changed = True
                    snapped += 1
            if changed:
                fc.update()
    if snapped:
        print(f'OPENXSI FBX TIMING: snapped {snapped} key(s) within {tol} frame of integer frames', flush=True)

snap_fbx_tick_noise(scene)
restore_fcurve_extrapolation(scene)
scn_materials.relink_missing_images(source)
if bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False) != {'FINISHED'}:
    raise RuntimeError('Could not save the converted scene')
print('OPENXSI CONVERSION COMPLETE', flush=True)











