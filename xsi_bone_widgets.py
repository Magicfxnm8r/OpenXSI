"""Shared Softimage 2015 bone prism (+X) and 3-axis effector star display widgets."""
import math
import bpy
from mathutils import Vector


def ensure_xsi_bone_widgets():
    """Create shared helper meshes (not linked to scene) matching Softimage +X bone prism & effector star."""
    bone_obj = bpy.data.objects.get('_OpenXSI_Bone_Shape')
    if bone_obj is None:
        me = bpy.data.meshes.new('_OpenXSI_Bone_Shape_Mesh')
        # Softimage tapered bone prism running along local +X from 0.0 to 1.0 (matches Softimage bone axis!).
        verts = [
            (0.0, 0.0, 0.0),
            (0.18, 0.08, 0.0),
            (0.18, 0.0, 0.08),
            (0.18, -0.08, 0.0),
            (0.18, 0.0, -0.08),
            (1.0, 0.0, 0.0),
        ]
        edges = [
            (0, 1), (0, 2), (0, 3), (0, 4),
            (1, 2), (2, 3), (3, 4), (4, 1),
            (1, 5), (2, 5), (3, 5), (4, 5),
        ]
        me.from_pydata(verts, edges, [])
        me.update()
        bone_obj = bpy.data.objects.new('_OpenXSI_Bone_Shape', me)
        bone_obj.use_fake_user = True
    eff_obj = bpy.data.objects.get('_OpenXSI_Effector_Shape')
    if eff_obj is None:
        me = bpy.data.meshes.new('_OpenXSI_Effector_Shape_Mesh')
        # Softimage 3-axis effector star/crosshair at exact chain tip (no giant phantom tail bone).
        r = 1.0
        d = 0.58
        verts = [
            (-r, 0, 0), (r, 0, 0),
            (0, -r, 0), (0, r, 0),
            (0, 0, -r), (0, 0, r),
            (-d, -d, 0), (d, d, 0),
            (-d, d, 0), (d, -d, 0),
        ]
        edges = [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9)]
        me.from_pydata(verts, edges, [])
        me.update()
        eff_obj = bpy.data.objects.new('_OpenXSI_Effector_Shape', me)
        eff_obj.use_fake_user = True
    return bone_obj, eff_obj


def apply_xsi_chain_widgets(arm_obj, add_effector=True, axis_mode='Y'):
    """Apply Softimage +X tapered bone prisms & tip effector star to an armature chain.

    axis_mode='Y' rotates the +X prism by +90 deg around Z so it runs head-to-tail along
    Blender's native +Y bone axis without modifying edit_bones rest transforms.
    """
    if arm_obj is None or arm_obj.type != 'ARMATURE' or not arm_obj.data.bones:
        return

    # Add a compact tip Effector bone at the end of a freshly drawn chain if absent.
    if add_effector and not any(b.name.lower().startswith('eff') for b in arm_obj.data.bones):
        context = bpy.context
        prev_active = context.view_layer.objects.active
        prev_mode = context.mode
        prev_sel = list(context.selected_objects)
        try:
            if prev_mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            for o in context.scene.objects:
                o.select_set(o == arm_obj)
            context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode='EDIT')
            ebones = arm_obj.data.edit_bones
            leaves = [b for b in ebones if not b.children]
            if leaves:
                tip_parent = leaves[-1]
                dir_v = (tip_parent.tail - tip_parent.head)
                seg_len = dir_v.length
                dir_n = dir_v.normalized() if seg_len > 1e-6 else Vector((0.0, 0.0, 1.0))
                eff = ebones.new('eff')
                eff.head = tip_parent.tail.copy()
                eff.tail = eff.head + dir_n * max(0.08, seg_len * 0.25)
                eff.parent = tip_parent
                eff.use_connect = False
            bpy.ops.object.mode_set(mode='OBJECT')
        finally:
            for o in context.scene.objects:
                o.select_set(o in prev_sel)
            context.view_layer.objects.active = prev_active

    bone_shape, eff_shape = ensure_xsi_bone_widgets()
    arm_obj.show_in_front = True
    arm_obj.data.display_type = 'WIRE'
    if hasattr(arm_obj.data, 'show_bone_colors'):
        arm_obj.data.show_bone_colors = True

    lengths = [float(pb.bone.length) for pb in arm_obj.pose.bones if not pb.name.lower().startswith('eff') and pb.bone.length > 1e-4]
    avg_len = (sum(lengths) / len(lengths)) if lengths else 1.0
    eff_size = max(0.14, min(0.32, avg_len * 0.24))

    for pb in arm_obj.pose.bones:
        pb.use_custom_shape_bone_size = False
        low_n = pb.name.lower()
        if low_n.startswith('eff'):
            pb.custom_shape = eff_shape
            pb.custom_shape_rotation_euler = (0.0, 0.0, 0.0)
            pb.custom_shape_scale_xyz = (eff_size, eff_size, eff_size)
            if hasattr(pb, 'color'):
                pb.color.palette = 'CUSTOM'
                pb.color.custom.normal = (0.35, 0.90, 0.85)
                pb.color.custom.select = (1.0, 1.0, 1.0)
                pb.color.custom.active = (1.0, 1.0, 1.0)
        elif low_n.startswith('root'):
            pb.custom_shape = eff_shape
            pb.custom_shape_rotation_euler = (0.0, 0.0, 0.0)
            pb.custom_shape_scale_xyz = (eff_size * 0.72, eff_size * 0.72, eff_size * 0.72)
            if hasattr(pb, 'color'):
                pb.color.palette = 'CUSTOM'
                pb.color.custom.normal = (0.88, 0.86, 0.35)
                pb.color.custom.select = (1.0, 1.0, 1.0)
                pb.color.custom.active = (1.0, 1.0, 1.0)
        else:
            blen = max(0.05, float(pb.bone.length))
            thick = max(0.35, min(1.8, blen * 0.65))
            pb.custom_shape = bone_shape
            pb.custom_shape_rotation_euler = (0.0, 0.0, math.pi * 0.5) if axis_mode == 'Y' else (0.0, 0.0, 0.0)
            pb.custom_shape_scale_xyz = (blen, thick, thick)
            if hasattr(pb, 'color'):
                pb.color.palette = 'CUSTOM'
                pb.color.custom.normal = (0.85, 0.16, 0.78)
                pb.color.custom.select = (1.0, 1.0, 1.0)
                pb.color.custom.active = (1.0, 1.0, 1.0)
