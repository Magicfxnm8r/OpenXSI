"""Shared Get > Material preset editors."""
import bpy

from creation_properties_window import open_properties
import material_manager
import modeling_completion


PRESETS = {}
WINDOW_FLAG = 'openxsi_material_preset_editor'
PRINCIPLED_DEFAULTS = {
    'Blinn': {'Roughness': .3, 'Specular IOR Level': .5},
    'Cook-Torrance': {'Roughness': .22, 'Specular IOR Level': .65},
    'Strauss': {'Roughness': .4, 'Metallic': .45},
    'Anisotropic': {'Anisotropic IOR Level': .7},
    'Architectural': {'Roughness': .45},
    'Car Paint': {'Metallic': .65, 'Roughness': .28, 'Coat Weight': 1,
                  'Coat Roughness': .15},
}


def targets(context):
    return [obj for obj in context.selected_objects
            if obj.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'}
            and obj.is_editable and obj.data.is_editable]


def create_material(context, label):
    op, props = PRESETS[label]
    if op == 'openxsi.modeling_complete':
        # Reuse the shader builder and assign through the common slot workflow.
        from types import SimpleNamespace
        builder_context = SimpleNamespace(scene=context.scene, selected_objects=())
        recipe = modeling_completion.RECIPES[props['command']]
        material = modeling_completion.material(builder_context, recipe['preset'])
    else:
        material = bpy.data.materials.new(label)
        tree = material.node_tree
        tree.nodes.clear()
        output = tree.nodes.new('ShaderNodeOutputMaterial')
        node_type, channel = {
            'DIFFUSE': ('ShaderNodeBsdfDiffuse', 'Surface'),
            'EMISSION': ('ShaderNodeEmission', 'Surface'),
            'VOLUME': ('ShaderNodeVolumePrincipled', 'Volume'),
        }.get(props['preset'], ('ShaderNodeBsdfPrincipled', 'Surface'))
        shader = tree.nodes.new(node_type)
        shader.location.x = -250
        for name, value in PRINCIPLED_DEFAULTS.get(label, {}).items():
            socket = shader.inputs.get(name)
            if socket is not None:
                socket.default_value = value
        tree.links.new(shader.outputs[0], output.inputs[channel])
    material.name = label
    material['openxsi_material_preset'] = label
    material_manager.assign(context, material)
    return material


class OPENXSI_OT_create_material_preset(bpy.types.Operator):
    bl_idname = 'openxsi.create_material_preset'
    bl_label = 'Create Material Preset'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and bool(targets(context))

    def execute(self, context):
        if self.preset not in PRESETS:
            return {'CANCELLED'}
        create_material(context, self.preset)
        return {'FINISHED'}

    def invoke(self, context, _event):
        if self.preset not in PRESETS:
            return {'CANCELLED'}
        material = create_material(context, self.preset)
        if context.area is not None and not bpy.app.background:
            try:
                import shader_node_ppg
                shader_node_ppg.open_node_ppg(context, material)
                return {'FINISHED'}
            except Exception:
                screen = open_properties(context, WINDOW_FLAG, self.preset + ' Material', 440, 640)
                if screen is not None:
                    screen.openxsi_preset_material = material
        return {'FINISHED'}


class OPENXSI_PT_material_preset(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Material Properties'
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(WINDOW_FLAG))

    def draw(self, context):
        material = context.screen.openxsi_preset_material
        if material is None or not material.node_tree:
            self.layout.label(text='Material is unavailable')
            return
        self.layout.prop(material, 'name')
        for node in material.node_tree.nodes:
            if node.type == 'OUTPUT_MATERIAL':
                continue
            inputs = [socket for socket in node.inputs if socket.enabled and not socket.hide
                      and not socket.is_linked and hasattr(socket, 'default_value')]
            if not inputs and node.type != 'VALTORGB':
                continue
            box = self.layout.box()
            box.use_property_split = True
            box.label(text=node.label or node.bl_label)
            if node.type == 'VALTORGB':
                box.template_color_ramp(node, 'color_ramp')
            for socket in inputs:
                box.prop(socket, 'default_value', text=socket.name)


def register(menu_system):
    for kind, label, path in menu_system.entries('Material'):
        if kind != 'command':
            continue
        op, props = menu_system.COMMANDS[path]
        if props.get('command') == 'MATERIAL' or (
            op == 'openxsi.modeling_complete'
            and modeling_completion.RECIPES[path]['kind'] == 'MATERIAL'
        ):
            PRESETS[label] = (op, props)
            menu_system.COMMANDS[path] = (OPENXSI_OT_create_material_preset.bl_idname, {'preset': label})
    bpy.types.Screen.openxsi_preset_material = bpy.props.PointerProperty(type=bpy.types.Material)
    bpy.utils.register_class(OPENXSI_OT_create_material_preset)
    bpy.utils.register_class(OPENXSI_PT_material_preset)
