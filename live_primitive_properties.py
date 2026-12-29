"""Live property windows for primitives with existing editable data."""
import bpy

import control_objects
import implicit_bone
from creation_properties_window import open_properties
from primitive_names import name_new_object


ROUTES = {
    **{'Control Object/' + kind: ('control_create', {'kind': kind}, kind, 'CONTROL')
       for kind in control_objects.KINDS},
    'Annotation': ('modeling_complete', {'command': 'Model/Get/Primitive/Annotation'}, 'Annotation', 'TEXT'),
    'Camera/Stereo': ('modeling_complete', {'command': 'Model/Get/Primitive/Camera/Stereo'}, 'Stereo Camera', 'STEREO'),
    'Light/Neon': ('menu_equivalent', {'command': 'Model/Get/Primitive/Light/Neon'}, 'Neon Light', 'NEON'),
    'Implicit/Bone': ('implicit_bone', {}, 'Bone', 'BONE'),
    'Point Cloud/Empty': ('recovered_cloud', {'shape': 'Empty'}, 'Point Cloud', 'EMPTY'),
    'Polygon Mesh/Empty': ('empty_mesh', {}, 'Polygon Mesh', 'EMPTY'),
}
WINDOW_FLAG = 'openxsi_live_primitive_window'


def open_editor(context, obj, route):
    _, _, label, kind = ROUTES[route]
    screen = open_properties(context, WINDOW_FLAG, label + ' Properties', 395,
                             {'CONTROL': 650, 'BONE': 740, 'EMPTY': 240, 'TEXT': 360, 'STEREO': 480, 'NEON': 440}[kind])
    if screen is not None:
        screen.openxsi_live_primitive_object = obj
        screen['openxsi_live_primitive_kind'] = kind


class OPENXSI_OT_live_primitive(bpy.types.Operator):
    bl_idname = 'openxsi.live_primitive'
    bl_label = 'Create Primitive'
    bl_options = {'REGISTER', 'UNDO'}
    route: bpy.props.EnumProperty(items=[(key, row[2], '') for key, row in ROUTES.items()])

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, _context):
        command, args, _, _ = ROUTES[self.route]
        result = getattr(bpy.ops.openxsi, command)('EXEC_DEFAULT', **args)
        if result == {'FINISHED'} and _context.object is not None:
            name_new_object(_context.object, 'pointcloud' if self.route == 'Point Cloud/Empty' else None)
            _context.object['openxsi_live_primitive_route'] = self.route
        return result

    def invoke(self, context, _event):
        result = self.execute(context)
        if result != {'FINISHED'} or context.area is None:
            return result
        open_editor(context, context.view_layer.objects.active, self.route)
        return result


class OPENXSI_PT_live_primitive(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Primitive Properties'
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(WINDOW_FLAG))

    def draw(self, context):
        obj = context.screen.openxsi_live_primitive_object
        if obj is None:
            self.layout.label(text='Primitive no longer exists')
            return
        layout = self.layout
        layout.use_property_split = True
        layout.prop(obj, 'name')
        kind = context.screen.get('openxsi_live_primitive_kind')
        if kind == 'CONTROL':
            control_objects.draw_control(layout, obj)
        elif kind == 'BONE':
            implicit_bone.draw_bone(layout, obj)
        elif kind == 'TEXT' and obj.type == 'FONT':
            box = layout.box()
            box.label(text='Annotation')
            box.prop(obj.data, 'body', text='Text')
            box.prop(obj.data, 'size')
            box.prop(obj.data, 'align_x', text='Horizontal Alignment')
        elif kind == 'STEREO' and obj.type == 'CAMERA':
            box = layout.box()
            box.label(text='Stereo')
            stereo = obj.data.stereo
            box.prop(stereo, 'interocular_distance', text='Interaxial Separation')
            box.prop(stereo, 'convergence_mode', text='Convergence Mode')
            row = box.row()
            row.enabled = stereo.convergence_mode != 'PARALLEL'
            row.prop(stereo, 'convergence_distance', text='Zero Parallax Distance')
            box.prop(stereo, 'pivot')
            lens = layout.box()
            lens.label(text='Lens')
            lens.prop(obj.data, 'lens', text='Focal Length')
            lens.prop(obj.data, 'clip_start')
            lens.prop(obj.data, 'clip_end')
        elif kind == 'NEON' and obj.type == 'LIGHT':
            light = obj.data
            box = layout.box()
            box.label(text='Light')
            box.prop(light, 'color')
            box.prop(light, 'energy', text='Power')
            box = layout.box()
            box.label(text='Tube Dimensions')
            box.prop(light, 'size', text='Length')
            box.prop(light, 'size_y', text='Width')


def register(menu_system):
    bpy.types.Screen.openxsi_live_primitive_object = bpy.props.PointerProperty(type=bpy.types.Object)
    bpy.utils.register_class(OPENXSI_OT_live_primitive)
    bpy.utils.register_class(OPENXSI_PT_live_primitive)
    for route in ROUTES:
        path = menu_system.PRIMITIVE + '/' + route
        menu_system.COMMANDS[path] = (OPENXSI_OT_live_primitive.bl_idname, {'route': route})

