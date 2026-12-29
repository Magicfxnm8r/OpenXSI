"""Bounded workflow trial; Blender owns geometry evaluation and animation."""
import bpy


def add_offset(obj, offset=(1.0, 0.0, 0.0)):
    group = bpy.data.node_groups.new('Open XSI - Blender | Point Offset', 'GeometryNodeTree')
    group.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    socket = group.interface.new_socket(name='Offset', in_out='INPUT', socket_type='NodeSocketVector')
    socket.default_value = offset
    source = group.nodes.new('NodeGroupInput'); source.location = (-220, 0)
    move = group.nodes.new('GeometryNodeSetPosition'); move.location = (0, 0)
    output = group.nodes.new('NodeGroupOutput'); output.location = (220, 0)
    group.links.new(source.outputs['Geometry'], move.inputs['Geometry'])
    group.links.new(source.outputs['Offset'], move.inputs['Offset'])
    group.links.new(move.outputs['Geometry'], output.inputs['Geometry'])
    modifier = obj.modifiers.new('Point Offset', 'NODES')
    modifier.node_group = group
    return modifier


class OPENXSI_OT_trial_offset(bpy.types.Operator):
    bl_idname = 'openxsi.trial_offset'
    bl_label = 'Add Point Offset'
    bl_description = 'Add an editable Geometry Nodes offset to the selected mesh'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'MESH' and context.mode == 'OBJECT'

    def execute(self, context):
        add_offset(context.object)
        return {'FINISHED'}


class OPENXSI_PT_blender_trial(bpy.types.Panel):
    bl_label = 'Open XSI - Blender'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Open XSI'

    def draw(self, context):
        layout = self.layout
        layout.operator('openxsi.sphere_parameters', text='Sphere Properties')
        layout.operator('openxsi.trial_offset')
        obj = context.object
        if obj:
            for modifier in obj.modifiers:
                if modifier.type == 'NODES' and modifier.node_group and modifier.node_group.name.startswith('Open XSI - Blender |'):
                    for socket in modifier.node_group.interface.items_tree:
                        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type == 'NodeSocketVector':
                            layout.prop(modifier, '["' + socket.identifier + '"]', text=socket.name)


CLASSES = (OPENXSI_OT_trial_offset, OPENXSI_PT_blender_trial)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
