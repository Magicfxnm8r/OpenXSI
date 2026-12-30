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
    'Anisotropic': {'Anisotropic': .7, 'Metallic': .85, 'Roughness': .25},
    'Architectural': {'Roughness': .22, 'Specular IOR Level': .5, 'Coat Weight': .25},
    'Car Paint': {'Metallic': .65, 'Roughness': .28, 'Coat Weight': 1.0,
                  'Coat Roughness': .12},
    'Principled BSDF (Cycles)': {'Roughness': .45, 'Specular IOR Level': .5},
}

REDSHIFT_MATERIALS = (
    'Redshift Standard Material',
    'Redshift Material',
    'Redshift Material Blender',
    'Redshift Car Paint',
    'Redshift Hair',
    'Redshift Skin',
    'Redshift Incandescent',
    'Redshift Sprite',
    'Redshift Subsurface Scattering',
    'Redshift Volume',
    'Redshift Architectural (Deprecated)',
    'Redshift Matte Shadow Catcher (Deprecated)',
)


def _is_editable_geom(obj):
    return bool(
        obj is not None
        and obj.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'}
        and not obj.library
        and obj.data is not None
        and not obj.data.library
    )


def targets(context):
    sel = [obj for obj in getattr(context, 'selected_objects', ()) if _is_editable_geom(obj)]
    if sel:
        return sel
    act = getattr(context, 'object', None)
    return [act] if _is_editable_geom(act) else []


def _assign_targets(context, material):
    objs = targets(context)
    if not objs:
        material.use_fake_user = True
        return []
    for o in objs:
        if o.data.users > 1:
            o.data = o.data.copy()
        if o.data.materials:
            o.data.materials[min(o.active_material_index, len(o.data.materials) - 1)] = material
        else:
            o.data.materials.append(material)
    try:
        __import__('viewport_behavior').manage(material)
    except Exception:
        pass
    return objs


def _build_redshift_material(label):
    import redshift_shaders as rs
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    if label == 'Redshift Standard Material':
        rs.build_standard_material(mat)
    elif label == 'Redshift Material':
        rs.build_rs_material(mat, preset='Plastic')
        mat['openxsi_redshift_shader'] = 'Redshift Material'
    elif label == 'Redshift Material Blender':
        rs.build_material_blender(mat)
    elif label == 'Redshift Car Paint':
        rs.build_car_paint(mat)
    elif label == 'Redshift Hair':
        rs.build_principled_hair(mat)
    elif label == 'Redshift Skin':
        rs.build_skin(mat)
    elif label == 'Redshift Incandescent':
        nt, out = rs._clear_tree(mat)
        em = nt.nodes.new('ShaderNodeEmission')
        em.label = 'Redshift Incandescent'
        em.location = (220, 0)
        em.inputs['Color'].default_value = (1.0, 0.92, 0.78, 1.0)
        em.inputs['Strength'].default_value = 2.0
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
        mat['openxsi_redshift_shader'] = 'Redshift Incandescent'
    elif label == 'Redshift Sprite':
        nt, out = rs._clear_tree(mat)
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bsdf.label = 'Redshift Sprite'
        bsdf.location = (220, 0)
        bsdf.inputs['Alpha'].default_value = 1.0
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        mat['openxsi_redshift_shader'] = 'Redshift Sprite'
    elif label == 'Redshift Subsurface Scattering':
        rs.build_skin(mat, base_color=(0.82, 0.64, 0.52), radius_scale=0.08)
        mat['openxsi_redshift_shader'] = 'Redshift Subsurface Scattering'
    elif label == 'Redshift Volume':
        nt, out = rs._clear_tree(mat)
        vol = nt.nodes.new('ShaderNodeVolumePrincipled')
        vol.label = 'Redshift Volume'
        vol.location = (220, 0)
        vol.inputs['Density'].default_value = 0.25
        nt.links.new(vol.outputs['Volume'], out.inputs['Volume'])
        mat['openxsi_redshift_shader'] = 'Redshift Volume'
    elif label == 'Redshift Architectural (Deprecated)':
        rs.build_standard_material(mat, base_color=(0.72, 0.72, 0.72), rough=0.18)
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.label = 'Redshift_Architectural'
        mat['openxsi_redshift_shader'] = 'Redshift Architectural'
    elif label == 'Redshift Matte Shadow Catcher (Deprecated)':
        nt, out = rs._clear_tree(mat)
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bsdf.label = 'Redshift_MatteShadowCatcher'
        bsdf.location = (220, 0)
        bsdf.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1.0)
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        mat['openxsi_redshift_shader'] = 'Redshift Matte Shadow Catcher'
    return mat


def create_material(context, label):
    if label in REDSHIFT_MATERIALS:
        material = _build_redshift_material(label)
        material['openxsi_material_preset'] = label
        _assign_targets(context, material)
        return material
    op, props = PRESETS[label]
    if op == 'openxsi.modeling_complete':
        # Reuse the shader builder and assign through the common slot workflow.
        from types import SimpleNamespace
        builder_context = SimpleNamespace(scene=context.scene, selected_objects=())
        recipe = modeling_completion.RECIPES[props['command']]
        material = modeling_completion.material(builder_context, recipe['preset'])
    else:
        material = bpy.data.materials.new(label)
        material.use_nodes = True
        tree = material.node_tree
        tree.nodes.clear()
        output = tree.nodes.new('ShaderNodeOutputMaterial')
        node_type, channel = {
            'DIFFUSE': ('ShaderNodeBsdfDiffuse', 'Surface'),
            'EMISSION': ('ShaderNodeEmission', 'Surface'),
            'VOLUME': ('ShaderNodeVolumePrincipled', 'Volume'),
        }.get(props.get('preset', 'PRINCIPLED'), ('ShaderNodeBsdfPrincipled', 'Surface'))
        shader = tree.nodes.new(node_type)
        shader.label = label
        shader.location.x = -250
        for name, value in PRINCIPLED_DEFAULTS.get(label, {}).items():
            socket = shader.inputs.get(name)
            if socket is not None:
                socket.default_value = value
        tree.links.new(shader.outputs[0], output.inputs[channel])
    material.name = label
    material['openxsi_material_preset'] = label
    _assign_targets(context, material)
    return material


class OPENXSI_OT_create_material_preset(bpy.types.Operator):
    bl_idname = 'openxsi.create_material_preset'
    bl_label = 'Create Material Preset'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        if self.preset not in PRESETS and self.preset not in REDSHIFT_MATERIALS:
            return {'CANCELLED'}
        create_material(context, self.preset)
        return {'FINISHED'}

    def invoke(self, context, _event):
        if self.preset not in PRESETS and self.preset not in REDSHIFT_MATERIALS:
            return {'CANCELLED'}
        material = create_material(context, self.preset)
        try:
            if not targets(context):
                __import__('footer_controls').notice(context, f'Created {material.name} in Material Library')
        except Exception:
            pass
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
    mat_items = menu_system.CATALOG.get('Material', [])
    if 'Principled BSDF (Cycles)' not in mat_items and 'More...' in mat_items:
        idx = mat_items.index('More...')
        mat_items[idx:idx] = ['Principled BSDF (Cycles)', 'Redshift>', '-']
    menu_system.CATALOG['Material/Redshift'] = [
        'Redshift Standard Material',
        'Redshift Material',
        'Redshift Material Blender',
        'Redshift Car Paint',
        'Redshift Hair',
        'Redshift Skin',
        'Redshift Incandescent',
        'Redshift Sprite',
        'Redshift Subsurface Scattering',
        'Redshift Volume',
        '-',
        'Redshift Architectural (Deprecated)',
        'Redshift Matte Shadow Catcher (Deprecated)',
        '-',
        'Redshift Shaders & Presets...',
    ]
    PRESETS['Principled BSDF (Cycles)'] = ('openxsi.render_tool', {'command': 'MATERIAL', 'preset': 'PRINCIPLED'})
    menu_system.COMMANDS['Material/Principled BSDF (Cycles)'] = (
        OPENXSI_OT_create_material_preset.bl_idname, {'preset': 'Principled BSDF (Cycles)'}
    )
    menu_system.NOTES['Material/Principled BSDF (Cycles)'] = 'Create Cycles Principled BSDF material'
    for rs_lbl in REDSHIFT_MATERIALS:
        rs_path = 'Material/Redshift/' + rs_lbl
        menu_system.COMMANDS[rs_path] = (OPENXSI_OT_create_material_preset.bl_idname, {'preset': rs_lbl})
        menu_system.NOTES[rs_path] = 'Create ' + rs_lbl + ' (Cycles GPU)'
    menu_system.COMMANDS['Material/Redshift/Redshift Shaders & Presets...'] = ('openxsi.redshift_shaders_ppg', {})
    menu_system.NOTES['Material/Redshift/Redshift Shaders & Presets...'] = 'Open Redshift Shaders & 14 Material Presets PPG'
    menu_system.COMMANDS['Material/More...'] = ('openxsi.material_manager', {})
    menu_system.NOTES['Material/More...'] = 'Open Softimage Material Manager'

    for kind, label, path in menu_system.entries('Material'):
        if kind != 'command' or path not in menu_system.COMMANDS:
            continue
        op, props = menu_system.COMMANDS[path]
        if props.get('command') == 'MATERIAL' or (
            op == 'openxsi.modeling_complete'
            and path in modeling_completion.RECIPES
            and modeling_completion.RECIPES[path]['kind'] == 'MATERIAL'
        ):
            PRESETS[label] = (op, props)
            menu_system.COMMANDS[path] = (OPENXSI_OT_create_material_preset.bl_idname, {'preset': label})
    bpy.types.Screen.openxsi_preset_material = bpy.props.PointerProperty(type=bpy.types.Material)
    bpy.utils.register_class(OPENXSI_OT_create_material_preset)
    bpy.utils.register_class(OPENXSI_PT_material_preset)
