"""Mesh operations for the ICE Tree topology tools."""
import json
import random

import bmesh
import bpy
from mathutils import Vector


def polygon_description(text, vertex_count):
    values = [int(word) for word in text.replace(',', ' ').split()]
    faces, face = [], []
    for index in values:
        if index >= 0:
            if index >= vertex_count or index in face:
                raise ValueError('Polygon indices must be in range and unique within each polygon')
            face.append(index)
        elif face:
            if len(face) < 3:
                raise ValueError('A polygon needs at least three vertices')
            faces.append(face)
            face = []
    if face:
        raise ValueError('End each polygon with a negative index')
    if not faces:
        raise ValueError('Enter at least one polygon')
    return faces


def make_object(context, name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    context.collection.objects.link(obj)
    for selected in context.selected_objects:
        selected.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


def create_topology(context, vertices, description):
    if any(len(point) != 3 for point in vertices):
        raise ValueError('Each vertex needs three coordinates')
    from math import isfinite

    vertices = [tuple(float(value) for value in point) for point in vertices]
    if any(not all(map(isfinite, point)) for point in vertices):
        raise ValueError('Vertex coordinates must be finite')
    faces = polygon_description(description, len(vertices))
    mesh = bpy.data.meshes.new('ICE Topology')
    try:
        mesh.from_pydata(vertices, [], faces)
        if mesh.validate():
            raise ValueError('The polygon description contains invalid topology')
        mesh.update()
    except Exception:
        bpy.data.meshes.remove(mesh)
        raise
    return make_object(context, 'ICE Topology', mesh)


def inset_region(obj, thickness, indices):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        if any(index < 0 or index >= len(bm.faces) for index in indices):
            raise ValueError('Polygon index is outside the mesh')
        faces = [bm.faces[index] for index in sorted(set(indices))] if indices else list(bm.faces)
        if not faces:
            raise ValueError('The mesh has no polygons')
        bmesh.ops.inset_region(bm, faces=faces, use_boundary=True, use_even_offset=True,
                               thickness=thickness)
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        bm.to_mesh(obj.data)
        obj.data.update()
    finally:
        bm.free()


def closed_convex_planes(bm, epsilon):
    if not bm.faces or any(not edge.is_manifold for edge in bm.edges):
        raise ValueError('Choose a closed convex polygon mesh')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    planes = [(face.verts[0].co.copy(), face.normal.copy()) for face in bm.faces]
    if any((vertex.co - origin).dot(normal) > epsilon
           for origin, normal in planes for vertex in bm.verts):
        raise ValueError('The source mesh must be convex')
    return planes


def slice_seeds(context, source, count, random_seed, from_volume):
    geometry = source.evaluated_get(context.evaluated_depsgraph_get()).data
    rng = random.Random(random_seed)
    if from_volume:
        bm = bmesh.new()
        try:
            bm.from_mesh(geometry)
            planes = closed_convex_planes(bm, 1e-6)
            bounds = [(min(v.co[i] for v in bm.verts), max(v.co[i] for v in bm.verts))
                      for i in range(3)]
        finally:
            bm.free()
        points = []
        for _ in range(count * 1000):
            point = Vector(rng.uniform(lo, hi) for lo, hi in bounds)
            if all((point-origin).dot(normal) <= 0 for origin, normal in planes):
                points.append(point)
                if len(points) == count:
                    break
        if len(points) != count:
            raise ValueError('Could not fill the source volume with the requested seeds')
    else:
        geometry.calc_loop_triangles()
        triangles = [tri for tri in geometry.loop_triangles if tri.area > 0]
        if not triangles:
            raise ValueError('The emitter needs faces with positive area')
        points = []
        for triangle in rng.choices(triangles, weights=[tri.area for tri in triangles], k=count):
            a, b, c = (geometry.vertices[i].co for i in triangle.vertices)
            u, v = rng.random(), rng.random()
            if u+v > 1:
                u, v = 1-u, 1-v
            points.append(a+u*(b-a)+v*(c-a))
    mesh = bpy.data.meshes.new('ICE Slice Seeds')
    mesh.from_pydata(points, [], [])
    obj = make_object(context, 'ICE Slice Seeds', mesh)
    obj.matrix_world = source.matrix_world
    return obj


def shatter(context, source, seeds, inset):
    depsgraph = context.evaluated_depsgraph_get()
    geometry = source.evaluated_get(depsgraph).data
    seed_geometry = seeds.evaluated_get(depsgraph).data
    transform = source.matrix_world
    points = (seed_geometry.points if seeds.type == 'POINTCLOUD' else seed_geometry.vertices)
    points = list(dict.fromkeys(tuple(seeds.matrix_world @ point.co) for point in points))
    if len(points) < 2:
        raise ValueError('Use at least two distinct seed points')
    points = [Vector(point) for point in points]
    bm = bmesh.new()
    verts, faces, chunks, colors = [], [], [], []
    rng = random.Random(73)
    try:
        bm.from_mesh(geometry)
        bm.transform(transform)
        bm.normal_update()
        if not bm.verts:
            raise ValueError('The source mesh has no vertices')
        extent = max(max(v.co[axis] for v in bm.verts)-min(v.co[axis] for v in bm.verts)
                     for axis in range(3))
        epsilon = max(1e-9, extent * 1e-6)
        closed_convex_planes(bm, epsilon)
        for index, seed in enumerate(points):
            cell = bm.copy()
            try:
                for other in points:
                    direction = other-seed
                    if direction.length <= epsilon:
                        continue
                    normal = direction.normalized()
                    origin = (seed+other)*.5-normal*(inset*.5)
                    distances = [(v.co-origin).dot(normal) for v in cell.verts]
                    if not distances or min(distances) >= -epsilon:
                        cell.clear()
                        break
                    if max(distances) <= epsilon:
                        continue
                    cut = bmesh.ops.bisect_plane(cell, geom=[*cell.verts,*cell.edges,*cell.faces],
                                                 dist=epsilon, plane_co=origin, plane_no=normal,
                                                 clear_outer=True)
                    boundary = [edge for edge in cut['geom_cut']
                                if isinstance(edge, bmesh.types.BMEdge)
                                and edge.is_valid and edge.is_boundary]
                    if boundary:
                        bmesh.ops.holes_fill(cell, edges=boundary, sides=0)
                if not cell.faces:
                    continue
                if any(not edge.is_manifold for edge in cell.edges):
                    raise ValueError('A slice produced an open chunk')
                bmesh.ops.recalc_face_normals(cell, faces=list(cell.faces))
                cell.verts.index_update()
                offset = len(verts)
                verts.extend(tuple(vertex.co) for vertex in cell.verts)
                faces.extend(tuple(offset+vertex.index for vertex in face.verts) for face in cell.faces)
                chunks.extend([index] * len(cell.verts))
                colors.extend([(*[rng.random() for _ in range(3)], 1.0)] * len(cell.verts))
            finally:
                cell.free()
    finally:
        bm.free()
    if not faces:
        raise ValueError('No chunks remain. Check the seed positions and inset.')
    mesh = bpy.data.meshes.new('ICE Shatter')
    mesh.from_pydata(verts, [], faces)
    mesh.attributes.new('ChunkID', 'INT', 'POINT').data.foreach_set('value', chunks)
    mesh.attributes.new('Color', 'FLOAT_COLOR', 'POINT').data.foreach_set(
        'color', [channel for color in colors for channel in color])
    mesh.update()
    return make_object(context, 'ICE Shatter', mesh)


class IceModelingDialog:
    def invoke(self, context, _event):
        return __import__('generic_ppg').open_operator_ppg(context, self, width=450)

    def run(self, context):
        raise NotImplementedError

    def execute(self, context):
        try:
            self.run(context)
        except (ValueError, TypeError, RuntimeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        from ice_native_canvas import push_canvas_undo

        push_canvas_undo(self.bl_label)
        return {'FINISHED'}


class OPENXSI_OT_ice_create_topology(IceModelingDialog, bpy.types.Operator):
    bl_idname = 'openxsi.ice_create_topology'
    bl_label = 'Create Topo'

    positions: bpy.props.StringProperty(name='Vertex Positions', default='[[0,0,0],[1,0,0],[0,1,0]]')
    polygons: bpy.props.StringProperty(name='Polygonal Description', default='0,1,2,-1')

    def run(self, context):
        create_topology(context, json.loads(self.positions), self.polygons)


class OPENXSI_OT_ice_inset_region(IceModelingDialog, bpy.types.Operator):
    bl_idname = 'openxsi.ice_inset_region'
    bl_label = 'Inset Polygon Island'

    inset: bpy.props.FloatProperty(name='Inset', default=.1, subtype='DISTANCE')
    polygons: bpy.props.StringProperty(name='Polygon Indices',
        description='Comma-separated face indices. Leave blank to inset every face')

    def run(self, context):
        obj = context.active_object
        if not obj or obj.type != 'MESH' or obj.mode != 'OBJECT' or not obj.is_editable:
            raise ValueError('Choose an editable polygon mesh in Object mode')
        inset_region(obj, self.inset, [int(word) for word in self.polygons.replace(',', ' ').split()])


class OPENXSI_OT_ice_build_slice_planes(IceModelingDialog, bpy.types.Operator):
    bl_idname = 'openxsi.ice_build_slice_planes'
    bl_label = 'Build Slice Planes'

    emitter: bpy.props.StringProperty(name='Emitter Mesh')
    count: bpy.props.IntProperty(name='Points', default=12, min=2)
    seed: bpy.props.IntProperty(name='Seed', default=73)
    from_volume: bpy.props.BoolProperty(name='Emit From Volume', default=True)

    def draw(self, context):
        self.layout.prop_search(self, 'emitter', context.scene, 'objects')
        for name in ('count', 'seed', 'from_volume'):
            self.layout.prop(self, name)

    def run(self, context):
        emitter = context.scene.objects.get(self.emitter) if self.emitter else context.active_object
        if not emitter or emitter.type != 'MESH':
            raise ValueError('Choose an emitter mesh')
        slice_seeds(context, emitter, self.count, self.seed, self.from_volume)


class OPENXSI_OT_ice_basic_shatter(IceModelingDialog, bpy.types.Operator):
    bl_idname = 'openxsi.ice_basic_shatter'
    bl_label = 'Create Basic Shatter from Point Cloud'

    source: bpy.props.StringProperty(name='Polygon Mesh')
    seeds: bpy.props.StringProperty(name='Point Cloud')
    inset: bpy.props.FloatProperty(name='Inset Gap', default=.002, min=0, subtype='DISTANCE')

    def draw(self, context):
        self.layout.prop_search(self, 'source', context.scene, 'objects')
        self.layout.prop_search(self, 'seeds', context.scene, 'objects')
        self.layout.prop(self, 'inset')

    def run(self, context):
        source = context.scene.objects.get(self.source)
        seeds = context.scene.objects.get(self.seeds)
        if not source or source.type != 'MESH' or not seeds or seeds.type not in {'MESH', 'POINTCLOUD'}:
            raise ValueError('Choose a source polygon mesh and a seed point cloud')
        if source == seeds:
            raise ValueError('Choose separate source and seed objects')
        shatter(context, source, seeds, self.inset)


CLASSES = (OPENXSI_OT_ice_create_topology, OPENXSI_OT_ice_inset_region,
           OPENXSI_OT_ice_build_slice_planes, OPENXSI_OT_ice_basic_shatter)


def draw_tools(layout):
    column = layout.column()
    column.operator_context = 'INVOKE_DEFAULT'
    for cls in CLASSES:
        column.operator(cls.bl_idname)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
