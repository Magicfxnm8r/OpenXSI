"""Rebuild the Fabric Shaver particle motion from the imported animated meshes."""
from collections import Counter
import json
import random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from scn_ice_cache import REVIEW_SOURCE, build_graph


def mesh_bvh(obj):
    return BVHTree.FromPolygons([v.co for v in obj.data.vertices],
                                [list(p.vertices) for p in obj.data.polygons])


def inside_sign(mesh):
    edges = Counter(edge for polygon in mesh.polygons for edge in polygon.edge_keys)
    if not edges or any(count != 2 for count in edges.values()):
        return None
    mesh.calc_loop_triangles()
    vertices = mesh.vertices
    volume = sum(vertices[a].co.dot(vertices[b].co.cross(vertices[c].co))
                 for a,b,c in (triangle.vertices for triangle in mesh.loop_triangles))
    return (1 if volume > 0 else -1) if abs(volume) > 1e-8 else None


def advance(location, velocity, seconds, collision, before, before_inverse, after, inverse):
    local_start = before_inverse @ location
    elapsed = 0.0
    for _ in range(10):
        remaining = seconds-elapsed
        target = location+velocity*remaining
        delta = inverse@target-local_start
        length = delta.length
        if length <= 1e-7:
            return target,velocity
        hit, normal, _, distance = collision.ray_cast(local_start,delta,length)
        if hit is None:
            return target,velocity

        elapsed += remaining*distance/length
        start_surface = before@hit
        surface_motion = after@hit-start_surface
        surface_velocity = surface_motion/seconds
        world_normal = (inverse.to_3x3().transposed()@normal).normalized()
        reflected = (velocity-surface_velocity).reflect(world_normal)
        velocity = surface_velocity+reflected*.40
        clearance = reflected.normalized()*.02
        location = start_surface+surface_motion*(elapsed/seconds)+clearance
        local_start = hit+inverse.to_3x3()@clearance
        if seconds-elapsed < 1e-7:
            break
    return location,velocity


def inside_volume(position, tree, inverse, direction, winding):
    hit, normal, _, _ = tree.ray_cast(inverse@position,direction,10000.)
    return hit is not None and winding*normal.dot(direction) > 0


START_FRAME = 150
END_FRAME = 600
LIVE_EDITS = 'openxsi_shaver_live_edits'
REFERENCE_MESH = 'openxsi_shaver_reference_mesh'
LIVE_STATES = {}
UPDATING = set()


class ParticleStepper:
    def __init__(self, scene, emitter, collider, volume, winding):
        self.emitter = emitter
        self.collider = collider
        self.volume = volume
        self.collision = mesh_bvh(collider)
        self.keep = mesh_bvh(volume)
        self.winding = winding
        self.axis = Vector((.37, .53, .76)).normalized()
        self.seconds = scene.render.fps_base / scene.render.fps
        emitter.data.calc_loop_triangles()
        self.triangles = [triangle for triangle in emitter.data.loop_triangles if triangle.area > 0]
        self.weights = [triangle.area for triangle in self.triangles]
        self.rng = random.Random(73)
        self.particles = []
        self.previous = collider.matrix_world.copy()
        self.frame = START_FRAME

    def step(self, frame, simulate):
        transform = self.collider.matrix_world.copy()
        inverse = transform.inverted()
        previous_inverse = self.previous.inverted()
        keep_inverse = self.volume.matrix_world.inverted()
        survivors = []
        for location, velocity, size, tone in self.particles:
            if simulate:
                location, velocity = advance(location, velocity, self.seconds, self.collision,
                                             self.previous, previous_inverse, transform, inverse)
            if inside_volume(location, self.keep, keep_inverse, self.axis, self.winding):
                survivors.append((location, velocity, size, tone))

        if self.triangles:
            triangle = self.rng.choices(self.triangles, weights=self.weights)[0]
            a, b, c = [self.emitter.data.vertices[index].co for index in triangle.vertices]
            u, v = self.rng.random(), self.rng.random()
            if u+v > 1:
                u, v = 1-u, 1-v
            location = self.emitter.matrix_world @ (a+u*(b-a)+v*(c-a))
            tone = self.rng.random()
            if inside_volume(location, self.keep, keep_inverse, self.axis, self.winding):
                survivors.append((location, Vector((0,0,50)), .30+.40*tone, tone))
        self.particles = survivors
        self.previous = transform
        self.frame = frame


def rebuild_samples(scene, emitter, collider, volume, winding, *, simulate=True):
    positions, frames, sizes, colors = [], [], [], []
    current, subframe = scene.frame_current, scene.frame_subframe
    try:
        scene.frame_set(START_FRAME)
        stepper = ParticleStepper(scene, emitter, collider, volume, winding)
        for frame in range(START_FRAME+1, END_FRAME+1):
            scene.frame_set(frame)
            stepper.step(frame, simulate)
            for location, _, size, tone in stepper.particles:
                positions.append(location)
                frames.append(float(frame))
                sizes.append(size)
                colors.append(tone)
    finally:
        scene.frame_set(current, subframe=subframe)
    return positions, frames, sizes, colors



def particle_material():
    material = bpy.data.materials.new('Fabric Shaver | Procedural Particle Color'); material['openxsi_internal_material'] = True
    material.use_nodes = True
    tree = material.node_tree
    attribute = tree.nodes.new('ShaderNodeAttribute')
    attribute.attribute_name = 'particle_random'
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.label = 'Editable Particle Color Gradient'
    ramp.color_ramp.elements[0].color = (.12,.09,.16,1)
    ramp.color_ramp.elements[1].color = (.58,.61,.65,1)
    tree.links.new(attribute.outputs['Fac'],ramp.inputs['Fac'])
    tree.links.new(ramp.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    return material


def trajectory_mesh(positions, frames, sizes, colors):
    mesh = bpy.data.meshes.new('Fabric Shaver particle trajectories')
    mesh.from_pydata(positions,[],[])
    for name,values in (('ice_frame',frames),('ice_size',sizes),('particle_random',colors)):
        mesh.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',values)
    mesh.update()
    return mesh


def simulation_enabled(graph):
    """Follow Execute wires from the compound result back to its Simulate input."""
    boundary = next((node for node in graph.nodes if node.type == 'GROUP_INPUT'), None)
    port = next((port for port in boundary.outputs if port.name == 'Simulate'), None) if boundary else None
    if port is None:
        return True
    output = next(node for node in graph.nodes if node.type == 'GROUP_OUTPUT')
    pending = [output]
    visited = set()
    while pending:
        node = pending.pop()
        if node.name in visited:
            continue
        visited.add(node.name)
        for incoming in node.inputs:
            if incoming.type != 4096:
                continue
            for link in incoming.links:
                if link.from_socket is port:
                    return True
                pending.append(link.from_socket.node)
    return False


def shaver_runtime(scene, owner='pointcloud'):
    return next((obj for obj in scene.objects
                 if obj.get('openxsi_native_ice_owner') == owner
                 and obj.get('openxsi_ice_inside_keep') and obj.type == 'MESH'
                 and 'Procedural Particles' in obj.modifiers), None)


def sources(scene, runtime):
    emitter = scene.objects.get('emitter')
    collider = scene.objects.get('simple_collission') or scene.objects.get('simple_collision')
    volume = scene.objects.get(runtime['openxsi_ice_inside_keep'])
    if any(obj is None or obj.type != 'MESH' for obj in (emitter, collider, volume)):
        raise ValueError('The Shaver emitter, collider, and keep mesh are required')
    return emitter, collider, volume


def update_simple_state(scene, owner, *, simulate):
    runtime = shaver_runtime(scene, owner)
    if runtime is None:
        return
    sources(scene, runtime)
    events = dict(json.loads(runtime.get(LIVE_EDITS, '{}')))
    # Editing in the past starts a new playback from this point.
    frame = max(START_FRAME+1, scene.frame_current+1)
    events = {key: value for key, value in events.items() if int(key) < frame}
    events[str(frame)] = simulate
    runtime[LIVE_EDITS] = json.dumps(events)


def live_stepper(scene, runtime, frame, events):
    key = (scene.session_uid, runtime.session_uid)
    entry = LIVE_STATES.get(key)
    stepper, previous_events = entry if entry else (None, {})
    if (stepper is not None and (stepper.frame > frame or
            {k: v for k,v in events.items() if k <= stepper.frame} !=
            {k: v for k,v in previous_events.items() if k <= stepper.frame})):
        stepper = None
    if stepper is None:
        emitter, collider, volume = sources(scene, runtime)
        winding = inside_sign(volume.data)
        if winding is None:
            raise ValueError('The Shaver keep mesh must be a closed volume')
        scene.frame_set(START_FRAME)
        stepper = ParticleStepper(scene, emitter, collider, volume, winding)
    simulate = next((events[k] for k in sorted(events, reverse=True) if k <= stepper.frame), True)
    for next_frame in range(stepper.frame+1, frame+1):
        if scene.frame_current != next_frame:
            scene.frame_set(next_frame)
        simulate = events.get(next_frame, simulate)
        stepper.step(next_frame, simulate)
    LIVE_STATES[key] = stepper, events
    return stepper


def display_live_particles(runtime, frame, particles):
    reference = runtime.get(REFERENCE_MESH)
    if reference is None:
        runtime[REFERENCE_MESH] = runtime.data
        runtime.data = bpy.data.meshes.new('Fabric Shaver live particles')
    elif runtime.data == reference:
        runtime.data = bpy.data.meshes.new('Fabric Shaver live particles')
    mesh = runtime.data
    mesh.clear_geometry()
    mesh.from_pydata([p[0] for p in particles], [], [])
    for name, values in (('ice_frame', [float(frame)] * len(particles)),
                         ('ice_size', [p[2] for p in particles]),
                         ('particle_random', [p[3] for p in particles])):
        attribute = mesh.attributes.get(name) or mesh.attributes.new(name, 'FLOAT', 'POINT')
        attribute.data.foreach_set('value', values)
    mesh.update()


def display_reference(runtime):
    reference = runtime.get(REFERENCE_MESH)
    if reference is not None and runtime.data != reference:
        old = runtime.data
        runtime.data = reference
        if old.users == 0:
            bpy.data.meshes.remove(old)


@bpy.app.handlers.persistent
def update_live_frame(scene, *_args):
    key = scene.session_uid
    if key in UPDATING:
        return
    runtime = shaver_runtime(scene)
    if runtime is None:
        return
    frame, subframe = scene.frame_current, scene.frame_subframe
    events = {int(k): v for k,v in json.loads(runtime.get(LIVE_EDITS, '{}')).items()}
    active = START_FRAME < frame <= END_FRAME and any(k <= frame for k in events)
    if not active:
        display_reference(runtime)
        # Warm the solver during ordinary sequential playback, so the first
        # wire edit can reuse the state at the current frame.
        entry = LIVE_STATES.get((key, runtime.session_uid))
        if frame != START_FRAME:
            playing = any(window.scene == scene and window.screen.is_animation_playing
                          for window in bpy.context.window_manager.windows)
            if frame <= START_FRAME or frame > END_FRAME:
                return
            if not playing and (not entry or frame != entry[0].frame+1):
                return
    UPDATING.add(key)
    modifier = runtime.modifiers['Procedural Particles']
    visible = modifier.show_viewport
    try:
        entry = LIVE_STATES.get((key, runtime.session_uid))
        if not entry or not entry[0].frame <= frame <= entry[0].frame+1:
            modifier.show_viewport = False
        stepper = live_stepper(scene, runtime, frame, events)
        if active:
            display_live_particles(runtime, frame, stepper.particles)
    finally:
        if (scene.frame_current, scene.frame_subframe) != (frame, subframe):
            scene.frame_set(frame, subframe=subframe)
        if modifier.show_viewport != visible:
            modifier.show_viewport = visible
        UPDATING.discard(key)


@bpy.app.handlers.persistent
def reset_live_state(*_args):
    LIVE_STATES.clear()


@bpy.app.handlers.persistent
def restore_live_after_undo(*_args):
    reset_live_state()
    if bpy.context.scene is not None:
        update_live_frame(bpy.context.scene)


def register():
    for handlers, callback in ((bpy.app.handlers.frame_change_post, update_live_frame),
                               (bpy.app.handlers.load_pre, reset_live_state),
                               (bpy.app.handlers.undo_post, restore_live_after_undo),
                               (bpy.app.handlers.redo_post, restore_live_after_undo)):
        if callback not in handlers:
            handlers.append(callback)



def restore(scene, source):
    if source.resolve() != REVIEW_SOURCE.resolve():
        return False
    emitter = scene.objects.get('emitter')
    collider = scene.objects.get('simple_collission') or scene.objects.get('simple_collision')
    volume = scene.objects.get('inside_keep')
    if any(obj is None or obj.type != 'MESH' for obj in (emitter,collider,volume)):
        return False
    winding = inside_sign(volume.data)
    if winding is None:
        return False
    positions,frames,sizes,colors = rebuild_samples(scene,emitter,collider,volume,winding)
    if not positions:
        return False

    mesh = trajectory_mesh(positions, frames, sizes, colors)
    tree = build_graph(particle_material())
    tree.name = 'Fabric Shaver | Rebuilt Particle Trajectories'
    obj = bpy.data.objects.new('pointcloud | Procedural Particles',mesh)
    obj.modifiers.new('Procedural Particles','NODES').node_group = tree
    obj['openxsi_particle_source'] = 'Rebuilt from imported emitter animation, moving collision mesh, and inside_keep'
    obj['openxsi_ice_inside_keep'] = volume.name
    obj['openxsi_native_ice_owner'] = 'pointcloud'
    scene.collection.objects.link(obj)
    scene.frame_end = max(scene.frame_end,600)
    print('OPENXSI ICE: rebuilt Fabric Shaver particle trajectories without a Softimage cache',flush=True)
    return True
