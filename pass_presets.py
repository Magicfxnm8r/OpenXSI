"""Softimage 2015 Render Pass presets (11 missing New Pass entries) + Render Selected Passes."""
import bpy

PRESETS = (
    'Based on Layers',
    'RGBA Matte',
    'White Matte',
    'Isolate Matte',
    'Selective Shadow',
    'Image Based Lighting',
    'Caustics',
    'Global Illumination',
    'Lens Flare',
    'Toon',
)


def _unique_name(scene, base):
    name = base.replace(' ', '_')
    if name not in scene.view_layers:
        return name
    i = 1
    while f'{name}_{i}' in scene.view_layers:
        i += 1
    return f'{name}_{i}'


def _ensure_flat_mat(name, color, holdout=False):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    if holdout:
        sh = nt.nodes.new('ShaderNodeHoldout')
        nt.links.new(sh.outputs['Holdout'], out.inputs['Surface'])
    else:
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = (*color[:3], 1.0)
        em.inputs['Strength'].default_value = 1.0
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return mat


def _ensure_toon_mat(name='OpenXSI_Toon_Pass'):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (560, 0)
    diff = nt.nodes.new('ShaderNodeBsdfDiffuse'); diff.location = (-360, 0)
    s2r = nt.nodes.new('ShaderNodeShaderToRGB'); s2r.location = (-160, 0)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (60, 0)
    ramp.color_ramp.interpolation = 'CONSTANT'
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.0; e0.color = (0.14, 0.16, 0.22, 1.0)
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.35; e1.color = (0.56, 0.58, 0.64, 1.0)
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.94, 0.94, 0.92, 1.0)
    em = nt.nodes.new('ShaderNodeEmission'); em.location = (340, 0)
    nt.links.new(diff.outputs['BSDF'], s2r.inputs['Shader'])
    nt.links.new(s2r.outputs['Color'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return mat


def create_pass_preset(context, preset):
    """Create a real Blender View Layer configured to match Softimage's New Pass preset."""
    import pass_manager as pm
    sc = context.scene
    pm.ensure(sc, context.view_layer)
    name = _unique_name(sc, preset)
    pm.duplicate(context, name)
    layer = sc.view_layers.get(name)
    p = pm.active(sc)
    if layer is None or p is None:
        raise RuntimeError('Failed to create pass layer')

    p.native_note = f'Preset: {preset}'
    if preset == 'Based on Layers':
        p.use_scene_settings = True
    elif preset == 'Global Illumination':
        p.use_scene_renderer = False; p.engine = 'CYCLES'
        p.use_scene_settings = False
        sc.render.engine = 'CYCLES'
        sc.cycles.max_bounces = 12
        sc.cycles.diffuse_bounces = 4
        sc.cycles.glossy_bounces = 4
        layer.use_pass_diffuse_indirect = True
        layer.use_pass_glossy_indirect = True
        pm.capture(sc)
    elif preset == 'Caustics':
        p.use_scene_renderer = False; p.engine = 'CYCLES'
        p.use_scene_settings = False
        sc.render.engine = 'CYCLES'
        sc.cycles.caustics_reflective = True
        sc.cycles.caustics_refractive = True
        sc.cycles.transmission_bounces = 12
        sc.cycles.sample_clamp_indirect = 0.0
        pm.capture(sc)
    elif preset == 'Image Based Lighting':
        p.use_scene_renderer = False; p.engine = 'CYCLES'
        sc.render.engine = 'CYCLES'
        layer.use_pass_environment = True
        if sc.world is None:
            sc.world = bpy.data.worlds.new('IBL_World')
        pm.capture(sc)
    elif preset == 'White Matte':
        p.use_scene_settings = False
        sc.render.film_transparent = True
        layer.material_override = _ensure_flat_mat('OpenXSI_White_Matte', (1.0, 1.0, 1.0))
        pm.capture(sc)
    elif preset == 'Isolate Matte':
        p.use_scene_settings = False
        sc.render.film_transparent = True
        sel = {o.name for o in context.selected_objects if o.type == 'MESH'}
        if sel:
            white = _ensure_flat_mat('OpenXSI_White_Matte', (1.0, 1.0, 1.0))
            layer.material_override = white
            for entry in p.visibility:
                if entry.object and entry.object.type == 'MESH':
                    entry.render = (entry.object.name in sel)
        else:
            layer.material_override = _ensure_flat_mat('OpenXSI_White_Matte', (1.0, 1.0, 1.0))
        pm.capture(sc)
    elif preset == 'RGBA Matte':
        p.use_scene_settings = False
        sc.render.film_transparent = True
        if hasattr(layer, 'use_pass_cryptomatte_object'):
            layer.use_pass_cryptomatte_object = True
            layer.pass_cryptomatte_depth = 6
        pm.capture(sc)
    elif preset == 'Selective Shadow':
        p.use_scene_renderer = False; p.engine = 'CYCLES'
        p.use_scene_settings = False
        sc.render.engine = 'CYCLES'
        sc.render.film_transparent = True
        if hasattr(layer, 'cycles') and hasattr(layer.cycles, 'use_pass_shadow_catcher'):
            layer.cycles.use_pass_shadow_catcher = True
        if hasattr(layer, 'use_pass_shadow'):
            layer.use_pass_shadow = True
        pm.capture(sc)
    elif preset == 'Lens Flare':
        layer.use_pass_emit = True
        layer.use_pass_glossy_direct = True
        p.native_note = 'Preset: Lens Flare (Emit + Glossy Direct passes enabled)'
        pm.capture(sc)
    elif preset == 'Toon':
        p.use_scene_renderer = False; p.engine = 'BLENDER_EEVEE'
        p.use_scene_settings = False
        sc.render.engine = 'BLENDER_EEVEE'
        layer.material_override = _ensure_toon_mat()
        pm.capture(sc)
    pm.apply(sc)
    return layer.name


class OPENXSI_OT_pass_preset(bpy.types.Operator):
    bl_idname = 'openxsi.pass_preset'
    bl_label = 'New Pass Preset'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty(default='Global Illumination')

    def execute(self, context):
        try:
            name = create_pass_preset(context, self.preset)
            self.report({'INFO'}, f'Created pass "{name}" ({self.preset})')
            return {'FINISHED'}
        except (ValueError, RuntimeError, AttributeError) as err:
            self.report({'WARNING'}, str(err))
            return {'CANCELLED'}


class OPENXSI_OT_pass_preset_more(bpy.types.Operator):
    bl_idname = 'openxsi.pass_preset_more'
    bl_label = 'New Pass Preset...'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.EnumProperty(
        name='Preset',
        items=[(n, n, '') for n in PRESETS],
        default='Global Illumination',
    )

    def invoke(self, context, _event):
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def execute(self, context):
        return bpy.ops.openxsi.pass_preset('EXEC_DEFAULT', preset=self.preset)


class OPENXSI_OT_render_selected_passes(bpy.types.Operator):
    bl_idname = 'openxsi.render_selected_passes'
    bl_label = 'Render Selected Passes'

    def execute(self, context):
        import pass_manager as pm
        sc = context.scene
        selected = [p.name for p in sc.openxsi_passes if p.get('openxsi_selected') and p.name in sc.view_layers]
        if not selected:
            selected = [context.view_layer.name]
        orig = context.view_layer.name
        rendered = 0
        try:
            for pname in selected:
                pm.activate(context, pname)
                res = bpy.ops.openxsi.pass_render('EXEC_DEFAULT', animation=False, write_frame=True)
                if res == {'FINISHED'}:
                    rendered += 1
        finally:
            if orig in sc.view_layers:
                pm.activate(context, orig)
        self.report({'INFO'}, f'Rendered {rendered} selected pass(es)')
        return {'FINISHED'}


CLASSES = (
    OPENXSI_OT_pass_preset,
    OPENXSI_OT_pass_preset_more,
    OPENXSI_OT_render_selected_passes,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
