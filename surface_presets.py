"""Cycles/EEVEE Surface shader presets for Render > Get > Shader > Surface (=):
Ambient Occlusion, 7 Softimage Toon* shaders, and Edit Conversions.
"""
import json
import bpy

SURFACE_PRESETS = (
    'Ambient Occlusion',
    'Toon Host',
    'Toon Paint',
    'Toon Paint Ambient',
    'Toon Paint Highlight',
    'Toon Paint RimLight',
    'Toon Paint Rounded',
    'Toon Paint and Host',
)


def _assign_material(context, mat):
    objs = [o for o in context.selected_objects if o.type in {'MESH', 'CURVE', 'SURFACE'}]
    if not objs and context.view_layer.objects.active and context.view_layer.objects.active.type in {'MESH', 'CURVE', 'SURFACE'}:
        objs = [context.view_layer.objects.active]
    for o in objs:
        if o.data.materials:
            o.data.materials[0] = mat
        else:
            o.data.materials.append(mat)
    return len(objs)


def build_surface_preset(name):
    mat = bpy.data.materials.new('XSI_' + name.replace(' ', '_'))
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (680, 0)

    if name == 'Ambient Occlusion':
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
        ao.location = (-220, 0)
        ao.samples = 16
        ao.inputs['Distance'].default_value = 1.0
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.location = (40, 0)
        ramp.color_ramp.elements[0].position = 0.05
        ramp.color_ramp.elements[1].position = 0.95
        em = nt.nodes.new('ShaderNodeEmission')
        em.location = (380, 0)
        nt.links.new(ao.outputs['AO'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
        return mat

    # Softimage Toon* cel-shading family
    diff = nt.nodes.new('ShaderNodeBsdfDiffuse'); diff.location = (-560, 120)
    diff.inputs['Color'].default_value = (0.78, 0.80, 0.86, 1.0)
    s2r = nt.nodes.new('ShaderNodeShaderToRGB'); s2r.location = (-360, 120)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-120, 120)
    ramp.color_ramp.interpolation = 'LINEAR' if name == 'Toon Paint Rounded' else 'CONSTANT'
    if name == 'Toon Paint Ambient':
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.30, 0.34, 0.44, 1.0)
        ramp.color_ramp.elements[1].position = 0.42
        ramp.color_ramp.elements[1].color = (0.76, 0.78, 0.86, 1.0)
    elif name == 'Toon Paint Rounded':
        ramp.color_ramp.elements[0].position = 0.12
        ramp.color_ramp.elements[0].color = (0.18, 0.20, 0.28, 1.0)
        ramp.color_ramp.elements[1].position = 0.48
        ramp.color_ramp.elements[1].color = (0.72, 0.74, 0.82, 1.0)
        e2 = ramp.color_ramp.elements.new(0.82)
        e2.color = (0.98, 0.98, 0.96, 1.0)
    else:
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.16, 0.18, 0.26, 1.0)
        ramp.color_ramp.elements[1].position = 0.35
        ramp.color_ramp.elements[1].color = (0.64, 0.67, 0.76, 1.0)
        e2 = ramp.color_ramp.elements.new(0.72)
        e2.color = (0.96, 0.96, 0.94, 1.0)

    nt.links.new(diff.outputs['BSDF'], s2r.inputs['Shader'])
    nt.links.new(s2r.outputs['Color'], ramp.inputs['Fac'])
    cur_color = ramp.outputs['Color']

    if name == 'Toon Paint Highlight':
        gloss = nt.nodes.new('ShaderNodeBsdfGlossy'); gloss.location = (-560, -140)
        gloss.inputs['Roughness'].default_value = 0.18
        gs2r = nt.nodes.new('ShaderNodeShaderToRGB'); gs2r.location = (-360, -140)
        gramp = nt.nodes.new('ShaderNodeValToRGB'); gramp.location = (-120, -140)
        gramp.color_ramp.interpolation = 'CONSTANT'
        gramp.color_ramp.elements[0].position = 0.0; gramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        gramp.color_ramp.elements[1].position = 0.72; gramp.color_ramp.elements[1].color = (0.95, 0.95, 0.92, 1.0)
        add_c = nt.nodes.new('ShaderNodeMix'); add_c.data_type = 'RGBA'; add_c.blend_type = 'ADD'; add_c.location = (180, 60)
        add_c.inputs['Factor'].default_value = 0.85
        nt.links.new(gloss.outputs['BSDF'], gs2r.inputs['Shader'])
        nt.links.new(gs2r.outputs['Color'], gramp.inputs['Fac'])
        nt.links.new(cur_color, add_c.inputs['A'])
        nt.links.new(gramp.outputs['Color'], add_c.inputs['B'])
        cur_color = add_c.outputs['Result']

    elif name == 'Toon Paint RimLight':
        lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.location = (-360, -160); lw.inputs['Blend'].default_value = 0.42
        rramp = nt.nodes.new('ShaderNodeValToRGB'); rramp.location = (-120, -160)
        rramp.color_ramp.interpolation = 'CONSTANT'
        rramp.color_ramp.elements[0].position = 0.0; rramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        rramp.color_ramp.elements[1].position = 0.68; rramp.color_ramp.elements[1].color = (0.85, 0.92, 1.0, 1.0)
        add_c = nt.nodes.new('ShaderNodeMix'); add_c.data_type = 'RGBA'; add_c.blend_type = 'ADD'; add_c.location = (180, 60)
        add_c.inputs['Factor'].default_value = 0.75
        nt.links.new(lw.outputs['Facing'], rramp.inputs['Fac'])
        nt.links.new(cur_color, add_c.inputs['A'])
        nt.links.new(rramp.outputs['Color'], add_c.inputs['B'])
        cur_color = add_c.outputs['Result']

    if name in {'Toon Host', 'Toon Paint and Host'}:
        lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.location = (-360, -180); lw.inputs['Blend'].default_value = 0.30
        eramp = nt.nodes.new('ShaderNodeValToRGB'); eramp.location = (-120, -180)
        eramp.color_ramp.interpolation = 'CONSTANT'
        eramp.color_ramp.elements[0].position = 0.0; eramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        eramp.color_ramp.elements[1].position = 0.78; eramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        em_fill = nt.nodes.new('ShaderNodeEmission'); em_fill.location = (220, 120)
        em_ink = nt.nodes.new('ShaderNodeEmission'); em_ink.location = (220, -120)
        em_ink.inputs['Color'].default_value = (0.02, 0.02, 0.03, 1.0)
        mix_s = nt.nodes.new('ShaderNodeMixShader'); mix_s.location = (460, 0)
        nt.links.new(lw.outputs['Facing'], eramp.inputs['Fac'])
        if name == 'Toon Host':
            em_fill.inputs['Color'].default_value = (0.85, 0.85, 0.85, 1.0)
        else:
            nt.links.new(cur_color, em_fill.inputs['Color'])
        nt.links.new(eramp.outputs['Color'], mix_s.inputs['Fac'])
        nt.links.new(em_fill.outputs['Emission'], mix_s.inputs[1])
        nt.links.new(em_ink.outputs['Emission'], mix_s.inputs[2])
        nt.links.new(mix_s.outputs['Shader'], out.inputs['Surface'])
    else:
        em = nt.nodes.new('ShaderNodeEmission'); em.location = (420, 0)
        nt.links.new(cur_color, em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])

    mat['openxsi_surface_preset'] = name
    return mat


class OPENXSI_OT_surface_preset(bpy.types.Operator):
    bl_idname = 'openxsi.surface_preset'
    bl_label = 'Assign Surface Shader Preset'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty(default='Ambient Occlusion')

    def execute(self, context):
        mat = build_surface_preset(self.preset)
        cnt = _assign_material(context, mat)
        self.report({'INFO'}, f'Created {mat.name} (assigned to {cnt} object(s))')
        return {'FINISHED'}


class OPENXSI_OT_edit_shader_conversions(bpy.types.Operator):
    bl_idname = 'openxsi.edit_shader_conversions'
    bl_label = 'Edit Shader Conversions'

    def execute(self, context):
        obj = context.view_layer.objects.active
        mat = obj.active_material if (obj and hasattr(obj, 'active_material')) else None
        if mat and mat.get('openxsi_material_conversion'):
            try:
                rep = json.loads(mat['openxsi_material_conversion'])
                self.report({'INFO'}, f'{mat.name}: {rep.get("status")} ({rep.get("source_shader", "?")})')
            except (ValueError, TypeError):
                pass
        if not bpy.app.background:
            __import__('redshift_shaders').open_shader_ppg(context)
        return {'FINISHED'}


CLASSES = (OPENXSI_OT_surface_preset, OPENXSI_OT_edit_shader_conversions)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
