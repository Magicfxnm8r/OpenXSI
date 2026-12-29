"""Editable creation options for the seven shaped Point Cloud presets."""
import bpy

import primitive_parameters as primitive
import sphere_parameters
from submenu_recovery import CLOUDS, CLOUD_ROOT


SCHEMAS = {
    shape: [field for field in primitive.SCHEMAS[shape] if field['name'] not in {'method', 'freq'}]
    for shape in CLOUDS if shape != 'Sphere'
}
SCHEMAS['Sphere'] = [
    dict(name=key, label=label, value=value, min=minimum, max=maximum, group=group)
    for key, label, value, minimum, maximum, group in (
        ('radius', 'Radius', 4.0, .01, 1000000, 'Sphere'),
        ('subdivu', 'U', 8, 3, 16384, 'Subdivisions'),
        ('subdivv', 'V', 8, 2, 16384, 'Subdivisions'),
        ('startuangle', 'Start U', 0.0, 0, 359.99, 'Extent (Angles)'),
        ('enduangle', 'End U', 360.0, .01, 360, 'Extent (Angles)'),
        ('startvangle', 'Start V', 0.0, 0, 179.99, 'Extent (Angles)'),
        ('endvangle', 'End V', 180.0, .01, 180, 'Extent (Angles)'),
    )
]


def values(operator):
    return {f['name']: getattr(operator, f['name']) if operator.properties.is_property_set(f['name'])
            else f['value'] for f in SCHEMAS[operator.shape]}


def positions(shape, params):
    if params == {f['name']: f['value'] for f in SCHEMAS[shape]}:
        return [(x, -z, y) for x, y, z in CLOUDS[shape]['points']]
    if shape == 'Sphere':
        return sphere_parameters.geometry(
            params['radius'], params['subdivu'], params['subdivv'],
            params['startuangle'], params['enduangle'], params['startvangle'], params['endvangle'],
        )[0]
    return primitive.geometry(shape, {**primitive.defaults(shape), **params})[0]


class PointCloudOptions(bpy.types.Operator):
    bl_idname = 'openxsi.point_cloud_options'
    bl_label = 'Point Cloud Properties'
    bl_options = {'REGISTER', 'UNDO'}

    shape: bpy.props.EnumProperty(items=[(shape, shape, '') for shape in CLOUDS])
    cloud_name: bpy.props.StringProperty(name='Name')
    object_name: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, _event):
        result = self.execute(context)
        if result == {'FINISHED'} and context.area and not bpy.app.background:
            open_editor(context, context.object)
        return result

    def draw(self, _context):
        draw_fields(self.layout, self)

    def execute(self, context):
        params = values(self)
        try:
            points = positions(self.shape, params)
        except ValueError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        target = context.scene.objects.get(self.object_name) if self.object_name else None
        if self.object_name and (target is None or not target.is_editable
                                 or target.get('openxsi_pointcloud_shape') != self.shape):
            return {'CANCELLED'}
        name = self.cloud_name.strip() or 'SI_pointcloud'
        if target is not None and dict(target.get('openxsi_pointcloud_params', {})) == params:
            target.name = name
            return {'FINISHED'}
        original = list(context.selected_objects)
        active = context.view_layer.objects.active
        mesh = bpy.data.meshes.new(name + 'PointSource')
        obj = None
        try:
            mesh.from_pydata(points, [], [])
            mesh.update()
            obj = bpy.data.objects.new(name, mesh)
            context.collection.objects.link(obj)
            for other in original:
                other.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
            if bpy.ops.object.convert(target='POINTCLOUD') != {'FINISHED'} or obj.type != 'POINTCLOUD':
                raise RuntimeError('Could not create a Point Cloud')
            obj.location = context.scene.cursor.location
            radius = obj.data.attributes.get('radius') or obj.data.attributes.new('radius', 'FLOAT', 'POINT')
            radius.data.foreach_set('value', [.025] * len(points))
        except (RuntimeError, ValueError) as error:
            if obj is not None:
                bpy.data.objects.remove(obj, do_unlink=True)
            for other in original:
                other.select_set(True)
            context.view_layer.objects.active = active
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        finally:
            if not mesh.users:
                bpy.data.meshes.remove(mesh)
        if target is not None:
            old_data = target.data
            target.data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if not old_data.users:
                bpy.data.pointclouds.remove(old_data)
            target.name = name
            for other in original:
                other.select_set(True)
            context.view_layer.objects.active = active
            obj = target
        obj['openxsi_pointcloud_shape'] = self.shape
        obj['openxsi_pointcloud_params'] = params
        return {'FINISHED'}


def open_editor(context, obj):
    from creation_properties_window import open_properties

    shape = obj['openxsi_pointcloud_shape']
    screen = open_properties(context, 'openxsi_cloud_window', shape + ' Point Cloud', 380, 540)
    if screen is not None:
        screen.openxsi_settings_object = obj
        draft = screen.openxsi_cloud_draft
        draft.shape, draft.cloud_name = shape, obj.name
        params = obj.get('openxsi_pointcloud_params', {})
        for field in SCHEMAS[shape]:
            setattr(draft, field['name'], params.get(field['name'], field['value']))


def draw_fields(layout, settings):
    layout.use_property_split = True
    layout.use_property_decorate = False
    layout.prop(settings, 'cloud_name')
    group = None
    for field in SCHEMAS[settings.shape]:
        if group != field['group']:
            group = field['group']
            box = layout.box()
            box.label(text=group)
        box.prop(settings, field['name'], text=field['label'],
                 slider=not isinstance(field['value'], bool))


class CloudDraft(bpy.types.PropertyGroup):
    pass


class OPENXSI_OT_finish_cloud(bpy.types.Operator):
    bl_idname = 'openxsi.finish_cloud'
    bl_label = 'Apply Point Cloud Properties'

    def execute(self, context):
        if not context.screen.get('openxsi_cloud_window'):
            return {'CANCELLED'}
        draft = context.screen.openxsi_cloud_draft
        obj = context.screen.openxsi_settings_object
        if obj is None:
            return {'CANCELLED'}
        return bpy.ops.openxsi.point_cloud_options(
            'EXEC_DEFAULT', shape=draft.shape, cloud_name=draft.cloud_name, object_name=obj.name,
            **{f['name']: getattr(draft, f['name']) for f in SCHEMAS[draft.shape]})


class OPENXSI_PT_cloud_properties(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Point Cloud Properties'
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get('openxsi_cloud_window'))

    def draw(self, context):
        draw_fields(self.layout, context.screen.openxsi_cloud_draft)
        self.layout.operator('openxsi.finish_cloud', text='Apply')


def register(menu_system):
    for spec in (field for fields in SCHEMAS.values() for field in fields):
        key, default = spec['name'], spec['value']
        if key in PointCloudOptions.__annotations__:
            continue
        if isinstance(default, bool):
            prop = bpy.props.BoolProperty(name=spec['label'], default=default)
        elif key.startswith('subdiv'):
            prop = bpy.props.IntProperty(name=spec['label'], default=int(default), min=1, max=16384, soft_max=64)
        else:
            prop = bpy.props.FloatProperty(name=spec['label'], default=float(default),
                                          min=0, max=360 if key.endswith('angle') else 1000000,
                                          soft_max=360 if key.endswith('angle') else 50)
        PointCloudOptions.__annotations__[key] = prop
    CloudDraft.__annotations__ = dict(PointCloudOptions.__annotations__)
    for cls in (PointCloudOptions, CloudDraft, OPENXSI_OT_finish_cloud, OPENXSI_PT_cloud_properties):
        bpy.utils.register_class(cls)
    bpy.types.Screen.openxsi_cloud_draft = bpy.props.PointerProperty(type=CloudDraft)
    for kind in sorted(primitive.IMPLICIT_KINDS):
        path = menu_system.PRIMITIVE + '/Implicit/' + kind.removeprefix('Implicit ')
        if menu_system.COMMANDS.get(path, ('', {}))[0] == 'openxsi.implicit_helper':
            menu_system.COMMANDS[path] = ('openxsi.primitive_parameters', {'kind': kind})
            menu_system.NOTES[path] = 'Create an implicit helper and open its editable properties.'
    for shape in CLOUDS:
        menu_system.COMMANDS[CLOUD_ROOT + shape] = (PointCloudOptions.bl_idname, {'shape': shape})
        menu_system.NOTES[CLOUD_ROOT + shape] = 'Create a Point Cloud and edit its dimensions and point distribution.'

