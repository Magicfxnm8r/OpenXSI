"""Image-only texture display with owned UVs and per-object rollback.

This is a bounded Blender display adapter, not a native projection evaluator.
"""
import math
from array import array
import bpy
from bpy.app.handlers import persistent

UV_NAME = 'OpenXSI Placement UV'
OWNER_KEY = 'openxsi_placement_uv_v2'
BUSY = False
LAST_REPORT = {}


def label(space):
    if space.shading.type == 'SOLID' and space.shading.color_type == 'TEXTURE':
        return 'Textured'
    return {'WIREFRAME': 'Wireframe', 'SOLID': 'Shaded',
            'MATERIAL': 'Material Preview', 'RENDERED': 'High Quality'}[space.shading.type]


def upstream(socket, seen=None):
    """Only follow direct image, reroute and supported normal conversion paths.

    Arbitrary mixes/procedurals cannot be represented by one Workbench image.
    """
    seen = set() if seen is None else seen
    if not socket or not socket.is_linked:
        return None
    node = socket.links[0].from_node
    pointer = node.as_pointer()
    if pointer in seen:
        return None
    seen.add(pointer)
    if node.type == 'TEX_IMAGE':
        return node if node.image else None
    inputs = {'REROUTE': ('Input',), 'BUMP': ('Height', 'Normal'),
              'NORMAL_MAP': ('Color',)}.get(node.type, ())
    for name in inputs:
        found = upstream(node.inputs.get(name), seen)
        if found:
            return found
    return None


def binding(mat, mesh):
    if not mat or not mat.use_nodes or mat.library or mat.node_tree.library:
        return None
    tree = mat.node_tree
    output = next((n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL'
                   and n.is_active_output), None)
    surface = output.inputs.get('Surface') if output else None
    shader = surface.links[0].from_node if surface and surface.is_linked else None
    if not shader or shader.type != 'BSDF_PRINCIPLED':
        return None
    color = shader.inputs.get('Base Color')
    image = upstream(color)
    # A linked unsupported color graph must not silently show the bump instead.
    if color and color.is_linked and image is None:
        return None
    image = image or upstream(shader.inputs.get('Normal'))
    if not image:
        return None
    owned = mesh.get(OWNER_KEY)
    uv = next((u.name for u in mesh.uv_layers if u.active_render
               and u.name != owned), None)
    repeat = (1., 1., 1.)
    vector = image.inputs.get('Vector')
    if vector and vector.is_linked:
        node = vector.links[0].from_node
        if node.type == 'VECT_MATH' and node.operation == 'MULTIPLY':
            if node.inputs[1].is_linked or not node.inputs[0].is_linked:
                return None
            repeat = tuple(node.inputs[1].default_value)
            node = node.inputs[0].links[0].from_node
        if node.type == 'UVMAP':
            uv = node.uv_map
        else:
            return None
    if not uv or uv == owned or uv not in mesh.uv_layers:
        return None
    if not all(math.isfinite(v) for v in repeat):
        return None
    return image, uv, repeat


def _write_uv(layer, values):
    layer.data.foreach_set('uv', values)


def _plan(obj):
    mesh = obj.data
    bindings = [binding(slot.material, mesh) for slot in obj.material_slots]
    if not any(bindings):
        return None
    owned = mesh.get(OWNER_KEY)
    target = mesh.uv_layers.get(owned) if isinstance(owned, str) else None
    # Check before making shared data single-user.
    if target is None and len(mesh.uv_layers) >= 8:
        raise ValueError('All eight UV slots are occupied; existing maps preserved')
    render = next((u.name for u in mesh.uv_layers if u.active_render), None)
    if not render or render == owned:
        raise ValueError('A separate render UV map is required')
    values = array('f', [0.]) * (len(mesh.loops) * 2)
    for poly in mesh.polygons:
        item = bindings[poly.material_index] if poly.material_index < len(bindings) else None
        source = mesh.uv_layers.get(item[1] if item else render)
        if source is None:
            raise ValueError('Source UV map is missing')
        repeat = item[2] if item else (1., 1., 1.)
        for index in poly.loop_indices:
            src = source.data[index].uv
            for axis in range(2):
                value = src[axis] * repeat[axis]
                if not math.isfinite(value) or abs(value) > 3.4e38:
                    raise ValueError('Non-finite or overflowing placement coordinates')
                values[2 * index + axis] = value
    # A material can only expose one active image to Workbench. Reject conflicting
    # implicit UV choices for the same tree instead of changing it arbitrarily.
    active = {}
    for item in bindings:
        if item:
            node = item[0]
            active[node.id_data.as_pointer()] = (node.id_data, node)
    return values, render, active, target.name if target else None


def _commit(obj, plan):
    values, render, active, target_name = plan
    original = obj.data
    mesh = original
    copied = None
    created = None
    old_active = original.uv_layers.active_index
    old_owner = original.get(OWNER_KEY)
    old_flag = obj.get('openxsi_image_placement')
    old_values = None
    node_states = [(tree, tree.nodes.active) for tree, _ in active.values()]
    try:
        if original.users > 1:
            copied = original.copy()
            mesh = copied
            obj.data = mesh
        target = mesh.uv_layers.get(target_name) if target_name else None
        if target is None:
            target = mesh.uv_layers.new(name=UV_NAME)
            created = target.name
        else:
            old_values = [0.] * len(values)
            target.data.foreach_get('uv', old_values)
        current = [0.] * len(values)
        target.data.foreach_get('uv', current)
        if any(a != b for a, b in zip(current, values)):
            _write_uv(target, values)
        index = mesh.uv_layers.find(target.name)
        if mesh.uv_layers.active_index != index:
            mesh.uv_layers.active_index = index
        if not mesh.uv_layers[render].active_render:
            mesh.uv_layers[render].active_render = True
        for tree, node in active.values():
            if tree.nodes.active != node:
                tree.nodes.active = node
        if mesh.get(OWNER_KEY) != target.name:
            mesh[OWNER_KEY] = target.name
        if not obj.get('openxsi_image_placement'):
            obj['openxsi_image_placement'] = True
    except Exception:
        for tree, node in node_states:
            tree.nodes.active = node
        if copied is not None:
            obj.data = original
            if copied.users == 0:
                bpy.data.meshes.remove(copied)
        else:
            if created and mesh.uv_layers.get(created):
                mesh.uv_layers.remove(mesh.uv_layers[created])
            elif old_values is not None:
                # Use the RNA call directly so injected write failures cannot
                # prevent restoration.
                mesh.uv_layers[target_name].data.foreach_set('uv', old_values)
            mesh.uv_layers.active_index = old_active
            mesh.uv_layers[render].active_render = True
            if old_owner is None:
                if OWNER_KEY in mesh: del mesh[OWNER_KEY]
            else:
                mesh[OWNER_KEY] = old_owner
        if old_flag is None:
            if 'openxsi_image_placement' in obj: del obj['openxsi_image_placement']
        else:
            obj['openxsi_image_placement'] = old_flag
        raise


def prepare(scene):
    """Update independently; invalid objects cannot block other display targets.

    Atomicity is per object, not across the scene. Details are available in
    LAST_REPORT for inspection without flooding the dependency-graph log.
    """
    global LAST_REPORT
    report = {'updated': [], 'skipped': [], 'errors': {}}
    for obj in scene.objects:
        if (obj.type != 'MESH' or obj.mode != 'OBJECT' or obj.library
                or obj.override_library or obj.data.library or obj.data.override_library):
            continue
        try:
            plan = _plan(obj)
            if plan is None:
                report['skipped'].append(obj.name)
                continue
            _commit(obj, plan)
            report['updated'].append(obj.name)
        except (ValueError, RuntimeError, TypeError, ReferenceError) as exc:
            report['errors'][obj.name] = str(exc)
    LAST_REPORT = report
    return report


@persistent
def update(scene, *_):
    global BUSY
    if BUSY:
        return
    if not any(a.type == 'VIEW_3D' and a.spaces.active.shading.type == 'SOLID'
               and a.spaces.active.shading.color_type == 'TEXTURE'
               for w in bpy.context.window_manager.windows for a in w.screen.areas):
        return
    BUSY = True
    try:
        prepare(scene)
    finally:
        BUSY = False


def register():
    if update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(update)


def unregister():
    if update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(update)
