"""Live brick instancing on a grid sampled inside a closed mesh."""
import bpy


def legolize_tree():
    tree = bpy.data.node_groups.new('Legolize', 'GeometryNodeTree')
    interface = tree.interface
    interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    particles_panel = interface.new_panel('Particles Parameters')
    grid_panel = interface.new_panel('Grid Parameters')
    filter_panel = interface.new_panel('Filtering parameters')

    def control(name, socket_type, default, panel):
        socket = interface.new_socket(name=name, in_out='INPUT', socket_type=socket_type)
        socket.default_value = default
        interface.move_to_parent(socket, panel, len(panel.interface_items))
        return socket

    for name, default, low, high, panel in (
        ('Particles Size', 1.0, 0.02, 100.0, particles_panel),
        ('Space Between Particles', 0.0, 0.0, 100.0, particles_panel),
    ):
        socket = control(name, 'NodeSocketFloat', default, panel)
        socket.min_value, socket.max_value = low, high
    control('Color', 'NodeSocketColor', (0.36, 1.0, 0.2, 1.0), particles_panel)
    shape_socket = interface.new_socket(name='Shape', in_out='INPUT', socket_type='NodeSocketMenu')
    interface.move_to_parent(shape_socket, particles_panel, len(particles_panel.interface_items))
    control('Particles_Position', 'NodeSocketVector', (0, 0, 0), particles_panel)
    control('Orientation Axis', 'NodeSocketVector', (1, 0, 0), particles_panel)
    control('Orientation Angle', 'NodeSocketFloat', 0.0, particles_panel).subtype = 'ANGLE'
    instance_shape = interface.new_socket(name='Instance Shape', in_out='INPUT', socket_type='NodeSocketGeometry')
    interface.move_to_parent(instance_shape, particles_panel, len(particles_panel.interface_items))
    control('Studs', 'NodeSocketBool', False, particles_panel)
    control('Show Full Grid', 'NodeSocketBool', False, grid_panel)
    control('Fill Object', 'NodeSocketBool', False, grid_panel)
    for name in ('Thickness', 'BBox_boundaries'):
        socket = control(name, 'NodeSocketFloat', 0.0, grid_panel)
        socket.min_value, socket.max_value = (0.0 if name == 'Thickness' else -100.0), 100.0
    for axis in 'XYZ':
        control('Offset odds on '+axis, 'NodeSocketVector', (0, 0, 0), grid_panel)
    for axis in 'XYZ':
        socket = control('Grid Spacing '+axis, 'NodeSocketFloat', 0.0, grid_panel)
        socket.min_value, socket.max_value = -100.0, 100.0
    control('Enable Filter by Geometry', 'NodeSocketBool', False, filter_panel)
    control('Invert Filter', 'NodeSocketBool', False, filter_panel)
    filter_mesh = interface.new_socket(name='Filtering Geometry', in_out='INPUT',
                                       socket_type='NodeSocketGeometry')
    interface.move_to_parent(filter_mesh, filter_panel, 2)
    interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    tree['openxsi_legolize'] = True
    tree['openxsi_private_compound'] = True
    tree['openxsi_required_inputs'] = ['Geometry']

    def node(kind, label, x, y):
        result = tree.nodes.new(kind)
        result.label = label
        result.location = (x, y)
        return result

    def link(source, destination):
        tree.links.new(source, destination)

    group = node('NodeGroupInput', 'Source and Brick Controls', -1020, 320).outputs
    bounds = node('GeometryNodeBoundBox', 'Source Bounds', -810, -30)
    link(group['Geometry'], bounds.inputs['Geometry'])
    dimensions = node('ShaderNodeVectorMath', 'Bounds Dimensions', -1240, -750)
    dimensions.operation = 'SUBTRACT'
    link(bounds.outputs['Max'], dimensions.inputs[0])
    link(bounds.outputs['Min'], dimensions.inputs[1])
    midpoint = node('ShaderNodeMix', 'Bounds Center', -1240, -1100)
    midpoint.data_type = 'VECTOR'
    midpoint.inputs[0].default_value = 0.5
    for name, source in (('A', 'Min'), ('B', 'Max')):
        socket = next(s for s in midpoint.inputs if s.name == name and s.enabled)
        link(bounds.outputs[source], socket)
    mesh_size = node('GeometryNodeAttributeDomainSize', 'Source Mesh Size', -1240, -1450)
    mesh_size.component = 'MESH'
    link(group['Geometry'], mesh_size.inputs['Geometry'])
    extent = node('ShaderNodeVectorMath', 'Bounds Diagonal', -605, -30)
    extent.operation = 'DISTANCE'
    link(bounds.outputs['Min'], extent.inputs[0])
    link(bounds.outputs['Max'], extent.inputs[1])
    limit = node('ShaderNodeMath', 'Minimum Grid Spacing', -405, -30)
    limit.operation = 'DIVIDE'
    limit.inputs[1].default_value = 70
    link(extent.outputs['Value'], limit.inputs[0])
    size = node('ShaderNodeMath', 'Effective Brick Size', -205, -30)
    size.operation = 'MAXIMUM'
    link(limit.outputs[0], size.inputs[0])
    spacing = node('ShaderNodeMath', 'Particle Size Plus Spacing', -420, -255)
    spacing.operation = 'ADD'
    link(group['Particles Size'], spacing.inputs[0])
    link(group['Space Between Particles'], spacing.inputs[1])
    link(spacing.outputs[0], size.inputs[1])
    grid_spacing = node('ShaderNodeCombineXYZ', 'Grid Spacing by Axis', -10, -255)
    grid_steps = {}
    for index, axis in enumerate('XYZ'):
        interval = node('ShaderNodeMath', 'Spacing '+axis, -220, -270-145*index)
        interval.operation = 'ADD'
        link(size.outputs[0], interval.inputs[0])
        link(group['Grid Spacing '+axis], interval.inputs[1])
        grid_steps[axis] = interval.outputs[0]
        link(grid_steps[axis], grid_spacing.inputs[axis])

    proximity = node('GeometryNodeProximity', 'Distance to Source Surface', -180, 720)
    link(group['Geometry'], proximity.inputs['Geometry'])
    thickness = node('ShaderNodeMath', 'Effective Shell Thickness', -180, 100)
    thickness.operation = 'ADD'
    particle_layer = node('ShaderNodeMath', 'Surface Layer Width', -410, 110)
    particle_layer.operation = 'MULTIPLY'
    particle_layer.inputs[1].default_value = 1.5
    link(group['Particles Size'], particle_layer.inputs[0])
    link(particle_layer.outputs[0], thickness.inputs[0])
    link(group['Thickness'], thickness.inputs[1])
    shell = node('ShaderNodeMath', 'Within Surface Layer', 25, 730)
    shell.operation = 'LESS_THAN'
    link(proximity.outputs['Distance'], shell.inputs[0])
    link(thickness.outputs[0], shell.inputs[1])
    body = node('GeometryNodeMeshCube', 'Brick Body', -800, -395)
    stud = node('GeometryNodeMeshCylinder', 'Stud', -810, -695)
    stud.inputs['Vertices'].default_value = 16
    stud.inputs['Radius'].default_value = 0.25
    stud.inputs['Depth'].default_value = 0.16
    move = node('GeometryNodeTransform', 'Position Stud', -600, -695)
    move.inputs['Translation'].default_value = (0, 0, 0.51)
    link(stud.outputs['Mesh'], move.inputs['Geometry'])
    switch = node('GeometryNodeSwitch', 'Show Studs', -395, -650)
    switch.input_type = 'GEOMETRY'
    link(group['Studs'], switch.inputs['Switch'])
    link(move.outputs['Geometry'], switch.inputs['True'])
    brick = node('GeometryNodeJoinGeometry', 'Assemble Brick', -180, -445)
    link(body.outputs['Mesh'], brick.inputs['Geometry'])
    link(switch.outputs['Output'], brick.inputs['Geometry'])
    instances = node('GeometryNodeInstanceOnPoints', 'Place Particles', 465, 350)
    def grid_math(operation, label, x, y, left, right):
        calc = node('ShaderNodeMath', label, x, y)
        calc.operation = operation
        for socket, value in zip(calc.inputs, (left, right)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                link(value, socket)
        return calc.outputs[0]

    # Full Grid places a centered lattice directly, independent of voxel resolution.
    span = node('ShaderNodeSeparateXYZ', 'Source Span by Axis', -1450, -2400)
    link(dimensions.outputs['Vector'], span.inputs['Vector'])
    full_position = node('ShaderNodeCombineXYZ', 'Centered Grid Coordinates', 1250, -2400)
    index_field = node('GeometryNodeInputIndex', 'Full Grid Index', -1450, -3000).outputs['Index']
    stride = 1
    for row, axis in enumerate('XYZ'):
        y = -2400 - row * 240
        width = grid_math('ADD', 'Padded Span '+axis, -1240, y,
                          span.outputs[axis], group['BBox_boundaries'])
        width = grid_math('MAXIMUM', 'Nonnegative Span '+axis, -1240, y - 105, width, 0)
        spacing_floor = grid_math('DIVIDE', 'Spacing Limit '+axis, -1030, y, width, 70)
        step = grid_math('MAXIMUM', 'Full Grid Step '+axis, -820, y,
                         grid_steps[axis], spacing_floor)
        ratio = grid_math('DIVIDE', 'Rows Across '+axis, -610, y, width, step)
        count = grid_math('FLOOR', 'Whole Rows '+axis, -400, y, ratio, 0)
        count = grid_math('MAXIMUM', 'Nonnegative Rows '+axis, -190, y, count, 0)
        quotient = grid_math('DIVIDE', 'Index by Stride '+axis, 20, y, index_field, stride)
        row_index = grid_math('FLOOR', 'Row Index '+axis, 220, y, quotient, 0)
        lane = grid_math('FLOORED_MODULO', 'Axis Index '+axis, 420, y, row_index, count)
        half_rows = grid_math('MULTIPLY_ADD', 'Center Row '+axis, 620, y, count, .5)
        half_rows.node.inputs[2].default_value = -.5
        centered = grid_math('SUBTRACT', 'Centered Index '+axis, 820, y, lane, half_rows)
        distance = grid_math('MULTIPLY', 'Axis Position '+axis, 1020, y, centered, step)
        link(distance, full_position.inputs[axis])
        stride = grid_math('MULTIPLY', 'Grid Stride '+axis, 20, y - 105, stride, count)
    world_position = node('ShaderNodeVectorMath', 'Place Grid at Source Center', 1460, -2400)
    world_position.operation = 'ADD'
    link(full_position.outputs['Vector'], world_position.inputs[0])
    link(next(socket for socket in midpoint.outputs if socket.enabled), world_position.inputs[1])
    full_count = node('GeometryNodeSwitch', 'Count Only for a Source Mesh', 1470, -2660)
    full_count.input_type = 'INT'
    link(mesh_size.outputs['Point Count'], full_count.inputs['Switch'])
    link(stride, full_count.inputs['True'])
    lattice = node('GeometryNodePoints', 'Full Grid Lattice', 1670, -2400)
    link(full_count.outputs['Output'], lattice.inputs['Count'])
    link(world_position.outputs['Vector'], lattice.inputs['Position'])
    link(lattice.outputs['Points'], instances.inputs['Points'])
    material = bpy.data.materials.get('OpenXSI Legolize Particle Color')
    if material is None:
        material = bpy.data.materials.new('OpenXSI Legolize Particle Color')
        material.diffuse_color = (0.36, 1.0, 0.2, 1.0)
        material.use_nodes = True
        shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        color = material.node_tree.nodes.new('ShaderNodeAttribute')
        color.attribute_type = 'INSTANCER'
        color.attribute_name = 'legolize_color'
        material.node_tree.links.new(color.outputs['Color'], shader.inputs['Base Color'])
    shade = node('GeometryNodeSetMaterial', 'Particle Material', 40, -420)
    shade.inputs['Material'].default_value = material
    shape = node('GeometryNodeMenuSwitch', 'Particle Shape', 40, -980)
    shape.data_type = 'GEOMETRY'
    shape.enum_items.clear()
    for name in ('Point', 'Segment', 'Disc', 'Rectangle', 'Sphere', 'Box',
                 'Cylinder', 'Capsule', 'Cone', 'Blob'):
        shape.enum_items.new(name)
    link(group['Shape'], shape.inputs['Menu'])
    shape_socket.default_value = 'Box'
    link(brick.outputs['Geometry'], shape.inputs['Box'])
    for index, (name, kind, settings) in enumerate((
        ('Point', 'GeometryNodeMeshLine', {'Count': 1}),
        ('Segment', 'GeometryNodeMeshLine', {'Count': 2, 'Start Location': (0, 0, -.5), 'Offset': (0, 0, 1)}),
        ('Disc', 'GeometryNodeMeshCircle', {'Radius': .5}),
        ('Rectangle', 'GeometryNodeMeshGrid', {'Vertices X': 2, 'Vertices Y': 2}),
        ('Sphere', 'GeometryNodeMeshUVSphere', {'Radius': .5}),
        ('Cylinder', 'GeometryNodeMeshCylinder', {'Radius': .5, 'Depth': 1}),
        ('Cone', 'GeometryNodeMeshCone', {'Radius Bottom': .5, 'Depth': 1}),
        ('Blob', 'GeometryNodeMeshUVSphere', {'Radius': .5}),
    )):
        primitive = node(kind, name, 260 + 205 * (index % 4), -1060 - 300 * (index // 4))
        for socket_name, value in settings.items():
            primitive.inputs[socket_name].default_value = value
        if name == 'Disc':
            primitive.fill_type = 'NGON'
        link(primitive.outputs['Mesh'], shape.inputs[name])
    capsule = node('GeometryNodeMeshUVSphere', 'Capsule Profile', 260, -1740)
    capsule.inputs['Radius'].default_value = .5
    capsule_position = node('GeometryNodeInputPosition', 'Capsule Position', 260, -1970)
    capsule_axis = node('ShaderNodeSeparateXYZ', 'Capsule Z', 470, -1970)
    link(capsule_position.outputs['Position'], capsule_axis.inputs['Vector'])
    capsule_sign = node('ShaderNodeMath', 'Capsule Hemisphere', 680, -1970)
    capsule_sign.operation = 'SIGN'
    link(capsule_axis.outputs['Z'], capsule_sign.inputs[0])
    capsule_offset = node('ShaderNodeMath', 'Capsule Half Length', 890, -1970)
    capsule_offset.operation = 'MULTIPLY'
    capsule_offset.inputs[1].default_value = .25
    link(capsule_sign.outputs[0], capsule_offset.inputs[0])
    capsule_vector = node('ShaderNodeCombineXYZ', 'Capsule Offset', 1100, -1970)
    link(capsule_offset.outputs[0], capsule_vector.inputs['Z'])
    capsule_mesh = node('GeometryNodeSetPosition', 'Form Capsule', 1310, -1740)
    link(capsule.outputs['Mesh'], capsule_mesh.inputs['Geometry'])
    link(capsule_vector.outputs['Vector'], capsule_mesh.inputs['Offset'])
    link(capsule_mesh.outputs['Geometry'], shape.inputs['Capsule'])
    custom = node('GeometryNodeRealizeInstances', 'Realize Instance Shape', 1020, -1050)
    link(group['Instance Shape'], custom.inputs['Geometry'])
    custom_size = node('GeometryNodeAttributeDomainSize', 'Instance Shape Mesh Size', 1230, -1050)
    custom_size.component = 'MESH'
    link(custom.outputs['Geometry'], custom_size.inputs['Geometry'])
    instance_source = node('GeometryNodeSwitch', 'Built-in or Custom Shape', 1440, -1050)
    instance_source.input_type = 'GEOMETRY'
    link(custom_size.outputs['Point Count'], instance_source.inputs['Switch'])
    link(shape.outputs['Output'], instance_source.inputs['False'])
    link(custom.outputs['Geometry'], instance_source.inputs['True'])
    link(instance_source.outputs['Output'], shade.inputs['Geometry'])
    link(shade.outputs['Geometry'], instances.inputs['Instance'])

    rotation = node('FunctionNodeAxisAngleToRotation', 'Particle Orientation', 240, -130)
    link(group['Orientation Axis'], rotation.inputs['Axis'])
    link(group['Orientation Angle'], rotation.inputs['Angle'])
    link(rotation.outputs['Rotation'], instances.inputs['Rotation'])
    link(group['Particles Size'], instances.inputs['Scale'])
    def boolean(operation, label, x, y, first, second):
        gate = node('FunctionNodeBooleanMath', label, x, y)
        gate.operation = operation
        link(first, gate.inputs[0])
        link(second, gate.inputs[1])
        return gate.outputs[0]

    def inside_mesh(geometry, label, y):
        direction = (1.0, 0.317, 0.173)
        ray = node('GeometryNodeRaycast', 'Find '+label+' Boundary', 0, y)
        ray.inputs['Ray Direction'].default_value = direction
        link(geometry, ray.inputs['Target Geometry'])
        normal = node('ShaderNodeVectorMath', 'Check '+label+' Boundary Facing', 220, y)
        normal.operation = 'DOT_PRODUCT'
        normal.inputs[1].default_value = direction
        link(ray.outputs['Hit Normal'], normal.inputs[0])
        outward = grid_math('GREATER_THAN', 'Ray Exits '+label, 430, y, normal.outputs['Value'], 0)
        return boolean('AND', 'Inside '+label, 630, y, ray.outputs['Is Hit'], outward)

    inside = inside_mesh(group['Filtering Geometry'], 'Filter Mesh', 1070)
    source_inside = inside_mesh(group['Geometry'], 'Source Mesh', 1390)
    interior_or_shell = boolean('OR', 'Fill Object or Within Surface Layer', 830, 1390,
                                group['Fill Object'], shell.outputs[0])
    surface_or_fill = boolean('AND', 'Keep Interior Grid Points', 1050, 1390,
                              source_inside, interior_or_shell)
    visible_grid = boolean('OR', 'Show Full Grid or Keep Interior', 1250, 1390,
                           group['Show Full Grid'], surface_or_fill)
    filtered = boolean('XOR', 'Invert Filter', 820, 1070,
                       inside, group['Invert Filter'])
    filter_switch = node('GeometryNodeSwitch', 'Enable Geometry Filter', 1020, 1080)
    filter_switch.input_type = 'BOOLEAN'
    filter_switch.inputs['False'].default_value = True
    link(group['Enable Filter by Geometry'], filter_switch.inputs['Switch'])
    link(filtered, filter_switch.inputs['True'])
    accepted = boolean('AND', 'Apply Geometry Filter', 1220, 900,
                       visible_grid, filter_switch.outputs['Output'])
    link(accepted, instances.inputs['Selection'])
    translate = node('GeometryNodeTranslateInstances', 'Particle Position Offset', 700, 350)
    translate.inputs['Local Space'].default_value = False
    link(instances.outputs['Instances'], translate.inputs['Instances'])
    position = node('GeometryNodeInputPosition', 'Grid Point Position', 550, -350)
    grid_coords = node('ShaderNodeVectorMath', 'Grid Coordinates', 740, -315)
    grid_coords.operation = 'DIVIDE'
    link(position.outputs['Position'], grid_coords.inputs[0])
    link(grid_spacing.outputs['Vector'], grid_coords.inputs[1])
    split = node('ShaderNodeSeparateXYZ', 'Grid Coordinates by Axis', 930, -315)
    link(grid_coords.outputs['Vector'], split.inputs['Vector'])
    translation = group['Particles_Position']
    for index, axis in enumerate('XYZ'):
        y = -330 - 200*index
        row = node('ShaderNodeMath', 'Grid Row '+axis, 1120, y)
        row.operation = 'ROUND'
        link(split.outputs[axis], row.inputs[0])
        parity = node('ShaderNodeMath', 'Odd Row '+axis, 1310, y)
        parity.operation = 'FLOORED_MODULO'
        parity.inputs[1].default_value = 2
        link(row.outputs[0], parity.inputs[0])
        offset = node('ShaderNodeVectorMath', 'Stagger '+axis, 1510, y)
        offset.operation = 'SCALE'
        link(group['Offset odds on '+axis], offset.inputs[0])
        link(parity.outputs[0], offset.inputs['Scale'])
        total = node('ShaderNodeVectorMath', 'Accumulate Offset '+axis, 1730, y)
        total.operation = 'ADD'
        link(translation, total.inputs[0])
        link(offset.outputs['Vector'], total.inputs[1])
        translation = total.outputs['Vector']
    link(translation, translate.inputs['Translation'])
    color = node('GeometryNodeStoreNamedAttribute', 'Store Particle Color', 925, 350)
    color.data_type = 'FLOAT_COLOR'
    color.domain = 'INSTANCE'
    color.inputs['Name'].default_value = 'legolize_color'
    link(translate.outputs['Instances'], color.inputs['Geometry'])
    link(group['Color'], color.inputs['Value'])
    output = node('NodeGroupOutput', 'Particle Result', 1170, 350).inputs
    link(color.outputs['Geometry'], output['Geometry'])
    return tree


class OPENXSI_OT_ice_legolize(bpy.types.Operator):
    bl_idname = 'openxsi.ice_legolize'
    bl_label = 'Apply Legolize'
    bl_description = 'Apply editable grid-based particles to the selected closed polygon mesh'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and context.object and context.object.type == 'MESH'

    def execute(self, context):
        obj = context.object
        if not obj.data.polygons:
            self.report({'WARNING'}, 'Select a closed polygon mesh with faces')
            return {'CANCELLED'}
        if any(mod.type == 'NODES' and mod.node_group and mod.node_group.get('openxsi_legolize')
               for mod in obj.modifiers):
            self.report({'INFO'}, 'Edit the existing Legolize modifier')
            return {'CANCELLED'}
        tree = legolize_tree()
        obj.modifiers.new('Legolize', 'NODES').node_group = tree
        if getattr(context.space_data, 'tree_type', None) == 'GeometryNodeTree':
            context.space_data.pin = False
        return {'FINISHED'}


class OPENXSI_OT_ice_insert_legolize(bpy.types.Operator):
    bl_idname = 'openxsi.ice_insert_legolize'
    bl_label = 'Insert Legolize Compound'
    bl_description = 'Add an editable Legolize node to the current ICE Tree'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        tree = getattr(context.space_data, 'edit_tree', None)
        return bool(tree and tree.bl_idname == 'GeometryNodeTree' and tree.is_editable)

    def execute(self, context):
        tree = context.space_data.edit_tree
        compound = tree.nodes.new('GeometryNodeGroup')
        compound.node_tree = legolize_tree()
        for node in tree.nodes:
            node.select = node == compound
        tree.nodes.active = compound
        region = context.region
        if region and region.type == 'WINDOW':
            compound.location = region.view2d.region_to_view(region.width / 2, region.height / 2)
        return {'FINISHED'}

class OPENXSI_OT_ice_legolize_point_cloud(bpy.types.Operator):
    bl_idname = 'openxsi.ice_legolize_point_cloud'
    bl_label = 'Create Legolize Point Cloud'
    bl_description = 'Create a separate ICE output driven by the selected polygon mesh'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return OPENXSI_OT_ice_legolize.poll(context) and context.collection is not None

    def execute(self, context):
        source = context.object
        if not source.data.polygons:
            self.report({'WARNING'}, 'Select a polygon mesh with faces')
            return {'CANCELLED'}

        tree = bpy.data.node_groups.new('Legolize Point Cloud', 'GeometryNodeTree')
        tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        reference = tree.nodes.new('GeometryNodeObjectInfo')
        reference.label = 'Get ' + source.name
        reference.transform_space = 'RELATIVE'
        reference.inputs['Object'].default_value = source
        reference.location = (-300, 0)

        compound = tree.nodes.new('GeometryNodeGroup')
        compound.node_tree = legolize_tree()
        compound.label = 'gt_Legolize'
        output = tree.nodes.new('NodeGroupOutput')
        output.location = (250, 0)
        tree.links.new(reference.outputs['Geometry'], compound.inputs['Geometry'])
        tree.links.new(compound.outputs['Geometry'], output.inputs['Geometry'])

        mesh = bpy.data.meshes.new('Legolize Points')
        cloud = bpy.data.objects.new('Legolize Point Cloud', mesh)
        context.collection.objects.link(cloud)
        cloud.modifiers.new('ICE Tree', 'NODES').node_group = tree
        source.select_set(False)
        cloud.select_set(True)
        context.view_layer.objects.active = cloud
        if getattr(context.space_data, 'tree_type', None) == 'GeometryNodeTree':
            context.space_data.pin = False
        return {'FINISHED'}

class OPENXSI_OT_ice_inspect_legolize(bpy.types.Operator):
    bl_idname = 'openxsi.ice_inspect_legolize'
    bl_label = 'Legolize Settings'
    bl_description = 'Edit the active Legolize compound'

    @classmethod
    def poll(cls, context):
        tree = getattr(context.space_data, 'edit_tree', None)
        active = tree.nodes.active if tree else None
        compound = getattr(active, 'node_tree', None)
        return bool(compound and compound.get('openxsi_legolize'))

    def invoke(self, context, _event):
        return context.window_manager.invoke_popup(self, width=400)

    def execute(self, _context):
        return {'FINISHED'}

    def draw(self, context):
        if not self.poll(context):
            return
        active = context.space_data.edit_tree.nodes.active
        self.layout.label(text=active.label or 'Legolize Settings', icon='NODETREE')
        inputs = {socket.identifier: socket for socket in active.inputs}
        for panel in active.node_tree.interface.items_tree:
            if panel.item_type != 'PANEL':
                continue
            box = self.layout.box()
            box.label(text=panel.name)
            for item in panel.interface_items:
                socket = inputs.get(item.identifier)
                if socket is None:
                    continue
                split = box.split(factor=.45, align=True)
                split.label(text=item.name)
                value = split.row(align=True)
                if hasattr(socket, 'default_value'):
                    value.enabled = not socket.is_linked
                    value.prop(socket, 'default_value', text='')
                elif socket.is_linked:
                    upstream = socket.links[0].from_node
                    value.label(text=upstream.label or upstream.name, icon='LINKED')
                else:
                    value.label(text='Connect in ICE Tree', icon='UNLINKED')
