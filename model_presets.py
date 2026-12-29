"""Floating creation controls for the Get > Primitive > Model presets."""
import bpy

import animation451
import modeling_completion
from creation_properties_window import open_properties


PREFIX = 'Model/Get/Primitive/Model/'
WINDOW_FLAG = 'openxsi_model_preset_path'
RIGS = {path for path in animation451.MAPPINGS if path.startswith(PREFIX)}
ASSETS = {path for path, recipe in modeling_completion.RECIPES.items()
          if path.startswith(PREFIX) and recipe['kind'] == 'NATIVE_ASSET'}


def available(path, context):
    if path in ASSETS:
        return modeling_completion.available(modeling_completion.RECIPES[path], context)
    return path in RIGS and animation451.available(path, context)


def create(path, height):
    if path in ASSETS:
        return bpy.ops.openxsi.modeling_complete('EXEC_DEFAULT', True, command=path)
    return bpy.ops.openxsi.animation451('EXEC_DEFAULT', True, path=path, height=height)


class OPENXSI_OT_model_preset(bpy.types.Operator):
    bl_idname = 'openxsi.model_preset'
    bl_label = 'Create Model Preset'

    path: bpy.props.StringProperty(options={'SKIP_SAVE'})
    height: bpy.props.FloatProperty(name='Character Height', default=2, min=.1, max=100)

    def invoke(self, context, _event):
        if not available(self.path, context):
            return {'CANCELLED'}
        if self.path in RIGS:
            result = create(self.path, self.height)
            if result == {'FINISHED'} and context.area is not None:
                __import__('object_settings').open_general(context, context.object)
            return result
        if context.area is not None:
            origin = str(context.window.as_pointer())
            label = self.path.removeprefix(PREFIX)
            screen = open_properties(context, WINDOW_FLAG, label + ' Properties', 410, 280)
            if screen is not None:
                screen[WINDOW_FLAG] = self.path
                screen['openxsi_model_preset_origin'] = origin
                screen.openxsi_model_preset_height = self.height
                return {'FINISHED'}
        if self.path in ASSETS:
            return bpy.ops.openxsi.modeling_complete('INVOKE_DEFAULT', True, command=self.path)
        return bpy.ops.openxsi.animation451('INVOKE_DEFAULT', True, path=self.path, height=self.height)

    def execute(self, context):
        if not (context.screen and context.screen.get(WINDOW_FLAG)):
            return create(self.path, self.height) if available(self.path, context) else {'CANCELLED'}

        origin = context.screen.get('openxsi_model_preset_origin')
        window = next((window for window in context.window_manager.windows
                       if str(window.as_pointer()) == origin), None)
        if window is None or window.scene != context.scene:
            self.report({'WARNING'}, 'Reopen the model preset from the scene where you want to create it.')
            return {'CANCELLED'}
        path = context.screen[WINDOW_FLAG]
        height = context.screen.openxsi_model_preset_height
        # Keep creation and the asynchronous native worker in the main window.
        with context.temp_override(window=window, area=None, region=None):
            if not available(path, context):
                self.report({'WARNING'}, 'Model creation is currently unavailable in the source window.')
                return {'CANCELLED'}
            result = create(path, height)
        return {'FINISHED'} if result == {'RUNNING_MODAL'} else result


class OPENXSI_PT_model_preset(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Model Preset'
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(WINDOW_FLAG) in ASSETS | RIGS)

    def draw(self, context):
        screen = context.screen
        path = screen[WINDOW_FLAG]
        layout = self.layout
        layout.label(text=path.removeprefix(PREFIX))
        settings = layout.box()
        settings.use_property_split = True
        if path in ASSETS:
            settings.label(text=modeling_completion.RECIPES[path]['asset'], icon='FILE_3D')
            settings.label(text='Polygon geometry from Softimage')
            label = 'Import Model'
        else:
            settings.prop(screen, 'openxsi_model_preset_height', slider=True)
            settings.label(text='Blender armature')
            label = 'Create Rig' if path.endswith(' - Rig') else 'Create Skeleton'
        layout.operator_context = 'EXEC_DEFAULT'
        layout.operator(OPENXSI_OT_model_preset.bl_idname, text=label)


def register(menu_system):
    bpy.types.Screen.openxsi_model_preset_height = bpy.props.FloatProperty(
        name='Character Height', default=2, min=.1, max=100, soft_max=5)
    bpy.utils.register_class(OPENXSI_OT_model_preset)
    bpy.utils.register_class(OPENXSI_PT_model_preset)
    for path in ASSETS | RIGS:
        menu_system.COMMANDS[path] = (OPENXSI_OT_model_preset.bl_idname, {'path': path})
