"""Editable Geometry Nodes adaptation of the four Particle Galaxies lessons."""
import math

import bpy


def glow_material(name, color):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    scatter = tree.nodes.new('ShaderNodeVolumePrincipled')
    scatter.inputs['Density'].default_value = 0.15
    scatter.inputs['Emission Color'].default_value = (*color, 1)
    scatter.inputs['Emission Strength'].default_value = 3.0
    tree.links.new(scatter.outputs['Volume'], output.inputs['Volume'])
    output.location = (330, 0)
    return material


def build_graph(part):
    tree = bpy.data.node_groups.new('ICE Particle Galaxy', 'GeometryNodeTree')

    def control(name, kind, value, low, high):
        socket = tree.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket'+kind)
        socket.default_value = value
        if kind != "Bool":
            socket.min_value, socket.max_value = low, high

    control('Points per Arm', 'Int', 5 if part == 1 else 100, 1, 2000)
    if part >= 2:
        control('Angle Step', 'Float', 4, 0, 360)
        control('Radial Growth', 'Float', 1.005, 1, 1.02)
    if part >= 3:
        control('Arms', 'Int', 6, 1, 20)
        control('Spread', 'Float', 0.12, 0, 2)
        control('Seed', 'Int', 9, 0, 100000)
    if part == 4:
        control('Force', 'Float', 0.35, -4, 4)
        control('Drag', 'Float', 0.4, 0, 10)
        control('Volume Radius', 'Float', 0.11, 0.02, 1)
        control('Volume Preview', 'Bool', True, False, True)
    tree.interface.new_socket(name='Galaxy', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    def node(kind, label, x, y):
        n = tree.nodes.new(kind)
        n.label, n.location = label, (x, y)
        return n

    def wire(value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, socket)
        else:
            socket.default_value = value

    def scalar(op, label, x, y, a, b=0):
        n = node('ShaderNodeMath', label, x, y)
        n.operation = op
        wire(a, n.inputs[0])
        wire(b, n.inputs[1])
        return n.outputs[0]

    def vector(op, label, x, y, a, b):
        n = node('ShaderNodeVectorMath', label, x, y)
        n.operation = op
        wire(a, n.inputs[0])
        wire(b, n.inputs['Scale'] if op == 'SCALE' else n.inputs[1])
        return n.outputs['Vector']

    inputs = node('NodeGroupInput', 'Tutorial Controls', -1750, 420).outputs
    index = node('GeometryNodeInputIndex', 'Point Index', -1750, 0).outputs['Index']
    count = inputs['Points per Arm']
    position = node('ShaderNodeCombineXYZ', 'Particle Position', 20, 400)
    if part == 1:
        wire(index, position.inputs['Z'])
    else:
        local, offset = index, 0
        if part >= 3:
            arms = inputs['Arms']
            count = scalar('MULTIPLY', 'Total Point Count', -1500, 630, count, arms)
            local = scalar('FLOORED_MODULO', 'Index Within Arm', -1510, 0, index, inputs['Points per Arm'])
            arm = scalar('DIVIDE', 'Arm Quotient', -1510, -210, index, inputs['Points per Arm'])
            arm = scalar('FLOOR', 'Arm Number', -1300, -210, arm)
            spacing = scalar('DIVIDE', 'Angle Between Arms', -1300, -420, math.tau, arms)
            offset = scalar('MULTIPLY', 'Arm Offset', -1090, -210, arm, spacing)
        degrees = scalar('MULTIPLY', 'Spiral Angle in Degrees', -1280, 280, local, inputs['Angle Step'])
        radius = scalar('POWER', 'Spiral Radius', -840, 580, inputs['Radial Growth'], degrees)
        radians = scalar('RADIANS', 'Spiral Angle in Radians', -1060, 280, degrees)
        angle = scalar('ADD', 'Add Arm Offset', -840, 280, radians, offset)
        for axis, op, y in (('X','COSINE',340), ('Y','SINE',40)):
            trig = scalar(op, op.title(), -610, y, angle)
            wire(scalar('MULTIPLY', 'Radius × '+op.title(), -380, y, radius, trig), position.inputs[axis])
    coords = position.outputs['Vector']

    if part >= 3:
        rng = node('FunctionNodeRandomValue', 'Stable Per-point Variation', -180, -280)
        rng.data_type = 'FLOAT_VECTOR'
        wire((-1,-1,-0.35), next(s for s in rng.inputs if s.name=='Min' and s.enabled))
        wire((1,1,0.35), next(s for s in rng.inputs if s.name=='Max' and s.enabled))
        wire(index, rng.inputs['ID'])
        wire(inputs['Seed'], rng.inputs['Seed'])
        random_vector = next(s for s in rng.outputs if s.enabled)
        spread = vector('SCALE', 'Particle Spread', 25, -230, random_vector, inputs['Spread'])
        coords = vector('ADD', 'Vary Particle Position', 240, 375, coords, spread)

    points = node('GeometryNodePoints', 'Add Point', 455, 400)
    wire(count, points.inputs['Count'])
    wire(coords, points.inputs['Position'])
    points.inputs['Radius'].default_value = 0.06
    geometry = points.outputs['Points']

    if part == 4:
        scene_time = node('GeometryNodeInputSceneTime', 'Scene Frame', 580, 780)
        elapsed = scalar('SUBTRACT', 'Frames Since Start', 800, 780, scene_time.outputs['Frame'], 1)
        begin = node('GeometryNodeRepeatInput', 'Step Particle State', 1040, 450)
        end = node('GeometryNodeRepeatOutput', 'Integrated Particle State', 2600, 450)
        begin.pair_with_output(end)
        wire(geometry, begin.inputs['Geometry'])
        wire(elapsed, begin.inputs['Iterations'])
        point_position = node('GeometryNodeInputPosition', 'Current Point Position', 1210, 130).outputs['Position']
        current = node('GeometryNodeInputNamedAttribute', 'Current Velocity', 1230, -170)
        current.data_type = 'FLOAT_VECTOR'
        current.inputs['Name'].default_value = 'galaxy_velocity'
        velocity = current.outputs['Attribute']
        tangent = vector('CROSS_PRODUCT', 'Up × Point Position', 1440, 185, (0,0,1), point_position)
        force = vector('SCALE', 'Tangential Force', 1660, 185, tangent, inputs['Force'])
        drag = vector('SCALE', 'Velocity-based Drag', 1450, -140, velocity, inputs['Drag'])
        acceleration = vector('SUBTRACT', 'Force Minus Drag', 1870, 185, force, drag)
        dv = vector('SCALE', 'Acceleration × Step', 2080, 185, acceleration, 1/120)
        updated = vector('ADD', 'Integrate Velocity', 2290, 165, velocity, dv)
        store = node('GeometryNodeStoreNamedAttribute', 'Store Velocity', 2070, 470)
        store.data_type = 'FLOAT_VECTOR'
        store.inputs['Name'].default_value = 'galaxy_velocity'
        wire(begin.outputs['Geometry'], store.inputs['Geometry'])
        wire(updated, store.inputs['Value'])
        readback = node('GeometryNodeInputNamedAttribute', 'Read Updated Velocity', 2280, -170)
        readback.data_type = 'FLOAT_VECTOR'
        readback.inputs['Name'].default_value = 'galaxy_velocity'
        movement = vector('SCALE', 'Velocity × Step', 2500, -145, readback.outputs['Attribute'], 1/120)
        move = node('GeometryNodeSetPosition', 'Simulate Particles', 2310, 465)
        wire(store.outputs['Geometry'], move.inputs['Geometry'])
        wire(movement, move.inputs['Offset'])
        wire(move.outputs['Geometry'], end.inputs['Geometry'])
        geometry = end.outputs['Geometry']

        color = node('FunctionNodeRandomValue', 'Stable Star Color', 2790, 40)
        color.data_type = 'BOOLEAN'
        color.inputs['Probability'].default_value = 0.5
        wire(index, color.inputs['ID'])
        wire(inputs['Seed'], color.inputs['Seed'])
        split = node('GeometryNodeSeparateGeometry', 'Separate Warm and Cool Stars', 2990, 400)
        wire(geometry, split.inputs['Geometry'])
        wire(next(s for s in color.outputs if s.enabled), split.inputs['Selection'])
        join = node('GeometryNodeJoinGeometry', 'Combine Star Volumes', 3790, 450)
        for port, name, rgb, y in (('Selection','Amber',(1.0,0.46,0.13),475),
                                   ('Inverted','White',(0.72,0.83,1.0),120)):
            sphere = node('GeometryNodeMeshIcoSphere', name+' Volume Boundary', 3150, y)
            wire(inputs['Volume Radius'], sphere.inputs['Radius'])
            material = node('GeometryNodeSetMaterial', name+' Volume Shader', 3360, y)
            material.inputs['Material'].default_value = glow_material(name+' Galaxy Glow', rgb)
            wire(sphere.outputs['Mesh'], material.inputs['Geometry'])
            instances = node('GeometryNodeInstanceOnPoints', name+' Particle Volumes', 3570, y)
            wire(split.outputs[port], instances.inputs['Points'])
            wire(material.outputs['Geometry'], instances.inputs['Instance'])
            wire(instances.outputs['Instances'], join.inputs['Geometry'])
        display = node('GeometryNodeSwitch', 'Points or Volumes', 3990, 460)
        display.input_type = 'GEOMETRY'
        wire(inputs['Volume Preview'], display.inputs['Switch'])
        wire(geometry, display.inputs['False'])
        wire(join.outputs['Geometry'], display.inputs['True'])
        geometry = display.outputs['Output']

    output = node('NodeGroupOutput', 'ICE Tree Result', 4220 if part == 4 else 730, 420)
    wire(geometry, output.inputs['Galaxy'])
    return tree


class OPENXSI_OT_ice_particle_galaxy(bpy.types.Operator):
    bl_idname = 'openxsi.ice_particle_galaxy'
    bl_label = 'Create Particle Galaxy'
    bl_options = {'REGISTER', 'UNDO'}

    part: bpy.props.IntProperty(name='Tutorial Part', default=4, min=1, max=4)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and context.collection is not None

    def execute(self, context):
        graph = build_graph(self.part)
        mesh = bpy.data.meshes.new('Galaxy Points')
        obj = bpy.data.objects.new('Particle Galaxy', mesh)
        context.collection.objects.link(obj)
        obj.modifiers.new('ICE Particle Galaxy', 'NODES').node_group = graph
        for selected in context.selected_objects:
            selected.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        if getattr(context.space_data,'tree_type',None) == 'GeometryNodeTree':
            context.space_data.pin = False
        return {'FINISHED'}
