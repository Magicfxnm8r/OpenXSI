"""Documented node/branch delete semantics; bounded local object support.

Native reference: Softimage 2015 installed DeleteObj and hierarchy user guide.
Unsupported parent animation/constraints are rejected before any mutation.
"""
import bpy

BRANCHES = {}


def _selection(context):
    return __import__('viewport_behavior').selected(context)


def _signature(objects):
    return frozenset(o.as_pointer() for o in objects)


def note_selection(context, obj, branch=False, extend=False):
    chosen = _selection(context)
    prior = BRANCHES.get(context.scene.as_pointer(), ([], None))[0] if extend else []
    roots = []
    for old in prior:
        try:
            if old.name in context.scene.objects and old in chosen:
                roots.append(old)
        except ReferenceError:
            pass
    if branch and obj in chosen and obj not in roots:
        roots.append(obj)
    if not branch and obj in roots:
        roots.remove(obj)
    BRANCHES[context.scene.as_pointer()] = (roots, _signature(chosen))


def branch_roots(context, selected):
    roots, signature = BRANCHES.get(context.scene.as_pointer(), ([], None))
    if signature != _signature(selected):
        return []
    try:
        return [o for o in roots if o in selected and o.name in context.scene.objects]
    except ReferenceError:
        return []


def plan(context):
    selected = _selection(context)
    if not selected:
        raise ValueError('Select an object to delete')
    branch = set()
    for root in branch_roots(context, selected):
        branch.update([root] + list(root.children_recursive))
    targets = set(selected) | branch
    # A selected node with children becomes a null, even when some children are
    # also node-selected. Explicit branch selection is a different operation.
    placeholders = {o for o in targets if o not in branch and o.children}
    for obj in targets:
        if (obj.library or obj.override_library or not obj.is_editable
                or len(obj.users_scene) != 1 or obj.name not in context.scene.objects):
            raise ValueError('Delete requires local objects belonging to one scene')
        if obj in placeholders and obj.type != 'EMPTY':
            if obj.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT'}:
                raise ValueError('This parent type cannot yet be replaced by a native-style null')
            if obj.animation_data or obj.constraints or obj.parent_type != 'OBJECT':
                raise ValueError('Animated, constrained or bone-parented parent replacement is not yet supported')
            if any(k.startswith('openxsi_') for k in obj.keys()):
                raise ValueError('Generated parent deletion needs construction-history handling; object preserved')
    return selected, targets, placeholders


def _placeholder(obj):
    replacement = bpy.data.objects.new(obj.name + ' deletion placeholder', None)
    try:
        replacement.parent = obj.parent
        replacement.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
        replacement.rotation_mode = obj.rotation_mode
        replacement.matrix_basis = obj.matrix_basis.copy()
        replacement.empty_display_type = 'PLAIN_AXES'
        replacement.empty_display_size = 1.
        for key in obj.keys():
            replacement[key] = obj[key]
        for attr in ('hide_viewport', 'hide_render', 'hide_select', 'show_in_front',
                     'show_name', 'color', 'pass_index'):
            setattr(replacement, attr, getattr(obj, attr))
        return replacement
    except Exception:
        bpy.data.objects.remove(replacement)
        raise


def delete_objects(context):
    selected, targets, placeholders = plan(context)
    replacements = {}
    try:
        # Allocate every substitute first, so unsupported property copies cannot
        # leave a partly deleted selection.
        for obj in placeholders:
            if obj.type != 'EMPTY':
                replacements[obj] = _placeholder(obj)
    except Exception:
        for replacement in replacements.values():
            bpy.data.objects.remove(replacement)
        raise
    # Remap object references (including children and constraint targets) before
    # removing source objects. Geometry datablocks are retained for Blender Undo.
    removed = targets - placeholders
    for obj, replacement in replacements.items():
        name = obj.name
        hidden = obj.hide_get()
        obj.user_remap(replacement)
        bpy.data.objects.remove(obj, do_unlink=True)
        replacement.name = name
        replacement.hide_set(hidden)
    for obj in removed:
        bpy.data.objects.remove(obj, do_unlink=True)
    context.view_layer.update()
    for obj in context.view_layer.objects:
        if obj is not None:
            obj.select_set(False)
    context.view_layer.objects.active = None
    __import__('viewport_behavior').remember(context, [])
    BRANCHES.pop(context.scene.as_pointer(), None)
    context.view_layer.update()
    return len(removed), len(replacements)


def execute(operator, context):
    if context.mode == 'EDIT_MESH':
        # Keep Blender's domain chooser; exact native component-delete behavior
        # remains a separate gap rather than guessing a topology policy.
        return bpy.ops.mesh.delete('INVOKE_REGION_WIN')
    if context.mode in {'EDIT_CURVE', 'EDIT_SURFACE'}:
        return bpy.ops.curve.delete('INVOKE_REGION_WIN')
    try:
        delete_objects(context)
    except (ValueError, RuntimeError, TypeError) as exc:
        operator.report({'WARNING'}, str(exc))
        return {'CANCELLED'}
    return {'FINISHED'}
