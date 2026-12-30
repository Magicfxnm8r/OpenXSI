"""Y-up presentation adapters & Softimage Transform Reference Frames (Global/Local/View/Obj/Par/Ref/Plane).

XSI (x,y,z) -> Blender (x,-z,y), matching the native asset bridge.
"""
import bpy
import math
from bpy.app.handlers import persistent
from mathutils import Vector, Matrix, Quaternion, Euler

C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
INDEX = (0, 2, 1)
DIRECTIONS = ((1, 0, 0), (0, 0, 1), (0, -1, 0))


def to_blender(value): return C @ Vector(value)
def to_xsi(value): return C.transposed() @ Vector(value)
def light_basis(obj): return bool(obj and obj.type == 'LIGHT' and obj.get('openxsi_light_basis'))
def scale_index(obj, index): return index if light_basis(obj) else INDEX[index]
def scale_xsi(value, obj=None): return tuple(value[scale_index(obj, i)] for i in range(3))
def matrix_rotation_xsi(obj, matrix): return C.transposed() @ matrix if light_basis(obj) else C.transposed() @ matrix @ C


def rotation_xsi(obj):
    if obj.rotation_mode == 'QUATERNION':
        m = obj.rotation_quaternion.to_matrix()
    elif obj.rotation_mode == 'AXIS_ANGLE':
        m = Quaternion(Vector(obj.rotation_axis_angle[1:]), obj.rotation_axis_angle[0]).to_matrix()
    else:
        m = obj.rotation_euler.to_matrix()
    return matrix_rotation_xsi(obj, m)


def rotation_blender(value, obj=None): return C @ value if light_basis(obj) else C @ value @ C.transposed()
def location_get(obj): return tuple(to_xsi(obj.location))


def location_set(obj, value):
    obj.location = to_blender(value)
    autokey(obj, 'location')


def euler_get(obj): return tuple(rotation_xsi(obj).to_euler('XYZ'))


def set_rotation(obj, matrix):
    q = rotation_blender(matrix, obj).to_quaternion()
    if obj.rotation_mode == 'QUATERNION':
        obj.rotation_quaternion = q
    elif obj.rotation_mode == 'AXIS_ANGLE':
        axis, angle = q.to_axis_angle()
        obj.rotation_axis_angle = (angle, *axis)
    else:
        obj.rotation_euler = q.to_euler(obj.rotation_mode, obj.rotation_euler)
    autokey(obj, rotation_path(obj))


def euler_set(obj, value): set_rotation(obj, Euler(value, 'XYZ').to_matrix())
def quat_get(obj): return tuple(rotation_xsi(obj).to_quaternion())


def quat_set(obj, value):
    q = Quaternion(value)
    if q.magnitude > 1e-10:
        set_rotation(obj, q.normalized().to_matrix())


def angle_get(obj):
    axis, angle = rotation_xsi(obj).to_quaternion().to_axis_angle()
    return (angle, *axis)


def angle_set(obj, value):
    axis = Vector(value[1:])
    if axis.length > 1e-10:
        set_rotation(obj, Quaternion(axis.normalized(), value[0]).to_matrix())


def rotation_path(obj):
    return 'rotation_quaternion' if obj.rotation_mode == 'QUATERNION' else 'rotation_axis_angle' if obj.rotation_mode == 'AXIS_ANGLE' else 'rotation_euler'


def autokey(obj, path):
    c = bpy.context
    if c.scene and c.scene.tool_settings.use_keyframe_insert_auto:
        obj.keyframe_insert(data_path=path, group='Object Transforms')


PROPERTIES = {
    'openxsi_position': ('location', location_get, location_set, 3, 'TRANSLATION'),
    'openxsi_rotation': ('rotation_euler', euler_get, euler_set, 3, 'EULER'),
    'openxsi_quaternion': ('rotation_quaternion', quat_get, quat_set, 4, 'QUATERNION'),
    'openxsi_axis_angle': ('rotation_axis_angle', angle_get, angle_set, 4, 'AXISANGLE'),
}


class CoordinateKey(bpy.types.Operator):
    bl_idname = 'openxsi.coordinate_key'
    bl_label = 'Transform Keyframe'
    bl_options = {'REGISTER', 'UNDO'}
    object_name: bpy.props.StringProperty()
    property_name: bpy.props.StringProperty()
    index: bpy.props.IntProperty(default=-1)
    remove: bpy.props.BoolProperty(default=False)

    def execute(self, c):
        obj = c.scene.objects.get(self.object_name)
        if not obj or self.property_name not in PROPERTIES:
            return {'CANCELLED'}
        path = PROPERTIES[self.property_name][0]
        index = INDEX[self.index] if path == 'location' and self.index in range(3) else -1
        if path.startswith('rotation'):
            path = rotation_path(obj)
        try:
            if self.remove:
                obj.keyframe_delete(data_path=path, index=index)
            else:
                obj.keyframe_insert(data_path=path, index=index, group='Object Transforms')
        except RuntimeError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


def draw_key_menu(layout, c, prop):
    obj = getattr(c, 'button_pointer', None)
    if not isinstance(obj, bpy.types.Object):
        obj = c.active_object
    if not obj:
        return
    for remove, label in [(False, 'Insert Keyframe'), (True, 'Delete Keyframe')]:
        op = layout.operator('openxsi.coordinate_key', text=label)
        op.object_name = obj.name
        op.property_name = prop
        op.index = getattr(c, 'button_prop_array_index', -1)
        op.remove = remove


def component_basis(c, indices=None):
    """Mesh Local: averaged surface normal is Y; X/Z span its tangent plane."""
    import bmesh
    obj = c.active_object
    if not obj or obj.type != 'MESH' or obj.mode != 'EDIT':
        return None
    bm = bmesh.from_edit_mesh(obj.data)
    bm.normal_update()
    mode = c.scene.tool_settings.mesh_select_mode
    if mode[2]:
        normals = [f.normal.copy() for f in bm.faces if f.select and not f.hide and (indices is None or all(v.index in indices for v in f.verts))]
    elif mode[1]:
        normals = [(e.verts[0].normal + e.verts[1].normal).normalized() for e in bm.edges if e.select and not e.hide and (indices is None or all(v.index in indices for v in e.verts))]
    else:
        normals = [v.normal.copy() for v in bm.verts if v.select and not v.hide and (indices is None or v.index in indices)]
    if not normals:
        return None
    normal = sum(normals, Vector())
    if normal.length_squared < (len(normals) * 1e-6) ** 2:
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


def orientation_kind(c):
    sc = getattr(c, 'scene', None)
    if sc is not None and hasattr(sc, 'openxsi_orient_mode'):
        om = getattr(sc, 'openxsi_orient_mode', '')
        if om in {'OBJECT', 'PLANE', 'REF', 'PARENT'}:
            return om
    slot = sc.transform_orientation_slots[0]
    kind = slot.type
    for candidate in ['GLOBAL', 'LOCAL', 'NORMAL', 'GIMBAL', 'CURSOR', 'PARENT']:
        if kind == 'OpenXSI ' + candidate.title() + ' Axes':
            return candidate
    if slot.custom_orientation:
        return 'REF'
    return kind


def basis(c):
    sc = c.scene
    slot = sc.transform_orientation_slots[0]
    kind = orientation_kind(c)
    obj = c.active_object

    if kind == 'PLANE':
        try:
            return __import__('component_manip').ref_plane_basis(c)
        except Exception:
            pass
    if kind == 'REF' and slot.custom_orientation:
        return slot.custom_orientation.matrix.copy()
    if kind == 'OBJECT' and obj:
        # Softimage Object mode in Component Mode: parent object's own local coordinate system
        m = obj.matrix_world.to_3x3().normalized()
        return m if light_basis(obj) else (m @ C)

    m = Matrix.Identity(3)
    if slot.custom_orientation and kind not in {'GLOBAL', 'LOCAL', 'VIEW', 'OBJECT', 'PARENT', 'PLANE'}:
        m = slot.custom_orientation.matrix.copy()
    elif kind == 'VIEW':
        rv = c.region_data
        if not rv:
            area = __import__('xsi_layout').target_view(c)
            rv = area.spaces.active.region_3d if area else None
        if rv:
            m = rv.view_rotation.to_matrix()
    elif kind == 'CURSOR':
        m = sc.cursor.matrix.to_3x3().normalized()
    elif kind == 'PARENT' and obj and obj.parent:
        m = obj.parent.matrix_world.to_3x3().normalized()
    elif kind == 'LOCAL' and obj and obj.type == 'MESH' and obj.mode == 'EDIT':
        cog = __import__('component_cog').active_frame(c) if __import__('component_cog').needed(c) else None
        frame = cog[1] if cog else component_basis(c)
        if frame is not None:
            return frame
        m = obj.matrix_world.to_3x3().normalized()
    elif kind in {'LOCAL', 'NORMAL', 'GIMBAL'} and obj:
        m = obj.matrix_world.to_3x3().normalized()
    if kind in {'LOCAL', 'NORMAL', 'GIMBAL'} and light_basis(obj):
        return m
    if kind == 'PARENT' and obj and light_basis(obj.parent):
        return m
    return m if kind == 'VIEW' or (slot.custom_orientation and kind == 'REF') else m @ C


def _needs_custom_transform(c, tool):
    sc = c.scene
    obj = c.active_object
    if __import__('proportional_profile').needed(c) or __import__('component_cog').needed(c):
        return True
    if obj and obj.type == 'MESH' and obj.mode == 'EDIT':
        if orientation_kind(c) in {'PLANE', 'OBJECT'}:
            return True
        if tool == 'SCALE' and (getattr(sc, 'openxsi_scale_uni', False) or getattr(sc, 'openxsi_scale_vol', False)):
            return True
    return False


def invoke_transform(c, tool, mask, release=False):
    if _needs_custom_transform(c, tool):
        return bpy.ops.openxsi.profile_transform('INVOKE_DEFAULT', tool=tool, mask=mask, release_confirm=release)
    ensure_orientation(c)
    slot = c.scene.transform_orientation_slots[0]
    previous = slot.type
    ref = ORIENTATIONS.get((c.scene.as_pointer(), orientation_kind(c)))
    name = ref.name if ref else previous
    window = c.window
    slot.type = name
    props = operator_properties(c, tool, mask)
    props['release_confirm'] = release
    # Softimage Object Pivot: in Object Mode, Rotate/Scale use the active Object Pivot
    # (unless overridden by temporary tool pivot CURSOR, Ref mode, or multi-selection COG).
    if tool in {'ROTATE', 'SCALE'} and c.mode == 'OBJECT':
        try:
            piv_w = __import__('object_pivot').effective_manipulation_pivot(c)
            if piv_w is not None:
                props['center_override'] = tuple(piv_w)
        except Exception:
            pass
    fn = getattr(bpy.ops.transform, {'TRANSLATE': 'translate', 'ROTATE': 'rotate', 'SCALE': 'resize'}[tool])
    sel_objs = list(c.selected_objects) if c.mode == 'OBJECT' else []

    def restore():
        try:
            if any(o.bl_idname in {'TRANSFORM_OT_translate', 'TRANSFORM_OT_rotate', 'TRANSFORM_OT_resize'} for o in window.modal_operators):
                return .1
            if slot.type == name:
                slot.type = previous
            try:
                opiv = __import__('object_pivot')
                for o in sel_objs:
                    opiv.sync_local_srt_from_object(o)
            except Exception:
                pass
        except (ReferenceError, UnicodeError, RuntimeError):
            pass
        RESTORES.discard(restore)
        return None

    try:
        result = fn('INVOKE_DEFAULT', **props)
    except Exception:
        slot.type = previous
        raise
    if 'RUNNING_MODAL' in result:
        RESTORES.add(restore)
        bpy.app.timers.register(restore, first_interval=.1)
    elif slot.type == name:
        slot.type = previous
    return result


class AxisTransform(bpy.types.Operator):
    bl_idname = 'openxsi.axis_transform'
    bl_label = 'Softimage Transform'
    tool: bpy.props.EnumProperty(items=[(k, k.title(), '') for k in ['TRANSLATE', 'ROTATE', 'SCALE']])
    axis: bpy.props.IntProperty(default=-1, min=-1, max=2)
    release_confirm: bpy.props.BoolProperty(default=False)

    def invoke(self, c, event):
        ensure_orientation(c)
        uni_scale = (self.tool == 'SCALE') and (bool(getattr(c.scene, 'openxsi_scale_uni', False)) or bool(event and event.shift))
        if self.axis >= 0 and not uni_scale:
            mask = tuple(i == self.axis for i in range(3))
        else:
            mask = __import__('transform_panel').axes(c.scene, self.tool)
        if not any(mask):
            return {'CANCELLED'}
        try:
            invoke_transform(c, self.tool, mask, self.release_confirm)
        except RuntimeError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


ORIENTATIONS = {}
RESTORES = set()


@persistent
def clear_axes(*_):
    ORIENTATIONS.clear()
    for fn in list(RESTORES):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    RESTORES.clear()


def ensure_orientation(c):
    slot = c.scene.transform_orientation_slots[0]
    kind = orientation_kind(c)
    if kind == 'VIEW' or (kind == 'REF' and slot.custom_orientation):
        return
    key = (c.scene.as_pointer(), kind)
    matrix = basis(c)
    ref = ORIENTATIONS.get(key)
    try:
        if ref:
            if max(abs(ref.matrix[i][j] - matrix[i][j]) for i in range(3) for j in range(3)) > 1e-6:
                ref.matrix = matrix
            return
    except ReferenceError:
        ORIENTATIONS.pop(key, None)
    name = 'OpenXSI ' + kind.title() + ' Axes'
    area = c.area if c.area and c.area.type == 'VIEW_3D' and not __import__('layout_state').is_toolbar(c.area) else __import__('xsi_layout').target_view(c)
    if not area:
        return
    previous = slot.type
    with c.temp_override(area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        try:
            try:
                slot.type = name
            except TypeError:
                bpy.ops.transform.create_orientation(name=name, use=False, overwrite=True, use_view=True)
                slot.type = name
            ref = slot.custom_orientation
            if ref:
                ref.matrix = matrix
                ORIENTATIONS[key] = ref
        finally:
            slot.type = previous


def refresh_orientations():
    try:
        c = bpy.context
        if c.scene and c.screen and c.scene.get('openxsi_transform_tool', 'NONE') != 'NONE':
            ensure_orientation(c)
    except (RuntimeError, ReferenceError, TypeError):
        pass
    return .25


def operator_properties(c, tool, mask):
    slot = c.scene.transform_orientation_slots[0]
    kind = orientation_kind(c)
    ref = ORIENTATIONS.get((c.scene.as_pointer(), kind))
    if ref:
        try:
            kind = ref.name
        except ReferenceError:
            pass
    else:
        kind = slot.type
    return dict(constraint_axis=mask, orient_type=kind, orient_matrix=basis(c), orient_matrix_type=kind, release_confirm=True)


def button(layout, c, op, label):
    item = layout.operator('openxsi.axis_transform', text=label)
    item.tool = {'transform.translate': 'TRANSLATE', 'transform.rotate': 'ROTATE', 'transform.resize': 'SCALE'}[op]
    return item


def register():
    for handlers in [bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre, bpy.app.handlers.load_pre]:
        handlers.append(clear_axes)
    bpy.utils.register_class(CoordinateKey)
    bpy.utils.register_class(AxisTransform)
    bpy.app.timers.register(refresh_orientations, first_interval=.5, persistent=True)
    for name, (_, get, set_fn, size, subtype) in PROPERTIES.items():
        setattr(bpy.types.Object, name, bpy.props.FloatVectorProperty(
            name='Softimage ' + name.removeprefix('openxsi_').replace('_', ' ').title(),
            description='Y-up Softimage coordinates; native Blender channels remain the animation storage',
            size=size, subtype=subtype, get=get, set=set_fn, options={'SKIP_SAVE'},
        ))


def unregister():
    if bpy.app.timers.is_registered(refresh_orientations):
        bpy.app.timers.unregister(refresh_orientations)
    clear_axes()
    for handlers in [bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre, bpy.app.handlers.load_pre]:
        if clear_axes in handlers:
            handlers.remove(clear_axes)
    for name in PROPERTIES:
        delattr(bpy.types.Object, name)
    bpy.utils.unregister_class(AxisTransform)
    bpy.utils.unregister_class(CoordinateKey)
