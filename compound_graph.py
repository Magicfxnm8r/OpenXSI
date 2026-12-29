"""Compound hierarchy and connection projection for the Basic Emission workspace."""
from dataclasses import dataclass, field
import json
from ice_connections import TOPOLOGY, token

PROPERTY = 'openxsi_ice_compounds'
BUILT_INS = {'emitter', 'root'}
BOUNDARIES = {'@input', '@output'}
TINT = (.53, .51, .66, 1)
TRACE_TINT = (.43, .59, .64, 1)


@dataclass
class View:
    layout: dict
    extra: dict = field(default_factory=dict)
    links: tuple = ()
    title: str = ''
    trace: bool = False
    candidates: dict = field(default_factory=dict)

    def width(self, key):
        from emission_tree_view import WIDTHS
        return self.extra[key][3] if key in self.extra else WIDTHS[key]


def groups(obj):
    return json.loads(obj.get(PROPERTY, '{}'))


def descendants(key, records):
    if key not in records:
        return {key}
    return set().union(*(descendants(member, records) for member in records[key]['members']))


def members(records, path, leaves):
    if path:
        return records[path[-1]]['members']
    children = {key for record in records.values() for key in record['members']}
    return [key for key in (*leaves,*records) if key not in children]


def create(obj, path, selection):
    from emission_tree_view import positions
    records = groups(obj)
    leaves = positions(obj)
    visible = members(records,path,leaves)
    chosen = [key for key in visible if key in selection and key!='tree']
    if len(chosen)<2 or len(chosen)!=len(selection):
        return None
    index = max((int(key[1:]) for key in records), default=0)+1
    key = f'c{index}'
    placed = [records[item]['position'] if item in records else leaves[item] for item in chosen]
    records[key] = dict(title=f'Compound {index}',members=chosen,
                        position=[min(x for x,y in placed),min(y for x,y in placed)])
    if path:
        parent = records[path[-1]]
        insertion = parent['members'].index(chosen[0])
        updated = [item for item in parent['members'] if item not in chosen]
        updated.insert(insertion,key)
        parent['members'] = updated
    obj[PROPERTY] = json.dumps(records)
    return key


def persist_layout(obj, layout):
    from emission_tree_view import positions
    records = groups(obj)
    leaves = positions(obj)
    for key,xy in layout.items():
        if key in records:
            records[key]['position'] = xy
        elif key in leaves:
            leaves[key] = xy
    obj['openxsi_ice_node_positions'] = leaves
    if records:
        obj[PROPERTY] = json.dumps(records)


def is_compound(obj,key):
    return key in BUILT_INS or key in groups(obj)


def view(obj,path=()):
    from emission_tree_view import INPUTS, OUTPUTS, positions
    config = json.loads(obj['openxsi_particle_config'])
    disabled = set(config.get('ice_disconnected', ()))
    records = groups(obj)
    if path and path[-1] in BUILT_INS:
        return implementation_view(path[-1], disabled)
    if path and path[-1] not in records:
        path = ()
    leaves = positions(obj)
    current = members(records,path,leaves)
    layout = {key: tuple(records[key]['position']) if key in records else leaves[key] for key in current}
    leaf_owner = {leaf:key for key in current for leaf in descendants(key,records)}
    interface = {key: [] for key in current if key in records}
    edges = []
    candidates = {}

    def endpoint(key, leaf, index, output, label):
        if key not in interface:
            return index
        token = (leaf,index,output,label)
        if token not in interface[key]:
            interface[key].append(token)
        return interface[key].index(token)

    for original in TOPOLOGY['tree']:
        source,target,out,inp = original
        a,b = leaf_owner.get(source),leaf_owner.get(target)
        if a==b or not (a or b):
            continue
        if not a:
            a = '@input'
            interface.setdefault(a,[])
        if not b:
            b = '@output'
            interface.setdefault(b,[])
        output_name = INPUTS[target][inp] if a=='@input' else OUTPUTS[source][out]
        input_name = OUTPUTS[source][out] if b=='@output' else INPUTS[target][inp]
        edge = (a,b,endpoint(a,source,out,True,output_name),endpoint(b,target,inp,False,input_name))
        wire = token('tree', original)
        candidates[edge] = wire
        if wire not in disabled:
            edges.append(edge)

    extra = {}
    for key, ports in interface.items():
        label = records[key]['title'] if key in records else 'Graph Input' if key=='@input' else 'Graph Output'
        rows = [(index,output,label) for index,(_,_,output,label) in enumerate(ports)]
        extra[key] = (label,rows,TINT,145)
    if '@input' in interface:
        layout['@input'] = (min(x for x,y in layout.values())-171, min(y for x,y in layout.values()))
    if '@output' in interface:
        layout['@output'] = (max(layout[key][0]+(extra[key][3] if key in extra else 205) for key in current)+30,
                             min(y for x,y in layout.values()))
    return View(layout,extra,tuple(edges),records[path[-1]]['title'] if path else '',candidates=candidates)


def implementation_view(key,disabled):
    if key=='emitter':
        name = 'Emit from Position'
        nodes = {
            'rate': ('Birth count', (0,0), (), ('Convert rate to particles per frame', 'Whole particles this frame')),
            'direction': ('Velocity', (0,110), (), ('Sample direction cone', 'Apply speed')),
            'initialize': ('Initialize particle', (205,53), ('Birth count','Velocity'),
                           ('Position, size, mass, color', 'Orientation and state')),
            'emit': ('Append particles', (412,48), ('Particle records',), ('Emit within point limit',)),
        }
    else:
        name = 'Simulation Root'
        nodes = {
            'emit': ('Emission and state', (0,0), (), ('Initialize state and color',)),
            'step': ('Particle step', (205,0), ('Emission',), ('Advance particle simulation',)),
            'geometry': ('Publish particles', (412,0), ('Particle state',), ('Update particle geometry',)),
        }
    extra = {}
    for node,(title,_,inputs,details) in nodes.items():
        rows = [(0,True,'Result')]
        rows += [(index,False,label) for index,label in enumerate(inputs,1)]
        rows += [(label,False,label) for label in details]
        extra[node] = (title,rows,TRACE_TINT,174)
    candidates = {edge:token(key,edge) for edge in TOPOLOGY[key]}
    links = tuple(edge for edge,wire in candidates.items() if wire not in disabled)
    return View({node:spec[1] for node,spec in nodes.items()},extra,links,name+' / OpenXSI implementation',True,candidates)


def entry_button(box,unit):
    x,y,_,_ = box
    radius = 7*unit
    return x+15*unit,y+9*unit,radius


