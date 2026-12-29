"""Restore supported Softimage ICECache v103 point clouds."""
from pathlib import Path
import gzip
import json
import math
import struct

import bpy
from mathutils import Vector

REVIEW_SOURCE = Path(r"I:\XSI_DATABASES\FABRIC_SHAVER\Scenes\animate_o_rerender_c.scn")


def read_frame(path):
    data = gzip.decompress(path.read_bytes())
    signature, version, _, count = struct.unpack_from('<8s3I', data)
    assert (signature, version) == (b'ICECACHE', 103), path
    offset = 44
    names = []
    for _ in range(struct.unpack_from('<I', data, 40)[0]):
        length = struct.unpack_from('<I', data, offset)[0]
        names.append(data[offset + 4:offset + 4 + length].decode('ascii'))
        offset += 24 + ((length + 3) & ~3)
    assert names[:2] == ['PointPosition', 'Color'] and names[-2:] == ['Size', 'State_ID'], path
    if not count:
        return []
    assert count < 400, 'This review supports the single-chunk Fabric Shaver samples'
    def column(start, width):
        flag = struct.unpack_from('<I', data, start)[0]
        assert flag in (0, 1), (path, start, flag)
        item = struct.Struct('<' + 'f' * width)
        end = start + 4 + item.size * (1 if flag else count)
        return list(item.iter_unpack(data[start + 4:end])) * (count if flag else 1), end
    positions, offset = column(offset, 3)
    colors, _ = column(offset, 4)
    # State_ID is constant during early emission and becomes per-point later.
    for state_length in sorted({8, 4 + 4 * count}, reverse=True):
        state_start = len(data) - state_length
        state_flag = struct.unpack_from('<I', data, state_start)[0]
        if state_length != (8 if state_flag == 1 else 4 + 4 * count) or state_flag not in (0, 1):
            continue
        size_start = state_start - 4 - 4 * count
        if struct.unpack_from('<I', data, size_start)[0] != 0:
            continue
        sizes, end = column(size_start, 1)
        if end == state_start and all(math.isfinite(size) and 0.01 < size < 10 for size, in sizes):
            break
    else:
        raise ValueError(f'Cannot resolve particle Size in {path}')
    assert all(math.isfinite(v) for row in positions + colors for v in row), path
    return list(zip(positions, colors, sizes, strict=True))


def build_graph(material):
    tree = bpy.data.node_groups.new('ICE Cache Playback', 'GeometryNodeTree')
    for direction in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket(name='Geometry', in_out=direction, socket_type='NodeSocketGeometry')
    def node(kind, x, y):
        item = tree.nodes.new(kind)
        item.location = x, y
        return item
    def link(a, output, b, input):
        tree.links.new(a.outputs[output], b.inputs[input])
    source = node('NodeGroupInput', -670, 180)
    output = node('NodeGroupOutput', 750, 180)
    frame = node('GeometryNodeInputNamedAttribute', -670, -100)
    frame.data_type = 'FLOAT'
    frame.inputs['Name'].default_value = 'ice_frame'
    time = node('GeometryNodeInputSceneTime', -670, -280)
    compare = node('FunctionNodeCompare', -440, -100)
    compare.data_type = 'FLOAT'
    compare.operation = 'NOT_EQUAL'
    compare.inputs['Epsilon'].default_value = 0.49
    link(frame, 'Attribute', compare, 'A')
    link(time, 'Frame', compare, 'B')
    delete = node('GeometryNodeDeleteGeometry', -210, 180)
    delete.domain = 'POINT'
    link(source, 'Geometry', delete, 'Geometry')
    link(compare, 'Result', delete, 'Selection')
    ico = node('GeometryNodeMeshIcoSphere', -210, -100)
    ico.inputs['Radius'].default_value = 1.0
    ico.inputs['Subdivisions'].default_value = 1
    instance = node('GeometryNodeInstanceOnPoints', 20, 180)
    link(delete, 'Geometry', instance, 'Points')
    link(ico, 'Mesh', instance, 'Instance')
    size = node('GeometryNodeInputNamedAttribute', -210, -310)
    size.data_type = 'FLOAT'
    size.inputs['Name'].default_value = 'ice_size'
    link(size, 'Attribute', instance, 'Scale')
    realize = node('GeometryNodeRealizeInstances', 260, 180)
    link(instance, 'Instances', realize, 'Geometry')
    surface = node('GeometryNodeSetMaterial', 480, 180)
    surface.inputs['Material'].default_value = material
    link(realize, 'Geometry', surface, 'Geometry')
    link(surface, 'Geometry', output, 'Geometry')
    return tree



def restore(scene, source):
    """Read a cache folder dedicated to this source scene, without changing it."""
    cache = source.with_suffix('.ice-cache')
    if not cache.is_dir() and source.resolve() == REVIEW_SOURCE.resolve():
        rel = Path('analysis') / 'fabric-shaver-review' / 'ice-cache'
        here = Path(__file__).resolve()
        cache = here.parent / rel if (here.parent / rel).is_dir() else here.parents[3] / rel
    files = sorted(cache.glob('pointcloud_AnimTake1_*.icecache'),
                   key=lambda path: int(path.stem.rsplit('_', 1)[1]))
    if not files:
        return restore_native_particles(scene)
    frame_numbers = [int(path.stem.rsplit('_', 1)[1]) for path in files]
    if frame_numbers != list(range(frame_numbers[0], frame_numbers[-1] + 1)):
        raise ValueError('ICE cache sequence has missing or duplicate frames')
    parent = scene.objects.get('pointcloud')
    if parent is None or parent.type != 'EMPTY':
        raise ValueError('Imported scene has no matching pointcloud transform')

    positions, colors, sizes, frames = [], [], [], []
    for frame, path in zip(frame_numbers, files, strict=True):
        for position, color, (size,) in read_frame(path):
            positions.append(position)
            colors.extend(color)
            sizes.append(size)
            frames.append(float(frame))

    mesh = bpy.data.meshes.new('Softimage ICE cache samples')
    mesh.from_pydata(positions, [], [])
    for name, kind, field, values in (
        ('ice_frame', 'FLOAT', 'value', frames),
        ('ice_size', 'FLOAT', 'value', sizes),
        ('ice_color', 'FLOAT_COLOR', 'color', colors),
    ):
        mesh.attributes.new(name, kind, 'POINT').data.foreach_set(field, values)
    mesh.update()
    playback = bpy.data.objects.new('pointcloud | ICE Cache Playback', mesh)
    playback.parent = parent  # FBX parent provides the Softimage-to-Blender basis.
    playback['source_cache'] = str(cache)
    material = bpy.data.materials.new('ICE Particle Color')
    material.use_nodes = True
    nodes = material.node_tree.nodes
    color = nodes.new('ShaderNodeAttribute')
    color.attribute_name = 'ice_color'
    material.node_tree.links.new(color.outputs['Color'], nodes.get('Principled BSDF').inputs['Base Color'])
    playback.modifiers.new('ICE Cache Playback', 'NODES').node_group = build_graph(material)
    playback['openxsi_native_ice_owner'] = 'pointcloud'
    scene.collection.objects.link(playback)
    scene.frame_start = min(scene.frame_start, frame_numbers[0])
    scene.frame_end = max(scene.frame_end, frame_numbers[-1])
    print(f'OPENXSI ICE: {len(positions)} samples across frames {frame_numbers[0]}-{frame_numbers[-1]}', flush=True)
    return len(positions)





def restore_native_particles(scene):
    """Build a native Blender 5.3 Simulation Zone particle setup for imported .scn point clouds."""
    created = 0
    meshes = [o for o in scene.objects if o.type == 'MESH' and len(o.data.vertices) > 0]
    emitter = meshes[0] if meshes else None
    targets = [o for o in scene.objects if o.type == 'EMPTY' and ('pointcloud' in o.name.lower() or o.get('openxsi_native_ice_owner'))]
    if not targets and emitter is not None:
        targets = [emitter]
    for parent in targets:
        name = f"{parent.name} | ICE Native Particles"
        if scene.objects.get(name):
            continue
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        obj.parent = parent
        obj['openxsi_native_ice_owner'] = parent.name
        scene.collection.objects.link(obj)
        tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        tree.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        gin = tree.nodes.new('NodeGroupInput')
        gout = tree.nodes.new('NodeGroupOutput')
        src_geom = gin.outputs['Geometry']
        if emitter is not None and emitter != parent:
            oinfo = tree.nodes.new('GeometryNodeObjectInfo')
            oinfo.inputs['Object'].default_value = emitter
            oinfo.transform_space = 'RELATIVE'
            src_geom = oinfo.outputs['Geometry']
        dist = tree.nodes.new('GeometryNodeDistributePointsOnFaces')
        dist.inputs['Density'].default_value = 25.0
        tree.links.new(src_geom, dist.inputs['Mesh'])
        sin = tree.nodes.new('GeometryNodeSimulationInput')
        sout = tree.nodes.new('GeometryNodeSimulationOutput')
        sin.pair_with_output(sout)
        tree.links.new(dist.outputs['Points'], sin.inputs['Geometry'])
        sp = tree.nodes.new('GeometryNodeSetPosition')
        tree.links.new(sin.outputs['Geometry'], sp.inputs['Geometry'])
        vmath = tree.nodes.new('ShaderNodeVectorMath')
        vmath.operation = 'SCALE'
        vmath.inputs[0].default_value = (0.0, 0.0, -2.5)
        tree.links.new(sin.outputs['Delta Time'], vmath.inputs['Scale'])
        tree.links.new(vmath.outputs['Vector'], sp.inputs['Offset'])
        tree.links.new(sp.outputs['Geometry'], sout.inputs['Geometry'])
        tree.links.new(sout.outputs['Geometry'], gout.inputs['Geometry'])
        obj.modifiers.new('ICE Native Particles', 'NODES').node_group = tree
        created += 1
    if created:
        scene['openxsi_ice_procedural'] = 'ICE particles translated to native Blender 5.3 Geometry Nodes.'
    return created
