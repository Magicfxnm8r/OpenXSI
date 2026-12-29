"""Keep the floating object settings focused on a single scene object."""
from functools import wraps
from importlib import import_module
from itertools import product
import json
import math

import bpy

from creation_properties_window import open_properties

PROPERTY_FLAGS = ('openxsi_live_primitive_window', 'openxsi_cloud_window',
                  'openxsi_model_preset_path', 'openxsi_object_settings',
                  'openxsi_emission_window', 'openxsi_ice_workflow_window')
CURVE_TOOLS = ('primitive_bezier_curve_add', 'primitive_bezier_circle_add',
               'primitive_nurbs_curve_add', 'primitive_nurbs_circle_add')


def settings_windows(context):
    return [window for window in context.window_manager.windows
            if window.screen.get('openxsi_follow_settings')]


def target(screen):
    return screen.openxsi_settings_object or getattr(screen, 'openxsi_live_primitive_object', None)


def adopt_blender_cube(obj):
    """Attach Cube parameters to an intact Blender cube without replacing its mesh."""
    if (obj.type != 'MESH' or obj.mode != 'OBJECT' or obj.get('openxsi_primitive_kind')
            or obj.name.split('.')[0] != 'Cube' or not obj.is_editable
            or not obj.data.is_editable or obj.override_library or obj.data.override_library):
        return False
    mesh = obj.data
    if len(mesh.vertices) != 8 or len(mesh.polygons) != 6 or len(mesh.edges) != 12:
        return False
    radius = max(abs(value) for vertex in mesh.vertices for value in vertex.co)
    if not math.isfinite(radius) or radius <= 0:
        return False
    corners = {tuple(1 if value > 0 else -1 for value in vertex.co) for vertex in mesh.vertices}
    if corners != set(product((-1, 1), repeat=3)) or any(
        not math.isclose(abs(value), radius) for vertex in mesh.vertices for value in vertex.co
    ):
        return False
    sides = {frozenset(v.index for v in mesh.vertices if v.co[axis] * sign > 0)
             for axis in range(3) for sign in (-1, 1)}
    if {frozenset(face.vertices) for face in mesh.polygons} != sides:
        return False
    from primitive_parameters import defaults, validate
    from sphere_parameters import fingerprint

    params = defaults('Cube')
    params['length'] = 2 * radius
    try:
        validate('Cube', params)
    except ValueError:
        return False
    obj['openxsi_primitive_kind'] = 'Cube'
    obj['openxsi_primitive'] = params
    obj['openxsi_primitive_signature'] = fingerprint(mesh)
    obj['openxsi_primitive_applied'] = json.dumps(params, sort_keys=True)
    return True


def window_bounds(handle):
    if not handle:
        return None
    import window_chrome
    api, types, user, _, _ = window_chrome._api()
    bounds = types.RECT()
    user.GetWindowRect.argtypes = [types.HWND, api.POINTER(types.RECT)]
    if user.GetWindowRect(handle, api.byref(bounds)):
        return bounds.left, bounds.top, bounds.right-bounds.left, bounds.bottom-bounds.top
    return None


def settings_position(context):
    for window in settings_windows(context):
        bounds = window_bounds(window.screen.get('openxsi_settings_hwnd'))
        if bounds:
            return bounds[:2]
    return None


def place_window(handle, bounds, *, resize):
    import window_chrome
    api, types, user, _, _ = window_chrome._api()
    user.SetWindowPos.argtypes = [types.HWND, types.HWND, api.c_int, api.c_int,
                                  api.c_int, api.c_int, types.UINT]
    user.SetWindowPos(handle, None, *bounds, 0x14 if resize else 0x15)


def set_settings_window(screen, handle, position):
    screen['openxsi_follow_settings'] = True
    if handle is None:
        return
    screen['openxsi_settings_hwnd'] = handle
    if position is not None:
        place_window(handle, (*position, 0, 0), resize=False)


def close_settings(context):
    for window in settings_windows(context):
        if window != context.window:
            with context.temp_override(window=window, area=None, region=None):
                bpy.ops.wm.window_close()


def reuse_window(context):
    from inspector_windows import FLAGS, finish_edits
    import sys

    for window in settings_windows(context):
        if window == context.window or window.scene != context.scene:
            continue
        finish_edits(window)
        screen = window.screen
        if screen.get('openxsi_emission_window'):
            from emission_canvas import finish_window
            finish_window(context, window)
            screen.openxsi_emission_object = None
            screen.pop('openxsi_emission_collapsed', None)
        if screen.get('openxsi_ice_workflow_window'):
            screen.openxsi_ice_workflow_object = None
        pointer = window.as_pointer()
        for flag in (*FLAGS, *PROPERTY_FLAGS):
            window.screen.pop(flag, None)
        for name in FLAGS.values():
            module = sys.modules.get(name)
            if module:
                module.ACTIVE.pop(pointer, None)
        sphere = sys.modules.get('sphere_window')
        if sphere:
            sphere.WINDOWS.discard(pointer)
            sphere.EDITOR_HANDLES.pop(pointer, None)
        window.screen.openxsi_settings_object = None
        window.screen.openxsi_live_primitive_object = None
        return window
    return None


def managed_editor(open_editor):
    @wraps(open_editor)
    def open_one(context, obj, *args, **kwargs):
        from sphere_window import native_windows

        handles = native_windows()
        existing = {window.as_pointer() for window in context.window_manager.windows}
        previous = {}
        for window in settings_windows(context):
            if window != context.window and window.scene == context.scene:
                handle = window.screen.get('openxsi_settings_hwnd')
                if handle in handles and (bounds := window_bounds(handle)):
                    previous[window.as_pointer()] = (handle, bounds)
        result = open_editor(context, obj, *args, **kwargs)
        new_handles = native_windows() - handles
        handle = next(iter(new_handles)) if len(new_handles) == 1 else None
        target_object = obj if isinstance(obj, bpy.types.Object) else context.scene.objects.get(
            getattr(obj, 'object_name', ''))
        for window in context.window_manager.windows:
            if window == result or window.as_pointer() not in existing:
                if not window.screen.get('openxsi_follow_settings'):
                    set_settings_window(window.screen, handle, None)
                if saved := previous.get(window.as_pointer()):
                    old_handle, bounds = saved
                    if old_handle == window.screen.get('openxsi_settings_hwnd'):
                        import primitive_canvas
                        operator = primitive_canvas.ACTIVE.get(window.as_pointer())
                        if operator is not None:
                            operator.keep_window_size = True
                        place_window(old_handle, bounds, resize=True)
                window.screen.openxsi_settings_object = target_object
                remember_selection(context, window.screen)
        return result
    return open_one


POINT_CLOUD_GENERAL = 'openxsi_point_cloud_general'


def open_point_cloud_general(context, obj):
    """Keep the short Name inspector separate from creation-editor sizing."""
    from creation_properties_window import set_caption

    title = obj.name + ' (General)'
    existing = next((window for window in context.window_manager.windows
                     if window.scene == context.scene and window.screen.get(POINT_CLOUD_GENERAL)), None)
    if existing:
        screen = existing.screen
        set_caption(screen.get('openxsi_settings_hwnd'), title)
        existing.screen.areas[0].tag_redraw()
    else:
        screen = open_properties(context, POINT_CLOUD_GENERAL, title, 350, 128, remember_handle=True)
    if screen:
        screen.openxsi_settings_object = obj


class OPENXSI_PT_point_cloud_general(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Point Cloud General'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(POINT_CLOUD_GENERAL))

    def draw(self, context):
        obj = context.screen.openxsi_settings_object
        if obj:
            self.layout.prop(obj, 'name', text='Name')


def open_general(context, obj):
    if not bpy.app.background and obj is not None:
        try:
            import softimage_submenus
            if softimage_submenus.open_object_ppg(context, obj, 'KINEMATICS') == {'FINISHED'}:
                return
        except Exception:
            pass
    screen = open_properties(context, 'openxsi_object_settings', obj.name + ' Properties', 390, 430)
    if screen:
        screen.openxsi_settings_object = obj


def follow(context, obj):
    if obj is None or context.mode != 'OBJECT' or __import__('null_parameters').editable(obj):
        return
    windows = settings_windows(context)
    if not windows or any(target(window.screen) == obj for window in windows):
        return
    from emission_tree_view import applies
    if applies(obj):
        return
    from xsi_explorer import inspect, row
    inspect(context, row('', obj.name, 0, 'OBJECT', obj))


def sync_selection():
    from workspace_switch import is_xsi

    context = bpy.context
    import emission_canvas
    emission_canvas.prune_windows(context)
    editors = settings_windows(context)
    if not editors:
        return .8
    for editor in editors:
        if target(editor.screen) is None:
            continue
        origin = next((window for window in context.window_manager.windows
                       if str(window.as_pointer()) == editor.screen.get('openxsi_settings_origin')
                       and window.scene == editor.scene), None)
        if origin is None:
            continue
        area = next((area for area in origin.screen.areas if area.type == 'VIEW_3D'), None)
        if area is None:
            continue
        with context.temp_override(window=origin, area=area,
                                   region=next(r for r in area.regions if r.type == 'WINDOW')):
            obj = context.view_layer.objects.active
            active = str(obj.as_pointer()) if obj and obj.select_get() else ''
            if is_xsi(context) and active != editor.screen.get('openxsi_settings_selection', ''):
                editor.screen['openxsi_settings_selection'] = active
                if active:
                    follow(context, obj)
    return .15


def remember_selection(context, screen):
    screen['openxsi_settings_origin'] = str(context.window.as_pointer())
    obj = context.view_layer.objects.active
    screen['openxsi_settings_selection'] = str(obj.as_pointer()) if obj and obj.select_get() else ''


class OPENXSI_PT_object_settings(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Object Properties'
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get('openxsi_object_settings'))

    def draw(self, context):
        obj = context.screen.openxsi_settings_object
        if obj is None:
            self.layout.label(text='Object is unavailable')
            return
        layout = self.layout
        layout.use_property_split = True
        layout.prop(obj, 'name')
        layout.prop(obj, 'location')
        rotation = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}
        layout.prop(obj, rotation.get(obj.rotation_mode, 'rotation_euler'), text='Rotation')
        layout.prop(obj, 'scale')
        if obj.type == 'CURVE':
            layout.prop(obj.data, 'dimensions')
            layout.prop(obj.data, 'resolution_u')
            layout.prop(obj.data, 'bevel_depth')


class OPENXSI_OT_create_curve_settings(bpy.types.Operator):
    bl_idname = 'openxsi.create_curve_settings'
    bl_label = 'Create Curve'
    bl_options = {'REGISTER', 'UNDO'}

    tool: bpy.props.EnumProperty(items=[(tool, tool, '') for tool in CURVE_TOOLS])

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        return getattr(bpy.ops.curve, self.tool)('EXEC_DEFAULT')

    def invoke(self, context, _event):
        result = self.execute(context)
        if result == {'FINISHED'} and context.area is not None:
            open_general(context, context.object)
        return result


def register():
    import menu_system

    bpy.types.Screen.openxsi_settings_object = bpy.props.PointerProperty(type=bpy.types.Object)
    bpy.utils.register_class(OPENXSI_PT_object_settings)
    bpy.utils.register_class(OPENXSI_PT_point_cloud_general)
    bpy.utils.register_class(OPENXSI_OT_create_curve_settings)
    for path, (operator, _) in menu_system.COMMANDS.items():
        if path.startswith(menu_system.PRIMITIVE + '/Curve/Blender Tools/') and operator.startswith('curve.'):
            tool = operator.split('.')[1]
            if tool in CURVE_TOOLS:
                menu_system.COMMANDS[path] = (OPENXSI_OT_create_curve_settings.bl_idname, {'tool': tool})
    for name in ('primitive_canvas', 'sphere_window', 'lattice_canvas', 'text_canvas'):
        module = import_module(name)
        module.open_editor = managed_editor(module.open_editor)
    if not bpy.app.background:
        bpy.app.timers.register(sync_selection, persistent=True)





