"""Editable ICE workflow counterparts for strands and variable FK."""
import bpy
from bpy.props import FloatProperty, IntProperty, PointerProperty, StringProperty

from creation_properties_window import open_properties


FLAG = 'openxsi_ice_workflow_window'
PROFILE_FLAG = 'openxsi_ice_profile_window'
MAX_CONTROLS = 8


def bend_group():
    tree = bpy.data.node_groups.new('Bend Strands', 'GeometryNodeTree')
    interface = tree.interface
    for name in ('Start Mesh', 'End Mesh'):
        interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocketObject')
    for name, kind, default, minimum, maximum in (
        ('Samples', 'Int', 24, 2, 256),
        ('Amplitude', 'Float', 0.5, 0, 10000),
        ('Falloff Distance', 'Float', 4.0, 0.001, 10000),
    ):
        socket = interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket'+kind)
        socket.default_value, socket.min_value, socket.max_value = default, minimum, maximum
    socket = interface.new_socket(name='Direction', in_out='INPUT', socket_type='NodeSocketVector')
    socket.default_value = (0, 0, -1)
    interface.new_socket(name='Strands', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    def node(kind, label, x, y):
        item = tree.nodes.new(kind)
        item.label, item.location = label, (x, y)
        return item

    def wire(value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(operation, a, b, label, x, y):
        item = node('ShaderNodeMath', label, x, y)
        item.operation = operation
        wire(a, item.inputs[0])
        wire(b, item.inputs[1])
        return item.outputs[0]

    inputs = node('NodeGroupInput', 'Strand Controls', -1500, 250).outputs
    index = node('GeometryNodeInputIndex', 'Sample Index', -1150, -240).outputs[0]
    pair = math('FLOORED_MODULO', index, inputs['Samples'], 'Index Within Strand', -920, -240)
    span = math('SUBTRACT', inputs['Samples'], 1, 'Sample Intervals', -920, -440)
    t = math('DIVIDE', pair, span, 'Position Along Strand', -690, -240)
    group_id = math('FLOOR', math('DIVIDE', index, inputs['Samples'], 'Index Over Samples',
                                -920, -640), 0, 'Strand Index', -690, -640)
    counts, endpoints = [], []
    for i, name in enumerate(('Start Mesh', 'End Mesh')):
        y = 250 - 230*i
        info = node('GeometryNodeObjectInfo', name, -1270, y)
        info.transform_space = 'RELATIVE'
        wire(inputs[name], info.inputs['Object'])
        size = node('GeometryNodeAttributeDomainSize', 'Mesh Vertex Count', -1030, y)
        wire(info.outputs['Geometry'], size.inputs['Geometry'])
        counts.append(size.outputs['Point Count'])
        sample = node('GeometryNodeSampleIndex', name + ' Position', -450, y)
        sample.data_type = 'FLOAT_VECTOR'
        wire(info.outputs['Geometry'], sample.inputs['Geometry'])
        wire(node('GeometryNodeInputPosition', name, -690, y).outputs[0], sample.inputs['Value'])
        wire(group_id, sample.inputs['Index'])
        endpoints.append(sample.outputs['Value'])

    count = math('MINIMUM', *counts, 'Matching Vertex Pairs', -800, 540)
    total = math('MULTIPLY', count, inputs['Samples'], 'Total Samples', -560, 540)
    line = node('GeometryNodeMeshLine', 'Create Samples', -300, 540)
    wire(total, line.inputs['Count'])
    valid = math('GREATER_THAN', count, 0, 'Has Matching Points', -300, 780)
    switch = node('GeometryNodeSwitch', 'Empty Without Both Meshes', -65, 540)
    switch.input_type = 'GEOMETRY'
    wire(valid, switch.inputs['Switch'])
    wire(line.outputs[0], switch.inputs['True'])

    mix = node('ShaderNodeMix', 'Interpolate Endpoints', -200, 200)
    mix.data_type = 'VECTOR'
    for value, name in zip((t, *endpoints), ('Factor', 'A', 'B')):
        wire(value, next(sock for sock in mix.inputs if sock.name == name and sock.enabled))
    distance = node('ShaderNodeVectorMath', 'Endpoint Distance', -200, -120)
    distance.operation = 'DISTANCE'
    for value, socket in zip(endpoints, distance.inputs):
        wire(value, socket)
    ratio = math('DIVIDE', distance.outputs['Value'], inputs['Falloff Distance'],
                 'Normalized Distance', 25, -170)
    remaining = math('SUBTRACT', 1, ratio, 'Distance Falloff', 240, -170)
    remaining.node.use_clamp = True
    profile = node('ShaderNodeFloatCurve', 'Bend Profile', -180, -430)
    wire(t, profile.inputs['Value'])
    curve = profile.mapping.curves[0]
    curve.points[0].location = (0, 0)
    curve.points[1].location = (1, 0)
    curve.points.new(.5, 1)
    profile.mapping.update()
    edge = math('MINIMUM', t, math('SUBTRACT', 1, t, 'Distance From End', 20, -760),
                'Distance From Either End', 240, -760)
    interior = math('GREATER_THAN', edge, 0.000001, 'Pin Endpoints', 450, -760)
    weight = math('MULTIPLY', profile.outputs['Value'], interior, 'Pinned Profile', 450, -410)
    modulation = node('ShaderNodeFloatCurve', 'Distance Modulation', 220, -40)
    modulation.inputs['Factor'].default_value = 1
    wire(remaining, modulation.inputs['Value'])
    amount = math('MULTIPLY', inputs['Amplitude'], modulation.outputs['Value'],
                  'Distance-Scaled Amplitude', 450, -170)
    offset = node('ShaderNodeVectorMath', 'Apply Bend Direction', 880, -150)
    offset.operation = 'SCALE'
    direction = node('ShaderNodeVectorMath', 'Normalize Direction', 660, -420)
    direction.operation = 'NORMALIZE'
    wire(inputs['Direction'], direction.inputs[0])
    wire(direction.outputs['Vector'], offset.inputs[0])
    wire(math('MULTIPLY', amount, weight, 'Bend Amount', 660, -150), offset.inputs['Scale'])
    points = node('GeometryNodeMeshToPoints', 'Position Strand Samples', 1120, 360)
    points.mode = 'VERTICES'
    wire(switch.outputs[0], points.inputs['Mesh'])
    add = node('ShaderNodeVectorMath', 'Bent Position', 880, 175)
    add.operation = 'ADD'
    wire(next(sock for sock in mix.outputs if sock.enabled), add.inputs[0])
    wire(offset.outputs['Vector'], add.inputs[1])
    wire(add.outputs[0], points.inputs['Position'])
    curves = node('GeometryNodePointsToCurves', 'Build Strands', 1350, 360)
    wire(points.outputs[0], curves.inputs['Points'])
    wire(group_id, curves.inputs['Curve Group ID'])
    wire(t, curves.inputs['Weight'])
    output = node('NodeGroupOutput', 'Strands', 1590, 360)
    wire(curves.outputs[0], output.inputs['Strands'])
    tree['openxsi_bend_strands'] = True
    return tree


def driver(owner, path, index, variables, expression):
    fcurve = owner.driver_add(path) if index is None else owner.driver_add(path, index)
    settings = fcurve.driver
    for variable_name, obj, data_path in variables:
        variable = settings.variables.new()
        variable.name = variable_name
        variable.targets[0].id = obj
        variable.targets[0].data_path = data_path
    settings.expression = expression


def add_fk_control(context, rig):
    controls = sorted((obj for obj in rig.children if obj.get('openxsi_fk_control')),
                      key=lambda obj: obj['openxsi_fk_control'])
    if len(controls) >= MAX_CONTROLS:
        raise ValueError('A Variable FK chain supports up to eight controls')
    used = {obj['openxsi_fk_control'] for obj in controls}
    slot = next(i for i in range(1, MAX_CONTROLS+1) if i not in used)
    control = bpy.data.objects.new('FK Control', None)
    context.collection.objects.link(control)
    control.parent = rig
    control.empty_display_type = 'CIRCLE'
    control.empty_display_size = .4
    control['openxsi_fk_control'] = slot
    for name, default, minimum, maximum in (
        ('Position', .5, 0, 1), ('Falloff', .3, .001, 1), ('Amplitude', 1., 0, 10),
        ('Rotate X', 0., -6.283, 6.283), ('Rotate Y', 0., -6.283, 6.283),
        ('Rotate Z', .5 if not controls else 0., -6.283, 6.283),
    ):
        control[name] = default
        kwargs = {'subtype': 'ANGLE'} if name.startswith('Rotate') else {}
        control.id_properties_ui(name).update(min=minimum, max=maximum, **kwargs)
    controls.append(control)
    driver(control, 'location', 0, [('p', control, '["Position"]')], f'p*{rig["openxsi_fk_length"]}')
    for i, bone in enumerate(rig.pose.bones):
        weight_name = f'FK Weight {slot}'
        weight_path = f'["{weight_name}"]'
        bone[weight_name] = 0.
        fraction = i / (len(rig.pose.bones)-1)
        driver(bone, weight_path, None,
               [(key, control, f'["{prop}"]') for key, prop in
                (('p', 'Position'), ('w', 'Falloff'), ('a', 'Amplitude'))],
               f'a*max(0,1-abs({fraction:.8g}-p)/max(w,0.001))')
        bone.rotation_mode = 'XYZ'
        for axis, letter in enumerate('XYZ'):
            bone.driver_remove('rotation_euler', axis)
            variables, terms = [], []
            for item in controls:
                j = item['openxsi_fk_control']
                variables.extend(((f'w{j}', rig, bone.path_from_id(f'["FK Weight {j}"]')),
                                  (f'r{j}', item, f'["Rotate {letter}"]')))
                terms.append(f'w{j}*r{j}')
            driver(bone, 'rotation_euler', axis, variables, '+'.join(terms))
    return control


def show_properties(context, obj, *, profile=False):
    if context.area is None or bpy.app.background:
        return
    flag = PROFILE_FLAG if profile else FLAG
    for window in context.window_manager.windows:
        if (window.screen.get(flag) and window.screen.openxsi_ice_workflow_object == obj):
            window.screen.areas[0].tag_redraw()
            return
    height = 690 if profile else 425
    title = 'Bend Profile — ' + obj.name if profile else obj.name + ' Properties'
    screen = open_properties(context, flag, title, 420, height)
    if screen is not None:
        screen.pop(FLAG if profile else PROFILE_FLAG, None)
        screen.openxsi_ice_workflow_object = obj
        if not profile:
            screen.openxsi_settings_object = obj


class OPENXSI_OT_ice_bend_strands(bpy.types.Operator):
    bl_idname = 'openxsi.ice_bend_strands'
    bl_label = 'Create Bend Strands'
    bl_options = {'REGISTER', 'UNDO'}

    start: StringProperty(name='Start Mesh')
    end: StringProperty(name='End Mesh')

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, _event):
        meshes = [obj for obj in context.selected_objects if obj.type == 'MESH']
        if len(meshes) == 2:
            end = context.active_object if context.active_object in meshes else meshes[-1]
            self.end = end.name
            self.start = next(obj.name for obj in meshes if obj != end)
        return __import__('generic_ppg').open_operator_ppg(context, self, width=400)

    def draw(self, context):
        self.layout.prop_search(self, 'start', context.scene, 'objects')
        self.layout.prop_search(self, 'end', context.scene, 'objects')

    def execute(self, context):
        start = context.scene.objects.get(self.start)
        end = context.scene.objects.get(self.end)
        if start == end or any(obj is None or obj.type != 'MESH' for obj in (start, end)):
            self.report({'WARNING'}, 'Choose two different mesh objects in this scene')
            return {'CANCELLED'}
        compound = bend_group()
        tree = bpy.data.node_groups.new('Bend Strands Setup', 'GeometryNodeTree')
        tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        output = tree.nodes.new('NodeGroupOutput')
        output.location = (490, 0)
        group_node = tree.nodes.new('GeometryNodeGroup')
        group_node.node_tree = compound
        group_node.inputs['Start Mesh'].default_value = start
        group_node.inputs['End Mesh'].default_value = end
        wire_mesh = tree.nodes.new('GeometryNodeCurveToMesh')
        wire_mesh.location = (250, 0)
        tree.links.new(group_node.outputs['Strands'], wire_mesh.inputs['Curve'])
        tree.links.new(wire_mesh.outputs['Mesh'], output.inputs['Geometry'])
        tree['openxsi_bend_strands'] = True
        mesh = bpy.data.meshes.new('Bend Strands')
        obj = bpy.data.objects.new('Bend Strands', mesh)
        context.collection.objects.link(obj)
        modifier = obj.modifiers.new('Bend Strands', 'NODES')
        modifier.node_group = tree
        obj.update_tag()
        for selected in context.selected_objects:
            selected.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        show_properties(context, obj)
        return {'FINISHED'}


class OPENXSI_OT_ice_add_bend_compound(bpy.types.Operator):
    bl_idname = 'openxsi.ice_add_bend_compound'
    bl_label = 'Insert Bend Strands Compound'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        tree = getattr(context.space_data, 'edit_tree', None)
        return tree is not None and tree.bl_idname == 'GeometryNodeTree' and tree.is_editable

    def execute(self, context):
        tree = context.space_data.edit_tree
        compound = tree.nodes.new('GeometryNodeGroup')
        compound.node_tree = bend_group()
        for node in tree.nodes:
            node.select = node == compound
        tree.nodes.active = compound
        return {'FINISHED'}


class OPENXSI_OT_ice_variable_fk(bpy.types.Operator):
    bl_idname = 'openxsi.ice_variable_fk'
    bl_label = 'Create Variable FK Chain'
    bl_options = {'REGISTER', 'UNDO'}

    count: IntProperty(name='Segments', default=12, min=2, max=128)
    length: FloatProperty(name='Length', default=8, min=.01, max=1000)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, _event):
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def execute(self, context):
        armature = bpy.data.armatures.new('Variable FK')
        rig = bpy.data.objects.new('Variable FK', armature)
        context.collection.objects.link(rig)
        rig.location = context.scene.cursor.location
        rig.show_in_front = True
        rig['openxsi_fk_length'] = self.length
        for obj in context.selected_objects:
            obj.select_set(False)
        rig.select_set(True)
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        previous = None
        for i in range(self.count):
            bone = armature.edit_bones.new(f'Segment {i+1:02}')
            bone.head = (self.length*i/self.count, 0, 0)
            bone.tail = (self.length*(i+1)/self.count, 0, 0)
            if previous is not None:
                bone.parent = previous
                bone.use_connect = True
            previous = bone
        bpy.ops.object.mode_set(mode='OBJECT')
        control = add_fk_control(context, rig)
        show_properties(context, control)
        return {'FINISHED'}


def workflow_target(obj):
    return obj.parent if obj and obj.get('openxsi_fk_control') else obj


def bend_modifier(obj):
    return next((mod for mod in obj.modifiers if mod.type == 'NODES' and mod.node_group
                 and mod.node_group.get('openxsi_bend_strands')), None) if obj else None


def bend_compound(obj):
    mod = bend_modifier(obj)
    return next((node for node in mod.node_group.nodes if node.type == 'GROUP'
                 and node.node_tree and node.node_tree.get('openxsi_bend_strands')), None) if mod else None


def bend_profile(obj):
    group = bend_compound(obj)
    return next((node for node in group.node_tree.nodes if node.label == 'Bend Profile'), None) if group else None


class OPENXSI_OT_ice_workflow_properties(bpy.types.Operator):
    bl_idname = 'openxsi.ice_workflow_properties'
    bl_label = 'ICE Workflow Properties'
    control_name: StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        obj = workflow_target(getattr(context.screen, 'openxsi_ice_workflow_object', None)
                              or context.active_object)
        return bool(obj and (obj.get('openxsi_fk_length') or bend_modifier(obj)))

    def execute(self, context):
        obj = context.scene.objects.get(self.control_name) if self.control_name else context.active_object
        if obj is None:
            return {'CANCELLED'}
        if obj.get('openxsi_fk_length'):
            obj = next((child for child in obj.children if child.get('openxsi_fk_control')), None)
        if obj is None:
            return {'CANCELLED'}
        show_properties(context, obj)
        return {'FINISHED'}


class OPENXSI_OT_ice_bend_profile(bpy.types.Operator):
    bl_idname = 'openxsi.ice_bend_profile'
    bl_label = 'Bend Profile'

    @classmethod
    def poll(cls, context):
        obj = getattr(context.screen, 'openxsi_ice_workflow_object', None) or context.active_object
        return bend_profile(obj) is not None

    def execute(self, context):
        obj = getattr(context.screen, 'openxsi_ice_workflow_object', None) or context.active_object
        show_properties(context, obj, profile=True)
        return {'FINISHED'}


class OPENXSI_OT_ice_add_fk_control(bpy.types.Operator):
    bl_idname = 'openxsi.ice_add_fk_control'
    bl_label = 'Add FK Control'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        rig = workflow_target(getattr(context.screen, 'openxsi_ice_workflow_object', None))
        if rig is None or not rig.get('openxsi_fk_length') or not rig.is_editable:
            return {'CANCELLED'}
        try:
            show_properties(context, add_fk_control(context, rig))
        except ValueError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


class OPENXSI_PT_ice_workflow(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'ICE Workflow Properties'

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(FLAG))

    def draw(self, context):
        obj = context.screen.openxsi_ice_workflow_object
        if obj is None:
            self.layout.label(text='Object is unavailable')
            return
        layout = self.layout
        layout.use_property_split = True
        group_node = bend_compound(obj)
        if group_node is not None:
            layout.prop(obj, 'name')
            sources = layout.box()
            sources.label(text='Endpoint Meshes')
            for name in ('Start Mesh', 'End Mesh'):
                sources.prop(group_node.inputs[name], 'default_value', text=name)
            bend = layout.box()
            bend.label(text='Bend')
            for name in ('Samples', 'Amplitude', 'Falloff Distance', 'Direction'):
                bend.prop(group_node.inputs[name], 'default_value', text=name)
            layout.operator('openxsi.ice_bend_profile', icon='FCURVE')
        elif obj.get('openxsi_fk_control') and obj.parent:
            box = layout.box()
            box.label(text='Variable FK')
            box.prop(obj, 'name', text='Control')
            for name in ('Position', 'Falloff', 'Amplitude', 'Rotate X', 'Rotate Y', 'Rotate Z'):
                box.prop(obj, f'["{name}"]', text=name, slider=name in {'Position', 'Falloff'})
            layout.operator('openxsi.ice_add_fk_control', icon='ADD')
            others = [child for child in obj.parent.children if child != obj and child.get('openxsi_fk_control')]
            if others:
                controls = layout.box()
                controls.label(text='Other Controls')
                for control in others:
                    controls.operator('openxsi.ice_workflow_properties', text=control.name).control_name = control.name


class OPENXSI_PT_ice_bend_profile(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Bend Profile'

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(PROFILE_FLAG))

    def draw(self, context):
        profile = bend_profile(context.screen.openxsi_ice_workflow_object)
        if profile is None:
            self.layout.label(text='Bend profile is unavailable')
            return
        self.layout.label(text='Bend Along Strand')
        self.layout.template_curve_mapping(profile, 'mapping')
        group = bend_compound(context.screen.openxsi_ice_workflow_object)
        modulation = next((node for node in group.node_tree.nodes
                           if node.label == 'Distance Modulation'), None)
        if modulation is not None:
            self.layout.label(text='Distance Modulation')
            self.layout.template_curve_mapping(modulation, 'mapping')


def register():
    bpy.types.Screen.openxsi_ice_workflow_object = PointerProperty(type=bpy.types.Object)
    for cls in (OPENXSI_OT_ice_bend_strands, OPENXSI_OT_ice_add_bend_compound,
                OPENXSI_OT_ice_variable_fk, OPENXSI_OT_ice_workflow_properties,
                OPENXSI_OT_ice_bend_profile, OPENXSI_OT_ice_add_fk_control,
                OPENXSI_PT_ice_workflow, OPENXSI_PT_ice_bend_profile):
        bpy.utils.register_class(cls)

