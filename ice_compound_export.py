"""Write the supported scalar subset of Softimage CompoundNode XML."""
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as XML

import bpy
from bpy_extras.io_utils import ExportHelper

from ice_compound_import import MATH_NODES


SCALAR_MATH = {op: (kind, names) for kind, (op, names) in MATH_NODES.items()
               if op in {'ADD', 'SUBTRACT', 'ABSOLUTE', 'MULTIPLY'}
               and kind != 'MultiplyByScalarNode'}


def scalar(value):
    if not isfinite(value):
        raise ValueError('Compound values must be finite')
    return format(value, '.9g')


def serialize(tree):
    root = XML.Element('xsi_file', type='CompoundNode', name=tree.name,
                       category='OpenXSI', formatversion='1.4', compoundversion='1.0',
                       constructionmode='Current', backgroundcolor='6732954')
    definition = XML.SubElement(root, 'definition')
    nodes = XML.SubElement(definition, 'nodes')
    exposed = XML.SubElement(definition, 'exposed_ports')
    connections = XML.SubElement(definition, 'connections')
    layout = XML.SubElement(definition, 'layout')
    endpoints, parameters = {}, {}
    if tree.animation_data:
        raise ValueError('Animated or driven compounds are outside the scalar export subset')
    for node in tree.nodes:
        if node.type in {'GROUP_INPUT', 'GROUP_OUTPUT'}:
            continue
        if node.mute:
            raise ValueError(f'Muted node cannot be exported: {node.label or node.name}')
        index = str(len(nodes))
        if node.bl_idname == 'ShaderNodeValue':
            kind, names = 'ScalarNode', ()
            values = [('value', node.outputs[0].default_value)]
        elif node.bl_idname == 'ShaderNodeMath' and node.operation in SCALAR_MATH and not node.use_clamp:
            kind, names = SCALAR_MATH[node.operation]
            values = [(name, socket.default_value) for name, socket in zip(names, node.inputs)]
        else:
            raise ValueError(f'Unsupported ICE export node: {node.label or node.name}')
        entry = XML.SubElement(nodes, 'node', type=kind, index=index)
        for port, (name, value) in enumerate(values):
            param = XML.SubElement(entry, 'param', name=name, type='4', value=scalar(value))
            XML.SubElement(entry, 'portdef', name=name, type='4', structure='1',
                           group='0', instance='0', port=str(port))
            if names:
                socket = node.inputs[port]
                endpoints[socket] = index, name
                parameters[socket] = param
        endpoints[node.outputs[0]] = index, 'result'
        ui = XML.SubElement(entry, 'datablob', category='ui_infos')
        x,y = node.location_absolute
        XML.SubElement(ui, 'prop', name='posx').text = str(round(x))
        XML.SubElement(ui, 'prop', name='posy').text = str(round(y))

    ports = [item for item in tree.interface.items_tree if item.item_type == 'SOCKET']
    if not any(item.in_out == 'OUTPUT' for item in ports):
        raise ValueError('Expose at least one scalar output before exporting')
    if any(item.socket_type != 'NodeSocketFloat' for item in ports):
        raise ValueError('Only scalar compound ports are supported')
    if len({item.name.casefold() for item in ports}) != len(ports):
        raise ValueError('Use unique names for exposed ports')
    boundary = {}
    for link in tree.links:
        src, dst = link.from_socket, link.to_socket
        if link.is_muted or not link.is_valid:
            raise ValueError('Muted or invalid links cannot be exported')
        if link.from_node.type == 'GROUP_INPUT' and dst in parameters:
            boundary.setdefault(src.identifier, []).append(dst)
        elif link.to_node.type == 'GROUP_OUTPUT' and link.to_node.is_active_output and src in endpoints:
            boundary.setdefault(dst.identifier, []).append(src)
        elif src in endpoints and dst in parameters:
            a,b = endpoints[src]
            c,d = endpoints[dst]
            XML.SubElement(connections, 'cnx', from_node=a, from_port=b, to_node=c, to_port=d)
        else:
            raise ValueError('Unsupported link in compound interface or scalar graph')
    for item in ports:
        targets = boundary.get(item.identifier, ())
        if len(targets) != 1:
            raise ValueError(f'Exposed port {item.name!r} must connect to exactly one internal socket')
        socket = targets[0]
        index, port = endpoints[socket]
        if item.in_out == 'INPUT':
            parameters[socket].set('value', scalar(item.default_value))
        XML.SubElement(exposed, 'port', index=index, portname=port, username=item.name,
                       basename=item.name, portlabel=item.name, exposetype='single')
        XML.SubElement(layout, 'item', type=item.in_out.lower(), name=item.name)
    XML.indent(root)
    return XML.tostring(root, encoding='utf-8', xml_declaration=True)


class OPENXSI_OT_ice_export_compound(bpy.types.Operator, ExportHelper):
    bl_idname = 'openxsi.ice_export_compound'
    bl_label = 'Export ICE Compound'
    filename_ext = '.xsicompound'
    filter_glob: bpy.props.StringProperty(default='*.xsicompound', options={'HIDDEN'})
    group_name: bpy.props.StringProperty(options={'HIDDEN'})

    @staticmethod
    def target(context):
        space = context.space_data
        if not space or space.type != 'NODE_EDITOR' or space.ui_type != 'GeometryNodeTree':
            return None
        tree = space.edit_tree
        if tree and len(space.path) > 1:
            return tree
        node = tree.nodes.active if tree else None
        return node.node_tree if node and node.select and node.type == 'GROUP' else None

    @classmethod
    def poll(cls, context):
        return cls.target(context) is not None

    def invoke(self, context, event):
        if not self.group_name:
            self.group_name = self.target(context).name
        self.filepath = bpy.path.clean_name(self.group_name)+self.filename_ext
        return ExportHelper.invoke(self,context,event)

    def execute(self, context):
        tree = bpy.data.node_groups.get(self.group_name) if self.group_name else self.target(context)
        if not tree or tree.bl_idname != 'GeometryNodeTree':
            return {'CANCELLED'}
        try:
            data = serialize(tree)
            destination = Path(self.filepath)
            with TemporaryDirectory(dir=destination.parent) as folder:
                staged = Path(folder)/destination.name
                staged.write_bytes(data)
                staged.replace(destination)
        except (ValueError, OSError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}
