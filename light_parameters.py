"""Retained native-derived light pages with explicit renderer limitations.

Overlay over base/light_parameters.py: allows Spot Cone Angle up to 180 deg
(matching Blender SpotLight.spot_size on imported RedshiftPhysicalLight rigs)
so editing light parameters never fails with 'Cone Angle is outside its range'.
"""
import bpy, json, math
from pathlib import Path
from bpy.app.handlers import persistent

REF = Path(__file__).with_name('base') / 'reference'
NATIVE = json.loads((REF / 'native-camera-light-440.json').read_text())
PRESETS = {c['preset']: c for c in NATIVE['cases'] if c['preset'].startswith('Light') and not c.get('error')}
RIGS = {c['preset']: c for c in json.loads((REF / 'native-light-rigs-441.json').read_text())['cases']}
TABS = ['General', 'Shadow Map', 'Area', 'Photon']
SHADER_TABS = ['Shader General', 'Shader Attenuation', 'Shader Photon']
LAYOUT = [
    ('General', '', [('Type', 'Light Type'), ('LightCone', 'Cone Angle'), ('LightExponent', 'Exponent')]),
    ('General', 'Light Contribution', [('AmbientContribution', 'Ambient'), ('DiffuseContribution', 'Diffuse'), ('SpecularContribution', 'Specular')]),
    ('General', 'Ambient', [('AmbientColorRed', 'R'), ('AmbientColorGreen', 'G'), ('AmbientColorBlue', 'B')]),
    ('General', 'Clipping Planes', [('Near', 'Near Plane'), ('Far', 'Far Plane')]),
    ('General', '', [('SelectiveInclusive', 'Selective Light'), ('autokey', 'AutoKey')]),
    ('Shadow Map', 'Shadow Map', [('ShadowMap', 'Enable'), ('ShadowMapRes', 'Resolution'), ('ShadowMapSoft', 'Softness'), ('ShadowMapBias', 'Render Bias'), ('ShadowMapSamp', 'Render Samples'), ('ViewportShadowMapBias', 'Viewport Bias'), ('ViewportShadowMapSamp', 'Viewport Samples')]),
    ('Shadow Map', 'Volumic Shadow Maps', [('ShadowMapDetail', 'Enable'), ('ShadowMapDetailSamples', 'Samples'), ('ShadowMapDetailAccuracy', 'Accuracy'), ('ShadowMapDetailType', 'Type')]),
    ('Area', '', [('LightArea', 'Area Light'), ('LightAreaVisible', 'Visible in Render'), ('LightAreaGeom', 'Geometry')]),
    ('Area', 'Samples', [('LightAreaSampU', 'U'), ('LightAreaSampV', 'V')]),
    ('Area', 'Low Samples', [('LightAreaLowSampLevel', 'Level'), ('LightAreaLowSampU', 'U'), ('LightAreaLowSampV', 'V')]),
    ('Area', 'Scaling', [('LightAreaXformS' + a, a) for a in 'XYZ']),
    ('Area', 'Rotation', [('LightAreaXformR' + a, a) for a in 'XYZ']),
    ('Photon', '', [('Caustics', 'Caustics'), ('GlobalIllum', 'Global Illumination')]),
    ('Photon', 'Energy', [('LightEnergyR', 'R'), ('LightEnergyG', 'G'), ('LightEnergyB', 'B'), ('LightEnergyIntens', 'Intensity')]),
    ('Photon', 'Number of Emitted Photons', [('CausticPhotonNum', 'Caustics'), ('GlobalPhotonsNum', 'Global Illumination')]),
    ('Shader General', 'Colors', [('colorR', 'R'), ('colorG', 'G'), ('colorB', 'B'), ('intensity', 'Intensity')]),
    ('Shader General', 'Spread', [('spread', 'Spread')]),
    ('Shader General', 'Shadows', [('shadow', 'On/Off'), ('factor', 'Factor')]),
    ('Shader General', 'Raytraced Soft Shadows', [('rayshadow_softness', 'Softness'), ('rayshadow_samples', 'Samples')]),
    ('Shader General', 'Modes', [('flat', 'Flat')]),
    ('Shader Attenuation', 'Distance Attenuation', [('atten', 'Enable'), ('mode', 'Mode'), ('start', 'Start'), ('stop', 'End')]),
    ('Shader Attenuation', 'Shape Attenuation', [('shape_enable', 'Enable'), ('shape_roundness', 'Roundness'), ('shape_w', 'Shape X'), ('shape_h', 'Shape Y'), ('shape_wedge', 'Edge Falloff X'), ('shape_hedge', 'Edge Falloff Y')]),
    ('Shader Photon', '', [('use_color', 'Use Color'), ('energy_factor', 'Energy Factor')]),
]
SUPPORTED = {
    'Type', 'LightCone', 'DiffuseContribution', 'SpecularContribution',
    'LightArea', 'LightAreaGeom', 'LightAreaXformSX', 'LightAreaXformSY',
    'intensity', 'colorR', 'colorG', 'colorB', 'shadow', 'rayshadow_softness',
}
UPDATING = False


def defaults(preset):
    p = {v['name']: v['value'] for v in PRESETS[preset]['parameters']}
    p.update(RIGS[preset]['primitive'])
    p['SelectiveInclusive'] = bool(p['SelectiveInclusive'])
    p.update(
        colorR=1., colorG=1., colorB=1., intensity=.75, shadow=False, factor=.75,
        spread=5., rayshadow_softness=0., rayshadow_samples=0, flat=preset == 'LightFlat',
        atten=False, mode=1, start=1., stop=100., shape_enable=False, shape_roundness=0.,
        shape_w=.4, shape_h=.4, shape_wedge=.1, shape_hedge=.1, use_color=False, energy_factor=.75,
    )
    return p


def install(pp):
    pp.OPERATOR_KINDS.add('Light')
    native = {v['name']: v for v in PRESETS['LightPoint']['parameters']}
    specs = []
    d = defaults('LightPoint')
    for tab, group, fields in LAYOUT:
        for key, label in fields:
            if key in native:
                spec = dict(native[key])
            else:
                value = d[key]
                spec = dict(
                    name=key, value=value, min=0, max=1000000.,
                    suggested_min=0, suggested_max=1 if key.startswith('color') or key in {'factor', 'energy_factor'} else 10,
                    animatable=key != 'mode',
                )
            if key == 'LightCone':
                spec['min'] = min(float(spec.get('min', 0.0)), 0.0)
                spec['max'] = max(float(spec.get('max', 180.0)), 180.0)
                spec['suggested_max'] = max(float(spec.get('suggested_max', 180.0)), 180.0)
            if key == 'SelectiveInclusive':
                spec['value'] = True
            spec.update(group='Light', tab=tab, subgroup=group, label=label)
            choices = {
                'Type': [(0, 'Point'), (1, 'Infinite'), (2, 'Spot')],
                'LightAreaGeom': list(enumerate(['Rectangle', 'Disc', 'Sphere', 'Cylinder', 'Object', 'User'], 1)),
                'SelectiveInclusive': [(True, 'Inclusive'), (False, 'Exclusive')],
                'mode': [(0, 'Linear'), (1, 'Quadratic')],
            }.get(key)
            if choices:
                spec.update(choices=choices, min=min(x for x, l in choices), max=max(x for x, l in choices))
            specs.append(spec)
    pp.SCHEMAS['Light'] = specs


def node(obj):
    tree = obj.data.node_tree
    return next((n for n in tree.nodes if n.type == 'EMISSION'), None) if tree else None


def editable(obj):
    if not obj or obj.type != 'LIGHT' or obj.library or obj.data.library or obj.override_library or obj.data.override_library:
        return False
    if obj.data.type not in {'POINT', 'SUN', 'SPOT', 'AREA'}:
        return False
    if obj.get('openxsi_primitive_kind') != 'Light' and (
        bool(obj.data.diffuse_factor) != obj.visible_diffuse
        or bool(obj.data.specular_factor) != obj.visible_glossy
        or obj.data.use_shadow != obj.visible_shadow
    ):
        return False
    import sphere_window
    for owner in [obj.data, obj.data.node_tree]:
        if owner and (sphere_window.curves(owner) or owner.animation_data and owner.animation_data.drivers):
            return False
    ad = obj.animation_data
    protected = {'visible_diffuse', 'visible_glossy', 'visible_shadow'}
    if any(f.data_path in protected for f in sphere_window.curves(obj) + list(ad.drivers if ad else [])):
        return False
    n = node(obj)
    if obj.data.node_tree:
        tree = obj.data.node_tree
        output = next((v for v in tree.nodes if v.type == 'OUTPUT_LIGHT'), None)
        if not n or not output or n.mute or output.mute or any(inp.is_linked for inp in n.inputs) or len(tree.nodes) != 2 or len(tree.links) != 1:
            return False
        link = tree.links[0]
        if link.from_node != n or link.to_node != output or link.to_socket.name != 'Surface':
            return False
    return True


def values(obj):
    return dict(obj['openxsi_primitive'])


def enabled(obj, key):
    if not editable(obj) or key not in SUPPORTED:
        return False
    p = values(obj)
    if key == 'LightCone':
        return p['Type'] == 2
    if key == 'LightArea':
        return p['Type'] != 1
    if key in {'LightAreaGeom', 'LightAreaXformSX', 'LightAreaXformSY'}:
        return p['LightArea'] and (key == 'LightAreaGeom' or p['LightAreaGeom'] in {1, 2})
    if key == 'rayshadow_softness':
        return p['shadow'] and not p['LightArea']
    return True


def rebuild(obj, p):
    if not editable(obj):
        raise ValueError('Linked, animated or custom-node lights are preserved')
    p = dict(p)
    if 'LightCone' in p:
        try:
            p['LightCone'] = max(0.001, min(180.0, float(p['LightCone'])))
        except (TypeError, ValueError):
            pass
    __import__('primitive_parameters').validate('Light', p)
    if p['Type'] == 1 and p['rayshadow_softness'] > 180:
        raise ValueError('Sun angular softness is limited to 180 degrees')
    if p['Type'] not in {0, 1, 2}:
        raise ValueError('Choose Point, Infinite or Spot')
    if p['LightArea'] and p['Type'] == 1:
        raise ValueError('Infinite area lights are not supported')
    if p['LightArea'] and p['LightAreaGeom'] == 6 and not p['flat']:
        raise ValueError('Native User emitters are unavailable outside the explicit Flat approximation')
    if p['LightArea'] and p['LightAreaGeom'] not in {1, 2, 6}:
        raise ValueError('Sphere, cylinder and object emitters are not implemented')
    if any(not math.isfinite(float(v)) or abs(v) > 1e12 for v in p.values() if isinstance(v, (int, float))):
        raise ValueError('Light value exceeds finite host limits')
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    d = obj.data
    d.type = 'AREA' if p['LightArea'] else {0: 'POINT', 1: 'SUN', 2: 'SPOT'}[p['Type']]
    d = obj.data
    d.diffuse_factor = p.get('_diffuse_factor', 1.) * float(p['DiffuseContribution'])
    d.specular_factor = p.get('_specular_factor', 1.) * float(p['SpecularContribution'])
    d.use_shadow = p['shadow']
    d.color = tuple(p['color' + a] for a in 'RGB')
    obj.visible_diffuse = bool(p['DiffuseContribution'])
    obj.visible_glossy = bool(p['SpecularContribution'])
    obj.visible_shadow = bool(p['shadow'])
    d.energy = p['intensity'] * p.get('_energy_scale', 1. if p['Type'] == 1 else 1000.)
    if d.type == 'SPOT':
        d.spot_size = math.radians(max(.001, min(180.0, p['LightCone'])))
    if d.type == 'AREA':
        d.shape = 'ELLIPSE' if p['LightAreaGeom'] == 2 else 'RECTANGLE'
        d.size = max(.001, p['LightAreaXformSX'])
        d.size_y = max(.001, p['LightAreaXformSY'])
        d.spread = math.radians(max(.001, min(180.0, p['LightCone']))) if p['Type'] == 2 else math.pi
    elif d.type == 'SUN':
        d.angle = math.radians(p['rayshadow_softness'])
    else:
        d.shadow_soft_size = p['rayshadow_softness']
    had_tree = bool(d.node_tree)
    d.use_nodes = True
    n = node(obj)
    if not had_tree:
        n.name = 'soft_light'
        n.label = 'soft_light'
    n.inputs['Color'].default_value = (1, 1, 1, 1)
    n.inputs['Strength'].default_value = 1.
    obj['openxsi_primitive'] = p
    obj['openxsi_primitive_applied'] = json.dumps(p, sort_keys=True)
    obj.update_tag()


def apply(obj, key, value):
    if not enabled(obj, key):
        raise ValueError('This native renderer control is not available here')
    p = values(obj)
    p[key] = value
    if key == 'Type':
        p['_energy_scale'] = 1. if value == 1 else 1000.
    if key == 'LightArea' and value and p['LightAreaGeom'] not in {1, 2}:
        p['LightAreaGeom'] = 1
    rebuild(obj, p)


def adopt(obj, preset=None):
    if obj.get('openxsi_primitive_kind') == 'Light':
        # Heal previously adopted Redshift lights whose LightCone exceeded old native max
        p0 = dict(obj['openxsi_primitive'])
        if 'LightCone' in p0 and float(p0['LightCone']) > 180.0:
            p0['LightCone'] = 180.0
            obj['openxsi_primitive'] = p0
        return obj
    if not editable(obj):
        raise ValueError('Choose an editable light with a simple emission shader')
    p = defaults(preset or {'POINT': 'LightPoint', 'SUN': 'LightInfinite', 'SPOT': 'LightSpot', 'AREA': 'LightFlat'}[obj.data.type])
    d = obj.data
    if not preset:
        p.update(
            Type={'POINT': 0, 'SUN': 1, 'SPOT': 2, 'AREA': 0}[d.type],
            LightArea=d.type == 'AREA',
            LightAreaGeom=2 if d.type == 'AREA' and d.shape in {'DISK', 'ELLIPSE'} else 1,
            DiffuseContribution=bool(d.diffuse_factor) and obj.visible_diffuse,
            SpecularContribution=bool(d.specular_factor) and obj.visible_glossy,
            shadow=d.use_shadow and obj.visible_shadow,
        )
        p['_diffuse_factor'] = d.diffuse_factor
        p['_specular_factor'] = d.specular_factor
        p['_energy_scale'] = 1. if d.type == 'SUN' else 1000.
        n = node(obj)
        use_nodes = bpy.context.scene.render.engine == 'CYCLES' and d.use_nodes and n
        strength = n.inputs['Strength'].default_value if use_nodes else 1.
        color = n.inputs['Color'].default_value if use_nodes else (1, 1, 1, 1)
        p['intensity'] = d.energy * strength / p['_energy_scale']
        for a, c in zip('RGB', range(3)):
            p['color' + a] = d.color[c] * color[c]
        if d.type == 'SPOT':
            p['LightCone'] = max(0.001, min(180.0, math.degrees(d.spot_size)))
        if d.type == 'AREA':
            p['LightAreaXformSX'] = d.size
            p['LightAreaXformSY'] = d.size_y if d.shape in {'RECTANGLE', 'ELLIPSE'} else d.size
        else:
            p['rayshadow_softness'] = math.degrees(d.angle) if d.type == 'SUN' else d.shadow_soft_size
    obj['openxsi_primitive_kind'] = 'Light'
    obj['openxsi_primitive'] = p
    obj['openxsi_light_preset'] = preset or 'Existing Light'
    return obj


def create(c, preset):
    p = defaults(preset)
    data = bpy.data.lights.new('light', 'AREA' if p['LightArea'] else {0: 'POINT', 1: 'SUN', 2: 'SPOT'}[p['Type']])
    obj = bpy.data.objects.new('light', data)
    c.collection.objects.link(obj)
    adopt(obj, preset)
    rebuild(obj, values(obj))
    node(obj).name = 'soft_light'
    node(obj).label = 'soft_light'
    obj['openxsi_light_basis'] = True
    obj.rotation_euler = (math.pi / 2, 0, 0)
    if p['Type'] == 2:
        root = bpy.data.objects.new('Spot_Root', None)
        target = bpy.data.objects.new('Spot_Interest', None)
        c.collection.objects.link(root)
        c.collection.objects.link(target)
        obj.parent = root
        target.parent = root
        position = RIGS[preset]['objects'][0]['position']
        root.location = (position[0], -position[2], position[1])
        target.location = -root.location
        con = obj.constraints.new('TRACK_TO')
        con.target = target
        con.track_axis = 'TRACK_NEGATIVE_Z'
        con.up_axis = 'UP_Y'
    for old in c.selected_objects:
        old.select_set(False)
    obj.select_set(True)
    c.view_layer.objects.active = obj
    c.view_layer.update()
    return obj


def rows(op):
    result = [('toolbar', '', 0, 24), ('tabs', '', 29, 18), ('name', '', 53, 19)]
    y = 83
    group = None
    tab = op.tab
    p = values(__import__('primitive_canvas').object_for(op))
    for spec in __import__('primitive_parameters').SCHEMAS['Light']:
        if spec['tab'] != tab:
            continue
        if spec['subgroup'] == 'Ambient' and not p['AmbientContribution']:
            continue
        if spec['subgroup'] != group:
            group = spec['subgroup']
            if group:
                result.append(('group', group, y, 16))
                y += 22
        if spec['name'] == 'colorR':
            result.append(('swatch', 'color', y, 18))
            y += 22
        result.append(('enum' if spec.get('choices') else 'bool' if isinstance(spec['value'], bool) else 'number', spec['name'], y, 18))
        y += 22
        if spec['name'] == 'LightAreaGeom':
            result.append(('info', 'Object: native emitter references unavailable.', y, 16))
            y += 19
    result.append(('light_buttons', 'primitive' if tab.startswith('Shader ') else 'shader', y, 20))
    y += 26
    scale = p.get('_energy_scale', 1. if p['Type'] == 1 else 1000.)
    units = ' W/m2' if p['Type'] == 1 else ' W'
    notes = ['Gray controls require unavailable native rendering.', 'Power scale: ' + format(scale, '.7g') + units + ' per intensity unit.']
    if p['flat']:
        notes += ['Native flat / User emission is approximated.']
    for text in notes:
        result.append(('info', text, y, 16))
        y += 17
    return result


@persistent
def animate(scene, depsgraph=None):
    global UPDATING
    if UPDATING:
        return
    UPDATING = True
    try:
        for obj in scene.objects:
            if obj.get('openxsi_primitive_kind') == 'Light' and obj.animation_data and editable(obj):
                try:
                    rebuild(obj, dict((obj.evaluated_get(depsgraph) if depsgraph else obj)['openxsi_primitive']))
                except ValueError:
                    pass
    finally:
        UPDATING = False


class OPENXSI_OT_light_parameters(bpy.types.Operator):
    bl_idname = 'openxsi.light_parameters'
    bl_label = 'Light'
    bl_options = {'REGISTER', 'UNDO'}
    preset: bpy.props.EnumProperty(items=[(k, k.replace('Light', '').replace('_', ' ') or k, 'Native-derived retained light') for k in PRESETS])

    @classmethod
    def poll(cls, c):
        return c.mode == 'OBJECT'

    def execute(self, c):
        self.created_name = create(c, self.preset).name
        return {'FINISHED'}

    def invoke(self, c, event):
        self.execute(c)
        window = c.window
        area = c.area
        name = self.created_name

        def show():
            obj = window.scene.objects.get(name)
            if obj and area in list(window.screen.areas):
                with bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
                    __import__('primitive_canvas').open_editor(bpy.context, obj)
            return None

        bpy.app.timers.register(show, first_interval=.01)
        return {'FINISHED'}


def register():
    bpy.utils.register_class(OPENXSI_OT_light_parameters)
    if animate not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(animate)


def unregister():
    if animate in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(animate)
    bpy.utils.unregister_class(OPENXSI_OT_light_parameters)
