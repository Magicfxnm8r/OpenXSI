"""Restore bounded image, opacity and height-bump data recorded by Softimage."""
import json
from math import pi
from pathlib import Path

import bpy


class UnsupportedMaterial(ValueError):
    pass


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
            path = Path(clip.get('SourceFileName', ''))
            if not path.is_file():
                path = self.source.parent.parent / 'Pictures' / path.name
            if not path.is_file():
                raise UnsupportedMaterial('Image is unavailable: ' + str(path))
            uv_name = values.get('tspace_id') or self.default_uv
            if uv_name not in self.obj.data.uv_layers:
                raise UnsupportedMaterial('UV map is unavailable: ' + str(uv_name))
            if any(values.get(key) for key in ('alt_x', 'alt_y', 'alpha', 'alpha_output')):
                raise UnsupportedMaterial('Image alternate/alpha mode needs a native comparison')
            image = self.node('ShaderNodeTexImage', key)
            image.image = bpy.data.images.load(str(path), check_existing=True)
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
        else:
            raise UnsupportedMaterial('Unsupported texture node: ' + kind)
        self.cache[key] = result
        return result

    def remove_created(self):
        for node in reversed(self.created):
            self.tree.nodes.remove(node)


def restore_material(material, entry, obj, source):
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
    graph = MaterialGraph(tree, nodes, obj, source, root['parameters'].get('UV', 'Texture_Projection'))
    outputs = {}
    defaults = {}
    try:
        diffuse = surface['links'].get('diffuse')
        if diffuse:
            outputs['Base Color'] = graph.socket(diffuse)
        values = surface['parameters']
        if not diffuse and isinstance(values.get('diffuse'), list):
            defaults['Base Color'] = (*values['diffuse'], 1)
        transparency = surface['links'].get('transparency')
        if not transparency:
            amount = values.get('transparency') or 0
            if isinstance(amount, list):
                amount = sum(amount) / len(amount)
            defaults['Alpha'] = 1 - float(amount)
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
            if bump['progid'] != 'Redshift.bump-bumpgenerator.1.0' or bump['parameters'].get('inputType') != 0:
                raise UnsupportedMaterial('Bump interpretation needs a native comparison')
            node = graph.node('ShaderNodeBump', 'Softimage scalar height bump')
            node.inputs['Distance'].default_value = float(bump['parameters']['scale'])
            tree.links.new(graph.socket(bump['links']['input']), node.inputs['Height'])
            outputs['Normal'] = node.outputs[0]
        if not outputs and not defaults:
            return False
    except (KeyError, ValueError, TypeError, OSError, RuntimeError) as error:
        graph.remove_created()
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


@bpy.app.handlers.persistent
def configure_lights(scene, *args):
    for obj in scene.objects:
        if obj.type == 'LIGHT' and obj.data.get('openxsi_constant_attenuation'):
            light = obj.data
            power = 1.0 if scene.render.engine == 'CYCLES' else light['openxsi_source_intensity'] * 1000
            if light.energy != power:
                light.energy = power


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
        if obj.name not in records:
            continue
        obj.hide_render = not visible(obj.name, 'render')
        # Per-layer hiding keeps camera/interest transforms evaluable.
        obj.hide_viewport = False
        for layer in scene.view_layers:
            if obj.name in layer.objects:
                obj.hide_set(not visible(obj.name, 'viewport'), view_layer=layer)

def restore(scene, fbx, source):
    manifest = Path(str(fbx) + '.json')
    if not manifest.is_file():
        print('No Softimage material metadata; retained FBX conversion', flush=True)
        return
    data = json.loads(manifest.read_text(encoding='utf-8'))
    for entry in data['materials'].values():
        for name in entry['objects']:
            obj = scene.objects.get(name)
            if obj is None or obj.type != 'MESH':
                continue
            for slot in obj.material_slots:
                material = slot.material
                if material is None or material.name != entry['name']:
                    continue
                # Softimage can bind different projections to a shared material
                # on individual objects. Keep that binding local to this object.
                candidate = material.copy()
                if restore_material(candidate, entry, obj, source):
                    candidate.name = material.name + ' [' + obj.name + ']'
                    slot.link = 'OBJECT'
                    slot.material = candidate
                    print('Restored material bindings:', candidate.name, flush=True)
                else:
                    bpy.data.materials.remove(candidate)
    restore_lights(scene, data.get('lights', {}))
    configure_lights(scene)
    restore_visibility(scene, data.get('visibility', {}))
    __import__('support_display').restore(scene, data.get('supports', []))

