"""Restore bounded image, opacity and height-bump data recorded by Softimage."""
import json
import math
import re
from math import pi
from pathlib import Path

import bpy


class UnsupportedMaterial(ValueError):
    pass


_PROJECT_MEDIA_FOLDERS = (
    'Pictures', 'Models', 'Textures', 'Render_Pictures', 'Scenes', 'Simulation', 'Composites',
)
_MEDIA_INDEX_CACHE = {}


def _split_win_parts(raw_path):
    return [part for part in re.split(r'[\\/]+', str(raw_path).strip()) if part]


def _folder_index(folder):
    key = str(folder).lower()
    cached = _MEDIA_INDEX_CACHE.get(key)
    if cached is not None:
        return cached
    index = {}
    try:
        if folder.is_dir():
            for item in folder.rglob('*'):
                if item.is_file():
                    index.setdefault(item.name.lower(), item)
    except OSError:
        pass
    _MEDIA_INDEX_CACHE[key] = index
    return index


def resolve_media_path(raw_path, source=None):
    """Resolve a Softimage/FBX texture path, remapping stale drive prefixes and searching project folders."""
    if not raw_path:
        return None
    raw_str = str(raw_path).strip()
    if not raw_str:
        return None
    p = Path(raw_str)
    try:
        if p.is_file():
            return p
    except OSError:
        pass

    if source is None:
        return None
    src = Path(source)
    scene_dir = src.parent
    project_root = scene_dir.parent
    parts = _split_win_parts(raw_str)
    filename = parts[-1] if parts else p.name
    if not filename:
        return None

    candidates = []
    # 1. Remap stale drive/root prefix by matching the project folder name (e.g. S:\DOUBLE_ZAPPER\... -> I:\XSI_DATABASES\DOUBLE_ZAPPER\...)
    proj_name_low = project_root.name.lower()
    for idx, part in enumerate(parts[:-1]):
        if part.lower() == proj_name_low:
            candidates.append(project_root.joinpath(*parts[idx + 1:]))
            break

    # 2. Remap by standard Softimage project subfolder (handles renamed project folders too)
    std_low = {name.lower() for name in _PROJECT_MEDIA_FOLDERS}
    for idx, part in enumerate(parts[:-1]):
        if part.lower() in std_low:
            candidates.append(project_root.joinpath(*parts[idx:]))

    # 3. Direct relative / flat fallbacks
    if not p.is_absolute():
        candidates.extend([project_root / p, scene_dir / p])
    candidates.extend([
        project_root / 'Pictures' / filename,
        project_root / 'Models' / filename,
        project_root / filename,
        scene_dir / filename,
    ])

    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except OSError:
            pass

    # 4. Recursive search inside Pictures / Models / Textures (cached per folder)
    fname_low = filename.lower()
    for sub in ('Pictures', 'Models', 'Textures', 'Scenes'):
        hit = _folder_index(project_root / sub).get(fname_low)
        if hit is not None:
            try:
                if hit.is_file():
                    return hit
            except OSError:
                pass
    return None


def relink_missing_images(source):
    """Relink any missing external FILE images (including FBX-imported ones) against the Softimage project root."""
    if not source:
        return 0
    relinked = 0
    for img in bpy.data.images:
        if img.source != 'FILE' or img.packed_file is not None or not img.filepath:
            continue
        raw = img.filepath
        try:
            abs_p = Path(bpy.path.abspath(raw))
            if abs_p.is_file():
                continue
        except OSError:
            pass
        resolved = resolve_media_path(raw, source)
        if resolved is None:
            resolved = resolve_media_path(bpy.path.abspath(raw), source)
        if resolved is not None:
            img.filepath = str(resolved)
            try:
                img.reload()
            except RuntimeError:
                pass
            relinked += 1
            print(f'OPENXSI TEXTURE RELINKED: {img.name} -> {resolved}', flush=True)
    return relinked


class MaterialGraph:
    def __init__(self, tree, nodes, obj, source, default_uv):
        self.tree = tree
        self.native = nodes
        self.obj = obj
        self.source = source
        self.default_uv = default_uv
        self.created = []
        self.cache = {}

    def node(self, kind, label):
        node = self.tree.nodes.new(kind)
        node.label = label
        self.created.append(node)
        return node

    def socket(self, key):
        if key in self.cache:
            return self.cache[key]
        item = self.native[key]
        kind = item['progid']
        values = item['parameters']
        links = item['links']
        if kind == 'Softimage.txt2d-image-explicit.1.0':
            clip = self.native[links['tex']]['parameters']
            raw_file = clip.get('SourceFileName', '')
            resolved = resolve_media_path(raw_file, self.source)
            if resolved is None:
                raise UnsupportedMaterial('Image is unavailable: ' + str(raw_file))
            path = resolved
            uv_name = values.get('tspace_id') or self.default_uv
            if self.obj is not None and getattr(self.obj, 'data', None) and uv_name not in self.obj.data.uv_layers:
                raise UnsupportedMaterial('UV map is unavailable: ' + str(uv_name))
            if any(values.get(key) for key in ('alt_x', 'alt_y', 'alpha', 'alpha_output')):
                raise UnsupportedMaterial('Image alternate/alpha mode needs a native comparison')
            image = self.node('ShaderNodeTexImage', key)
            if path.suffix.lower() == '.pic':
                import softimage_pic
                image.image = softimage_pic.load_pic_image(path, reuse_existing=True)
            else:
                image.image = bpy.data.images.load(str(path), check_existing=True)
            if not image.image.get('openxsi_clip_props'):
                try:
                    import image_clip_ppg as _icp
                    cp_d = _icp.get_clip_props(image.image)
                    if clip.get('RenderColorProfile'):
                        cp_d['color_profile'] = str(clip['RenderColorProfile'])
                    if clip.get('Exposure') is not None:
                        cp_d['exposure'] = float(clip['Exposure'])
                    if clip.get('DisplayGamma') is not None:
                        cp_d['display_gamma'] = float(clip['DisplayGamma'])
                    image.image['openxsi_clip_props'] = json.dumps(cp_d)
                except Exception:
                    pass
            image.extension = 'REPEAT'
            image.interpolation = 'Linear' if values.get('bilinear', True) else 'Closest'
            uv = self.node('ShaderNodeUVMap', uv_name)
            uv.uv_map = uv_name
            mapping = self.node('ShaderNodeVectorMath', 'Softimage image repeats')
            mapping.operation = 'MULTIPLY'
            mapping.inputs[1].default_value = tuple(float(values.get('repeats.' + axis, 1)) for axis in 'xyz')
            self.tree.links.new(uv.outputs[0], mapping.inputs[0])
            self.tree.links.new(mapping.outputs[0], image.inputs['Vector'])
            result = image.outputs['Color']
        elif kind in {'Softimage.sib_color_to_scalar.1.0', 'Softimage.mib_color_intensity.1.0'}:
            gray = self.node('ShaderNodeRGBToBW', key)
            self.tree.links.new(self.socket(links['input']), gray.inputs[0])
            result = gray.outputs[0]
            if kind == 'Softimage.mib_color_intensity.1.0':
                scale = self.node('ShaderNodeMath', 'Softimage intensity')
                scale.operation = 'MULTIPLY'
                scale.inputs[1].default_value = float(values['factor'])
                self.tree.links.new(result, scale.inputs[0])
                result = scale.outputs[0]
        elif kind == 'Softimage.sib_color_invert.1.0':
            inverse = self.node('ShaderNodeInvert', key)
            self.tree.links.new(self.socket(links['input']), inverse.inputs['Color'])
            result = inverse.outputs['Color']
        elif kind == 'Softimage.sib_color_2mix.1.0':
            mix = self.node('ShaderNodeMix', key)
            mix.data_type = 'RGBA'
            w = values.get('weight1', 0.5)
            if isinstance(w, (list, tuple)):
                w = sum(float(x) for x in w[:3]) / max(1, len(w[:3]))
            mix.inputs['Factor'].default_value = max(0.0, min(1.0, float(w)))
            if 'base_color' in links:
                self.tree.links.new(self.socket(links['base_color']), mix.inputs['A'])
            elif isinstance(values.get('base_color'), (list, tuple)):
                c0 = values['base_color']
                mix.inputs['A'].default_value = (float(c0[0]), float(c0[1]), float(c0[2]), 1.0)
            if 'color1' in links:
                self.tree.links.new(self.socket(links['color1']), mix.inputs['B'])
            elif isinstance(values.get('color1'), (list, tuple)):
                c1 = values['color1']
                mix.inputs['B'].default_value = (float(c1[0]), float(c1[1]), float(c1[2]), 1.0)
            result = mix.outputs['Result']
        elif kind in {'Softimage.sib_attribute_color.1.0', 'Redshift.attribute-color.1.0', 'Softimage.sib_attribute_scalar.1.0'}:
            attr = self.node('ShaderNodeAttribute', key)
            attr.attribute_name = str(values.get('attribute') or values.get('AttributeName') or 'Color')
            result = attr.outputs['Fac'] if 'scalar' in kind else attr.outputs['Color']
        elif kind == 'Softimage.sib_scalar_to_color.1.0':
            comb = self.node('ShaderNodeCombineColor', key)
            if 'input' in links:
                src_s = self.socket(links['input'])
                for ch in ('Red', 'Green', 'Blue'):
                    self.tree.links.new(src_s, comb.inputs[ch])
            else:
                v = float(values.get('input', 0.0) or 0.0)
                comb.inputs['Red'].default_value = comb.inputs['Green'].default_value = comb.inputs['Blue'].default_value = v
            result = comb.outputs['Color']
        elif kind == 'Softimage.sib_color_math_basic.1.0':
            mix = self.node('ShaderNodeMix', key)
            mix.data_type = 'RGBA'
            op_map = {0: 'ADD', 1: 'SUBTRACT', 2: 'MULTIPLY', 3: 'DIVIDE'}
            mix.blend_type = op_map.get(int(values.get('op', 2) or 0), 'MULTIPLY')
            mix.inputs['Factor'].default_value = 1.0
            for idx_k, inp_name in (('input1', 'A'), ('input2', 'B')):
                if idx_k in links:
                    self.tree.links.new(self.socket(links[idx_k]), mix.inputs[inp_name])
                elif isinstance(values.get(idx_k), (list, tuple)) and len(values[idx_k]) >= 3:
                    cv = values[idx_k]
                    mix.inputs[inp_name].default_value = (float(cv[0]), float(cv[1]), float(cv[2]), 1.0)
            result = mix.outputs['Result']
        elif kind == 'Softimage.sib_color_correction.1.0':
            hsv = self.node('ShaderNodeHueSaturation', key)
            hsv.inputs['Hue'].default_value = 0.5 + float(values.get('hue', 0.0) or 0.0) / 360.0
            hsv.inputs['Saturation'].default_value = max(0.0, float(values.get('saturation', 1.0) or 1.0))
            hsv.inputs['Value'].default_value = max(0.0, float(values.get('level', 1.0) or 1.0))
            if 'input' in links:
                self.tree.links.new(self.socket(links['input']), hsv.inputs['Color'])
            elif isinstance(values.get('input'), (list, tuple)) and len(values['input']) >= 3:
                cv = values['input']
                hsv.inputs['Color'].default_value = (float(cv[0]), float(cv[1]), float(cv[2]), 1.0)
            result = hsv.outputs['Color']
        elif kind == 'Softimage.sib_color_gamma.1.0':
            gam = self.node('ShaderNodeGamma', key)
            gam.inputs['Gamma'].default_value = max(0.01, float(values.get('gamma', 1.0) or 1.0))
            if 'input' in links:
                self.tree.links.new(self.socket(links['input']), gam.inputs['Color'])
            result = gam.outputs['Color']
        else:
            raise UnsupportedMaterial('Unsupported texture node: ' + kind)
        self.cache[key] = result
        return result

    def remove_created(self):
        for node in reversed(self.created):
            self.tree.nodes.remove(node)


def restore_material(material, entry, obj, source):
    import redshift_cycles
    native=redshift_cycles.surface(entry)
    if native.get('progid','').startswith('Redshift.'):
        try:
            if native['progid'] not in redshift_cycles.ARCH_PROGIDS:
                import redshift_shaders
                if redshift_shaders.translate_scn_redshift(material,entry,obj,source,MaterialGraph) is not None:return True
                raise UnsupportedMaterial('Unsupported Redshift surface: '+native['progid'])
            redshift_cycles.convert(material,entry,obj,source,MaterialGraph)
            return True
        except (KeyError,ValueError,TypeError,OSError,RuntimeError,RecursionError) as error:
            material['openxsi_material_conversion']=json.dumps({'status':'retained_fallback','reason':str(error)})
            print('Retained FBX material',material.name,str(error),flush=True)
            return False
    if material.node_tree is None:
        return False
    tree = material.node_tree
    bsdf = next((node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED'), None)
    if bsdf is None:
        return False
    nodes = entry['nodes']
    root = nodes[entry['root']]
    surface = nodes.get(root['links'].get('surface'))
    if surface is None:
        return False
    graph = MaterialGraph(tree, nodes, obj, source, (root['parameters'].get('UV') or 'Texture_Projection'))
    outputs = {}
    defaults = {}
    surf_pid = str(surface.get('progid', ''))
    try:
        values = surface['parameters']
        if surf_pid == 'Softimage.material-constant.1.0':
            col_link = surface['links'].get('color')
            if col_link:
                outputs['Emission Color'] = graph.socket(col_link)
                outputs['Base Color'] = outputs['Emission Color']
                defaults['Emission Strength'] = 1.0
            else:
                cv = values.get('color') or [0.0, 0.0, 0.0]
                rgb = (float(cv[0]), float(cv[1]), float(cv[2]), 1.0) if isinstance(cv, (list, tuple)) and len(cv) >= 3 else (0.0, 0.0, 0.0, 1.0)
                defaults['Base Color'] = rgb
                defaults['Emission Color'] = rgb
                defaults['Emission Strength'] = 1.0 if max(rgb[:3]) > 1e-4 else 0.0
            defaults['Roughness'] = 1.0
            defaults['Specular IOR Level'] = 0.0
            trans = values.get('transparency') or 0
            if isinstance(trans, (list, tuple)):
                trans = sum(float(x) for x in trans[:3]) / max(1, len(trans[:3]))
            if float(trans) > 1e-4:
                ior_v = float(values.get('index_of_refraction', 1.0) or 1.0)
                if ior_v > 1.02:
                    defaults['Transmission Weight'] = min(1.0, float(trans))
                    defaults['IOR'] = ior_v
                    defaults['Roughness'] = 0.02
                else:
                    defaults['Alpha'] = max(0.0, 1.0 - float(trans))
        else:
            diffuse = surface['links'].get('diffuse')
            if diffuse:
                outputs['Base Color'] = graph.socket(diffuse)
            if not diffuse and isinstance(values.get('diffuse'), list):
                defaults['Base Color'] = (*values['diffuse'][:3], 1.0)
            refl_val = values.get('reflectivity')
            if isinstance(refl_val, (list, tuple)) and refl_val:
                refl_s = sum(float(x) for x in refl_val[:3]) / max(1, len(refl_val[:3]))
            elif isinstance(refl_val, (int, float)):
                refl_s = float(refl_val)
            else:
                refl_s = 0.0
            if refl_s > 0.01:
                defaults['Specular IOR Level'] = min(1.0, max(0.5, refl_s))
                if refl_s >= 0.65:
                    defaults['Metallic'] = min(1.0, refl_s)
            shiny = values.get('shiny')
            if isinstance(shiny, (int, float)) and shiny > 0:
                defaults['Roughness'] = max(0.02, min(0.95, 1.0 / (1.0 + math.log1p(float(shiny)) * 0.45)))
            transparency = surface['links'].get('transparency')
            if not transparency:
                amount = values.get('transparency') or 0
                if isinstance(amount, list):
                    amount = sum(amount[:3]) / max(1, len(amount[:3]))
                amount_f = float(amount)
                ior_v = float(values.get('index_of_refraction', 1.0) or 1.0)
                if amount_f > 0.01 and ior_v > 1.02:
                    defaults['Transmission Weight'] = min(1.0, amount_f)
                    defaults['IOR'] = ior_v
                    defaults['Roughness'] = min(defaults.get('Roughness', 0.05), 0.03)
                else:
                    defaults['Alpha'] = max(0.0, 1.0 - amount_f)
            if transparency:
                alpha = graph.node('ShaderNodeMath', 'Opacity from Softimage transparency')
                alpha.operation = 'SUBTRACT'
                alpha.inputs[0].default_value = 1
                alpha.use_clamp = True
                tree.links.new(graph.socket(transparency), alpha.inputs[1])
                outputs['Alpha'] = alpha.outputs[0]
        bump_key = root['links'].get('normal')
        if bump_key:
            bump = nodes[bump_key]
            bpid = str(bump.get('progid', ''))
            bp = bump.get('parameters') or {}
            if bpid == 'Redshift.bump-bumpgenerator.1.0':
                itype = int(bp.get('inputType', 0) or 0)
                if itype == 0:
                    node = graph.node('ShaderNodeBump', 'Redshift_BumpMap')
                    node.inputs['Distance'].default_value = float(bp.get('scale', 1.0) or 1.0)
                    tree.links.new(graph.socket(bump['links']['input']), node.inputs['Height'])
                    outputs['Normal'] = node.outputs[0]
                elif itype in {1, 2}:
                    node = graph.node('ShaderNodeNormalMap', 'Redshift_BumpMap')
                    node.space = 'OBJECT' if itype == 1 else 'TANGENT'
                    node.inputs['Strength'].default_value = float(bp.get('scale', 1.0) or 1.0)
                    tree.links.new(graph.socket(bump['links']['input']), node.inputs['Color'])
                    outputs['Normal'] = node.outputs[0]
                else:
                    raise UnsupportedMaterial('Unsupported Redshift Bump Map inputType: ' + str(itype))
            elif 'normalmap' in bpid.lower():
                node = graph.node('ShaderNodeNormalMap', 'Redshift_NormalMap (Deprecated)')
                node.space = 'TANGENT'
                node.inputs['Strength'].default_value = float(bp.get('scale', 1.0) or 1.0)
                in_k = bump['links'].get('tex') or bump['links'].get('input')
                if in_k:
                    tree.links.new(graph.socket(in_k), node.inputs['Color'])
                    outputs['Normal'] = node.outputs[0]
            else:
                raise UnsupportedMaterial('Bump interpretation needs a native comparison: ' + bpid)
        if not outputs and not defaults:
            return False
    except (KeyError, ValueError, TypeError, OSError, RuntimeError) as error:
        graph.remove_created()
        material['openxsi_material_conversion']=json.dumps({'status':'retained_fallback','reason':str(error)})
        print('Retained FBX material', material.name, str(error), flush=True)
        return False
    for socket, value in defaults.items():
        for link in list(bsdf.inputs[socket].links):
            tree.links.remove(link)
        bsdf.inputs[socket].default_value = value
    for socket, output in outputs.items():
        tree.links.new(output, bsdf.inputs[socket])
    material['openxsi_native_texture_binding'] = entry['root']
    return True


def restore_lights(scene, entries):
    for name, values in entries.items():
        obj = scene.objects.get(name)
        if obj is None or obj.type != 'LIGHT' or not isinstance(values.get('intensity'), (int, float)):
            continue
        light = obj.data
        intensity = float(values['intensity'])
        light.energy = intensity * (1 if light.type == 'SUN' else 1000)
        if values.get('shadow') is True or ('redshift' in name.lower() and values.get('shadow') is not False):
            if hasattr(light, 'use_shadow'):
                light.use_shadow = True
            if 'redshift' in name.lower() and hasattr(light, 'shadow_soft_size') and light.shadow_soft_size <= 1e-4:
                light.shadow_soft_size = 3.0
        color = values.get('color')
        if isinstance(color, list) and len(color) == 3:
            light.color = color
        if values.get('atten') is False and light.type in {'POINT', 'SPOT'}:
            light.use_nodes = True
            tree = light.node_tree
            emission = next((node for node in tree.nodes if node.type == 'EMISSION'), None)
            if emission is not None:
                falloff = tree.nodes.new('ShaderNodeLightFalloff')
                falloff.label = 'Softimage constant attenuation'
                falloff.inputs['Strength'].default_value = intensity * 4 * pi
                light['openxsi_constant_attenuation'] = True
                tree.links.new(falloff.outputs['Constant'], emission.inputs['Strength'])
        light['openxsi_source_intensity'] = intensity


def _match_partition_member(obj_name, members_set):
    if obj_name in members_set:
        return True
    if ':' in obj_name:
        if obj_name.replace(':', '.') in members_set:
            return True
        if obj_name.rsplit(':', 1)[-1] in members_set:
            return True
    return False


def _partition_material_name(part):
    explicit = part.get('material')
    if explicit:
        return str(explicit)
    for pname, pdata in (part.get('properties') or {}).items():
        if isinstance(pdata, dict) and str(pdata.get('type', '')).lower() == 'material':
            params = pdata.get('parameters') or {}
            return str(params.get('Name') or pname)
    return None


def snapshot_base_materials(scene):
    """Record each mesh object's true non-overridden Softimage material slots for pass switching."""
    for obj in scene.objects:
        if obj.type != 'MESH' or obj.get('openxsi_pass_mat_overridden'):
            continue
        slots = [[sl.link, sl.material.name if sl.material else ''] for sl in obj.material_slots]
        obj['openxsi_base_materials'] = json.dumps(slots)


def _ensure_partition_material(scene, part, m_name):
    """Resolve a partition override material by name, or synthesize it from its captured shader graph."""
    mat = bpy.data.materials.get(m_name)
    if mat is None:
        mat = next((m for m in bpy.data.materials if re.sub(r'\.\d{3,}$', '', m.name) == m_name), None)
    if mat is not None:
        return mat
    mg = part.get('material_graph')
    if not isinstance(mg, dict) or not mg.get('root') or not mg.get('nodes'):
        return None
    mat = bpy.data.materials.new(m_name)
    mat.use_nodes = True
    mat.use_fake_user = True
    mat['openxsi_import_source_material'] = m_name
    mat['openxsi_source_shader_graph'] = json.dumps(mg, sort_keys=True)
    primary_lib = str(scene.get('openxsi_primary_material_library') or '')
    if primary_lib:
        mat['openxsi_library_name'] = primary_lib
    source = scene.get('openxsi_softimage_source')
    converted = restore_material(mat, mg, None, source)
    if not converted and mat.node_tree:
        try:
            nodes = mg.get('nodes') or {}
            root_rec = nodes.get(mg.get('root', ''), {})
            surf_key = (root_rec.get('links') or {}).get('surface')
            surf_rec = nodes.get(surf_key, {}) if surf_key else {}
            sparams = surf_rec.get('parameters') or {}
            bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf:
                diff = sparams.get('diffuse') or sparams.get('color')
                if isinstance(diff, (list, tuple)) and len(diff) >= 3:
                    bsdf.inputs['Base Color'].default_value = (float(diff[0]), float(diff[1]), float(diff[2]), 1.0)
        except Exception:
            pass
    return mat


def apply_pass_materials(scene):
    """Apply or clear Softimage Pass Partition Material overrides for the currently active pass."""
    passes = getattr(scene, 'openxsi_passes', None)
    active_name = getattr(scene, 'openxsi_pass_active', '') or ''
    if not passes or not active_name:
        return
    p = passes.get(active_name)
    if p is None:
        return
    raw = p.get('native_record')
    overrides = []
    if raw:
        try:
            rec = json.loads(raw)
        except Exception:
            rec = None
        if isinstance(rec, dict):
            for part in rec.get('partitions', ()):
                m_name = _partition_material_name(part)
                if not m_name:
                    continue
                mat = _ensure_partition_material(scene, part, m_name)
                if mat is not None:
                    overrides.append((set(part.get('members', ())), mat))
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        override_mat = None
        for mset, mat in overrides:
            if _match_partition_member(obj.name, mset):
                override_mat = mat
        if override_mat is not None:
            if not obj.get('openxsi_pass_mat_overridden') or 'openxsi_base_materials' not in obj:
                slots = [[sl.link, sl.material.name if sl.material else ''] for sl in obj.material_slots]
                obj['openxsi_base_materials'] = json.dumps(slots)
            if not obj.material_slots and obj.data is not None:
                obj.data.materials.append(None)
            for sl in obj.material_slots:
                if sl.link != 'OBJECT':
                    sl.link = 'OBJECT'
                if sl.material != override_mat:
                    sl.material = override_mat
            obj['openxsi_pass_mat_overridden'] = True
        elif obj.get('openxsi_pass_mat_overridden'):
            raw_base = obj.get('openxsi_base_materials')
            if raw_base:
                try:
                    saved = json.loads(raw_base)
                except Exception:
                    saved = []
                for idx, item in enumerate(saved):
                    if idx >= len(obj.material_slots):
                        break
                    lnk, m_nm = item[0], item[1]
                    sl = obj.material_slots[idx]
                    sl.link = lnk if lnk in {'DATA', 'OBJECT'} else 'DATA'
                    if sl.link == 'OBJECT':
                        sl.material = bpy.data.materials.get(m_nm) if m_nm else None
                    elif obj.data is not None and idx < len(obj.data.materials):
                        if m_nm and (obj.data.materials[idx] is None or obj.data.materials[idx].name != m_nm):
                            found_m = bpy.data.materials.get(m_nm)
                            if found_m is not None:
                                obj.data.materials[idx] = found_m
            obj['openxsi_pass_mat_overridden'] = False


@bpy.app.handlers.persistent
def configure_lights(scene, *args):
    for obj in scene.objects:
        if obj.type == 'LIGHT' and obj.data.get('openxsi_constant_attenuation'):
            light = obj.data
            power = 1.0 if scene.render.engine == 'CYCLES' else light['openxsi_source_intensity'] * 1000
            if light.energy != power:
                light.energy = power
    try:
        apply_pass_materials(scene)
    except Exception:
        pass


def restore_visibility(scene, records):
    def visible(name, field):
        seen = set()
        while name in records and name not in seen:
            seen.add(name)
            entry = records[name]
            if not entry[field]:
                return False
            name = entry['parent']
        return True

    for obj in scene.objects:
        rec_key = obj.name if obj.name in records else None
        if rec_key is None and ':' in obj.name:
            dot_name = obj.name.replace(':', '.')
            local_name = obj.name.rsplit(':', 1)[-1]
            if dot_name in records:
                rec_key = dot_name
            elif local_name in records:
                rec_key = local_name
        if rec_key is None:
            continue
        obj.hide_render = not visible(rec_key, 'render')
        # Per-layer hiding keeps camera/interest transforms evaluable.
        obj.hide_viewport = False
        for layer in scene.view_layers:
            if obj.name in layer.objects:
                obj.hide_set(not visible(rec_key, 'viewport'), view_layer=layer)

def _resolve_entry_objects(scene, entry):
    """Resolve Softimage entry object names, handling Model:Object prefixes created by FBX import."""
    root = entry.get('root', '')
    prefix = root.split('.', 1)[0] if '.' in root else ''
    found = []
    seen = set()
    for raw_name in entry.get('objects', ()):
        obj = None
        if prefix and prefix != raw_name:
            cand = scene.objects.get(f'{prefix}:{raw_name}')
            if cand is not None and cand.type == 'MESH':
                obj = cand
        if obj is None:
            cand = scene.objects.get(raw_name)
            if cand is not None and cand.type == 'MESH':
                obj = cand
        if obj is not None and obj.name not in seen:
            seen.add(obj.name)
            found.append(obj)
    return found


def _restore_image_clips(clips, source):
    """Restore every Softimage Scene ImageClip (including unlinked/reference clips) with exact clip names."""
    if not clips:
        return
    claimed_ids = set()
    for rec in clips:
        c_name = str(rec.get('name', '')).strip()
        raw_fp = str(rec.get('file_path', '')).strip()
        if not c_name:
            continue
        existing = bpy.data.images.get(c_name)
        if existing is not None:
            existing.use_fake_user = True
            claimed_ids.add(existing.as_pointer())
            continue
        resolved = resolve_media_path(raw_fp, source) if raw_fp else None
        img = None
        if resolved is not None:
            try:
                norm_res = str(resolved).lower()
                if resolved.suffix.lower() == '.pic':
                    import softimage_pic
                    # Adopt an unclaimed already-loaded PIC image (e.g. from pass environment) before creating a copy
                    same = next((im for im in bpy.data.images if im.as_pointer() not in claimed_ids and str(im.get('openxsi_source_pic_path', '') or im.get('openxsi_source_pic', '')).lower() == norm_res), None)
                    if same is not None:
                        same.name = c_name
                        img = same
                    else:
                        img = softimage_pic.load_pic_image(resolved, clip_name=c_name, reuse_existing=False)
                else:
                    # Adopt an unclaimed FBX-loaded image pointing to this exact file (avoids 'OFF_ON_b.psd' + 'OFF_ON_b_psd' duplicate!)
                    same = next((im for im in bpy.data.images if im.as_pointer() not in claimed_ids and im.source == 'FILE' and im.filepath and str(Path(bpy.path.abspath(im.filepath))).lower() == norm_res), None)
                    if same is not None:
                        same.name = c_name
                        img = same
                    else:
                        img = bpy.data.images.load(str(resolved), check_existing=False)
                        img.name = c_name
            except Exception as err:
                print(f'OPENXSI CLIP LOAD FAILED: {c_name} ({resolved}): {err}', flush=True)
        if img is None:
            # Preserve placeholder clip entry (e.g. noIcon_pic or unlinked reference clip) so clip list matches Softimage
            img = bpy.data.images.new(c_name, width=32, height=32, alpha=True)
            img.filepath = raw_fp
            img['openxsi_unlinked_clip'] = True
        claimed_ids.add(img.as_pointer())
        img.use_fake_user = True
        img['openxsi_clip_name'] = c_name
        if raw_fp:
            img['openxsi_source_clip_path'] = raw_fp
        try:
            import image_clip_ppg as _icp
            cp_d = _icp.get_clip_props(img)
            if rec.get('color_profile'):
                cp_d['color_profile'] = str(rec['color_profile'])
            if rec.get('exposure') is not None:
                cp_d['exposure'] = float(rec['exposure'])
            if rec.get('display_gamma') is not None:
                cp_d['display_gamma'] = float(rec['display_gamma'])
            img['openxsi_clip_props'] = json.dumps(cp_d)
        except Exception:
            pass


def restore(scene, fbx, source):
    manifest = Path(str(fbx) + '.json')
    if not manifest.is_file():
        print('No Softimage material metadata; retained FBX conversion', flush=True)
        relink_missing_images(source)
        return
    try:
        data = json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError) as error:
        print('Softimage material metadata unavailable; retained FBX materials:', error, flush=True)
        return
    report={'schema':1,'source':str(source),'translator':'architectural-v1','bindings':[]}
    source_text=bpy.data.texts.get('OpenXSI Source Materials.json') or bpy.data.texts.new('OpenXSI Source Materials.json')
    source_text.clear();source_text.write(json.dumps(data.get('materials',{}),indent=2,sort_keys=True))
    obj_entries = {}
    for entry in data['materials'].values():
        for obj in _resolve_entry_objects(scene, entry):
            obj_entries.setdefault(obj.name, []).append(entry)
    for entry in data['materials'].values():
        for obj in _resolve_entry_objects(scene, entry):
            name = obj.name
            local = obj_entries.get(name, [])
            for slot in obj.material_slots:
                material = slot.material
                if material is None:continue
                # Resolve Blender's collision suffix only within this object's
                # unique source names; never choose between same-name sources.
                src_mat_name = material.get('openxsi_import_source_material') or material.name
                exact=[e for e in local if e['name']==src_mat_name]
                matches=exact or [e for e in local if e['name']==re.sub(r'\.\d{3,}$','',src_mat_name)]
                if len(matches)>1:
                    sigs=set()
                    for me in matches:
                        mr=me['nodes'].get(me['root'],{})
                        ms=me['nodes'].get((mr.get('links') or {}).get('surface',''),{})
                        sigs.add(json.dumps({'id':ms.get('progid',''),'p':ms.get('parameters',{})},sort_keys=True))
                    if len(sigs)==1:
                        matches=[matches[0]]
                if len(matches)!=1 or matches[0]['root']!=entry['root']:continue
                # Softimage can bind different projections to a shared material
                # on individual objects. Keep that binding local to this object.
                candidate = material.copy()
                record={'object':name,'material':entry['root'],'slot':slot.slot_index}
                if restore_material(candidate, entry, obj, source):
                    candidate.name = src_mat_name + ' [' + obj.name + ']'
                    candidate['openxsi_import_source_material'] = src_mat_name
                    if entry.get('library'):
                        candidate['openxsi_library_name'] = str(entry['library'])
                    slot.link = 'OBJECT'
                    slot.material = candidate
                    record.update(json.loads(candidate.get('openxsi_material_conversion','{"status":"legacy_texture_binding"}')))
                    print('Restored material bindings:', candidate.name, flush=True)
                else:
                    record.update(json.loads(candidate.get('openxsi_material_conversion','{"status":"retained_fallback","reason":"Legacy texture binding unavailable"}')))
                    bpy.data.materials.remove(candidate)
                report['bindings'].append(record)
    bound={r['material'] for r in report['bindings']}
    for key,entry in data['materials'].items():
        if entry['root'] not in bound:
            mesh_binding=bool(_resolve_entry_objects(scene, entry))
            report['bindings'].append({'material':entry['root'],'status':'unbound' if mesh_binding else 'skipped_nonmesh','reason':'No unambiguous imported mesh material binding found' if mesh_binding else 'Material belongs to non-mesh scene controls'})
    primary_lib = str(data.get('primary_library') or '')
    mat_lib_map = data.get('material_libraries') or {}
    if primary_lib:
        scene['openxsi_primary_material_library'] = primary_lib
    # Clean up FBX '.001' suffix when the unsuffixed Softimage material name is vacant (e.g. 'Material.001' -> 'Material')
    for m in list(bpy.data.materials):
        base_nm = re.sub(r'\.\d{3,}$', '', m.name)
        if base_nm != m.name and base_nm in mat_lib_map and bpy.data.materials.get(base_nm) is None:
            m.name = base_nm
    for m in bpy.data.materials:
        if not m.get('openxsi_library_name'):
            src_nm = str(m.get('openxsi_import_source_material') or re.sub(r'\.\d{3,}$', '', m.name))
            lib_nm = mat_lib_map.get(src_nm) or mat_lib_map.get(m.name) or primary_lib
            if lib_nm:
                m['openxsi_library_name'] = str(lib_nm)
    # Restore unassigned library_materials AND convert any remaining unconverted FBX stubs (e.g. 'Material')
    converted_sources = {
        str(m.get('openxsi_import_source_material') or '')
        for m in bpy.data.materials
        if m.get('openxsi_redshift_conversion') or m.get('openxsi_native_texture_binding')
    }
    extra_entries = list(data.get('library_materials', ()))
    seen_extra = {str(e.get('name', '')).strip() for e in extra_entries}
    for entry in data.get('materials', {}).values():
        en = str(entry.get('name', '')).strip()
        if en and en not in seen_extra and en not in converted_sources:
            ex = bpy.data.materials.get(en)
            if ex is None or (not ex.get('openxsi_redshift_conversion') and not ex.get('openxsi_native_texture_binding')):
                seen_extra.add(en)
                extra_entries.append(entry)
    for entry in extra_entries:
        m_name = str(entry.get('name', '')).strip()
        if not m_name or m_name in converted_sources:
            continue
        existing = bpy.data.materials.get(m_name)
        if existing is not None:
            if existing.get('openxsi_redshift_conversion') or existing.get('openxsi_native_texture_binding'):
                continue
            mat = existing
            mat.use_nodes = True
            mat.use_fake_user = True
        else:
            mat = bpy.data.materials.new(m_name)
            mat.use_nodes = True
            mat.use_fake_user = True
        mat['openxsi_library_name'] = str(entry.get('library', primary_lib or 'DefaultLib'))
        mat['openxsi_import_source_material'] = m_name
        mat['openxsi_source_shader_graph'] = json.dumps(entry, sort_keys=True)
        converted = restore_material(mat, entry, None, source)
        if not converted:
            try:
                nodes = entry.get('nodes') or {}
                root_rec = nodes.get(entry.get('root', ''), {})
                surf_key = (root_rec.get('links') or {}).get('surface')
                surf_rec = nodes.get(surf_key, {}) if surf_key else {}
                sparams = surf_rec.get('parameters') or {}
                bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                if bsdf:
                    diff = sparams.get('diffuse') or sparams.get('color')
                    if isinstance(diff, (list, tuple)) and len(diff) >= 3:
                        bsdf.inputs['Base Color'].default_value = (float(diff[0]), float(diff[1]), float(diff[2]), 1.0)
                    if 'Redshift' in str(surf_rec.get('progid', '')):
                        mat['openxsi_redshift_conversion'] = 'library-v1'
                        bsdf.label = str(sparams.get('Name') or 'Redshift_Material')
            except Exception:
                pass
        print('Restored unassigned library material:', m_name, 'converted=', converted, flush=True)
    # Restore all Softimage Scene Image Clips (including reference / unlinked clips)
    _restore_image_clips(data.get('image_clips', ()), source)
    text=bpy.data.texts.get('OpenXSI Material Conversion.json') or bpy.data.texts.new('OpenXSI Material Conversion.json')
    text.clear();text.write(json.dumps(report,indent=2,sort_keys=True))
    scene['openxsi_material_conversion_report']=text.name
    Path(str(fbx)+'.materials.json').write_text(json.dumps(report,indent=2,sort_keys=True),encoding='utf-8')
    restore_lights(scene, data.get('lights', {}))
    configure_lights(scene)
    restore_visibility(scene, data.get('visibility', {}))
    __import__('support_display').restore(scene, data.get('supports', []))
    relink_missing_images(source)


