"""Translate supported Softimage compound XML into an editable node group."""
import math
import os
from pathlib import Path
from xml.etree import ElementTree

import bpy

MATH_NODES = {
    'ExponentNode': ('POWER', ('base', 'power')),
    'SquareRootNode': ('SQRT', ('value',)),
    'AbsoluteValueNode': ('ABSOLUTE', ('value',)),
    'AddNode': ('ADD', ('value1', 'value2')),
    'SubtractNode': ('SUBTRACT', ('first', 'second')),
    'MultiplyByScalarNode': ('MULTIPLY', ('value', 'factor')),
    'MinimumNode': ('MINIMUM', ('value1', 'value2')),
    'MaximumNode': ('MAXIMUM', ('value1', 'value2')),
    'MultiplyNode': ('MULTIPLY', ('value1', 'value2')),
    'DivideByScalarNode': ('DIVIDE', ('value', 'divideby')),
}
SOCKET_TYPES = {'VALUE': 'NodeSocketFloat', 'INT': 'NodeSocketInt', 'BOOLEAN': 'NodeSocketBool',
                'GEOMETRY': 'NodeSocketGeometry', 'STRING': 'NodeSocketString', 'VECTOR': 'NodeSocketVector', 'RGBA': 'NodeSocketColor', 'ROTATION': 'NodeSocketRotation', 'MATRIX': 'NodeSocketMatrix'}
SELF_ATTRIBUTES = {
    'Age': 'FLOAT', 'AgeLimit': 'FLOAT', 'Mass': 'FLOAT', 'Size': 'FLOAT',
    'NbSubSamples': 'INT', 'State_transition_Time': 'FLOAT', 'Init_Size': 'FLOAT',
    'Spawned': 'BOOLEAN', 'ID': 'INT', 'EdgeIndex': 'INT', 'EdgeIsOnEdgeLoop': 'BOOLEAN', 'VertexIsOnEdgeLoop': 'BOOLEAN',
    'NodeIndex': 'INT', 'VertexIndex': 'INT', 'CCWPolygonIsOnEdgeLoop': 'BOOLEAN', 'CWPolygonIsOnEdgeLoop': 'BOOLEAN',
    'SimulatedFrameFraction': 'FLOAT', 'State_ID': 'INT', 'Shape': 'INT',
    'Orientation': 'QUATERNION', 'Color': 'FLOAT_COLOR', 'Init_Color': 'FLOAT_COLOR', 'ShapeInstanceTime': 'FLOAT',
    'Init_Force': 'FLOAT_VECTOR', 'Init_PointVelocity': 'FLOAT_VECTOR',
    'Force': 'FLOAT_VECTOR', 'PointVelocity': 'FLOAT_VECTOR', 'Scale': 'FLOAT_VECTOR',
}
CONSTANT_TYPES = {'IntegerNode': '2', 'BooleanNode': '1', 'ScalarNode': '4'}
SOFTIMAGE_LIBRARY = (Path(os.environ.get('ProgramFiles', r'C:\Program Files'))
                     / 'Autodesk' / 'Softimage 2015 SP2' / 'Data' / 'Compounds')


class CompoundXmlBuilder(ElementTree.TreeBuilder):
    def doctype(self, name, public_id, system_id):
        raise ValueError('Compound files must use plain XML without entity declarations')


def find_dependency(path, name, version):
    filenames = (f'{name}.{version}.xsicompound', f'{name}.xsicompound')
    for filename in filenames:
        candidate = path.with_name(filename)
        if candidate.is_file():
            return candidate
    for filename in filenames:
        matches = sorted(SOFTIMAGE_LIBRARY.rglob(filename))
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise ValueError(f'Ambiguous compound dependency: {name} {version}')
    raise ValueError(f'Missing compound dependency: {name} {version}')


def frame_step(group):
    node = group.nodes.new('ShaderNodeValue')
    node.label = 'Frame Step (Seconds)'
    scene = bpy.context.scene
    node.outputs[0].default_value = scene.render.fps_base / scene.render.fps
    driver = node.outputs[0].driver_add('default_value').driver
    driver.expression = 'fps_base / fps'
    for name in ('fps_base', 'fps'):
        variable = driver.variables.new()
        variable.name = name
        variable.type = 'SINGLE_PROP'
        target = variable.targets[0]
        target.id_type = 'SCENE'
        target.id = scene
        target.data_path = f'render.{name}'
    return node


def simulation_step(group):
    identifier = group.get('openxsi_simulation_step_socket')
    if not identifier:
        socket = group.interface.new_socket(name='Simulation Step (Seconds)', in_out='INPUT',
                                            socket_type='NodeSocketFloat')
        render = bpy.context.scene.render
        socket.default_value = render.fps_base / render.fps
        socket.min_value = 0.0
        socket.description = 'Connect the simulation zone Delta Time for subframe sampling'
        identifier = socket.identifier
        group['openxsi_simulation_step_socket'] = identifier
    node = group.nodes.new('NodeGroupInput')
    node.label = 'Simulation Step'
    for output in node.outputs:
        output.hide = output.identifier != identifier
    return node, node.outputs[identifier]


def time_origin(group, unit):
    key = f'openxsi_time_origin_{unit}'
    identifier = group.get(key)
    if not identifier:
        socket = group.interface.new_socket(name=f'Simulation Origin ({unit})', in_out='INPUT',
                                            socket_type='NodeSocketFloat')
        socket.description = 'Leave at zero for scene time. Set to the simulation start for local time.'
        identifier = socket.identifier
        group[key] = identifier
    node = group.nodes.new('NodeGroupInput')
    node.label = 'Simulation Origin'
    for output in node.outputs:
        output.hide = output.identifier != identifier
    return node, node.outputs[identifier]


def current_time(group, params, kind):
    unit, time_socket, port = (('Frames', 'Frame', 'frame') if kind == 'CurrentFrameNode'
                               else ('Seconds', 'Seconds', 'time'))
    time = group.nodes.new('GeometryNodeInputSceneTime')
    local = group.nodes.new('ShaderNodeMath')
    local.operation = 'SUBTRACT'
    select = group.nodes.new('GeometryNodeSwitch')
    select.input_type = 'FLOAT'
    select.label = f'Current {time_socket}'
    select.inputs['Switch'].default_value = params.get('globaltime', 'false').lower() == 'true'
    origin_node, origin = time_origin(group, unit)
    group.links.new(time.outputs[time_socket], local.inputs[0])
    group.links.new(origin, local.inputs[1])
    group.links.new(local.outputs[0], select.inputs['False'])
    group.links.new(time.outputs[time_socket], select.inputs['True'])
    time.location = (-400, 120)
    origin_node.location = (-400, -30)
    local.location = (-200, -30)
    return select, {'globaltime': select.inputs['Switch']}, {port: select.outputs[0]}


def geometry_vector_field(group, attribute):
    reference = group.nodes.new('GeometryNodeInputNamedAttribute')
    reference.data_type = 'FLOAT_VECTOR'
    reference.label = f'Self.{attribute}'
    name = reference.inputs['Name']
    name.default_value = attribute

    compare = group.nodes.new('FunctionNodeCompare')
    compare.data_type = 'STRING'
    compare.operation = 'EQUAL'
    left, right = (socket for socket in compare.inputs
                   if socket.enabled and socket.type == 'STRING')
    left.default_value = right.default_value = attribute
    native = group.nodes.new('GeometryNodeInputPosition' if attribute == 'PointPosition'
                             else 'GeometryNodeInputNormal')
    choice = group.nodes.new('GeometryNodeSwitch')
    choice.input_type = 'VECTOR'
    choice.label = reference.label
    reference.location = (-380, -160)
    compare.location = (-190, 100)
    native.location = (-190, -200)
    group.links.new(compare.outputs['Result'], choice.inputs['Switch'])
    group.links.new(reference.outputs['Attribute'], choice.inputs['False'])
    group.links.new(native.outputs[0], choice.inputs['True'])
    # The same reference drives the default-field check and the named lookup.
    return choice, {'reference': (name, left), 'inname': (name, left)}, {'value': choice.outputs[0]}


def point_context_geometry(group, purpose='point_count'):
    key = f'openxsi_{purpose}_geometry'
    identifier = group.get(key)
    if not identifier:
        name, description = {
            'point_count': ('Point Count Geometry', 'Geometry on which to evaluate Self.NbPoints'),
            'point_statistics': ('Statistics Geometry', 'Geometry supplying the points for ICE set statistics'),
        }[purpose]
        socket = group.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocketGeometry')
        socket.description = description
        identifier = socket.identifier
        group[key] = identifier
    node = group.nodes.new('NodeGroupInput')
    for output in node.outputs:
        output.hide = output.identifier != identifier
    return node.outputs[identifier]


def point_count(group):
    geometry = point_context_geometry(group)
    geometry.node.location = (-640, 100)
    total = None
    for row, component in enumerate(('MESH', 'POINTCLOUD', 'CURVE')):
        size = group.nodes.new('GeometryNodeAttributeDomainSize')
        size.component = component
        size.location = (-440, 100 - row * 135)
        group.links.new(geometry, size.inputs['Geometry'])
        count = size.outputs['Point Count']
        if total is not None:
            add = group.nodes.new('FunctionNodeIntegerMath')
            add.operation = 'ADD'
            add.location = (-250, 100 - row * 155)
            group.links.new(total, add.inputs[0])
            group.links.new(count, add.inputs[1])
            count = add.outputs[0]
        total = count
    lookup = group.nodes.new('GeometryNodeInputNamedAttribute')
    lookup.data_type = 'INT'
    lookup.location = (-440, -340)
    name = lookup.inputs['Name']
    name.default_value = 'NbPoints'
    compare = group.nodes.new('FunctionNodeCompare')
    compare.data_type = 'STRING'
    compare.operation = 'EQUAL'
    compare.location = (-235, -355)
    left, right = (socket for socket in compare.inputs if socket.enabled and socket.type == 'STRING')
    left.default_value = right.default_value = 'NbPoints'
    select = group.nodes.new('GeometryNodeSwitch')
    select.input_type = 'INT'
    select.label = 'Point Count'
    group.links.new(compare.outputs['Result'], select.inputs['Switch'])
    group.links.new(total, select.inputs['True'])
    group.links.new(lookup.outputs['Attribute'], select.inputs['False'])
    return select, {'reference': (name, left), 'inname': (name, left)}, {'value': select.outputs[0]}


def self_attribute(group, params):
    reference = params['reference']
    prefix, _, attribute = reference.partition('.')
    if prefix.casefold() != 'self' and reference.casefold() != 'this.copyindex':
        raise ValueError(f'Unsupported ICE attribute reference: {reference}')
    if attribute == 'NbPoints':
        return point_count(group)
    if attribute in {'PointPosition', 'PointNormal'}:
        return geometry_vector_field(group, attribute)
    data_type = 'INT' if reference.casefold() == 'this.copyindex' else SELF_ATTRIBUTES.get(attribute)
    if data_type is None:
        raise ValueError(f'Unsupported ICE attribute: {reference}')
    node = group.nodes.new('GeometryNodeInputNamedAttribute')
    node.data_type = data_type
    node.label = reference
    socket = node.inputs['Name']
    socket.default_value = attribute
    return node, {'reference': socket, 'inname': socket}, {
        'value': node.outputs['Attribute'], '@valid': node.outputs['Exists']}


def pass_through(group, source, params):
    port = source.find("portdef[@name='in']")
    types = {'1': ('BOOLEAN', lambda value: {'true': True, 'false': False}[value.lower()]),
             '2': ('INT', int), '4': ('FLOAT', float), '16': ('VECTOR', None), '8192': ('STRING', str),
             '16384': ('ROTATION', None), '512': ('RGBA', None), '256': ('MATRIX', None)}
    if port is None or port.get('structure') != '1' or port.get('type') not in types:
        raise ValueError('Unsupported Pass Through port type or structure')
    data_type, convert = types[port.attrib['type']]
    node = group.nodes.new('GeometryNodeSwitch')
    node.label = 'Pass Through'
    node.input_type = data_type
    node.inputs['Switch'].default_value = True
    target = node.inputs['True']
    if data_type == 'VECTOR':
        target.default_value = vector_default(params, 'in')
    elif data_type == 'ROTATION':
        target.default_value = rotation_default(params, 'in')
    elif data_type == 'RGBA':
        target.default_value = color_default(params, 'in')
    elif data_type == 'MATRIX':
        consume_identity_matrix(params, 'in')
    elif 'in' in params:
        target.default_value = convert(params['in'])
    return node, {'in': target}, {'out': node.outputs['Output']}


def vector_default(params, name):
    return tuple(float(params.get(f'{name}_{axis}', params.get(f'{name}.{name}_{axis}', 0)))
                 for axis in 'xyz')


def color_default(params, name):
    channels = ('red', 'green', 'blue', 'alpha')
    return tuple(float(params.get(f'{name}_{channel}', params.get(f'{name}.{name}_{channel}', default)))
                 for channel, default in zip(channels, (0, 0, 0, 1)))


def value_switch(group, source, params):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    types = {'1': 'BOOLEAN', '2': 'INT', '4': 'FLOAT', '16': 'VECTOR',
             '16384': 'ROTATION', '512': 'RGBA', '256': 'MATRIX', '8192': 'STRING'}
    code = ports['iftrue'].get('type')
    if (code not in types or ports['iffalse'].get('type') != code
            or ports['condition'].get('type') != '1'
            or any(port.get('structure') != '1' for port in ports.values())):
        raise ValueError('Unsupported ICE If port types')
    node = group.nodes.new('GeometryNodeSwitch')
    node.input_type = types[code]
    inputs = {'condition': node.inputs['Switch'], 'iftrue': node.inputs['True'],
              'iffalse': node.inputs['False']}
    inputs['condition'].default_value = params.get('condition', 'false').lower() == 'true'
    for name in ('iftrue', 'iffalse'):
        if code == '16':
            inputs[name].default_value = vector_default(params, name)
        elif code == '16384':
            inputs[name].default_value = rotation_default(params, name)
        elif code == '512':
            inputs[name].default_value = color_default(params, name)
        elif code == '256':
            consume_identity_matrix(params, name)
        elif name in params:
            convert = {'1': lambda value: value.lower() == 'true', '2': int, '4': float, '8192': str}[code]
            inputs[name].default_value = convert(params[name])
    return node, inputs, {'result': node.outputs['Output']}


def vector_operation(group, source, params, kind):
    scale = kind == 'MultiplyByScalarNode'
    name = 'value' if scale else 'vector'
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    factor = 'factor' if 'factor' in ports else 'scalar'
    if (ports[name].get('type') != '16'
            or any(port.get('structure') != '1' for port in ports.values())
            or (scale and ports[factor].get('type') != '4')):
        raise ValueError(f'Unsupported vector port types on {kind}')
    node = group.nodes.new('ShaderNodeVectorMath')
    node.operation = 'SCALE' if scale else 'NORMALIZE'
    socket = node.inputs[0]
    socket.default_value = vector_default(params, name)
    inputs = {name: socket}
    outputs = {'result': node.outputs['Vector']}
    if scale:
        inputs['factor'] = inputs[factor] = node.inputs['Scale']
        inputs['factor'].default_value = float(params.get(factor, 1))
    else:
        length = group.nodes.new('ShaderNodeVectorMath')
        length.operation = 'LENGTH'
        length.parent = node.parent
        vector_input = group.nodes.new('ShaderNodeVectorMath')
        vector_input.operation = 'ADD'
        vector_input.inputs[0].default_value = socket.default_value
        vector_input.inputs[1].default_value = (0, 0, 0)
        inputs[name] = vector_input.inputs[0]
        group.links.new(vector_input.outputs['Vector'], socket)
        group.links.new(vector_input.outputs['Vector'], length.inputs[0])
        valid = group.nodes.new('ShaderNodeMath')
        valid.operation = 'GREATER_THAN'
        valid.inputs[1].default_value = 0.0
        group.links.new(length.outputs['Value'], valid.inputs[0])
        ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
        x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
        vector_input.location = (x - 210, y)
        length.location = (x, y - 250)
        valid.location = (x + 190, y - 250)
        outputs['valid'] = valid.outputs[0]
    return node, inputs, outputs


def store_self_attribute(group, source, params, inferred_type=None):
    reference = params.get('reference', '')
    prefix, _, attribute = reference.partition('.')
    if reference and (prefix.casefold() != 'self' or not attribute or '.' in attribute):
        raise ValueError(f'Unsupported ICE attribute write: {reference}')
    port = source.find("portdef[@name='source']")
    types = {'4': 'FLOAT', '2': 'INT', '16': 'FLOAT_VECTOR', '512': 'FLOAT_COLOR',
             '1': 'BOOLEAN', '16384': 'QUATERNION', '32768': 'INT'}
    code = port.get('type') if port is not None else None
    if (port is None or port.get('structure') != '1'
            or (code not in types and not (code == '65535' and inferred_type in types.values()))):
        raise ValueError(f'Unsupported ICE write type: {reference or "dynamic reference"}')
    data_type = types.get(code, inferred_type)
    if attribute and SELF_ATTRIBUTES.get(attribute, data_type) != data_type:
        raise ValueError(f'Unsupported ICE write type: {reference}')
    if attribute == 'PointNormal':
        raise ValueError(f'Unsupported built-in ICE attribute write: {reference}')
    if attribute == 'PointPosition':
        if data_type != 'FLOAT_VECTOR':
            raise ValueError('ICE point positions require a vector')
        attribute = 'position'

    node = group.nodes.new('GeometryNodeStoreNamedAttribute')
    node.label = reference
    node.data_type = data_type
    node.domain = 'POINT'
    node.inputs['Name'].default_value = attribute
    value = node.inputs['Value']
    if data_type == 'FLOAT_VECTOR':
        value.default_value = vector_default(params, 'source')
    elif data_type == 'FLOAT_COLOR':
        value.default_value = color_default(params, 'source')
    elif data_type == 'QUATERNION':
        from mathutils import Quaternion, Vector
        axis = Vector(vector_default(params, 'source'))
        angle = float(params.get('source_angle', params.get('source.source_angle', 0)))
        if angle and not axis.length:
            raise ValueError('A nonzero ICE rotation requires an axis')
        if angle:
            value.default_value = Quaternion(axis, angle).to_euler()
    elif 'source' in params:
        if data_type == 'BOOLEAN':
            value.default_value = {'true': True, 'false': False}[params['source'].lower()]
        else:
            value.default_value = (int if data_type == 'INT' else float)(params['source'])
    return node, {'source': value, 'reference': node.inputs['Name'],
                  'inname': node.inputs['Name']}, {'value': node.outputs['Geometry']}


COMPARE_OPERATIONS = ('EQUAL', 'NOT_EQUAL', 'LESS_THAN', 'LESS_EQUAL',
                      'GREATER_THAN', 'GREATER_EQUAL')


def compare_values(group, source, params):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    code = ports['first'].get('type')
    if (code not in {'2', '4'} or ports['second'].get('type') != code
            or any(port.get('structure') != '1' for port in ports.values())):
        raise ValueError('Unsupported ICE Compare port types')
    operation = int(params.get('type', 0))
    if not 0 <= operation < len(COMPARE_OPERATIONS):
        raise ValueError(f'Unsupported ICE Compare operation: {operation}')
    data_type, convert = ('INT', int) if code == '2' else ('FLOAT', float)
    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = 'BOOLEAN'
    select.label = 'Compare'
    select.inputs['Index'].default_value = operation
    while len(select.index_switch_items) < len(COMPARE_OPERATIONS):
        select.index_switch_items.new()
    first, second, epsilon = [], [], []
    for index, mode in enumerate(COMPARE_OPERATIONS):
        node = group.nodes.new('FunctionNodeCompare')
        node.data_type = data_type
        node.operation = mode
        node.location = (-210, -index * 155)
        a, b = [socket for socket in node.inputs
                if socket.enabled and socket.name in {'A', 'B'}]
        a.default_value = convert(params.get('first', 0))
        b.default_value = convert(params.get('second', 0))
        first.append(a)
        second.append(b)
        tolerance = node.inputs.get('Epsilon')
        if tolerance and tolerance.enabled:
            tolerance.default_value = float(params.get('epsilon', .001))
            epsilon.append(tolerance)
        group.links.new(node.outputs['Result'], select.inputs[str(index)])
    inputs = {'first': tuple(first), 'second': tuple(second), 'type': select.inputs['Index']}
    if epsilon:
        inputs['epsilon'] = tuple(epsilon)
    return select, inputs, {'result': select.outputs[0]}


def typed_arithmetic(group, source, params, kind):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    operation, names = MATH_NODES[kind]
    code = ports[names[0]].get('type')
    if any(ports[name].get('type') != code or ports[name].get('structure') != '1' for name in names):
        raise ValueError(f'Unsupported arithmetic port types on {kind}')
    if code == '16384' and operation == 'MULTIPLY':
        node = group.nodes.new('FunctionNodeRotateRotation')
        node.rotation_space = 'LOCAL'
        inputs = dict(zip(names, node.inputs))
        for name, socket in inputs.items():
            socket.default_value = rotation_default(params, name)
        return node, inputs, {'result': node.outputs[0]}
    if code == '2':
        node = group.nodes.new('FunctionNodeIntegerMath')
        convert = int
    elif code == '16' and operation in {'ADD', 'SUBTRACT', 'MULTIPLY'}:
        node = group.nodes.new('ShaderNodeVectorMath')
        convert = lambda name: vector_default(params, name)
    else:
        raise ValueError(f'Unsupported arithmetic port types on {kind}')
    node.operation = operation
    inputs = dict(zip(names, node.inputs))
    for name, socket in inputs.items():
        socket.default_value = convert(name) if code == '16' else convert(params.get(name, 0))
    return node, inputs, {'result': node.outputs[0]}


VECTOR_MEASUREMENTS = {
    'LengthNode': ('LENGTH', ('vector',), 'Value'),
    'DotProductNode': ('DOT_PRODUCT', ('first', 'second'), 'Value'),
    'GetDistanceBetweenNode': ('DISTANCE', ('first', 'second'), 'Value'),
    'CrossProductNode': ('CROSS_PRODUCT', ('first', 'second'), 'Vector'),
}


def vector_measurement(group, source, params, kind):
    operation, names, output = VECTOR_MEASUREMENTS[kind]
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if kind == 'LengthNode' and ports == {('vector', '4', '1')}:
        node = group.nodes.new('ShaderNodeMath')
        node.operation = 'ABSOLUTE'
        node.inputs[0].default_value = float(params.get('vector', 0))
        return node, {'vector': node.inputs[0]}, {'result': node.outputs[0]}
    if ports != {(name, '16', '1') for name in names}:
        raise ValueError(f'Unsupported vector measurement ports on {kind}')
    node = group.nodes.new('ShaderNodeVectorMath')
    node.operation = operation
    inputs = dict(zip(names, node.inputs))
    for name, socket in inputs.items():
        socket.default_value = vector_default(params, name)
    return node, inputs, {'result': node.outputs[output]}


def scalar_clamp(group, source, params):
    names = ('value', 'limit1', 'limit2')
    ports = {(port.attrib['name'].casefold(), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {(name, '4', '1') for name in names}:
        raise ValueError('Unsupported ICE Clamp port types')
    node = group.nodes.new('ShaderNodeClamp')
    node.clamp_type = 'RANGE'
    inputs = dict(zip(names, (node.inputs[name] for name in ('Value', 'Min', 'Max'))))
    for name, socket in inputs.items():
        socket.default_value = float(params.get(name, 0))
    return node, inputs, {'result': node.outputs['Result']}


def apply_group_parameters(node, inputs, params):
    remaining = dict(params)
    if 'name' not in inputs:
        node.label = remaining.pop('name', '')
    for name, socket in inputs.items():
        if socket.type == 'RGBA':
            channels = ('red', 'green', 'blue', 'alpha')
            keys = [key for channel in channels
                    for key in (f'{name}_{channel}', f'{name}.{name}_{channel}')]
            if any(key in remaining for key in keys):
                socket.default_value = color_default(remaining, name)
                for key in keys:
                    remaining.pop(key, None)
        if socket.type == 'ROTATION':
            keys = [key for axis in ('x', 'y', 'z', 'angle')
                    for key in (f'{name}_{axis}', f'{name}.{name}_{axis}')]
            if any(key in remaining for key in keys):
                socket.default_value = rotation_default(remaining, name)
                for key in keys:
                    remaining.pop(key, None)
        if socket.type == 'MATRIX':
            consume_identity_matrix(remaining, name)
        if socket.type == 'VECTOR':
            keys = [key for axis in 'xyz' for key in (f'{name}_{axis}', f'{name}.{name}_{axis}')]
            if any(key in remaining for key in keys):
                socket.default_value = vector_default(remaining, name)
                for key in keys:
                    remaining.pop(key, None)
        if name not in remaining:
            continue
        value = remaining.pop(name)
        if socket.type == 'BOOLEAN':
            socket.default_value = {'true': True, 'false': False}[value.lower()]
        elif socket.type == 'STRING':
            if name == 'reference' and value.startswith('Self.'):
                value = value.removeprefix('Self.')
                if value == 'PointPosition' and socket.default_value == 'position':
                    value = 'position'
            socket.default_value = value
        elif socket.type in {'INT', 'VALUE'}:
            socket.default_value = (int if socket.type == 'INT' else float)(value)
        else:
            raise ValueError(f'Unsupported compound parameter type: {name}')
    if remaining:
        raise ValueError(f'Unsupported compound parameter: {next(iter(remaining))}')


def select_case(group, source, params):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    types = {'1': 'BOOLEAN', '2': 'INT', '4': 'FLOAT', '16': 'VECTOR', '512': 'RGBA'}
    count = len(ports) - 2
    names = [f'case{index}' for index in range(count)]
    if not 1 <= count <= 64 or set(ports) != {'condition', 'default', *names}:
        raise ValueError('Unsupported ICE Select Case port layout')
    code = ports['default'].get('type')
    if (code not in types or ports['condition'].get('type') != '2'
            or any(ports[name].get('type') != code for name in names)
            or any(port.get('structure') != '1' for port in ports.values())):
        raise ValueError('Unsupported ICE Select Case port types')
    offset = group.nodes.new('FunctionNodeIntegerMath')
    offset.operation = 'ADD'
    offset.inputs[0].default_value = int(params.get('condition', 0))
    offset.inputs[1].default_value = 1
    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = types[code]
    select.label = 'Select Case'
    while len(select.index_switch_items) < count + 2:
        select.index_switch_items.new()
    lower = group.nodes.new('FunctionNodeIntegerMath')
    lower.operation = 'MAXIMUM'
    lower.inputs[1].default_value = 0
    upper = group.nodes.new('FunctionNodeIntegerMath')
    upper.operation = 'MINIMUM'
    upper.inputs[1].default_value = count + 1
    group.links.new(offset.outputs[0], lower.inputs[0])
    group.links.new(lower.outputs[0], upper.inputs[0])
    group.links.new(upper.outputs[0], select.inputs['Index'])
    inputs = {'condition': offset.inputs[0],
              'default': (select.inputs['0'], select.inputs[str(count + 1)])}
    inputs.update((name, select.inputs[str(index)]) for index, name in enumerate(names, 1))
    for name in (*names, 'default'):
        if code == '16':
            value = vector_default(params, name)
        elif code == '512':
            value = color_default(params, name)
        else:
            convert = {'1': lambda value: value.lower() == 'true', '2': int, '4': float}[code]
            value = convert(params.get(name, '0'))
        for socket in input_sockets(inputs[name]):
            socket.default_value = value
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    offset.location = (x - 570, y)
    lower.location = (x - 380, y)
    upper.location = (x - 190, y)
    return select, inputs, {'result': select.outputs[0]}


def boolean_logic(group, source, params, kind):
    ports = source.findall('portdef')
    names = [port.attrib['name'] for port in ports]
    if (not names or len(names) != len(set(names))
            or any(port.get('type') != '1' or port.get('structure') != '1' for port in ports)):
        raise ValueError(f'Unsupported ICE Boolean ports on {kind}')
    if kind == 'NotNode':
        if names != ['value']:
            raise ValueError('Unsupported ICE Not ports')
        node = group.nodes.new('FunctionNodeBooleanMath')
        node.operation = 'NOT'
        node.inputs[0].default_value = params.get('value', 'false').lower() == 'true'
        return node, {'value': node.inputs[0]}, {'result': node.outputs[0]}

    operation = int(params.get('type', 0))
    if operation not in {0, 1}:
        raise ValueError(f'Unsupported ICE Combine Logic operation: {operation}')
    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = 'BOOLEAN'
    select.label = 'Combine Logic'
    select.inputs['Index'].default_value = operation
    inputs = {name: [] for name in names}
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    for row, mode in enumerate(('AND', 'OR')):
        previous = None
        for column, name in enumerate(names):
            node = group.nodes.new('FunctionNodeBooleanMath')
            node.operation = mode
            node.location = (x - (len(names) - column) * 185, y - row * 170)
            if previous is None:
                node.inputs[0].default_value = mode == 'AND'
            else:
                group.links.new(previous, node.inputs[0])
            node.inputs[1].default_value = params.get(name, 'true').lower() == 'true'
            inputs[name].append(node.inputs[1])
            previous = node.outputs[0]
        group.links.new(previous, select.inputs[str(row)])
    return select, {'type': select.inputs['Index'],
                    **{name: tuple(sockets) for name, sockets in inputs.items()}}, {'result': select.outputs[0]}


def vector_divide(group, source, params):
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {('value', '16', '1'), ('divideby', '4', '1')}:
        raise ValueError('Unsupported ICE vector division port types')
    node = group.nodes.new('ShaderNodeVectorMath')
    node.operation = 'DIVIDE'
    node.inputs[0].default_value = vector_default(params, 'value')
    divisor = group.nodes.new('GeometryNodeSwitch')
    divisor.input_type = 'FLOAT'
    divisor.inputs['Switch'].default_value = True
    divisor.inputs['True'].default_value = float(params.get('divideby', 1))
    group.links.new(divisor.outputs['Output'], node.inputs[1])
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    divisor.location = (float(ui.get('posx', 0)) - 205, float(ui.get('posy', 0)) - 140)
    return node, {'value': node.inputs[0], 'divideby': divisor.inputs['True']}, {'result': node.outputs['Vector']}


def negate_value(group, source, params):
    port = source.find("portdef[@name='value']")
    if port is None or port.get('structure') != '1':
        raise ValueError('Unsupported ICE Negate port structure')
    code = port.get('type')
    if code == '16':
        node = group.nodes.new('ShaderNodeVectorMath')
        node.operation = 'SCALE'
        node.inputs[0].default_value = vector_default(params, 'value')
        node.inputs['Scale'].default_value = -1
    elif code in {'2', '4'}:
        node = group.nodes.new('FunctionNodeIntegerMath' if code == '2' else 'ShaderNodeMath')
        node.operation = 'MULTIPLY'
        node.inputs[0].default_value = (int if code == '2' else float)(params.get('value', 0))
        node.inputs[1].default_value = -1
    else:
        raise ValueError('Unsupported ICE Negate port type')
    return node, {'value': node.inputs[0]}, {'result': node.outputs[0]}


def modulo_value(group, source, params):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    code = ports['value'].get('type')
    if (code not in {'2', '4'} or ports['moduloby'].get('type') != code
            or any(port.get('structure') != '1' for port in ports.values())):
        raise ValueError('Unsupported ICE Modulo port types')
    integer = code == '2'
    node = group.nodes.new('FunctionNodeIntegerMath' if integer else 'ShaderNodeMath')
    node.operation = 'MODULO'
    compare = group.nodes.new('FunctionNodeCompare')
    compare.data_type = 'INT' if integer else 'FLOAT'
    compare.operation = 'NOT_EQUAL'
    operands = [socket for socket in compare.inputs
                if socket.enabled and socket.name in {'A', 'B'}]
    operands[1].default_value = 0
    epsilon = compare.inputs.get('Epsilon')
    if epsilon and epsilon.enabled:
        epsilon.default_value = 0
    convert = int if integer else float
    node.inputs[0].default_value = convert(params.get('value', 0))
    divisor = convert(params.get('moduloby', 1))
    node.inputs[1].default_value = operands[0].default_value = divisor
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    compare.location = (float(ui.get('posx', 0)), float(ui.get('posy', 0)) - 180)
    return node, {'value': node.inputs[0], 'moduloby': (node.inputs[1], operands[0])}, {
        'result': node.outputs[0], 'valid': compare.outputs['Result']}


def interpolate_value(group, source, params):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    code = ports['first'].get('type')
    if (code not in {'4', '16'} or ports['second'].get('type') != code
            or ports['blend'].get('type') != '4' or ports['clamp'].get('type') != '1'
            or any(port.get('structure') != '1' for port in ports.values())):
        raise ValueError('Unsupported ICE Linear Interpolate port types')
    node = group.nodes.new('ShaderNodeMix')
    node.data_type = 'VECTOR' if code == '16' else 'FLOAT'
    node.clamp_factor = False
    sockets = {socket.name: socket for socket in node.inputs if socket.enabled}
    for name, key, default in (('first', 'A', 0), ('second', 'B', 1)):
        sockets[key].default_value = (vector_default(params, name) if code == '16'
                                      else float(params.get(name, default)))

    clamp = group.nodes.new('ShaderNodeClamp')
    clamp.inputs['Min'].default_value = 0
    clamp.inputs['Max'].default_value = 1
    chooser = group.nodes.new('GeometryNodeSwitch')
    chooser.input_type = 'FLOAT'
    chooser.inputs['Switch'].default_value = params.get('clamp', 'false').lower() == 'true'
    blend = float(params.get('blend', 0))
    chooser.inputs['False'].default_value = clamp.inputs['Value'].default_value = blend
    group.links.new(clamp.outputs['Result'], chooser.inputs['True'])
    group.links.new(chooser.outputs[0], sockets['Factor'])
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    clamp.location = (x - 410, y)
    chooser.location = (x - 210, y)
    return node, {'first': sockets['A'], 'second': sockets['B'],
                  'blend': (chooser.inputs['False'], clamp.inputs['Value']),
                  'clamp': chooser.inputs['Switch']}, {
                      'result': next(socket for socket in node.outputs if socket.enabled)}


def scalar_function(group, source, params, kind):
    port = source.find("portdef[@name='value']")
    if port is None or port.get('type') != '4' or port.get('structure') != '1':
        raise ValueError(f'Unsupported scalar function port on {kind}')
    operations = {0: 'ROUND', 2: 'FLOOR'} if kind == 'RoundNode' else {
        0: 'SINE', 1: 'COSINE', 2: 'TANGENT', 3: 'ARCSINE', 4: 'ARCCOSINE', 5: 'ARCTANGENT'}
    function = int(params.get('function', 0))
    if function not in operations:
        raise ValueError(f'Unsupported {kind} function: {function}')
    node = group.nodes.new('ShaderNodeMath')
    node.operation = operations[function]
    argument = node.inputs[0]
    argument.default_value = float(params.get('value', 0))
    outputs = {'result': node.outputs[0]}
    if kind == 'TrigonometryNode':
        convert = group.nodes.new('ShaderNodeMath')
        ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
        x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
        if function < 3:
            convert.operation = 'RADIANS'
            convert.location = (x - 180, y)
            convert.inputs[0].default_value = argument.default_value
            group.links.new(convert.outputs[0], argument)
            argument = convert.inputs[0]
        else:
            convert.operation = 'DEGREES'
            convert.location = (x + 180, y)
            group.links.new(node.outputs[0], convert.inputs[0])
            outputs['result'] = convert.outputs[0]
    if kind == 'RoundNode':
        integer = group.nodes.new('FunctionNodeFloatToInt')
        integer.rounding_mode = 'ROUND'
        integer.hide = True
        ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
        integer.location = (float(ui.get('posx', 0)), float(ui.get('posy', 0)) - 155)
        group.links.new(node.outputs[0], integer.inputs[0])
        outputs.update(scalar=node.outputs[0], integer=integer.outputs[0])
    return node, {'value': argument}, outputs


def multiply_rotations(group, source, params):
    ports = sorted(source.findall('portdef'), key=lambda port: int(port.attrib['instance']))
    names = tuple(port.attrib['name'] for port in ports)
    if (len(names) < 2 or names != tuple(f'value{i+1}' for i in range(len(names)))
            or any(port.get('type') != '16384' or port.get('structure') != '1' for port in ports)):
        raise ValueError('Unsupported ICE rotation multiplication operands')
    inputs = {}
    previous = None
    for name in names[1:]:
        node = group.nodes.new('FunctionNodeRotateRotation')
        node.rotation_space = 'LOCAL'
        if previous is None:
            inputs[names[0]] = node.inputs['Rotation']
        else:
            group.links.new(previous, node.inputs['Rotation'])
        inputs[name] = node.inputs['Rotate By']
        previous = node.outputs[0]
    for name, socket in inputs.items():
        socket.default_value = rotation_default(params, name)
    return node, inputs, {'result': previous}



def variadic_arithmetic(group, source, params, kind):
    ports = source.findall('portdef')
    ordered = sorted(ports, key=lambda port: int(port.attrib['instance']))
    names = tuple(port.attrib['name'] for port in ordered)
    if names != tuple(f'value{i+1}' for i in range(len(names))):
        raise ValueError(f'Unsupported operand order on {kind}')
    code = ordered[0].get('type')
    if code not in {'2', '4', '16'} or any(
            port.get('type') != code or port.get('structure') != '1' for port in ordered):
        raise ValueError(f'Unsupported variadic operands on {kind}')
    node_type = {'2': 'FunctionNodeIntegerMath', '4': 'ShaderNodeMath',
                 '16': 'ShaderNodeVectorMath'}[code]
    operation = MATH_NODES[kind][0]
    default = 0 if operation == 'ADD' else 1
    inputs = {}
    previous = None
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    for column, name in enumerate(names[1:]):
        node = group.nodes.new(node_type)
        node.operation = operation
        node.location = (x - (len(names) - 2 - column) * 180, y)
        if previous is None:
            inputs[names[0]] = node.inputs[0]
        else:
            group.links.new(previous, node.inputs[0])
        inputs[name] = node.inputs[1]
        previous = node.outputs[0]
    for name, socket in inputs.items():
        if code == '16':
            socket.default_value = tuple(float(params.get(f'{name}_{axis}',
                                               params.get(f'{name}.{name}_{axis}', default)))
                                         for axis in 'xyz')
        else:
            socket.default_value = (int if code == '2' else float)(params.get(name, default))
    return node, inputs, {'result': previous}


def integer_to_scalar(group, source, params):
    port = source.find("portdef[@name='integer']")
    if port is None or port.get('type') != '2' or port.get('structure') != '1':
        raise ValueError('Unsupported ICE Integer to Scalar port type')
    passthrough = group.nodes.new('FunctionNodeIntegerMath')
    passthrough.operation = 'ADD'
    passthrough.inputs[0].default_value = int(params.get('integer', 0))
    passthrough.inputs[1].default_value = 0
    node = group.nodes.new('ShaderNodeMath')
    node.operation = 'ADD'
    node.inputs[1].default_value = 0
    group.links.new(passthrough.outputs[0], node.inputs[0])
    return node, {'integer': passthrough.inputs[0]}, {'scalar': node.outputs[0]}


def rescale_value(group, source, params):
    names = {'value': 'Value', 'sourcestart': 'From Min', 'sourceend': 'From Max',
             'targetstart': 'To Min', 'targetend': 'To Max'}
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {(name, '4', '1') for name in names} | {('clamp', '1', '1')}:
        raise ValueError('Unsupported ICE Rescale port types')
    select = group.nodes.new('GeometryNodeSwitch')
    select.input_type = 'FLOAT'
    select.label = 'Rescale'
    select.inputs['Switch'].default_value = params.get('clamp', 'false').lower() == 'true'
    inputs = {name: [] for name in names}
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    for row, enabled in enumerate((False, True)):
        node = group.nodes.new('ShaderNodeMapRange')
        node.clamp = enabled
        node.location = (x - 210, y - row * 215)
        for name, blender_name in names.items():
            socket = node.inputs[blender_name]
            socket.default_value = float(params.get(name, int(name.endswith('end'))))
            inputs[name].append(socket)
        group.links.new(node.outputs['Result'], select.inputs['True' if enabled else 'False'])
    return select, {'clamp': select.inputs['Switch'],
                    **{name: tuple(sockets) for name, sockets in inputs.items()}}, {'result': select.outputs[0]}


def scale_integer(group, source, params, kind):
    operation, (_, factor) = MATH_NODES[kind]
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {('value', '2', '1'), (factor, '4', '1')}:
        raise ValueError(f'Unsupported ICE integer scaling ports on {kind}')
    passthrough = group.nodes.new('FunctionNodeIntegerMath')
    passthrough.operation = 'ADD'
    passthrough.inputs[0].default_value = int(params.get('value', 0))
    passthrough.inputs[1].default_value = 0
    node = group.nodes.new('ShaderNodeMath')
    node.operation = operation
    node.inputs[1].default_value = float(params.get(factor, 1))
    group.links.new(passthrough.outputs[0], node.inputs[0])
    integer = group.nodes.new('FunctionNodeFloatToInt')
    integer.rounding_mode = 'TRUNCATE'
    group.links.new(node.outputs[0], integer.inputs[0])
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    passthrough.location = (x - 180, y)
    integer.location = (x + 180, y)
    return node, {'value': passthrough.inputs[0], factor: node.inputs[1]}, {'result': integer.outputs[0]}


def combine_vector(group, source, params):
    ports = {(port.attrib['name'].casefold(), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {(axis, '4', '1') for axis in 'xyz'}:
        raise ValueError('Unsupported ICE vector construction ports')
    node = group.nodes.new('ShaderNodeCombineXYZ')
    inputs = {axis: node.inputs[axis.upper()] for axis in 'xyz'}
    for axis, socket in inputs.items():
        socket.default_value = float(params.get(axis, 0))
    return node, inputs, {'vector': node.outputs[0], 'result': node.outputs[0]}


def squared_length(group, source, params):
    port = source.find("portdef[@name='vector']")
    if port is None or port.get('type') != '16' or port.get('structure') != '1':
        raise ValueError('Unsupported ICE Squared Length port type')
    length = group.nodes.new('ShaderNodeVectorMath')
    length.operation = 'LENGTH'
    length.inputs[0].default_value = vector_default(params, 'vector')
    node = group.nodes.new('ShaderNodeMath')
    node.operation = 'MULTIPLY'
    group.links.new(length.outputs['Value'], node.inputs[0])
    group.links.new(length.outputs['Value'], node.inputs[1])
    return node, {'vector': length.inputs[0]}, {'result': node.outputs[0]}


def uniform_random_value(group, source, params):
    ports = {(port.attrib['name'].casefold(), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    color = ('meanvalue', '512', '1') in ports
    vector = color or ('meanvalue', '16', '1') in ports
    types = {'seed': '2', 'id': '2', 'timevarying': '1', 'meanvalue': '512' if color else ('16' if vector else '4'), 'variance': '4'}
    if params.get('distributiontype', '0') != '0' or ports != {
        (name, code, '1') for name, code in types.items()
    }:
        raise ValueError('Unsupported ICE Random Value distribution or port types')
    node = group.nodes.new('FunctionNodeRandomValue')
    node.data_type = 'FLOAT_VECTOR' if vector else 'FLOAT'
    variance = float(params.get('variance', .5))
    if vector:
        spread = group.nodes.new('ShaderNodeCombineXYZ')
        for socket in spread.inputs:
            socket.default_value = variance
    node.label = 'Random Value (Blender Sequence)'
    node.inputs['ID'].default_value = int(params.get('id', 0))
    for mode, name in (('SUBTRACT', 'Min'), ('ADD', 'Max')):
        bound = group.nodes.new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath')
        bound.operation = mode
        if vector:
            bound.inputs[0].default_value = vector_default(params, 'meanvalue')
            group.links.new(spread.outputs[0], bound.inputs[1])
        else:
            bound.inputs[0].default_value = float(params.get('meanvalue', .5))
            bound.inputs[1].default_value = variance
        group.links.new(bound.outputs[0], next(socket for socket in node.inputs
                                               if socket.name == name and socket.enabled))
        if mode == 'SUBTRACT':
            lower = bound
        else:
            upper = bound

    mean_inputs = (lower.inputs[0], upper.inputs[0])
    output = next(socket for socket in node.outputs if socket.enabled)
    if color:
        components = group.nodes.new('FunctionNodeSeparateColor')
        components.inputs['Color'].default_value = color_default(params, 'meanvalue')
        mean_vector = group.nodes.new('ShaderNodeCombineXYZ')
        for channel, axis in zip(('Red', 'Green', 'Blue'), 'XYZ'):
            group.links.new(components.outputs[channel], mean_vector.inputs[axis])
        for socket in mean_inputs:
            group.links.new(mean_vector.outputs[0], socket)
        result_vector = group.nodes.new('ShaderNodeSeparateXYZ')
        group.links.new(output, result_vector.inputs[0])
        result = group.nodes.new('FunctionNodeCombineColor')
        for channel, axis in zip(('Red', 'Green', 'Blue'), 'XYZ'):
            group.links.new(result_vector.outputs[axis], result.inputs[channel])
        group.links.new(components.outputs['Alpha'], result.inputs['Alpha'])
        mean_inputs = components.inputs['Color']
        output = result.outputs[0]

    animated = group.nodes.new('GeometryNodeSwitch')
    animated.input_type = 'INT'
    animated.inputs['Switch'].default_value = params.get('timevarying', 'false').lower() == 'true'
    animated.inputs['False'].default_value = 0
    time = group.nodes.new('GeometryNodeInputSceneTime')
    group.links.new(time.outputs['Frame'], animated.inputs['True'])
    seed = group.nodes.new('FunctionNodeIntegerMath')
    seed.operation = 'ADD'
    seed.inputs[0].default_value = int(params.get('seed', 12345))
    group.links.new(animated.outputs[0], seed.inputs[1])
    group.links.new(seed.outputs[0], node.inputs['Seed'])
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    x, y = float(ui.get('posx', 0)), float(ui.get('posy', 0))
    for helper, dx, dy in ((lower, -185, 80), (upper, -185, -70), (seed, -185, -225),
                           (animated, -365, -225), (time, -550, -225)):
        helper.location = (x + dx, y + dy)
    return node, {'seed': seed.inputs[0], 'id': node.inputs['ID'],
                  'timevarying': animated.inputs['Switch'],
                  'meanvalue': mean_inputs,
                  'variance': tuple(spread.inputs) if vector else (lower.inputs[1], upper.inputs[1])}, {
                      'value': output}


def gradient_value(group, source, params):
    if params.get('gradient.interp') != '1':
        raise ValueError('Unsupported ICE gradient interpolation')
    stops = []
    for key, value in params.items():
        if not key.startswith('gradient.pos'):
            continue
        position = float(value)
        if position == -1:
            continue
        index = key.removeprefix('gradient.pos')
        if not 0 <= position <= 1 or float(params.get(f'gradient.mid{index}', .5)) != .5:
            raise ValueError('Unsupported ICE gradient stop or midpoint')
        stops.append((position, tuple(float(params[f'gradient.color{index}.{channel}'])
                                      for channel in 'rgba')))
    stops.sort()
    if not 2 <= len(stops) <= 32 or len({position for position, _ in stops}) != len(stops):
        raise ValueError('Unsupported ICE gradient stop layout')
    port = source.find("portdef[@name='in']")
    if port is None or port.get('type') != '4' or port.get('structure') != '1':
        raise ValueError('Unsupported ICE gradient input type')
    node = group.nodes.new('ShaderNodeValToRGB')
    node.label = 'ICE Gradient'
    ramp = node.color_ramp
    ramp.interpolation = 'LINEAR'
    for element, (position, color) in zip(ramp.elements, stops[:2]):
        element.position = position
        element.color = color
    for position, color in stops[2:]:
        ramp.elements.new(position).color = color
    node.inputs['Fac'].default_value = float(params.get('in', 0))
    return node, {'in': node.inputs['Fac']}, {'out': node.outputs['Color']}


def profile_value(group, source, params):
    buffer = source.findtext("param[@name='profile'][@type='buffer']")
    if buffer is None:
        buffer = source.findtext("datablob[@category='profile']/prop[@name='Curve']")
    if buffer is None:
        raise ValueError('Missing ICE profile curve')
    header, *records = [line.split() for line in buffer.splitlines() if line.strip()]
    if len(header) != 8 or int(header[0]) != len(records) or header[1:3] != ['20', '1']:
        raise ValueError('Unsupported ICE profile curve header')
    if any(len(row) != 9 or row[0] != '0' or row[8] != '3' for row in records):
        raise ValueError('Unsupported ICE profile key interpolation')
    points = [tuple(map(float, row[1:7])) for row in records]
    if len(points) < 2 or any(not math.isfinite(value) for point in points for value in point):
        raise ValueError('Invalid ICE profile curve points')
    node = group.nodes.new('ShaderNodeFloatCurve')
    node.label = 'ICE Profile (Sampled Cubic)'
    node.mapping.initialize()
    node.mapping.use_clip = False
    node.mapping.extend = 'HORIZONTAL'
    curve = node.mapping.curves[0]
    curve.points[-1].location = points[-1][:2]
    for i, point in enumerate(points[:-1]):
        x0, y0, rx, ry, _, _ = point
        x3, y3, _, _, lx, ly = points[i + 1]
        x1, y1 = x0 + rx, y0 + ry
        x2, y2 = x3 + lx, y3 + ly
        if not x0 <= x1 <= x2 <= x3 or x0 == x3:
            raise ValueError('Unsupported ICE profile time handles')
        for sample in range(32):
            t = sample / 32
            u = 1 - t
            x = u**3*x0 + 3*u*u*t*x1 + 3*u*t*t*x2 + t**3*x3
            y = u**3*y0 + 3*u*u*t*y1 + 3*u*t*t*y2 + t**3*y3
            if i == 0 and sample == 0:
                curve.points[0].location = (x, y)
            else:
                curve.points.new(x, y).handle_type = 'VECTOR'
    for point in curve.points:
        point.handle_type = 'VECTOR'
    node.mapping.update()
    node.inputs['Value'].default_value = float(params.get('in', 0))
    return node, {'in': node.inputs['Value']}, {'out': node.outputs[0]}


def rotation_default(params, name):
    from mathutils import Quaternion, Vector
    angle = float(params.get(f'{name}_angle', params.get(f'{name}.{name}_angle', 0)))
    axis = Vector(vector_default(params, name))
    if angle and not axis.length:
        raise ValueError('A nonzero ICE rotation requires an axis')
    return Quaternion(axis, math.radians(angle)).to_euler() if angle else (0, 0, 0)


def consume_identity_matrix(params, name):
    for row in range(4):
        for column in range(4):
            key = f'{name}.{name}_{row}{column}'
            value = params.pop(key, int(row == column))
            if float(value) != int(row == column):
                raise ValueError('Non-identity ICE matrix defaults require explicit matrix values')


def transform_operation(group, source, params, kind):
    definitions = {
        'RotateVectorNode': ('FunctionNodeRotateVector',
                             {'vector': ('Vector', '16'), 'rotation': ('Rotation', '16384')},
                             {'result': 'Vector'}),
        'AxisAndAngleToRotationNode': ('FunctionNodeAxisAngleToRotation',
                                       {'axis': ('Axis', '16'), 'angle': ('Angle', '4')},
                                       {'rotation': 'Rotation', 'result': 'Rotation'}),
        'SRTToMatrixNode': ('FunctionNodeCombineTransform',
                            {'scaling': ('Scale', '16'), 'rotation': ('Rotation', '16384'),
                             'translation': ('Translation', '16')}, {'matrix': 'Transform'}),
        'MatrixToSRTNode': ('FunctionNodeSeparateTransform', {'matrix': ('Transform', '256')},
                            {'scaling': 'Scale', 'rotation': 'Rotation', 'translation': 'Translation'}),
    }
    node_type, names, outputs = definitions[kind]
    ports = {(port.attrib['name'].casefold(), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {(name, code, '1') for name, (_, code) in names.items()}:
        raise ValueError(f'Unsupported ICE transform ports on {kind}')
    node = group.nodes.new(node_type)
    inputs = {name: node.inputs[socket] for name, (socket, _) in names.items()}
    for name, (_, code) in names.items():
        if code == '16' and (name != 'scaling' or any(key.startswith('scaling') for key in params)):
            inputs[name].default_value = vector_default(params, name)
        if code == '16384':
            inputs[name].default_value = rotation_default(params, name)
        if code == '256':
            consume_identity_matrix(params, name)
    if kind == 'AxisAndAngleToRotationNode':
        convert = group.nodes.new('ShaderNodeMath')
        convert.operation = 'RADIANS'
        convert.inputs[0].default_value = float(params.get('angle', 0))
        group.links.new(convert.outputs[0], inputs['angle'])
        inputs['angle'] = convert.inputs[0]
    return node, inputs, {name: node.outputs[socket] for name, socket in outputs.items()}


def angle_between(group, source, params):
    ports = {(port.get('name'), port.get('type'), port.get('structure')) for port in source.findall('portdef')}
    if ports != {('first', '16', '1'), ('second', '16', '1')}:
        raise ValueError('Unsupported ICE angle inputs')
    cross = group.nodes.new('ShaderNodeVectorMath')
    cross.operation = 'CROSS_PRODUCT'
    dot = group.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    for index, name in enumerate(('first', 'second')):
        cross.inputs[index].default_value = dot.inputs[index].default_value = vector_default(params, name)
    length = group.nodes.new('ShaderNodeVectorMath')
    length.operation = 'LENGTH'
    group.links.new(cross.outputs['Vector'], length.inputs[0])
    angle = group.nodes.new('ShaderNodeMath')
    angle.operation = 'ARCTAN2'
    group.links.new(length.outputs['Value'], angle.inputs[0])
    group.links.new(dot.outputs['Value'], angle.inputs[1])
    degrees = group.nodes.new('ShaderNodeMath')
    degrees.operation = 'DEGREES'
    group.links.new(angle.outputs[0], degrees.inputs[0])
    return degrees, {'first': (cross.inputs[0], dot.inputs[0]), 'second': (cross.inputs[1], dot.inputs[1])}, {
        'angle': degrees.outputs[0]}


def matrix_constant(group, source, params):
    port = source.find("portdef[@name='value']")
    if port is None or port.get('type') != '256' or port.get('structure') != '1':
        raise ValueError('Unsupported ICE matrix constant')
    values = [float(params.get(f'value.value_{row}{column}', int(row == column)))
              for row in range(4) for column in range(4)]
    if values == [float(index % 5 == 0) for index in range(16)]:
        node = group.nodes.new('GeometryNodeSwitch')
        node.input_type = 'MATRIX'
        node.inputs['Switch'].default_value = True
        return node, {'value': node.inputs['True']}, {'result': node.outputs[0]}
    node = group.nodes.new('FunctionNodeCombineMatrix')
    # ICE uses row vectors. Blender uses column vectors, so transpose on import.
    for socket, value in zip(node.inputs, values, strict=True):
        socket.default_value = value
    return node, {}, {'result': node.outputs[0]}


def vector_by_matrix(group, source, params):
    ports = {(port.get('name'), port.get('type'), port.get('structure')) for port in source.findall('portdef')}
    if ports != {('vector', '16', '1'), ('matrix', '256', '1')}:
        raise ValueError('Unsupported ICE vector and matrix types')
    consume_identity_matrix(params, 'matrix')
    node = group.nodes.new('FunctionNodeTransformPoint')
    node.inputs['Vector'].default_value = vector_default(params, 'vector')
    return node, {'vector': node.inputs['Vector'], 'matrix': node.inputs['Transform']}, {
        'result': node.outputs[0]}


def inverse_value(group, source, params):
    ports = source.findall('portdef')
    if len(ports) != 1 or ports[0].get('name') != 'value' or ports[0].get('structure') != '1':
        raise ValueError('Unsupported ICE Invert port layout')
    code = ports[0].get('type')
    if code == '4':
        node = group.nodes.new('ShaderNodeMath')
        node.operation = 'DIVIDE'
        node.inputs[0].default_value = 1.0
        target = node.inputs[1]
        target.default_value = float(params.get('value', 0))
        output = node.outputs[0]
    elif code == '256':
        consume_identity_matrix(params, 'value')
        node = group.nodes.new('FunctionNodeInvertMatrix')
        target = node.inputs[0]
        output = node.outputs[0]
    else:
        raise ValueError('Unsupported ICE Invert value type')
    return node, {'value': target}, {'result': output}


def is_factory_set_data(path, source):
    return (source.get('type') == 'Set Data' and source.get('version') == '1.0'
            and find_dependency(path, 'Set Data', '1.0').resolve() ==
            (SOFTIMAGE_LIBRARY / 'Set Data.xsicompound').resolve())


def set_data_instance(group, source, params, groups):
    # In ICE each instantiated Value port carries its own resolved type.
    ports = source.findall('portdef')
    values = [port for port in ports if port.get('groupname') == 'Value']
    if not values or any(port.get('name').casefold() != 'in_name' for port in ports if port not in values):
        raise ValueError('Unsupported ICE Set Data port layout')
    if params.get('in_name', '').casefold() not in {'', 'self'}:
        raise ValueError('ICE Set Data must write to Self')
    order = [int(port.attrib['instance']) for port in values]
    if len(set(order)) != len(order) or any(index < 0 for index in order):
        raise ValueError('ICE Set Data requires an unambiguous value order')
    values.sort(key=lambda port: int(port.attrib['instance']))
    definition = bpy.data.node_groups.new('Set Data', 'GeometryNodeTree')
    groups[('Set Data instance', definition.name)] = definition, ('Set Data', '1.0')
    definition['openxsi_ice_attribute_write'] = True
    geometry = definition.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    result = definition.interface.new_socket(name='Execute', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    group_in = definition.nodes.new('NodeGroupInput')
    group_out = definition.nodes.new('NodeGroupOutput')
    previous = group_in.outputs[geometry.identifier]
    names = set()
    for offset, port in enumerate(values):
        name = port.attrib['name'].casefold()
        suffix = name.removeprefix('value')
        if name != 'value' and (not name.startswith('value') or not suffix.isdecimal()):
            raise ValueError('Unsupported ICE Set Data value name')
        reference = params.get('reference' + suffix, '')
        if not reference or name in names:
            raise ValueError('ICE Set Data requires separate named attribute targets')
        names.add(name)
        if '.' not in reference:
            reference = f'Self.{reference}'
        defaults = {'reference': reference}
        for key, value in params.items():
            if key == name or key.startswith((f'{name}_', f'{name}.{name}_')):
                defaults['source' + key[len(name):].replace(f'.{name}_', '.source_', 1)] = value
        store = ElementTree.Element('node')
        ElementTree.SubElement(store, 'portdef', name='source', type=port.attrib['type'],
                               structure=port.attrib['structure'])
        node, inputs, outputs = store_self_attribute(definition, store, defaults)
        node.location = ((offset + 1) * 220, 0)
        socket = definition.interface.new_socket(name=port.attrib['name'], in_out='INPUT',
                                                socket_type=SOCKET_TYPES[inputs['source'].type])
        socket.default_value = inputs['source'].default_value
        definition.links.new(group_in.outputs[socket.identifier], inputs['source'])
        definition.links.new(previous, node.inputs['Geometry'])
        previous = outputs['value']
    group_out.location.x = (len(values) + 1) * 220
    definition.links.new(previous, group_out.inputs[result.identifier])
    node = group.nodes.new('GeometryNodeGroup')
    node.node_tree = definition
    return node, {port.attrib['name']: node.inputs[port.attrib['name']] for port in values}, {
        'execute': node.outputs['Execute']}


def point_set_statistic(group, source, params, kind):
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {('value', '4', '1')}:
        raise ValueError('Unsupported ICE point set statistic ports')
    geometry = point_context_geometry(group, 'point_statistics')
    node = group.nodes.new('GeometryNodeAttributeStatistic')
    node.data_type = 'FLOAT'
    node.domain = 'POINT'
    group.links.new(geometry, node.inputs['Geometry'])
    value = node.inputs['Attribute']
    value.default_value = float(params.get('value', 0))
    result = {'GetMinimumInSetNode': 'Min', 'GetMaximumInSetNode': 'Max',
              'GetSetAverageNode': 'Mean'}[kind]
    return node, {'value': value}, {result.casefold(): node.outputs[result]}


def self_reference_name(group):
    nonempty = group.nodes.new('FunctionNodeCompare')
    nonempty.data_type = 'STRING'
    nonempty.operation = 'NOT_EQUAL'
    name = next(socket for socket in nonempty.inputs if socket.enabled and socket.type == 'STRING')
    node = group.nodes.new('GeometryNodeSwitch')
    node.input_type = 'STRING'
    node.inputs['False'].default_value = 'Self'
    group.links.new(nonempty.outputs['Result'], node.inputs['Switch'])
    return node, {'reference': node.inputs['False'], 'inname': (name, node.inputs['True'])}, {
        'outname': node.outputs[0]}


def are_parallel(group, source, params):
    ports = {(port.get('name'), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {('first', '16', '1'), ('second', '16', '1'), ('epsilon', '4', '1')}:
        raise ValueError('Unsupported ICE Are Parallel ports')
    cross = group.nodes.new('ShaderNodeVectorMath')
    cross.operation = 'CROSS_PRODUCT'
    inputs = {}
    for index, name in enumerate(('first', 'second')):
        unit = group.nodes.new('ShaderNodeVectorMath')
        unit.operation = 'NORMALIZE'
        unit.inputs[0].default_value = vector_default(params, name)
        inputs[name] = unit.inputs[0]
        group.links.new(unit.outputs['Vector'], cross.inputs[index])
    length = group.nodes.new('ShaderNodeVectorMath')
    length.operation = 'LENGTH'
    group.links.new(cross.outputs['Vector'], length.inputs[0])
    node = group.nodes.new('FunctionNodeCompare')
    node.data_type = 'FLOAT'
    node.operation = 'LESS_EQUAL'
    inputs['epsilon'] = node.inputs[1]
    inputs['epsilon'].default_value = float(params.get('epsilon', 0.001))
    group.links.new(length.outputs['Value'], node.inputs[0])
    return node, inputs, {'parallel': node.outputs['Result']}


def convert_color(group, source, params, kind):
    to_color = kind.endswith('ToColorNode')
    hsl = 'HLSA' in kind
    channels = ('hue', 'saturation', 'lightness', 'alpha') if hsl else ('red', 'green', 'blue', 'alpha')
    expected = {name: '4' for name in channels} if to_color else {
        'value' if kind == 'ColorNode' else 'color': '512'}
    ports = {(port.get('name', '').casefold(), port.get('type'), port.get('structure'))
             for port in source.findall('portdef')}
    if ports != {(name, code, '1') for name, code in expected.items()}:
        raise ValueError(f'Unsupported ICE color ports on {kind}')
    if kind == 'ColorNode':
        node = group.nodes.new('GeometryNodeSwitch')
        node.input_type = 'RGBA'
        node.inputs['Switch'].default_value = True
        node.inputs['True'].default_value = color_default(params, 'value')
        return node, {'value': node.inputs['True']}, {'result': node.outputs[0]}
    node = group.nodes.new('FunctionNodeCombineColor' if to_color else 'FunctionNodeSeparateColor')
    node.mode = 'HSL' if hsl else 'RGB'
    if to_color:
        inputs = dict(zip(channels, node.inputs, strict=True))
        for name, socket in inputs.items():
            socket.default_value = float(params.get(name, 1 if name == 'alpha' else 0))
        return node, inputs, {'color': node.outputs[0]}
    node.inputs['Color'].default_value = color_default(params, 'color')
    return node, {'color': node.inputs['Color']}, dict(zip(channels, node.outputs, strict=True))


def blend_color_node(group, source, params, groups):
    from ice_catalog_compounds import add_compound

    expected = {'value1': '512', 'value2': '512', 'weight1': '4',
                'weight2': '4', 'normalize': '1', 'alpha': '1'}
    require_value_ports(source, expected)
    node = add_compound(group, 'Blend Color')
    groups[('blend_color', node.node_tree.as_pointer())] = node.node_tree, ('Blend Color', None)
    inputs = {key: node.inputs[label] for key, label in zip(
        expected, ('First', 'Second', 'First Weight', 'Second Weight', 'Normalize', 'Alpha'),
        strict=True)}
    for key in ('value1', 'value2'):
        inputs[key].default_value = color_default(params, key)
    for key in ('weight1', 'weight2'):
        inputs[key].default_value = float(params.get(key, .5))
    for key in ('normalize', 'alpha'):
        inputs[key].default_value = params.get(key, 'true').casefold() == 'true'
    return node, inputs, {'result': node.outputs[0]}


def require_value_ports(source, expected):
    ports = {port.get('name', '').casefold(): port.get('type')
             for port in source.findall('portdef') if port.get('structure') == '1'}
    if ports != expected:
        raise ValueError(f'Unsupported port types on {source.get("type")}')


def direction_to_rotation(group, source, params):
    from ice_catalog_compounds import vector, compare

    require_value_ports(source, {'pointat': '16', 'upvector': '16'})
    node = group.nodes.new('FunctionNodeAxesToRotation')
    node.primary_axis = 'Y'
    node.secondary_axis = 'X'
    inputs = {'pointat': node.inputs['Primary Axis'], 'upvector': node.inputs['Secondary Axis']}
    for name, socket in inputs.items():
        socket.default_value = vector_default(params, name)
    cross = vector(group, 'CROSS_PRODUCT')
    for socket, name in zip(cross.inputs, inputs):
        socket.default_value = inputs[name].default_value
        inputs[name] = (inputs[name], socket)
    magnitude = vector(group, 'LENGTH', cross.outputs['Vector']).outputs['Value']
    valid = compare(group, 'GREATER_THAN', magnitude, 1e-8)
    return node, inputs, {'rotation': node.outputs[0], 'valid': valid}



def scalar_turbulence(group, source, path, params, groups):
    from ice_catalog_compounds import add_compound

    # These factory definitions route the result into scalar sockets.
    supported = ('turbulize around value', 'turbulize value by range', 'perlin turbulences')
    expected = {'seed': '2', 'timevarying': '1', 'position': '16', 'timefrequency': '4',
                'spacefrequency': '16', 'complexity': '2'}
    ports = {port.attrib['name'].casefold(): port.get('type') for port in source.findall('portdef')
             if port.get('structure') == '1'}
    if not path.stem.casefold().startswith(supported) or ports != expected:
        raise ValueError('Unsupported ICE Turbulence port types')
    node = add_compound(group, 'Turbulence')
    groups[('turbulence', node.node_tree.as_pointer())] = node.node_tree, ('Turbulence', None)
    inputs = {socket.name.replace(' ', '').casefold(): socket for socket in node.inputs}
    for name, code in expected.items():
        if code == '16':
            if name == 'position' or any(key.startswith(name) for key in params):
                inputs[name].default_value = vector_default(params, name)
        elif name in params:
            convert = {'2': int, '4': float, '1': lambda value: value.lower() == 'true'}[code]
            inputs[name].default_value = convert(params[name])
    return node, inputs, {'result': node.outputs['Result']}


def add_node(group, source, path, document, groups, loading, inferred_type=None):
    kind = source.attrib['type']
    params = {param.attrib['name'].casefold(): param.attrib['value'] for param in source.findall('param') if 'value' in param.attrib}
    is_integer_scale = kind in {'MultiplyByScalarNode', 'DivideByScalarNode'} and source.find(
        "portdef[@name='value'][@type='2']") is not None
    is_variadic = kind in {'AddNode', 'MultiplyNode'} and len(source.findall('portdef')) > 2
    is_vector_divide = kind == 'DivideByScalarNode' and source.find(
        "portdef[@name='value'][@type='16']") is not None
    is_vector = kind == 'NormalizeNode' or (
        kind == 'MultiplyByScalarNode'
        and source.find("portdef[@name='value'][@type='16']") is not None)
    is_typed_arithmetic = kind in {'AddNode', 'SubtractNode', 'MultiplyNode'} and any(
        port.get('type') in {'2', '16', '16384'} for port in source.findall('portdef'))
    builtin = (kind in MATH_NODES and not is_vector and not is_vector_divide and not is_typed_arithmetic and not is_variadic and not is_integer_scale) or kind in CONSTANT_TYPES or kind in {'Pi', 'FrameStepNode'}
    for port in source.findall('portdef') if builtin else ():
        expected_type = CONSTANT_TYPES.get(kind, '4')
        if port.get('structure') != '1' or port.get('type') != expected_type:
            raise ValueError(f'Unsupported port type or structure on {kind}')
    inputs = {}
    step_node = None
    explicit_outputs = None
    if kind == 'BlendColorNode':
        node, inputs, explicit_outputs = blend_color_node(group, source, params, groups)
    elif kind == 'DirectionToRotationNode':
        node, inputs, explicit_outputs = direction_to_rotation(group, source, params)
    elif kind in {'ColorNode', 'HLSAToColorNode', 'ColorToHLSANode', 'RGBAToColorNode', 'ColorToRGBANode'}:
        node, inputs, explicit_outputs = convert_color(group, source, params, kind)
    elif kind == 'TurbulenceNode':
        node, inputs, explicit_outputs = scalar_turbulence(group, source, path, params, groups)
    elif kind == 'AreParallelNode':
        node, inputs, explicit_outputs = are_parallel(group, source, params)
    elif kind in {'GetMinimumInSetNode', 'GetMaximumInSetNode', 'GetSetAverageNode'}:
        node, inputs, explicit_outputs = point_set_statistic(group, source, params, kind)
    elif kind == 'GetAngleBetweenNode':
        node, inputs, explicit_outputs = angle_between(group, source, params)
    elif kind == '4x4MatrixNode':
        node, inputs, explicit_outputs = matrix_constant(group, source, params)
    elif kind == 'MultiplyVectorByMatrixNode':
        node, inputs, explicit_outputs = vector_by_matrix(group, source, params)
    elif kind == 'InvertNode':
        node, inputs, explicit_outputs = inverse_value(group, source, params)
    elif is_factory_set_data(path, source):
        node, inputs, explicit_outputs = set_data_instance(group, source, params, groups)
        inputs = {name.casefold(): socket for name, socket in inputs.items()}
    elif kind in {'RotateVectorNode', 'AxisAndAngleToRotationNode', 'SRTToMatrixNode', 'MatrixToSRTNode'}:
        node, inputs, explicit_outputs = transform_operation(group, source, params, kind)
    elif kind == 'FCurveNode':
        node, inputs, explicit_outputs = profile_value(group, source, params)
    elif kind == 'GradientNode':
        node, inputs, explicit_outputs = gradient_value(group, source, params)
    elif kind == 'RandomValueNode':
        node, inputs, explicit_outputs = uniform_random_value(group, source, params)
    elif kind == 'ScalarTo3DVectorNode':
        node, inputs, explicit_outputs = combine_vector(group, source, params)
    elif kind == 'SquaredLengthNode':
        node, inputs, explicit_outputs = squared_length(group, source, params)
    elif is_integer_scale:
        node, inputs, explicit_outputs = scale_integer(group, source, params, kind)
    elif kind == '3DVectorToScalarNode':
        port = source.find("portdef[@name='vector']")
        if port is None or port.get('type') != '16' or port.get('structure') != '1':
            raise ValueError('Unsupported ICE vector separation port type')
        node = group.nodes.new('ShaderNodeSeparateXYZ')
        node.inputs['Vector'].default_value = vector_default(params, 'vector')
        inputs = {'vector': node.inputs['Vector']}
        explicit_outputs = {axis: node.outputs[axis.upper()] for axis in 'xyz'}
    elif kind == 'RescaleNode':
        node, inputs, explicit_outputs = rescale_value(group, source, params)
    elif kind == 'IntegerToScalarNode':
        node, inputs, explicit_outputs = integer_to_scalar(group, source, params)
    elif kind == '3DVectorNode':
        port = source.find("portdef[@name='value']")
        if port is None or port.get('type') != '16' or port.get('structure') != '1':
            raise ValueError('Unsupported ICE vector constant port type')
        node = group.nodes.new('ShaderNodeVectorMath')
        node.operation = 'SCALE'
        node.inputs[0].default_value = vector_default(params, 'value')
        node.inputs['Scale'].default_value = 1.0
        inputs = {'value': node.inputs[0]}
        explicit_outputs = {'result': node.outputs[0], 'value': node.outputs[0]}
    elif kind in {'RoundNode', 'TrigonometryNode'}:
        node, inputs, explicit_outputs = scalar_function(group, source, params, kind)
    elif kind == 'MultiplyNode' and source.find("portdef[@name='value1'][@type='16384']") is not None:
        node, inputs, explicit_outputs = multiply_rotations(group, source, params)
    elif is_variadic:
        node, inputs, explicit_outputs = variadic_arithmetic(group, source, params, kind)
    elif kind == 'LinearInterpolateNode':
        node, inputs, explicit_outputs = interpolate_value(group, source, params)
    elif kind == 'ModuloNode':
        node, inputs, explicit_outputs = modulo_value(group, source, params)
    elif is_vector_divide:
        node, inputs, explicit_outputs = vector_divide(group, source, params)
    elif kind == 'NegateNode':
        node, inputs, explicit_outputs = negate_value(group, source, params)
    elif kind in {'CombineLogicNode', 'NotNode'}:
        node, inputs, explicit_outputs = boolean_logic(group, source, params, kind)
    elif kind == 'SelectCaseNode':
        node, inputs, explicit_outputs = select_case(group, source, params)
    elif kind in VECTOR_MEASUREMENTS:
        node, inputs, explicit_outputs = vector_measurement(group, source, params, kind)
    elif kind == 'ClampNode':
        node, inputs, explicit_outputs = scalar_clamp(group, source, params)
    elif kind == 'CompareNode':
        node, inputs, explicit_outputs = compare_values(group, source, params)
    elif is_typed_arithmetic:
        node, inputs, explicit_outputs = typed_arithmetic(group, source, params, kind)
    elif is_vector:
        node, inputs, explicit_outputs = vector_operation(group, source, params, kind)
    elif kind == 'IfNode':
        node, inputs, explicit_outputs = value_switch(group, source, params)
    elif kind == 'DeletePointNode':
        if params.get('reference', '').casefold() != 'self':
            raise ValueError('ICE Delete Point only supports Self geometry')
        port = source.find("portdef[@name='deleted']")
        if port is None or port.get('type') != '1' or port.get('structure') != '1':
            raise ValueError('Unsupported ICE Delete Point selection type')
        node = group.nodes.new('GeometryNodeDeleteGeometry')
        node.domain = 'POINT'
        node.inputs['Selection'].default_value = params.get('deleted', 'true').lower() == 'true'
        inputs['deleted'] = node.inputs['Selection']
        explicit_outputs = {'execute': node.outputs['Geometry']}
    elif kind == 'SetOneDataNode':
        node, inputs, explicit_outputs = store_self_attribute(group, source, params, inferred_type)
    elif kind == 'GetDataNode':
        if params.get('reference', '').casefold() == 'self.kine.global':
            owner = group.nodes.new('GeometryNodeSelfObject')
            node = group.nodes.new('GeometryNodeObjectInfo')
            node.transform_space = 'ORIGINAL'
            group.links.new(owner.outputs[0], node.inputs['Object'])
            inputs, explicit_outputs = {}, {'value': node.outputs['Transform']}
        elif params.get('reference', '').casefold() == 'self':
            node, inputs, explicit_outputs = self_reference_name(group)
        else:
            node, inputs, explicit_outputs = self_attribute(group, params)
    elif kind == 'PassThroughNode':
        node, inputs, explicit_outputs = pass_through(group, source, params)
    elif kind == 'IntegerNode':
        node = group.nodes.new('FunctionNodeIntegerMath')
        node.operation = 'ADD'
        node.inputs[0].default_value = int(params['value'])
        node.inputs[1].default_value = 0
        inputs['value'] = node.inputs[0]
    elif kind == 'BooleanNode':
        node = group.nodes.new('FunctionNodeInputBool')
        node.boolean = {'true': True, 'false': False}[params['value'].lower()]
    elif kind in {'CurrentFrameNode', 'CurrentTimeNode'}:
        node, inputs, explicit_outputs = current_time(group, params, kind)
    elif kind == 'SimulationStepNode':
        node, output = simulation_step(group)
        explicit_outputs = {'time': output}
    elif kind == 'FrameStepNode':
        node = frame_step(group)
    elif kind == 'ScalarNode':
        node = group.nodes.new('ShaderNodeMath')
        node.operation = 'ADD'
        node.label = 'Scalar'
        node.inputs[0].default_value = float(params['value'])
        node.inputs[1].default_value = 0.0
        inputs['value'] = node.inputs[0]
    elif kind == 'Pi':
        node = group.nodes.new('ShaderNodeValue')
        node.outputs[0].default_value = math.pi
        node.label = 'Pi'
    elif kind in MATH_NODES:
        operation, ports = MATH_NODES[kind]
        node = group.nodes.new('ShaderNodeMath')
        node.operation = operation
        inputs = dict(zip(ports, node.inputs))
        for name, socket in inputs.items():
            socket.default_value = float(params[name])
    else:
        if kind.startswith('[embedded_') and kind.endswith(']') and kind[10:-1].isdigit():
            embedded = document.find(kind[1:-1])
            if embedded is None:
                raise ValueError(f'Missing embedded compound: {kind}')
            definition = build_group(path, document, embedded, embedded, groups, loading,
                                     key=(path, kind))
        else:
            version = source.get('version')
            if not version or any(character in kind + version for character in '/\\:'):
                raise ValueError(f'Unsupported ICE node: {kind}')
            dependency = find_dependency(path, kind, version)
            definition = load_group(dependency.resolve(), groups, loading, (kind, version))
        node = group.nodes.new('GeometryNodeGroup')
        node.node_tree = definition
        inputs = {socket.name.casefold(): socket for socket in node.inputs}
        apply_group_parameters(node, inputs, params)
        for purpose in ('point_count', 'point_statistics'):
            geometry_identifier = definition.get(f'openxsi_{purpose}_geometry')
            if geometry_identifier:
                group.links.new(point_context_geometry(group, purpose), node.inputs[geometry_identifier])
        for unit in ('Frames', 'Seconds'):
            identifier = definition.get(f'openxsi_time_origin_{unit}')
            if identifier:
                _, output = time_origin(group, unit)
                group.links.new(output, node.inputs[identifier])
        step_identifier = definition.get('openxsi_simulation_step_socket')
        if step_identifier:
            step_node, step_output = simulation_step(group)
            group.links.new(step_output, node.inputs[step_identifier])
    ui = {item.get('name'): item.text for item in source.findall("datablob[@category='ui_infos']/prop")}
    node.location = (float(ui.get('posx', 0)), float(ui.get('posy', 0)))
    if step_node is not None:
        step_node.location = (node.location.x - 220, node.location.y + 160)
    outputs = ({name: node.outputs[0] for name in ('result', 'value')} if builtin else
               {socket.name.casefold(): socket for socket in node.outputs})
    if explicit_outputs is not None:
        outputs = explicit_outputs
    if kind in {'MinimumNode', 'MaximumNode'}:
        outputs['min' if kind == 'MinimumNode' else 'max'] = node.outputs[0]
    if kind == 'FrameStepNode':
        outputs['time'] = node.outputs[0]
    return node, inputs, outputs


def load_group(path, groups, loading, expected=None):
    if path in loading:
        raise ValueError(f'Cyclic compound dependency: {path.name}')
    if len(loading) >= 24:
        raise ValueError('Compound dependency nesting exceeds 24 levels')
    if path in groups:
        group, identity = groups[path]
        if expected and (expected[0].casefold(), expected[1]) != ((identity[0] or '').casefold(), identity[1]):
            raise ValueError(f'Compound name or version mismatch in {path.name}')
        return group
    if path.suffix.lower() == '.xsicompoundp':
        raise ValueError('Protected Softimage compounds cannot be imported as XML')
    if path.stat().st_size > 8_000_000:
        raise ValueError('Compound file exceeds the 8 MB import limit')
    data = path.read_bytes()
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Compound files must use plain XML without entity declarations')
    source = ElementTree.fromstring(data, parser=ElementTree.XMLParser(target=CompoundXmlBuilder()))
    if source.tag != 'xsi_file' or source.get('type') != 'CompoundNode':
        raise ValueError('This file does not contain a Softimage ICE compound')
    definition = source.find('definition')
    if definition is None:
        raise ValueError('Missing compound definition')

    return build_group(path, source, source, definition, groups, loading, key=path,
                       expected=expected)


def input_sockets(value):
    return value if isinstance(value, tuple) else (value,)


def connect_input(group, output, target):
    sockets = input_sockets(target)
    if any(socket.is_linked for socket in sockets):
        raise ValueError('Multiple links into the same ICE port are unsupported')
    for socket in sockets:
        group.links.new(output, socket)


def execution_route(group, group_in, imported, execute, wires, exposed, directions):
    effects = {
        index: node for index, (node, _, _) in imported.items()
        if node.bl_idname in {'GeometryNodeStoreNamedAttribute', 'GeometryNodeDeleteGeometry'}
        or (node.type == 'GROUP' and node.node_tree.get('openxsi_ice_attribute_write'))
    }
    if not effects and not execute:
        return wires
    if len(execute) > 1:
        raise ValueError('Multiple ICE Execute nodes require execution routing')
    outputs = [port for port in exposed if directions[port.attrib['username']] == 'output']
    if len(outputs) != 1:
        raise ValueError('ICE writes require one exposed execution output')

    root = outputs[0].attrib['index']
    root_port = outputs[0].attrib['portname'].casefold()
    sequence = []
    if execute:
        if root not in execute or root_port != 'execute':
            raise ValueError('ICE Execute must be the exposed execution output')
        order = execute[root]
        commands = {}
        for wire in wires:
            if wire.get('to_node') == root:
                port = wire.attrib['to_port']
                if port not in order or port in commands or wire.attrib['from_node'] not in effects:
                    raise ValueError(f'Unsupported ICE command connection: {port}')
                commands[port] = (wire.attrib['from_node'], wire.attrib['from_port'].casefold())
        sequence = [commands[port] for port in order if port in commands]
    elif len(effects) == 1 and root in effects:
        sequence = [(root, root_port)]

    identifiers = [index for index, _ in sequence]
    if not sequence or len(identifiers) != len(set(identifiers)) or set(identifiers) != effects.keys():
        raise ValueError('ICE attribute writes require a single ordered execution path')
    group['openxsi_ice_attribute_write'] = True
    geometry = group.interface.new_socket(name='Geometry', in_out='INPUT',
                                          socket_type='NodeSocketGeometry')
    previous = group_in.outputs[geometry.identifier]
    for index, port in sequence:
        node = effects[index]
        output = imported[index][2][port]
        if output.type != 'GEOMETRY':
            raise ValueError('ICE execution port must carry geometry')
        connect_input(group, previous, node.inputs['Geometry'])
        previous = output
    if execute:
        reroute, _, _ = imported[root]
        group.links.new(previous, reroute.inputs[0])
        imported[root] = reroute, {}, {'execute': reroute.outputs[0]}
        return [wire for wire in wires if wire.get('to_node') != root]
    return wires


def field_validity(imported, wire):
    candidate = imported.get(wire.attrib['from_node'])
    if candidate is None:
        return None
    node, _, outputs = candidate
    port = wire.attrib['from_port'].casefold()
    if '@valid' in outputs:
        return outputs['@valid']
    if node.type != 'GROUP' or port not in outputs:
        return None
    group = node.node_tree
    identifier = outputs[port].identifier
    metadata = group.get(f'openxsi_validity_{identifier}')
    if metadata is None:
        return None
    name, socket_id = metadata
    key = f'openxsi_validity_output_{identifier}'
    flag = group.get(key)
    if flag is None:
        socket = group.interface.new_socket(name=f'{outputs[port].name} Exists', in_out='OUTPUT',
                                            socket_type='NodeSocketBool')
        output_node = next(item for item in group.nodes if item.type == 'GROUP_OUTPUT')
        group.links.new(group.nodes[name].outputs[socket_id], output_node.inputs[socket.identifier])
        flag = group[key] = socket.identifier
    socket = node.outputs[flag]
    socket.hide = True
    return socket


def scalar_division_validity(group, imported, index, wires):
    node, inputs, outputs = imported[index]
    if node.bl_idname != 'ShaderNodeMath' or node.operation != 'DIVIDE':
        return
    flags = []
    for wire in wires:
        if wire.get('to_node') != index:
            continue
        flag = field_validity(imported, wire)
        if flag is None:
            origin = imported.get(wire.attrib['from_node'])
            if (origin is None or origin[0].label != 'Pass Through'
                    or any(other.get('to_node') == wire.get('from_node') for other in wires)):
                return
        else:
            flags.append(flag)
    denominator = group.nodes.new('FunctionNodeCompare')
    denominator.data_type = 'FLOAT'
    denominator.operation = 'NOT_EQUAL'
    denominator.inputs['Epsilon'].default_value = 0
    denominator.inputs[0].default_value = inputs['divideby'].default_value
    inputs['divideby'] = (inputs['divideby'], denominator.inputs[0])
    valid = denominator.outputs[0]
    for flag in flags:
        both = group.nodes.new('FunctionNodeBooleanMath')
        both.operation = 'AND'
        group.links.new(valid, both.inputs[0])
        group.links.new(flag, both.inputs[1])
        valid = both.outputs[0]
    outputs['@valid'] = valid


def first_valid(group, source, imported, wires):
    ports = {port.attrib['name'].casefold(): port for port in source.findall('portdef')}
    types = {'1': 'BOOLEAN', '2': 'INT', '4': 'FLOAT', '16': 'VECTOR', '16384': 'ROTATION'}
    if set(ports) != {'in1', 'in2'}:
        raise ValueError('Unsupported ICE First Valid port layout')
    code = ports['in1'].get('type')
    if (code not in types or any(port.get('type') != code or port.get('structure') != '1'
                                 for port in ports.values())):
        raise ValueError('Unsupported ICE First Valid port types')
    incoming = {wire.get('to_port', '').casefold(): wire for wire in wires}
    if len(incoming) != len(wires) or set(incoming) not in ({'in1'}, {'in1', 'in2'}):
        raise ValueError('Unsupported ICE First Valid sources')
    validity = field_validity(imported, incoming['in1'])
    fallback_validity = None
    if 'in2' in incoming:
        fallback = imported.get(incoming['in2'].attrib['from_node'])
        fallback_validity = field_validity(imported, incoming['in2'])
        if (fallback_validity is None and (fallback is None or fallback[0].type != 'GROUP'
                or not fallback[0].node_tree.get('openxsi_unconditional_integer_constant'))):
            raise ValueError('ICE First Valid fallback has no mapped validity flag')
    if validity is None:
        raise ValueError('ICE First Valid source has no mapped validity flag')
    params = {item.attrib['name'].casefold(): item.attrib['value'] for item in source.findall('param')}
    node = group.nodes.new('GeometryNodeSwitch')
    node.input_type = types[code]
    node.label = 'First Valid'
    group.links.new(validity, node.inputs['Switch'])
    if code == '16':
        node.inputs['False'].default_value = vector_default(params, 'in2')
    elif code == '16384':
        node.inputs['False'].default_value = rotation_default(params, 'in2')
    else:
        convert = {'1': lambda value: value.lower() == 'true', '2': int, '4': float}[code]
        node.inputs['False'].default_value = convert(params.get('in2', '0'))
    outputs = {'out': node.outputs[0]}
    if fallback_validity is not None:
        either = group.nodes.new('FunctionNodeBooleanMath')
        either.operation = 'OR'
        group.links.new(validity, either.inputs[0])
        group.links.new(fallback_validity, either.inputs[1])
        outputs['@valid'] = either.outputs[0]
    return node, {'in1': node.inputs['True'], 'in2': node.inputs['False']}, outputs


def is_point_id_definition(source, definition):
    if source.get('name') != 'Get Point ID':
        return False
    nodes = [(node.get('index'), node.get('type')) for node in definition.findall('nodes/node')]
    references = [param.get('value') for param in definition.findall("nodes/node/param[@name='reference']")]
    if references != ['.PointPosition', 'Self', 'ID'] or nodes != [
        ('0', 'GetDataNode'), ('1', 'GetDataNode'), ('2', 'FirstValidNode'),
        ('3', 'GetElementIndicesNode'), ('4', 'GetDataNode')
    ]:
        return False
    wires = definition.findall('connections/cnx')
    return len(wires) == 5 and {
        tuple(wire.get(key, '').casefold()
              for key in ('from_node', 'from_port', 'to_node', 'to_port'))
        for wire in wires
    } == {('4', 'value', '2', 'in1'), ('3', 'indices', '2', 'in2'),
          ('0', 'value', '3', 'value'), ('1', 'outname', '0', 'inname'),
          ('1', 'outname', '4', 'inname')}


def build_point_id(group):
    identifier = group.interface.new_socket(name='Point_ID', in_out='OUTPUT',
                                            socket_type='NodeSocketInt').identifier
    scope_identifier = group.interface.new_socket(name='In_Name', in_out='INPUT',
                                                   socket_type='NodeSocketString').identifier
    reference = group.interface.new_socket(name='In_Name_Reference', in_out='INPUT',
                                           socket_type='NodeSocketString')
    reference.default_value = 'Self'
    reference.description = 'Only the geometry being evaluated is supported'
    group_in = group.nodes.new('NodeGroupInput')
    group_out = group.nodes.new('NodeGroupOutput')
    group_in.location = (-740, 80)
    group_out.location = (400, 80)
    attribute = group.nodes.new('GeometryNodeInputNamedAttribute')
    attribute.data_type = 'INT'
    attribute.inputs['Name'].default_value = 'ID'
    attribute.location = (-500, -220)
    index = group.nodes.new('GeometryNodeInputIndex')
    index.location = (-500, -400)
    pick = group.nodes.new('GeometryNodeSwitch')
    pick.input_type = 'INT'
    pick.location = (-120, -220)
    group.links.new(attribute.outputs['Exists'], pick.inputs['Switch'])
    group.links.new(attribute.outputs['Attribute'], pick.inputs['True'])
    group.links.new(index.outputs[0], pick.inputs['False'])

    scope = group.nodes.new('GeometryNodeSwitch')
    scope.input_type = 'STRING'
    scope.location = (-300, 100)
    empty = group.nodes.new('FunctionNodeCompare')
    empty.data_type = 'STRING'
    empty.operation = 'NOT_EQUAL'
    empty.location = (-530, 100)
    string_input = next(socket for socket in empty.inputs if socket.enabled and socket.type == 'STRING')
    group.links.new(group_in.outputs[scope_identifier], string_input)
    group.links.new(empty.outputs['Result'], scope.inputs['Switch'])
    group.links.new(group_in.outputs[scope_identifier], scope.inputs['True'])
    group.links.new(group_in.outputs[reference.identifier], scope.inputs['False'])
    compare = group.nodes.new('FunctionNodeCompare')
    compare.data_type = 'STRING'
    compare.operation = 'EQUAL'
    compare.location = (-65, 100)
    left, right = (socket for socket in compare.inputs if socket.enabled and socket.type == 'STRING')
    right.default_value = 'Self'
    group.links.new(scope.outputs[0], left)
    result = group.nodes.new('GeometryNodeSwitch')
    result.input_type = 'INT'
    result.label = 'Point ID (Self only)'
    result.location = (180, 100)
    result.inputs['False'].default_value = -1
    group.links.new(compare.outputs['Result'], result.inputs['Switch'])
    group.links.new(pick.outputs[0], result.inputs['True'])
    group.links.new(result.outputs[0], group_out.inputs[identifier])


TOPOLOGY_INDEX_FIELDS = {
    'Get Edge Index': ('EdgeIndex', 'Edge_Index', 'EDGE'),
    'Get Polygon Index': ('PolygonIndex', 'Polygon_Index', 'FACE'),
    'Get PolyNode Index': ('NodeIndex', 'PolyNode_Index', 'CORNER'),
    'Get Vertex Index': ('VertexIndex', 'Vertex_Index', 'POINT'),
}


def topology_index_definition(source, definition):
    info = TOPOLOGY_INDEX_FIELDS.get(source.get('name'))
    if info is None:
        return None
    nodes = definition.findall('nodes/node')
    references = {node.find("param[@name='reference']").get('value'): node.get('index')
                  for node in nodes if node.get('type') == 'GetDataNode'
                  and node.find("param[@name='reference']") is not None}
    wires = definition.findall('connections/cnx')
    if (len(nodes) != 2 or set(references) != {'Self', info[0]} or len(wires) != 1
            or wires[0].get('from_node') != references['Self']
            or wires[0].get('to_node') != references[info[0]]
            or wires[0].get('from_port', '').casefold() != 'outname'
            or wires[0].get('to_port', '').casefold() != 'inname'):
        return None
    return info


def build_topology_index(group, info):
    _, output_name, domain = info
    output = group.interface.new_socket(name=output_name, in_out='OUTPUT', socket_type='NodeSocketInt')
    scope = group.interface.new_socket(name='Reference', in_out='INPUT', socket_type='NodeSocketString')
    scope.default_value = 'Self'
    scope.description = 'Index on the geometry being evaluated. External references return -1.'
    group_in = group.nodes.new('NodeGroupInput')
    group_out = group.nodes.new('NodeGroupOutput')
    index = group.nodes.new('GeometryNodeInputIndex')
    field = group.nodes.new('GeometryNodeFieldOnDomain')
    field.data_type = 'INT'
    field.domain = domain
    same = group.nodes.new('FunctionNodeCompare')
    same.data_type = 'STRING'
    same.operation = 'EQUAL'
    left, right = (socket for socket in same.inputs if socket.enabled and socket.type == 'STRING')
    right.default_value = 'Self'
    select = group.nodes.new('GeometryNodeSwitch')
    select.input_type = 'INT'
    select.inputs['False'].default_value = -1
    group.links.new(group_in.outputs[scope.identifier], left)
    group.links.new(index.outputs[0], field.inputs['Value'])
    group.links.new(field.outputs[0], select.inputs['True'])
    group.links.new(same.outputs[0], select.inputs['Switch'])
    group.links.new(select.outputs[0], group_out.inputs[output.identifier])
    group_in.location = (-465, 110)
    same.location = (-260, 110)
    index.location = (-465, -80)
    field.location = (-260, -80)
    select.location = (-30, 60)
    group_out.location = (200, 60)


def build_group(path, document, source, definition, groups, loading, *, key, expected=None):
    if key in loading:
        raise ValueError(f'Cyclic compound dependency: {source.get("name", path.name)}')
    if len(loading) >= 24:
        raise ValueError('Compound dependency nesting exceeds 24 levels')
    if key in groups:
        return groups[key][0]
    identity = source.get('name'), source.get('compoundversion')
    if expected and (expected[0].casefold(), expected[1]) != ((identity[0] or '').casefold(), identity[1]):
        raise ValueError(f'Compound name or version mismatch in {path.name}')
    group = bpy.data.node_groups.new(identity[0] or path.stem, 'GeometryNodeTree')
    groups[key] = group, identity
    topology = topology_index_definition(source, definition)
    if topology is not None:
        build_topology_index(group, topology)
        group['openxsi_xsicompound_source'] = path.name
        return group
    if is_point_id_definition(source, definition):
        build_point_id(group)
        group['openxsi_xsicompound_source'] = path.name
        return group
    loading.add(key)
    try:
        imported = {}
        execute = {}
        deferred_writes = {}
        deferred_valid = {}
        items = definition.findall('nodes/node')
        source_nodes = {item.get('index'): item for item in items}
        source_wires = []
        original_wires = definition.findall('connections/cnx')
        dynamic_sources = {wire.get('to_node') for wire in original_wires}
        dynamic_sources.update(port.get('index') for port in definition.findall('exposed_ports/port')
                               if port.get('portname', '').casefold() in {'reference', 'inname'})
        for wire in original_wires:
            origin = source_nodes[wire.get('from_node')]
            target = source_nodes[wire.get('to_node')]
            ref = origin.find("param[@name='reference']")
            if (origin.get('type') == 'GetDataNode' and ref is not None
                    and ref.get('value', '').casefold() == 'self'
                    and origin.get('index') not in dynamic_sources
                    and wire.get('from_port', '').casefold() == 'outname'
                    and wire.get('to_port', '').casefold() == 'in_name'
                    and is_factory_set_data(path, target)):
                continue
            source_wires.append(wire)
        for item in items:
            index = item.attrib['index']
            if index in imported or index in deferred_writes or index in deferred_valid:
                raise ValueError(f'Duplicate node index {index}')
            if (item.get('type') == 'SetOneDataNode'
                    and item.find("portdef[@name='source'][@type='65535']") is not None):
                deferred_writes[index] = item
            elif item.get('type') == 'FirstValidNode':
                deferred_valid[index] = item
            elif item.get('type') == 'ExecuteNode':
                ports = item.findall('portdef')
                if any(port.get('type') != '4096' or port.get('structure') != '1'
                       for port in ports):
                    raise ValueError('Unsupported ICE Execute port type')
                ordered = sorted(ports, key=lambda port: int(port.attrib['instance']))
                execute[index] = [port.attrib['name'] for port in ordered]
                reroute = group.nodes.new('NodeReroute')
                reroute.label = 'Execute'
                imported[index] = reroute, {}, {}
            else:
                imported[index] = add_node(group, item, path, document, groups, loading)
        for item in items:
            if item.get('type') == 'DivideByScalarNode':
                scalar_division_validity(group, imported, item.attrib['index'], source_wires)
        for index, item in deferred_valid.items():
            incoming = [wire for wire in source_wires if wire.get('to_node') == index]
            imported[index] = first_valid(group, item, imported, incoming)
        write_types = {'VALUE': 'FLOAT', 'INT': 'INT', 'VECTOR': 'FLOAT_VECTOR',
                       'RGBA': 'FLOAT_COLOR', 'BOOLEAN': 'BOOLEAN', 'ROTATION': 'QUATERNION'}
        for index, item in deferred_writes.items():
            wires = [wire for wire in source_wires
                     if wire.get('to_node') == index and wire.get('to_port', '').casefold() == 'source']
            if len(wires) != 1 or wires[0].get('from_node') not in imported:
                raise ValueError('Polymorphic ICE attribute write requires a typed source connection')
            wire = wires[0]
            output = imported[wire.attrib['from_node']][2].get(wire.attrib['from_port'].casefold())
            inferred_type = write_types.get(output.type) if output is not None else None
            if inferred_type is None:
                raise ValueError('Unsupported source type for polymorphic ICE attribute write')
            imported[index] = add_node(group, item, path, document, groups, loading, inferred_type)
        if not imported:
            raise ValueError('The compound has no supported nodes')
        group_in = group.nodes.new('NodeGroupInput')
        group_out = group.nodes.new('NodeGroupOutput')
        group_in.location.x = min(node.location.x for node, _, _ in imported.values()) - 220
        group_out.location.x = max(node.location.x for node, _, _ in imported.values()) + 220
        group_in.location.y = group_out.location.y = next(iter(imported.values()))[0].location.y
        exposed = definition.findall('exposed_ports/port')
        directions = {item.attrib['name']: item.attrib['type']
                      for item in definition.findall('layout/item')
                      if item.get('type') in {'input', 'output'}}
        wires = execution_route(group, group_in, imported, execute,
                                source_wires, exposed, directions)
        for wire in wires:
            _, _, outputs = imported[wire.attrib['from_node']]
            _, inputs, _ = imported[wire.attrib['to_node']]
            output = outputs[wire.attrib['from_port'].casefold()]
            target = inputs[wire.attrib['to_port'].casefold()]
            connect_input(group, output, target)

        for port in exposed:
            if port.get('exposetype') != 'single':
                raise ValueError('Only single exposed ports are supported')
            name = port.attrib['username']
            direction = directions[name]
            _, inputs, outputs = imported[port.attrib['index']]
            name_in_node = port.attrib['portname'].casefold()
            if direction == 'input':
                editor_type = imported[port.attrib['index']][0].type
                if (name_in_node, editor_type) in {('gradient', 'VALTORGB'), ('profile', 'CURVE_FLOAT')}:
                    continue  # Edit the imported ramp or profile inside the compound.
                if name_in_node not in inputs:
                    raise ValueError(f'Unsupported exposed input: {name}')
                target = inputs[name_in_node]
                primary = input_sockets(target)[0]
                socket = group.interface.new_socket(name=name, in_out='INPUT',
                                                    socket_type=SOCKET_TYPES[primary.type])
                if hasattr(primary, 'default_value'):
                    socket.default_value = primary.default_value
                connect_input(group, group_in.outputs[socket.identifier], target)
            else:
                output = outputs[name_in_node]
                socket = group.interface.new_socket(name=name, in_out='OUTPUT',
                                                    socket_type=SOCKET_TYPES[output.type])
                group.links.new(output, group_out.inputs[socket.identifier])
                if '@valid' in outputs:
                    validity = outputs['@valid']
                    group[f'openxsi_validity_{socket.identifier}'] = [validity.node.name, validity.identifier]
        for node, _, _ in imported.values():
            if node.bl_idname == 'GeometryNodeStoreNamedAttribute':
                name = node.inputs['Name']
                if not name.default_value and not name.is_linked:
                    raise ValueError('Dynamic ICE attribute write has no connected reference')
        if not group_out.inputs or not any(socket.is_linked for socket in group_out.inputs):
            raise ValueError('The compound has no supported exposed output')
        group['openxsi_xsicompound_source'] = path.name
        if (len(imported) == 1 and len(exposed) == 1
                and definition.find("nodes/node[@type='IntegerNode']") is not None):
            group['openxsi_unconditional_integer_constant'] = True
        group['openxsi_ice_category'] = source.get('category','')
        group['openxsi_ice_tasks'] = source.get('tasks','')
        import_graph_comments(group, definition)
    finally:
        loading.remove(key)
    return group


def import_graph_comments(group, definition):
    comments = definition.findall('nodes/comment')
    if not comments:
        return
    # Softimage stores graph coordinates with Y increasing down the canvas.
    for node in group.nodes:
        node.location.y = -node.location.y
    for entry in comments:
        message = (entry.text or '').strip()
        if not message:
            continue
        try:
            x, y = (float(entry.get(key, 0)) for key in ('offsetx', 'offsety'))
            width, height = (float(entry.get(key, default))
                             for key, default in (('sizex', 240), ('sizey', 90)))
            packed = int(entry.get('title', '65535'))
            alpha = float(entry.get('background_alpha', '.15'))
        except ValueError:
            continue
        if not all(math.isfinite(v) for v in (x,y,width,height,alpha)):
            continue
        frame = group.nodes.new('NodeFrame')
        frame.label = message
        frame.use_custom_color = True
        frame.color = tuple(((packed >> shift) & 255) / 255 for shift in (0,8,16))
        frame.shrink = False
        frame.location = (x,-y)
        frame.width = max(80.0,width)
        frame['openxsi_comment_height'] = max(36.0,height)
        frame['openxsi_comment_alpha'] = max(0.0,min(.8,alpha))


def import_compound(tree, path):
    groups = {}
    instance = None
    try:
        group = load_group(path.resolve(), groups, set())
        instance = tree.nodes.new('GeometryNodeGroup')
        instance.node_tree = group
    except Exception:
        if instance is not None:
            tree.nodes.remove(instance)
        for group, _ in groups.values():
            bpy.data.node_groups.remove(group)
        raise
    return instance
