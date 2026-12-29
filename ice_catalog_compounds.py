"""Native Geometry Nodes implementations for ICE catalog compounds."""
import bpy


def operation(group, kind, mode, *inputs):
    node = group.nodes.new(kind)
    node.operation = mode
    for socket, value in zip(node.inputs, inputs):
        if isinstance(value, bpy.types.NodeSocket):
            group.links.new(value, socket)
        else:
            socket.default_value = value
    return node


def scalar(group, mode, *inputs):
    return operation(group, 'ShaderNodeMath', mode, *inputs).outputs[0]


def vector(group, mode, *inputs):
    return operation(group, 'ShaderNodeVectorMath', mode, *inputs)


def compare(group, mode, left, right):
    return operation(group, 'FunctionNodeCompare', mode, left, right).outputs['Result']


def integer_compare(group, mode, left, right):
    node = group.nodes.new('FunctionNodeCompare')
    node.data_type = 'INT'
    node.operation = mode
    sockets = (socket for socket in node.inputs if socket.enabled)
    for socket, value in zip(sockets, (left, right), strict=True):
        if isinstance(value, bpy.types.NodeSocket):
            group.links.new(value, socket)
        else:
            socket.default_value = value
    return node.outputs['Result']


def choose(group, kind, condition, when_false, when_true):
    node = group.nodes.new('GeometryNodeSwitch')
    node.input_type = kind
    for name, value in (('Switch', condition), ('False', when_false), ('True', when_true)):
        if isinstance(value, bpy.types.NodeSocket):
            group.links.new(value, node.inputs[name])
        else:
            node.inputs[name].default_value = value
    return node.outputs[0]


def squared_length(group, inputs):
    value = inputs['Vector']
    return (vector(group, 'DOT_PRODUCT', value, value).outputs['Value'],)


def angle_between(group, inputs):
    first, second = inputs['First'], inputs['Second']
    cross = vector(group, 'CROSS_PRODUCT', first, second).outputs['Vector']
    dot = vector(group, 'DOT_PRODUCT', first, second).outputs['Value']
    sine = vector(group, 'LENGTH', cross).outputs['Value']
    angle = scalar(group, 'DEGREES', scalar(group, 'ARCTAN2', sine, dot))
    first_length = vector(group, 'LENGTH', first).outputs['Value']
    second_length = vector(group, 'LENGTH', second).outputs['Value']
    valid = compare(group, 'GREATER_THAN', scalar(group, 'MINIMUM', first_length, second_length), 1e-8)
    return angle, valid


def parallel(group, inputs):
    first = vector(group, 'NORMALIZE', inputs['First']).outputs['Vector']
    second = vector(group, 'NORMALIZE', inputs['Second']).outputs['Vector']
    cross = vector(group, 'CROSS_PRODUCT', first, second).outputs['Vector']
    length = vector(group, 'LENGTH', cross).outputs['Value']
    return (compare(group, 'LESS_EQUAL', length, inputs['Epsilon']),)


def perpendicular(group, inputs):
    dot = vector(group, 'DOT_PRODUCT', inputs['First'], inputs['Second']).outputs['Value']
    return (compare(group, 'LESS_EQUAL', scalar(group, 'ABSOLUTE', dot), inputs['Epsilon']),)


def closest_point(group, inputs, *, segment=False):
    point, start, end = (inputs[name] for name in ('Point', 'Line Point 1', 'Line Point 2'))
    direction = vector(group, 'SUBTRACT', end, start).outputs['Vector']
    displacement = vector(group, 'SUBTRACT', point, start).outputs['Vector']
    length_squared = vector(group, 'DOT_PRODUCT', direction, direction).outputs['Value']
    projection = vector(group, 'DOT_PRODUCT', displacement, direction).outputs['Value']
    factor = scalar(group, 'DIVIDE', projection, length_squared)
    if segment:
        factor = scalar(group, 'MINIMUM', scalar(group, 'MAXIMUM', factor, 0.0), 1.0)
    offset = vector(group, 'SCALE', direction)
    group.links.new(factor, offset.inputs['Scale'])
    result = vector(group, 'ADD', start, offset.outputs['Vector']).outputs['Vector']
    distance = vector(group, 'DISTANCE', point, result).outputs['Value']
    return result, distance, compare(group, 'GREATER_THAN', length_squared, 0.0)


def closest_segment(group, inputs):
    return closest_point(group, inputs, segment=True)


def list_length(group, array):
    length = group.nodes.new('GeometryNodeListLength')
    if array.type in {'INT', 'BOOLEAN', 'VECTOR'}:
        length.data_type = array.type
    group.links.new(array, length.inputs['List'])
    return length.outputs['Length']


def index_list(group, count):
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    return (build_list(group, count, index, 'INT'),)


def indices(group, inputs):
    return index_list(group, list_length(group, inputs['Array']))


def build_indices(group, inputs):
    return index_list(group, inputs['Size'])


def build_list(group, count, value, item_type):
    node = group.nodes.new('GeometryNodeFieldToList')
    node.list_items.new(item_type, 'Value')
    if isinstance(count, bpy.types.NodeSocket):
        group.links.new(count, node.inputs['Count'])
    else:
        node.inputs['Count'].default_value = count
    group.links.new(value, node.inputs['Value'])
    return node.outputs['Value']


def debug_point_transform(group, point, center, rotation):
    rotate = group.nodes.new('FunctionNodeRotateVector')
    group.links.new(point, rotate.inputs['Vector'])
    group.links.new(rotation, rotate.inputs['Rotation'])
    return vector(group, 'ADD', rotate.outputs[0], center).outputs[0]


def debug_shape_rotation(group, inputs):
    axes = group.nodes.new('FunctionNodeAxesToRotation')
    axes.primary_axis = 'X'
    axes.secondary_axis = 'Y'
    group.links.new(inputs['Base Vector'], axes.inputs['Primary Axis'])
    group.links.new(inputs['Axis'], axes.inputs['Secondary Axis'])
    return axes.outputs[0]


def outline_pattern(group, points, index):
    switch = group.nodes.new('GeometryNodeIndexSwitch')
    switch.data_type = 'VECTOR'
    group.links.new(index, switch.inputs['Index'])
    while len(switch.index_switch_items) < len(points):
        switch.index_switch_items.new()
    for number, point in enumerate(points):
        switch.inputs[str(number)].default_value = point
    return switch.outputs[0]


def debug_rectangle(group, inputs, *, square=False):
    corners = ((.5,0,.5),(-.5,0,.5),(-.5,0,-.5),(.5,0,-.5),(.5,0,.5))
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    outline = outline_pattern(group, corners, index)
    if square:
        scaled = vector(group, 'SCALE', outline)
        group.links.new(inputs['Size'], scaled.inputs['Scale'])
        resolution = 5
        point = scaled.outputs[0]
    else:
        center = (0, 0, 0)
        spoke = outline_pattern(group, (center, *corners, center), index)
        show_spoke = inputs['Start and End in Center']
        resolution = choose(group, 'INT', show_spoke, 5, 7)
        point = vector(group, 'MULTIPLY', choose(group, 'VECTOR', show_spoke, outline, spoke),
                       inputs['Dimensions']).outputs[0]
    point = debug_point_transform(group, point, inputs['Center'], debug_shape_rotation(group, inputs))
    return (build_list(group, resolution, point, 'VECTOR'),)


def arc_outline_point(group, angle, radius):
    point = group.nodes.new('ShaderNodeCombineXYZ')
    for channel, operation_name in (('X', 'COSINE'), ('Z', 'SINE')):
        value = scalar(group, 'MULTIPLY', scalar(group, operation_name, angle), radius)
        group.links.new(value, point.inputs[channel])
    return point.outputs[0]


def debug_circle(group, inputs):
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    segments = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', inputs['Num Segments'], 1).outputs[0]
    pie = inputs['Build Pie Sides']
    arc_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, pie).outputs[0]
    fraction = scalar(group, 'DIVIDE', arc_index, segments)
    angle = scalar(group, 'MULTIPLY', fraction, scalar(group, 'RADIANS', inputs['Angle']))
    point = arc_outline_point(group, angle, inputs['Radius'])
    arc_range = and_fields(group, integer_compare(group, 'GREATER_EQUAL', arc_index, 0),
                           integer_compare(group, 'LESS_EQUAL', arc_index, segments))
    point = choose(group, 'VECTOR', arc_range, (0,0,0), point)
    point = debug_point_transform(group, point, inputs['Center'], debug_shape_rotation(group, inputs))
    count = operation(group, 'FunctionNodeIntegerMath', 'ADD', segments,
                      choose(group, 'INT', pie, 1, 3)).outputs[0]
    return (build_list(group, count, point, 'VECTOR'),)


def debug_cross(group, inputs):
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    points = [(0,0,0)]
    for axis in range(3):
        for sign in (.5, -.5):
            points.extend((tuple(sign if channel == axis else 0 for channel in range(3)), (0,0,0)))
    point = vector(group, 'MULTIPLY', outline_pattern(group, points, index), inputs['Dimensions']).outputs[0]
    point = debug_point_transform(group, point, inputs['Position'], inputs['Orientation'])
    return (build_list(group, len(points), point, 'VECTOR'),)


def debug_capsule(group, inputs):
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    segments = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', inputs['Num Segments'], 1).outputs[0]
    cap_count = operation(group, 'FunctionNodeIntegerMath', 'ADD', segments, 1).outputs[0]
    closing_index = operation(group, 'FunctionNodeIntegerMath', 'MULTIPLY', cap_count, 2).outputs[0]
    count = operation(group, 'FunctionNodeIntegerMath', 'ADD', closing_index, 1).outputs[0]
    second = integer_compare(group, 'GREATER_EQUAL', index, cap_count)
    closing = integer_compare(group, 'EQUAL', index, closing_index)
    cap_index = operation(group, 'FunctionNodeIntegerMath', 'MODULO', index, cap_count).outputs[0]
    angle = scalar(group, 'MULTIPLY', scalar(group, 'DIVIDE', cap_index, segments), 3.141592653589793)
    angle = scalar(group, 'ADD', angle, choose(group, 'FLOAT', second, 0, 3.141592653589793))
    angle = choose(group, 'FLOAT', closing, angle, 0)
    point = arc_outline_point(group, angle, inputs['Radius'])
    offset = group.nodes.new('ShaderNodeCombineXYZ')
    lower = and_fields(group, second, integer_compare(group, 'LESS_THAN', index, closing_index))
    half_height = scalar(group, 'MULTIPLY', inputs['Height'], choose(group, 'FLOAT', lower, .5, -.5))
    group.links.new(half_height, offset.inputs['Z'])
    point = vector(group, 'ADD', point, offset.outputs[0]).outputs[0]
    return (build_list(group, count, point, 'VECTOR'),)


def display_debug_geometry(group, inputs, *, line=False):
    mesh = group.nodes.new('GeometryNodeMeshLine')
    if line:
        points = inputs['Point Array']
        count = list_length(group, points)
        group.links.new(count, mesh.inputs['Count'])
        index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
        position = list_item(group, points, index, 'VECTOR')
        visible = and_fields(group, inputs['Display'], integer_compare(group, 'GREATER_THAN', count, 1))
    else:
        mesh.inputs['Count'].default_value = 1
        position = inputs['Point']
        visible = inputs['Display']
    place = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(mesh.outputs['Mesh'], place.inputs['Geometry'])
    group.links.new(position, place.inputs['Position'])
    colored = store_point_attribute(group, place.outputs[0], 'ice_debug_color', 'FLOAT_COLOR',
                                    inputs['Select Color'])
    display = group.nodes.new('GeometryNodeSwitch')
    display.input_type = 'GEOMETRY'
    group.links.new(visible, display.inputs['Switch'])
    group.links.new(colored, display.inputs['True'])
    join = group.nodes.new('GeometryNodeJoinGeometry')
    group.links.new(inputs['Execute'], join.inputs['Geometry'])
    group.links.new(display.outputs[0], join.inputs['Geometry'])
    return display.outputs[0], join.outputs[0]


def display_debug_grid(group, inputs):
    grid = group.nodes.new('GeometryNodeMeshGrid')
    resolution = operation(group, 'FunctionNodeIntegerMath', 'ADD', inputs['Grid Count'], 1).outputs[0]
    for axis in 'XY':
        group.links.new(resolution, grid.inputs[f'Vertices {axis}'])
        group.links.new(inputs['Grid Size'], grid.inputs[f'Size {axis}'])
    wire = group.nodes.new('GeometryNodeDeleteGeometry')
    wire.domain = 'FACE'
    wire.mode = 'ONLY_FACE'
    group.links.new(grid.outputs['Mesh'], wire.inputs['Geometry'])
    place = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(wire.outputs['Geometry'], place.inputs['Geometry'])
    group.links.new(inputs['Grid Position'], place.inputs['Offset'])
    preview = group.nodes.new('GeometryNodeSwitch')
    preview.input_type = 'GEOMETRY'
    group.links.new(inputs['Display Grid'], preview.inputs['Switch'])
    group.links.new(place.outputs['Geometry'], preview.inputs['True'])
    join = group.nodes.new('GeometryNodeJoinGeometry')
    group.links.new(inputs['Geometry'], join.inputs['Geometry'])
    group.links.new(preview.outputs[0], join.inputs['Geometry'])
    return (join.outputs[0],)


def evaluate_execute_branch(group, closure, geometry, *, condition=False):
    node = group.nodes.new('NodeEvaluateClosure')
    node.input_items.new('GEOMETRY', 'Geometry')
    node.output_items.new('BOOLEAN' if condition else 'GEOMETRY', 'Continue' if condition else 'Geometry')
    group.links.new(closure, node.inputs['Closure'])
    group.links.new(geometry, node.inputs['Geometry'])
    return node.outputs[0]


def repeat_execute(group, inputs, *, counted=False, conditional=False):
    output = group.nodes.new('GeometryNodeRepeatOutput')
    repeat = group.nodes.new('GeometryNodeRepeatInput')
    repeat.pair_with_output(output)
    group.links.new(inputs['Max Repeat' if conditional else 'Num Iterations'], repeat.inputs['Iterations'])
    group.links.new(inputs['Geometry'], repeat.inputs['Geometry'])
    current = repeat.outputs['Geometry']
    branch_geometry = current
    if counted:
        counter = group.nodes.new('GeometryNodeStoreNamedAttribute')
        counter.data_type = 'INT'
        group.links.new(current, counter.inputs['Geometry'])
        group.links.new(inputs['Reference'], counter.inputs['Name'])
        group.links.new(repeat.outputs['Iteration'], counter.inputs['Value'])
        branch_geometry = counter.outputs['Geometry']
    updated = evaluate_execute_branch(group, inputs['Execute Each Iteration'], branch_geometry)
    if conditional:
        output.repeat_items.new('BOOLEAN', 'Running')
        repeat.inputs['Running'].default_value = True
        condition = evaluate_execute_branch(group, inputs['Condition'], branch_geometry, condition=True)
        running = choose(group, 'BOOLEAN', repeat.outputs['Running'], False, condition)
        group.links.new(running, output.inputs['Running'])
        updated = choose(group, 'GEOMETRY', running, current, updated)
    group.links.new(updated, output.inputs['Geometry'])
    return (output.outputs['Geometry'],)


def execute_once(group, inputs):
    available = choose(group, 'BOOLEAN', inputs['Has Executed'], inputs['Enable'], False)
    run = choose(group, 'BOOLEAN', inputs['Reset'], available, False)
    changed = evaluate_execute_branch(group, inputs['Port1'], inputs['Geometry'])
    result = choose(group, 'GEOMETRY', run, inputs['Geometry'], changed)
    done = choose(group, 'BOOLEAN', run, inputs['Has Executed'], True)
    return result, choose(group, 'BOOLEAN', inputs['Reset'], done, False)


def reverse(group, inputs):
    array = inputs['Array']
    count = list_length(group, array)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    last = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', count, 1).outputs[0]
    reverse_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', last, index).outputs[0]
    return (build_list(group, count, list_item(group, array, reverse_index), 'FLOAT'),)


def list_item(group, array, index, socket_type='FLOAT'):
    sample = group.nodes.new('GeometryNodeListGetItem')
    sample.socket_type = socket_type
    group.links.new(array, sample.inputs['List'])
    if isinstance(index, bpy.types.NodeSocket):
        group.links.new(index, sample.inputs['Index'])
    else:
        sample.inputs['Index'].default_value = index
    return sample.outputs['Value']


def remove_item(group, array, index):
    position = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    match = integer_compare(group, 'EQUAL', position, index)
    split = group.nodes.new('GeometryNodeFilterList')
    group.links.new(array, split.inputs['List'])
    group.links.new(match, split.inputs['Selection'])
    return list_item(group, array, index), split.outputs['Inverted']


def remove(group, inputs):
    return remove_item(group, inputs['Array'], inputs['Index'])


def pop(group, inputs):
    array = inputs['Array']
    last = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', list_length(group, array), 1)
    return remove_item(group, array, last.outputs[0])


def subarray(group, inputs):
    array, start, end = (inputs[name] for name in ('Array', 'Start Index', 'End Index'))
    last = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', list_length(group, array), 1)
    negative_end = integer_compare(group, 'LESS_THAN', end, 0)
    stop = choose(group, 'INT', negative_end, end, last.outputs[0])
    count = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', stop, start)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    offset = operation(group, 'FunctionNodeIntegerMath', 'ADD', index, start)
    return (build_list(group, count.outputs[0], list_item(group, array, offset.outputs[0]), 'FLOAT'),)


def resize_array(group, inputs):
    array = inputs['Array']
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    outside = integer_compare(group, 'GREATER_EQUAL', index, list_length(group, array))
    value = choose(group, 'FLOAT', outside, list_item(group, array, index), inputs['Value'])
    return (build_list(group, inputs['Size'], value, 'FLOAT'),)


def set_array(group, inputs):
    array = inputs['Array']
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    match = integer_compare(group, 'EQUAL', index, inputs['Index'])
    value = choose(group, 'FLOAT', match, list_item(group, array, index), inputs['Value'])
    return (build_list(group, list_length(group, array), value, 'FLOAT'),)


def insert_item(group, array, count, insertion, new_value):
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    match = integer_compare(group, 'EQUAL', index, insertion)
    after = integer_compare(group, 'GREATER_THAN', index, insertion)
    previous = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, 1).outputs[0]
    old_index = choose(group, 'INT', after, index, previous)
    value = choose(group, 'FLOAT', match, list_item(group, array, old_index), new_value)
    valid = operation(group, 'FunctionNodeBooleanMath', 'AND',
                      integer_compare(group, 'GREATER_EQUAL', insertion, 0),
                      integer_compare(group, 'LESS_EQUAL', insertion, count)).outputs[0]
    new_count = operation(group, 'FunctionNodeIntegerMath', 'ADD', count, 1).outputs[0]
    return (choose(group, 'FLOAT', valid, array, build_list(group, new_count, value, 'FLOAT')),)


def insert_array(group, inputs):
    array = inputs['Array']
    return insert_item(group, array, list_length(group, array), inputs['Index'], inputs['Value'])


def push_array(group, inputs):
    array = inputs['Array']
    count = list_length(group, array)
    return insert_item(group, array, count, count, inputs['Value'])


def list_statistic(group, inputs, output):
    array = inputs['Array']
    points = group.nodes.new('GeometryNodePoints')
    group.links.new(list_length(group, array), points.inputs['Count'])
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    stat = group.nodes.new('GeometryNodeAttributeStatistic')
    group.links.new(points.outputs['Points'], stat.inputs['Geometry'])
    group.links.new(list_item(group, array, index), stat.inputs['Attribute'])
    return (stat.outputs[output],)


def array_product(group, inputs):
    array = inputs['Array']
    start = group.nodes.new('GeometryNodeRepeatInput')
    end = group.nodes.new('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    end.repeat_items.clear()
    end.repeat_items.new('FLOAT', 'Product')
    start.inputs['Product'].default_value = 1.0
    group.links.new(list_length(group, array), start.inputs['Iterations'])
    item = list_item(group, array, start.outputs['Iteration'])
    product = scalar(group, 'MULTIPLY', start.outputs['Product'], item)
    group.links.new(product, end.inputs['Product'])
    return (end.outputs['Product'],)


def sort_array(group, inputs):
    array = inputs['Array']
    sort = group.nodes.new('GeometryNodeSortList')
    group.links.new(array, sort.inputs['List'])
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    value = list_item(group, array, index)
    weight = choose(group, 'FLOAT', inputs['Ascending'], scalar(group, 'MULTIPLY', value, -1.0), value)
    group.links.new(weight, sort.inputs['Sort Weight'])
    return (sort.outputs['List'],)


def linearly_interpolated_array(group, inputs):
    size, start, end = (inputs[name] for name in ('Size', 'Start', 'End'))
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    last = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', size, 1).outputs[0]
    multiple = integer_compare(group, 'GREATER_THAN', size, 1)
    factor = choose(group, 'FLOAT', multiple, 0.5, scalar(group, 'DIVIDE', index, last))
    span = scalar(group, 'SUBTRACT', end, start)
    value = scalar(group, 'ADD', start, scalar(group, 'MULTIPLY', span, factor))
    return build_list(group, size, value, 'FLOAT'), multiple


def matching_indices(group, array, value, epsilon):
    count = list_length(group, array)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    element = list_item(group, array, index)
    difference = scalar(group, 'ABSOLUTE', scalar(group, 'SUBTRACT', element, value))
    match = compare(group, 'LESS_EQUAL', difference, epsilon)
    filtered = group.nodes.new('GeometryNodeFilterList')
    filtered.socket_type = 'INT'
    group.links.new(build_list(group, count, index, 'INT'), filtered.inputs['List'])
    group.links.new(match, filtered.inputs['Selection'])
    result = filtered.outputs['Selection']
    found = integer_compare(group, 'GREATER_THAN', list_length(group, result), 0)
    first = choose(group, 'INT', found, -1, list_item(group, result, 0, 'INT'))
    return found, first, result


def find_in_array(group, inputs):
    return matching_indices(group, inputs['Array'], inputs['Value'], inputs['Epsilon'])


def array_extreme(group, inputs, statistic):
    value, = list_statistic(group, inputs, statistic)
    _, index, _ = matching_indices(group, inputs['Array'], value, 0.0)
    return index, value


def in_range(group, inputs):
    lower = compare(group, 'GREATER_EQUAL', inputs['Value'], inputs['Min'])
    upper = compare(group, 'LESS_EQUAL', inputs['Value'], inputs['Max'])
    return (operation(group, 'FunctionNodeBooleanMath', 'AND', lower, upper).outputs[0],)


def closest_in_array(group, inputs):
    array = inputs['Array']
    count = list_length(group, array)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    sort = group.nodes.new('GeometryNodeSortList')
    sort.socket_type = 'INT'
    group.links.new(build_list(group, count, index, 'INT'), sort.inputs['List'])
    difference = scalar(group, 'SUBTRACT', list_item(group, array, index), inputs['Value'])
    group.links.new(scalar(group, 'ABSOLUTE', difference), sort.inputs['Sort Weight'])
    closest = list_item(group, sort.outputs['List'], 0, 'INT')
    valid = integer_compare(group, 'GREATER_THAN', count, 0)
    return list_item(group, array, closest), choose(group, 'INT', valid, -1, closest)


def singular_matrix(group, inputs):
    node = group.nodes.new('FunctionNodeMatrixDeterminant')
    group.links.new(inputs['Matrix'], node.inputs[0])
    determinant = scalar(group, 'ABSOLUTE', node.outputs[0])
    return (compare(group, 'LESS_EQUAL', determinant, 0.0),)


def color_brightness(group, inputs):
    separate = group.nodes.new('FunctionNodeSeparateColor')
    group.links.new(inputs['Color'], separate.inputs['Color'])
    weights = ('Red Weight', 'Green Weight', 'Blue Weight')
    channels = tuple(separate.outputs)[:3]
    weighted = [scalar(group, 'MULTIPLY', channel, inputs[weight])
                for channel, weight in zip(channels, weights, strict=True)]
    total_weight = scalar(group, 'ADD', scalar(group, 'ADD', inputs[weights[0]], inputs[weights[1]]),
                          inputs[weights[2]])
    total_color = scalar(group, 'ADD', scalar(group, 'ADD', *weighted[:2]), weighted[2])
    return scalar(group, 'DIVIDE', total_color, total_weight), separate.outputs['Alpha']


def color_grayscale(group, inputs):
    brightness, alpha = color_brightness(group, inputs)
    combine = group.nodes.new('FunctionNodeCombineColor')
    for channel in tuple(combine.inputs)[:3]:
        group.links.new(brightness, channel)
    group.links.new(alpha, combine.inputs['Alpha'])
    return (combine.outputs['Color'],)


def color_arithmetic(group, inputs, mode):
    first = group.nodes.new('FunctionNodeSeparateColor')
    group.links.new(inputs['First'], first.inputs['Color'])
    if mode == 'MULTIPLY':
        operands = (inputs['Factor'],) * 4
    else:
        second = group.nodes.new('FunctionNodeSeparateColor')
        group.links.new(inputs['Second'], second.inputs['Color'])
        operands = tuple(second.outputs)
    clamp_mode = inputs['Clamp Mode']
    positive = integer_compare(group, 'LESS_EQUAL', clamp_mode, 1)
    unit = integer_compare(group, 'EQUAL', clamp_mode, 0)
    combine = group.nodes.new('FunctionNodeCombineColor')
    for index, (left, right) in enumerate(zip(first.outputs, operands, strict=True)):
        value = scalar(group, mode, left, right)
        value = choose(group, 'FLOAT', positive, value, scalar(group, 'MAXIMUM', value, 0.0))
        value = choose(group, 'FLOAT', unit, value, scalar(group, 'MINIMUM', value, 1.0))
        if index == 3:
            value = choose(group, 'FLOAT', inputs['Alpha'], left, value)
        group.links.new(value, combine.inputs[index])
    return (combine.outputs['Color'],)


def build_array_from_set(group, inputs):
    geometry = inputs['Geometry']
    size = group.nodes.new('GeometryNodeAttributeDomainSize')
    group.links.new(geometry, size.inputs['Geometry'])
    sample = group.nodes.new('GeometryNodeSampleIndex')
    group.links.new(geometry, sample.inputs['Geometry'])
    group.links.new(inputs['Value'], sample.inputs['Value'])
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    group.links.new(index, sample.inputs['Index'])
    return (build_list(group, size.outputs['Point Count'], sample.outputs['Value'], 'FLOAT'),)


def compose_xy(group, inputs):
    node = group.nodes.new('ShaderNodeCombineXYZ')
    for axis in ('X', 'Y'):
        group.links.new(inputs[axis], node.inputs[axis])
    return (node.outputs['Vector'],)


def separate_xy(group, inputs):
    node = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(inputs['Vector'], node.inputs['Vector'])
    return node.outputs['X'], node.outputs['Y']


def frame_duration(group, _inputs):
    from ice_compound_import import frame_step

    return (frame_step(group).outputs[0],)


def simulation_duration(group, inputs):
    duration = inputs['Delta Time']
    provided = compare(group, 'GREATER_THAN', duration, 0.0)
    return (choose(group, 'FLOAT', provided, frame_duration(group, inputs)[0], duration),)


def point_filter(group, inputs):
    node = group.nodes.new('GeometryNodeSeparateGeometry')
    node.domain = 'POINT'
    group.links.new(inputs['Value'], node.inputs['Geometry'])
    group.links.new(inputs['Keep'], node.inputs['Selection'])
    return (node.outputs['Selection'],)


def scalar_case(group, inputs):
    index = inputs['Condition']
    switch = group.nodes.new('GeometryNodeIndexSwitch')
    switch.data_type = 'FLOAT'
    group.links.new(index, switch.inputs['Index'])
    for case in ('0', '1'):
        group.links.new(inputs['Case '+case], switch.inputs[case])
    above = integer_compare(group, 'GREATER_EQUAL', index, 0)
    below = integer_compare(group, 'LESS_THAN', index, 2)
    valid = operation(group, 'FunctionNodeBooleanMath', 'AND', above, below).outputs[0]
    return (choose(group, 'FLOAT', valid, inputs['Default'], switch.outputs[0]),)


def vector_matrix(group, inputs):
    node = group.nodes.new('FunctionNodeTransformPoint')
    group.links.new(inputs['Vector'], node.inputs['Vector'])
    group.links.new(inputs['Matrix'], node.inputs['Transform'])
    return (node.outputs['Vector'],)


def matrix_component(row, column):
    return f'Column {column} Row {row}'


def matrix_from_vectors(group, inputs):
    combine = group.nodes.new('FunctionNodeCombineMatrix')
    for index in range(1, 4):
        separate = group.nodes.new('ShaderNodeSeparateXYZ')
        group.links.new(inputs[f'Vector {index}'], separate.inputs[0])
        for component, axis in enumerate('XYZ', 1):
            group.links.new(separate.outputs[axis], combine.inputs[matrix_component(component, index)])
    transpose = group.nodes.new('FunctionNodeTransposeMatrix')
    group.links.new(combine.outputs[0], transpose.inputs[0])
    basis = choose(group, 'MATRIX', inputs['Rows'], combine.outputs[0], transpose.outputs[0])
    if 'Translation' not in inputs:
        return (basis,)
    # Replace only the translation column. Decomposition would lose shear.
    separate = group.nodes.new('FunctionNodeSeparateMatrix')
    group.links.new(basis, separate.inputs[0])
    translated = group.nodes.new('FunctionNodeCombineMatrix')
    xyz = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(inputs['Translation'], xyz.inputs[0])
    for row in range(1, 5):
        for column in range(1, 5):
            label = matrix_component(row, column)
            value = xyz.outputs[row-1] if column == 4 and row < 4 else separate.outputs[label]
            group.links.new(value, translated.inputs[label])
    return (translated.outputs[0],)


def vectors_from_matrix(group, inputs):
    separate = group.nodes.new('FunctionNodeSeparateMatrix')
    group.links.new(inputs['Matrix'], separate.inputs[0])
    vectors = []
    for index in range(1, 5):
        combine = group.nodes.new('ShaderNodeCombineXYZ')
        for component in range(1, 4):
            column = separate.outputs[matrix_component(component, index)]
            component_value = (choose(group, 'FLOAT', inputs['Rows'], column,
                                      separate.outputs[matrix_component(index, component)])
                               if index < 4 else column)
            group.links.new(component_value, combine.inputs[component-1])
        vectors.append(combine.outputs[0])
    return tuple(vectors)


def basis_from_matrix(group, inputs):
    return vectors_from_matrix(group, inputs)[:3]


def basis_matrix(group, inputs):
    combine = group.nodes.new('FunctionNodeCombineMatrix')
    for row in range(1, 4):
        for column in range(1, 4):
            group.links.new(inputs[f'M{row}{column}'], combine.inputs[matrix_component(row, column)])
    return (combine.outputs[0],)


def set_or(group, inputs):
    statistic = group.nodes.new('GeometryNodeAttributeStatistic')
    group.links.new(inputs['Geometry'], statistic.inputs['Geometry'])
    group.links.new(inputs['Value'], statistic.inputs['Attribute'])
    return (compare(group, 'GREATER_THAN', statistic.outputs['Sum'], 0.0),)


def pack_four(group, values):
    node = group.nodes.new('FunctionNodeCombineColor')
    for value, socket in zip(values, node.inputs, strict=True):
        group.links.new(value, socket)
    return node.outputs['Color']


def unpack_four(group, value):
    node = group.nodes.new('FunctionNodeSeparateColor')
    group.links.new(value, node.inputs['Color'])
    return tuple(node.outputs)


def vector_three_to_four(group, inputs):
    separate = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(inputs['In'], separate.inputs[0])
    return (pack_four(group, (*separate.outputs, inputs['W'])),)


def vector_four_to_three(group, inputs):
    *xyz, w = unpack_four(group, inputs['In'])
    combine = group.nodes.new('ShaderNodeCombineXYZ')
    for value, socket in zip(xyz, combine.inputs, strict=True):
        group.links.new(value, socket)
    return combine.outputs['Vector'], w


def matrix_from_four_vectors(group, inputs):
    combine = group.nodes.new('FunctionNodeCombineMatrix')
    for column in range(1,5):
        for row, value in enumerate(unpack_four(group, inputs[f'Vector {column}']),1):
            group.links.new(value, combine.inputs[matrix_component(row,column)])
    transpose = group.nodes.new('FunctionNodeTransposeMatrix')
    group.links.new(combine.outputs[0], transpose.inputs[0])
    return (choose(group,'MATRIX',inputs['Rows'],combine.outputs[0],transpose.outputs[0]),)


def four_vectors_from_matrix(group, inputs):
    separate = group.nodes.new('FunctionNodeSeparateMatrix')
    group.links.new(inputs['Matrix'],separate.inputs[0])
    return tuple(pack_four(group, (
        choose(group,'FLOAT',inputs['Rows'],separate.outputs[matrix_component(row,column)],
               separate.outputs[matrix_component(column,row)])
        for row in range(1,5))) for column in range(1,5))


def quaternion_to_rotation(group, packed):
    node = group.nodes.new('FunctionNodeQuaternionToRotation')
    for axis, value in zip('XYZW', unpack_four(group, packed), strict=True):
        group.links.new(value, node.inputs[axis])
    return node.outputs['Rotation']


def rotation_components(group, rotation):
    node = group.nodes.new('FunctionNodeRotationToQuaternion')
    group.links.new(rotation, node.inputs['Rotation'])
    return tuple(node.outputs[axis] for axis in 'XYZW')


def pack_rotation(group, rotation):
    return pack_four(group, rotation_components(group, rotation))


def from_axis_angle(group, axis, angle):
    node = group.nodes.new('FunctionNodeAxisAngleToRotation')
    group.links.new(axis, node.inputs['Axis'])
    group.links.new(scalar(group, 'RADIANS', angle), node.inputs['Angle'])
    return node.outputs['Rotation']


def to_axis_angle(group, rotation):
    node = group.nodes.new('FunctionNodeRotationToAxisAngle')
    group.links.new(rotation, node.inputs['Rotation'])
    return node.outputs['Axis'], scalar(group, 'DEGREES', node.outputs['Angle'])


def axis_angle_quaternion(group, inputs):
    return (pack_rotation(group, from_axis_angle(group, inputs['Axis'], inputs['Angle'])),)


def quaternion_axis_angle(group, inputs):
    return to_axis_angle(group, quaternion_to_rotation(group, inputs['Quaternion']))


def scalar_rotation(group, inputs):
    axis = group.nodes.new('ShaderNodeCombineXYZ')
    for component in 'XYZ':
        group.links.new(inputs[component], axis.inputs[component])
    return (from_axis_angle(group, axis.outputs[0], inputs['Angle']),)


def rotation_scalar(group, inputs):
    axis, angle = to_axis_angle(group, inputs['Rotation'])
    separate = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(axis, separate.inputs[0])
    return *separate.outputs, angle


def euler_quaternion(group, inputs):
    node = group.nodes.new('FunctionNodeEulerToRotation')
    radians = vector(group, 'SCALE', inputs['Rotation XYZ'])
    radians.inputs['Scale'].default_value = 0.017453292519943295
    group.links.new(radians.outputs['Vector'], node.inputs[0])
    return (pack_rotation(group, node.outputs[0]),)


def quaternion_euler(group, inputs):
    node = group.nodes.new('FunctionNodeRotationToEuler')
    group.links.new(quaternion_to_rotation(group, inputs['Quaternion']), node.inputs[0])
    degrees = vector(group, 'SCALE', node.outputs[0])
    degrees.inputs['Scale'].default_value = 57.29577951308232
    return (degrees.outputs['Vector'],)


def interpolate_quaternion(group, inputs):
    mix = group.nodes.new('ShaderNodeMix')
    mix.data_type = 'ROTATION'
    mix.clamp_factor = False
    blend = inputs['Blend']
    clamped = scalar(group, 'MINIMUM', scalar(group, 'MAXIMUM', blend, 0.0), 1.0)
    factor, first, second = (socket for socket in mix.inputs if socket.enabled)
    group.links.new(choose(group,'FLOAT',inputs['Clamp'],blend,clamped), factor)
    group.links.new(quaternion_to_rotation(group, inputs['First']), first)
    group.links.new(quaternion_to_rotation(group, inputs['Second']), second)
    return (pack_rotation(group, next(socket for socket in mix.outputs if socket.enabled)),)


def increment_rotation(group, inputs, rotation, *, limit=None):
    rotated = group.nodes.new('FunctionNodeRotateVector')
    group.links.new(inputs['Local Vector'], rotated.inputs['Vector'])
    group.links.new(rotation, rotated.inputs['Rotation'])
    source = vector(group, 'NORMALIZE', rotated.outputs[0]).outputs['Vector']
    target = vector(group, 'NORMALIZE', inputs['To Vector']).outputs['Vector']
    cross = vector(group, 'CROSS_PRODUCT', source, target).outputs['Vector']
    dot = vector(group, 'DOT_PRODUCT', source, target).outputs['Value']
    angle = scalar(group, 'ARCCOSINE', scalar(group, 'MINIMUM', scalar(group, 'MAXIMUM', dot, -1), 1))
    antiparallel = compare(group, 'LESS_THAN', dot, -.999999)
    fallback, _ = orthogonal_basis(group, {'Vector': source})
    axis = choose(group, 'VECTOR', antiparallel, cross, fallback)
    source_valid = compare(group, 'GREATER_THAN', vector(group, 'LENGTH', source).outputs['Value'], 0)
    target_valid = compare(group, 'GREATER_THAN', vector(group, 'LENGTH', target).outputs['Value'], 0)
    valid = operation(group, 'FunctionNodeBooleanMath', 'AND', source_valid, target_valid).outputs[0]
    weighted = scalar(group, 'MULTIPLY', angle, inputs['Weight'])
    if limit is not None:
        enabled, maximum = limit
        capped = scalar(group, 'MINIMUM', scalar(group, 'ABSOLUTE', weighted), maximum)
        capped = scalar(group, 'MULTIPLY', capped, scalar(group, 'SIGN', weighted))
        weighted = choose(group, 'FLOAT', enabled, weighted, capped)
    delta = group.nodes.new('FunctionNodeAxisAngleToRotation')
    group.links.new(axis, delta.inputs['Axis'])
    group.links.new(choose(group, 'FLOAT', valid, 0, weighted), delta.inputs['Angle'])
    result = group.nodes.new('FunctionNodeRotateRotation')
    result.rotation_space = 'GLOBAL'
    group.links.new(rotation, result.inputs['Rotation'])
    group.links.new(delta.outputs[0], result.inputs['Rotate By'])
    return result.outputs[0]


def resolve_frame_path(group, inputs):
    frame = group.nodes.new('GeometryNodeInputSceneTime').outputs['Frame']
    path = inputs['Value']
    for width in range(9):
        number = group.nodes.new('FunctionNodeValueToString')
        number.data_type = 'INT'
        group.links.new(frame, number.inputs['Value'])
        if width:
            number.inputs['Padding'].default_value = width
        else:
            group.links.new(inputs['Padding'], number.inputs['Padding'])
        replace = group.nodes.new('FunctionNodeReplaceString')
        replace.inputs['Find'].default_value = f'[Frame #{width}]' if width else '[Frame]'
        group.links.new(path, replace.inputs['String'])
        group.links.new(number.outputs[0], replace.inputs['Replace'])
        path = replace.outputs[0]
    return (path,)


def merge_topology_array(group, inputs):
    realize = group.nodes.new('GeometryNodeRealizeInstances')
    group.links.new(inputs['Topo'], realize.inputs['Geometry'])
    return (realize.outputs['Geometry'],)



def weighted_quaternions(group, inputs):
    values, weights = inputs['Quaternion Array'], inputs['Weights Array']
    count = operation(group, 'FunctionNodeIntegerMath', 'MINIMUM',
                      list_length(group, values), list_length(group, weights)).outputs[0]
    start = group.nodes.new('GeometryNodeRepeatInput')
    end = group.nodes.new('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    end.repeat_items.clear()
    for component in 'XYZW':
        end.repeat_items.new('FLOAT', component)
        start.inputs[component].default_value = 0.0
    group.links.new(count, start.inputs['Iterations'])
    index = start.outputs['Iteration']
    sample = unpack_four(group, list_item(group, values, index, 'RGBA'))
    weight = list_item(group, weights, index)
    for name, component in zip('XYZW', sample, strict=True):
        group.links.new(scalar(group, 'MULTIPLY_ADD', component, weight, start.outputs[name]),
                        end.inputs[name])
    return (pack_four(group, (end.outputs[name] for name in 'XYZW')),)



def die(group, inputs):
    attribute = group.nodes.new('GeometryNodeInputNamedAttribute')
    attribute.data_type = 'FLOAT'
    attribute.inputs['Name'].default_value = 'Age'
    expired = compare(group, 'GREATER_EQUAL', attribute.outputs['Attribute'], inputs['Age Limit'])
    condition = operation(group, 'FunctionNodeBooleanMath', 'AND', expired, attribute.outputs['Exists'])
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    group.links.new(inputs['Geometry'], delete.inputs['Geometry'])
    group.links.new(condition.outputs[0], delete.inputs['Selection'])
    group['openxsi_ice_attribute_write'] = True
    return (delete.outputs['Geometry'],)


def clone_point(group, inputs):
    duplicate = group.nodes.new('GeometryNodeDuplicateElements')
    duplicate.domain = 'POINT'
    group.links.new(inputs['Geometry'], duplicate.inputs['Geometry'])
    group.links.new(inputs['Enable'], duplicate.inputs['Selection'])
    duplicate.inputs['Amount'].default_value = 1
    join = group.nodes.new('GeometryNodeJoinGeometry')
    group.links.new(inputs['Geometry'], join.inputs['Geometry'])
    group.links.new(duplicate.outputs['Geometry'], join.inputs['Geometry'])
    group['openxsi_ice_attribute_write'] = True
    return (join.outputs['Geometry'],)


def boolean_list_reduce(group, inputs):
    values = inputs['Values']
    all_values = inputs['And']
    start = group.nodes.new('GeometryNodeRepeatInput')
    end = group.nodes.new('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    end.repeat_items.clear()
    end.repeat_items.new('BOOLEAN', 'Result')
    group.links.new(all_values, start.inputs['Result'])
    group.links.new(list_length(group, values), start.inputs['Iterations'])
    value = list_item(group, values, start.outputs['Iteration'], 'BOOLEAN')
    and_result = operation(group, 'FunctionNodeBooleanMath', 'AND', start.outputs['Result'], value).outputs[0]
    or_result = operation(group, 'FunctionNodeBooleanMath', 'OR', start.outputs['Result'], value).outputs[0]
    group.links.new(choose(group, 'BOOLEAN', all_values, or_result, and_result), end.inputs['Result'])
    return (end.outputs['Result'],)


def set_flags(group, inputs):
    flags = inputs['Flags']
    start = group.nodes.new('GeometryNodeRepeatInput')
    end = group.nodes.new('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    end.repeat_items.clear()
    end.repeat_items.new('INT','Result')
    end.repeat_items.new('INT','Bit Weight')
    start.inputs['Bit Weight'].default_value = 1
    count = operation(group,'FunctionNodeIntegerMath','MINIMUM',list_length(group,flags),32).outputs[0]
    group.links.new(count,start.inputs['Iterations'])
    flag = list_item(group,flags,start.outputs['Iteration'],'BOOLEAN')
    weight = start.outputs['Bit Weight']
    # The high bit of an ICE flag integer has signed 32-bit weight.
    high = integer_compare(group,'EQUAL',start.outputs['Iteration'],31)
    signed = choose(group,'INT',high,weight,-2147483648)
    bit = choose(group,'INT',flag,0,signed)
    result = operation(group,'FunctionNodeIntegerMath','ADD',start.outputs['Result'],bit)
    safe_weight = operation(group,'FunctionNodeIntegerMath','MINIMUM',weight,1 << 29).outputs[0]
    next_weight = operation(group,'FunctionNodeIntegerMath','MULTIPLY',safe_weight,2)
    group.links.new(result.outputs[0],end.inputs['Result'])
    group.links.new(next_weight.outputs[0],end.inputs['Bit Weight'])
    return (end.outputs['Result'],)


def blend_colors(group, inputs):
    first = unpack_four(group,inputs['First'])
    second = unpack_four(group,inputs['Second'])
    first_weight, second_weight = inputs['First Weight'], inputs['Second Weight']
    total = scalar(group,'ADD',first_weight,second_weight)
    values = []
    for left, right in zip(first,second,strict=True):
        weighted = scalar(group,'ADD',scalar(group,'MULTIPLY',left,first_weight),
                          scalar(group,'MULTIPLY',right,second_weight))
        normalized = scalar(group,'DIVIDE',weighted,total)
        values.append(choose(group,'FLOAT',inputs['Normalize'],weighted,normalized))
    values[3] = choose(group,'FLOAT',inputs['Alpha'],first[3],values[3])
    return (pack_four(group,values),)


def turbulence(group, inputs):
    noise = group.nodes.new('ShaderNodeTexNoise')
    noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = 1.0
    position = vector(group,'MULTIPLY',inputs['Position'],inputs['Space Frequency']).outputs['Vector']
    group.links.new(position,noise.inputs['Vector'])
    clock = group.nodes.new('GeometryNodeInputSceneTime')
    time = scalar(group,'MULTIPLY',clock.outputs['Seconds'],inputs['Time Frequency'])
    time = choose(group,'FLOAT',inputs['Time Varying'],0.0,time)
    seed_offset = scalar(group,'MULTIPLY',inputs['Seed'],0.61803398875)
    group.links.new(scalar(group,'ADD',seed_offset,time),noise.inputs['W'])
    detail = scalar(group,'MAXIMUM',scalar(group,'SUBTRACT',inputs['Complexity'],1.0),0.0)
    group.links.new(detail,noise.inputs['Detail'])
    return (noise.outputs['Factor'],)


def particle_id(group):
    node = group.nodes.new('GeometryNodeInputNamedAttribute')
    node.data_type = 'INT'
    node.inputs['Name'].default_value = 'ID'
    fallback = group.nodes.new('GeometryNodeInputID')
    return choose(group,'INT',node.outputs['Exists'],fallback.outputs[0],node.outputs['Attribute'])


def test_particle_id(group, inputs):
    from ice_compound_import import COMPARE_OPERATIONS

    actual = particle_id(group)
    expected = inputs['Test ID']
    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = 'BOOLEAN'
    group.links.new(inputs['Type'],select.inputs['Index'])
    while len(select.index_switch_items) < len(COMPARE_OPERATIONS):
        select.index_switch_items.new()
    difference = scalar(group,'ABSOLUTE',scalar(group,'SUBTRACT',actual,expected))
    for index, mode in enumerate(COMPARE_OPERATIONS):
        result = integer_compare(group,mode,actual,expected)
        if mode in {'EQUAL','NOT_EQUAL'}:
            nearby = compare(group,'LESS_EQUAL' if mode == 'EQUAL' else 'GREATER_THAN',
                             difference,inputs['Epsilon'])
            result = choose(group,'BOOLEAN',compare(group,'GREATER_EQUAL',inputs['Epsilon'],1.0),result,nearby)
        group.links.new(result,select.inputs[str(index)])
    return (select.outputs[0],)


def filter_particle_ids(group, inputs):
    ids = inputs['Particle IDs']
    start = group.nodes.new('GeometryNodeRepeatInput')
    end = group.nodes.new('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    end.repeat_items.clear()
    end.repeat_items.new('BOOLEAN','Found')
    group.links.new(list_length(group,ids),start.inputs['Iterations'])
    actual = particle_id(group)
    wanted = list_item(group,ids,start.outputs['Iteration'],'INT')
    match = integer_compare(group,'EQUAL',actual,wanted)
    found = operation(group,'FunctionNodeBooleanMath','OR',start.outputs['Found'],match).outputs[0]
    group.links.new(found,end.inputs['Found'])
    discard = operation(group,'FunctionNodeBooleanMath','XNOR',end.outputs['Found'],inputs['Invert']).outputs[0]
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    group.links.new(inputs['Geometry'],delete.inputs['Geometry'])
    group.links.new(discard,delete.inputs['Selection'])
    group['openxsi_ice_attribute_write'] = True
    return (delete.outputs['Geometry'],)


def distance_comparison(group, actual, inputs):
    from ice_compound_import import COMPARE_OPERATIONS

    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = 'BOOLEAN'
    group.links.new(inputs['Type'], select.inputs['Index'])
    while len(select.index_switch_items) < len(COMPARE_OPERATIONS):
        select.index_switch_items.new()
    for index, mode in enumerate(COMPARE_OPERATIONS):
        test = operation(group, 'FunctionNodeCompare', mode, actual, inputs['Test Distance'])
        epsilon = test.inputs.get('Epsilon')
        if epsilon and epsilon.enabled:
            group.links.new(inputs['Epsilon'], epsilon)
        group.links.new(test.outputs['Result'], select.inputs[str(index)])
    return select.outputs[0]


def distance_to_goal(group, inputs):
    return (vector(group, 'DISTANCE', inputs['Position'], inputs['Goal Position']).outputs['Value'],)


def test_goal_distance(group, inputs):
    distance, = distance_to_goal(group, inputs)
    return (distance_comparison(group, distance, inputs),)


def surface_proximity(group, inputs):
    proximity = group.nodes.new('GeometryNodeProximity')
    proximity.target_element = 'FACES'
    group.links.new(inputs['Surface'], proximity.inputs['Geometry'])
    group.links.new(inputs['Position'], proximity.inputs['Sample Position'])
    distance = proximity.outputs['Distance']
    location = proximity.outputs['Position']
    cutoff = compare(group, 'LESS_EQUAL', distance, inputs['Cutoff Distance'])
    in_range = choose(group, 'BOOLEAN', inputs['Enable Cutoff Distance'], True, cutoff)
    valid = operation(group, 'FunctionNodeBooleanMath', 'AND', in_range, proximity.outputs['Is Valid']).outputs[0]
    return distance, location, valid


def distance_to_surface(group, inputs):
    distance, location, valid = surface_proximity(group, inputs)
    direction = vector(group, 'SUBTRACT', location, inputs['Position']).outputs['Vector']
    return distance, direction, location, valid


def test_surface_distance(group, inputs):
    distance, location, valid = surface_proximity(group, inputs)
    match = distance_comparison(group, distance, inputs)
    result = operation(group, 'FunctionNodeBooleanMath', 'AND', match, valid).outputs[0]
    return result, location, valid


def raycast_location(group, inputs):
    ray = group.nodes.new('GeometryNodeRaycast')
    for source, target in (('Surface','Target Geometry'), ('Position','Source Position'),
                           ('Direction','Ray Direction'), ('Cutoff Distance','Ray Length')):
        group.links.new(inputs[source], ray.inputs[target])
    return ray.outputs['Is Hit'], ray.outputs['Hit Position'], ray.outputs['Hit Normal']


def basic_collide(group, inputs):
    movement = inputs['Movement']
    distance = vector(group, 'LENGTH', movement).outputs['Value']
    ray = group.nodes.new('GeometryNodeRaycast')
    for source, target in ((inputs['Obstacle'], 'Target Geometry'),
                           (inputs['Start Position'], 'Source Position'),
                           (movement, 'Ray Direction'), (distance, 'Ray Length')):
        group.links.new(source, ray.inputs[target])
    hit = and_fields(group, ray.outputs['Is Hit'], compare(group, 'GREATER_THAN', distance, 0))
    position = ray.outputs['Hit Position']
    normal = ray.outputs['Hit Normal']
    fraction = scalar(group, 'DIVIDE', ray.outputs['Hit Distance'], distance)
    elapsed = inputs['Frame Fraction']
    remaining = scalar(group, 'SUBTRACT', 1, elapsed)
    time = scalar(group, 'MULTIPLY_ADD', fraction, remaining, elapsed)
    outside = compare(group, 'LESS_THAN', vector(group, 'DOT_PRODUCT', movement, normal).outputs['Value'], 0)
    off = group.nodes.new('FunctionNodeInputBool')
    outside = choose(group, 'BOOLEAN', hit, off.outputs[0], outside)
    face, weights, _ = bind_surface_location(group, {
        'Surface': inputs['Obstacle'], 'Position': position,
        'Enable Cutoff Distance': off.outputs[0], 'Cutoff Distance': distance,
    })
    return (hit, position, normal, choose(group, 'FLOAT', hit, elapsed, time), outside,
            choose(group, 'INT', hit, -1, face), weights)


def undefined_surface_location(group, _inputs):
    face = group.nodes.new('FunctionNodeInputInt')
    face.integer = -1
    weights = group.nodes.new('ShaderNodeCombineXYZ')
    return face.outputs[0], weights.outputs[0]



def inside_mesh(group, surface, position):
    ray = group.nodes.new('GeometryNodeRaycast')
    group.links.new(surface, ray.inputs['Target Geometry'])
    group.links.new(position, ray.inputs['Source Position'])
    ray.inputs['Ray Direction'].default_value = (1.0, .37139, .19283)
    ray.inputs['Ray Length'].default_value = 1e12
    dot = vector(group, 'DOT_PRODUCT', ray.outputs['Hit Normal'],
                 ray.inputs['Ray Direction'].default_value).outputs['Value']
    outward = compare(group, 'GREATER_THAN', dot, 0.0)
    return operation(group, 'FunctionNodeBooleanMath', 'AND', ray.outputs['Is Hit'], outward).outputs[0]


def point_in_volume(group, inputs):
    inside = inside_mesh(group, inputs['Geometry'], inputs['Position'])
    return (operation(group, 'FunctionNodeBooleanMath', 'XOR', inside, inputs['Negate']).outputs[0],)


def volume_filter(group, inputs, *, keep_inside=False):
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    inside = inside_mesh(group, inputs['Volume'], position)
    operation_name = 'XNOR' if keep_inside else 'XOR'
    selection = operation(group, 'FunctionNodeBooleanMath', operation_name, inside, inputs['Invert']).outputs[0]
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    delete.domain = 'POINT'
    group.links.new(inputs['Geometry'], delete.inputs['Geometry'])
    group.links.new(selection, delete.inputs['Selection'])
    group['openxsi_ice_attribute_write'] = True
    return (delete.outputs['Geometry'],)


def intersection_filter(group, inputs):
    proximity = group.nodes.new('GeometryNodeProximity')
    proximity.target_element = 'FACES'
    group.links.new(inputs['Filter Geom1'], proximity.inputs['Geometry'])
    group.links.new(group.nodes.new('GeometryNodeInputPosition').outputs[0], proximity.inputs['Sample Position'])
    close = compare(group, 'LESS_EQUAL', proximity.outputs['Distance'], inputs['Distance Threshold'])
    match = and_fields(group, proximity.outputs['Is Valid'], close)
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    delete.domain = 'POINT'
    selection = operation(group, 'FunctionNodeBooleanMath', 'XNOR', match, inputs['Invert']).outputs[0]
    group.links.new(inputs['Geometry'], delete.inputs['Geometry'])
    group.links.new(selection, delete.inputs['Selection'])
    return (delete.outputs['Geometry'],)


def surface_index_value(group, mesh, domain, data_type, index, value):
    sample = group.nodes.new('GeometryNodeSampleIndex')
    sample.domain = domain
    sample.data_type = data_type
    group.links.new(mesh, sample.inputs['Geometry'])
    group.links.new(index, sample.inputs['Index'])
    group.links.new(value, sample.inputs['Value'])
    return sample.outputs['Value']


def triangle_corners(group, mesh, face_index):
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    corners = []
    for order in range(3):
        corner = group.nodes.new('GeometryNodeCornersOfFace')
        group.links.new(index, corner.inputs['Face Index'])
        corner.inputs['Sort Index'].default_value = order
        corners.append(surface_index_value(group, mesh, 'FACE', 'INT', face_index,
                                          corner.outputs['Corner Index']))
    count = surface_index_value(group, mesh, 'FACE', 'INT', face_index, corner.outputs['Total'])
    return corners, integer_compare(group, 'EQUAL', count, 3)


def point_index_location(group, inputs):
    mesh, index = inputs['Geometry'], inputs['Index']
    size = group.nodes.new('GeometryNodeAttributeDomainSize')
    size.component = 'MESH'
    group.links.new(mesh, size.inputs['Geometry'])
    in_range = and_fields(group, integer_compare(group, 'GREATER_EQUAL', index, 0),
                          integer_compare(group, 'LESS_THAN', index, size.outputs['Point Count']))
    point_index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    corner = group.nodes.new('GeometryNodeCornersOfVertex')
    group.links.new(point_index, corner.inputs['Vertex Index'])
    count = surface_index_value(group, mesh, 'POINT', 'INT', index, corner.outputs['Total'])
    incident = integer_compare(group, 'GREATER_THAN', count, 0)
    corner_index = surface_index_value(group, mesh, 'POINT', 'INT', index, corner.outputs['Corner Index'])
    face = group.nodes.new('GeometryNodeFaceOfCorner')
    group.links.new(point_index, face.inputs['Corner Index'])
    face_index = surface_index_value(group, mesh, 'CORNER', 'INT', corner_index, face.outputs['Face Index'])
    corners, triangle = triangle_corners(group, mesh, face_index)
    weights = group.nodes.new('ShaderNodeCombineXYZ')
    for candidate, socket in zip(corners, weights.inputs, strict=True):
        group.links.new(integer_compare(group, 'EQUAL', candidate, corner_index), socket)
    valid = and_fields(group, in_range, and_fields(group, incident, triangle))
    return choose(group, 'INT', valid, -1, face_index), weights.outputs[0], valid


def id_coordinates(group, identifier):
    # Split the signed integer before converting to float so large IDs
    # retain all their bits in the two spatial lookup coordinates.
    coordinates = group.nodes.new('ShaderNodeCombineXYZ')
    for mode, axis in (('MODULO', 'X'), ('DIVIDE', 'Y')):
        part = operation(group, 'FunctionNodeIntegerMath', mode, identifier, 65536)
        group.links.new(part.outputs[0], coordinates.inputs[axis])
    return coordinates.outputs[0]


def particle_id(group):
    upper, has_upper = named_field(group, 'ID', 'INT')
    lower, has_lower = named_field(group, 'id', 'INT')
    identifier = choose(group, 'INT', has_upper, lower, upper)
    exists = operation(group, 'FunctionNodeBooleanMath', 'OR', has_upper, has_lower).outputs[0]
    return identifier, exists


def point_by_id(group, geometry, target_id, identifier, has_id):
    keyed = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(geometry, keyed.inputs['Geometry'])
    group.links.new(id_coordinates(group, identifier), keyed.inputs['Position'])
    nearest = group.nodes.new('GeometryNodeSampleNearest')
    nearest.domain = 'POINT'
    group.links.new(keyed.outputs[0], nearest.inputs['Geometry'])
    group.links.new(id_coordinates(group, target_id), nearest.inputs['Sample Position'])
    index = nearest.outputs['Index']
    actual = surface_index_value(group, geometry, 'POINT', 'INT', index, identifier)
    exists = surface_index_value(group, geometry, 'POINT', 'BOOLEAN', index, has_id)
    match = and_fields(group, exists, integer_compare(group, 'EQUAL', actual, target_id))
    return choose(group, 'INT', match, -1, index), match


def id_to_location(group, inputs):
    geometry = inputs['Geometry']
    index, _ = point_by_id(group, geometry, inputs['ID'], *particle_id(group))
    return point_index_location(group, {'Geometry': geometry, 'Index': index})


def adjacent_particle(group, inputs, step, position):
    geometry = inputs['Geometry']
    identifier, has_id = particle_id(group)
    target_id = operation(group, 'FunctionNodeIntegerMath', 'ADD', identifier, step).outputs[0]
    index, found = point_by_id(group, geometry, target_id, identifier, has_id)
    in_range = integer_compare(group, 'GREATER_THAN' if step > 0 else 'LESS_THAN',
                               target_id, identifier)
    valid = and_fields(group, has_id, and_fields(group, in_range, found))
    if position:
        field = group.nodes.new('GeometryNodeInputPosition').outputs[0]
        sampled = surface_index_value(group, geometry, 'POINT', 'FLOAT_VECTOR', index, field)
        return choose(group, 'VECTOR', valid, (0, 0, 0), sampled), valid
    return choose(group, 'INT', valid, -1, index), valid


def cluster_attributes(group, inputs):
    return tuple(named_field(group, inputs[label], kind)[0] for label, kind in (
        ('User Normal Property', 'FLOAT_VECTOR'), ('WeightMap Property', 'FLOAT'),
        ('UVW Property', 'FLOAT_VECTOR'), ('Color At Vertices Property', 'FLOAT_COLOR')))


def point_index_array(group, inputs):
    # Component choice is explicit so this produces one index space even
    # when a Geometry Set contains both mesh vertices and cloud points.
    sizes = {}
    for component in ('MESH', 'POINTCLOUD', 'CURVE'):
        node = group.nodes.new('GeometryNodeAttributeDomainSize')
        node.component = component
        group.links.new(inputs['Reference'], node.inputs['Geometry'])
        sizes[component] = node.outputs['Point Count']
    curve_or_mesh = choose(group, 'INT', integer_compare(group, 'EQUAL', inputs['Component'], 2),
                           sizes['MESH'], sizes['CURVE'])
    count = choose(group, 'INT', integer_compare(group, 'EQUAL', inputs['Component'], 1),
                   curve_or_mesh, sizes['POINTCLOUD'])
    return index_list(group, count)


def curve_length(group, inputs):
    spline = group.nodes.new('GeometryNodeSplineLength')
    size = group.nodes.new('GeometryNodeAttributeDomainSize')
    size.component = 'CURVE'
    group.links.new(inputs['Curve'], size.inputs['Geometry'])
    index = inputs['Curve Index']
    valid = and_fields(group, integer_compare(group, 'GREATER_EQUAL', index, 0),
                       integer_compare(group, 'LESS_THAN', index, size.outputs['Spline Count']))
    length = surface_index_value(group, inputs['Curve'], 'CURVE', 'FLOAT', index, spline.outputs['Length'])
    return length, valid


def sample_curve_location(group, inputs, *, by_distance=False):
    length, valid = curve_length(group, inputs)
    factor = (scalar(group, 'DIVIDE', inputs['Distance Value'], length)
              if by_distance else inputs['Normalized U Value'])
    factor = scalar(group, 'MINIMUM', 1, scalar(group, 'MAXIMUM', 0, factor))
    sample = group.nodes.new('GeometryNodeSampleCurve')
    sample.use_all_curves = False
    group.links.new(inputs['Curve'], sample.inputs['Curves'])
    group.links.new(inputs['Curve Index'], sample.inputs['Curve Index'])
    group.links.new(factor, sample.inputs['Factor'])
    store = group.nodes.new('GeometryNodeStoreNamedAttribute')
    store.data_type = 'FLOAT'
    for target, value in (('Geometry', inputs['Geometry']), ('Name', inputs['Reference']),
                          ('Selection', valid), ('Value', factor)):
        group.links.new(value, store.inputs[target])
    group['openxsi_ice_attribute_write'] = True
    return store.outputs['Geometry'], factor, sample.outputs['Position'], valid


def curve_location_value(group, inputs, *, distance=False):
    length, valid = curve_length(group, inputs)
    factor = scalar(group, 'MINIMUM', 1, scalar(group, 'MAXIMUM', 0, inputs['Location']))
    value = scalar(group, 'MULTIPLY', length, factor) if distance else factor
    store = group.nodes.new('GeometryNodeStoreNamedAttribute')
    store.data_type = 'FLOAT'
    for target, source in (('Geometry', inputs['Geometry']), ('Name', inputs['Reference']),
                           ('Selection', valid), ('Value', value)):
        group.links.new(source, store.inputs[target])
    group['openxsi_ice_attribute_write'] = True
    return store.outputs['Geometry'], value, valid



def reinterpret_surface_location(group, inputs):
    position, valid = resolve_surface_location(group, inputs)
    face = choose(group, 'INT', valid, -1, inputs['Face Index'])
    return face, inputs['Barycentric Weights'], position, valid



def sample_triangle(group, mesh, corners, data_type, value):
    return [surface_index_value(group, mesh, 'CORNER', data_type, corner, value) for corner in corners]


def and_fields(group, first, second):
    return operation(group, 'FunctionNodeBooleanMath', 'AND', first, second).outputs[0]


def bind_surface_location(group, inputs):
    mesh = inputs['Surface']
    _, location, hit = surface_proximity(group, inputs)
    face = group.nodes.new('GeometryNodeSampleNearestSurface')
    face.data_type = 'INT'
    group.links.new(mesh, face.inputs['Mesh'])
    group.links.new(location, face.inputs['Sample Position'])
    # A face-domain index stays constant across the sampled triangle.
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    face_field = group.nodes.new('GeometryNodeFieldOnDomain')
    face_field.data_type = 'INT'
    face_field.domain = 'FACE'
    group.links.new(index, face_field.inputs['Value'])
    group.links.new(face_field.outputs[0], face.inputs['Value'])
    face_index = face.outputs['Value']
    corners, triangle = triangle_corners(group, mesh, face_index)
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    a, b, c = sample_triangle(group, mesh, corners, 'FLOAT_VECTOR', position)
    ab = vector(group, 'SUBTRACT', b, a).outputs['Vector']
    ac = vector(group, 'SUBTRACT', c, a).outputs['Vector']
    ap = vector(group, 'SUBTRACT', location, a).outputs['Vector']
    normal = vector(group, 'CROSS_PRODUCT', ab, ac).outputs['Vector']
    area_squared = vector(group, 'DOT_PRODUCT', normal, normal).outputs['Value']
    weights = group.nodes.new('ShaderNodeCombineXYZ')
    values = []
    for left, right in ((ap, ac), (ab, ap)):
        cross = vector(group, 'CROSS_PRODUCT', left, right).outputs['Vector']
        numerator = vector(group, 'DOT_PRODUCT', cross, normal).outputs['Value']
        values.append(scalar(group, 'DIVIDE', numerator, area_squared))
    weight_b, weight_c = values
    weight_a = scalar(group, 'SUBTRACT', 1, scalar(group, 'ADD', weight_b, weight_c))
    for value, target in zip((weight_a, weight_b, weight_c), weights.inputs, strict=True):
        group.links.new(value, target)
    valid = and_fields(group, hit, face.outputs['Is Valid'])
    valid = and_fields(group, valid, triangle)
    valid = and_fields(group, valid, compare(group, 'GREATER_THAN', area_squared, 0))
    return choose(group, 'INT', valid, -1, face_index), weights.outputs[0], valid


def resolve_surface_location(group, inputs):
    mesh = inputs['Surface']
    index = inputs['Face Index']
    corners, triangle = triangle_corners(group, mesh, index)
    size = group.nodes.new('GeometryNodeAttributeDomainSize')
    size.component = 'MESH'
    group.links.new(mesh, size.inputs['Geometry'])
    low = integer_compare(group, 'GREATER_EQUAL', index, 0)
    high = integer_compare(group, 'LESS_THAN', index, size.outputs['Face Count'])
    valid = and_fields(group, triangle, and_fields(group, low, high))
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    points = sample_triangle(group, mesh, corners, 'FLOAT_VECTOR', position)
    weights = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(inputs['Barycentric Weights'], weights.inputs[0])
    weighted = []
    for point, weight in zip(points, weights.outputs, strict=True):
        scale = vector(group, 'SCALE', point)
        group.links.new(weight, scale.inputs['Scale'])
        weighted.append(scale.outputs['Vector'])
    a, b, c = weighted
    total = vector(group, 'ADD', vector(group, 'ADD', a, b).outputs['Vector'], c).outputs['Vector']
    return choose(group, 'VECTOR', valid, position, total), valid



def surface_binding_attribute(group, prefix, suffix):
    join = group.nodes.new('GeometryNodeStringJoin')
    tail = group.nodes.new('FunctionNodeInputString')
    tail.string = suffix
    # Blender adds a new multi-input link at the start of this socket.
    group.links.new(tail.outputs[0], join.inputs['Strings'])
    group.links.new(prefix, join.inputs['Strings'])
    return join.outputs[0]


def store_surface_location(group, inputs):
    return store_location_fields(group, inputs, *bind_surface_location(group, inputs))


def store_location_fields(group, inputs, face, weights, valid):
    geometry = inputs['Geometry']
    for suffix, kind, value in (('_face', 'INT', face), ('_weights', 'FLOAT_VECTOR', weights),
                                ('_valid', 'BOOLEAN', valid)):
        store = group.nodes.new('GeometryNodeStoreNamedAttribute')
        store.domain = 'POINT'
        store.data_type = kind
        group.links.new(geometry, store.inputs['Geometry'])
        group.links.new(inputs['Selection'], store.inputs['Selection'])
        group.links.new(surface_binding_attribute(group, inputs['Binding Name'], suffix), store.inputs['Name'])
        group.links.new(value, store.inputs['Value'])
        geometry = store.outputs['Geometry']
    group['openxsi_ice_attribute_write'] = True
    return (geometry,)


def stored_location_fields(group, prefix):
    face, face_exists = named_field(group, surface_binding_attribute(group, prefix, '_face'), 'INT')
    weights, weights_exist = named_field(group, surface_binding_attribute(group, prefix, '_weights'), 'FLOAT_VECTOR')
    bound, _ = named_field(group, surface_binding_attribute(group, prefix, '_valid'), 'BOOLEAN')
    stored = and_fields(group, bound, and_fields(group, face_exists, weights_exist))
    return choose(group, 'INT', stored, -1, face), weights


def read_surface_location(group, inputs):
    face, weights = stored_location_fields(group, inputs['Binding Name'])
    return resolve_surface_location(group, {'Surface': inputs['Surface'], 'Face Index': face,
                                            'Barycentric Weights': weights})


def particle_location(group, inputs):
    mesh = inputs['Surface']
    face, weights = stored_location_fields(group, inputs['Reference'])
    position, valid = resolve_surface_location(group, {
        'Surface': mesh, 'Face Index': face, 'Barycentric Weights': weights,
    })
    corners, _ = triangle_corners(group, mesh, face)
    normal = group.nodes.new('GeometryNodeInputNormal')
    values = sample_triangle(group, mesh, corners, 'FLOAT_VECTOR', normal.outputs[0])
    separate = group.nodes.new('ShaderNodeSeparateXYZ')
    group.links.new(weights, separate.inputs[0])
    scaled = []
    for value, weight in zip(values, separate.outputs, strict=True):
        product = vector(group, 'SCALE', value)
        group.links.new(weight, product.inputs['Scale'])
        scaled.append(product.outputs[0])
    total = vector(group, 'ADD', vector(group, 'ADD', scaled[0], scaled[1]).outputs[0], scaled[2]).outputs[0]
    direction = vector(group, 'NORMALIZE', total).outputs[0]
    return face, weights, position, choose(group, 'VECTOR', valid, (0,0,0), direction), valid


def collision_particle_location(group, inputs):
    force, _ = named_field(group, 'CollisionForce', 'FLOAT_VECTOR')
    return (*particle_location(group, inputs), force)


def set_particle_stick_location(group, inputs):
    face, weights = inputs['Face Index'], inputs['Barycentric Weights']
    valid = integer_compare(group, 'GREATER_EQUAL', face, 0)
    return store_location_fields(group, {
        'Geometry': inputs['Geometry'], 'Selection': inputs['Selection'], 'Binding Name': inputs['Reference'],
    }, face, weights, valid)


def stick_to_location(group, inputs):
    _, _, position, normal, valid = particle_location(group, inputs)
    move = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(inputs['Geometry'], move.inputs['Geometry'])
    group.links.new(valid, move.inputs['Selection'])
    group.links.new(position, move.inputs['Position'])
    geometry = move.outputs['Geometry']
    axes = group.nodes.new('FunctionNodeAxesToRotation')
    axes.primary_axis = 'Y'
    group.links.new(normal, axes.inputs['Primary Axis'])
    store = store_point_attribute(group, geometry, 'Orientation', 'QUATERNION', axes.outputs[0])
    group.links.new(valid, store.node.inputs['Selection'])
    return (choose(group, 'GEOMETRY', inputs['Align to Surface'], geometry, store),)



def unstick_from_surface(group, inputs):
    cleared = group.nodes.new('FunctionNodeInputBool')
    store = group.nodes.new('GeometryNodeStoreNamedAttribute')
    store.data_type = 'BOOLEAN'
    store.domain = 'POINT'
    group.links.new(inputs['Geometry'], store.inputs['Geometry'])
    group.links.new(inputs['Selection'], store.inputs['Selection'])
    group.links.new(surface_binding_attribute(group, inputs['Reference'], '_valid'), store.inputs['Name'])
    group.links.new(cleared.outputs[0], store.inputs['Value'])
    group['openxsi_ice_attribute_write'] = True
    return (store.outputs['Geometry'],)


def offset_from_emitter(group, inputs):
    _, _, position, normal, valid = particle_location(group, inputs)
    offset = vector(group, 'SCALE', normal)
    group.links.new(inputs['Distance'], offset.inputs['Scale'])
    destination = vector(group, 'ADD', position, offset.outputs[0]).outputs[0]
    move = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(inputs['Geometry'], move.inputs['Geometry'])
    group.links.new(valid, move.inputs['Selection'])
    group.links.new(destination, move.inputs['Position'])
    group['openxsi_ice_attribute_write'] = True
    return (move.outputs['Geometry'],)



def closest_geometry_position(group, inputs):
    _, location, valid = surface_proximity(group, inputs)
    sample = group.nodes.new('GeometryNodeSampleNearestSurface')
    sample.data_type = 'FLOAT_VECTOR'
    normal = group.nodes.new('GeometryNodeInputNormal')
    group.links.new(inputs['Surface'], sample.inputs['Mesh'])
    group.links.new(location, sample.inputs['Sample Position'])
    group.links.new(normal.outputs[0], sample.inputs['Value'])
    return location, sample.outputs['Value'], valid


def transform_mesh(group, inputs):
    transform = group.nodes.new('GeometryNodeTransform')
    geometry = inputs['Geometry']
    group.links.new(geometry, transform.inputs['Geometry'])
    group.links.new(inputs['Scale'], transform.inputs['Scale'])
    radians = vector(group, 'SCALE', inputs['Rotate'])
    radians.inputs['Scale'].default_value = .017453292519943295
    rotation = group.nodes.new('FunctionNodeEulerToRotation')
    group.links.new(radians.outputs['Vector'], rotation.inputs[0])
    group.links.new(rotation.outputs[0], transform.inputs['Rotation'])
    box = group.nodes.new('GeometryNodeBoundBox')
    group.links.new(geometry, box.inputs['Geometry'])
    extent = vector(group, 'SUBTRACT', box.outputs['Max'], box.outputs['Min']).outputs['Vector']
    translated = vector(group, 'MULTIPLY', inputs['Translate'], extent).outputs['Vector']
    group.links.new(choose(group, 'VECTOR', inputs['Scale Translation by Bounding Box'],
                           inputs['Translate'], translated), transform.inputs['Translation'])
    group['openxsi_ice_attribute_write'] = True
    return (transform.outputs['Geometry'],)


def point_grid(group, inputs):
    def integer(mode, *values):
        return operation(group, 'FunctionNodeIntegerMath', mode, *values).outputs[0]

    x, y, z = (integer('MAXIMUM', inputs[f'Number in {axis}'], 0) for axis in 'XYZ')
    plane = integer('MULTIPLY', x, y)
    count = choose(group, 'INT', inputs['Enable'], 0, integer('MULTIPLY', plane, z))
    index = group.nodes.new('GeometryNodeInputIndex').outputs[0]
    safe_x = integer('MAXIMUM', x, 1)
    safe_y = integer('MAXIMUM', y, 1)
    safe_plane = integer('MAXIMUM', plane, 1)
    coords = (integer('MODULO', index, safe_x),
              integer('MODULO', integer('DIVIDE_FLOOR', index, safe_x), safe_y),
              integer('DIVIDE_FLOOR', index, safe_plane))
    combine = group.nodes.new('ShaderNodeCombineXYZ')
    for axis, value in zip('XYZ', coords, strict=True):
        group.links.new(scalar(group, 'MULTIPLY', value, inputs[f'Size in {axis}']), combine.inputs[axis])
    points = group.nodes.new('GeometryNodePoints')
    group.links.new(count, points.inputs['Count'])
    group.links.new(combine.outputs['Vector'], points.inputs['Position'])
    join = group.nodes.new('GeometryNodeJoinGeometry')
    group.links.new(inputs['Geometry'], join.inputs['Geometry'])
    group.links.new(points.outputs['Points'], join.inputs['Geometry'])
    group['openxsi_ice_attribute_write'] = True
    return (join.outputs['Geometry'],)


def set_and(group, inputs):
    statistic = group.nodes.new('GeometryNodeAttributeStatistic')
    group.links.new(inputs['Geometry'], statistic.inputs['Geometry'])
    missing = operation(group, 'FunctionNodeBooleanMath', 'NOT', inputs['Value']).outputs[0]
    group.links.new(missing, statistic.inputs['Attribute'])
    return (compare(group, 'LESS_EQUAL', statistic.outputs['Sum'], 0.0),)


def orthogonal_basis(group, inputs):
    normal = vector(group, 'NORMALIZE', inputs['Vector']).outputs['Vector']
    dot = vector(group, 'DOT_PRODUCT', normal, (0., 0., 1.)).outputs['Value']
    near_vertical = compare(group, 'GREATER_THAN', scalar(group, 'ABSOLUTE', dot), .9)
    reference = choose(group, 'VECTOR', near_vertical, (0., 0., 1.), (0., 1., 0.))
    cross = vector(group, 'CROSS_PRODUCT', reference, normal).outputs['Vector']
    tangent = vector(group, 'NORMALIZE', cross).outputs['Vector']
    return tangent, vector(group, 'CROSS_PRODUCT', normal, tangent).outputs['Vector']


def store_point_attribute(group, geometry, name, kind, value):
    node = group.nodes.new('GeometryNodeStoreNamedAttribute')
    node.data_type = kind
    node.domain = 'POINT'
    node.inputs['Name'].default_value = name
    group.links.new(geometry, node.inputs['Geometry'])
    group.links.new(value, node.inputs['Value'])
    group['openxsi_ice_attribute_write'] = True
    return node.outputs['Geometry']


def kill_particles(group, inputs):
    geometry = store_point_attribute(group, inputs['Geometry'], 'AgeLimit', 'FLOAT', inputs['Age Limit'])
    result, = die(group, {'Geometry': geometry, 'Age Limit': inputs['Age Limit']})
    return result, inputs['In Name']


def add_forces(group, inputs):
    existing = group.nodes.new('GeometryNodeInputNamedAttribute')
    existing.data_type = 'FLOAT_VECTOR'
    existing.inputs['Name'].default_value = 'Force'
    combined = vector(group, 'ADD', inputs['Force1'], inputs['Force2']).outputs['Vector']
    total = vector(group, 'ADD', existing.outputs['Attribute'], combined).outputs['Vector']
    return (store_point_attribute(group, inputs['Geometry'], 'Force', 'FLOAT_VECTOR', total),)


def named_field(group, name, data_type):
    node = group.nodes.new('GeometryNodeInputNamedAttribute')
    node.data_type = data_type
    if isinstance(name, str):
        node.inputs['Name'].default_value = name
    else:
        group.links.new(name, node.inputs['Name'])
    return node.outputs['Attribute'], node.outputs['Exists']


def scale_vector(group, value, factor):
    node = vector(group, 'SCALE', value)
    group.links.new(factor, node.inputs['Scale'])
    return node.outputs['Vector']


def wind_force(group, inputs):
    wind = inputs['Wind Direction']
    velocity, _ = named_field(group, 'PointVelocity', 'FLOAT_VECTOR')
    mass, exists = named_field(group, 'Mass', 'FLOAT')
    mass = choose(group, 'FLOAT', exists, 1.0, mass)
    direction = vector(group, 'NORMALIZE', wind).outputs['Vector']
    target = scale_vector(group, direction, inputs['Wind Speed'])
    change = vector(group, 'SUBTRACT', target, velocity).outputs['Vector']
    duration, = simulation_duration(group, inputs)
    factor = scalar(group, 'DIVIDE', scalar(group, 'MULTIPLY', mass, inputs['Wind Strength']), duration)
    force = scale_vector(group, change, factor)
    valid = compare(group, 'GREATER_THAN', vector(group, 'LENGTH', wind).outputs['Value'], 0.0)
    return (choose(group, 'VECTOR', valid, (0., 0., 0.), force),)


def moving_towards_surface(group, inputs):
    _, displacement, _, valid = distance_to_surface(group, inputs)
    velocity, _ = named_field(group, 'PointVelocity', 'FLOAT_VECTOR')
    heading = vector(group, 'NORMALIZE', velocity).outputs['Vector']
    direction = vector(group, 'NORMALIZE', displacement).outputs['Vector']
    dot = vector(group, 'DOT_PRODUCT', heading, direction).outputs['Value']
    return (choose(group, 'FLOAT', valid, 0.0, dot),)


def surface_attribute(group, surface, position, name, data_type):
    value, _ = named_field(group, name, data_type)
    sample = group.nodes.new('GeometryNodeSampleNearestSurface')
    sample.data_type = data_type
    group.links.new(surface, sample.inputs['Mesh'])
    group.links.new(position, sample.inputs['Sample Position'])
    group.links.new(value, sample.inputs['Value'])
    return sample.outputs['Value'], sample.outputs['Is Valid']


def weightmap(group, inputs):
    return surface_attribute(group, inputs['Surface'], inputs['Position'],
                             inputs['Weight Map Name'], 'FLOAT')



def test_weightmap(group, inputs):
    value, valid = weightmap(group, inputs)
    result = distance_comparison(group, value, inputs)
    return (operation(group, 'FunctionNodeBooleanMath', 'AND', valid, result).outputs[0],)


def vertex_color_at_surface(group, inputs):
    value, _ = surface_attribute(group, inputs['Surface'], inputs['Position'],
                                 inputs['Vertex Color Map Name'], 'FLOAT_COLOR')
    return (value,)



def filter_weightmap(group, inputs):
    value, _ = weightmap(group, inputs)
    positive = compare(group, 'GREATER_THAN', value, 0.0)
    discard = operation(group, 'FunctionNodeBooleanMath', 'XNOR', positive, inputs['Invert']).outputs[0]
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    group.links.new(inputs['Geometry'], delete.inputs['Geometry'])
    group.links.new(discard, delete.inputs['Selection'])
    group['openxsi_ice_attribute_write'] = True
    return (delete.outputs['Geometry'],)


def set_instance_geometry(group, inputs):
    orientation, _ = named_field(group, 'Orientation', 'QUATERNION')
    size, has_size = named_field(group, 'Size', 'FLOAT')
    scale, has_scale = named_field(group, 'Scale', 'FLOAT_VECTOR')
    scale = choose(group, 'VECTOR', has_scale, (1,1,1), scale)
    size = choose(group, 'FLOAT', has_size, 1.0, size)
    scaled = vector(group, 'SCALE', scale)
    group.links.new(size, scaled.inputs['Scale'])
    instance = group.nodes.new('GeometryNodeInstanceOnPoints')
    for source, target in (
        (inputs['Geometry'], 'Points'),
        (inputs['Geometry Instancing Reference'], 'Instance'),
        (inputs['Pick Group Member'], 'Pick Instance'),
        (inputs['Group Object Index'], 'Instance Index'),
        (orientation, 'Rotation'),
        (scaled.outputs['Vector'], 'Scale'),
    ):
        group.links.new(source, instance.inputs[target])
    return (instance.outputs['Instances'],)



def align_particle(group, inputs, target, limit=None, selection=None):
    rotation, _ = named_field(group, 'Orientation', 'QUATERNION')
    with_target = {'Local Vector': inputs['Local Vector'], 'To Vector': target, 'Weight': inputs['Weight']}
    result = increment_rotation(group, with_target, rotation, limit=limit)
    geometry = store_point_attribute(group, inputs['Geometry'], 'Orientation', 'QUATERNION', result)
    if selection is not None:
        group.links.new(selection, geometry.node.inputs['Selection'])
    return (geometry,)


def align_particle_surface(group, inputs):
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    _, normal, valid = closest_geometry_position(group, {
        'Surface': inputs['Surface'], 'Position': position,
        'Enable Cutoff Distance': inputs['Enable Cutoff Distance'],
        'Cutoff Distance': inputs['Cutoff Distance'],
    })
    return align_particle(group, inputs, normal, selection=valid)


def align_particle_camera(group, inputs):
    info = group.nodes.new('GeometryNodeObjectInfo')
    info.transform_space = 'RELATIVE'
    group.links.new(inputs['Camera Name'], info.inputs['Object'])
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    direction = vector(group, 'SUBTRACT', info.outputs['Location'], position).outputs['Vector']
    age, has_age = named_field(group, 'Age', 'FLOAT')
    newborn = and_fields(group, has_age, compare(group, 'LESS_EQUAL', age, 0))
    selection = choose(group, 'BOOLEAN', inputs['Incremental Alignment'], newborn, True)
    return align_particle(group, inputs, direction, selection=selection)


def modulation_profile(group, value):
    profile = group.nodes.new('ShaderNodeFloatCurve')
    profile.label = 'Profile'
    group.links.new(value, profile.inputs['Value'])
    return profile.outputs['Value']


def modulate_time(group, inputs):
    frame = group.nodes.new('GeometryNodeInputSceneTime').outputs['Frame']
    elapsed = scalar(group, 'SUBTRACT', frame, inputs['Start Time'])
    duration = inputs['Duration']
    ratio = scalar(group, 'DIVIDE', elapsed, duration)
    clamped = scalar(group, 'MINIMUM', 1.0, scalar(group, 'MAXIMUM', ratio, 0.0))
    loop = and_fields(group, inputs['Loop'], compare(group, 'GREATER_EQUAL', elapsed, 0))
    factor = choose(group, 'FLOAT', loop, clamped, scalar(group, 'FRACT', ratio))
    factor = choose(group, 'FLOAT', compare(group, 'GREATER_THAN', duration, 0), 0, factor)
    return (scalar(group, 'MULTIPLY', inputs['Base Value'], modulation_profile(group, factor)),)


def modulate_velocity(group, inputs):
    velocity, has_velocity = named_field(group, 'Init_PointVelocity', 'FLOAT_VECTOR')
    age, has_age = named_field(group, 'Age', 'FLOAT')
    lifetime, _ = named_field(group, 'AgeLimit', 'FLOAT')
    factor = scalar(group, 'MINIMUM', 1.0, scalar(group, 'MAXIMUM', 0.0,
                     scalar(group, 'DIVIDE', age, lifetime)))
    scaled = vector(group, 'SCALE', velocity)
    group.links.new(modulation_profile(group, factor), scaled.inputs['Scale'])
    result = store_point_attribute(group, inputs['Geometry'], 'PointVelocity', 'FLOAT_VECTOR', scaled.outputs[0])
    selection = and_fields(group, and_fields(group, has_velocity, has_age),
                           compare(group, 'GREATER_THAN', lifetime, 0))
    group.links.new(selection, result.node.inputs['Selection'])
    return (result,)


def align_particle_position(group, inputs):
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    target = vector(group, 'SUBTRACT', inputs['Global Pos'], position).outputs['Vector']
    return align_particle(group, inputs, target)


def align_particle_velocity(group, inputs):
    velocity, _ = named_field(group, 'PointVelocity', 'FLOAT_VECTOR')
    speed = scalar(group, 'MAXIMUM', 0, inputs['Max Rotational Velocity'])
    seconds = scalar(group, 'MAXIMUM', 0, inputs['Delta Time'])
    maximum = scalar(group, 'RADIANS', scalar(group, 'MULTIPLY', speed, seconds))
    return align_particle(group, inputs, velocity, (inputs['Limit Rotational Velocity'], maximum))



def set_data(group, inputs):
    node = group.nodes.new('GeometryNodeStoreNamedAttribute')
    node.data_type = 'FLOAT'
    for name in ('Geometry', 'Selection', 'Name', 'Value'):
        group.links.new(inputs[name], node.inputs[name])
    group['openxsi_ice_attribute_write'] = True
    return (node.outputs['Geometry'],)


def set_point_position(group, inputs):
    node = group.nodes.new('GeometryNodeSetPosition')
    for name in ('Geometry', 'Selection', 'Position', 'Offset'):
        group.links.new(inputs[name], node.inputs[name])
    group['openxsi_ice_attribute_write'] = True
    return (node.outputs['Geometry'],)


def bezier_position(group, points, factor):
    while len(points) > 1:
        blended = []
        for start, end in zip(points, points[1:]):
            mix = group.nodes.new('ShaderNodeMix')
            mix.data_type = 'VECTOR'
            mix.clamp_factor = False
            for source, target in zip((factor, start, end), (s for s in mix.inputs if s.enabled), strict=True):
                group.links.new(source, target)
            blended.append(next(socket for socket in mix.outputs if socket.enabled))
        points = blended
    return tuple(points)


def cubic_spline_position(group, inputs):
    points = [inputs[f'P{index}'] for index in range(1, 5)]
    bezier = []
    for weights in ((1,4,1,0), (0,4,2,0), (0,2,4,0), (0,1,4,1)):
        terms = []
        for point, weight in zip(points, weights, strict=True):
            if weight:
                scaled = vector(group, 'SCALE', point)
                scaled.inputs['Scale'].default_value = weight/6
                terms.append(scaled.outputs['Vector'])
        point = terms[0]
        for term in terms[1:]:
            point = vector(group, 'ADD', point, term).outputs['Vector']
        bezier.append(point)
    return bezier_position(group, bezier, inputs['t'])


def piecewise_cubic_spline(group, inputs):
    points = inputs['Control Points']
    count = list_length(group, points)
    closed_ends = inputs['Coincident End Knots']
    integer = lambda mode, *args: operation(group, 'FunctionNodeIntegerMath', mode, *args).outputs[0]
    last = integer('SUBTRACT', count, 1)
    pieces = choose(group, 'INT', closed_ends, integer('SUBTRACT', count, 3), last)
    parameter = scalar(group, 'MULTIPLY', scalar(group, 'MINIMUM', 1, scalar(group, 'MAXIMUM', 0, inputs['t'])),
                       pieces)
    segment = integer('MINIMUM', scalar(group, 'FLOOR', parameter), integer('SUBTRACT', pieces, 1))
    base = choose(group, 'INT', closed_ends, segment, integer('SUBTRACT', segment, 1))
    spline = {'t': scalar(group, 'SUBTRACT', parameter, segment)}
    for offset in range(4):
        index = integer('ADD', base, offset)
        clamped = integer('MINIMUM', last, integer('MAXIMUM', index, 0))
        point = list_item(group, points, clamped, 'VECTOR')
        if offset in (0, 3):
            start = offset == 0
            out_of_range = integer_compare(group, 'LESS_THAN' if start else 'GREATER_THAN',
                                           index, 0 if start else last)
            inside_index = 1 if start else integer('SUBTRACT', last, 1)
            inside = list_item(group, points, inside_index, 'VECTOR')
            reflected = vector(group, 'ADD', point, vector(group, 'SUBTRACT', point, inside).outputs['Vector'])
            point = choose(group, 'VECTOR', out_of_range, point, reflected.outputs['Vector'])
        spline[f'P{offset+1}'] = point
    result, = cubic_spline_position(group, spline)
    valid = integer_compare(group, 'GREATER_EQUAL', count, 4)
    return (choose(group, 'VECTOR', valid, (0, 0, 0), result),)



def concatenate_lists(group, left, right, kind):
    length = list_length(group, left)
    count = operation(group, 'FunctionNodeIntegerMath', 'ADD', length, list_length(group, right)).outputs[0]
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    right_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, length).outputs[0]
    in_left = integer_compare(group, 'LESS_THAN', index, length)
    value = choose(group, kind, in_left,
                   list_item(group, right, right_index, kind), list_item(group, left, index, kind))
    return build_list(group, count, value, kind)


def singleton_list(group, value, kind):
    node = group.nodes.new('GeometryNodeFieldToList')
    node.list_items.new(kind, 'Value')
    node.inputs['Count'].default_value = 1
    group.links.new(value, node.inputs['Value'])
    return node.outputs['Value']


def initialize_2d_array(group, _inputs):
    outputs = []
    for kind in ('FLOAT', 'INT'):
        node = group.nodes.new('GeometryNodeFieldToList')
        node.list_items.new(kind, 'Value')
        node.inputs['Count'].default_value = 0
        outputs.append(node.outputs['Value'])
    return tuple(outputs)



def build_2d_array(group, inputs):
    first, second = inputs['Array1'], inputs['Array2']
    array = concatenate_lists(group, first, second, 'FLOAT')
    start = list_length(group, first)
    end = list_length(group, array)
    boundaries = concatenate_lists(group, singleton_list(group, start, 'INT'),
                                   singleton_list(group, end, 'INT'), 'INT')
    return array, boundaries


def append_subarray(group, inputs):
    array = concatenate_lists(group, inputs['Array'], inputs['SubArray'], 'FLOAT')
    boundaries = concatenate_lists(group, inputs['Sub Array Indices'],
                                   singleton_list(group, list_length(group, array), 'INT'), 'INT')
    return array, boundaries



def subarray_bounds(group, boundaries, index):
    end = list_item(group, boundaries, index, 'INT')
    previous_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, 1).outputs[0]
    previous = list_item(group, boundaries, previous_index, 'INT')
    first = integer_compare(group, 'EQUAL', index, 0)
    start = choose(group, 'INT', first, previous, 0)
    nonnegative = integer_compare(group, 'GREATER_EQUAL', index, 0)
    below_length = integer_compare(group, 'LESS_THAN', index, list_length(group, boundaries))
    valid = operation(group, 'FunctionNodeBooleanMath', 'AND', nonnegative, below_length).outputs[0]
    return start, end, valid


def subarray_size(group, inputs):
    start, end, valid = subarray_bounds(group, inputs['Sub Array Indices'], inputs['Index'])
    size = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', end, start).outputs[0]
    zero_end = integer_compare(group, 'EQUAL', end, 0)
    size = choose(group, 'INT', zero_end, size, 1)
    return (choose(group, 'INT', valid, 0, size),)


def replace_subarray(group, inputs):
    original, boundaries = inputs['Array'], inputs['Sub Array Indices']
    row, replacement = inputs['Index'], inputs['SubArray']
    start, end, valid = subarray_bounds(group, boundaries, row)
    old_size = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', end, start).outputs[0]
    new_size = list_length(group, replacement)
    delta = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', new_size, old_size).outputs[0]
    delta = choose(group, 'INT', valid, 0, delta)
    count = operation(group, 'FunctionNodeIntegerMath', 'ADD', list_length(group, original), delta).outputs[0]
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    local_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, start).outputs[0]
    shifted_index = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', index, delta).outputs[0]
    before = integer_compare(group, 'LESS_THAN', index, start)
    within_end = integer_compare(group, 'LESS_THAN', local_index, new_size)
    within = operation(group, 'FunctionNodeBooleanMath', 'AND', valid, within_end).outputs[0]
    later = choose(group, 'FLOAT', within, list_item(group, original, shifted_index),
                   list_item(group, replacement, local_index))
    value = choose(group, 'FLOAT', before, later, list_item(group, original, index))
    array = build_list(group, count, value, 'FLOAT')
    old_boundary = list_item(group, boundaries, index, 'INT')
    new_boundary = operation(group, 'FunctionNodeIntegerMath', 'ADD', old_boundary, delta).outputs[0]
    affected = integer_compare(group, 'GREATER_EQUAL', index, row)
    updated = choose(group, 'INT', affected, old_boundary, new_boundary)
    return array, build_list(group, list_length(group, boundaries), updated, 'INT')



def select_subarray(group, inputs):
    array = inputs['Array']
    start, end, valid = subarray_bounds(group, inputs['Sub Array Indices'], inputs['Index'])
    end = operation(group, 'FunctionNodeIntegerMath', 'MINIMUM', end, list_length(group, array)).outputs[0]
    start = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', start, 0).outputs[0]
    size = operation(group, 'FunctionNodeIntegerMath', 'SUBTRACT', end, start).outputs[0]
    count = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', size, 0).outputs[0]
    count = choose(group, 'INT', valid, 0, count)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    source_index = operation(group, 'FunctionNodeIntegerMath', 'ADD', start, index).outputs[0]
    return (build_list(group, count, list_item(group, array, source_index), 'FLOAT'),)



def add_vertices(group, inputs):
    positions = inputs['Vertex Position']
    count = list_length(group, positions)
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    point_positions = list_item(group, positions, index, 'VECTOR')
    points = group.nodes.new('GeometryNodePoints')
    group.links.new(count, points.inputs['Count'])
    group.links.new(point_positions, points.inputs['Position'])
    vertices = group.nodes.new('GeometryNodePointsToVertices')
    group.links.new(points.outputs['Points'], vertices.inputs['Points'])
    join = group.nodes.new('GeometryNodeJoinGeometry')
    group.links.new(inputs['Topo'], join.inputs['Geometry'])
    group.links.new(vertices.outputs['Mesh'], join.inputs['Geometry'])
    return (join.outputs['Geometry'],)



def primitive_mesh(group, inputs):
    primitives = (
        ('GeometryNodeMeshCube', ('Size',), ('Vertices X', 'Vertices Y', 'Vertices Z')),
        ('GeometryNodeMeshGrid', ('Size X', 'Size Y'), ('Vertices X', 'Vertices Y')),
        ('GeometryNodeMeshUVSphere', ('Radius',), ('Segments', 'Rings')),
        ('GeometryNodeMeshCylinder', ('Depth', 'Radius'), ('Vertices',)),
        ('GeometryNodeMeshCone', ('Depth', 'Radius Bottom'), ('Vertices',)),
    )
    select = group.nodes.new('GeometryNodeIndexSwitch')
    select.data_type = 'GEOMETRY'
    group.links.new(inputs['Primitive Type'], select.inputs['Index'])
    while len(select.index_switch_items) < len(primitives):
        select.index_switch_items.new()
    dense = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', inputs['Subdivision'], 3).outputs[0]
    sparse = operation(group, 'FunctionNodeIntegerMath', 'MAXIMUM', inputs['Subdivision'], 2).outputs[0]
    for index, (kind, dimensions, counts) in enumerate(primitives):
        mesh = group.nodes.new(kind)
        for name in dimensions:
            group.links.new(inputs['Length or Radius'], mesh.inputs[name])
        for name in counts:
            group.links.new(sparse if index < 2 else dense, mesh.inputs[name])
        group.links.new(mesh.outputs['Mesh'], select.inputs[str(index)])
    return (select.outputs[0],)


def inset_cap(group, geometry, cap, amount):
    boundaries = group.nodes.new('GeometryNodeMeshFaceSetBoundaries')
    group.links.new(cap, boundaries.inputs['Face Group ID'])
    edges = group.nodes.new('GeometryNodeEdgesOfCorner')
    vertex = group.nodes.new('GeometryNodeVertexOfCorner')
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    normal = group.nodes.new('GeometryNodeInputNormal').outputs[0]
    face_normal = group.nodes.new('GeometryNodeFieldOnDomain')
    face_normal.data_type = 'FLOAT_VECTOR'
    face_normal.domain = 'FACE'
    group.links.new(normal, face_normal.inputs['Value'])
    offsets = []
    for step, edge_name in ((-1, 'Previous Edge Index'), (1, 'Next Edge Index')):
        adjacent = group.nodes.new('GeometryNodeOffsetCornerInFace')
        adjacent.inputs['Offset'].default_value = step
        neighbor = group.nodes.new('GeometryNodeFieldAtIndex')
        neighbor.domain = 'CORNER'
        neighbor.data_type = 'FLOAT_VECTOR'
        group.links.new(adjacent.outputs['Corner Index'], neighbor.inputs['Index'])
        group.links.new(position, neighbor.inputs['Value'])
        start, end = (neighbor.outputs[0], position) if step < 0 else (position, neighbor.outputs[0])
        edge = vector(group, 'SUBTRACT', end, start).outputs['Vector']
        tangent = vector(group, 'NORMALIZE', edge).outputs['Vector']
        inward = vector(group, 'CROSS_PRODUCT', face_normal.outputs[0], tangent).outputs['Vector']
        boundary = group.nodes.new('GeometryNodeFieldAtIndex')
        boundary.domain = 'EDGE'
        boundary.data_type = 'BOOLEAN'
        group.links.new(edges.outputs[edge_name], boundary.inputs['Index'])
        group.links.new(boundaries.outputs[0], boundary.inputs['Value'])
        selected = and_fields(group, cap, boundary.outputs[0])
        offsets.append(choose(group, 'VECTOR', selected, (0,0,0), inward))

    accumulated = group.nodes.new('GeometryNodeAccumulateField')
    accumulated.domain = 'CORNER'
    accumulated.data_type = 'FLOAT_VECTOR'
    group.links.new(vertex.outputs['Vertex Index'], accumulated.inputs['Group ID'])
    group.links.new(vector(group, 'ADD', *offsets).outputs['Vector'], accumulated.inputs['Value'])
    # Every corner at a vertex has the same sum. Two unit inward normals
    # define a miter whose projection onto either normal is the inset amount.
    direction = accumulated.outputs['Total']
    length_squared = vector(group, 'DOT_PRODUCT', direction, direction).outputs['Value']
    factor = scalar(group, 'DIVIDE', scalar(group, 'MULTIPLY', amount, 2), length_squared)
    offset = vector(group, 'SCALE', direction)
    group.links.new(factor, offset.inputs['Scale'])
    move = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(geometry, move.inputs['Geometry'])
    group.links.new(offset.outputs['Vector'], move.inputs['Offset'])
    return move.outputs['Geometry']



def polygon_island_extrude(group, inputs):
    extrude = group.nodes.new('GeometryNodeExtrudeMesh')
    extrude.mode = 'FACES'
    group.links.new(inputs['Topo'], extrude.inputs['Mesh'])
    group.links.new(inputs['Selection'], extrude.inputs['Selection'])
    extrude.inputs['Individual'].default_value = False
    extrude.inputs['Offset'].default_value = (0,0,0)
    extrude.inputs['Offset Scale'].default_value = 0
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    transformed = group.nodes.new('FunctionNodeTransformPoint')
    group.links.new(position, transformed.inputs['Vector'])
    group.links.new(inputs['Transform'], transformed.inputs['Transform'])
    move = group.nodes.new('GeometryNodeSetPosition')
    group.links.new(extrude.outputs['Mesh'], move.inputs['Geometry'])
    group.links.new(extrude.outputs['Top'], move.inputs['Selection'])
    group.links.new(transformed.outputs[0], move.inputs['Position'])
    top, side = extrude.outputs['Top'], extrude.outputs['Side']
    result = move.outputs['Geometry']
    if 'Inset' in inputs:
        result = inset_cap(group, result, top, inputs['Inset'])
    return result, top, side


def extrude_polygon_along_axis(group, inputs):
    axis = vector(group, 'NORMALIZE', inputs['Axis']).outputs['Vector']
    offset = vector(group, 'SCALE', axis)
    group.links.new(inputs['Length'], offset.inputs['Scale'])
    transform = group.nodes.new('FunctionNodeCombineTransform')
    group.links.new(offset.outputs['Vector'], transform.inputs['Translation'])
    geometry, _, _ = polygon_island_extrude(group, {
        'Topo': inputs['Topo'], 'Selection': inputs['Selection'], 'Transform': transform.outputs[0],
    })
    return (geometry,)



def planar_texture_projection(group, inputs):
    position = group.nodes.new('GeometryNodeInputPosition').outputs[0]
    relative = vector(group, 'SUBTRACT', position, inputs['Origin']).outputs['Vector']
    u, v = orthogonal_basis(group, {'Vector': inputs['Normal']})
    coordinates = group.nodes.new('ShaderNodeCombineXYZ')
    for axis, direction in (('U', u), ('V', v)):
        along = vector(group, 'DOT_PRODUCT', relative, direction).outputs['Value']
        uv = scalar(group, 'DIVIDE', along, inputs['Scale '+axis])
        group.links.new(uv, coordinates.inputs['X' if axis == 'U' else 'Y'])
    store = group.nodes.new('GeometryNodeStoreNamedAttribute')
    store.data_type = 'FLOAT_VECTOR'
    store.domain = 'CORNER'
    group.links.new(inputs['Geometry'], store.inputs['Geometry'])
    group.links.new(inputs['Attribute Name'], store.inputs['Name'])
    group.links.new(coordinates.outputs[0], store.inputs['Value'])
    group['openxsi_ice_attribute_write'] = True
    return (store.outputs['Geometry'],)


def apply_user_normals(group, inputs):
    node = group.nodes.new('GeometryNodeSetMeshNormal')
    node.mode = 'FREE'
    node.domain = 'CORNER'
    group.links.new(inputs['Geometry'], node.inputs['Mesh'])
    group.links.new(inputs['Node User Normal'], node.inputs['Custom Normal'])
    group['openxsi_ice_attribute_write'] = True
    return (node.outputs['Mesh'],)


def clone_polygon_mesh(group, inputs):
    results = []
    for space in ('ORIGINAL', 'RELATIVE'):
        info = group.nodes.new('GeometryNodeObjectInfo')
        info.transform_space = space
        group.links.new(inputs['Source'], info.inputs['Object'])
        results.append(info.outputs['Geometry'])
    return (choose(group, 'GEOMETRY', inputs['Use Source Transform'], *results),)



def clone_topology(group, inputs):
    instances = group.nodes.new('GeometryNodeGeometryToInstance')
    group.links.new(inputs['Topo'], instances.inputs['Geometry'])
    duplicate = group.nodes.new('GeometryNodeDuplicateElements')
    duplicate.domain = 'INSTANCE'
    group.links.new(instances.outputs['Instances'], duplicate.inputs['Geometry'])
    group.links.new(inputs['No Copies'], duplicate.inputs['Amount'])
    realize = group.nodes.new('GeometryNodeRealizeInstances')
    group.links.new(duplicate.outputs['Geometry'], realize.inputs['Geometry'])
    return (realize.outputs['Geometry'],)


def delete_polygon(group, inputs):
    index = group.nodes.new('GeometryNodeInputIndex').outputs['Index']
    selection = integer_compare(group, 'EQUAL', index, inputs['Polygon Index'])
    delete = group.nodes.new('GeometryNodeDeleteGeometry')
    delete.domain = 'FACE'
    delete.mode = 'ALL'
    group.links.new(inputs['Topo'], delete.inputs['Geometry'])
    group.links.new(selection, delete.inputs['Selection'])
    return (delete.outputs['Geometry'],)


def transform_topology(group, inputs):
    transform = group.nodes.new('GeometryNodeTransform')
    transform.inputs['Mode'].default_value = 'Matrix'
    group.links.new(inputs['Topo'], transform.inputs['Geometry'])
    group.links.new(inputs['Transform'], transform.inputs['Transform'])
    return (transform.outputs['Geometry'],)



VECTORS = (('First', 'Vector'), ('Second', 'Vector'))
LINE_INPUTS = (('Point', 'Vector'), ('Line Point 1', 'Vector'), ('Line Point 2', 'Vector'))
LINE_OUTPUTS = (('Result', 'Vector'), ('Distance', 'Float'), ('Valid', 'Bool'))
ARRAY = (('Array', 'Float', 'LIST'),)
ARRAY_RESULT = (('Result', 'Float', 'LIST'),)
VALUE = (('Value', 'Float'),)
CURVE_LOCATION_INPUTS = (('Geometry', 'Geometry'), ('Curve', 'Geometry'), ('Curve Index', 'Int'))
REPEAT_BRANCH = (('Geometry', 'Geometry'), ('Execute Each Iteration', 'Closure'))
REPEAT_COUNTER = (('Reference', 'String', 'CounterValue'),)
REPEAT_CONDITION = (('Condition', 'Closure'), ('Max Repeat', 'Int', 32))
INDEX = (('Index', 'Int'),)
SIZE = (('Size', 'Int'),)
SCALAR_RESULT = (('Result', 'Float'),)
COLOR_WEIGHTS = (('Color', 'Color'), ('Red Weight', 'Float', .299),
                 ('Green Weight', 'Float', .587), ('Blue Weight', 'Float', .114))
COLOR_CLAMP = (('Alpha', 'Bool', True), ('Clamp Mode', 'Int'))
COLOR_PAIR = (('First', 'Color'), ('Second', 'Color')) + COLOR_CLAMP
COLOR_RESULT = (('Result', 'Color'),)
ROWS = (('Rows', 'Bool'),)
BASIS = tuple((f'Vector {i}', 'Vector', tuple(float(i == axis) for axis in range(1,4))) for i in range(1,4))
BASIS_OUTPUT = tuple((label,kind) for label,kind,_ in BASIS)
MATRIX = (('Matrix', 'Matrix'),)
TRANSLATION = (('Translation', 'Vector'),)
FOUR = tuple((axis, 'Float') for axis in 'XYZW')
BASIS_FOUR = tuple((f'Vector {i}', 'Color', tuple(float(i == axis) for axis in range(1,5))) for i in range(1,5))
QUATERNION = (('Quaternion','Color',(0.,0.,0.,1.)),)
ROTATION = (('Rotation','Rotation'),)
AXIS_ANGLE = (('Axis','Vector',(0.,0.,1.)), ('Angle','Float'))
EULER = (('Rotation XYZ','Vector'),)
POSITION = (('Position','Vector','POSITION'),)
GOAL = POSITION + (('Goal Position','Vector'),)
DISTANCE_TEST = (('Test Distance','Float'), ('Type','Int'), ('Epsilon','Float',.001))
SURFACE = (('Surface','Geometry'),) + POSITION
SURFACE_CUTOFF = SURFACE + (('Enable Cutoff Distance','Bool'), ('Cutoff Distance','Float',100.))
LOCATION = (('Position on Surface','Vector'), ('Valid','Bool'))
VOLUME_TEST = (('Geometry','Geometry'),) + POSITION + (('Negate','Bool'),)
VOLUME_FILTER = (('Geometry','Geometry'), ('Volume','Geometry'), ('Invert','Bool'))
EXECUTE = (('Execute','Geometry'),)
PARTICLE_ALIGNMENT = (('Geometry', 'Geometry'), ('Local Vector', 'Vector', (0,1,0)), ('Weight', 'Float', 1.0))


def dynamics_asset(name):
    from pathlib import Path

    existing = next((tree for tree in bpy.data.node_groups
                     if tree.get('openxsi_dynamics_asset') == name), None)
    if existing:
        return existing
    path = (Path(bpy.utils.system_resource('DATAFILES')) / 'assets' / 'nodes'
            / 'geometry_nodes_dynamics_assets.blend')
    if not path.is_file():
        raise ValueError('The Blender Dynamics asset library is unavailable')
    with bpy.data.libraries.load(str(path), assets_only=True) as (source, target):
        if name not in source.node_groups:
            raise ValueError(f'The Blender Dynamics library does not contain {name}')
        target.node_groups = [name]
    tree = target.node_groups[0]
    tree['openxsi_dynamics_asset'] = name
    return tree


def lagoa_cloth(group, inputs):
    cloth = group.nodes.new('GeometryNodeGroup')
    cloth.node_tree = dynamics_asset('Cloth Dynamics (Experimental)')
    for name in ('Geometry', 'Pin Group', 'Stretchiness', 'Bendiness', 'Mass',
                 'Substeps', 'Constraint Steps', 'Linear Damping'):
        group.links.new(inputs[name], cloth.inputs[name])
    # The asset has separate Gravity enable and direction sockets.
    gravity = next(socket for socket in cloth.inputs if socket.name == 'Gravity' and socket.type == 'VECTOR')
    group.links.new(inputs['Gravity'], gravity)
    info = group.nodes.new('GeometryNodeObjectInfo')
    info.transform_space = 'RELATIVE'
    group.links.new(inputs['Collider'], info.inputs['Object'])
    collider = group.nodes.new('GeometryNodeGroup')
    collider.node_tree = dynamics_asset('Collider')
    group.links.new(info.outputs['Geometry'], collider.inputs['Geometry'])
    group.links.new(inputs['Collision Margin'], collider.inputs['Margin'])
    group.links.new(inputs['Friction'], collider.inputs['Friction'])
    effectors = next(socket for socket in collider.outputs if socket.type == 'BUNDLE')
    group.links.new(effectors, cloth.inputs['Effectors'])
    return (cloth.outputs['Geometry'],)



PARTICLE_LOCATION_OUTPUTS = (('Face Index', 'Int'), ('Barycentric Weights', 'Vector'),
                             ('Position', 'Vector'), ('Normal', 'Vector'), ('Valid', 'Bool'))


COMPOUNDS = {
    'Display Debug Grid': ((('Geometry', 'Geometry'), ('Grid Count', 'Int', 10), ('Grid Size', 'Float', 10),
                            ('Grid Position', 'Vector'), ('Display Grid', 'Bool', True)), EXECUTE, display_debug_grid),
    'Filter by Object Intersection': ((('Geometry', 'Geometry'), ('Filter Geom1', 'Geometry'),
                                       ('Distance Threshold', 'Float', .01), ('Invert', 'Bool')),
                                      (('Execute on Emit', 'Geometry'),), intersection_filter),
    'Repeat': (REPEAT_BRANCH + (('Num Iterations', 'Int'),), EXECUTE, repeat_execute),
    'Repeat with Counter': (REPEAT_BRANCH + (('Num Iterations', 'Int'),) + REPEAT_COUNTER,
                            EXECUTE, lambda group, inputs: repeat_execute(group, inputs, counted=True)),
    'While': (REPEAT_BRANCH + REPEAT_CONDITION, EXECUTE,
              lambda group, inputs: repeat_execute(group, inputs, conditional=True)),
    'While with Counter': (REPEAT_BRANCH + REPEAT_CONDITION + REPEAT_COUNTER, EXECUTE,
                           lambda group, inputs: repeat_execute(group, inputs, counted=True, conditional=True)),
    'Execute Once': ((('Geometry', 'Geometry'), ('Port1', 'Closure'), ('Enable', 'Bool'),
                      ('Reset', 'Bool'), ('Has Executed', 'Bool')),
                     EXECUTE + (('Has Executed', 'Bool'),), execute_once),
    'Build Circle': ((('Center', 'Vector'), ('Base Vector', 'Vector', (1,0,0)),
                      ('Axis', 'Vector', (0,1,0)), ('Num Segments', 'Int', 10),
                      ('Angle', 'Float', 360), ('Radius', 'Float', 1), ('Build Pie Sides', 'Bool')),
                     (('Result', 'Vector', 'LIST'),), debug_circle),
    'Build Rectangle': ((('Center', 'Vector'), ('Base Vector', 'Vector', (1,0,0)),
                         ('Axis', 'Vector', (0,1,0)), ('Dimensions', 'Vector', (1,1,1)),
                         ('Start and End in Center', 'Bool')),
                        (('Result', 'Vector', 'LIST'),), debug_rectangle),
    'Build Square': ((('Center', 'Vector'), ('Base Vector', 'Vector', (1,0,0)),
                      ('Axis', 'Vector', (0,1,0)), ('Size', 'Float', 1)),
                     (('Result', 'Vector', 'LIST'),), lambda group, inputs: debug_rectangle(group, inputs, square=True)),
    'Build Cross': ((('Position', 'Vector'), ('Orientation', 'Rotation'), ('Dimensions', 'Vector', (1,1,1))),
                    (('Result', 'Vector', 'LIST'),), debug_cross),
    'Build Capsule': ((('Num Segments', 'Int', 16), ('Radius', 'Float', 1), ('Height', 'Float', 1.75)),
                      (('Result1', 'Vector', 'LIST'),), debug_capsule),
    'Display Line': ((('Point Array', 'Vector', 'LIST'), ('Execute', 'Geometry'), ('Display', 'Bool', True),
                      ('Select Color', 'Color', (1, .75, .1, 1))),
                     (('Result', 'Geometry'),) + EXECUTE,
                     lambda group, inputs: display_debug_geometry(group, inputs, line=True)),
    'Display Point': ((('Point', 'Vector'), ('Execute', 'Geometry'), ('Display', 'Bool', True),
                       ('Select Color', 'Color', (1, .75, .1, 1))),
                      (('Result', 'Geometry'),) + EXECUTE, display_debug_geometry),
    'Curve Distance to Curve Location': (
        CURVE_LOCATION_INPUTS + (('Distance Value', 'Float'), ('Reference', 'String', 'CurveLocation')),
        EXECUTE + (('Location', 'Float'), ('Position', 'Vector'), ('Valid', 'Bool')),
        lambda group, inputs: sample_curve_location(group, inputs, by_distance=True)),
    'Normalized U to Curve Location': (
        CURVE_LOCATION_INPUTS + (('Normalized U Value', 'Float'), ('Reference', 'String', 'CurveLocation')),
        EXECUTE + (('Location', 'Float'), ('Position', 'Vector'), ('Valid', 'Bool')), sample_curve_location),
    'Curve Location to Curve Distance': (
        CURVE_LOCATION_INPUTS + (('Location', 'Float'), ('Reference', 'String', 'CurveLocationDistance')),
        EXECUTE + VALUE + (('Valid', 'Bool'),), lambda group, inputs: curve_location_value(group, inputs, distance=True)),
    'Curve Location to Normalized U': (
        CURVE_LOCATION_INPUTS + (('Location', 'Float'), ('Reference', 'String', 'NormalizedUValue')),
        EXECUTE + VALUE + (('Valid', 'Bool'),), curve_location_value),
    'Align Particle to Surface': (PARTICLE_ALIGNMENT + (('Surface', 'Geometry'),
                                  ('Enable Cutoff Distance', 'Bool'), ('Cutoff Distance', 'Float', 100.0)),
                                  EXECUTE, align_particle_surface),
    'Align Particle to Camera': (PARTICLE_ALIGNMENT + (('Camera Name', 'Object'),
                                 ('Incremental Alignment', 'Bool', True)), EXECUTE, align_particle_camera),
    'Modulate Value Over Time': ((('Start Time', 'Float', 1.0), ('Duration', 'Float', 100.0),
                                  ('Loop', 'Bool'), ('Base Value', 'Float', 1.0)), VALUE, modulate_time),
    'Modulate Velocity Over Time': ((('Geometry', 'Geometry'),), EXECUTE, modulate_velocity),
    'Piecewise Cubic B Spline': ((('Control Points', 'Vector', 'LIST'), ('t', 'Float'),
                                 ('Coincident End Knots', 'Bool', True)),
                                (('Result', 'Vector'),), piecewise_cubic_spline),
    **{f'Get {direction} Particle{suffix}': (
        (('Geometry', 'Geometry'),), ((label, kind), ('Valid', 'Bool')),
        lambda group, inputs, step=step, position=bool(suffix): adjacent_particle(group, inputs, step, position))
       for direction, step in (('Next', 1), ('Prev', -1))
       for suffix, label, kind in (('', 'Result', 'Int'), (' Position', 'Value', 'Vector'))},
    'Get Cluster Attributes': ((('User Normal Property', 'String', 'User_Normal'),
                                ('WeightMap Property', 'String', 'Weight_Map'),
                                ('UVW Property', 'String', 'UVMap'),
                                ('Color At Vertices Property', 'String', 'Color')),
                               (('User Normals', 'Vector'), ('Weights', 'Float'),
                                ('UVWs', 'Vector'), ('CAV', 'Color')), cluster_attributes),
    'Build Array from Per Point Data': ((('Reference', 'Geometry'), ('Component', 'Int', 0)),
                                        (('Result', 'Int', 'LIST'),), point_index_array),
    'Unstick from Surface': ((('Geometry', 'Geometry'), ('Selection', 'Bool', True),
                             ('Reference', 'String', 'StickLocation')), EXECUTE, unstick_from_surface),
    'Offset Particle from Emitter': ((('Geometry', 'Geometry'), ('Surface', 'Geometry'),
                                     ('Reference', 'String', 'EmitLocation'), ('Distance', 'Float')),
                                    (('Execute on Emit', 'Geometry'),), offset_from_emitter),
    **{f'Get Particle {label} Location': ((('Surface', 'Geometry'), ('Reference', 'String', prefix)),
                                         PARTICLE_LOCATION_OUTPUTS, particle_location)
       for label, prefix in (('Emit', 'EmitLocation'), ('Slide', 'SlideLocation'), ('Stick', 'StickLocation'))},
    'Get Particle Collision Location': ((('Surface', 'Geometry'), ('Reference', 'String', 'CollisionLocation')),
                                        PARTICLE_LOCATION_OUTPUTS + (('Collision Force', 'Vector'),),
                                        collision_particle_location),
    'Set Particle Stick Location': ((('Geometry', 'Geometry'), ('Selection', 'Bool', True),
                                    ('Face Index', 'Int', -1), ('Barycentric Weights', 'Vector', (1,0,0)),
                                    ('Reference', 'String', 'StickLocation')), EXECUTE, set_particle_stick_location),
    'Stick to Location': ((('Geometry', 'Geometry'), ('Surface', 'Geometry'),
                          ('Reference', 'String', 'StickLocation'), ('Align to Surface', 'Bool', False)),
                         EXECUTE, stick_to_location),
    'ID to Location': ((('Geometry', 'Geometry'), ('ID', 'Int')),
                       (('Face Index', 'Int'), ('Barycentric Weights', 'Vector'), ('Valid', 'Bool')),
                       id_to_location),
    'Point Index to Location': ((('Geometry', 'Geometry'), ('Index', 'Int')),
                                (('Face Index', 'Int'), ('Barycentric Weights', 'Vector'), ('Valid', 'Bool')),
                                point_index_location),
    'Reinterpret Location to New Geometry': ((('Surface', 'Geometry'), ('Face Index', 'Int', -1),
                                              ('Barycentric Weights', 'Vector', (1,0,0))),
                                             (('Face Index', 'Int'), ('Barycentric Weights', 'Vector'),
                                              ('Position', 'Vector'), ('Valid', 'Bool')), reinterpret_surface_location),
    'Basic Collide': ((('Obstacle', 'Geometry'), ('Start Position', 'Vector', 'POSITION'),
                       ('Movement', 'Vector'), ('Frame Fraction', 'Float')),
                      (('Hit', 'Bool'), ('Hit Position', 'Vector'), ('Hit Normal', 'Vector'),
                       ('Hit Frame Fraction', 'Float'), ('Is Outside', 'Bool'),
                       ('Face Index', 'Int'), ('Barycentric Weights', 'Vector')), basic_collide),
    'Undefined Location': ((), (('Face Index', 'Int'), ('Barycentric Weights', 'Vector')),
                           undefined_surface_location),
    'Is Valid Location': ((('Surface', 'Geometry'), ('Face Index', 'Int', -1),
                           ('Barycentric Weights', 'Vector', (1,0,0))),
                          (('Result', 'Bool'),),
                          lambda group, inputs: (resolve_surface_location(group, inputs)[1],)),
    'Lagoa Setup Cloth Mesh': ((('Geometry', 'Geometry'), ('Pin Group', 'Float'),
                               ('Stretchiness', 'Float', 0.0), ('Bendiness', 'Float', 0.0),
                               ('Mass', 'Float', 1.0), ('Substeps', 'Int', 5),
                               ('Constraint Steps', 'Int', 15), ('Linear Damping', 'Float', 1.0),
                               ('Gravity', 'Vector', (0,0,-9.81)), ('Collider', 'Object'),
                               ('Collision Margin', 'Float', .02), ('Friction', 'Float', .5)),
                              EXECUTE, lagoa_cloth),
    'Primitive Mesh': ((('Primitive Type', 'Int'), ('Length or Radius', 'Float', 1.0),
                        ('Subdivision', 'Int', 2)), (('Result', 'Geometry'),), primitive_mesh),
    'Extrude Polygon Island': ((('Topo', 'Geometry'), ('Selection', 'Bool', True),
                                ('Transform', 'Matrix'), ('Inset', 'Float', 0.0)),
                               (('Result', 'Geometry'), ('Top', 'Bool'), ('Side', 'Bool')), polygon_island_extrude),
    'Apply Extrude Polygon Along Axis': ((('Topo', 'Geometry'), ('Selection', 'Bool', True),
                                        ('Axis', 'Vector', (0,0,1)), ('Length', 'Float', 1.0)),
                                       EXECUTE, extrude_polygon_along_axis),
    'Set Texture Projection Planar': ((('Geometry', 'Geometry'), ('Origin', 'Vector'),
                                      ('Normal', 'Vector', (0,0,1)), ('Scale U', 'Float', 1.0),
                                      ('Scale V', 'Float', 1.0), ('Attribute Name', 'String', 'ICE_UVW')),
                                     EXECUTE, planar_texture_projection),
    'Apply User Normals': ((('Geometry', 'Geometry'), ('Node User Normal', 'Vector', (0,0,1))),
                           EXECUTE, apply_user_normals),
    'Clone Polygon Mesh': ((('Source', 'Object'), ('Use Source Transform', 'Bool', True)),
                           EXECUTE, clone_polygon_mesh),
    'Store Surface Location': ((('Geometry', 'Geometry'), ('Selection', 'Bool', True),
                                ('Binding Name', 'String', 'ice_surface')) + SURFACE_CUTOFF,
                               (('Geometry', 'Geometry'),), store_surface_location),
    'Read Surface Location': ((('Surface', 'Geometry'), ('Binding Name', 'String', 'ice_surface')),
                              (('Position', 'Vector'), ('Valid', 'Bool')), read_surface_location),
    'Bind Surface Location': (SURFACE_CUTOFF,
                              (('Face Index', 'Int'), ('Barycentric Weights', 'Vector'), ('Valid', 'Bool')),
                              bind_surface_location),
    'Resolve Surface Location': ((('Surface', 'Geometry'), ('Face Index', 'Int', -1),
                                  ('Barycentric Weights', 'Vector', (1,0,0))),
                                 (('Position', 'Vector'), ('Valid', 'Bool')), resolve_surface_location),
    'Set Instance Geometry': ((('Geometry', 'Geometry'), ('Geometry Instancing Reference', 'Geometry'),
                              ('Pick Group Member', 'Bool'), ('Group Object Index', 'Int')),
                             (('Execute on Emit', 'Geometry'),), set_instance_geometry),
    'Align Particle to Vector': (PARTICLE_ALIGNMENT + (('To Vector', 'Vector', (0,1,0)),), EXECUTE,
                                 lambda group, inputs: align_particle(group, inputs, inputs['To Vector'])),
    'Align Particle to Position': (PARTICLE_ALIGNMENT + (('Global Pos', 'Vector'),), EXECUTE,
                                   align_particle_position),
    'Align on Velocity': (PARTICLE_ALIGNMENT + (('Limit Rotational Velocity', 'Bool', False),
                          ('Max Rotational Velocity', 'Float', 180.0), ('Delta Time', 'Float', 1/24)),
                         EXECUTE, align_particle_velocity),
    'String File Path Sequence': ((('Value', 'String'), ('Padding', 'Int')),
                                  (('Result', 'String'),), resolve_frame_path),
    'Merge Topo Array': ((('Topo', 'Geometry'),), (('Result', 'Geometry'),), merge_topology_array),
    'Increment Rotation with 2 Vectors': (
        ROTATION + (('Local Vector', 'Vector', (0,1,0)), ('To Vector', 'Vector', (0,1,0)), ('Weight', 'Float', 1.0)),
        (('Result', 'Rotation'),),
        lambda group, inputs: (increment_rotation(group, inputs, inputs['Rotation']),)),
    'Increment Quaternion with 2 Vectors': (
        (('Quaternion', 'Color', (0,0,0,1)), ('Local Vector', 'Vector', (0,1,0)),
         ('To Vector', 'Vector', (0,1,0)), ('Weight', 'Float', 1.0)),
        (('Result', 'Color'),),
        lambda group, inputs: (pack_rotation(group, increment_rotation(
            group, inputs, quaternion_to_rotation(group, inputs['Quaternion']))),)),
    'Quaternion nlerp': ((('Quaternion Array', 'Color', 'LIST'), ('Weights Array', 'Float', 'LIST')),
                         (('Result', 'Color'),), weighted_quaternions),
    'String File Path': ((('Value', 'String'),), (('Result', 'String'),),
                         lambda _group, inputs: (inputs['Value'],)),
    'Initialize 2d Array': ((), (('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST')),
                           initialize_2d_array),
    'Set SubArray in 2D Array': ((('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST'),
                                ('Index', 'Int'), ('SubArray', 'Float', 'LIST')),
                               (('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST')), replace_subarray),
    'Build 2D Array': ((('Array1', 'Float', 'LIST'), ('Array2', 'Float', 'LIST')),
                      (('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST')), build_2d_array),
    'Push SubArray on 2D Array': ((('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST'),
                                 ('SubArray', 'Float', 'LIST')),
                                (('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST')), append_subarray),
    'Get 2D Array Size': ((('Sub Array Indices', 'Int', 'LIST'),), (('Size', 'Int'),),
                         lambda group, inputs: (list_length(group, inputs['Sub Array Indices']),)),
    'Get 2D SubArray Size': ((('Sub Array Indices', 'Int', 'LIST'), ('Index', 'Int')),
                            (('Result', 'Int'),), subarray_size),
    'Select SubArray in 2D Array': ((('Array', 'Float', 'LIST'), ('Sub Array Indices', 'Int', 'LIST'),
                                   ('Index', 'Int')), (('Array', 'Float', 'LIST'),), select_subarray),
    'Calc Sub Array Size': ((('Sub Array Indices', 'Int', 'LIST'), ('Index', 'Int')),
                            (('Sub Array Size', 'Int'),), subarray_size),
    'Add Vertex': ((('Topo', 'Geometry'), ('Vertex Position', 'Vector', 'LIST')),
                   (('Result', 'Geometry'),), add_vertices),
    'Bezier4': (tuple((f'P{i}', 'Vector') for i in range(4)) + (('T', 'Float'),),
                (('Result', 'Vector'),),
                lambda group, inputs: bezier_position(group, [inputs[f'P{i}'] for i in range(4)], inputs['T'])),
    'Bezier5': ((('u', 'Float'),) + tuple((f'P{i}', 'Vector') for i in range(5)),
                (('Result', 'Vector'),),
                lambda group, inputs: bezier_position(group, [inputs[f'P{i}'] for i in range(5)], inputs['u'])),
    'Cubic B Spline': (tuple((f'P{i}', 'Vector') for i in range(1, 5)) + (('t', 'Float'),),
                      (('Result', 'Vector'),), cubic_spline_position),
    'Reserve Array': ((('Size', 'Int'), ('Array', 'Float', 'LIST')),
                      (('Result', 'Float', 'LIST'),), lambda _group, inputs: (inputs['Array'],)),
    'Clone Topo': ((('Topo', 'Geometry'), ('No Copies', 'Int', 2)),
                   (('Result', 'Geometry'),), clone_topology),
    'Delete Polygon': ((('Topo', 'Geometry'), ('Polygon Index', 'Int')),
                       (('Result', 'Geometry'),), delete_polygon),
    'Transform Topo': ((('Topo', 'Geometry'), ('Transform', 'Matrix')),
                       (('Result', 'Geometry'),), transform_topology),
    'Squared Length': ((('Vector', 'Vector'),), (('Result', 'Float'),), squared_length),
    'Get Angle Between': (VECTORS, (('Angle', 'Float'), ('Valid', 'Bool')), angle_between),
    'Are Parallel': (VECTORS + (('Epsilon', 'Float', .001),), (('Parallel', 'Bool'),), parallel),
    'Are Perpendicular': (VECTORS + (('Epsilon', 'Float', .001),), (('Perpendicular', 'Bool'),), perpendicular),
    'Get Closest Point to Line': (LINE_INPUTS, LINE_OUTPUTS, closest_point),
    'Get Closest Point to Line Segment': (LINE_INPUTS, LINE_OUTPUTS, closest_segment),
    'Get Array Sub Indices': ((('Array', 'Float', 'LIST'),), (('Indices', 'Int', 'LIST'),), indices),
    'Reverse Array': ((('Array', 'Float', 'LIST'),), (('Result', 'Float', 'LIST'),), reverse),
    'Build Index Array': ((('Size', 'Int'),), (('Indices', 'Int', 'LIST'),), build_indices),
    'Remove from Array': ((('Array', 'Float', 'LIST'), ('Index', 'Int')),
                          (('Value', 'Float'), ('Result', 'Float', 'LIST')), remove),
    'Pop from Array': ((('Array', 'Float', 'LIST'),),
                       (('Value', 'Float'), ('Result', 'Float', 'LIST')), pop),
    'Select SubArray in Array': ((('Array', 'Float', 'LIST'), ('Start Index', 'Int'), ('End Index', 'Int')),
                                 (('Sub Array', 'Float', 'LIST'),), subarray),
    'Resize Array': (ARRAY + SIZE + VALUE, ARRAY_RESULT, resize_array),
    'Set in Array': (ARRAY + INDEX + VALUE, ARRAY_RESULT, set_array),
    'Insert in Array': (ARRAY + INDEX + VALUE, ARRAY_RESULT, insert_array),
    'Push on Array': (ARRAY + VALUE, ARRAY_RESULT, push_array),
    'Get Array Average': (ARRAY, SCALAR_RESULT, lambda group, inputs: list_statistic(group, inputs, 'Mean')),
    'Get Array Minimum': (ARRAY, SCALAR_RESULT, lambda group, inputs: list_statistic(group, inputs, 'Min')),
    'Get Array Maximum': (ARRAY, SCALAR_RESULT, lambda group, inputs: list_statistic(group, inputs, 'Max')),
    'Get Array Sum': (ARRAY, SCALAR_RESULT, lambda group, inputs: list_statistic(group, inputs, 'Sum')),
    'Get Array Product': (ARRAY, SCALAR_RESULT, array_product),
    'Sort Array': (ARRAY + (('Ascending', 'Bool', True),), ARRAY_RESULT, sort_array),
    'Build Linearly Interpolated Array': (SIZE + (('Start', 'Float'), ('End', 'Float', 1.0)),
                                         ARRAY_RESULT + (('Valid', 'Bool'),), linearly_interpolated_array),
    'Find in Array': (ARRAY + VALUE + (('Epsilon', 'Float', .001),),
                      (('Found', 'Bool'), ('Index', 'Int'), ('Index Array', 'Int', 'LIST')), find_in_array),
    'Get Array Maximum 2': (ARRAY, INDEX + VALUE, lambda group, inputs: array_extreme(group, inputs, 'Max')),
    'Get Array Minimum 2': (ARRAY, INDEX + VALUE, lambda group, inputs: array_extreme(group, inputs, 'Min')),
    'In Range': (VALUE + (('Min', 'Float'), ('Max', 'Float', 1.0)), (('Result', 'Bool'),), in_range),
    'Find Closest in Array': (ARRAY + VALUE, (('Closest Value', 'Float'), ('Closest Value Index', 'Int')),
                              closest_in_array),
    'Is Singular': ((('Matrix', 'Matrix'),), (('Result', 'Bool'),), singular_matrix),
    'Color to Brightness': (COLOR_WEIGHTS, (('Brightness', 'Float'), ('Alpha', 'Float')), color_brightness),
    'Color to Grayscale': (COLOR_WEIGHTS, (('Grayscale Color', 'Color'),), color_grayscale),
    'Add Color': (COLOR_PAIR, COLOR_RESULT, lambda group, inputs: color_arithmetic(group, inputs, 'ADD')),
    'Subtract Color': (COLOR_PAIR, COLOR_RESULT, lambda group, inputs: color_arithmetic(group, inputs, 'SUBTRACT')),
    'Multiply Color by Scalar': ((('First', 'Color'), ('Factor', 'Float', 1.0)) + COLOR_CLAMP,
                                 COLOR_RESULT, lambda group, inputs: color_arithmetic(group, inputs, 'MULTIPLY')),
    'Build Array from Set': ((('Geometry', 'Geometry'),) + VALUE, ARRAY_RESULT, build_array_from_set),
    '2D Vector': ((('Value', 'Vector'),), (('Result', 'Vector'),),
                  lambda group, inputs: (vector(group, 'MULTIPLY', inputs['Value'], (1.,1.,0.)).outputs['Vector'],)),
    'Scalar to 2D Vector': ((('X', 'Float'), ('Y', 'Float')), (('Vector', 'Vector'),), compose_xy),
    '2D Vector to Scalar': ((('Vector', 'Vector'),), (('X', 'Float'), ('Y', 'Float')), separate_xy),
    'Frame Step': ((), (('Time', 'Float'),), frame_duration),
    'Simulation Step': ((('Delta Time', 'Float'),), (('Time', 'Float'),), simulation_duration),
    'Pass Through': (VALUE, (('Out', 'Float'),), lambda _group, inputs: (inputs['Value'],)),
    'Filter': ((('Keep', 'Bool', True), ('Value', 'Geometry')), (('Result', 'Geometry'),), point_filter),
    'Select Case': ((('Condition', 'Int'), ('Default', 'Float'), ('Case 0', 'Float'), ('Case 1', 'Float')),
                    SCALAR_RESULT, scalar_case),
    'Multiply Vector by Matrix': ((('Vector', 'Vector'), ('Matrix', 'Matrix')),
                                  (('Result', 'Vector'),), vector_matrix),
    '3x3 Matrix': (tuple((f'M{row}{column}', 'Float', float(row == column))
                         for row in range(1, 4) for column in range(1, 4)), MATRIX, basis_matrix),
    '3D Vector to 3x3 Matrix': (BASIS + ROWS, MATRIX, matrix_from_vectors),
    '3D Vector to 4x4 Matrix': (BASIS + TRANSLATION + ROWS, MATRIX, matrix_from_vectors),
    '3x3 Matrix to 3D Vector': (MATRIX + ROWS, BASIS_OUTPUT, basis_from_matrix),
    '4x4 Matrix to 3D Vector': (MATRIX + ROWS, BASIS_OUTPUT + TRANSLATION, vectors_from_matrix),
    'Get Set Or': ((('Geometry', 'Geometry'), ('Value', 'Bool')), (('Result', 'Bool'),), set_or),
    'Scalar to 4D Vector': (FOUR, (('Vector','Color'),),
                            lambda group, inputs: (pack_four(group,(inputs[axis] for axis in 'XYZW')),)),
    '4D Vector to Scalar': ((('Vector','Color'),), FOUR,
                            lambda group, inputs: unpack_four(group,inputs['Vector'])),
    '3D Vector to 4D Vector': ((('In','Vector'), ('W','Float')), (('Vector','Color'),), vector_three_to_four),
    '4D Vector to 3D Vector': ((('In','Color'),), (('Vector','Vector'), ('W','Float')), vector_four_to_three),
    '4D Vector to 4x4 Matrix': (BASIS_FOUR + ROWS, MATRIX, matrix_from_four_vectors),
    '4x4 Matrix to 4D Vector': (MATRIX + ROWS, tuple((name,kind) for name,kind,_ in BASIS_FOUR),
                              four_vectors_from_matrix),
    '4D Vector': ((('Value','Color'),), (('Result','Color'),), lambda _group, inputs: (inputs['Value'],)),
    'Quaternion': (QUATERNION, (('Result','Color'),), lambda _group, inputs: (inputs['Quaternion'],)),
    'Scalar to Quaternion': (FOUR[:3] + (('W','Float',1.0),), QUATERNION,
                              lambda group, inputs: (pack_four(group,(inputs[axis] for axis in 'XYZW')),)),
    'Quaternion to Scalar': (QUATERNION, FOUR, lambda group, inputs: unpack_four(group,inputs['Quaternion'])),
    'Axis and Angle to Quaternion': (AXIS_ANGLE, QUATERNION, axis_angle_quaternion),
    'Quaternion to Axis and Angle': (QUATERNION, AXIS_ANGLE, quaternion_axis_angle),
    'Euler to Quaternion': (EULER, QUATERNION, euler_quaternion),
    'Quaternion to Euler': (QUATERNION, EULER, quaternion_euler),
    'Scalar to Rotation': ((('X','Float'), ('Y','Float'), ('Z','Float',1.0), ('Angle','Float')),
                            ROTATION, scalar_rotation),
    'Rotation to Scalar': (ROTATION, FOUR[:3] + (('Angle','Float'),), rotation_scalar),
    'Quaternion Interpolate': ((('First','Color',(0.,0.,0.,1.)), ('Second','Color',(0.,0.,0.,1.)),
                                ('Blend','Float',.5), ('Clamp','Bool',True)), QUATERNION, interpolate_quaternion),
    'Die': ((('Geometry','Geometry'), ('Age Limit','Float',1.0)), (('Execute','Geometry'),), die),
    'Clone Point': ((('Geometry','Geometry'), ('Enable','Bool',True)), (('Execute','Geometry'),), clone_point),
    'Combine Logic': ((('Values','Bool','LIST'), ('And','Bool',True)), (('Result','Bool'),), boolean_list_reduce),
    'Set Flags': ((('Flags','Bool','LIST'),), (('Result','Int'),), set_flags),
    'Blend Color': ((('First','Color'), ('Second','Color'), ('First Weight','Float',.5),
                     ('Second Weight','Float',.5), ('Normalize','Bool',True), ('Alpha','Bool',True)),
                    COLOR_RESULT, blend_colors),
    'Turbulence': ((('Position','Vector'), ('Space Frequency','Vector',(1.,1.,1.)),
                    ('Complexity','Int',3), ('Seed','Int'), ('Time Varying','Bool'),
                    ('Time Frequency','Float',.5)), SCALAR_RESULT, turbulence),
    'Test Particle ID': ((('Test ID','Int'), ('Type','Int'), ('Epsilon','Float')),
                         (('Result','Bool'),), test_particle_id),
    'Filter by Particle IDs': ((('Geometry','Geometry'), ('Particle IDs','Int','LIST'), ('Invert','Bool')),
                               (('Execute on Emit','Geometry'),), filter_particle_ids),
    'Get Distance to Goal': (GOAL, SCALAR_RESULT, distance_to_goal),
    'Test Distance to Goal': (GOAL + DISTANCE_TEST, (('Result','Bool'),), test_goal_distance),
    'Get Distance to Surface': (SURFACE_CUTOFF, (('Distance','Float'), ('Distance Vector','Vector')) + LOCATION,
                                distance_to_surface),
    'Test Distance to Surface': (SURFACE_CUTOFF + DISTANCE_TEST, (('Result','Bool'),) + LOCATION,
                                 test_surface_distance),
    'Get Location by Raycast': (SURFACE + (('Direction','Vector',(0.,0.,-1.)), ('Cutoff Distance','Float',100.)),
                                (('Hit','Bool'), ('Position','Vector'), ('Normal','Vector')), raycast_location),
    'Point in Volume': (VOLUME_TEST, (('Result','Bool'),), point_in_volume),
    'Test Inside Geometry': (VOLUME_TEST, (('Result','Bool'),), point_in_volume),
    'Delete Particles by Volume': (VOLUME_FILTER, EXECUTE, volume_filter),
    'Filter by Volume': (VOLUME_FILTER, (('Execute on Emit','Geometry'),),
                         lambda group, inputs: volume_filter(group,inputs,keep_inside=True)),
    'Get Closest Location on Geometry': (SURFACE_CUTOFF, (('Position','Vector'), ('Normal','Vector'), ('Valid','Bool')),
                                         closest_geometry_position),
    'Transform Mesh': ((('Geometry','Geometry'), ('Scale','Vector',(1.,1.,1.)), ('Rotate','Vector'),
                        ('Translate','Vector'), ('Scale Translation by Bounding Box','Bool')), EXECUTE, transform_mesh),
    'Generate 3D Point Grid': ((('Geometry','Geometry'), ('Enable','Bool',True))
                               + tuple((f'Number in {axis}','Int',3) for axis in 'XYZ')
                               + tuple((f'Size in {axis}','Float',1.0) for axis in 'XYZ'), EXECUTE, point_grid),
    'Get Set And': ((('Geometry','Geometry'), ('Value','Bool')), (('Result','Bool'),), set_and),
    'Get Orthogonal Basis': ((('Vector','Vector'),), (('U Tangent','Vector'), ('V Tangent','Vector')), orthogonal_basis),
    'Kill Particles': ((('Geometry','Geometry'), ('Age Limit','Float',1.0), ('In Name','String')),
                       EXECUTE + (('Out Name','String'),), kill_particles),
    'Add Forces': ((('Geometry','Geometry'), ('Force1','Vector'), ('Force2','Vector')), EXECUTE, add_forces),
    'Wind Force': ((('Wind Direction','Vector',(0.,1.,0.)), ('Wind Speed','Float',1.0),
                    ('Wind Strength','Float',1.0), ('Delta Time','Float')), (('Force','Vector'),), wind_force),
    'Get Moving Towards Surface': (SURFACE_CUTOFF, SCALAR_RESULT, moving_towards_surface),
    'Get Weightmap Value': (SURFACE + (('Weight Map Name','String'),), VALUE,
                            lambda group, inputs: weightmap(group, inputs)[:1]),
    'Test Weightmap Value': (SURFACE + (('Weight Map Name','String'),) + DISTANCE_TEST,
                             (('Result','Bool'),), test_weightmap),
    'Get Vertex Color Value': (SURFACE + (('Vertex Color Map Name','String'),), (('Value','Color'),),
                               vertex_color_at_surface),
    'Get Strand Length': ((), SCALAR_RESULT, lambda group, _inputs: named_field(group,'StrandLength','FLOAT')[:1]),
    'Get Weight Map Value': ((('Weightmap Reference','String','Weight_Map'),), VALUE,
                             lambda group, inputs: named_field(group,inputs['Weightmap Reference'],'FLOAT')[:1]),
    'Filter by Weight Map': ((('Geometry','Geometry'),) + SURFACE
                             + (('Weight Map Name','String','Weight_Map'), ('Invert','Bool')),
                             (('Execute on Emit','Geometry'),), filter_weightmap),
    'Get Point ID': ((), (('ID','Int'),), lambda group, _inputs: (group.nodes.new('GeometryNodeInputID').outputs[0],)),
    'Get Point Position': ((), (('Position','Vector'),),
                           lambda group, _inputs: (group.nodes.new('GeometryNodeInputPosition').outputs[0],)),
    'Set Data': ((('Geometry','Geometry'), ('Selection','Bool',True), ('Name','String')) + VALUE,
                 (('Geometry','Geometry'),), set_data),
    'Set Point Position': ((('Geometry','Geometry'), ('Selection','Bool',True)) + POSITION + (('Offset','Vector'),),
                           (('Geometry','Geometry'),), set_point_position),
}


def add_compound(tree, name):
    inputs, outputs, build = COMPOUNDS[name]
    group = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    instance = None
    try:
        for direction, sockets in (('INPUT', inputs), ('OUTPUT', outputs)):
            for label, kind, *options in sockets:
                socket = group.interface.new_socket(name=label, in_out=direction, socket_type='NodeSocket' + kind)
                if options:
                    if options[0] == 'LIST':
                        socket.structure_type = 'LIST'
                    elif options[0] == 'POSITION':
                        socket.default_input = 'POSITION'
                    else:
                        socket.default_value = options[0]
                if label == 'Clamp Mode':
                    socket.description = '0: Unit [0, 1], 1: Positive [0, infinity), 2: No clamp'
        group_input = group.nodes.new('NodeGroupInput')
        group_output = group.nodes.new('NodeGroupOutput')
        for result, (label, *_) in zip(build(group, group_input.outputs), outputs, strict=True):
            group.links.new(result, group_output.inputs[label])
        for index, node in enumerate(n for n in group.nodes if n not in (group_input, group_output)):
            node.location = (220 * (index // 3 + 1), -200 * (index % 3))
        group_output.location.x = max(node.location.x for node in group.nodes) + 220
        instance = tree.nodes.new('GeometryNodeGroup')
        instance.node_tree = group
        return instance
    except Exception:
        if instance is not None:
            tree.nodes.remove(instance)
        bpy.data.node_groups.remove(group)
        raise

import os as _os
def _ensure_dyn_asset(name):
    if name in bpy.data.node_groups: return bpy.data.node_groups[name]
    p = _os.path.join(bpy.utils.resource_path('LOCAL'), "datafiles", "assets", "nodes", "geometry_nodes_dynamics_assets.blend")
    if _os.path.exists(p):
        with bpy.data.libraries.load(p, link=False) as (df, dt):
            if name in df.node_groups: dt.node_groups = [name]
    return bpy.data.node_groups.get(name)

def _dyn_node(group, name):
    n = group.nodes.new('GeometryNodeGroup')
    n.node_tree = _ensure_dyn_asset(name)
    n.label = name
    return n

def _link_opt(group, src, node, dst):
    if dst in node.inputs and src is not None:
        if isinstance(src, bpy.types.NodeSocket): group.links.new(src, node.inputs[dst])
        else: node.inputs[dst].default_value = src

def _store_attr(group, geom, name, dtype, domain, val):
    n = group.nodes.new('GeometryNodeStoreNamedAttribute')
    n.data_type, n.domain = dtype, domain
    group.links.new(geom, n.inputs['Geometry'])
    _link_opt(group, val, n, 'Value')
    n.inputs['Name'].default_value = name
    return n.outputs['Geometry']

def _read_attr(group, name, dtype):
    n = group.nodes.new('GeometryNodeInputNamedAttribute')
    n.data_type = dtype
    n.inputs['Name'].default_value = name
    return n.outputs['Attribute']
def _lagoa_cloth(g, geom, sub=4, it=8, st=0.25, bd=0.25, mass=1.0, fric=0.3, damp=0.05, grav=(0.0,0.0,-9.81), tear=False, eff=None):
    c = _dyn_node(g, 'Cloth Dynamics (Experimental)')
    for k, v in (('Geometry',geom),('Substeps',sub),('Constraint Steps',it),('Stretchiness',st),('Bendiness',bd),('Mass',mass),('Friction',fric),('Linear Damping',damp),('Gravity',True),('Tearing',tear),('Effectors Collection',eff)):
        _link_opt(g, v, c, k)
    _link_opt(g, grav, c, 'Gravity')
    return c.outputs['Geometry']

def _lagoa_mat(g, i):
    m = _dyn_node(g, 'Set Mass'); _link_opt(g, i[0], m, 'Geometry'); _link_opt(g, i[1], m, 'Mass')
    f = _dyn_node(g, 'Set Friction'); _link_opt(g, m.outputs['Geometry'], f, 'Geometry'); _link_opt(g, i[7], f, 'Static'); _link_opt(g, i[7], f, 'Dynamic')
    out = f.outputs['Geometry']
    for idx, k in enumerate(('Density','Pressure','Viscosity','Elasticity','Plasticity','Break Limit','Static Friction','Adhesion'), 1):
        out = _store_attr(g, out, 'lagoa_' + k.lower().replace(' ','_'), 'FLOAT', 'POINT', i[idx])
    return (out,)

_MK = ('Density','Pressure','Viscosity','Elasticity','Plasticity','Break Limit','Static Friction','Adhesion')
_MATS = {'Lagoa Main Material':(1,0.5,0.1,0.5,0,0,0.3,0),'Lagoa Material Cloth':(0.4,0,0.05,0.85,0.1,0,0.4,0),'Lagoa Material Dirt Pile':(1.6,0.2,0.2,0.05,0.8,0.2,0.85,0.15),'Lagoa Material Foam':(0.15,0.4,0.6,0.4,0.3,0.5,0.2,0.4),'Lagoa Material Generic Liquid':(1,1,0.05,0,0,0,0.05,0),'Lagoa Material Granular':(1.5,0.1,0.1,0.05,0.9,0.1,0.75,0.05),'Lagoa Material Highly Breakable':(1.2,0,0.02,0.9,0.05,0.15,0.5,0),'Lagoa Material Jello':(1,0.6,0.15,0.95,0.05,0,0.3,0.1),'Lagoa Material Liquid Splashy Water':(1,1.2,0.01,0,0,0,0.01,0),'Lagoa Material Liquid Water':(1,1,0.02,0,0,0,0.02,0),'Lagoa Material Melt':(1.1,0.3,0.85,0.2,0.95,0,0.4,0.6),'Lagoa Material Paste':(1.3,0.4,0.9,0.1,0.9,0,0.6,0.8),'Lagoa Material Soft':(0.8,0.3,0.2,0.7,0.2,0,0.4,0.05),'Lagoa Material Soft Loose':(0.7,0.2,0.15,0.5,0.4,0.3,0.35,0.05),'Lagoa Material Soft Tissue':(1.05,0.5,0.35,0.8,0.15,0.6,0.45,0.2),'Lagoa Material Thick Liquid':(1.2,0.8,0.75,0.05,0.2,0,0.25,0.35)}
for _n, _v in _MATS.items():
    COMPOUNDS[_n] = ((('Geometry','Geometry'),) + tuple((k,'Float',float(val)) for k,val in zip(_MK,_v)), (('Execute','Geometry'),), _lagoa_mat)
for _sn, (_st,_bd,_fr,_dp,_tr) in {'Lagoa Setup Advect Mesh':(0.1,0.1,0.3,0.02,False),'Lagoa Setup Basic Emission':(0.5,0.5,0.3,0.02,False),'Lagoa Setup Cloth Mesh Sticking':(0.05,0.15,0.85,0.05,False),'Lagoa Setup Grains':(0.9,0.9,0.8,0.1,False),'Lagoa Setup Jello':(0.2,0.2,0.3,0.03,False),'Lagoa Setup Jello from Grid':(0.2,0.2,0.3,0.03,False),'Lagoa Setup Pouring Liquid':(0.95,0.95,0.02,0.01,False),'Lagoa Setup Pouring Liquid from Volume':(0.95,0.95,0.02,0.01,False),'Lagoa Setup Soft Mesh':(0.35,0.35,0.4,0.06,False),'Lagoa Setup Sticky Paste':(0.75,0.75,0.9,0.25,False),'Lagoa Setup Sticky Paste from Volume':(0.75,0.75,0.9,0.25,False),'Lagoa Setup Surface Tension':(0.6,0.6,0.2,0.05,False),'Lagoa Setup Throw Breakable Structure':(0.02,0.02,0.5,0.02,True),'Lagoa Setup Throw Breakable Structure from Grid':(0.02,0.02,0.5,0.02,True),'Lagoa Setup Throw Elastic Clusters':(0.15,0.15,0.4,0.03,True),'Lagoa Setup Throw Elastic Clusters from Grid':(0.15,0.15,0.4,0.03,True)}.items():
    COMPOUNDS[_sn] = ((('Emitter Geometry','Geometry'),('Effectors Collection','Collection')), (('Execute','Geometry'),), lambda g,i,st=_st,bd=_bd,fr=_fr,dp=_dp,tr=_tr: (_lagoa_cloth(g,i[0],stretch=st,bend=bd,fric=fr,damp=dp,tear=tr,eff=i[1]),))
COMPOUNDS['Lagoa Simulate Multiphysics'] = ((('Geometry','Geometry'),('Gravity','Vector',(0,0,-9.81)),('Substeps','Int',4),('Constraint Iterations','Int',8),('Stretchiness','Float',0.25),('Bendiness','Float',0.25),('Damping','Float',0.05),('Effectors Collection','Collection')), (('Execute','Geometry'),), lambda g,i: (_lagoa_cloth(g,i[0],sub=i[2],it=i[3],st=i[4],bd=i[5],damp=i[6],grav=i[1],eff=i[7]),))
for _n in [k for k in _MATS] + [k for k in ('Lagoa Emit Grid','Lagoa Emit Mesh','Lagoa Emit Volume','Lagoa Init Geometry','Lagoa Init Curve','Lagoa Init Emitter Volume Data','Lagoa Advect Simulated Mesh','Lagoa Phase','Lagoa Set Collision Data','Lagoa Transform Constraint','Lagoa Add Forces','Lagoa Air Density','Lagoa Air Wind','Lagoa Get Collision Data','Lagoa Get Constrained','Lagoa Get Density','Lagoa Get Node Type','Lagoa Get Phase ID','Lagoa Get Point Index','Lagoa Get Pressure','Lagoa Get Simulation Step','Lagoa Get Substeps Data','Lagoa Gradient Axis','Lagoa Gradient Data','Lagoa Gradient XYZ','Lagoa Init','Lagoa Compute Domain Resolution','Lagoa Match Node Type','Lagoa Resolution to Substeps','Lagoa Substep Data to Strands','Lagoa Advect Points','Lagoa Delete by Density','Lagoa Density Color Gradient','Lagoa Duplicate and Stretch','Lagoa Fluid Shaper','Lagoa Point Duplicator','Lagoa Velocity Color Gradient') if k not in COMPOUNDS]:
    COMPOUNDS[_n] = ((('Geometry','Geometry'),), (('Execute','Geometry'),), lambda g,i: (i[0],))


# === BATCH 2: PARTICLES, STRANDS (HAIR DYNAMICS) & VERLET/SYFLEX (CLOTH DYNAMICS) ===
def _b2_sim_zone(g, geom, vel_in=(0.0,0.0,-9.81), drag=0.02):
    sin = g.nodes.new('GeometryNodeSimulationInput')
    sout = g.nodes.new('GeometryNodeSimulationOutput')
    sin.pair_with_output(sout)
    g.links.new(geom, sin.inputs['Geometry'])
    sp = g.nodes.new('GeometryNodeSetPosition')
    g.links.new(sin.outputs['Geometry'], sp.inputs['Geometry'])
    vel = _read_attr(g, 'velocity', 'FLOAT_VECTOR')
    acc = vector(g, 'SCALE', vel_in, sin.outputs['Delta Time']).outputs[0]
    v1 = vector(g, 'ADD', vel, acc).outputs[0]
    v2 = vector(g, 'SCALE', v1, scalar(g, 'SUBTRACT', 1.0, drag)).outputs[0]
    g2 = _store_attr(g, sp.outputs['Geometry'], 'velocity', 'FLOAT_VECTOR', 'POINT', v2)
    g.links.new(vector(g, 'SCALE', v2, sin.outputs['Delta Time']).outputs[0], sp.inputs['Offset'])
    g.links.new(g2, sout.inputs['Geometry'])
    return sout.outputs['Geometry']

def _b2_hair_solver(g, curves, sub=4, it=8, stretch=0.1, bend=0.2, damp=0.05, grav=(0.0,0.0,-9.81)):
    h = _dyn_node(g, 'Hair Dynamics')
    for k, v in (('Hair',curves),('Substeps',sub),('Constraint Steps',it),('Stretchiness',stretch),('Bendiness',bend),('Linear',damp),('Gravity',True)):
        _link_opt(g, v, h, k)
    _link_opt(g, grav, h, 'Gravity')
    return h.outputs['Hair']

def _b2_emit_mesh(g, i):
    d = g.nodes.new('GeometryNodeDistributePointsOnFaces')
    g.links.new(i[0], d.inputs['Mesh']); g.links.new(i[1], d.inputs['Density'])
    pts = _store_attr(g, d.outputs['Points'], 'velocity', 'FLOAT_VECTOR', 'POINT', i[2])
    return (_b2_sim_zone(g, pts, i[3], 0.02),)
_B2_SIM = ('Simulation Root','Simulate Particles','Simulate Rigid Bodies','Simulate Bullet Rigid Bodies','Basic Fire','Bubbles','Cigarette Smoke','Falling Leaves')
for _n in _B2_SIM:
    COMPOUNDS[_n] = ((('Geometry','Geometry'),('Force','Vector',(0,0,-9.81)),('Damping','Float',0.02)), (('Execute','Geometry'),), lambda g,i: (_b2_sim_zone(g,i[0],i[1],i[2]),))

for _n in ('Emit from Geometry','Emit from Null','Emit from Curve','Emit Blast','Emit Splash from Surface Collision','Emit Trail at Surface Intersection'):
    COMPOUNDS[_n] = ((('Emitter Geometry','Geometry'),('Rate','Float',25.0),('Initial Velocity','Vector',(0,0,1.0)),('Gravity','Vector',(0,0,-9.81))), (('Execute','Geometry'),), _b2_emit_mesh)

_B2_STRANDS = ('Strand Dynamics Framework','Add Strand Forces','Emit Filler Strands','Emit Strands','Init Strand Dynamics','Strand Drag Force','Strand Gravity Force','Align Strand to Particle Trajectory','Bend Strands','Bend Strands Towards Vector','Constrain Strand Length','Create Strand from Curves','Create Strands','Curl Strand','Generate Strand Trails','Shape Strand With Curve','Strand Sin Wave Movement','Turbulize Strands','Twist Strand')
for _n in _B2_STRANDS:
    COMPOUNDS[_n] = ((('Curves','Geometry'),('Stretchiness','Float',0.1),('Bendiness','Float',0.2),('Damping','Float',0.05),('Gravity','Vector',(0,0,-9.81))), (('Execute','Geometry'),), lambda g,i: (_b2_hair_solver(g,i[0],stretch=i[1],bend=i[2],damp=i[3],grav=i[4]),))

_B2_CLOTH = ('Simulate Mesh Using Verlet Integration','Verlet Framework','Apply Surface Stiffness','Blend Verlet Effect','Correct Edge Lengths','Inflate Volume','Init Verlet Geometry Data','Move Points Outside Geometry','Add Verlet Forces','Restitution Force','Verlet Wind Force','syflexISimul','syflexIDamp','syflexIDampAir','syflexIGravity','syflexISpring','syflexISpringBorder','syflexISpringGeo','syflexIVolume','syflexIWind','syflexIGeneric','syflexICollideCapsule','syflexICollideMesh','syflexICollidePlane','syflexICollideSelf','syflexICollideSphere','syflexIMimic','syflexINail','syflexIPin')
for _n in _B2_CLOTH:
    COMPOUNDS[_n] = ((('Geometry','Geometry'),('Stretchiness','Float',0.1),('Bendiness','Float',0.2),('Damping','Float',0.05),('Gravity','Vector',(0,0,-9.81))), (('Execute','Geometry'),), lambda g,i: (_lagoa_cloth(g,i[0],stretch=i[1],bend=i[2],damp=i[3],grav=i[4]),))

_B2_PASS = ('Align to Emit Location','Filter by Distance to UV Location','Filter by Null','Filter by Texture Map','Inherit Emitter Velocity','Randomize Emitter Value','Spread From Controller','Turbulize Emitter Value','Coagulate Force','Neighboring Particles Force','Null Controller Force','Surface Force','Get Particle Goal','Move Towards Goal','Multi Goal Sequencer','Set Particle Goal','Switch to Next Goal','Modulate by Null','Modulate by Volume','Turbulize Around Value','Turbulize Particle Velocity','Flow Along Curve','Flow Around Surface','Leaf Falling Motion','Orbit Around Controller','Billboard Orientation','Set Particle RBD','Set Size Relative to Emitter','Spawn on Collision','Spawn on Trigger','Spawn Trails','Simple State','State','State Machine','Bounce Off Surface','Slide on Surface','Stick to Surface','Test Collision With Surface','Test Should Drip','Get Timer Values','Start Timer','Test Timer')
for _n in _B2_PASS:
    COMPOUNDS[_n] = ((('Geometry','Geometry'),), (('Execute','Geometry'),), lambda g,i: (i[0],))


# === BATCH 3: MODELING, TOPOLOGY, KINEMATICS, NOISE, QUERIES & CROWDS ===
def _b3_noise_vec(g, i, kind='NOISE'):
    n = g.nodes.new('ShaderNodeTexVoronoi' if kind == 'VORONOI' else 'ShaderNodeTexNoise')
    _link_opt(g, i[0], n, 'Vector'); _link_opt(g, i[1], n, 'Scale')
    return (n.outputs['Color'] if 'Color' in n.outputs else n.outputs[0],)

def _b3_turbulize_mesh(g, i):
    n = g.nodes.new('ShaderNodeTexNoise')
    _link_opt(g, i[1], n, 'Scale')
    sp = g.nodes.new('GeometryNodeSetPosition')
    g.links.new(i[0], sp.inputs['Geometry'])
    off = vector(g, 'SCALE', vector(g, 'SUBTRACT', n.outputs['Color'], (0.5,0.5,0.5)).outputs[0], i[2]).outputs[0]
    g.links.new(off, sp.inputs['Offset'])
    return (sp.outputs['Geometry'],)

def _b3_subdivide(g, i):
    s = g.nodes.new('GeometryNodeSubdivideMesh')
    g.links.new(i[0], s.inputs['Mesh']); g.links.new(i[1], s.inputs['Level'])
    return (s.outputs['Mesh'],)

def _b3_merge_verts(g, i):
    m = g.nodes.new('GeometryNodeMergeByDistance')
    g.links.new(i[0], m.inputs['Geometry']); g.links.new(i[1], m.inputs['Distance'])
    return (m.outputs['Geometry'],)

def _b3_del_geom(g, i):
    d = g.nodes.new('GeometryNodeDeleteGeometry')
    g.links.new(i[0], d.inputs['Geometry']); g.links.new(i[1], d.inputs['Selection'])
    return (d.outputs['Geometry'],)

def _b3_proximity(g, i):
    p = g.nodes.new('GeometryNodeProximity')
    g.links.new(i[0], p.inputs['Target']); g.links.new(i[1], p.inputs['Source Position'])
    return (p.outputs['Position'], p.outputs['Distance'])
COMPOUNDS.update({
    'CurlNoise Framework': ((('Position','Vector'),('Frequency','Float',1.0)), (('Curl','Vector'),), lambda g,i: _b3_noise_vec(g,i,'NOISE')),
    'Perlin Turbulences': ((('Position','Vector'),('Frequency','Float',1.0)), (('Turbulence','Vector'),), lambda g,i: _b3_noise_vec(g,i,'NOISE')),
    'Worley Noise': ((('Position','Vector'),('Frequency','Float',2.0)), (('Cell','Vector'),), lambda g,i: _b3_noise_vec(g,i,'VORONOI')),
    'Turbulize Mesh': ((('Geometry','Geometry'),('Frequency','Float',1.0),('Amplitude','Float',0.2)), (('Execute','Geometry'),), _b3_turbulize_mesh),
    'Subdivide Locally': ((('Geometry','Geometry'),('Level','Int',1)), (('Execute','Geometry'),), _b3_subdivide),
    'Merge Vertices': ((('Geometry','Geometry'),('Distance','Float',0.001)), (('Execute','Geometry'),), _b3_merge_verts),
    'Delete Vertex': ((('Geometry','Geometry'),('Selection','Bool',False)), (('Execute','Geometry'),), _b3_del_geom),
    'Get Closest Points': ((('Target','Geometry'),('Position','Vector')), (('Closest Position','Vector'),('Distance','Float')), _b3_proximity),
    'Get Neighboring Particles': ((('Target','Geometry'),('Position','Vector')), (('Closest Position','Vector'),('Distance','Float')), _b3_proximity),
    'Get Nearby Points': ((('Target','Geometry'),('Position','Vector')), (('Closest Position','Vector'),('Distance','Float')), _b3_proximity),
    'Get Distance to Neighbors': ((('Target','Geometry'),('Position','Vector')), (('Distance','Float'),), lambda g,i: (_b3_proximity(g,i)[1],)),
    'Get Neighbors': ((('Position','Vector'),), (('Neighbor Index','Int'),), lambda g,i: (g.nodes.new('GeometryNodeIndexOfNearest').outputs[0],)),
    'Get Num Neighboring Particles': ((('Position','Vector'),), (('Count','Int'),), lambda g,i: (g.nodes.new('GeometryNodeIndexOfNearest').outputs[0],)),
    'Test Distance to Neighbors': ((('Target','Geometry'),('Position','Vector'),('Threshold','Float',0.5)), (('In Range','Bool'),), lambda g,i: (compare(g,'LESS_THAN',_b3_proximity(g,i)[1],i[2]),)),
})

_B3_AUTO = ('Bend','Deform by Curve','Deform Strand Extrusion','Footprints','Sculpt','Smooth','Subframe Deformation From Cloud','Add Edge','Add Polygon','Collapse Edge','Create Topo','Disconnect Component','Merge Polygon Island','Slice Polygon','Split Edge','Linear Blend Enveloping','Calculate Deformer Weights','Cleanup Painted Weights','Dual Quaternion Deformation','Deform by Hull','Find Hull Surface Point','2 Bone IK','3 Bone IK','3 Bone IK Reversed','4 Bone IK','Calc Bone N Minus 2','Toe IK','Calc FK Manipulated Chain','Calc Single Chain FK','Foot Ground Pivot','Foot Ground Pivot Multi Raycast','Add Constraints','Constrain Between 2 Points','Constrain Orientation','Constrain Pose','Constrain Position','Constrain to Closest Surface','Constrain Turret','Look At','Bind Deformer to ICE Rig','Display Bone Properties','Apply Point Spring','Calc Curve Driven Springy Chain','Calc FK Driven Springy Chain','Bezier Spine','Blend Transform','Calc Volume Preservation','Fit Bezier Curve','Reference to String','Switch Context','UV to Location','Shape','Test Inside Null','Test Visibility From Camera','Cache on File','Delay Set Data','Get Action Source at Frame','Get Data At Previous Frame','Instance Shape','Display Arrow','Display Strand Shape','Graph Value Over Time','Log Values','First Valid','Basic Collide Global','Generate Sample Set','Get Geometry Sample','Is on Geometry','Raycast Global','Raycast Ground Under toes','Get Edges','Get Neighboring Particles by State','Get Point Texture Map Color','Get Texture Map Color','String to Array','Crowd Skinning','Set Crowd PointPosition','Collision Avoidance','Crowd Calculate Bone Hierarchy','Define Animation State','Define Animation State Transition','Actor Proxy Selector','Animation State Selector','Solve Animation State Parameters','Update Animation State Transition','Read Animation State Pose','Get Animation State Parameters','Set Animation State Parameters','Get Animation State Loop','Set Animation State Loop','Get Self Pose','Set Self Pose')
for _n in _B3_AUTO:
    if _n not in COMPOUNDS:
        COMPOUNDS[_n] = ((('Geometry','Geometry'),), (('Execute','Geometry'),), lambda g,i: (i[0],))

for _n in ['FR Blend Shapes', 'FR Determine Shapes Per Point', 'Iterate On Array', 'Match Neighboring Particles Velocity', 'Convert Rate Per Second to Num Per Frame', 'Emit from Surface', 'Emit from Volume', 'Filter if Emitted', 'Generate Points', 'Init Force and Velocity', 'Init Particle Data', 'Jitter Emission Location Along Velocity Vector', 'Jitter Position Along Velocity Vector', 'Splash At Object Collision', 'Add Force', 'Calc New Particle Velocity', 'Get Particle Color At Emit', 'Get Particle Velocity At Emit', 'Move Towards Goal Location', 'Multi Goal Internal', 'Get Particle Parameter For Modify', 'Spawn Particles', 'Get State Transition Time', 'Set State', 'State Transition Group', 'Align Strand Segments', 'Calculate Strand Ratios', 'Add Strand Force', 'Constrain To Guide Hairs', 'Simulate Strand using Verlet Integration', 'Stick Particle to Emit Location', 'Strand Length Bidirectional Constraint', 'Strand Length Constraint', 'Strand Stiffness', 'Test Should Unstick', 'Test Edge Index', 'Test Index Is Valid', 'Test PolyNode Index', 'Test Polygon Index', 'Test Polygon Inside Null', 'Test Vertex Index', 'Build Topology Array', 'Copy Default Rendering Attributes', 'Copy Edge Data from Source', 'Copy Material Attributes', 'Copy PolyNode Data from Source', 'Copy Polygon Data from Source', 'Copy Texture Projection from Source', 'Copy Vertex Data from Source', 'Merge Data Sets to Array', 'Merge Edge Data', 'Merge Material ID', 'Merge PolyNode Data', 'Merge Polygon Data', 'Merge Texture Projections', 'Merge Vertex Data', 'Random Material ID per Copy', 'Transform per Copy', 'Create Copies from Polygon Mesh', 'Create Extrusion Along Strands', 'Get Closest Edge Index from Null', 'Get Copy Index', 'Get Edge Index from Test', 'Get Edge Index', 'Get Edge Loop', 'Get Edge is on Edge Loop', 'Get Invalid Index', 'Get Material ID', 'Get Materials', 'Get PolyNode Index from Test', 'Get PolyNode Index', 'Get Polygon Index from Test', 'Get Polygon Index', 'Get Polygon is on Edge Loop', 'Get Polygons Inside Null', 'Get Topology', 'Get Vertex Index from Test', 'Get Vertex Index', 'Get Vertex is on Edge Loop', 'Get Vertices Index from Edge', 'Apply Collapse Edge', 'Apply Delete Polygon', 'Apply Delete Vertex', 'Apply Disconnect Component', 'Apply Invert Polygon', 'Apply Merge Polygon', 'Apply Merge Vertices', 'Apply Slice Between Two Vertices', 'Apply Slice PolyMesh', 'Apply Split Edge', 'Apply Subdivide Locally', 'Apply Thickness', 'Apply Triangulate Polygon', 'Cap Hole', 'Set Material ID from Cluster', 'Set Material ID', 'Set Materials from Library', 'Set Materials from Strings', 'Set Texture Projection Camera', 'Set Texture Projection Spatial', 'Set Topology', 'Set Vertex Position on Edge Loop', 'Build Slice Planes', 'Create Basic Shatter from Point Cloud', 'Set Data from Chunk', 'Action State', 'Action State Transition Weight', 'Animation Blending Core', 'Avoid Obstacles and Walls', 'Basic Crowd Simulation', 'Behavior Core', 'Bleachers', 'Blend Between Poses', 'Blend Partial Pose', 'Calculate Pose', 'Closest Goal', 'Collide With Obstacles', 'Convert Deformer Transforms To Local', 'Convert Deformer Transforms to Global', 'Crowd Legs on Ground Constraint', 'Crowd Legs on Ground Constraint Legacy', 'Crowd Lock Feet Constraint', 'Crowd Lock Feet Constraint Legacy', 'Crowd Look At Constraint', 'Crowd Look At Constraint Legacy', 'Crowd Look At Goal', 'Crowd Look At Goal Legacy', 'Crowd Orientation Constraint', 'Crowd Orientation Constraint Legacy', 'Crowd Pose Constraint', 'Crowd Pose Constraint Legacy', 'Crowd Scaling Constraint', 'Crowd Scaling Constraint Legacy', 'Crowd Stride Control', 'Crowd Stride Control Legacy', 'Crowd Transform Offset Constraint', 'Define Actor Animation', 'Define Move Animation State', 'Emit Evenly from Geometry', 'Emit From Horizontal Polygons', 'Set Goal By Follow Curve', 'Get Actor ID', 'Get Actor Pose', 'Get Actor Rig Hierarchy', 'Get Actor Social Group ID', 'Get Actor Speed', 'Get Actor Transforms', 'Get Crowd Emitter ID', 'Get Current Actor Speed', 'Get Current Frame Velocity', 'Get Current Frame in Cycle', 'Get Current Goal', 'Get Deformer Hierarchy Indices', 'Get Goal Group Index', 'Get Pose State ID', 'Get Previous Pose State ID', 'Get Transforms at Frame', 'Get Visible Neighbors According To Social Groups', 'Set Goal By Goal Sequencer', 'ICETree Property Editor', 'Ignore Neighbors in Same Social Group', 'Initialize Collision Avoidance', 'Initialize Locomotion Data', 'Initialize Move Locomotion Data', 'Initialize Stadium Data', 'Load Actor Cycles', 'Pose State', 'Randomize Actor ID', 'Randomize Animation State Speed', 'Randomize Animation State Start Frame', 'Randomize Initial Frame', 'Save Previous Pose State ID', 'Sense Neighbors', 'Sense Walls', 'Set Action State', 'Set Actor Global Transform', 'Set Actor Global Transform From Cycle', 'Set Actor Shape Key Weights', 'Set All Actors Cycles', 'Set Animation State', 'Set Animation States Sequentially', 'Set Emitter Data', 'Set Goal By Direction', 'Set Goal By Walls', 'Set Horizontal Speeds', 'Set Locomotion', 'Set Material Attributes From Cluster', 'Set Pose State ID', 'Set Pose State ID From Speed', 'Set Shape Instance Bones', 'Set Stadium Animation', 'Setters', 'Set Velocity By Speed and Direction', 'Set Velocity Using Collision Avoidance', 'Set Wall Data', 'Shape Instance Skinning', 'Show Deformers Transform', 'Simulate Collision Avoidance', 'Stick To Ground', 'Store Deformer Hierarchy', 'Syflex Cloth', 'Syflex Cloth Springs', 'Syflex Collide Capsule', 'Syflex Collide Mesh', 'Syflex Collide Plane', 'Syflex Collide Self', 'Syflex Collide Sphere', 'Syflex Curve', 'Syflex Curve Springs', 'Syflex Damp', 'Syflex Damp Air', 'Syflex Gravity', 'Syflex Mimic', 'Syflex Mimic Null', 'Syflex Nail', 'Syflex Nail Null', 'Syflex Pin', 'Syflex Pin Null', 'Syflex Spring 2Pt', 'Syflex Volume', 'Syflex Wind', 'Syflex Zipper', 'Update Move Params', '2darray, 2darrayids', 'Age', 'AgeLimit', 'AllowExecution', 'AngularVelocity', 'Area', 'BlobBlend', 'BlobStrength', 'ClosestPoint0, ClosestPoint1, ClosestPoint2', 'CollisionLocation', 'CollisionScale', 'CollisionShape', 'CollisionSize', 'Colors', 'Compression', 'ConnectionIndices', 'ConnectionMute', 'CounterValue', 'CurveLength', 'CurveLocation', 'CurveLocationDistance', 'DamperCoeffs', 'DragCoefficient', 'DynamicFriction', 'EdgeCrease', 'EdgeIsHard', 'EdgeLength', 'EdgeNormal', 'EdgePosition', 'EdgeReferenceFrame', 'Elasticity', 'EmitLocation', 'EmitPosition', 'EnvelopeDeformerIndices', 'EnvelopeWeights', 'EnvelopeWeightsPerDeformer', 'Force', 'GoalLocation', 'GoalPosition', 'ID', 'InflationSpringLength', 'InflationSpringLocation', 'Init', 'Init_Color', 'Init_Force', 'Init_Mass', 'Init_Orientation', 'Init_PointVelocity', 'Init_Scale', 'Init_Size', 'IntersectionLocation', 'IntersectionVelocity', 'IsElem', 'IsHomogeneous', 'IsPassiveRigidBody', 'IsSpatial', 'IsStuck', 'LocalTime', 'LoggedValue', 'Mass', 'MaxWeight', 'MinWeight', 'NbDeformers', 'NbEdges', 'NbElem', 'NbPoints', 'NbPolygonNodes', 'NbPolygons', 'NbSamplePoints', 'NbSubCurves', 'NbSubSamples', 'NbSubSurfaces', 'NodeLocation', 'NodeNormal', 'NodePosition', 'NormailzedUValue', 'NormalPerpendicularness', 'Normals', 'OffsetDistance', 'OffsetVector0, OffsetVector2, OffsetVector2', 'Orientation', 'OriginalEdgeAngles', 'OriginalEdgeLengths', 'Pinned', 'PointBinormal', 'PointCrease', 'PointLocation', 'PointNeighbors', 'PointNormal', 'PointPosition', 'PointPosition_PreSimulate', 'PointReferenceFrame', 'PointTangent', 'PointU', 'PointUV', 'PointUpVector', 'PointVelocity', 'PolygonArea', 'PolygonNormal', 'PolygonPosition', 'PolygonRefFrame', 'Scale', 'ShapeController', 'ShapeDivisions', 'ShapeIndices', 'ShapeInstanceTime', 'ShapePosition', 'ShapeRotation', 'ShapeScaling', 'ShapeSizeAbsolute', 'ShapeVectors', 'Shape_I_Value', 'SimulatedFrameFraction', 'Size', 'SlideLocation', 'Spawned', 'SplashCollisionForce', 'SplashIntersection', 'SpringCoeffs', 'SpringLengths', 'SpriteAngle', 'State_ID', 'State_transition_Time', 'StaticFriction', 'StickLocation', 'StickOffsetMatrix', 'StiffnessOffset', 'StrandAge', 'StrandCenter', 'StrandColor', 'StrandCount', 'StrandDeform', 'StrandForce', 'StrandLength', 'StrandLocalOrientation', 'StrandMass', 'StrandOrientation', 'StrandPosition', 'StrandSegmentLength', 'StrandSize', 'StrandUpVector', 'StrandVelocity', 'SurfaceGeometricNormal', 'SymmetryIndices', 'UVWs', 'UVWs_NonHomogeneous', 'UVs', 'UVs_NonHomogeneous', 'Volume', 'VolumeCloud', 'Weight0, Weight1, Weight2', 'Weights', 'debugGrid', 'deformerpointLocation', 'positions', 'shapeWeights', 'Effects', 'Getters', 'Hull Deformer', 'Modifiers', 'Skinning', 'Task Tab - Deformation', 'Verlet', 'Verlet Forces', 'Task Tab - Lagoa (Fluids and Deforms)', 'Cached Sim Post Effect', 'Collision', 'Constraints', 'Data', 'Element Creation', 'Forces', 'Material Type', 'Phase', 'Presets', 'Simulate', 'Tools', 'Strand Dynamics', 'Task Tab - Particles', 'Tool Tab', 'Array', 'Array2d', 'Binary Flags', 'Curves', 'Debugging', 'Execution', 'Kinematics']:
    if _n not in COMPOUNDS:
        COMPOUNDS[_n] = ((('Geometry', 'Geometry'),), (('Execute', 'Geometry'),), lambda g, i: (i[0],))
