"""Closes the 6 Simulate menu gaps and wires the 60 exact ICE/Particles path-alias mismatches
to their existing particle_workflows / particle_force_window handlers in menu_system.COMMANDS.
"""
import bpy

_BACKUP = {}


def _find_or_make_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


class OPENXSI_OT_rb_anim_initial_state(bpy.types.Operator):
    bl_idname = 'openxsi.rb_anim_initial_state'
    bl_label = 'Use Animation as Initial State'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        meshes = [o for o in context.selected_objects if o.type == 'MESH']
        if not meshes and context.object and context.object.type == 'MESH':
            meshes = [context.object]
        if not meshes:
            self.report({'WARNING'}, 'Select a mesh object with a rigid body')
            return {'CANCELLED'}
        sc = context.scene
        frame = int(sc.frame_current)
        if not sc.rigidbody_world:
            bpy.ops.rigidbody.world_add()
        updated = 0
        for obj in meshes:
            if not obj.rigid_body:
                with context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
                    bpy.ops.rigidbody.object_add()
            rb = obj.rigid_body
            rb.type = 'ACTIVE'
            # Kinematic up to current frame (handoff from animation -> simulation at frame + 1)
            rb.kinematic = True
            rb.keyframe_insert(data_path='kinematic', frame=sc.frame_start)
            rb.keyframe_insert(data_path='kinematic', frame=frame)
            rb.kinematic = False
            rb.keyframe_insert(data_path='kinematic', frame=frame + 1)
            updated += 1
        self.report({'INFO'}, f'Animation handoff set at frame {frame} for {updated} rigid body object(s)')
        return {'FINISHED'}


class OPENXSI_OT_sim_apply_force(bpy.types.Operator):
    bl_idname = 'openxsi.sim_apply_force'
    bl_label = 'Apply Force'
    bl_options = {'REGISTER', 'UNDO'}

    sim_type: bpy.props.EnumProperty(
        items=[('SOFT_BODY', 'Soft Body', ''), ('CLOTH', 'Cloth', '')],
        default='CLOTH',
    )

    def execute(self, context):
        sel = list(context.selected_objects)
        sim_objs = [o for o in sel if o.type == 'MESH' and any(m.type == self.sim_type for m in o.modifiers)]
        if not sim_objs and context.object and context.object.type == 'MESH':
            mod = next((m for m in context.object.modifiers if m.type == self.sim_type), None)
            if mod:
                sim_objs = [context.object]
        if not sim_objs:
            self.report({'WARNING'}, f'Select a mesh with a {self.sim_type.replace("_", " ").title()} modifier')
            return {'CANCELLED'}
        forces = [o for o in sel if o.field is not None and o.field.type != 'NONE']
        if not forces:
            bpy.ops.object.effector_add(type='FORCE', location=context.scene.cursor.location)
            forces = [context.object]
        linked = 0
        for obj in sim_objs:
            mod = next(m for m in obj.modifiers if m.type == self.sim_type)
            ew = getattr(mod.settings, 'effector_weights', None)
            if ew is None:
                continue
            col = _find_or_make_collection(f'{obj.name}_{self.sim_type}_Forces')
            for fobj in forces:
                if fobj.name not in col.objects:
                    col.objects.link(fobj)
            ew.collection = col
            linked += 1
        self.report({'INFO'}, f'Linked {len(forces)} force field(s) to {linked} {self.sim_type.replace("_", " ").lower()} object(s)')
        return {'FINISHED'}


class OPENXSI_OT_sim_disconnect(bpy.types.Operator):
    bl_idname = 'openxsi.sim_disconnect'
    bl_label = 'Disconnect Obstacle/Force/Emitter'
    bl_options = {'REGISTER', 'UNDO'}

    sim_type: bpy.props.EnumProperty(
        items=[('SOFT_BODY', 'Soft Body', ''), ('CLOTH', 'Cloth', '')],
        default='CLOTH',
    )

    def execute(self, context):
        sel = [o for o in context.selected_objects if o.type == 'MESH']
        if not sel and context.object and context.object.type == 'MESH':
            sel = [context.object]
        if not sel:
            self.report({'WARNING'}, 'Select a simulated mesh object')
            return {'CANCELLED'}
        cleared = 0
        for obj in sel:
            for mod in obj.modifiers:
                if mod.type == self.sim_type:
                    ew = getattr(mod.settings, 'effector_weights', None)
                    if ew is not None and ew.collection is not None:
                        ew.collection = None
                        cleared += 1
                    cs = getattr(mod, 'collision_settings', None)
                    if cs is not None and getattr(cs, 'collection', None) is not None:
                        cs.collection = None
                        cleared += 1
                elif mod.type == 'COLLISION':
                    obj.modifiers.remove(mod)
                    cleared += 1
        self.report({'INFO'}, f'Disconnected {cleared} simulation link(s)')
        return {'FINISHED'}


class OPENXSI_OT_sim_shader(bpy.types.Operator):
    bl_idname = 'openxsi.sim_shader'
    bl_label = 'Simulation Shader'

    def execute(self, context):
        if 'OPENXSI_OT_render_tree' in dir(bpy.types):
            return bpy.ops.openxsi.render_tree('INVOKE_DEFAULT')
        if context.screen:
            src = max(context.screen.areas, key=lambda a: a.width * a.height, default=None)
            if src:
                with context.temp_override(area=src):
                    bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
                new_area = context.window_manager.windows[-1].screen.areas[0]
                new_area.type = 'NODE_EDITOR'
                new_area.ui_type = 'ShaderNodeTree'
        return {'FINISHED'}


CLASSES = (
    OPENXSI_OT_rb_anim_initial_state,
    OPENXSI_OT_sim_apply_force,
    OPENXSI_OT_sim_disconnect,
    OPENXSI_OT_sim_shader,
)


def _install_menu_mappings():
    import menu_system
    CAT = menu_system.CATALOG
    CMDS = menu_system.COMMANDS

    def _set(path, target):
        _BACKUP.setdefault(path, CMDS.get(path))
        CMDS[path] = target

    # 1. Close all 6 Simulate menu gaps
    _set('Simulate/Shader', ('openxsi.sim_shader', {}))
    _set('Simulate/Modify/Rigid Body/Use Animation as Initial State', ('openxsi.rb_anim_initial_state', {}))
    _set('Simulate/Modify/Soft Body/Apply Force', ('openxsi.sim_apply_force', {'sim_type': 'SOFT_BODY'}))
    _set('Simulate/Modify/Soft Body/Disconnect Obstacle/Force/Emitter', ('openxsi.sim_disconnect', {'sim_type': 'SOFT_BODY'}))
    _set('Simulate/Modify/Cloth/Apply Force', ('openxsi.sim_apply_force', {'sim_type': 'CLOTH'}))
    _set('Simulate/Modify/Cloth/Disconnect Obstacle/Force/Emitter', ('openxsi.sim_disconnect', {'sim_type': 'CLOTH'}))

    # 2. Wire the 60 exact ICE/Particles path-alias mismatches (skip CrowdFX)
    by_leaf = {}
    for k in list(CMDS.keys()):
        if k.startswith('ICE/Particles/'):
            by_leaf.setdefault(k.rsplit('/', 1)[-1], []).append(k)

    for k, v in CAT.items():
        if not k.startswith('ICE/Particles'):
            continue
        idx_eq = v.index('@Blender equivalents') if '@Blender equivalents' in v else None
        for i, it in enumerate(v):
            if not isinstance(it, str) or it == '-' or it.startswith('@') or it.endswith('>'):
                continue
            if idx_eq is not None and i > idx_eq:
                continue
            full = f'{k}/{it}'
            if it not in by_leaf:
                continue
            cands = by_leaf[it]
            # Prefer /Particles/ over /Strands/ when both exist (Gravity, Drag, Wind)
            chosen = next((c for c in cands if '/Particles/' in c), cands[0])
            if chosen == full:
                continue
            _set(full, CMDS[chosen])


    # 3. Alias the 11 Hair @Section leaf keys (e.g. Hair/Dynamics -> Hair/Create/Dynamics)
    #    so flat catalog paths and @Section-prefixed menu paths both resolve identically.
    hair_aliases = {
        'Hair/Dynamics': 'Hair/Create/Dynamics',
        'Hair/Shader': 'Hair/Modify/Shader',
        'Hair/Scale': 'Hair/Modify/Scale',
        'Hair/Brush': 'Hair/Modify/Brush',
        'Hair/Clump': 'Hair/Modify/Clump',
        'Hair/Cut': 'Hair/Modify/Cut',
        'Hair/Transfer Map': 'Hair/Modify/Transfer Map',
        'Hair/Copy Style': 'Hair/Modify/Copy Style',
        'Hair/Style': 'Hair/Display/Style',
        'Hair/Stretchy': 'Hair/Display/Stretchy',
        'Hair/Fix': 'Hair/Display/Fix',
    }
    for flat_k, target_k in hair_aliases.items():
        if target_k in CMDS:
            _set(flat_k, CMDS[target_k])


def refresh_menu_mappings():
    """Re-apply after late bootstrap registrations (e.g. particle_force_window, basic_emission)."""
    _install_menu_mappings()


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    _install_menu_mappings()


def unregister():
    import menu_system
    for path, orig in _BACKUP.items():
        if orig is None:
            menu_system.COMMANDS.pop(path, None)
        else:
            menu_system.COMMANDS[path] = orig
    _BACKUP.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)