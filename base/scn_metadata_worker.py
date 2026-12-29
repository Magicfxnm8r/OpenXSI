# Softimage 2015 SP2 worker metadata. Python 2 compatible.
import json
import os

def value(parameter):
    try:
        data = parameter.Value
        if data is None or isinstance(data, (bool, int, long, float, basestring)):
            return data
        return [float(data.Red), float(data.Green), float(data.Blue)]
    except Exception:
        return None

def graph(shader, result):
    key = str(shader.FullName)
    if key in result:
        return key
    record = {'parameters': {}, 'links': {}}
    result[key] = record
    try:
        record['progid'] = str(shader.ProgID)
    except Exception:
        record['progid'] = str(shader.Type)
    for parameter in shader.Parameters:
        name = str(parameter.ScriptName)
        record['parameters'][name] = value(parameter)
        for component in (('x','y','z') if name in ('repeats','min','max') else ()):
            try:
                record['parameters'][name+'.'+component] = Application.GetValue(key+'.'+name+'.'+component)
            except Exception:
                pass
        try:
            source = parameter.Source
            if source is not None:
                target = source.Parent if str(source.FullName).endswith('.out') else source
                if hasattr(target, 'Parameters'):
                    record['links'][name] = graph(target, result)
        except Exception:
            pass
    return key

def collect():
    result = {'materials': {}, 'lights': {}, 'visibility': {}, 'version': str(Application.Version()), 'supports': []}
    for obj in Application.ActiveSceneRoot.FindChildren():
        try:
            result['visibility'][str(obj.Name)] = {
                'viewport': bool(Application.GetValue(str(obj.FullName)+'.visibility.viewvis')),
                'render': bool(Application.GetValue(str(obj.FullName)+'.visibility.rendvis')),
                'parent': str(obj.Parent.Name),
            }
        except Exception:
            pass
        if str(obj.Type).lower() in ('texture support','texturesupport'):
            result['supports'].append({'name': str(obj.Name), 'parent': str(obj.Parent.Name), 'parameters': dict((str(p.ScriptName), value(p)) for p in obj.ActivePrimitive.Parameters)})
        materials = []
        try:
            materials.append(obj.Material)
        except Exception:
            pass
        if str(obj.Type) == 'polymsh':
            for cluster in obj.ActivePrimitive.Geometry.Clusters:
                if str(cluster.Type) == 'poly':
                    try:
                        materials.append(cluster.Material)
                    except Exception:
                        pass
        for material in materials:
            if material is None:
                continue
            key = str(material.FullName)
            entry = result['materials'].get(key)
            if entry is None:
                nodes = {}
                root = graph(material, nodes)
                entry = {'name': str(material.Name), 'root': root, 'nodes': nodes, 'objects': []}
                result['materials'][key] = entry
            name = str(obj.Name)
            if name not in entry['objects']:
                entry['objects'].append(name)
        if str(obj.Type) == 'light':
            try:
                shader = obj.Shaders(0)
                result['lights'][str(obj.Name)] = dict((str(p.ScriptName),value(p)) for p in shader.Parameters)
            except Exception:
                pass
    return result

def write_metadata():
    path = os.environ['OPENXSI_SCN_FBX']+'.json'
    with open(path, 'w') as stream:
        json.dump(collect(), stream, indent=2)
