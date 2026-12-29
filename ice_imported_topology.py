"""Adapt captured ICE topology to the OpenXSI canvas."""
import json
from functools import lru_cache
from types import SimpleNamespace


GRAPH_KEY = 'openxsi_native_ice_graphs'
EDIT_KEY = 'openxsi_native_ice_edits'
OWNER_KEY = 'openxsi_native_ice_owner'
COLORS = {
    1: (.86,.48,.13,1), 2: (.20,.52,.24,1), 4: (.29,.76,.42,1),
    16: (.80,.74,.22,1), 512: (.75,.19,.24,1), 1024: (.66,.22,.67,1),
    4096: (.30,.32,.30,1), 8192: (.23,.53,.34,1),
}

REQUIRED_INPUTS = {
    'Simulation_Root': {'Emitter', 'Simulate'},
    'Emit_from_Geometry': {'Emitter1'},
    'Bounce_off_Surface': {'Surface1'},
    'Test_Inside_Geometry': {'Geometry'},
}


PORT_GROUPS = {
    'Emit_from_Geometry': (
        ('Emission Parameters', ('Emitter1', 'Select_Rate_Type', 'Time_Varying', 'Rate', 'Seed')),
        ('Initial Values', ('Mass', 'Size', 'Color', 'Shape', 'Orientation', 'Align_to_Surface_Normal', 'State_ID')),
        ('Direction and Speed', ('Select_Emit_Direction', 'Direction', 'Speed', 'Fast_Moving_Emitter')),
    ),
    'Simulation_Root': (
        ('State Machine', ('Use_State_Machine',)),
        ('Primary State', ('State_ID', 'Set_Particle_Color_to_State_Color', 'State_Color',
                           'Execute_Once_on_Enter_State1', 'Trigger1', 'Change_State_on_Trigger1',
                           'Execute_on_Trigger1')),
        ('Next States', ('Max_Iterations_Per_Frame', 'State1')),
        ('Post Simulation', ('PostSimExecute1',)),
    ),
    'State': (
        ('State Values', ('State_ID', 'Set_Particle_Color_to_State_Color', 'State_Color',
                          'Execute_Once_on_Enter_State1', 'Execute_Every_Frame1')),
        ('Triggers and Results', ('Trigger1', 'Change_State_on_Trigger1', 'Execute_on_Trigger1')),
    ),
}


@lru_cache(maxsize=8)
def decode(raw):
    return json.loads(raw)


# Unbounded inputs declared by the factory compound layouts.
VARIADIC_INPUTS = {
    'Emit_from_Geometry': {'Emitter1', 'Execute_on_Emit1'},
    'Simulation_Root': {'Execute1', 'Execute_Once_on_Enter_State1', 'Trigger1',
                        'Change_State_on_Trigger1', 'Execute_on_Trigger1', 'State1', 'PostSimExecute1'},
    'State': {'Execute_Once_on_Enter_State1', 'Execute_Every_Frame1', 'Trigger1',
              'Change_State_on_Trigger1', 'Execute_on_Trigger1'},
}


VARIADIC_INPUTS['Simple State'] = VARIADIC_INPUTS['State']


def extended_inputs(entry, wires, *, start=2):
    base = entry['name'].removesuffix(str(start-1))
    prefix = entry['id'] + '/new/'
    index = start
    while prefix+str(index) in wires:
        yield dict(entry, id=prefix+str(index), name=base+str(index),
                   family=entry['name'], connections=[])
        index += 1
    label = (base+str(index-1)).replace('_',' ')
    yield dict(entry, id=prefix+str(index), name=f'New ({label}) …',
               family=entry['name'], extension=True, connections=[])


def input_entries(row, wires):
    inputs = row.get('inputs', ())
    if row['type'] == 'ICETree':
        ports = []
        for entry in inputs:
            name = entry['name']
            number = name[4:] if name.casefold().startswith('port') else ''
            if entry.get('data_type') == 4096 and number.isdecimal():
                entry = dict(entry, name='Port'+number)
                ports.append((int(number), entry))
            yield entry
        if not ports:
            entry = dict(id=row['id'] + '.port1', name='Port1', data_type=4096, connections=[])
            yield entry
            ports.append((1, entry))
        index, entry = max(ports, key=lambda item: item[0])
        yield from extended_inputs(entry, wires, start=index+1)
        return
    families = VARIADIC_INPUTS.get(row['type'], ())
    for entry in inputs:
        yield entry
        if entry['name'] in families:
            yield from extended_inputs(entry, wires)



def source_name(obj):
    if obj.get(OWNER_KEY):
        return obj[OWNER_KEY]
    if obj.name == 'pointcloud | Procedural Particles' and obj.get('openxsi_particle_source'):
        return 'pointcloud'
    return obj.name


class Graph:
    is_editable = True

    def __init__(self, scene, record):
        self.scene = scene
        self.record = record
        self.session_uid = (scene.session_uid, record['root']['id'])
        self.nodes = []
        self.links = []
        self.ports = {}
        columns = {}
        edits = decode(scene.get(EDIT_KEY, '{}')).get(record['root']['id'], {})
        self.name = edits.get('name', record['tree'])
        positions = edits.get('positions', {})
        wires = edits.get('wires', {})
        # The export records connectivity. Use readable lanes when layout is absent.
        rows = [*record['nodes'], record['root']]
        for row in rows:
            node_id = row['id']
            outputs = row.get('outputs', [])
            is_root = row is record['root']
            targets = [port for port in outputs if port.get('connections')]
            column = 3 if is_root else 2 if row['type'] == 'Simulation_Root' else (
                1 if targets and any('.Simulation_Root.' in dest for p in targets for dest in p['connections']) else 0)
            top = columns.get(column, 0)
            columns[column] = top - 64 - 17 * (len(row.get('inputs', [])) + len(outputs) + len(PORT_GROUPS.get(row['type'], ())))
            x, y = positions.get(node_id, row.get('position', (column * 250, top)))
            labels = [row['name'], *(port['name'].replace('_',' ') for port in (*row.get('inputs',[]), *outputs)),
                      *(title for title, _ in PORT_GROUPS.get(row['type'],()))]
            title_width = 42+8*len(row['name'])
            port_width = 26+6.6*max(map(len,labels[1:]),default=0)
            width = max(116 if row['type'] == 'ICETree' else 92, min(240, max(title_width, port_width)))
            node = SimpleNamespace(name=node_id, label=row['name'], type=row['type'],
                                   bl_idname=row['type'], location_absolute=Point(x, y),
                                   width=width, select=False, inputs=[], outputs=[])
            self.nodes.append(node)
            if row['type'] == 'FRAME':
                node.width = row['width']
                node.dimensions = Point(row['width'], row['height'])
                node.color = row['color']
                node.use_custom_color = True
                node.get = {'openxsi_comment_height': row['height'],
                            'openxsi_comment_alpha': row['alpha']}.get
            for key in ('inputs', 'outputs'):
                for entry in (input_entries(row,wires) if key == 'inputs' else row.get(key, [])):
                    port = Port(node, entry, key == 'outputs')
                    self.ports[port.identifier] = port
                    getattr(node, key).append(port)
        for port in self.ports.values():
            if port.is_output:
                continue
            for source_id in wires.get(port.identifier, port.entry.get('connections', [])):
                source = self.ports.get(source_id)
                if source and source.is_output:
                    link = SimpleNamespace(from_socket=source, to_socket=port)
                    self.links.append(link)
                    source.links.append(link)
                    port.links.append(link)

    def connection_errors(self):
        errors = {}
        root_id = self.record['root']['id']
        for node in self.nodes:
            required = REQUIRED_INPUTS.get(node.type, ())
            root_has_execution = any(port.type == 4096 and port.is_linked for port in node.inputs)
            for port in node.inputs:
                name = port.entry['name']
                root_execution = node.name == root_id and port.type == 4096 and not root_has_execution
                if (name in required or root_execution) and port.entry.get('connections') and not port.is_linked:
                    errors.setdefault(node.name,[]).append(name.replace('_',' '))
        return errors

    def diagnostic_nodes(self):
        if self.record.get('compound'):
            return {}, set()
        root = self.record['root']['id']
        missing = self.connection_errors()
        # An empty ICETree is valid. Flag the execution branch detached from it.
        missing.pop(root, None)
        errors = {name:'Missing required connection: '+', '.join(ports) for name,ports in missing.items()}
        upstream = {}
        downstream = {}
        for link in self.links:
            a,b = link.from_socket.node.name,link.to_socket.node.name
            upstream.setdefault(b,set()).add(a)
            downstream.setdefault(a,set()).add(b)

        def walk(seeds, edges, stop=()):
            visited = set(stop)
            result = set()
            pending = list(seeds)
            while pending:
                name = pending.pop()
                if name not in visited:
                    visited.add(name)
                    result.add(name)
                    pending.extend(edges.get(name,()))
            return result

        live = walk([root],upstream)
        detached = {}
        for target in self.ports.values():
            if target.is_output or target.type != 4096 or target.is_linked:
                continue
            for source_id in target.entry.get('connections',()):
                source = self.ports.get(source_id)
                if source and source.node.name not in live:
                    message = 'Execution output has no path to ICETree'
                    if target.node.name != root:
                        errors.setdefault(source.node.name, message)
                        continue
                    detached[source.node.name] = message
                    if source.node.type == 'Simulation_Root':
                        # The simulation's execution inputs lose their context too.
                        # Data producers and tasks inside a State keep their own context.
                        for port in source.node.inputs:
                            if port.type == 4096:
                                for link in port.links:
                                    producer = link.from_socket.node.name
                                    if producer not in live:
                                        detached[producer] = message
        reachable_without_errors = walk([root],upstream,errors)
        affected = (walk(errors,upstream) - reachable_without_errors) | walk(errors,downstream)
        for name, message in detached.items():
            errors.setdefault(name, message)
        return errors, affected - errors.keys()

    def as_pointer(self):
        return self.session_uid

    def updated(self, data):
        root_id = self.record['root']['id']
        if 'delta' in data:
            dx, dy = data['delta']
            return root_id, 'positions', {
                n.name: [n.location_absolute.x + dx, n.location_absolute.y + dy]
                for n in self.nodes if n.name in data['nodes']}
        source = self.ports.get(data['source'][1])
        target = self.ports.get(data['target'][1])
        if not source or not target or not source.is_output or target.is_output or source.type != target.type:
            return None
        if data.get('disconnect'):
            incoming = [link.from_socket.identifier for link in target.links]
            if source.identifier not in incoming:
                return None
            return root_id, 'wires', {target.identifier: [identifier for identifier in incoming
                                                         if identifier != source.identifier]}
        prior = self.ports.get(data['prior'][1]) if data.get('prior') else None
        pending, visited = [target.node.name], set()
        while pending:
            node_id = pending.pop()
            if node_id == source.node.name:
                return None
            if node_id in visited:
                continue
            visited.add(node_id)
            pending.extend(link.to_socket.node.name for link in self.links
                           if link.from_socket.node.name == node_id
                           and link.to_socket is not target
                           and not (link.to_socket is prior and link.from_socket is source))
        updates = {target.identifier: [source.identifier]}
        if prior and prior is not target:
            updates[prior.identifier] = [link.from_socket.identifier for link in prior.links
                                         if link.from_socket is not source]
        return root_id, 'wires', updates


class Point:
    def __init__(self, x, y):
        self.x, self.y = x, y

    def __iter__(self):
        return iter((self.x, self.y))


class Port:
    enabled = True
    hide = False
    bl_idname = ''

    def __init__(self, node, entry, output):
        self.node, self.entry, self.is_output = node, entry, output
        self.identifier = entry['id']
        self.name = entry['name'].replace('_', ' ')
        self.type = entry.get('data_type')
        self.links = []

    @property
    def is_linked(self):
        return bool(self.links)

    def as_pointer(self):
        return self.identifier


def scene_edit_key(scene):
    return scene.as_pointer(), scene.get(EDIT_KEY, '')


def graph_scene_is_current(graph, scene):
    if graph is None:
        return False
    try:
        return graph.scene.as_pointer() == scene.as_pointer()
    except ReferenceError:
        return False


def graph(context, view):
    obj = context.active_object
    scene = context.scene
    if obj is None or scene is None:
        return None
    raw = scene.get(GRAPH_KEY)
    if not raw:
        return None
    key = (scene.session_uid, source_name(obj), raw, scene_edit_key(scene))
    previous = view.source_graph
    if view.source_key != key or (previous is not None and not graph_scene_is_current(previous, scene)):
        view.source_key = key
        view.source_graph = None
        try:
            record = next((r for r in decode(raw) if r['object'] == key[1]), None)
            if record:
                view.source_graph = Graph(scene, record)
                if previous and previous.session_uid == view.source_graph.session_uid:
                    selected = {n.name for n in previous.nodes if n.select}
                    for node in view.source_graph.nodes:
                        node.select = node.name in selected
        except (KeyError, TypeError, ValueError):
            pass
    return view.source_graph


def rename(tree, name):
    edits = decode(tree.scene.get(EDIT_KEY, '{}'))
    edits.setdefault(tree.record['root']['id'], {})['name'] = name
    tree.scene[EDIT_KEY] = json.dumps(edits)


def edit(context, tree_id, payload):
    from ast import literal_eval

    view = SimpleNamespace(source_key=None, source_graph=None)
    tree = graph(context, view)
    if tree is not None and str(tree.as_pointer()) != tree_id:
        try:
            scene_id, target_id = literal_eval(tree_id)
        except (ValueError, TypeError, SyntaxError):
            return False
        if scene_id != tree.scene.session_uid or not isinstance(target_id,str):
            return False
        while tree.record['root']['id'] != target_id:
            prefix = tree.record['root']['id'] + '/compound/'
            if not target_id.startswith(prefix):
                return False
            node = next((n for n in tree.nodes if target_id.startswith(prefix+n.name+'/')),None)
            tree = source_compound_graph(tree,node) if node else None
            if tree is None:
                return False
    if tree is None or str(tree.as_pointer()) != tree_id:
        return False
    result = tree.updated(payload)
    if not result:
        return False
    root, kind, updates = result
    scene = context.scene
    edits = json.loads(scene.get(EDIT_KEY, '{}'))
    edits.setdefault(root, {}).setdefault(kind, {}).update(updates)
    previous = scene.get(EDIT_KEY)
    scene[EDIT_KEY] = json.dumps(edits)
    if kind == 'wires' and tree.record['tree'] == 'Simple State':
        from scn_fabric_particles import simulation_enabled, update_simple_state

        try:
            enabled = simulation_enabled(Graph(scene, tree.record))
            if enabled != simulation_enabled(tree):
                update_simple_state(scene, tree.record['object'], simulate=enabled)
        except (ValueError, RuntimeError):
            if previous is None:
                del scene[EDIT_KEY]
            else:
                scene[EDIT_KEY] = previous
            raise
    return True


def source_compound_graph(parent, node):
    from ice_state_source import record_for
    from xml.etree.ElementTree import ParseError

    try:
        return Graph(parent.scene, record_for(parent,node))
    except (OSError, ValueError, KeyError, ParseError):
        return None
