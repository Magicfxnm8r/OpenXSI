"""Collect native ICE graph topology through the Softimage object model (Python 2)."""
import json
import os


def attribute(obj, name, default=None):
    try:
        return getattr(obj, name)
    except Exception:
        return default


def port_record(port, include_value):
    record = {'id': port.FullName, 'name': port.Name}
    for prop, key in (('DataType', 'data_type'), ('StructureType', 'structure'),
                      ('ContextType', 'context'), ('GroupIndex', 'group')):
        value = attribute(port, prop)
        if value is not None:
            record[key] = int(value)
    record['connections'] = [item.FullName for item in attribute(port, 'ConnectedPorts', ())]
    if include_value and not record['connections']:
        value = attribute(port, 'Value')
        scalar = (bool, int, float, basestring)
        if isinstance(value, scalar):
            record['value'] = value
        elif isinstance(value, (tuple, list)) and all(isinstance(item, scalar) for item in value):
            record['value'] = list(value)
    return record


def describe_node(node):
    return {
        'id': node.FullName,
        'name': node.Name,
        'type': str(attribute(node, 'Type', '')),
        'inputs': [port_record(port, True) for port in attribute(node, 'InputPorts', ())],
        'outputs': [port_record(port, False) for port in attribute(node, 'OutputPorts', ())],
    }


def capture(root, target):
    trees = []
    for obj in root.FindChildren():
        primitive = obj.ActivePrimitive
        if primitive is None:
            continue
        for tree in attribute(primitive, 'ICETrees', ()):
            entry = {'object': obj.FullName, 'tree': tree.Name}
            try:
                entry['root'] = describe_node(tree)
                entry['nodes'] = [describe_node(node) for node in tree.Nodes]
            except Exception as error:
                entry['graph_error'] = str(error)
            trees.append(entry)
    with open(target + '.partial', 'w') as stream:
        json.dump(trees, stream, indent=2)
    os.rename(target + '.partial', target)
