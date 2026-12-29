"""Route ordered ICE Execute branches through Geometry Nodes."""
import bpy

MARKER = 'openxsi_ordered_execute'


def is_execute(node):
    return (getattr(node, 'type', None) == 'GROUP' and node.node_tree
            and bool(node.node_tree.get(MARKER)))


def add_execute(tree):
    definition = bpy.data.node_groups.new('Execute', 'GeometryNodeTree')
    node = None
    try:
        definition[MARKER] = True
        for name, direction in (('Port1', 'INPUT'), ('New Port', 'INPUT'),
                                ('Base Geometry', 'INPUT'), ('Execute', 'OUTPUT')):
            definition.interface.new_socket(name=name, in_out=direction, socket_type='NodeSocketGeometry')
        group_in = definition.nodes.new('NodeGroupInput')
        group_out = definition.nodes.new('NodeGroupOutput')
        group_in.location.x = -180
        group_out.location.x = 180
        definition.links.new(group_in.outputs['Base Geometry'], group_out.inputs['Execute'])
        node = tree.nodes.new('GeometryNodeGroup')
        node.node_tree = definition
        initial = geometry_source(tree)
        if initial is not None:
            tree.links.new(initial, node.inputs['Base Geometry'])
        return node
    except Exception:
        if node is not None:
            tree.nodes.remove(node)
        bpy.data.node_groups.remove(definition)
        raise


def branch_input(output):
    node = output.node
    supported = node.bl_idname in {'GeometryNodeStoreNamedAttribute', 'GeometryNodeDeleteGeometry'}
    translated = node.type == 'GROUP' and node.node_tree and node.node_tree.get('openxsi_ice_attribute_write')
    if output.type != 'GEOMETRY' or not (supported or translated):
        raise ValueError('Execute accepts ICE writes and Delete Geometry branches')
    socket = node.inputs.get('Geometry')
    if not socket or socket.type != 'GEOMETRY':
        raise ValueError('This branch has no Geometry input for ordered execution')
    return socket


def is_base_socket(socket):
    return socket.name == 'Base Geometry' and is_execute(socket.node)


def geometry_source(tree):
    return next((n.outputs.get('Geometry') for n in tree.nodes
                 if n.type == 'GROUP_INPUT' and n.outputs.get('Geometry')), None)


def route(tree, node, target, source, prior=None):
    """Change one branch and rebuild the serial geometry path."""
    sockets = [socket for socket in node.inputs if not is_base_socket(socket)]
    current = {socket.identifier: socket.links[0].from_socket for socket in sockets if socket.is_linked}
    desired = current.copy()
    if prior is not None:
        desired.pop(prior.identifier, None)
    if source is None:
        desired.pop(target.identifier, None)
    else:
        desired[target.identifier] = source
    ordered = [desired[s.identifier] for s in sockets if s.identifier in desired]
    if len({output.node for output in ordered}) != len(ordered):
        raise ValueError('Connect each command to a single Execute port')
    for output in ordered:
        branch_input(output)
        if any(is_execute(link.to_node) and link.to_node != node for link in output.links):
            raise ValueError('This command already belongs to another Execute node')

    base = node.inputs['Base Geometry']
    initial = base.links[0].from_socket if base.is_linked else None
    old_order = [current[s.identifier] for s in sockets if s.identifier in current]
    obsolete = []
    previous = initial
    for output in old_order:
        destination = branch_input(output)
        obsolete.extend(link for link in destination.links if link.from_socket == previous)
        previous = output

    planned = []
    previous = initial
    for index, output in enumerate(ordered):
        destination = branch_input(output)
        retained = [link for link in destination.links if link not in obsolete]
        if retained and index:
            raise ValueError('Disconnect the command’s Geometry input before sequencing it')
        if not retained:
            if previous is None:
                raise ValueError('The first Execute command needs a Geometry source')
            planned.append((previous, destination))
        previous = output

    branch_changes = [link for socket in (target, prior) if socket is not None for link in socket.links]
    removed = set(obsolete + branch_changes)
    added = planned + ([(source, target)] if source is not None else [])
    edges = {}
    for link in tree.links:
        if link not in removed:
            edges.setdefault(link.from_node, set()).add(link.to_node)
    for output, destination in added:
        pending = [destination.node]
        visited = set()
        while pending:
            candidate = pending.pop()
            if candidate == output.node:
                raise ValueError('Execute would create a cycle')
            if candidate not in visited:
                visited.add(candidate)
                pending.extend(edges.get(candidate, ()))
        edges.setdefault(output.node, set()).add(destination.node)

    definition = node.node_tree
    if definition.users > 1:
        target_id = target.identifier
        touched = {s.identifier for s in (target, prior) if s is not None}
        obsolete_pairs = {(link.from_socket,link.to_socket) for link in obsolete}
        node.node_tree = definition.copy()
        definition = node.node_tree
        sockets = [socket for socket in node.inputs if not is_base_socket(socket)]
        target = next(s for s in sockets if s.identifier == target_id)
        removed = {link for link in tree.links
                   if (link.from_socket, link.to_socket) in obsolete_pairs
                   or (link.to_node == node and link.to_socket.identifier in touched)}
    for link in removed:
        tree.links.remove(link)
    for output, destination in planned:
        tree.links.new(output, destination)
    if source is not None:
        if target.name == 'New Port':
            slot = next(s for s in definition.interface.items_tree if s.identifier == target.identifier)
            slot.name = f'Port{len(sockets)}'
            definition.interface.new_socket(name='New Port', in_out='INPUT', socket_type='NodeSocketGeometry')
            target = next(s for s in node.inputs if s.identifier == slot.identifier)
        tree.links.new(source, target)

    group_in = next(n for n in definition.nodes if n.type == 'GROUP_INPUT')
    group_out = next(n for n in definition.nodes if n.type == 'GROUP_OUTPUT')
    result = group_out.inputs['Execute']
    if ordered:
        last = next(socket for socket in reversed(node.inputs) if socket.is_linked and not is_base_socket(socket))
        definition.links.new(group_in.outputs[last.identifier], result)
    else:
        definition.links.new(group_in.outputs['Base Geometry'], result)
