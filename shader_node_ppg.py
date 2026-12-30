"""Authentic Softimage 2015 SP2 Stacked Material & Shader Node PPG.
Supports full 7-tab Redshift_Architectural, Redshift_DisplacementMap,
Redshift_BumpMap, Softimage Image shader (Texture / Image Filtering / Advanced),
Color_to_Scalar, Invert, and generic Cycles shader nodes with live Cycles sync.
"""
import json
import bpy

PPG_FLAG = 'openxsi_shader_node_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(...)
HITS = {}       # win_ptr -> Painter
MODALS = set()
GLOBAL_HISTORY = []  # [(mat_name, mode, node_name), ...] persisted even after PPG closes
GLOBAL_HIST_IDX = -1
NAV_KEYS = []

_GRAPH_CACHE = {}  # mat_name -> (raw_str, parsed_dict)

# ---------------------------------------------------------------------------
# Redshift Architectural & Displacement defaults / enums (Redshift 3.0.67 XSI)
# ---------------------------------------------------------------------------
RS_ARCH_DEFAULTS = {
    'Name': 'Redshift_Architectural',
    # Diffuse
    'diffuse': [0.8, 0.8, 0.8],
    'diffuse_weight': 1.0,
    'diffuse_roughness': 0.0,
    'no_diffuse_bump': False,
    'refr_translucency': False,
    'refr_trans_color': [0.5, 0.5, 0.5],
    'refr_trans_weight': 0.5,
    # Primary Reflection
    'reflectivity': 0.6,
    'refl_color': [1.0, 1.0, 1.0],
    'refl_brdf': 0,
    'refl_gloss': 1.0,
    'refl_gloss_samples': 8,
    'no_refl0_bump': False,
    'brdf_fresnel': True,
    'brdf_fresnel_lockIOR': True,
    'brdf_fresnel_ior': 1.4,
    'brdf_fresnel_type': 0,
    'brdf_extinction_coeff': 0.0,
    'brdf_0_degree_refl': 0.2,
    'brdf_90_degree_refl': 1.0,
    'brdf_curve': 5.0,
    'refl_is_metal': False,
    'hl_vs_refl_balance': 0.5,
    'anisotropy': 0.0,
    'anisotropy_rotation': 0.0,
    'anisotropy_orientation': 2,
    # Secondary Reflection
    'refl_base': 0.0,
    'refl_base_color': [1.0, 1.0, 1.0],
    'refl_base_brdf': 0,
    'refl_base_gloss': 1.0,
    'refl_base_gloss_samples': 8,
    'no_refl1_bump': False,
    'brdf_base_fresnel': True,
    'brdf_base_fresnel_lockIOR': True,
    'brdf_base_fresnel_ior': 1.4,
    'brdf_base_fresnel_type': 0,
    'brdf_base_extinction_coeff': 0.0,
    'brdf_base_0_degree_refl': 0.2,
    'brdf_base_90_degree_refl': 1.0,
    'brdf_base_curve': 5.0,
    # Refraction
    'transparency': 0.0,
    'refr_color': [1.0, 1.0, 1.0],
    'refr_gloss': 1.0,
    'refr_gloss_samples': 8,
    'refr_ior': 1.4,
    'no_refr_bump': False,
    'thin_walled': False,
    'do_refractive_caustics': False,
    'global_vol_scatter': True,
    'refr_falloff_on': False,
    'refr_falloff_dist': 0.0,
    'refr_falloff_color_on': False,
    'refr_falloff_color': [0.0, 0.0, 0.0],
    # Ambient Occlusion
    'ao_on': False,
    'ao_combineMode': 1,
    'ao_applyToIncandescence': True,
    'ao_compensateForExposure': False,
    'ao_samples': 16,
    'ao_distance': 0.0,
    'ao_spread': 1.0,
    'ao_falloff': 1.0,
    'ao_invert': False,
    'ao_dark': [0.2, 0.2, 0.2],
    'ao_ambient': [1.0, 1.0, 1.0],
    # Optimizations
    'depth_override': False,
    'combined_depth': 6,
    'refl_depth': 3,
    'refl_hl_only': False,
    'skip_inside_refl': True,
    'refl_enablecutoff': False,
    'refl_cutoff': 0.01,
    'refr_depth': 5,
    'refr_enablecutoff': False,
    'refr_cutoff': 0.01,
    # Misc
    'cutout_opacity': 1.0,
    'additional_color': [0.0, 0.0, 0.0],
    'incandescent_scale': 1.0,
    'propagate_alpha': True,
    'additional_bump_mode': False,
}

RS_DISP_DEFAULTS = {
    'Name': 'Redshift_DisplacementMap',
    'scale': 1.0,
    'map_encoding': 2,
    'space_type': 1,
    'tangents': '',
    'oldrange_min': 0.0,
    'oldrange_max': 1.0,
    'newrange_min': 0.0,
    'newrange_max': 1.0,
}

RS_BUMP_DEFAULTS = {
    'Name': 'Redshift_BumpMap',
    'inuse': True,
    'inputType': 0,
    'scale': 1.0,
    'factorInObjScale': True,
    'unbiasedNormalMap': False,
    'flipY': False,
    'tangents': '',
    'oldrange_min': 0.0,
    'oldrange_max': 1.0,
    'newrange_min': 0.0,
    'newrange_max': 1.0,
}

RS_ARCH_ENUMS = {
    'refl_brdf': ((0, 'Beckmann'), (1, 'GGX'), (2, 'Ashikhmin-Shirley')),
    'refl_base_brdf': ((0, 'Beckmann'), (1, 'GGX'), (2, 'Ashikhmin-Shirley')),
    'brdf_fresnel_type': ((0, 'Dielectric'), (1, 'Conductor')),
    'brdf_base_fresnel_type': ((0, 'Dielectric'), (1, 'Conductor')),
    'anisotropy_orientation': ((0, 'Auto'), (1, 'Tangent'), (2, 'UV')),
    'ao_combineMode': ((0, 'Add'), (1, 'Multiply'), (2, 'Replace')),
}

RS_DISP_ENUMS = {
    'map_encoding': ((0, 'Tangent-Space Vector'), (1, 'Object-Space Vector'), (2, 'Height Field')),
    'space_type': ((0, 'Tangent'), (1, 'Object'), (2, 'World')),
}

RS_BUMP_ENUMS = {
    'inputType': ((0, 'Height Field'), (1, 'Object-Space Normal'), (2, 'Tangent-Space Normal')),
}

RS_ARCH_TABS_ROW1 = (
    ('Diffuse', 'Diffuse'),
    ('Reflection', 'Reflection'),
    ('SecRefl', 'Secondary Reflection'),
    ('Refraction', 'Refraction'),
)
RS_ARCH_TABS_ROW2 = (
    ('AO', 'Ambient Occlusion'),
    ('Opt', 'Optimizations'),
    ('Misc', 'Misc.'),
)


# ---------------------------------------------------------------------------
# Helpers: shader graph metadata + live Cycles synchronization
# ---------------------------------------------------------------------------
def _enum_label(enum_table, key, val):
    items = enum_table.get(key, ())
    try:
        iv = int(val)
    except (TypeError, ValueError):
        return str(val)
    for code, lbl in items:
        if code == iv:
            return lbl
    return items[0][1] if items else str(val)


def _clean_node_title(mat, node):
    if node is None:
        return mat.name if mat else 'Shader'
    if node.type == 'OUTPUT_MATERIAL':
        return mat.name
    lbl = (node.label or node.name).strip()
    if lbl == 'Redshift Architectural (approximate)':
        return 'Redshift_Architectural'
    if lbl.startswith('Redshift displacement'):
        return 'Redshift_DisplacementMap'
    if lbl == 'Redshift normal map' or lbl.startswith('Redshift height bump'):
        return 'Redshift_BumpMap'
    if '.' in lbl and node.type in {'RGBTOBW', 'TEX_IMAGE', 'INVERT', 'BUMP', 'NORMAL_MAP'}:
        return lbl.rsplit('.', 1)[-1]
    return lbl


def _is_rs_arch(mat, node):
    if mat is None or node is None or node.type != 'BSDF_PRINCIPLED':
        return False
    return bool(mat.get('openxsi_redshift_conversion') or 'Redshift' in (node.label or ''))


def _is_rs_disp(mat, node):
    if mat is None or node is None or node.type != 'DISPLACEMENT':
        return False
    return bool(mat.get('openxsi_redshift_conversion') or 'Redshift' in (node.label or ''))


def _is_rs_bump(mat, node):
    if mat is None or node is None or node.type not in {'BUMP', 'NORMAL_MAP'}:
        return False
    return bool(mat.get('openxsi_redshift_conversion') or 'Redshift' in (node.label or '') or 'bump' in (node.label or '').lower())


def _load_source_graph(mat):
    if mat is None:
        return None
    raw = mat.get('openxsi_source_shader_graph', '')
    cached = _GRAPH_CACHE.get(mat.name)
    if cached and cached[0] == raw:
        return cached[1]
    data = None
    if raw:
        try:
            data = json.loads(raw)
        except Exception:
            data = None
    if not isinstance(data, dict) or 'nodes' not in data:
        data = {'name': mat.name, 'root': mat.name, 'nodes': {}}
    _GRAPH_CACHE[mat.name] = (raw, data)
    return data


def _save_source_graph(mat, data):
    if mat is None or not isinstance(data, dict):
        return
    try:
        raw = json.dumps(data, sort_keys=True)
        mat['openxsi_source_shader_graph'] = raw
        _GRAPH_CACHE[mat.name] = (raw, data)
    except Exception:
        pass


def _find_graph_entry(mat, kind):
    """Locate (graph_dict, node_key, node_dict) for 'arch', 'disp', or 'bump' in mat's stored Redshift graph."""
    g = _load_source_graph(mat)
    if g is None:
        return None, None, None
    nodes = g.setdefault('nodes', {})
    for k, nd in nodes.items():
        pid = str(nd.get('progid', ''))
        if kind == 'arch' and ('architectural' in pid.lower() or 'Redshift_Architectural' in k):
            nd.setdefault('parameters', {})
            nd.setdefault('links', {})
            return g, k, nd
        if kind == 'disp' and ('displacement' in pid.lower() or 'Redshift_DisplacementMap' in k):
            nd.setdefault('parameters', {})
            nd.setdefault('links', {})
            return g, k, nd
        if kind == 'bump' and ('bump' in pid.lower() or 'Redshift_BumpMap' in k or 'Bump_Map' in k):
            nd.setdefault('parameters', {})
            nd.setdefault('links', {})
            return g, k, nd
    # Synthesize entry for freshly created Redshift materials
    suffix_map = {'arch': 'Redshift_Architectural', 'disp': 'Redshift_DisplacementMap', 'bump': 'Redshift_BumpMap'}
    pid_map = {
        'arch': 'Redshift.material-architectural.2.0',
        'disp': 'Redshift.displacement-vectordisplacementmap.1.0',
        'bump': 'Redshift.bump-bumpgenerator.1.0',
    }
    def_map = {'arch': RS_ARCH_DEFAULTS, 'disp': RS_DISP_DEFAULTS, 'bump': RS_BUMP_DEFAULTS}
    key = f'{mat.name}.{suffix_map.get(kind, "Redshift_Shader")}'
    nd = {
        'progid': pid_map.get(kind, 'Redshift.material-architectural.2.0'),
        'parameters': dict(def_map.get(kind, RS_ARCH_DEFAULTS)),
        'links': {},
    }
    nodes[key] = nd
    return g, key, nd


def _rs_get(mat, kind, param, default=None):
    _, _, nd = _find_graph_entry(mat, kind)
    base_defs = RS_ARCH_DEFAULTS if kind == 'arch' else (RS_DISP_DEFAULTS if kind == 'disp' else RS_BUMP_DEFAULTS)
    fb = base_defs.get(param, default) if default is None else default
    if nd is None:
        return fb
    val = nd.get('parameters', {}).get(param, fb)
    return fb if val is None else val


def _rs_set(mat, kind, param, value, scene=None):
    g, _, nd = _find_graph_entry(mat, kind)
    if g is None or nd is None:
        return
    nd.setdefault('parameters', {})[param] = value
    _save_source_graph(mat, g)
    _sync_rs_param_to_cycles(mat, kind, param, value)
    _notify_material_changed(scene or bpy.context.scene, mat)


def _find_node_by_label(nt, label):
    if nt is None:
        return None
    for n in nt.nodes:
        if n.label == label:
            return n
    return None


def _sync_rs_param_to_cycles(mat, kind, param, value):
    """Push any Redshift_Architectural or Redshift_DisplacementMap PPG edit live into Cycles nodes."""
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    glossy = _find_node_by_label(nt, 'Redshift Custom Fresnel Glossy')
    if kind == 'arch' and bsdf is not None:
        if param == 'diffuse':
            c = tuple(float(x) for x in value[:3])
            dw = float(_rs_get(mat, 'arch', 'diffuse_weight', 1.0))
            dw_node = _find_node_by_label(nt, 'Diffuse weight')
            if dw_node and not dw_node.inputs[0].is_linked:
                dw_node.inputs[0].default_value = c
            elif not bsdf.inputs['Base Color'].is_linked:
                bsdf.inputs['Base Color'].default_value = (c[0] * dw, c[1] * dw, c[2] * dw, 1.0)
        elif param == 'diffuse_weight':
            w = float(value)
            dw_node = _find_node_by_label(nt, 'Diffuse weight')
            if dw_node and 'Scale' in dw_node.inputs and not dw_node.inputs['Scale'].is_linked:
                dw_node.inputs['Scale'].default_value = w
            elif not bsdf.inputs['Base Color'].is_linked:
                c = _rs_get(mat, 'arch', 'diffuse', [0.8, 0.8, 0.8])
                bsdf.inputs['Base Color'].default_value = (c[0] * w, c[1] * w, c[2] * w, 1.0)
        elif param == 'diffuse_roughness':
            if 'Diffuse Roughness' in bsdf.inputs and not bsdf.inputs['Diffuse Roughness'].is_linked:
                bsdf.inputs['Diffuse Roughness'].default_value = max(0.0, min(1.0, float(value)))
        elif param in {'refr_translucency', 'refr_trans_weight', 'refr_trans_color'}:
            en = bool(_rs_get(mat, 'arch', 'refr_translucency', False))
            tw = float(_rs_get(mat, 'arch', 'refr_trans_weight', 0.5))
            tc = _rs_get(mat, 'arch', 'refr_trans_color', [0.5, 0.5, 0.5])
            if 'Subsurface Weight' in bsdf.inputs and not bsdf.inputs['Subsurface Weight'].is_linked:
                bsdf.inputs['Subsurface Weight'].default_value = max(0.0, min(1.0, tw * 0.35)) if en else 0.0
            if 'Subsurface Radius' in bsdf.inputs and not bsdf.inputs['Subsurface Radius'].is_linked:
                bsdf.inputs['Subsurface Radius'].default_value = (max(0.01, float(tc[0])), max(0.01, float(tc[1])), max(0.01, float(tc[2])))
        elif param == 'reflectivity':
            rv = max(0.0, min(1.0, float(value)))
            rmul = _find_node_by_label(nt, 'Redshift Custom Fresnel Reflectivity')
            if rmul and not rmul.inputs[1].is_linked:
                rmul.inputs[1].default_value = rv
            elif 'Specular IOR Level' in bsdf.inputs and not bsdf.inputs['Specular IOR Level'].is_linked:
                bsdf.inputs['Specular IOR Level'].default_value = rv * 0.5
        elif param == 'refl_color':
            c = tuple(float(x) for x in value[:3]) + (1.0,)
            if 'Specular Tint' in bsdf.inputs and not bsdf.inputs['Specular Tint'].is_linked:
                bsdf.inputs['Specular Tint'].default_value = c
            if glossy and not glossy.inputs['Color'].is_linked:
                glossy.inputs['Color'].default_value = c
        elif param == 'refl_gloss':
            rough = max(0.0, min(1.0, 1.0 - float(value)))
            if not bsdf.inputs['Roughness'].is_linked:
                bsdf.inputs['Roughness'].default_value = rough
            if glossy and not glossy.inputs['Roughness'].is_linked:
                glossy.inputs['Roughness'].default_value = rough
        elif param == 'brdf_0_degree_refl':
            fm = _find_node_by_label(nt, 'Redshift Fresnel Range')
            if fm and 'A' in fm.inputs and not fm.inputs['A'].is_linked:
                fm.inputs['A'].default_value = float(value)
        elif param == 'brdf_90_degree_refl':
            fm = _find_node_by_label(nt, 'Redshift Fresnel Range')
            if fm and 'B' in fm.inputs and not fm.inputs['B'].is_linked:
                fm.inputs['B'].default_value = float(value)
        elif param == 'brdf_curve':
            pw = _find_node_by_label(nt, 'Redshift Fresnel Curve')
            if pw and not pw.inputs[1].is_linked:
                pw.inputs[1].default_value = max(0.05, float(value))
        elif param == 'refl_is_metal':
            if not bsdf.inputs['Metallic'].is_linked:
                bsdf.inputs['Metallic'].default_value = 1.0 if value else 0.0
        elif param == 'anisotropy':
            if 'Anisotropic' in bsdf.inputs and not bsdf.inputs['Anisotropic'].is_linked:
                bsdf.inputs['Anisotropic'].default_value = max(-1.0, min(1.0, float(value)))
        elif param == 'anisotropy_rotation':
            if 'Anisotropic Rotation' in bsdf.inputs and not bsdf.inputs['Anisotropic Rotation'].is_linked:
                bsdf.inputs['Anisotropic Rotation'].default_value = float(value)
        elif param == 'refl_base':
            if 'Coat Weight' in bsdf.inputs and not bsdf.inputs['Coat Weight'].is_linked:
                bsdf.inputs['Coat Weight'].default_value = max(0.0, min(1.0, float(value)))
        elif param == 'refl_base_color':
            if 'Coat Tint' in bsdf.inputs and not bsdf.inputs['Coat Tint'].is_linked:
                bsdf.inputs['Coat Tint'].default_value = tuple(float(x) for x in value[:3]) + (1.0,)
        elif param == 'refl_base_gloss':
            if 'Coat Roughness' in bsdf.inputs and not bsdf.inputs['Coat Roughness'].is_linked:
                bsdf.inputs['Coat Roughness'].default_value = max(0.0, min(1.0, 1.0 - float(value)))
        elif param == 'brdf_base_fresnel_ior':
            if 'Coat IOR' in bsdf.inputs and not bsdf.inputs['Coat IOR'].is_linked:
                bsdf.inputs['Coat IOR'].default_value = max(1.0, float(value))
        elif param == 'transparency':
            if 'Transmission Weight' in bsdf.inputs and not bsdf.inputs['Transmission Weight'].is_linked:
                bsdf.inputs['Transmission Weight'].default_value = max(0.0, min(1.0, float(value)))
        elif param == 'refr_ior':
            if 'IOR' in bsdf.inputs and not bsdf.inputs['IOR'].is_linked:
                bsdf.inputs['IOR'].default_value = max(1.0, float(value))
        elif param == 'cutout_opacity':
            if 'Alpha' in bsdf.inputs and not bsdf.inputs['Alpha'].is_linked:
                bsdf.inputs['Alpha'].default_value = max(0.0, min(1.0, float(value)))
        elif param == 'additional_color':
            if 'Emission Color' in bsdf.inputs and not bsdf.inputs['Emission Color'].is_linked:
                bsdf.inputs['Emission Color'].default_value = tuple(float(x) for x in value[:3]) + (1.0,)
        elif param == 'incandescent_scale':
            if 'Emission Strength' in bsdf.inputs and not bsdf.inputs['Emission Strength'].is_linked:
                bsdf.inputs['Emission Strength'].default_value = max(0.0, float(value))
    elif kind == 'disp':
        dnode = next((n for n in nt.nodes if n.type == 'DISPLACEMENT'), None)
        if dnode is not None:
            if param == 'scale' and 'Scale' in dnode.inputs and not dnode.inputs['Scale'].is_linked:
                dnode.inputs['Scale'].default_value = float(value)
            elif param == 'space_type':
                dnode.space = 'WORLD' if int(value) == 2 else 'OBJECT'
            elif param in {'oldrange_min', 'oldrange_max', 'newrange_min', 'newrange_max'}:
                omin = float(_rs_get(mat, 'disp', 'oldrange_min', 0.0))
                omax = float(_rs_get(mat, 'disp', 'oldrange_max', 1.0))
                nmin = float(_rs_get(mat, 'disp', 'newrange_min', 0.0))
                nmax = float(_rs_get(mat, 'disp', 'newrange_max', 1.0))
                n_off = _find_node_by_label(nt, 'Disp input offset')
                n_scl = _find_node_by_label(nt, 'Disp input scale')
                n_out = _find_node_by_label(nt, 'Disp output offset')
                if n_off:
                    n_off.inputs[1].default_value = omin
                if n_scl and abs(omax - omin) > 1e-6:
                    n_scl.inputs[1].default_value = (nmax - nmin) / (omax - omin)
                if n_out:
                    n_out.inputs[1].default_value = nmin
    elif kind == 'bump':
        bnode = next((n for n in nt.nodes if n.type in {'BUMP', 'NORMAL_MAP'}), None)
        if bnode is not None:
            en = bool(_rs_get(mat, 'bump', 'inuse', True))
            sc = float(_rs_get(mat, 'bump', 'scale', 1.0))
            if bnode.type == 'NORMAL_MAP':
                if param in {'inuse', 'scale'} and 'Strength' in bnode.inputs:
                    bnode.inputs['Strength'].default_value = max(0.0, min(10.0, sc)) if en else 0.0
                elif param == 'inputType':
                    bnode.space = 'OBJECT' if int(value) == 1 else 'TANGENT'
            elif bnode.type == 'BUMP':
                if param in {'inuse', 'scale'}:
                    if 'Strength' in bnode.inputs:
                        bnode.inputs['Strength'].default_value = 1.0 if en else 0.0
                    if 'Distance' in bnode.inputs:
                        bnode.inputs['Distance'].default_value = max(0.0, sc)
                if param in {'oldrange_min', 'oldrange_max', 'newrange_min', 'newrange_max'}:
                    omin = float(_rs_get(mat, 'bump', 'oldrange_min', 0.0))
                    omax = float(_rs_get(mat, 'bump', 'oldrange_max', 1.0))
                    nmin = float(_rs_get(mat, 'bump', 'newrange_min', 0.0))
                    nmax = float(_rs_get(mat, 'bump', 'newrange_max', 1.0))
                    n_off = _find_node_by_label(nt, 'Bump input offset')
                    n_scl = _find_node_by_label(nt, 'Bump input scale')
                    n_out = _find_node_by_label(nt, 'Bump output offset')
                    if n_off:
                        n_off.inputs[1].default_value = omin
                    if n_scl and abs(omax - omin) > 1e-6:
                        n_scl.inputs[1].default_value = (nmax - nmin) / (omax - omin)
                    if n_out:
                        n_out.inputs[1].default_value = nmin


def _trace_upstream_node(sock, hidden_labels=None, depth=0):
    """Find the real visible upstream shader node behind synthetic Redshift helper nodes."""
    if sock is None or not sock.is_linked or depth > 6:
        return None
    if hidden_labels is None:
        hidden_labels = {
            'Diffuse weight', 'Glossiness to roughness', 'Coat glossiness to roughness',
            'Redshift Fresnel Facing', 'Redshift Fresnel Curve', 'Redshift Fresnel Range',
            'Redshift Custom Fresnel Reflectivity', 'Redshift Custom Fresnel Glossy',
            'Redshift Reflection Mix', 'Approximate reflection weight',
            'Redshift translucency weight',
            'Disp input offset', 'Disp input scale', 'Disp output offset',
            'Bump input offset', 'Bump input scale', 'Bump output offset',
        }
    fn = sock.links[0].from_node
    if fn.label in hidden_labels:
        for inp in fn.inputs:
            if inp.is_linked:
                found = _trace_upstream_node(inp, hidden_labels, depth + 1)
                if found is not None:
                    return found
        return None
    return fn


def _arch_linked_source(mat, bsdf, param):
    """Return the visible Blender node driving a Redshift_Architectural parameter (or None)."""
    if mat is None or bsdf is None or not mat.node_tree:
        return None
    nt = mat.node_tree
    if param == 'diffuse':
        return _trace_upstream_node(bsdf.inputs.get('Base Color'))
    if param == 'reflectivity':
        rmul = _find_node_by_label(nt, 'Redshift Custom Fresnel Reflectivity')
        if rmul:
            for inp in rmul.inputs:
                src = _trace_upstream_node(inp)
                if src is not None:
                    return src
        return _trace_upstream_node(bsdf.inputs.get('Specular IOR Level'))
    if param == 'refl_gloss':
        return _trace_upstream_node(bsdf.inputs.get('Roughness'))
    if param == 'transparency':
        return _trace_upstream_node(bsdf.inputs.get('Transmission Weight'))
    if param == 'cutout_opacity':
        return _trace_upstream_node(bsdf.inputs.get('Alpha'))
    if param == 'bump_input':
        return _trace_upstream_node(bsdf.inputs.get('Normal'))
    if param == 'additional_color':
        return _trace_upstream_node(bsdf.inputs.get('Emission Color'))
    return None


def _notify_material_changed(scene, mat):
    if mat is not None:
        try:
            mat.update_tag()
            import material_preview_apple as mpa
            mpa.invalidate(mat)
        except Exception:
            pass
    try:
        import render_preview as rp
        rp.notify_scene_changed(scene)
    except Exception:
        pass


def _set_ppg_title(win, mat, mode, node=None):
    if win is None or not win.screen or mat is None:
        return
    if mode == 'MATERIAL' or node is None:
        title = f'DefaultLib : {mat.name}'
    else:
        title = f'{mat.name} : {_clean_node_title(mat, node)}'
    win.screen['openxsi_ppg_title'] = title
    hwnd = win.screen.get('openxsi_settings_hwnd', 0)
    if hwnd:
        try:
            import window_chrome
            _, types, user, _, _ = window_chrome._api()
            user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
            user.SetWindowTextW(hwnd, title)
        except Exception:
            pass


def _parent_target(mat, mode, node_name):
    """Return (target_mode, target_node_name) for Softimage PPG Up (▲) navigation, or None."""
    if mat is None or mode == 'MATERIAL' or not mat.use_nodes or not mat.node_tree:
        return None
    nt = mat.node_tree
    nd = nt.nodes.get(node_name) if node_name else None
    if nd is None:
        return ('MATERIAL', '')
    visible_types = {'NORMAL_MAP', 'BUMP', 'DISPLACEMENT', 'RGBTOBW', 'BSDF_PRINCIPLED', 'BSDF_DIFFUSE', 'BSDF_GLOSSY', 'EMISSION', 'BSDF_GLASS', 'INVERT'}
    # BFS downstream from node outputs, skipping internal Cycles adapter/mix nodes.
    queue = [nd]
    seen = {nd.name}
    found_output = False
    candidates = []
    while queue:
        cur = queue.pop(0)
        for out_s in cur.outputs:
            for lk in out_s.links:
                nxt = lk.to_node
                if nxt is None or nxt.name in seen:
                    continue
                seen.add(nxt.name)
                if nxt.type == 'OUTPUT_MATERIAL':
                    found_output = True
                    continue
                lbl_l = (nxt.label or nxt.name or '').lower()
                is_internal = (
                    nxt.type in {'MIX_SHADER', 'ADD_SHADER', 'GROUP', 'BSDF_TRANSPARENT', 'BSDF_TRANSLUCENT', 'MIX', 'MATH', 'MAP_RANGE', 'CLAMP', 'SEPARATE_COLOR', 'COMBINE_COLOR', 'FRESNEL', 'LAYER_WEIGHT', 'LIGHT_PATH', 'VALUE'}
                    or 'fresnel' in lbl_l or 'opacity' in lbl_l or 'translucency' in lbl_l or 'thin' in lbl_l
                )
                if nxt.type in visible_types and not is_internal:
                    candidates.append(nxt)
                else:
                    queue.append(nxt)
    if candidates:
        # Prefer immediate shader containers (Bump/Disp/C2S) over Principled when both reachable
        prio = {'NORMAL_MAP': 0, 'BUMP': 0, 'DISPLACEMENT': 0, 'RGBTOBW': 1, 'INVERT': 1, 'BSDF_PRINCIPLED': 2}
        candidates.sort(key=lambda n: prio.get(n.type, 3))
        return ('NODE', candidates[0].name)
    if found_output or nd.type != 'OUTPUT_MATERIAL':
        return ('MATERIAL', '')
    return None


def _history_entry_label(entry):
    mat_nm, mode, node_nm = entry
    mat = bpy.data.materials.get(mat_nm)
    if mode == 'MATERIAL' or not node_nm:
        return f'DefaultLib : {mat_nm}'
    nt = mat.node_tree if (mat and mat.use_nodes) else None
    nd = nt.nodes.get(node_nm) if nt else None
    lbl = _clean_node_title(mat, nd) if nd else node_nm
    return f'{mat_nm} : {lbl}'


def _snapshot_material(mat):
    """Capture a lightweight revert snapshot for Softimage's Revert (↺) icon."""
    if mat is None:
        return None
    snap = {
        'mat_name': mat.name,
        'rs_graph': mat.get('openxsi_source_shader_graph', ''),
        'diffuse_color': tuple(mat.diffuse_color),
        'metallic': float(getattr(mat, 'metallic', 0.0)),
        'roughness': float(getattr(mat, 'roughness', 0.5)),
        'sockets': {},
        'props': {},
    }
    if mat.use_nodes and mat.node_tree:
        for nd in mat.node_tree.nodes:
            for pname in ('space', 'invert', 'projection', 'interpolation', 'extension', 'operation', 'blend_type'):
                if hasattr(nd, pname):
                    try:
                        snap['props'][(nd.name, pname)] = getattr(nd, pname)
                    except Exception:
                        pass
            for s in nd.inputs:
                if not s.is_linked and hasattr(s, 'default_value'):
                    v = s.default_value
                    try:
                        snap['sockets'][(nd.name, s.identifier)] = tuple(v) if hasattr(v, '__len__') else v
                    except Exception:
                        pass
    return snap


def _restore_snapshot(mat, snap, scene):
    if mat is None or not snap or snap.get('mat_name') != mat.name:
        return
    if snap.get('rs_graph'):
        mat['openxsi_source_shader_graph'] = snap['rs_graph']
        _GRAPH_CACHE.pop(mat.name, None)
    try:
        mat.diffuse_color = snap['diffuse_color']
        mat.metallic = snap['metallic']
        mat.roughness = snap['roughness']
    except Exception:
        pass
    if mat.use_nodes and mat.node_tree:
        for (nd_nm, pname), val in snap.get('props', {}).items():
            nd = mat.node_tree.nodes.get(nd_nm)
            if nd is not None and hasattr(nd, pname):
                try:
                    setattr(nd, pname, val)
                except Exception:
                    pass
        for (nd_nm, sid), val in snap.get('sockets', {}).items():
            nd = mat.node_tree.nodes.get(nd_nm)
            sock = next((s for s in nd.inputs if s.identifier == sid), None) if nd else None
            if sock is not None and not sock.is_linked and hasattr(sock, 'default_value'):
                try:
                    sock.default_value = val
                except Exception:
                    pass
    _notify_material_changed(scene, mat)


def _navigate_to(win, sess, mat, mode, node_name='', *, push_history=True):
    """Switch shader PPG view to (mat, mode, node_name) and update Softimage Back/Forward history."""
    global GLOBAL_HIST_IDX
    if mat is None:
        return
    nt = mat.node_tree if mat.use_nodes else None
    if mode == 'NODE' and nt is not None:
        nd = nt.nodes.get(node_name) if node_name else _primary_surface_node(mat)
        node_name = nd.name if nd is not None else ''
        if not node_name:
            mode = 'MATERIAL'
    else:
        node_name = ''
    entry = (mat.name, mode, node_name)
    hist = GLOBAL_HISTORY
    if push_history:
        if 0 <= GLOBAL_HIST_IDX < len(hist) and hist[GLOBAL_HIST_IDX] == entry:
            pass
        else:
            del hist[GLOBAL_HIST_IDX + 1:]
            hist.append(entry)
            if len(hist) > 40:
                del hist[:-40]
            GLOBAL_HIST_IDX = len(hist) - 1
    sess['history'] = hist
    sess['hist_idx'] = GLOBAL_HIST_IDX
    sess['mat_name'] = mat.name
    sess['mode'] = mode
    sess['node_name'] = node_name
    sess['active_sec'] = 'MAT' if mode == 'MATERIAL' else ('NODE:' + node_name)
    sess['scroll'] = 0.0
    sess['popup'] = None
    sess['edit_key'] = None
    sess['edit_buf'] = ''
    sess['revert_snap'] = _snapshot_material(mat)
    _set_ppg_title(win, mat, mode, nt.nodes.get(node_name) if (nt and node_name) else None)


def _step_history(context, delta, target_idx=None):
    """Step Back/Forward through global PPG history (reopening PPG if closed, matching Softimage PageUp/PageDown)."""
    global GLOBAL_HIST_IDX
    if not GLOBAL_HISTORY:
        return False
    if target_idx is not None:
        idx = int(target_idx)
        if not (0 <= idx < len(GLOBAL_HISTORY)):
            return False
        t_mat_nm, t_mode, t_node = GLOBAL_HISTORY[idx]
        t_mat = bpy.data.materials.get(t_mat_nm)
        if t_mat is None:
            return False
        GLOBAL_HIST_IDX = idx
    else:
        idx = GLOBAL_HIST_IDX
        t_mat = None
        t_mode, t_node = 'MATERIAL', ''
        while True:
            idx += delta
            if not (0 <= idx < len(GLOBAL_HISTORY)):
                return False
            t_mat_nm, t_mode, t_node = GLOBAL_HISTORY[idx]
            t_mat = bpy.data.materials.get(t_mat_nm)
            if t_mat is not None:
                GLOBAL_HIST_IDX = idx
                break
    # Reuse open PPG window if present, else open a fresh one at that history entry!
    ppg_win = next((w for w in context.window_manager.windows if w.screen and w.screen.get(PPG_FLAG)), None)
    if ppg_win is not None and ppg_win.as_pointer() in SESSIONS:
        sess = SESSIONS[ppg_win.as_pointer()]
        _navigate_to(ppg_win, sess, t_mat, t_mode, t_node, push_history=False)
        ppg_win.screen.areas[0].tag_redraw()
        return True
    nt = t_mat.node_tree if t_mat.use_nodes else None
    t_nd = nt.nodes.get(t_node) if (t_mode == 'NODE' and nt and t_node) else None
    open_node_ppg(context, t_mat, t_nd, _push_history=False)
    return True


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


def _primary_surface_node(mat):
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return None
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is not None:
        return bsdf
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if out and out.inputs.get('Surface') and out.inputs['Surface'].is_linked:
        return out.inputs['Surface'].links[0].from_node
    return out or (nt.nodes[0] if nt.nodes else None)


def _material_stack_nodes(mat):
    """Build authentic Softimage stacked PPG section list: Material -> Surface -> Displacement/Bump -> Images."""
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return [('MAT', mat.name if mat else 'Material', None)]
    nt = mat.node_tree
    sections = [('MAT', mat.name, next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None))]
    seen = set()
    surf = _primary_surface_node(mat)
    if surf is not None and surf.type != 'OUTPUT_MATERIAL':
        sections.append(('NODE:' + surf.name, _clean_node_title(mat, surf), surf))
        seen.add(surf.name)
    for nd in nt.nodes:
        if nd.type in {'DISPLACEMENT', 'BUMP', 'NORMAL_MAP'} and nd.name not in seen:
            sections.append(('NODE:' + nd.name, _clean_node_title(mat, nd), nd))
            seen.add(nd.name)
    # Include connected Image nodes (displacement/primary image first, matching Softimage's Image1 section!)
    img_nodes = [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.name not in seen]
    # Prefer displacement-linked image first, then others
    disp_img = None
    disp_nd = next((n for n in nt.nodes if n.type == 'DISPLACEMENT'), None)
    if disp_nd:
        disp_img = _trace_upstream_node(disp_nd.inputs.get('Height'))
    if disp_img and disp_img in img_nodes:
        img_nodes.remove(disp_img)
        img_nodes.insert(0, disp_img)
    for im_nd in img_nodes[:3]:
        sections.append(('NODE:' + im_nd.name, _clean_node_title(mat, im_nd), im_nd))
        seen.add(im_nd.name)
    return sections


def _socket_label(mat, node, sock):
    name = sock.name
    is_rs = bool(mat and mat.get('openxsi_redshift_conversion'))
    if is_rs and node.type == 'OUTPUT_MATERIAL':
        disp_is_bump = (name == 'Displacement' and sock.is_linked and sock.links[0].from_node.type in {'BUMP', 'NORMAL_MAP'})
        return {'Surface': 'Surface', 'Volume': 'Shadow', 'Displacement': 'Bump Map' if disp_is_bump else 'Displacement', 'Thickness': 'Photon'}.get(name, name)
    if is_rs and node.type == 'RGBTOBW' and name == 'Color':
        return 'Input'
    if is_rs and node.type in {'NORMAL_MAP', 'BUMP'} and name in {'Color', 'Height'}:
        return 'Input'
    return name


def _socket_bounds(sock):
    smin = getattr(sock, 'min_value', None)
    smax = getattr(sock, 'max_value', None)
    try:
        bl_prop = sock.bl_rna.properties.get('default_value')
        if bl_prop:
            if smin is None:
                smin = getattr(bl_prop, 'soft_min', 0.0)
            if smax is None:
                smax = getattr(bl_prop, 'soft_max', 1.0)
    except Exception:
        pass
    lo = 0.0 if smin is None else float(smin)
    hi = 1.0 if smax is None else float(smax)
    if hi <= lo or hi > 1000.0:
        if sock.name in {'IOR'}:
            lo, hi = 1.0, 3.0
        elif sock.name in {'Strength', 'Scale', 'Distance', 'Emission Strength'}:
            lo, hi = 0.0, 10.0
        elif sock.name in {'Fac', 'Factor', 'Roughness', 'Metallic', 'Alpha', 'Transmission Weight', 'Specular IOR Level'}:
            lo, hi = 0.0, 1.0
        else:
            lo, hi = -10.0, 10.0
    return lo, hi


def _enum_choices(node, prop_name):
    try:
        prop = node.bl_rna.properties.get(prop_name)
        if prop and hasattr(prop, 'enum_items'):
            return tuple(item.identifier for item in prop.enum_items)
    except Exception:
        pass
    return ()


# ---------------------------------------------------------------------------
# Softimage PPG Drawing
# ---------------------------------------------------------------------------
def _draw_shader_node_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    mat = bpy.data.materials.get(sess['mat_name'])
    if mat is None:
        return
    nt = mat.node_tree if mat.use_nodes else None
    mode = sess.get('mode', 'MATERIAL')
    scroll = float(sess.get('scroll', 0.0))
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    import softimage_ppg as ppg
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    lh = p.h / p.s
    sb_w = 13.0
    cw = lw - sb_w
    gx, gw = 6.0, cw - 12.0
    ix, iw = gx + 8.0, gw - 16.0
    plug_w = 18.0
    row_w = iw - plug_w
    bx = ix + 114.0
    vw = 48.0

    # Determine sections to render
    if mode == 'MATERIAL':
        sections = _material_stack_nodes(mat)
    else:
        nd = nt.nodes.get(sess.get('node_name', '')) if nt else None
        if nd is None:
            nd = _primary_surface_node(mat)
        if nd is not None:
            sess['node_name'] = nd.name
        sections = [('NODE:' + nd.name, _clean_node_title(mat, nd), nd)] if nd else [('MAT', mat.name, None)]

    # Top Softimage toolbar + Quick-Jump Section Tabs (matching DefaultLib : lambert5SG!)
    p.box(0, 0, lw, lh, ppg.COLORS['bg'])
    # Authentic Softimage 2015 SP2 top PPG icon strip (24px)
    p.box(0, 0, lw, 24, ppg.COLORS['toolbar'])
    p.box(0, 23, lw, 1, ppg.COLORS['rule'])

    # Left: Key/Lock + Prev/Next keyframe mini buttons
    p.border_round(4, 3, 18, 17, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
    p.text(9, 4, 'P', size=9.5, bold=True, color=(0.55, 0.14, 0.14, 1.0))
    p.border_round(24, 3, 16, 17, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
    p.poly([(34, 6), (29, 11.5), (34, 17)], ppg.COLORS['ink'])
    p.border_round(41, 3, 16, 17, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
    p.poly([(47, 6), (52, 11.5), (47, 17)], ppg.COLORS['ink'])

    # Right: Softimage History & Hierarchy Navigation pill [▲][◀][▶] + [↺][Stack][?]
    hist = GLOBAL_HISTORY
    hidx = GLOBAL_HIST_IDX
    sess['history'] = hist
    sess['hist_idx'] = hidx
    can_up = (_parent_target(mat, mode, sess.get('node_name', '')) is not None)
    can_back = (hidx > 0 and len(hist) > 1)
    can_fwd = (0 <= hidx < len(hist) - 1)

    nav_x = max(66.0, lw - 142.0)
    # Recessed Softimage pill frame around [▲][◀][▶]
    p.border_round(nav_x - 2, 2, 66, 19, (0.64, 0.64, 0.63, 1.0), radius=3, border=(0.48, 0.48, 0.47, 1.0))
    def _nav_btn(bx, key_id, enabled, glyph_kind):
        hov = (ppg._BTN_HOVER.get(wptr) == key_id) if enabled else False
        prs = (ppg._BTN_PRESSED.get(wptr) == key_id) if enabled else False
        fill = (0.62, 0.62, 0.61, 1.0) if prs else ((0.83, 0.83, 0.82, 1.0) if hov else ((0.75, 0.75, 0.74, 1.0) if enabled else (0.69, 0.69, 0.68, 1.0)))
        bd = (0.20, 0.20, 0.20, 1.0) if enabled else (0.50, 0.50, 0.49, 1.0)
        ink = (0.14, 0.14, 0.14, 1.0) if enabled else (0.50, 0.50, 0.49, 1.0)
        p.border_round(bx, 3, 20, 17, fill, radius=1, border=bd)
        if enabled and not prs:
            p.box(bx + 1, 4, 18, 1, (0.86, 0.86, 0.85, 1.0))
        if glyph_kind == 'up':
            p.poly([(bx + 10, 5.5), (bx + 4.5, 11.5), (bx + 15.5, 11.5)], ink)
            p.box(bx + 7.5, 11.2, 5.0, 3.2, ink)
            p.box(bx + 4.5, 15.2, 11.0, 1.4, ink)
        elif glyph_kind == 'back':
            p.poly([(bx + 4.0, 11.5), (bx + 10.5, 6.2), (bx + 10.5, 16.8)], ink)
            p.box(bx + 10.0, 9.6, 6.0, 3.8, ink)
        elif glyph_kind == 'fwd':
            p.poly([(bx + 16.0, 11.5), (bx + 9.5, 6.2), (bx + 9.5, 16.8)], ink)
            p.box(bx + 4.0, 9.6, 6.0, 3.8, ink)
        if enabled:
            p.hits.append(('BTN', key_id, bx, 3, bx + 20, 20, None))

    _nav_btn(nav_x, 'NAV_UP', can_up, 'up')
    _nav_btn(nav_x + 21, 'NAV_BACK', can_back, 'back')
    _nav_btn(nav_x + 42, 'NAV_FWD', can_fwd, 'fwd')

    # Softimage utility icons: Revert (↺), Full Material Stack (folder), Help (?)
    rx = nav_x + 70.0
    hov_r = (ppg._BTN_HOVER.get(wptr) == 'REVERT_PPG')
    p.border_round(rx, 3, 20, 17, (0.82, 0.82, 0.81, 1.0) if hov_r else ppg.COLORS['btn'], radius=3, border=(0.42, 0.42, 0.41, 1.0))
    p.stroke([(rx + 5.5, 12.0), (rx + 5.5, 8.2), (rx + 8.0, 6.0), (rx + 12.5, 6.0), (rx + 14.8, 8.2), (rx + 14.8, 15.0)], width=2.2, color=(0.24, 0.24, 0.24, 1.0))
    p.poly([(rx + 2.5, 11.0), (rx + 8.5, 11.0), (rx + 5.5, 15.5)], (0.20, 0.20, 0.20, 1.0))
    p.hits.append(('BTN', 'REVERT_PPG', rx, 3, rx + 20, 20, None))

    sx = rx + 22.0
    stack_en = (mode != 'MATERIAL')
    hov_s = (ppg._BTN_HOVER.get(wptr) == 'SHOW_STACK') if stack_en else False
    p.border_round(sx, 3, 20, 17, (0.82, 0.82, 0.81, 1.0) if hov_s else (ppg.COLORS['btn'] if stack_en else (0.69, 0.69, 0.68, 1.0)), radius=3, border=(0.42, 0.42, 0.41, 1.0))
    fc = (0.24, 0.24, 0.24, 1.0) if stack_en else (0.48, 0.48, 0.47, 1.0)
    p.poly([(sx + 4, 7), (sx + 9, 5), (sx + 15, 7), (sx + 12, 15), (sx + 7, 16)], fc)
    p.poly([(sx + 5, 7.5), (sx + 9, 6), (sx + 13.5, 7.5), (sx + 9.5, 9)], (0.86, 0.86, 0.85, 1.0))
    if stack_en:
        p.hits.append(('BTN', 'SHOW_STACK', sx, 3, sx + 20, 20, None))

    hx = sx + 22.0
    p.border_round(hx, 3, 20, 17, ppg.COLORS['btn'], radius=3, border=(0.42, 0.42, 0.41, 1.0))
    p.text(hx + 6.5, 4, '?', size=11.0, bold=True, color=ppg.COLORS['ink'])
    top_help_hint = (sections[0][1] if sections else '') or (mat.name if mat else 'render-tree')
    p.hits.append(('HELP', top_help_hint, hx, 3, hx + 20, 20, None))

    # Quick-jump header tabs (wrap cleanly onto 2 rows just like Softimage!)
    hdr_y = 26.0
    if len(sections) > 1:
        tx_c = 6.0
        row_h_t = 18.0
        for sec_id, sec_lbl, _ in sections:
            tw = min(168.0, max(54.0, p._text_w(sec_lbl, size=10.0) + 14.0))
            if tx_c + tw > lw - 8.0 and tx_c > 8.0:
                tx_c = 6.0
                hdr_y += row_h_t + 1.0
            is_act = (sess.get('active_sec', sections[0][0]) == sec_id)
            p.box(tx_c, hdr_y, tw, row_h_t, ppg.COLORS['tab_active'] if is_act else ppg.COLORS['tab_idle'])
            p.text(tx_c + 7, hdr_y + 2, sec_lbl[:28], size=10.0, bold=is_act, color=ppg.COLORS['ink'])
            p.hits.append(('JUMP_SEC', sec_id, tx_c, hdr_y, tx_c + tw, hdr_y + row_h_t, sec_id))
            tx_c += tw + 2.0
        hdr_y += row_h_t + 2.0
        p.box(0, hdr_y, lw, 1, ppg.COLORS['rule'])
        hdr_y += 2.0

    content_top = hdr_y
    footer_h = 28.0
    view_bot = lh - footer_h
    y = content_top - scroll
    section_offsets = {}  # sec_id -> absolute content offset for quick jump

    def _vis(yy, hh=20.0):
        return (yy >= content_top - 2.0) and (yy + hh <= view_bot)

    def _draw_group(gy, gh, gtitle):
        if gy + gh >= content_top and gy <= view_bot:
            y0 = max(content_top, gy)
            y1 = min(view_bot, gy + gh)
            if y1 - y0 > 10.0:
                p.group(gx, y0, gw, y1 - y0, gtitle if gy >= content_top - 2.0 else '')

    def _draw_plug(px, py, linked_node=None, unlink_key=None):
        """Softimage right-side parameter connection plug icon (red if linked, gray if unlinked)."""
        if not _vis(py, 16):
            return
        if linked_node is not None:
            p.border_round(px, py + 2, 14, 13, (0.82, 0.20, 0.18, 1.0), radius=3, border=(0.25, 0.06, 0.06, 1.0))
            p.box(px + 2, py + 7, 5, 3, (0.14, 0.04, 0.04, 1.0))
            p.box(px + 8, py + 5, 4, 7, (0.14, 0.04, 0.04, 1.0))
            p.hits.append(('INSPECT_NODE', linked_node.name, px - 1, py + 1, px + 15, py + 16, linked_node.name))
        else:
            p.border_round(px, py + 2, 14, 13, (0.64, 0.64, 0.63, 1.0), radius=3, border=(0.35, 0.35, 0.34, 1.0))
            p.box(px + 3, py + 7, 4, 3, (0.28, 0.28, 0.28, 1.0))
            p.box(px + 8, py + 5, 3, 7, (0.28, 0.28, 0.28, 1.0))

    def _draw_subtabs(yy, tab_rows, active_tab, tab_group_key):
        """Draw 1- or 2-row Softimage sub-tabs inside a section."""
        for row in tab_rows:
            tx_s = gx
            if _vis(yy, 19):
                for tkey, tlbl in row:
                    tw = max(44.0, p._text_w(tlbl, size=9.8) + 14.0)
                    on = (tkey == active_tab)
                    fill = ppg.COLORS['tab_active'] if on else ppg.COLORS['tab_idle']
                    p.border_round(tx_s, yy, tw, 18, fill, radius=2, border=ppg.COLORS['line'] if on else ppg.COLORS['group_border'])
                    p.text(tx_s + 6, yy + 2, tlbl, size=9.8, bold=on, color=ppg.COLORS['ink'])
                    p.hits.append(('SUBTAB', f'{tab_group_key}:{tkey}', tx_s, yy, tx_s + tw, yy + 18, (tab_group_key, tkey)))
                    tx_s += tw + 2.0
            yy += 19.0
        if _vis(yy, 2):
            p.box(gx, yy, gw, 1, ppg.COLORS['rule'])
        return yy + 4.0

    def _draw_section_header(yy, sec_id, sec_title):
        section_offsets[sec_id] = (yy + scroll) - content_top
        collapsed_secs = sess.setdefault('collapsed_secs', set())
        is_open = sec_id not in collapsed_secs
        if _vis(yy, 19):
            p.box(0, yy, cw, 19, (0.67, 0.67, 0.66, 1.0))
            p.box(0, yy, cw, 1, ppg.COLORS['rule'])
            p.box(0, yy + 18, cw, 1, ppg.COLORS['rule'])
            arrow = 'v ' if is_open else '> '
            p.text(6, yy + 3, arrow + sec_title, size=10.4, bold=True, color=ppg.COLORS['ink'])
            p.border_round(cw - 20, yy + 2, 14, 14, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
            p.text(cw - 16, yy + 2, '?', size=9.5, color=ppg.COLORS['ink'])
            p.hits.append(('HELP', sec_title, cw - 20, yy + 2, cw - 6, yy + 16, None))
            p.hits.append(('TOGGLE_SEC', sec_id, 0, yy, cw - 24, yy + 19, sec_id))
        return yy + 22.0, is_open

    # Helper rows for Redshift parameters
    def _rs_slider(yy, kind, param, label, vmin, vmax, fmt='{:.3f}', is_int=False, linked_node=None, enabled=True, plug=True):
        skey = f'RS:{kind}:{param}'
        raw_v = _rs_get(mat, kind, param)
        if isinstance(raw_v, (list, tuple)):
            val = float(raw_v[0]) if raw_v else 0.0
        else:
            try:
                val = float(raw_v)
            except (TypeError, ValueError):
                val = 0.0
        if linked_node is not None:
            if _vis(yy, 20):
                p.text(ix, yy + 3, label, size=10.2, color=(0.55, 0.24, 0.12, 1.0))
                lx_end = ix + p._text_w(label, size=10.2) + 4
                if lx_end < bx - 4:
                    p.dots(lx_end, bx - 3, yy + 10)
                pw = max(46.0, row_w - (bx - ix) - 4.0)
                p.capsule(bx, yy + 1, pw, 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                p.text(bx + 7, yy + 3, f'<- {_clean_node_title(mat, linked_node)}'[:22], size=9.6, color=(0.76, 0.94, 0.78, 1.0))
                p.hits.append(('INSPECT_NODE', linked_node.name, bx, yy + 1, bx + pw, yy + 18, linked_node.name))
            if plug:
                _draw_plug(ix + iw - 15, yy, linked_node=linked_node)
            return yy + 21.0
        if _vis(yy, 19):
            p.slider(
                ix, yy, row_w if plug else iw, skey, label, val, vmin, vmax,
                fmt=('{:.0f}' if is_int else fmt), box_x=bx, val_w=vw, enabled=enabled,
                editing=(ek == skey), edit_text=eb,
            )
            if plug:
                _draw_plug(ix + iw - 15, yy, linked_node=None)
        return yy + 21.0

    def _rs_check(yy, kind, param, label, enabled=True, plug=False):
        ckey = f'RSBOOL:{kind}:{param}'
        val = bool(_rs_get(mat, kind, param))
        if _vis(yy, 19):
            p.checkbox_right(ix, yy, row_w if plug else iw, ckey, label, val, enabled=enabled)
            if plug:
                _draw_plug(ix + iw - 15, yy, linked_node=None)
        return yy + 20.0

    def _rs_choice(yy, kind, param, label, enum_table, enabled=True, plug=False):
        ckey = f'RSENUM:{kind}:{param}'
        cur = _rs_get(mat, kind, param, 0)
        lbl_val = _enum_label(enum_table, param, cur)
        if _vis(yy, 20):
            p.choice(ix, yy, row_w if plug else iw, ckey, label, lbl_val, box_x=bx, enabled=enabled)
            if plug:
                _draw_plug(ix + iw - 15, yy, linked_node=None)
        return yy + 22.0

    def _rs_color(yy, kind, param, label, linked_node=None, enabled=True, plug=True):
        if linked_node is not None:
            if _vis(yy, 42):
                p.box(ix, yy + 4, 7, 7, ppg.COLORS['line'])
                p.box(ix + 1, yy + 5, 5, 5, ppg.COLORS['anim_dot'])
                p.text(ix + 12, yy + 2, label, size=10.2, color=ppg.COLORS['ink'])
                sw_x = ix + 104
                lx_end = ix + 12 + p._text_w(label, size=10.2) + 4
                if lx_end < sw_x - 4:
                    p.dots(lx_end, sw_x - 3, yy + 9)
                # Softimage '?' black swatch for connected color shader + linked shader pill
                p.border_round(sw_x, yy, 22, 22, (0.04, 0.04, 0.04, 1.0), radius=2, border=ppg.COLORS['border_dark'])
                p.text(sw_x + 7, yy + 3, '?', size=13.0, bold=True, color=(0.96, 0.96, 0.96, 1.0))
                p.border_round(sw_x, yy + 25, 22, 13, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
                p.text(sw_x + 2, yy + 26, 'RGB', size=8.5, color=ppg.COLORS['ink'])
                px0 = sw_x + 28
                pw = max(60.0, (ix + row_w) - px0 - 3)
                p.capsule(px0, yy + 3, pw, 18, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                p.text(px0 + 7, yy + 5, f'<- {_clean_node_title(mat, linked_node)}'[:20], size=9.6, color=(0.76, 0.94, 0.78, 1.0))
                p.hits.append(('INSPECT_NODE', linked_node.name, sw_x, yy, px0 + pw, yy + 24, linked_node.name))
                if plug:
                    _draw_plug(ix + iw - 15, yy + 4, linked_node=linked_node)
            return yy + 42.0
        raw_c = _rs_get(mat, kind, param, [1.0, 1.0, 1.0])
        rgb = tuple(float(raw_c[i]) for i in range(3)) if isinstance(raw_c, (list, tuple)) and len(raw_c) >= 3 else (1.0, 1.0, 1.0)
        if _vis(yy, 42):
            p.rgb_color(ix, yy, row_w if plug else iw, label, rgb, key_prefix=f'RSRGB:{kind}:{param}', enabled=enabled)
            if plug:
                _draw_plug(ix + iw - 15, yy + 4, linked_node=None)
        return yy + 44.0

    def _draw_socket_row(yy, node_ref, sock):
        lbl = _socket_label(mat, node_ref, sock)
        skey = f'SOCK:{node_ref.name}:{sock.identifier}'
        if sock.is_linked:
            src_nd = sock.links[0].from_node
            src_nm = _clean_node_title(mat, src_nd)
            if _vis(yy, 20):
                p.text(ix, yy + 3, lbl, size=10.2, color=ppg.COLORS['ink'])
                lx_end = ix + p._text_w(lbl, size=10.2) + 4
                if lx_end < bx - 4:
                    p.dots(lx_end, bx - 3, yy + 10)
                pill_w = max(50.0, iw - (bx - ix) - 48.0)
                p.capsule(bx, yy + 1, pill_w, 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                p.text(bx + 7, yy + 3, f'<- {src_nm}'[:20], size=9.6, color=(0.75, 0.92, 0.78, 1.0))
                p.hits.append(('INSPECT_NODE', src_nd.name, bx, yy + 1, bx + pill_w, yy + 18, src_nd.name))
                p.button(ix + iw - 44.0, yy + 1, 44.0, 17, f'UNLINK:{node_ref.name}:{sock.identifier}', 'Unlink')
            return yy + 22.0
        if sock.type == 'RGBA' and hasattr(sock, 'default_value'):
            col = tuple(float(sock.default_value[i]) for i in range(3))
            if _vis(yy, 42):
                p.rgb_color(ix, yy, iw, lbl, col, key_prefix=f'RGB:{node_ref.name}:{sock.identifier}')
            return yy + 44.0
        if sock.type in {'VALUE', 'INT'} and hasattr(sock, 'default_value'):
            lo, hi = _socket_bounds(sock)
            val = float(sock.default_value)
            fmt = '{:.0f}' if sock.type == 'INT' else '{:.3f}'
            if _vis(yy, 20):
                p.slider(ix, yy, iw, skey, lbl, val, lo, hi, fmt=fmt, box_x=bx, val_w=vw, editing=(ek == skey), edit_text=eb)
            return yy + 22.0
        if sock.type == 'BOOLEAN' and hasattr(sock, 'default_value'):
            if _vis(yy, 19):
                p.checkbox_right(ix, yy, iw, f'BOOL:{node_ref.name}:{sock.identifier}', lbl, bool(sock.default_value))
            return yy + 20.0
        return yy

    # -----------------------------------------------------------------------
    # Render each section in stack (or single focused node)
    # -----------------------------------------------------------------------
    subtabs = sess.setdefault('subtabs', {})
    for sec_id, sec_title, nd in sections:
        y, is_open = _draw_section_header(y, sec_id, sec_title)
        if not is_open:
            y += 4.0
            continue

        # === SECTION: Material Root (Name / OpenGL Display) ===
        if sec_id == 'MAT':
            mtab = subtabs.get('MAT', 'Name')
            y = _draw_subtabs(y, [[('Name', 'Name'), ('OpenGL', 'OpenGL Display')]], mtab, 'MAT')
            if mtab == 'Name':
                if _vis(y, 20):
                    p.capsule(gx, y, gw, 18, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                    disp_m = (eb + '|') if ek == 'MAT_NAME' else mat.name
                    p.text(gx + 8, y + 2, disp_m[:36], size=10.2, color=ppg.COLORS['entry_dark_ink'])
                    p.hits.append(('EDIT_NAME', 'MAT_NAME', gx, y, gx + gw, y + 18, None))
                y += 24.0
            else:
                g_y = y
                _draw_group(g_y, 108.0, 'OpenGL Display')
                y = g_y + 16.0
                if _vis(y, 42):
                    p.rgb_color(ix, y, iw, 'Diffuse Color', tuple(float(mat.diffuse_color[i]) for i in range(3)), key_prefix='MATDIFF')
                y += 44.0
                if _vis(y, 20):
                    p.slider(ix, y, iw, 'MATPROP:metallic', 'Metallic', float(mat.metallic), 0.0, 1.0, fmt='{:.2f}', box_x=bx, val_w=vw, editing=(ek == 'MATPROP:metallic'), edit_text=eb)
                y += 22.0
                if _vis(y, 20):
                    p.slider(ix, y, iw, 'MATPROP:roughness', 'Roughness', float(mat.roughness), 0.0, 1.0, fmt='{:.2f}', box_x=bx, val_w=vw, editing=(ek == 'MATPROP:roughness'), edit_text=eb)
                y = g_y + 114.0
            continue

        # === SECTION: Full 7-Tab Redshift_Architectural PPG ===
        if _is_rs_arch(mat, nd):
            atab = subtabs.get(sec_id, 'Diffuse')
            y = _draw_subtabs(y, [RS_ARCH_TABS_ROW1, RS_ARCH_TABS_ROW2], atab, sec_id)
            # Name row
            if _vis(y, 20):
                p.text(ix, y + 3, 'Name', size=10.2, color=ppg.COLORS['ink'])
                p.dots(ix + 36, bx - 4, y + 10)
                p.capsule(bx, y + 1, iw - (bx - ix), 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                p.text(bx + 7, y + 3, _clean_node_title(mat, nd)[:30], size=10.0, color=ppg.COLORS['entry_dark_ink'])
            y += 23.0

            if atab == 'Diffuse':
                g_y = y
                _draw_group(g_y, 126.0, 'Diffuse')
                y = g_y + 16.0
                y = _rs_color(y, 'arch', 'diffuse', 'Color', linked_node=_arch_linked_source(mat, nd, 'diffuse'))
                y = _rs_slider(y, 'arch', 'diffuse_weight', 'Weight', 0.0, 1.0, fmt='{:.3f}')
                y = _rs_slider(y, 'arch', 'diffuse_roughness', 'Roughness', 0.0, 1.0, fmt='{:.3f}')
                y = _rs_check(y, 'arch', 'no_diffuse_bump', 'Disable Bump Mapping')
                y = g_y + 132.0

                g_y = y
                _draw_group(g_y, 108.0, 'Translucency')
                y = g_y + 16.0
                tr_on = bool(_rs_get(mat, 'arch', 'refr_translucency', False))
                y = _rs_check(y, 'arch', 'refr_translucency', 'Enable')
                y = _rs_color(y, 'arch', 'refr_trans_color', 'Color', enabled=tr_on)
                y = _rs_slider(y, 'arch', 'refr_trans_weight', 'Weight', 0.0, 1.0, fmt='{:.3f}', enabled=tr_on)
                y = g_y + 114.0

            elif atab == 'Reflection':
                g_y = y
                _draw_group(g_y, 174.0, 'Primary Reflection')
                y = g_y + 16.0
                y = _rs_slider(y, 'arch', 'reflectivity', 'Weight', 0.0, 1.0, fmt='{:.3f}', linked_node=_arch_linked_source(mat, nd, 'reflectivity'))
                y = _rs_color(y, 'arch', 'refl_color', 'Color')
                y = _rs_choice(y, 'arch', 'refl_brdf', 'BRDF', RS_ARCH_ENUMS)
                y = _rs_slider(y, 'arch', 'refl_gloss', 'Glossiness', 0.0, 1.0, fmt='{:.3f}', linked_node=_arch_linked_source(mat, nd, 'refl_gloss'))
                y = _rs_slider(y, 'arch', 'refl_gloss_samples', 'Samples', 1.0, 256.0, is_int=True, plug=False)
                y = _rs_check(y, 'arch', 'no_refl0_bump', 'Disable Prim. Refl. Bump')
                y = g_y + 180.0

                g_y = y
                _draw_group(g_y, 174.0, 'Fresnel')
                y = g_y + 16.0
                use_ior = bool(_rs_get(mat, 'arch', 'brdf_fresnel', True))
                lock_ior = bool(_rs_get(mat, 'arch', 'brdf_fresnel_lockIOR', True))
                y = _rs_check(y, 'arch', 'brdf_fresnel', 'Use Index of Refraction')
                y = _rs_check(y, 'arch', 'brdf_fresnel_lockIOR', 'Lock to Refraction IOR', enabled=use_ior)
                y = _rs_slider(y, 'arch', 'brdf_fresnel_ior', 'IOR', 1.0, 4.0, fmt='{:.3f}', enabled=(use_ior and not lock_ior))
                y = _rs_choice(y, 'arch', 'brdf_fresnel_type', 'Medium Type', RS_ARCH_ENUMS, enabled=use_ior)
                y = _rs_slider(y, 'arch', 'brdf_0_degree_refl', 'Facing Reflectivity', 0.0, 1.0, fmt='{:.3f}', enabled=(not use_ior))
                y = _rs_slider(y, 'arch', 'brdf_90_degree_refl', 'Perp. Reflectivity', 0.0, 1.0, fmt='{:.3f}', enabled=(not use_ior))
                y = _rs_slider(y, 'arch', 'brdf_curve', 'Curve Falloff', 0.1, 20.0, fmt='{:.2f}', enabled=(not use_ior))
                y = g_y + 180.0

                g_y = y
                _draw_group(g_y, 108.0, 'Common Reflection')
                y = g_y + 16.0
                y = _rs_check(y, 'arch', 'refl_is_metal', 'Metal Material')
                y = _rs_slider(y, 'arch', 'hl_vs_refl_balance', 'HL vs Refl Balance', 0.0, 1.0, fmt='{:.2f}')
                y = _rs_slider(y, 'arch', 'anisotropy', 'Anisotropy', -1.0, 1.0, fmt='{:.3f}')
                y = _rs_slider(y, 'arch', 'anisotropy_rotation', 'Rotation', 0.0, 1.0, fmt='{:.3f}')
                y = g_y + 114.0

            elif atab == 'SecRefl':
                g_y = y
                _draw_group(g_y, 174.0, 'Secondary Reflection')
                y = g_y + 16.0
                y = _rs_slider(y, 'arch', 'refl_base', 'Weight', 0.0, 1.0, fmt='{:.3f}')
                y = _rs_color(y, 'arch', 'refl_base_color', 'Color')
                y = _rs_choice(y, 'arch', 'refl_base_brdf', 'BRDF', RS_ARCH_ENUMS)
                y = _rs_slider(y, 'arch', 'refl_base_gloss', 'Glossiness', 0.0, 1.0, fmt='{:.3f}')
                y = _rs_slider(y, 'arch', 'refl_base_gloss_samples', 'Samples', 1.0, 256.0, is_int=True, plug=False)
                y = _rs_check(y, 'arch', 'no_refl1_bump', 'Disable Sec. Refl. Bump')
                y = g_y + 180.0

                g_y = y
                _draw_group(g_y, 152.0, 'Secondary Fresnel')
                y = g_y + 16.0
                b_ior = bool(_rs_get(mat, 'arch', 'brdf_base_fresnel', True))
                b_lock = bool(_rs_get(mat, 'arch', 'brdf_base_fresnel_lockIOR', True))
                y = _rs_check(y, 'arch', 'brdf_base_fresnel', 'Use Index of Refraction')
                y = _rs_check(y, 'arch', 'brdf_base_fresnel_lockIOR', 'Lock to Refraction IOR', enabled=b_ior)
                y = _rs_slider(y, 'arch', 'brdf_base_fresnel_ior', 'IOR', 1.0, 4.0, fmt='{:.3f}', enabled=(b_ior and not b_lock))
                y = _rs_slider(y, 'arch', 'brdf_base_0_degree_refl', 'Facing Reflectivity', 0.0, 1.0, fmt='{:.3f}', enabled=(not b_ior))
                y = _rs_slider(y, 'arch', 'brdf_base_90_degree_refl', 'Perp. Reflectivity', 0.0, 1.0, fmt='{:.3f}', enabled=(not b_ior))
                y = _rs_slider(y, 'arch', 'brdf_base_curve', 'Curve Falloff', 0.1, 20.0, fmt='{:.2f}', enabled=(not b_ior))
                y = g_y + 158.0

            elif atab == 'Refraction':
                g_y = y
                _draw_group(g_y, 232.0, 'Refraction')
                y = g_y + 16.0
                y = _rs_slider(y, 'arch', 'transparency', 'Weight', 0.0, 1.0, fmt='{:.3f}', linked_node=_arch_linked_source(mat, nd, 'transparency'))
                y = _rs_color(y, 'arch', 'refr_color', 'Color')
                y = _rs_slider(y, 'arch', 'refr_gloss', 'Glossiness', 0.0, 1.0, fmt='{:.3f}')
                y = _rs_slider(y, 'arch', 'refr_gloss_samples', 'Samples', 1.0, 256.0, is_int=True, plug=False)
                y = _rs_slider(y, 'arch', 'refr_ior', 'Index of Refraction', 1.0, 4.0, fmt='{:.3f}')
                y = _rs_check(y, 'arch', 'no_refr_bump', 'Disable Refr. Bump')
                y = _rs_check(y, 'arch', 'thin_walled', 'Thin Walled')
                y = _rs_check(y, 'arch', 'do_refractive_caustics', 'Enable Refractive Caustics')
                y = _rs_check(y, 'arch', 'global_vol_scatter', 'Allow Global Vol. Scattering')
                y = g_y + 238.0

                g_y = y
                _draw_group(g_y, 128.0, 'Fog / Absorption')
                y = g_y + 16.0
                fg_on = bool(_rs_get(mat, 'arch', 'refr_falloff_on', False))
                ec_on = bool(_rs_get(mat, 'arch', 'refr_falloff_color_on', False))
                y = _rs_check(y, 'arch', 'refr_falloff_on', 'Enable')
                y = _rs_slider(y, 'arch', 'refr_falloff_dist', 'Distance', 0.0, 100.0, fmt='{:.2f}', enabled=fg_on)
                y = _rs_check(y, 'arch', 'refr_falloff_color_on', 'Use End Color', enabled=fg_on)
                y = _rs_color(y, 'arch', 'refr_falloff_color', 'End Color', enabled=(fg_on and ec_on))
                y = g_y + 134.0

            elif atab == 'AO':
                g_y = y
                _draw_group(g_y, 294.0, 'Ambient Occlusion')
                y = g_y + 16.0
                ao_on = bool(_rs_get(mat, 'arch', 'ao_on', False))
                y = _rs_check(y, 'arch', 'ao_on', 'Enable')
                y = _rs_choice(y, 'arch', 'ao_combineMode', 'Combine Mode', RS_ARCH_ENUMS, enabled=ao_on)
                y = _rs_check(y, 'arch', 'ao_applyToIncandescence', 'Apply to Incandescence', enabled=ao_on)
                y = _rs_check(y, 'arch', 'ao_compensateForExposure', 'Exposure Compensation', enabled=ao_on)
                y = _rs_slider(y, 'arch', 'ao_samples', 'Samples', 1.0, 256.0, is_int=True, enabled=ao_on, plug=False)
                y = _rs_slider(y, 'arch', 'ao_distance', 'Max Distance', 0.0, 100.0, fmt='{:.2f}', enabled=ao_on)
                y = _rs_slider(y, 'arch', 'ao_spread', 'Spread', 0.0, 1.0, fmt='{:.2f}', enabled=ao_on)
                y = _rs_slider(y, 'arch', 'ao_falloff', 'Falloff', 0.0, 10.0, fmt='{:.2f}', enabled=ao_on)
                y = _rs_check(y, 'arch', 'ao_invert', 'Invert Normal', enabled=ao_on)
                y = _rs_color(y, 'arch', 'ao_dark', 'Shadow Color', enabled=ao_on)
                y = _rs_color(y, 'arch', 'ao_ambient', 'Ambient Color', enabled=ao_on)
                y = g_y + 300.0

            elif atab == 'Opt':
                ov_on = bool(_rs_get(mat, 'arch', 'depth_override', False))
                g_y = y
                _draw_group(g_y, 62.0, 'Trace Depth Overrides')
                y = g_y + 16.0
                y = _rs_check(y, 'arch', 'depth_override', 'Enable Trace Depth Overrides')
                y = _rs_slider(y, 'arch', 'combined_depth', 'Combined Depth', 1.0, 32.0, is_int=True, enabled=ov_on, plug=False)
                y = g_y + 68.0

                g_y = y
                _draw_group(g_y, 126.0, 'Reflection')
                y = g_y + 16.0
                rc_on = bool(_rs_get(mat, 'arch', 'refl_enablecutoff', False))
                y = _rs_slider(y, 'arch', 'refl_depth', 'Trace Depth', 0.0, 32.0, is_int=True, enabled=ov_on, plug=False)
                y = _rs_check(y, 'arch', 'refl_hl_only', 'Specular Highlights Only')
                y = _rs_check(y, 'arch', 'skip_inside_refl', 'Skip Weak Internal Refl.')
                y = _rs_check(y, 'arch', 'refl_enablecutoff', 'Cut-off Override Enable')
                y = _rs_slider(y, 'arch', 'refl_cutoff', 'Cut-off Threshold', 0.0, 1.0, fmt='{:.3f}', enabled=rc_on, plug=False)
                y = g_y + 132.0

                g_y = y
                _draw_group(g_y, 84.0, 'Refraction')
                y = g_y + 16.0
                tc_on = bool(_rs_get(mat, 'arch', 'refr_enablecutoff', False))
                y = _rs_slider(y, 'arch', 'refr_depth', 'Trace Depth', 0.0, 32.0, is_int=True, enabled=ov_on, plug=False)
                y = _rs_check(y, 'arch', 'refr_enablecutoff', 'Cut-off Override Enable')
                y = _rs_slider(y, 'arch', 'refr_cutoff', 'Cut-off Threshold', 0.0, 1.0, fmt='{:.3f}', enabled=tc_on, plug=False)
                y = g_y + 90.0

            elif atab == 'Misc':
                g_y = y
                _draw_group(g_y, 174.0, 'Miscellaneous')
                y = g_y + 16.0
                y = _rs_slider(y, 'arch', 'cutout_opacity', 'Cutout Opacity', 0.0, 1.0, fmt='{:.3f}', linked_node=_arch_linked_source(mat, nd, 'cutout_opacity'))
                y = _rs_color(y, 'arch', 'additional_color', 'Incandescent Color', linked_node=_arch_linked_source(mat, nd, 'additional_color'))
                y = _rs_slider(y, 'arch', 'incandescent_scale', 'Incandescent Scale', 0.0, 10.0, fmt='{:.2f}')
                y = _rs_check(y, 'arch', 'propagate_alpha', 'Propagate Alpha')
                y = _rs_check(y, 'arch', 'additional_bump_mode', 'Additional Bump Mode')
                b_src = _arch_linked_source(mat, nd, 'bump_input')
                if b_src is not None:
                    y = _rs_slider(y, 'arch', 'bump_input', 'Bump Input', 0.0, 1.0, linked_node=b_src)
                y = g_y + 180.0
            continue

        # === SECTION: Authentic Softimage Redshift_DisplacementMap ===
        if _is_rs_disp(mat, nd):
            g_y = y
            _draw_group(g_y, 86.0, 'Texture')
            y = g_y + 16.0
            enc = int(_rs_get(mat, 'disp', 'map_encoding', 2))
            y = _rs_slider(y, 'disp', 'scale', 'Scale', 0.0, 2.0, fmt='{:.3f}')
            y = _rs_choice(y, 'disp', 'map_encoding', 'Map Encoding', RS_DISP_ENUMS)
            y = _rs_choice(y, 'disp', 'space_type', 'Space Type', RS_DISP_ENUMS, enabled=(enc != 2))
            y = g_y + 92.0

            g_y = y
            _draw_group(g_y, 44.0, 'Tangents')
            y = g_y + 16.0
            if _vis(y, 20):
                t_val = str(_rs_get(mat, 'disp', 'tangents', '') or '(none)')
                p.choice(ix, y, row_w, 'RSNOOP:tangents', 'Tangents Channel', t_val, box_x=bx, enabled=(enc == 0))
            y = g_y + 50.0

            g_y = y
            _draw_group(g_y, 108.0, 'Change Range')
            y = g_y + 16.0
            y = _rs_slider(y, 'disp', 'oldrange_min', 'Old Range Min', -10.0, 10.0, fmt='{:.2f}')
            y = _rs_slider(y, 'disp', 'oldrange_max', 'Old Range Max', -10.0, 10.0, fmt='{:.2f}')
            y = _rs_slider(y, 'disp', 'newrange_min', 'New Range Min', -10.0, 10.0, fmt='{:.2f}')
            y = _rs_slider(y, 'disp', 'newrange_max', 'New Range Max', -10.0, 10.0, fmt='{:.2f}')
            y = g_y + 114.0
            continue

        # === SECTION: Authentic Softimage Redshift_BumpMap ===
        if _is_rs_bump(mat, nd):
            en_b = bool(_rs_get(mat, 'bump', 'inuse', True))
            itype = int(_rs_get(mat, 'bump', 'inputType', 1 if nd.type == 'NORMAL_MAP' else 0))
            in_sock = nd.inputs.get('Color') if nd.type == 'NORMAL_MAP' else nd.inputs.get('Height')
            b_src = _trace_upstream_node(in_sock)
            g_y = y
            _draw_group(g_y, 198.0, 'General')
            y = g_y + 16.0
            y = _rs_check(y, 'bump', 'inuse', 'Enabled')
            y = _rs_choice(y, 'bump', 'inputType', 'Input Map Type', RS_BUMP_ENUMS, enabled=en_b)
            y = _rs_color(y, 'bump', 'input', 'Input', linked_node=b_src, enabled=en_b)
            y = _rs_slider(y, 'bump', 'scale', 'Height Scale', 0.0, 5.0, fmt='{:.3f}', enabled=en_b)
            y = _rs_check(y, 'bump', 'factorInObjScale', 'Affected By Object Scale', enabled=(en_b and itype == 0))
            y = _rs_check(y, 'bump', 'unbiasedNormalMap', 'Unbiased Normals', enabled=(en_b and itype != 0))
            y = _rs_check(y, 'bump', 'flipY', 'Flip Normal Y', enabled=(en_b and itype != 0))
            y = g_y + 204.0

            g_y = y
            _draw_group(g_y, 108.0, 'Change Range')
            y = g_y + 16.0
            y = _rs_slider(y, 'bump', 'oldrange_min', 'Old Range Min', -10.0, 10.0, fmt='{:.2f}', enabled=(en_b and itype == 0))
            y = _rs_slider(y, 'bump', 'oldrange_max', 'Old Range Max', -10.0, 10.0, fmt='{:.2f}', enabled=(en_b and itype == 0))
            y = _rs_slider(y, 'bump', 'newrange_min', 'New Range Min', -10.0, 10.0, fmt='{:.2f}', enabled=(en_b and itype == 0))
            y = _rs_slider(y, 'bump', 'newrange_max', 'New Range Max', -10.0, 10.0, fmt='{:.2f}', enabled=(en_b and itype == 0))
            y = g_y + 114.0
            continue

        # === SECTION: Softimage Image Shader (Texture / Image Filtering / Advanced) ===
        if nd is not None and nd.type == 'TEX_IMAGE':
            im = nd.image
            itab = subtabs.get(sec_id, 'Texture')
            y = _draw_subtabs(y, [[('Texture', 'Texture'), ('Filtering', 'Image Filtering'), ('Advanced', 'Advanced')]], itab, sec_id)
            if _vis(y, 20):
                p.text(ix, y + 3, 'Name', size=10.2, color=ppg.COLORS['ink'])
                p.dots(ix + 36, bx - 4, y + 10)
                p.capsule(bx, y + 1, iw - (bx - ix), 17, ppg.COLORS['entry_dark'], border=ppg.COLORS['border_dark'], rad=6)
                p.text(bx + 7, y + 3, _clean_node_title(mat, nd)[:30], size=10.0, color=ppg.COLORS['entry_dark_ink'])
            y += 23.0

            if itab == 'Texture':
                g_y = y
                _draw_group(g_y, 174.0, 'Image')
                y = g_y + 16.0
                if _vis(y, 20):
                    clip_nm = im.name if im else '(none)'
                    pill_w = max(72.0, row_w - 78.0)
                    p.capsule(ix, y + 1, pill_w, 17, ppg.COLORS['btn'], border=ppg.COLORS['line'], rad=4)
                    p.text(ix + 6, y + 3, clip_nm[:22], size=9.6, color=ppg.COLORS['ink'])
                    p.button(ix + pill_w + 4, y + 1, 34, 17, f'EDIT_CLIP:{nd.name}', 'Edit')
                    p.button(ix + pill_w + 41, y + 1, 34, 17, f'NEW_CLIP:{nd.name}', 'New')
                    _draw_plug(ix + iw - 15, y, linked_node=(nd if im else None))
                y += 23.0
                if _vis(y, 112):
                    p.image_preview(ix + 24, y, iw - 48, 110, im)
                y += 116.0
                if _vis(y, 16):
                    info = f'{im.size[0]} x {im.size[1]}  |  {im.colorspace_settings.name}' if im else 'No image assigned'
                    p.text(ix, y, info[:46], size=9.2, color=ppg.COLORS['muted'])
                y = g_y + 180.0

                g_y = y
                _draw_group(g_y, 44.0, 'Texture Projection')
                y = g_y + 16.0
                if _vis(y, 20):
                    p.choice(ix, y, iw, f'PROP:{nd.name}:projection', 'Projection', str(nd.projection), box_x=bx)
                y = g_y + 50.0
            elif itab == 'Filtering':
                g_y = y
                _draw_group(g_y, 64.0, 'Image Filtering')
                y = g_y + 16.0
                if _vis(y, 20):
                    p.choice(ix, y, iw, f'PROP:{nd.name}:interpolation', 'Filtering', str(nd.interpolation), box_x=bx)
                y += 22.0
                if _vis(y, 20):
                    p.choice(ix, y, iw, f'PROP:{nd.name}:extension', 'Wrap Mode', str(nd.extension), box_x=bx)
                y = g_y + 70.0
            else:
                g_y = y
                _draw_group(g_y, 64.0, 'Advanced')
                y = g_y + 16.0
                if _vis(y, 18):
                    cs = im.colorspace_settings.name if im else '(none)'
                    p.text(ix, y + 2, f'Color Space: {cs}', size=10.0, color=ppg.COLORS['ink'])
                y += 20.0
                if _vis(y, 18):
                    am = im.alpha_mode if im else '(none)'
                    p.text(ix, y + 2, f'Alpha Mode: {am}', size=10.0, color=ppg.COLORS['ink'])
                y = g_y + 70.0
            continue

        # === SECTION: Generic / Non-Redshift Node (Color_to_Scalar, Bump, NormalMap, Principled, etc.) ===
        if nd is not None:
            extra_props = []
            if nd.type == 'NORMAL_MAP':
                extra_props.append(('space', 'Space', str(nd.space)))
            elif nd.type == 'BUMP':
                extra_props.append(('invert', 'Invert', bool(nd.invert)))
            elif nd.type == 'DISPLACEMENT':
                extra_props.append(('space', 'Space', str(nd.space)))
            elif nd.type in {'MATH', 'VECT_MATH'}:
                extra_props.append(('operation', 'Operation', str(nd.operation)))
                if hasattr(nd, 'use_clamp'):
                    extra_props.append(('use_clamp', 'Clamp', bool(nd.use_clamp)))
            elif nd.type == 'MIX':
                extra_props.append(('blend_type', 'Blend Mode', str(nd.blend_type)))
            socks = [s for s in nd.inputs if s.enabled and not s.hide]
            gh = 24.0 + len(extra_props) * 22.0 + sum(44.0 if (not s.is_linked and s.type == 'RGBA') else 22.0 for s in socks)
            if nd.type == 'RGBTOBW':
                gh += 20.0
            g_y = y
            _draw_group(g_y, max(54.0, gh), _clean_node_title(mat, nd))
            y = g_y + 16.0
            for pname, plabel, pval in extra_props:
                if isinstance(pval, bool):
                    if _vis(y, 19):
                        p.checkbox_right(ix, y, iw, f'NBOOL:{nd.name}:{pname}', plabel, pval)
                    y += 20.0
                else:
                    if _vis(y, 20):
                        p.choice(ix, y, iw, f'PROP:{nd.name}:{pname}', plabel, pval, box_x=bx)
                    y += 22.0
            for s in socks:
                y = _draw_socket_row(y, nd, s)
            if nd.type == 'RGBTOBW' and _vis(y, 18):
                p.text(ix, y + 2, 'Converts RGB color input to scalar luminance (out).', size=9.2, color=ppg.COLORS['muted'])
                y += 18.0
            y = g_y + max(54.0, gh) + 8.0

    sess['section_offsets'] = section_offsets
    total_h = (y + scroll) - content_top + 12.0
    view_h = max(40.0, view_bot - content_top)
    max_scroll = max(0.0, total_h - view_h)
    sess['max_scroll'] = max_scroll
    if scroll > max_scroll:
        sess['scroll'] = max_scroll

    # Softimage pale-gray vertical scrollbar (draggable!)
    sb_x = lw - sb_w
    p.box(sb_x, content_top, sb_w, view_h, (0.60, 0.60, 0.59, 1.0))
    p.box(sb_x, content_top, 1, view_h, ppg.COLORS['rule'])
    if max_scroll > 1.0:
        thumb_h = max(26.0, view_h * (view_h / max(view_h, total_h)))
        thumb_y = content_top + (view_h - thumb_h) * (sess['scroll'] / max_scroll)
        p.border_round(sb_x + 2, thumb_y, sb_w - 4, thumb_h, (0.92, 0.92, 0.91, 1.0), radius=2, border=ppg.COLORS['line'])
        if thumb_h > 20.0:
            p.box(sb_x + int(sb_w / 2), thumb_y + 7, 1, thumb_h - 14, (0.46, 0.46, 0.45, 1.0))
        p.hits.append(('SCROLLBAR', 'SB', sb_x - 2, content_top, lw, content_top + view_h, (content_top, view_h, thumb_y, thumb_h, max_scroll)))

    # Fixed Softimage footer bar
    p.box(0, view_bot, lw, footer_h, ppg.COLORS['toolbar'])
    p.box(0, view_bot, lw, 1, ppg.COLORS['rule'])
    p.button(6, view_bot + 4, 118, 20, 'UPDATE_BALL', 'Update Shaderball')
    p.button(lw - 66, view_bot + 4, 60, 20, 'CLOSE', 'Close')

    # Popup dropdown overlay (handles Redshift enums, Blender RNA enums, and History right-click list)
    pop = sess.get('popup')
    if pop:
        pop_kind, target_info, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        if px + pw > lw - 4:
            px = max(4.0, lw - 4.0 - pw)
        if py + ph > view_bot - 2:
            py = max(24.0, view_bot - 2 - ph)
        if pop_kind == 'HIST_LIST':
            p.border_round(px, py, pw, ph, (0.91, 0.91, 0.90, 1.0), radius=3, border=(0.14, 0.14, 0.14, 1.0))
            for idx, (opt_val, opt_lbl) in enumerate(opts):
                oy = py + 2 + idx * 19
                okey = f'{pop_kind}:{idx}'
                if ppg._BTN_HOVER.get(wptr) == okey:
                    p.box(px + 2, oy, pw - 4, 18, (0.73, 0.82, 0.89, 1.0))
                p.text(px + 8, oy + 2, str(opt_lbl)[:32], size=10.0, color=ppg.COLORS['ink'])
                p.hits.append(('POP_OPT', okey, px, oy, px + pw, oy + 19, (pop_kind, target_info, opt_val)))
        else:
            p.border_round(px, py, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
            for idx, (opt_val, opt_lbl) in enumerate(opts):
                oy = py + 2 + idx * 19
                is_cur = False
                if pop_kind == 'RSENUM':
                    is_cur = (int(_rs_get(mat, target_info[0], target_info[1], 0)) == int(opt_val))
                elif pop_kind == 'RNA' and nt:
                    t_nd = nt.nodes.get(target_info[0])
                    is_cur = (t_nd is not None and str(getattr(t_nd, target_info[1], '')) == str(opt_val))
                if is_cur:
                    p.box(px + 2, oy, pw - 4, 18, ppg.COLORS['tab_active'])
                    p.text(px + 6, oy + 2, str(opt_lbl), size=10.0, color=ppg.COLORS['ink'], bold=True)
                else:
                    p.text(px + 6, oy + 2, str(opt_lbl), size=10.0, color=ppg.COLORS['entry_dark_ink'])
                p.hits.append(('POP_OPT', f'{pop_kind}:{idx}', px, oy, px + pw, oy + 19, (pop_kind, target_info, opt_val)))

    HITS[wptr] = p


# ---------------------------------------------------------------------------
# Modal Interaction Operator
# ---------------------------------------------------------------------------
class OPENXSI_OT_shader_node_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.shader_node_ppg_modal'
    bl_label = 'Shader Node PPG Interaction'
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
            import softimage_ppg as ppg
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        mat = bpy.data.materials.get(sess['mat_name'])
        nt = mat.node_tree if (mat and mat.use_nodes) else None

        import softimage_ppg as ppg
        if not self.drag:
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _commit_edit():
            ek_c = sess.get('edit_key')
            eb_c = (sess.get('edit_buf') or '').strip()
            sess.pop('edit_bounds', None)
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if not ek_c or not eb_c or mat is None:
                return
            if ek_c == 'MAT_NAME' and not mat.library:
                old_nm = mat.name
                mat.name = eb_c
                sess['mat_name'] = mat.name
                hist = sess.get('history', [])
                for hi, entry in enumerate(hist):
                    if len(entry) == 3 and entry[0] == old_nm:
                        hist[hi] = (mat.name, entry[1], entry[2])
                _set_ppg_title(win, mat, sess.get('mode', 'MATERIAL'), nt.nodes.get(sess.get('node_name', '')) if nt else None)
                _notify_material_changed(context.scene, mat)
                return
            try:
                v = float(eb_c)
                if ek_c.startswith('RS:'):
                    _, rk, rp = ek_c.split(':', 2)
                    if rp in {'refl_gloss_samples', 'refl_base_gloss_samples', 'refr_gloss_samples', 'ao_samples', 'combined_depth', 'refl_depth', 'refr_depth'}:
                        v = int(round(v))
                    _rs_set(mat, rk, rp, v, context.scene)
                elif ek_c.startswith('SOCK:') and nt is not None:
                    _, nd_nm, sid = ek_c.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                    if sock and hasattr(sock, 'default_value'):
                        sock.default_value = int(round(v)) if sock.type == 'INT' else v
                        _notify_material_changed(context.scene, mat)
                elif ek_c.startswith('MATPROP:'):
                    setattr(mat, ek_c[8:], max(0.0, min(1.0, v)))
                    _notify_material_changed(context.scene, mat)
            except ValueError:
                pass

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and not sess.get('popup'):
            delta = -36.0 if event.type == 'WHEELUPMOUSE' else 36.0
            sess['scroll'] = max(0.0, min(float(sess.get('max_scroll', 0.0)), float(sess.get('scroll', 0.0)) + delta))
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if self.drag:
            kind_d, key_d, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    if kind_d == 'SCROLL':
                        ly = (p.h - event.mouse_region_y) / p.s
                        t = max(0.0, min(1.0, (ly - vmin - x0) / max(1.0, x1)))
                        sess['scroll'] = t * vmax
                    elif mat is not None:
                        if event.shift:
                            dx = (event.mouse_x - getattr(self, '_drag_last_x', event.mouse_x)) / max(1.0, p.s * (x1 - x0))
                            base_t = getattr(self, '_drag_t', max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0))))
                            t = max(0.0, min(1.0, base_t + dx * 0.1))
                        else:
                            t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                        self._drag_last_x = event.mouse_x
                        self._drag_t = t
                        val = vmin + t * (vmax - vmin)
                        if kind_d == 'RS':
                            rk, rp = key_d
                            if rp in {'refl_gloss_samples', 'refl_base_gloss_samples', 'refr_gloss_samples', 'ao_samples', 'combined_depth', 'refl_depth', 'refr_depth'}:
                                val = int(round(val))
                            _rs_set(mat, rk, rp, val, context.scene)
                        elif kind_d == 'RSRGB':
                            rk, rp, ch = key_d
                            col = list(_rs_get(mat, rk, rp, [1.0, 1.0, 1.0]))
                            while len(col) < 3:
                                col.append(1.0)
                            kp = f'RSRGB:{rk}:{rp}'
                            if event.ctrl and ppg.color_mode(kp) == 'RGB':
                                delta = val - col[ch]
                                col = [max(vmin, min(vmax, col[i] + delta)) for i in range(3)]
                            else:
                                col[:3] = list(ppg.apply_color_channel(col, kp, ch, val))
                            _rs_set(mat, rk, rp, col[:3], context.scene)
                        elif kind_d == 'SOCK' and nt is not None:
                            nd_nm, sid = key_d
                            nd_t = nt.nodes.get(nd_nm)
                            sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                            if sock and hasattr(sock, 'default_value'):
                                sock.default_value = int(round(val)) if sock.type == 'INT' else val
                                _notify_material_changed(context.scene, mat)
                        elif kind_d == 'RGB' and nt is not None:
                            nd_nm, sid, ch = key_d
                            nd_t = nt.nodes.get(nd_nm)
                            sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                            if sock and hasattr(sock, 'default_value'):
                                col = list(sock.default_value)
                                kp = f'RGB:{nd_nm}:{sid}'
                                if event.ctrl and ppg.color_mode(kp) == 'RGB':
                                    delta = val - col[ch]
                                    for i in range(min(3, len(col))):
                                        col[i] = max(vmin, min(vmax, col[i] + delta))
                                else:
                                    col[:3] = list(ppg.apply_color_channel(col, kp, ch, val))
                                sock.default_value = tuple(col)
                                _notify_material_changed(context.scene, mat)
                        elif kind_d == 'MATDIFF':
                            col = list(mat.diffuse_color)
                            if event.ctrl and ppg.color_mode('MATDIFF') == 'RGB':
                                delta = val - col[key_d]
                                for i in range(3):
                                    col[i] = max(0.0, min(1.0, col[i] + delta))
                            else:
                                col[:3] = list(ppg.apply_color_channel(col, 'MATDIFF', key_d, val))
                            mat.diffuse_color = tuple(col)
                            _notify_material_changed(context.scene, mat)
                        elif kind_d == 'MATPROP':
                            setattr(mat, key_d, max(0.0, min(1.0, val)))
                            _notify_material_changed(context.scene, mat)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type == 'TAB':
                cur_ek = sess.get('edit_key')
                _commit_edit()
                p = HITS.get(self.win_ptr)
                if p:
                    fields = [h for h in p.hits if h[0] == 'SLIDER_VAL']
                    idx_f = next((i for i, h in enumerate(fields) if h[1] == cur_ek), -1)
                    if fields and idx_f >= 0:
                        nxt = fields[(idx_f + (-1 if event.shift else 1)) % len(fields)]
                        sess['edit_key'] = nxt[1]
                        sess['edit_buf'] = f'{nxt[6][2]:g}'
                        sess['edit_bounds'] = (nxt[6][0], nxt[6][1])
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit()
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'ESC':
                sess['edit_key'] = None
                sess['edit_buf'] = ''
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                sess['edit_buf'] = sess.get('edit_buf', '')[:-1]
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                sess['edit_buf'] = sess.get('edit_buf', '') + event.unicode
                area.tag_redraw()
                return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS' and sess.get('popup'):
            sess['popup'] = None
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        # Softimage Page Up / Page Down history navigation inside Property Editor
        if not sess.get('edit_key') and event.value == 'PRESS' and event.type in {'PAGE_UP', 'PAGE_DOWN'}:
            _step_history(context, -1 if event.type == 'PAGE_UP' else 1)
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        # Right-click on Previous (◀) or Next (▶) displays selectable history dropdown (Softimage docs)
        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if hit and hit[0] == 'BTN' and hit[1] in {'NAV_BACK', 'NAV_FWD'}:
                _, key_r, x0_r, _, _, y1_r, _ = hit
                if key_r == 'NAV_BACK':
                    indices = list(range(GLOBAL_HIST_IDX - 1, -1, -1))
                else:
                    indices = list(range(GLOBAL_HIST_IDX + 1, len(GLOBAL_HISTORY)))
                opts = [(i, _history_entry_label(GLOBAL_HISTORY[i])) for i in indices if bpy.data.materials.get(GLOBAL_HISTORY[i][0]) is not None][:14]
                if opts:
                    sess['popup'] = ('HIST_LIST', key_r, x0_r, y1_r + 2, 200.0, opts)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
            if sess.get('popup'):
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                if sess.get('popup'):
                    sess['popup'] = None
                    area.tag_redraw()
                if sess.get('edit_key'):
                    _commit_edit()
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind in {'SLIDER_VAL', 'EDIT_NAME'} and key == sess['edit_key']):
                _commit_edit()
            if kind == 'POP_OPT':
                pop_kind, target_info, opt_val = meta
                if pop_kind == 'HIST_LIST':
                    sess['popup'] = None
                    _step_history(context, 0, target_idx=int(opt_val))
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if pop_kind == 'RSENUM' and mat is not None:
                    _rs_set(mat, target_info[0], target_info[1], int(opt_val), context.scene)
                elif pop_kind == 'RNA' and nt is not None:
                    t_nd = nt.nodes.get(target_info[0])
                    if t_nd is not None:
                        try:
                            setattr(t_nd, target_info[1], opt_val)
                            _notify_material_changed(context.scene, mat)
                        except Exception:
                            pass
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if sess.get('popup'):
                sess['popup'] = None
            if kind == 'SCROLLBAR':
                c_top, v_h, th_y, th_h, m_scr = meta
                ly = (p.h - event.mouse_region_y) / p.s
                track_span = max(1.0, v_h - th_h)
                if th_y <= ly <= th_y + th_h:
                    grab_off = ly - th_y
                else:
                    grab_off = th_h * 0.5
                    t = max(0.0, min(1.0, (ly - grab_off - c_top) / track_span))
                    sess['scroll'] = t * m_scr
                self.drag = ('SCROLL', None, c_top, track_span, grab_off, m_scr)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if kind == 'JUMP_SEC':
                sess['active_sec'] = meta
                sess.setdefault('collapsed_secs', set()).discard(meta)
                off = float(sess.get('section_offsets', {}).get(meta, 0.0))
                sess['scroll'] = max(0.0, min(float(sess.get('max_scroll', 0.0)), off))
            elif kind == 'TOGGLE_SEC':
                cset = sess.setdefault('collapsed_secs', set())
                if meta in cset:
                    cset.remove(meta)
                else:
                    cset.add(meta)
            elif kind == 'SUBTAB':
                tgroup, tkey = meta
                sess.setdefault('subtabs', {})[tgroup] = tkey
            elif kind == 'EDIT_NAME' and key == 'MAT_NAME' and mat is not None:
                sess['edit_key'] = 'MAT_NAME'
                sess['edit_buf'] = mat.name
            elif kind == 'INSPECT_NODE' and nt is not None:
                t_nd = nt.nodes.get(meta)
                if t_nd is not None:
                    sec_id = 'NODE:' + t_nd.name
                    if sess.get('mode') == 'MATERIAL' and sec_id in sess.get('section_offsets', {}):
                        sess['active_sec'] = sec_id
                        sess.setdefault('collapsed_secs', set()).discard(sec_id)
                        sess['scroll'] = max(0.0, min(float(sess.get('max_scroll', 0.0)), float(sess['section_offsets'][sec_id])))
                    else:
                        _navigate_to(win, sess, mat, 'NODE', t_nd.name, push_history=True)
            elif kind == 'CHECK' and mat is not None:
                if key.startswith('RSBOOL:'):
                    _, rk, rp = key.split(':', 2)
                    _rs_set(mat, rk, rp, not bool(_rs_get(mat, rk, rp, False)), context.scene)
                elif key.startswith('BOOL:') and nt is not None:
                    _, nd_nm, sid = key.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                    if sock:
                        sock.default_value = not bool(sock.default_value)
                        _notify_material_changed(context.scene, mat)
                elif key.startswith('NBOOL:') and nt is not None:
                    _, nd_nm, pk = key.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    if nd_t:
                        setattr(nd_t, pk, not bool(getattr(nd_t, pk, False)))
                        _notify_material_changed(context.scene, mat)
            elif kind == 'CHOICE' and mat is not None:
                if key.startswith('RSENUM:'):
                    _, rk, rp = key.split(':', 2)
                    table = RS_ARCH_ENUMS if rk == 'arch' else (RS_DISP_ENUMS if rk == 'disp' else RS_BUMP_ENUMS)
                    opts = table.get(rp, ())
                    if opts:
                        sess['popup'] = ('RSENUM', (rk, rp), x0, y1 + 1, max(130, x1 - x0), opts)
                elif key.startswith('PROP:') and nt is not None:
                    _, nd_nm, pk = key.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    if nd_t:
                        opts = tuple((o, o) for o in _enum_choices(nd_t, pk)[:16])
                        if opts:
                            sess['popup'] = ('RNA', (nd_nm, pk), x0, y1 + 1, max(130, x1 - x0), opts)
            elif kind == 'SLIDER_VAL':
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER' and mat is not None:
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                self._drag_last_x = event.mouse_x
                self._drag_t = t
                val = vmin + t * (vmax - vmin)
                if key.startswith('RS:'):
                    _, rk, rp = key.split(':', 2)
                    if rp in {'refl_gloss_samples', 'refl_base_gloss_samples', 'refr_gloss_samples', 'ao_samples', 'combined_depth', 'refl_depth', 'refr_depth'}:
                        val = int(round(val))
                    _rs_set(mat, rk, rp, val, context.scene)
                    self.drag = ('RS', (rk, rp), x0, x1, vmin, vmax)
                elif key.startswith('RSRGB:'):
                    rest, ch_c = key[6:].rsplit('_', 1)
                    rk, rp = rest.split(':', 1)
                    ch_i = {'R': 0, 'G': 1, 'B': 2}[ch_c]
                    col = list(_rs_get(mat, rk, rp, [1.0, 1.0, 1.0]))
                    while len(col) < 3:
                        col.append(1.0)
                    col[:3] = list(ppg.apply_color_channel(col, f'RSRGB:{rk}:{rp}', ch_i, val))
                    _rs_set(mat, rk, rp, col[:3], context.scene)
                    self.drag = ('RSRGB', (rk, rp, ch_i), x0, x1, vmin, vmax)
                elif key.startswith('SOCK:') and nt is not None:
                    _, nd_nm, sid = key.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                    if sock:
                        sock.default_value = int(round(val)) if sock.type == 'INT' else val
                        _notify_material_changed(context.scene, mat)
                        self.drag = ('SOCK', (nd_nm, sid), x0, x1, vmin, vmax)
                elif key.startswith('RGB:') and nt is not None:
                    rest, ch_c = key[4:].rsplit('_', 1)
                    nd_nm, sid = rest.split(':', 1)
                    ch_i = {'R': 0, 'G': 1, 'B': 2}[ch_c]
                    nd_t = nt.nodes.get(nd_nm)
                    sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                    if sock:
                        col = list(sock.default_value)
                        col[:3] = list(ppg.apply_color_channel(col, f'RGB:{nd_nm}:{sid}', ch_i, val))
                        sock.default_value = tuple(col)
                        _notify_material_changed(context.scene, mat)
                        self.drag = ('RGB', (nd_nm, sid, ch_i), x0, x1, vmin, vmax)
                elif key.startswith('MATDIFF_'):
                    ch_i = {'R': 0, 'G': 1, 'B': 2}[key[8:]]
                    col = list(mat.diffuse_color)
                    col[:3] = list(ppg.apply_color_channel(col, 'MATDIFF', ch_i, val))
                    mat.diffuse_color = tuple(col)
                    _notify_material_changed(context.scene, mat)
                    self.drag = ('MATDIFF', ch_i, x0, x1, vmin, vmax)
                elif key.startswith('MATPROP:'):
                    pk = key[8:]
                    setattr(mat, pk, max(0.0, min(1.0, val)))
                    _notify_material_changed(context.scene, mat)
                    self.drag = ('MATPROP', pk, x0, x1, vmin, vmax)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'NAV_UP' and mat is not None:
                    tgt = _parent_target(mat, sess.get('mode', 'MATERIAL'), sess.get('node_name', ''))
                    if tgt is not None:
                        _navigate_to(win, sess, mat, tgt[0], tgt[1], push_history=True)
                elif key == 'NAV_BACK':
                    _step_history(context, -1)
                elif key == 'NAV_FWD':
                    _step_history(context, 1)
                elif key == 'REVERT_PPG' and mat is not None:
                    _restore_snapshot(mat, sess.get('revert_snap'), context.scene)
                elif key == 'SHOW_STACK' and mat is not None:
                    _navigate_to(win, sess, mat, 'MATERIAL', '', push_history=True)
                elif key == 'UPDATE_BALL' and mat is not None:
                    try:
                        import material_manager as mm
                        mm.preview(mat, True)
                    except Exception:
                        pass
                elif key.startswith('EDIT_CLIP:') and nt is not None:
                    nd_t = nt.nodes.get(key[10:])
                    im_t = nd_t.image if (nd_t and nd_t.type == 'TEX_IMAGE') else None
                    if im_t is not None:
                        def _open_c():
                            try:
                                import image_clip_ppg
                                image_clip_ppg.open_clip_ppg(bpy.context, im_t)
                            except Exception:
                                pass
                            return None
                        bpy.app.timers.register(_open_c, first_interval=0.03)
                elif key.startswith('NEW_CLIP:'):
                    bpy.ops.image.open('INVOKE_DEFAULT')
                elif key.startswith('UNLINK:') and nt is not None:
                    _, nd_nm, sid = key.split(':', 2)
                    nd_t = nt.nodes.get(nd_nm)
                    sock = next((s for s in nd_t.inputs if s.identifier == sid), None) if nd_t else None
                    if sock:
                        for lk in list(sock.links):
                            nt.links.remove(lk)
                        _notify_material_changed(context.scene, mat)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_node_ppg(context, material, node=None, *, _push_history=True):
    import softimage_ppg as ppg
    if material is None:
        return {'CANCELLED'}
    # Double-clicking a Material apple or Material Output opens the full Softimage stacked Material PPG!
    if node is None or node.type == 'OUTPUT_MATERIAL':
        mode = 'MATERIAL'
        full_title = f'DefaultLib : {material.name}'
        win_w, win_h = 376, 680
    else:
        mode = 'NODE'
        full_title = f'{material.name} : {_clean_node_title(material, node)}'
        win_w, win_h = 376, 560
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, win_w, win_h)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    node_nm = node.name if (mode == 'NODE' and node is not None) else ''
    existing = SESSIONS.get(wptr)
    if existing is None:
        existing = {
            'mat_name': material.name,
            'node_name': node_nm,
            'mode': mode,
            'history': GLOBAL_HISTORY,
            'hist_idx': GLOBAL_HIST_IDX,
            'subtabs': {},
            'collapsed_secs': set(),
            'section_offsets': {},
            'active_sec': 'MAT' if mode == 'MATERIAL' else ('NODE:' + node_nm),
            'scroll': 0.0,
            'max_scroll': 0.0,
            'popup': None,
            'edit_key': None,
            'edit_buf': '',
            'revert_snap': None,
        }
        SESSIONS[wptr] = existing
    _navigate_to(win, existing, material, mode, node_nm, push_history=_push_history)
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.shader_node_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_ppg_history_step(bpy.types.Operator):
    bl_idname = 'openxsi.ppg_history_step'
    bl_label = 'Property Editor History Step'

    direction: bpy.props.IntProperty(default=-1)

    def execute(self, context):
        if _step_history(context, -1 if self.direction < 0 else 1):
            return {'FINISHED'}
        return {'PASS_THROUGH'}


@bpy.app.handlers.persistent
def _on_load_clear_history(_):
    global GLOBAL_HIST_IDX
    GLOBAL_HISTORY.clear()
    GLOBAL_HIST_IDX = -1


class OPENXSI_OT_shader_node_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.shader_node_ppg'
    bl_label = 'Shader Node PPG'

    material_name: bpy.props.StringProperty(default='')
    node_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        mat = bpy.data.materials.get(self.material_name)
        if mat is None:
            return {'CANCELLED'}
        nt = mat.node_tree if mat.use_nodes else None
        node = nt.nodes.get(self.node_name) if (nt and self.node_name) else None
        return open_node_ppg(context, mat, node)


CLASSES = (
    OPENXSI_OT_shader_node_ppg_modal,
    OPENXSI_OT_shader_node_ppg,
    OPENXSI_OT_ppg_history_step,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_shader_node_ppg, (), 'WINDOW', 'POST_PIXEL')
    if _on_load_clear_history not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_clear_history)
    km = bpy.context.window_manager.keyconfigs.addon
    if km and not NAV_KEYS:
        for nm, sp in (('Window', 'EMPTY'), ('3D View', 'VIEW_3D')):
            keymap = km.keymaps.new(name=nm, space_type=sp)
            for ktype, d in (('PAGE_UP', -1), ('PAGE_DOWN', 1)):
                kmi = keymap.keymap_items.new(OPENXSI_OT_ppg_history_step.bl_idname, ktype, 'PRESS')
                kmi.properties.direction = d
                NAV_KEYS.append((keymap, kmi))


def unregister():
    global DRAW_HANDLE, GLOBAL_HIST_IDX
    if _on_load_clear_history in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_clear_history)
    for keymap, kmi in NAV_KEYS:
        try:
            keymap.keymap_items.remove(kmi)
        except Exception:
            pass
    NAV_KEYS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    GLOBAL_HISTORY.clear()
    GLOBAL_HIST_IDX = -1
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
