"""Redshift 3.0.67 for Softimage -> Blender 5.3 Cycles shaders, 14 Material presets,
.scn graph translators, and Softimage 2015 SP2 Shader Library PPG.
"""
import json
import math
import bpy

PPG_FLAG = 'openxsi_rs_shaders_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}
HITS = {}
MODALS = set()

# Exact 14 built-in presets listed in Redshift 3.0.67 Material.html
RS_MATERIAL_PRESETS = {
    'Glass': dict(base=(1.0, 1.0, 1.0), rough=0.0, metal=0.0, ior=1.52, trans=1.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Tinted Glass': dict(base=(0.25, 0.72, 0.62), rough=0.02, metal=0.0, ior=1.52, trans=0.95, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Water': dict(base=(0.92, 0.98, 1.0), rough=0.0, metal=0.0, ior=1.333, trans=1.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Plastic': dict(base=(0.18, 0.44, 0.78), rough=0.18, metal=0.0, ior=1.49, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.6),
    'Aluminium': dict(base=(0.91, 0.92, 0.93), rough=0.16, metal=1.0, ior=1.44, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Copper': dict(base=(0.95, 0.64, 0.54), rough=0.18, metal=1.0, ior=1.1, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Gold': dict(base=(1.0, 0.77, 0.34), rough=0.14, metal=1.0, ior=0.47, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Iron': dict(base=(0.56, 0.57, 0.58), rough=0.28, metal=1.0, ior=2.9, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Lead': dict(base=(0.62, 0.60, 0.64), rough=0.36, metal=1.0, ior=2.0, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Platinum': dict(base=(0.83, 0.81, 0.78), rough=0.15, metal=1.0, ior=2.3, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Silver': dict(base=(0.97, 0.96, 0.91), rough=0.08, metal=1.0, ior=0.18, trans=0.0, sss=0.0, sss_r=(1.0, 1.0, 1.0), sss_s=0.0, coat=0.0),
    'Milky Coffee': dict(base=(0.48, 0.31, 0.19), rough=0.08, metal=0.0, ior=1.35, trans=0.0, sss=0.8, sss_r=(0.9, 0.55, 0.32), sss_s=0.08, coat=0.7),
    'Jade': dict(base=(0.14, 0.56, 0.34), rough=0.16, metal=0.0, ior=1.60, trans=0.0, sss=0.85, sss_r=(0.45, 0.95, 0.55), sss_s=0.14, coat=0.5),
    'Paper': dict(base=(0.88, 0.86, 0.82), rough=0.88, metal=0.0, ior=1.45, trans=0.0, sss=0.25, sss_r=(1.0, 0.95, 0.85), sss_s=0.02, coat=0.0),
}

SHADER_TYPES = (
    'Standard Material',
    'Redshift Material',
    'Material Blender',
    'Car Paint',
    'Skin',
    'Principled Hair',
)


def _clear_tree(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (620, 0)
    return nt, out


def _rgba(rgb):
    return (float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)


def build_standard_material(mat, base_color=(0.72, 0.74, 0.78), metal=0.0, rough=0.28,
                            ior=1.5, trans=0.0, sss=0.0, sheen=0.0, coat=0.0, coat_rough=0.06,
                            thin_film_nm=0.0, thin_film_ior=1.45, emission=(0.0, 0.0, 0.0), emission_str=0.0,
                            diffuse_rough=0.0, alpha=1.0):
    nt, out = _clear_tree(mat)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.label = 'Redshift Standard Material'
    bsdf.location = (220, 0)
    bsdf.inputs['Base Color'].default_value = _rgba(base_color)
    bsdf.inputs['Metallic'].default_value = float(metal)
    bsdf.inputs['Roughness'].default_value = float(rough)
    bsdf.inputs['IOR'].default_value = float(ior)
    bsdf.inputs['Diffuse Roughness'].default_value = float(diffuse_rough)
    bsdf.inputs['Transmission Weight'].default_value = float(trans)
    bsdf.inputs['Subsurface Weight'].default_value = float(sss)
    bsdf.inputs['Sheen Weight'].default_value = float(sheen)
    bsdf.inputs['Coat Weight'].default_value = float(coat)
    bsdf.inputs['Coat Roughness'].default_value = float(coat_rough)
    bsdf.inputs['Thin Film Thickness'].default_value = float(thin_film_nm)
    bsdf.inputs['Thin Film IOR'].default_value = float(thin_film_ior)
    bsdf.inputs['Emission Color'].default_value = _rgba(emission)
    bsdf.inputs['Emission Strength'].default_value = float(emission_str)
    bsdf.inputs['Alpha'].default_value = float(alpha)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = 'Standard Material'
    return mat


def build_rs_material(mat, preset='Gold'):
    p = RS_MATERIAL_PRESETS.get(preset, RS_MATERIAL_PRESETS['Gold'])
    nt, out = _clear_tree(mat)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.label = f'Redshift Material ({preset})'
    bsdf.location = (220, 0)
    bsdf.inputs['Base Color'].default_value = _rgba(p['base'])
    bsdf.inputs['Metallic'].default_value = float(p['metal'])
    bsdf.inputs['Roughness'].default_value = float(p['rough'])
    bsdf.inputs['IOR'].default_value = float(p['ior'])
    bsdf.inputs['Transmission Weight'].default_value = float(p['trans'])
    bsdf.inputs['Subsurface Weight'].default_value = float(p['sss'])
    bsdf.inputs['Subsurface Radius'].default_value = tuple(p['sss_r'])
    bsdf.inputs['Subsurface Scale'].default_value = float(p['sss_s'])
    bsdf.inputs['Coat Weight'].default_value = float(p['coat'])
    bsdf.inputs['Coat Roughness'].default_value = 0.05
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = f'Redshift Material:{preset}'
    return mat


def build_material_blender(mat, base_color=(0.86, 0.88, 0.90), base_metal=1.0, base_rough=0.10,
                           layer_color=(0.30, 0.22, 0.14), layer_rough=0.82, blend=0.45, additive=False):
    nt, out = _clear_tree(mat)
    b0 = nt.nodes.new('ShaderNodeBsdfPrincipled'); b0.label = 'Base Material'; b0.location = (0, 140)
    b0.inputs['Base Color'].default_value = _rgba(base_color)
    b0.inputs['Metallic'].default_value = float(base_metal)
    b0.inputs['Roughness'].default_value = float(base_rough)
    b1 = nt.nodes.new('ShaderNodeBsdfPrincipled'); b1.label = 'Layer 1 Material'; b1.location = (0, -180)
    b1.inputs['Base Color'].default_value = _rgba(layer_color)
    b1.inputs['Metallic'].default_value = 0.0
    b1.inputs['Roughness'].default_value = float(layer_rough)
    noise = nt.nodes.new('ShaderNodeTexNoise'); noise.label = 'Layer 1 Blend Mask'; noise.location = (-260, -40)
    noise.inputs['Scale'].default_value = 6.5
    noise.inputs['Detail'].default_value = 6.0
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.label = 'Blend Remap'; ramp.location = (-40, -40)
    ramp.color_ramp.elements[0].position = max(0.05, min(0.9, 1.0 - float(blend) - 0.12))
    ramp.color_ramp.elements[1].position = max(0.1, min(0.95, 1.0 - float(blend) + 0.12))
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    if additive:
        add = nt.nodes.new('ShaderNodeAddShader'); add.label = 'Material Blender (Additive)'; add.location = (360, 0)
        nt.links.new(b0.outputs['BSDF'], add.inputs[0])
        nt.links.new(b1.outputs['BSDF'], add.inputs[1])
        nt.links.new(add.outputs['Shader'], out.inputs['Surface'])
    else:
        mix = nt.nodes.new('ShaderNodeMixShader'); mix.label = 'Material Blender'; mix.location = (360, 0)
        nt.links.new(ramp.outputs['Color'], mix.inputs['Fac'])
        nt.links.new(b0.outputs['BSDF'], mix.inputs[1])
        nt.links.new(b1.outputs['BSDF'], mix.inputs[2])
        nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = 'Material Blender'
    return mat


def build_car_paint(mat, pigment=(0.06, 0.22, 0.62), edge_color=(0.01, 0.04, 0.16),
                    edge_curve=0.45, flake_scale=180.0, flake_weight=0.35, coat_rough=0.03):
    nt, out = _clear_tree(mat)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.label = 'Edge Falloff'; lw.location = (-420, 120)
    lw.inputs['Blend'].default_value = float(edge_curve)
    mix_col = nt.nodes.new('ShaderNodeMix'); mix_col.data_type = 'RGBA'; mix_col.label = 'Pigment -> Edge'; mix_col.location = (-180, 160)
    mix_col.inputs['A'].default_value = _rgba(pigment)
    mix_col.inputs['B'].default_value = _rgba(edge_color)
    nt.links.new(lw.outputs['Facing'], mix_col.inputs['Factor'])

    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.label = 'Metallic Flakes'; vor.location = (-420, -140)
    vor.inputs['Scale'].default_value = float(flake_scale)
    vor.feature = 'F1'
    bump = nt.nodes.new('ShaderNodeBump'); bump.label = 'Flake Normals'; bump.location = (-180, -140)
    bump.inputs['Strength'].default_value = float(flake_weight) * 0.35
    bump.inputs['Distance'].default_value = 0.002
    nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])

    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.label = 'Redshift Car Paint'; bsdf.location = (180, 0)
    nt.links.new(mix_col.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.72
    bsdf.inputs['Roughness'].default_value = 0.24
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = float(coat_rough)
    bsdf.inputs['Coat IOR'].default_value = 1.56
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = 'Car Paint'
    return mat


def build_skin(mat, base_color=(0.76, 0.54, 0.43), radius_scale=0.05,
               shallow=(1.0, 0.78, 0.62), deep=(0.88, 0.22, 0.14),
               primary_rough=0.38, secondary_coat=0.30):
    nt, out = _clear_tree(mat)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.label = 'Redshift Skin (3-Layer SSS)'; bsdf.location = (200, 0)
    bsdf.inputs['Base Color'].default_value = _rgba(base_color)
    bsdf.inputs['Subsurface Weight'].default_value = 1.0
    # Blend Shallow / Mid / Deep scatter tint into Cycles Random Walk SSS Radius.
    avg_r = (
        0.35 * shallow[0] + 0.65 * deep[0],
        0.35 * shallow[1] + 0.65 * deep[1],
        0.35 * shallow[2] + 0.65 * deep[2],
    )
    bsdf.subsurface_method = 'RANDOM_WALK_SKIN'
    bsdf.inputs['Subsurface Radius'].default_value = avg_r
    bsdf.inputs['Subsurface Scale'].default_value = float(radius_scale)
    if 'Subsurface IOR' in bsdf.inputs:
        bsdf.inputs['Subsurface IOR'].default_value = 1.4
    bsdf.inputs['Roughness'].default_value = float(primary_rough)
    bsdf.inputs['Specular IOR Level'].default_value = 0.55
    bsdf.inputs['Coat Weight'].default_value = float(secondary_coat)
    bsdf.inputs['Coat Roughness'].default_value = 0.22
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = 'Skin'
    return mat


def build_principled_hair(mat, melanin=0.65, redness=0.35, tint=(1.0, 1.0, 1.0),
                          rough=0.30, radial_rough=0.30, angle_shift_deg=3.0, ior=1.55):
    nt, out = _clear_tree(mat)
    hair = nt.nodes.new('ShaderNodeBsdfHairPrincipled'); hair.label = 'Redshift Principled Hair'; hair.location = (220, 0)
    hair.parametrization = 'MELANIN'
    hair.inputs['Melanin'].default_value = float(melanin)
    hair.inputs['Melanin Redness'].default_value = float(redness)
    hair.inputs['Tint'].default_value = _rgba(tint)
    hair.inputs['Roughness'].default_value = float(rough)
    hair.inputs['Radial Roughness'].default_value = float(radial_rough)
    hair.inputs['Offset'].default_value = math.radians(float(angle_shift_deg))
    hair.inputs['IOR'].default_value = float(ior)
    nt.links.new(hair.outputs['BSDF'], out.inputs['Surface'])
    mat['openxsi_redshift_shader'] = 'Principled Hair'
    return mat


def _col3(val, default):
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        try:
            return (float(val[0]), float(val[1]), float(val[2]))
        except (ValueError, TypeError):
            pass
    return default


def _num(val, default):
    try:
        return float(val)
    except (ValueError, TypeError):
        return float(default)


def translate_scn_redshift(material, entry, obj, source, graph_class):
    """Translate additional Redshift 3.0.67 surface progids from .scn exports to Cycles."""
    import redshift_cycles
    native = redshift_cycles.surface(entry)
    progid = str(native.get('progid', ''))
    low = progid.lower()
    p = native.get('parameters', {}) or {}
    if 'standard' in low:
        build_standard_material(
            material,
            base_color=_col3(p.get('base_color'), (0.72, 0.74, 0.78)),
            metal=_num(p.get('metalness'), 0.0),
            rough=_num(p.get('refl_roughness'), 0.28),
            ior=_num(p.get('refl_ior'), 1.5),
            trans=_num(p.get('refr_weight'), 0.0),
            sss=_num(p.get('ms_amount'), 0.0),
            sheen=_num(p.get('sheen_weight'), 0.0),
            coat=_num(p.get('coat_weight'), 0.0),
            coat_rough=_num(p.get('coat_roughness'), 0.06),
            thin_film_nm=_num(p.get('thinfilm_thickness'), 0.0),
            thin_film_ior=_num(p.get('thinfilm_ior'), 1.45),
            emission=_col3(p.get('emission_color'), (0.0, 0.0, 0.0)),
            emission_str=_num(p.get('emission_weight'), 0.0),
            diffuse_rough=_num(p.get('diffuse_roughness'), 0.0),
            alpha=_num(p.get('opacity_color', [1, 1, 1])[0] if isinstance(p.get('opacity_color'), (list, tuple)) else p.get('opacity', 1.0), 1.0),
        )
    elif 'carpaint' in low:
        build_car_paint(
            material,
            pigment=_col3(p.get('diffuse_color'), (0.06, 0.22, 0.62)),
            edge_color=_col3(p.get('spec_sec_color'), (0.01, 0.04, 0.16)),
            flake_scale=max(20.0, _num(p.get('flake_scale'), 180.0)),
            flake_weight=_num(p.get('flake_weight'), 0.35),
            coat_rough=_num(p.get('clearcoat_roughness'), 0.03),
        )
    elif 'skin' in low:
        build_skin(
            material,
            base_color=_col3(p.get('overall_color'), (0.76, 0.54, 0.43)),
            radius_scale=_num(p.get('radius_scale'), 0.05),
            shallow=_col3(p.get('shallow_color'), (1.0, 0.78, 0.62)),
            deep=_col3(p.get('deep_color'), (0.88, 0.22, 0.14)),
            primary_rough=_num(p.get('refl_roughness0'), 0.38),
            secondary_coat=_num(p.get('refl_weight1'), 0.30),
        )
    elif 'hair' in low:
        build_principled_hair(
            material,
            melanin=_num(p.get('melanin'), 0.65),
            redness=_num(p.get('melanin_redness'), 0.35),
            tint=_col3(p.get('tint'), (1.0, 1.0, 1.0)),
            rough=_num(p.get('roughness'), 0.30),
            radial_rough=_num(p.get('radial_roughness'), 0.30),
            angle_shift_deg=_num(p.get('angle_shift'), 3.0),
            ior=_num(p.get('ior'), 1.55),
        )
    elif 'material-blender' in low or 'materialblender' in low:
        build_material_blender(
            material,
            base_color=_col3(p.get('baseColor'), (0.86, 0.88, 0.90)),
            layer_color=_col3(p.get('layerColor1'), (0.30, 0.22, 0.14)),
            blend=_num(p.get('blendColor1', [0.45])[0] if isinstance(p.get('blendColor1'), (list, tuple)) else p.get('blendColor1'), 0.45),
            additive=bool(p.get('additiveMode1', False)),
        )
    elif 'matte' in low and 'shadow' in low:
        # Legacy Redshift Matte Shadow Catcher shader -> Cycles Principled + Redshift_Matte_Parameters metadata
        build_standard_material(
            material,
            base_color=_col3(p.get('diffuse_color') or p.get('background'), (0.8, 0.8, 0.8)),
            rough=max(0.0, min(1.0, 1.0 - _num(p.get('refl_gloss'), 0.9))),
            metal=0.0,
        )
        if obj is not None and obj.type == 'MESH':
            sh_c = _col3(p.get('shadow_color'), (0.0, 0.0, 0.0))
            mp = {
                'MatteEnable': True,
                'MatteShowBackground': bool(p.get('background_is_env', True)),
                'MatteApplyToSecondaryRays': True,
                'MatteAffectedByMatteLights': bool(p.get('catch_diffuse', False)),
                'MatteAlpha': _num(p.get('background_alpha'), 1.0),
                'MatteReflectionScale': _num(p.get('refl_weight'), 1.0) if bool(p.get('catch_reflection', False)) else 0.0,
                'MatteRefractionScale': 0.0,
                'MatteDiffuseScale': _num(p.get('diffuse_weight'), 1.0) if bool(p.get('catch_diffuse', False)) else 0.0,
                'MatteShadowEnable': bool(p.get('catch_shadows', True)),
                'MatteReceiveShadowsFromMattes': True,
                'MatteShadowAffectsAlpha': _num(p.get('shadow_alpha'), 0.0) > 0.01,
                'MatteShadowColor_R': sh_c[0], 'MatteShadowColor_G': sh_c[1], 'MatteShadowColor_B': sh_c[2],
                'MatteShadowTransparency': _num(p.get('shadow_transparency'), 0.0),
            }
            obj['openxsi_rs_matte'] = json.dumps(mp, sort_keys=True)
            if hasattr(obj, 'is_shadow_catcher'):
                obj.is_shadow_catcher = bool(mp['MatteShadowEnable'])
            obj['openxsi_shadow_catcher'] = bool(mp['MatteShadowEnable'])
    elif progid.startswith('Redshift.material.'):
        build_standard_material(
            material,
            base_color=_col3(p.get('diffuse_color'), (0.72, 0.74, 0.78)),
            metal=_num(p.get('refl_metalness'), 0.0),
            rough=_num(p.get('refl_roughness'), 0.28),
            ior=_num(p.get('refl_ior'), 1.5),
            trans=_num(p.get('refr_weight'), 0.0),
            sss=_num(p.get('ms_amount'), 0.0),
            sheen=_num(p.get('sheen_weight'), 0.0),
            coat=_num(p.get('coat_weight'), 0.0),
            coat_rough=_num(p.get('coat_roughness'), 0.06),
            emission=_col3(p.get('emission_color'), (0.0, 0.0, 0.0)),
            emission_str=_num(p.get('emission_weight'), 0.0),
            diffuse_rough=_num(p.get('diffuse_roughness'), 0.0),
        )
    else:
        return None
    # Wire any connected texture, bump/normal, and displacement links from the .scn graph onto the translated Principled BSDF!
    links = native.get('links', {}) or {}
    root = entry.get('nodes', {}).get(entry.get('root', ''), {})
    nt = material.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) if nt else None
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) if nt else None
    if bsdf is not None and out is not None and graph_class is not None:
        try:
            uv_def = root.get('parameters', {}).get('UV') or 'Texture_Projection'
            graph = graph_class(nt, entry['nodes'], obj, source, uv_def)
            tex_map = (
                (('base_color', 'diffuse_color', 'overall_color'), 'Base Color'),
                (('refl_roughness', 'refl_roughness0'), 'Roughness'),
                (('metalness', 'refl_metalness'), 'Metallic'),
                (('refr_weight',), 'Transmission Weight'),
                (('coat_weight', 'refl_weight1'), 'Coat Weight'),
                (('coat_roughness', 'clearcoat_roughness'), 'Coat Roughness'),
                (('emission_color',), 'Emission Color'),
                (('opacity_color', 'opacity', 'cutout_opacity'), 'Alpha'),
            )
            for src_keys, dst_sock in tex_map:
                if dst_sock not in bsdf.inputs:
                    continue
                for sk in src_keys:
                    if sk in links:
                        try:
                            nt.links.new(graph.socket(links[sk]), bsdf.inputs[dst_sock])
                        except Exception:
                            pass
                        break
            # Bump / Normal map (official Redshift inputType: 0=Height, 1=Object-Space Normal, 2=Tangent-Space Normal)
            bump_key = links.get('bump_input') or root.get('links', {}).get('normal')
            if bump_key and bump_key in entry.get('nodes', {}):
                bump = entry['nodes'][bump_key]
                bp = bump.get('parameters', {}) or {}
                if bp.get('inuse', True) and 'input' in (bump.get('links') or {}):
                    bpid = str(bump.get('progid', ''))
                    if 'bumpgenerator' in bpid.lower() and int(bp.get('inputType', 0)) in {1, 2}:
                        nmap = graph.node('ShaderNodeNormalMap', 'Redshift normal map')
                        nmap.space = 'OBJECT' if int(bp.get('inputType', 0)) == 1 else 'TANGENT'
                        if nmap.space == 'TANGENT' and obj and getattr(obj.data, 'uv_layers', None) and uv_def in obj.data.uv_layers:
                            nmap.uv_map = uv_def
                        nmap.inputs['Strength'].default_value = 2.0 if nmap.space == 'TANGENT' else max(0.0, min(10.0, _num(bp.get('scale'), 1.0)))
                        nt.links.new(graph.socket(bump['links']['input']), nmap.inputs['Color'])
                        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
                    else:
                        bnode = graph.node('ShaderNodeBump', 'Redshift height bump (approximate units)')
                        bnode.inputs['Distance'].default_value = _num(bp.get('scale'), 0.2)
                        nt.links.new(graph.socket(bump['links']['input']), bnode.inputs['Height'])
                        nt.links.new(bnode.outputs['Normal'], bsdf.inputs['Normal'])
            # Displacement map
            disp_key = root.get('links', {}).get('displacement')
            if disp_key and disp_key in entry.get('nodes', {}):
                disp = entry['nodes'][disp_key]
                dp = disp.get('parameters', {}) or {}
                if 'texMap' in (disp.get('links') or {}):
                    dnode = graph.node('ShaderNodeDisplacement', 'Redshift displacement (bump-safe approximate)')
                    dnode.inputs['Midlevel'].default_value = 0.0
                    dnode.inputs['Scale'].default_value = _num(dp.get('scale'), 1.0)
                    nt.links.new(graph.socket(disp['links']['texMap']), dnode.inputs['Height'])
                    nt.links.new(dnode.outputs['Displacement'], out.inputs['Displacement'])
        except Exception:
            pass
    report = {'status': 'approximated', 'source_shader': progid, 'warnings': ['Redshift 3.0.67 shader approximated in Cycles.']}
    material['openxsi_native_texture_binding'] = entry.get('root', '')
    material['openxsi_redshift_conversion'] = 'redshift-shader-v1'
    material['openxsi_source_shader_graph'] = json.dumps(entry, sort_keys=True)
    material['openxsi_material_conversion'] = json.dumps(report, sort_keys=True)
    return report


def _close_win(win_ptr):
    win = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == win_ptr), None)
    SESSIONS.pop(win_ptr, None)
    HITS.pop(win_ptr, None)
    MODALS.discard(win_ptr)
    if win is not None:
        try:
            with bpy.context.temp_override(window=win):
                bpy.ops.wm.window_close()
        except RuntimeError:
            pass


def _assign_from_session(context, sess):
    objs = [o for o in context.selected_objects if o.type == 'MESH']
    if not objs and context.view_layer.objects.active and context.view_layer.objects.active.type == 'MESH':
        objs = [context.view_layer.objects.active]
    if not objs:
        raise ValueError('Select a mesh object to assign shader')
    sh_type = sess['shader_type']
    preset = sess['preset']
    mname = f'RS_{sh_type.replace(" ", "_")}' + (f'_{preset}' if sh_type == 'Redshift Material' else '')
    mat = bpy.data.materials.new(mname)
    if sh_type == 'Standard Material':
        build_standard_material(mat, rough=sess['rough'], metal=sess['metal'], coat=sess['coat'], thin_film_nm=sess['thin_film'])
    elif sh_type == 'Redshift Material':
        build_rs_material(mat, preset=preset)
    elif sh_type == 'Material Blender':
        build_material_blender(mat, blend=sess['blend'], additive=sess['additive'])
    elif sh_type == 'Car Paint':
        build_car_paint(mat, flake_weight=sess['flake'], coat_rough=max(0.01, sess['rough'] * 0.25))
    elif sh_type == 'Skin':
        build_skin(mat, radius_scale=max(0.005, sess['sss_scale']), primary_rough=sess['rough'])
    elif sh_type == 'Principled Hair':
        build_principled_hair(mat, melanin=sess['melanin'], redness=sess['redness'], rough=sess['rough'])
    for o in objs:
        if o.data.materials:
            o.data.materials[0] = mat
        else:
            o.data.materials.append(mat)
    return mat.name, len(objs)


def _draw_shader_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    import softimage_ppg as ppg

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx, gw = 6, lw - 12
    ix, iw = gx + 8, gw - 16
    sh = sess['shader_type']

    p.background('Redshift Shaders & Presets')
    y = 48
    p.group(gx, y, gw, 66, 'Shader Type')
    p.choice(ix, y + 18, iw, 'SH_TYPE', 'Shader', sh, box_x=ix + 96)
    p.choice(ix, y + 41, iw, 'PRESET', 'Preset', sess['preset'], box_x=ix + 96, enabled=(sh == 'Redshift Material'))
    y += 74

    p.group(gx, y, gw, 126, f'{sh} Parameters')
    if sh == 'Standard Material':
        p.slider(ix, y + 20, iw, 'rough', 'Roughness', sess['rough'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 43, iw, 'metal', 'Metalness', sess['metal'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 66, iw, 'coat', 'Coat Weight', sess['coat'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 89, iw, 'thin_film', 'Thin Film (nm)', sess['thin_film'], 0.0, 900.0, fmt='{:.0f}', box_x=ix + 114, val_w=42)
    elif sh == 'Redshift Material':
        pr = RS_MATERIAL_PRESETS[sess['preset']]
        p.text(ix, y + 26, f'Preset: {sess["preset"]}  (14 built-in presets)', size=10.2, bold=True)
        p.text(ix, y + 50, f'Rough={pr["rough"]:.2f}  Metal={pr["metal"]:.1f}  IOR={pr["ior"]:.2f}', size=9.8, color=ppg.COLORS['muted'])
        p.text(ix, y + 72, f'Trans={pr["trans"]:.2f}  SSS={pr["sss"]:.2f}  Coat={pr["coat"]:.2f}', size=9.8, color=ppg.COLORS['muted'])
        p.text(ix, y + 96, 'Cycles Principled BSDF (editable nodes).', size=9.2, color=ppg.COLORS['muted'])
    elif sh == 'Material Blender':
        p.slider(ix, y + 22, iw, 'blend', 'Layer 1 Blend', sess['blend'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.checkbox_right(ix, y + 48, iw, 'ADDITIVE', 'Additive Mode (non-energy-preserving)', bool(sess['additive']))
        p.text(ix, y + 76, 'Blends procedural Dirt layer over Chrome base.', size=9.4, color=ppg.COLORS['muted'])
    elif sh == 'Car Paint':
        p.slider(ix, y + 22, iw, 'flake', 'Flake Weight', sess['flake'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 46, iw, 'rough', 'Base Roughness', sess['rough'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.text(ix, y + 74, 'Pigment -> Edge Falloff + Voronoi Flakes + Clear Coat.', size=9.3, color=ppg.COLORS['muted'])
    elif sh == 'Skin':
        p.slider(ix, y + 22, iw, 'sss_scale', 'Radius Scale', sess['sss_scale'], 0.005, 0.25, fmt='{:.3f}', box_x=ix + 114, val_w=46)
        p.slider(ix, y + 46, iw, 'rough', 'Primary Rough', sess['rough'], 0.05, 1.0, box_x=ix + 114, val_w=42)
        p.text(ix, y + 74, 'Random Walk 3-layer SSS + dual specular lobes.', size=9.3, color=ppg.COLORS['muted'])
    else:  # Principled Hair
        p.slider(ix, y + 22, iw, 'melanin', 'Melanin', sess['melanin'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 46, iw, 'redness', 'Melanin Redness', sess['redness'], 0.0, 1.0, box_x=ix + 114, val_w=42)
        p.slider(ix, y + 70, iw, 'rough', 'Roughness', sess['rough'], 0.01, 1.0, box_x=ix + 114, val_w=42)
    y += 134

    bw = (gw - 8) * 0.60
    p.button(gx, y, bw, 22, 'ASSIGN', 'Assign to Selection')
    p.button(gx + bw + 8, y, gw - bw - 8, 22, 'CLOSE', 'Close')
    if sess.get('error'):
        p.text(10, (p.h / p.s) - 18, str(sess['error'])[:58], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        p.text(10, (p.h / p.s) - 18, str(sess['status'])[:58], size=9.2, color=(0.08, 0.28, 0.10, 1.0))
    HITS[wptr] = p


class OPENXSI_OT_rs_shaders_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_shaders_modal'
    bl_label = 'Redshift Shaders PPG Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, _event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in MODALS:
            return {'CANCELLED'}
        MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        sess = SESSIONS.get(self.win_ptr)
        if win is None or sess is None or not win.screen or not win.screen.get(PPG_FLAG):
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    sess[key] = vmin + t * (vmax - vmin)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            sess['error'] = ''
            sess['status'] = ''
            if kind == 'CHOICE':
                if key == 'SH_TYPE':
                    sess['shader_type'] = SHADER_TYPES[(SHADER_TYPES.index(sess['shader_type']) + 1) % len(SHADER_TYPES)]
                elif key == 'PRESET':
                    names = list(RS_MATERIAL_PRESETS.keys())
                    sess['preset'] = names[(names.index(sess['preset']) + 1) % len(names)]
            elif kind == 'CHECK' and key == 'ADDITIVE':
                sess['additive'] = not bool(sess['additive'])
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                sess[key] = vmin + t * (vmax - vmin)
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'ASSIGN':
                    try:
                        mname, cnt = _assign_from_session(context, sess)
                        sess['status'] = f'Assigned {mname} to {cnt} mesh(es)'
                    except (ValueError, RuntimeError) as err:
                        sess['error'] = str(err)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_shader_ppg(context):
    import softimage_ppg as ppg
    full_title = 'Scene_Root : Redshift Shaders'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 376, 316)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'shader_type': 'Standard Material',
        'preset': 'Gold',
        'rough': 0.22, 'metal': 0.0, 'coat': 0.35, 'thin_film': 420.0,
        'blend': 0.45, 'additive': False,
        'flake': 0.55, 'sss_scale': 0.05,
        'melanin': 0.65, 'redness': 0.35,
        'error': '', 'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_shaders_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_shaders_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_shaders_ppg'
    bl_label = 'Redshift Shaders & Presets'

    def execute(self, context):
        return open_shader_ppg(context)


CLASSES = (OPENXSI_OT_rs_shaders_modal, OPENXSI_OT_redshift_shaders_ppg)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_shader_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
