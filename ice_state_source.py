"""Editable source topology for supported Softimage factory compounds."""
from copy import deepcopy
from functools import lru_cache

from ice_compound_import import SOFTIMAGE_LIBRARY, find_dependency
from xml.etree import ElementTree


SOURCE_NAMES = {
    'state': 'State',
    'simulation root': 'Simulation Root',
    'simple state': 'Simple State',
    'set particle color': 'Set Particle Color',
}


@lru_cache(maxsize=len(SOURCE_NAMES))
def template(compound_name):
    if compound_name in {'Simulation Root', 'Simple State'}:
        installation = SOFTIMAGE_LIBRARY.parents[1]
        particles = installation / 'Addons' / 'ICEFlowBuilder' / 'Data' / 'Compounds' / 'Particles'
        if compound_name == 'Simple State':
            path = particles / 'States' / 'Simple State.xsicompound'
        else:
            path = particles / 'Simulation Root.2.0.xsicompound'
    else:
        path = find_dependency(SOFTIMAGE_LIBRARY / f'{compound_name}.xsicompound', compound_name, '1.0')
    raw = path.read_bytes()
    if len(raw) > 8_000_000 or b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('Unsupported compound XML')
    source = ElementTree.fromstring(raw)
    definition = source.find('definition')
    if source.get('name') != compound_name or definition is None:
        raise ValueError('Invalid compound definition')

    nodes = {}
    for node in definition.findall('nodes/node'):
        index = node.attrib['index']
        kind = node.attrib['type']
        pos = {prop.get('name'): prop.text for prop in node.findall("datablob[@category='ui_infos']/prop")}
        label = 'Pass Through' if kind == 'PassThroughNode' else kind.removesuffix('Node')
        row = dict(id=index, type=kind, name=label,
                   position=(float(pos.get('posx',0)), -float(pos.get('posy',0))),
                   inputs=[], outputs=[])
        params = {p.get('name','').casefold(): p.get('value') for p in node.findall('param')}
        if kind == 'SetOneDataNode' and params.get('reference'):
            row['name'] = 'Set ' + params['reference']
        for port in node.findall('portdef'):
            name = port.attrib['name']
            entry = dict(id=f'{index}:in:{name.casefold()}', name=name, data_type=int(port.get('type',0)), connections=[])
            if name.casefold() in params:
                entry['value'] = params[name.casefold()]
            row['inputs'].append(entry)
        nodes[index] = row

    def socket(row, direction, name, kind=0):
        ports = row[direction]
        match = next((p for p in ports if p['name'].casefold()==name.casefold()), None)
        if match:
            return match
        entry = dict(id=f'{row["id"]}:{direction}:{name.casefold()}', name=name, data_type=kind, connections=[])
        ports.append(entry)
        return entry

    def wire(source_port,target):
        target['connections'].append(source_port['id'])
        source_port['connections'].append(target['id'])

    for link in definition.findall('connections/cnx'):
        target = socket(nodes[link.attrib['to_node']],'inputs',link.attrib['to_port'])
        output = socket(nodes[link.attrib['from_node']],'outputs',link.attrib['from_port'],target['data_type'])
        wire(output,target)

    exposed = {item.attrib['name']: item.attrib['type'] for item in definition.findall('.//layout//item')
               if item.get('type') in {'input','output'} and item.get('name')}
    incoming = dict(id='boundary_in', name='Inputs', type='GROUP_INPUT', inputs=[], outputs=[])
    outgoing = dict(id='boundary_out', name='Outputs', type='GROUP_OUTPUT', inputs=[], outputs=[])
    for port in definition.findall('exposed_ports/port'):
        name = port.attrib['username']
        row = nodes[port.attrib['index']]
        inner_name = port.attrib['portname']
        if exposed.get(name) == 'output':
            output = socket(row,'outputs',inner_name,4096)
            wire(output,socket(outgoing,'inputs',name,output['data_type']))
        else:
            target = socket(row,'inputs',inner_name)
            wire(socket(incoming,'outputs',name,target['data_type']),target)
    if not outgoing['inputs']:
        raise ValueError('Compound has no exposed output')
    comments = []
    for index, entry in enumerate(definition.findall('nodes/comment')):
        color = int(entry.get('title',65535))
        comments.append(dict(id=f'comment{index}',name=(entry.text or '').strip(),type='FRAME',
                             position=(float(entry.get('offsetx',0)),-float(entry.get('offsety',0))),
                             width=float(entry.get('sizex',240)),height=float(entry.get('sizey',90)),
                             color=tuple(((color >> shift) & 255)/255 for shift in (0,8,16)),
                             alpha=float(entry.get('background_alpha',.15))))
    return dict(tree=compound_name, category=source.get('category',''), tasks=source.get('tasks',''),
                nodes=[*nodes.values(),incoming,*comments], root=outgoing)


def record_for(parent, node):
    name = SOURCE_NAMES[node.type.replace('_',' ').casefold()]
    record = deepcopy(template(name))
    prefix = parent.record['root']['id'] + '/compound/' + node.name + '/'
    for row in [*record['nodes'],record['root']]:
        row['id'] = prefix + row['id']
        for port in (*row.get('inputs',()),*row.get('outputs',())):
            port['id'] = prefix + port['id']
            port['connections'] = [prefix + connection for connection in port['connections']]
    record['object'] = parent.record['object']
    record['compound'] = True
    return record
