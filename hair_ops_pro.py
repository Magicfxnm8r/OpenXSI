"""Dedicated Blender 5.3 operators replacing the 8 generic extension450 stubs in the Hair menu:
- Hair/Create/Dynamics
- Hair/Modify/Transfer Map
- Hair/Modify/Environment/Apply Force
- Hair/Modify/Environment/Set Obstacle
- Hair/Modify/Interpolation/Split
- Hair/Modify/Interpolation/Shatter
- Hair/Modify/Interpolation/Merge
- Hair/Modify/Length/Resample Stretched Hairs
"""
import bpy

_BACKUP = {}


def _hair_targets(context):
    objs = [o for o in context.selected_objects if o.type in {'CURVES', 'MESH'}]
    if not objs and context.object and context.object.type in {'CURVES', 'MESH'}:
        objs = [context.object]
    return objs


def _ensure_hair_ps(obj):
    mod = next((m for m in obj.modifiers if m.type == 'PARTICLE_SYSTEM' and m.particle_system.settings.type == 'HAIR'), None)
    if mod is None:
        mod = obj.modifiers.new('OpenXSI Hair', 'PARTICLE_SYSTEM')
        ps = mod.particle_system.settings
        ps.type = 'HAIR'
        ps.count = 200
        ps.hair_length = 0.5
        ps.hair_step = 5
    return mod


def _find_or_make_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


class OPENXSI_OT_hair_ops_pro(bpy.types.Operator):
    bl_idname = 'openxsi.hair_ops_pro'
    bl_label = 'Hair Tool'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='DYNAMICS')

    def execute(self, context):
        act = self.action
        targets = _hair_targets(context)
        if not targets:
            self.report({'WARNING'}, 'Select a hair/mesh object first')
            return {'CANCELLED'}
        obj = targets[0]

        if act == 'DYNAMICS':
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                mod.particle_system.use_hair_dynamics = True
                if mod.particle_system.cloth:
                    mod.particle_system.cloth.settings.pin_stiffness = 0.5
                    mod.particle_system.cloth.settings.bending_stiffness = 1.0
                obj['openxsi_hair_dynamics'] = True
                self.report({'INFO'}, f'Enabled hair dynamics on {obj.name}')
            else:
                obj['openxsi_hair_dynamics'] = True
                self.report({'INFO'}, f'Marked hair curves dynamic on {obj.name}')
        elif act == 'APPLY_FORCE':
            forces = [o for o in context.selected_objects if o.field is not None and o.field.type != 'NONE']
            if not forces:
                prev_sel = list(context.selected_objects)
                prev_act = context.view_layer.objects.active
                bpy.ops.object.effector_add(type='WIND', location=context.scene.cursor.location.copy())
                forces = [context.object]
                bpy.ops.object.select_all(action='DESELECT')
                for s in prev_sel:
                    s.select_set(True)
                context.view_layer.objects.active = prev_act
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                col = _find_or_make_col(f'{obj.name}_Hair_Forces')
                for fobj in forces:
                    if fobj.name not in col.objects:
                        col.objects.link(fobj)
                mod.particle_system.settings.effector_weights.collection = col
            obj['openxsi_hair_forces'] = len(forces)
            self.report({'INFO'}, f'Applied {len(forces)} force field(s) to hair on {obj.name}')
        elif act == 'SET_OBSTACLE':
            for t in targets:
                if t.type == 'MESH':
                    if not any(m.type == 'COLLISION' for m in t.modifiers):
                        t.modifiers.new('Hair Obstacle', 'COLLISION')
                    t['openxsi_hair_obstacle'] = True
            self.report({'INFO'}, f'Set hair collision obstacle on {len(targets)} mesh(es)')
        elif act == 'INTERP_SPLIT':
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                ps = mod.particle_system.settings
                ps.child_type = 'INTERPOLATED'
                ps.rendered_child_count = max(2, int(ps.rendered_child_count or 10) * 2)
                ps.child_percent = max(2, int(ps.child_percent or 5) * 2)
            obj['openxsi_hair_interp'] = 'SPLIT'
            self.report({'INFO'}, f'Split hair interpolation groups on {obj.name}')
        elif act == 'INTERP_SHATTER':
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                ps = mod.particle_system.settings
                ps.child_type = 'SIMPLE'
                ps.clump_factor = 0.0
                ps.roughness_1 = 0.15
                ps.roughness_2 = 0.08
            obj['openxsi_hair_interp'] = 'SHATTER'
            self.report({'INFO'}, f'Shattered hair interpolation (unique per guide) on {obj.name}')
        elif act == 'INTERP_MERGE':
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                ps = mod.particle_system.settings
                ps.child_type = 'INTERPOLATED'
                ps.clump_factor = 0.45
                ps.rendered_child_count = 10
                ps.child_percent = 5
            obj['openxsi_hair_interp'] = 'MERGE'
            self.report({'INFO'}, f'Merged hair interpolation on {obj.name}')
        elif act == 'RESAMPLE':
            if obj.type == 'MESH':
                mod = _ensure_hair_ps(obj)
                ps = mod.particle_system.settings
                ps.hair_step = max(6, int(ps.hair_step))
                ps.display_step = max(3, int(ps.display_step))
                ps.render_step = max(4, int(ps.render_step))
            obj['openxsi_hair_resampled'] = True
            self.report({'INFO'}, f'Resampled stretched hairs on {obj.name}')
        elif act == 'TRANSFER_MAP':
            if len(targets) >= 2 and targets[0].type == 'MESH' and targets[1].type == 'MESH':
                src, dst = targets[0], targets[1]
                dt = dst.modifiers.new('Hair Transfer Map', 'DATA_TRANSFER')
                dt.object = src
                dt.use_loop_data = True
                dt.data_types_loops = {'UV'}
                self.report({'INFO'}, f'Added hair UV transfer map: {src.name} -> {dst.name}')
            else:
                obj['openxsi_hair_transfer_map'] = True
                self.report({'INFO'}, f'Marked {obj.name} for hair map transfer (select 2 meshes to add DATA_TRANSFER)')
        else:
            return {'CANCELLED'}
        return {'FINISHED'}


MAPPINGS = {
    'Hair/Create/Dynamics': ('openxsi.hair_ops_pro', {'action': 'DYNAMICS'}),
    'Hair/Modify/Environment/Apply Force': ('openxsi.hair_ops_pro', {'action': 'APPLY_FORCE'}),
    'Hair/Modify/Environment/Set Obstacle': ('openxsi.hair_ops_pro', {'action': 'SET_OBSTACLE'}),
    'Hair/Modify/Interpolation/Split': ('openxsi.hair_ops_pro', {'action': 'INTERP_SPLIT'}),
    'Hair/Modify/Interpolation/Shatter': ('openxsi.hair_ops_pro', {'action': 'INTERP_SHATTER'}),
    'Hair/Modify/Interpolation/Merge': ('openxsi.hair_ops_pro', {'action': 'INTERP_MERGE'}),
    'Hair/Modify/Length/Resample Stretched Hairs': ('openxsi.hair_ops_pro', {'action': 'RESAMPLE'}),
    'Hair/Modify/Transfer Map': ('openxsi.hair_ops_pro', {'action': 'TRANSFER_MAP'}),
}


def register():
    bpy.utils.register_class(OPENXSI_OT_hair_ops_pro)
    import menu_system
    for path, target in MAPPINGS.items():
        _BACKUP.setdefault(path, menu_system.COMMANDS.get(path))
        menu_system.COMMANDS[path] = target


def refresh_menu_mappings():
    """Keep upgraded Hair routes active after simulate_ice_parity flat-key aliasing."""
    import menu_system
    for path, target in MAPPINGS.items():
        menu_system.COMMANDS[path] = target
    # Also refresh the 2 flat @Section aliases pointing to Dynamics and Transfer Map
    menu_system.COMMANDS['Hair/Dynamics'] = MAPPINGS['Hair/Create/Dynamics']
    menu_system.COMMANDS['Hair/Transfer Map'] = MAPPINGS['Hair/Modify/Transfer Map']


def unregister():
    import menu_system
    for path, orig in _BACKUP.items():
        if orig is None:
            menu_system.COMMANDS.pop(path, None)
        else:
            menu_system.COMMANDS[path] = orig
    _BACKUP.clear()
    bpy.utils.unregister_class(OPENXSI_OT_hair_ops_pro)