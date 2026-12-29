"""Implements the 19 non-CrowdFX ICE/Particles/Force (5), ICE/Particles/Collision (8),
and ICE/Deform (6) commands wired to real Blender 5.3 physics, modifiers, and sculpt tools.
"""
import bpy

_BACKUP = {}


def _active_mesh(context):
    obj = context.object
    if obj and obj.type == 'MESH':
        return obj
    return next((o for o in context.selected_objects if o.type == 'MESH'), None)


def _ensure_collision(obj):
    mod = next((m for m in obj.modifiers if m.type == 'COLLISION'), None)
    if mod is None:
        mod = obj.modifiers.new('ICE Collision', 'COLLISION')
    return mod


def _ensure_passive_rb(context, obj, shape='MESH'):
    if not context.scene.rigidbody_world:
        bpy.ops.rigidbody.world_add()
    if not obj.rigid_body:
        with context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
            bpy.ops.rigidbody.object_add()
    obj.rigid_body.type = 'PASSIVE'
    if shape in {'SPHERE', 'CAPSULE', 'BOX', 'MESH', 'CONVEX_HULL', 'CYLINDER', 'CONE'}:
        obj.rigid_body.collision_shape = shape


def _make_collider(context, kind):
    loc = context.scene.cursor.location.copy()
    if kind == 'SPHERE':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=1.0, location=loc)
        obj = context.object; obj.name = 'ICE_Collide_Sphere'; rb_shape = 'SPHERE'
    elif kind == 'CAPSULE':
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.5, depth=2.0, location=loc)
        obj = context.object; obj.name = 'ICE_Collide_Capsule'; rb_shape = 'CAPSULE'
    elif kind == 'PLANE':
        bpy.ops.mesh.primitive_plane_add(size=4.0, location=loc)
        obj = context.object; obj.name = 'ICE_Collide_Plane'; rb_shape = 'MESH'
    else:
        obj = _active_mesh(context)
        if obj is None:
            bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc)
            obj = context.object; obj.name = 'ICE_Collide_Mesh'
        rb_shape = 'MESH'
    obj.display_type = 'WIRE'
    _ensure_collision(obj)
    _ensure_passive_rb(context, obj, shape=rb_shape)
    obj['openxsi_ice_collider'] = kind
    return obj


class OPENXSI_OT_ice_force_cmd(bpy.types.Operator):
    bl_idname = 'openxsi.ice_force_cmd'
    bl_label = 'ICE Particle Force'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='DAMP_AIR')

    def execute(self, context):
        act = self.action
        loc = context.scene.cursor.location.copy()
        if act in {'INSPECT_GRAVITY', 'INSPECT_AIR'}:
            force_name = 'Gravity' if act == 'INSPECT_GRAVITY' else 'Drag'
            if 'OPENXSI_OT_particle_force_window' in dir(bpy.types):
                return bpy.ops.openxsi.particle_force_window('INVOKE_DEFAULT', force=force_name)
            kind = 'WIND' if force_name == 'Gravity' else 'DRAG'
            bpy.ops.object.effector_add(type=kind, location=loc)
            return {'FINISHED'}
        if act == 'DAMP_AIR':
            bpy.ops.object.effector_add(type='DRAG', location=loc)
            obj = context.object; obj.name = 'ICE_Damp_Air'
            obj.field.linear_drag = 0.5
            obj.field.quadratic_drag = 0.25
            obj['openxsi_ice_force'] = 'Damp Air'
        elif act == 'NAIL_NULL':
            bpy.ops.object.empty_add(type='PLAIN_AXES', location=loc)
            obj = context.object; obj.name = 'ICE_Nail_Null'
            obj.field_add if hasattr(obj, 'field_add') else bpy.ops.object.forcefield_toggle()
            if obj.field:
                obj.field.type = 'FORCE'
                obj.field.strength = -2.0
            obj['openxsi_ice_force'] = 'Nail Null'
        elif act == 'VOLUME':
            bpy.ops.object.effector_add(type='FORCE', location=loc)
            obj = context.object; obj.name = 'ICE_Volume_Force'
            obj.field.falloff_type = 'TUBE'
            obj.field.use_max_distance = True
            obj.field.distance_max = 2.0
            obj.field.strength = 3.0
            obj['openxsi_ice_force'] = 'Volume'
        else:
            self.report({'WARNING'}, f'Unknown ICE force action: {act}')
            return {'CANCELLED'}
        self.report({'INFO'}, f'Created ICE force: {obj.name}')
        return {'FINISHED'}


class OPENXSI_OT_ice_collision_cmd(bpy.types.Operator):
    bl_idname = 'openxsi.ice_collision_cmd'
    bl_label = 'ICE Particle Collision'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='ADD_PASSIVE')
    damping: bpy.props.FloatProperty(name='Damping', default=0.25, min=0.0, max=1.0)
    friction: bpy.props.FloatProperty(name='Friction', default=5.0, min=0.0, max=80.0)
    thickness: bpy.props.FloatProperty(name='Thickness Outer', default=0.02, min=0.001, max=1.0)
    permeability: bpy.props.FloatProperty(name='Permeability', default=0.0, min=0.0, max=1.0)
    stickiness: bpy.props.FloatProperty(name='Stickiness', default=0.0, min=0.0, max=10.0)

    def invoke(self, context, _event):
        if self.action == 'SET_DATA':
            obj = _active_mesh(context)
            if obj and obj.collision:
                col = obj.collision
                self.damping = float(col.damping)
                self.friction = float(col.cloth_friction)
                self.thickness = float(col.thickness_outer)
                self.permeability = float(col.permeability)
                self.stickiness = float(col.stickiness)
            return __import__('generic_ppg').open_operator_ppg(context, self, width=380)
        return self.execute(context)

    def execute(self, context):
        act = self.action
        if act in {'SPHERE', 'CAPSULE', 'PLANE', 'MESH'}:
            obj = _make_collider(context, act)
            self.report({'INFO'}, f'Added collider: {obj.name}')
            return {'FINISHED'}
        meshes = [o for o in context.selected_objects if o.type == 'MESH']
        if not meshes:
            am = _active_mesh(context)
            if am:
                meshes = [am]
        if not meshes:
            self.report({'WARNING'}, 'Select at least one mesh object')
            return {'CANCELLED'}

        if act == 'ADD_PASSIVE':
            for obj in meshes:
                _ensure_collision(obj)
                _ensure_passive_rb(context, obj, shape='MESH')
            self.report({'INFO'}, f'Added passive collision body to {len(meshes)} mesh(es)')
        elif act == 'REMOVE_PASSIVE':
            for obj in meshes:
                if obj.rigid_body and obj.rigid_body.type == 'PASSIVE':
                    with context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
                        bpy.ops.rigidbody.object_remove()
                for mod in list(obj.modifiers):
                    if mod.type == 'COLLISION':
                        obj.modifiers.remove(mod)
            self.report({'INFO'}, f'Removed passive collision body from {len(meshes)} mesh(es)')
        elif act == 'SET_DATA':
            for obj in meshes:
                _ensure_collision(obj)
                col = obj.collision
                col.damping = self.damping
                col.cloth_friction = self.friction
                col.thickness_outer = self.thickness
                col.permeability = self.permeability
                col.stickiness = self.stickiness
            self.report({'INFO'}, f'Updated collision data on {len(meshes)} mesh(es)')
        elif act == 'SELF':
            count = 0
            for obj in meshes:
                for mod in obj.modifiers:
                    if mod.type == 'CLOTH':
                        mod.collision_settings.use_self_collision = True
                        count += 1
                    elif mod.type == 'SOFT_BODY':
                        mod.settings.use_self_collision = True
                        count += 1
                if not any(m.type in {'CLOTH', 'SOFT_BODY'} for m in obj.modifiers):
                    cloth = obj.modifiers.new('ICE Self Collision', 'CLOTH')
                    cloth.collision_settings.use_self_collision = True
                    count += 1
            self.report({'INFO'}, f'Enabled self-collision on {count} modifier(s)')
        else:
            self.report({'WARNING'}, f'Unknown ICE collision action: {act}')
            return {'CANCELLED'}
        return {'FINISHED'}


class OPENXSI_OT_ice_deform_cmd(bpy.types.Operator):
    bl_idname = 'openxsi.ice_deform_cmd'
    bl_label = 'ICE Deform'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='SCULPT')

    def execute(self, context):
        act = self.action
        obj = _active_mesh(context)
        if obj is None:
            self.report({'WARNING'}, 'Select a mesh object first')
            return {'CANCELLED'}
        bpy.context.view_layer.objects.active = obj

        if act == 'SCULPT':
            if not bpy.app.background:
                bpy.ops.object.mode_set(mode='SCULPT')
            obj['openxsi_ice_deform'] = 'Sculpt'
            self.report({'INFO'}, f'Sculpt mode ready on {obj.name}')
        elif act == 'FLUID_SHAPER':
            sm = obj.modifiers.new('ICE Lagoa Shaper Smooth', 'SMOOTH')
            sm.factor = 0.6; sm.iterations = 4
            disp = obj.modifiers.new('ICE Lagoa Shaper Displace', 'DISPLACE')
            tex = bpy.data.textures.get('ICE_Lagoa_Clouds') or bpy.data.textures.new('ICE_Lagoa_Clouds', type='CLOUDS')
            disp.texture = tex; disp.strength = 0.15
            obj['openxsi_ice_deform'] = 'Lagoa Fluid Shaper'
            self.report({'INFO'}, f'Added Lagoa Fluid Shaper stack to {obj.name}')
        elif act == 'SUBFRAME':
            cs = obj.modifiers.new('ICE Subframe Deform', 'CORRECTIVE_SMOOTH')
            cs.iterations = 5
            obj['openxsi_subframe_deform'] = True
            self.report({'INFO'}, f'Enabled subframe corrective deformation on {obj.name}')
        elif act == 'LAGOA_CLOTH':
            mod = next((m for m in obj.modifiers if m.type == 'CLOTH'), None) or obj.modifiers.new('ICE Lagoa Cloth', 'CLOTH')
            mod.settings.mass = 0.3
            mod.settings.tension_stiffness = 12.0
            mod.settings.bending_stiffness = 0.5
            mod.collision_settings.use_collision = True
            mod.collision_settings.use_self_collision = True
            obj['openxsi_ice_deform'] = 'Lagoa Cloth Mesh'
            self.report({'INFO'}, f'Configured Lagoa Cloth on {obj.name}')
        elif act == 'SYFLEX_CLOTH':
            mod = next((m for m in obj.modifiers if m.type == 'CLOTH'), None) or obj.modifiers.new('ICE Syflex Cloth', 'CLOTH')
            mod.settings.mass = 0.18
            mod.settings.tension_stiffness = 28.0
            mod.settings.compression_stiffness = 28.0
            mod.settings.shear_stiffness = 14.0
            mod.settings.bending_stiffness = 2.5
            mod.collision_settings.use_collision = True
            obj['openxsi_ice_deform'] = 'Syflex Cloth'
            self.report({'INFO'}, f'Configured Syflex Cloth on {obj.name}')
        elif act == 'FOOTPRINTS':
            dp = next((m for m in obj.modifiers if m.type == 'DYNAMIC_PAINT'), None) or obj.modifiers.new('ICE Footprints Canvas', 'DYNAMIC_PAINT')
            dp.ui_type = 'CANVAS'
            with context.temp_override(active_object=obj, object=obj, selected_objects=[obj]):
                if dp.canvas_settings is None:
                    bpy.ops.dpaint.type_toggle(type='CANVAS')
                if dp.canvas_settings and not dp.canvas_settings.canvas_surfaces:
                    bpy.ops.dpaint.surface_slot_add()
                if dp.canvas_settings and dp.canvas_settings.canvas_surfaces:
                    dp.canvas_settings.canvas_surfaces[0].surface_type = 'DISPLACE'
            # Optional second selected mesh becomes the Footprint Brush
            for other in context.selected_objects:
                if other != obj and other.type == 'MESH':
                    bdp = next((m for m in other.modifiers if m.type == 'DYNAMIC_PAINT'), None) or other.modifiers.new('ICE Footprint Brush', 'DYNAMIC_PAINT')
                    bdp.ui_type = 'BRUSH'
                    with context.temp_override(active_object=other, object=other, selected_objects=[other]):
                        if bdp.brush_settings is None:
                            bpy.ops.dpaint.type_toggle(type='BRUSH')
            obj['openxsi_ice_deform'] = 'Footprints'
            self.report({'INFO'}, f'Configured Footprints displacement canvas on {obj.name}')
        else:
            self.report({'WARNING'}, f'Unknown ICE deform action: {act}')
            return {'CANCELLED'}
        return {'FINISHED'}


MAPPINGS = {
    # ICE/Particles/Force (5)
    'ICE/Particles/Force/Inspect Gravity...': ('openxsi.ice_force_cmd', {'action': 'INSPECT_GRAVITY'}),
    'ICE/Particles/Force/Inspect Air Density...': ('openxsi.ice_force_cmd', {'action': 'INSPECT_AIR'}),
    'ICE/Particles/Force/Damp Air': ('openxsi.ice_force_cmd', {'action': 'DAMP_AIR'}),
    'ICE/Particles/Force/Nail Null': ('openxsi.ice_force_cmd', {'action': 'NAIL_NULL'}),
    'ICE/Particles/Force/Volume': ('openxsi.ice_force_cmd', {'action': 'VOLUME'}),
    # ICE/Particles/Collision (8)
    'ICE/Particles/Collision/Add Passive Body': ('openxsi.ice_collision_cmd', {'action': 'ADD_PASSIVE'}),
    'ICE/Particles/Collision/Remove Passive Body': ('openxsi.ice_collision_cmd', {'action': 'REMOVE_PASSIVE'}),
    'ICE/Particles/Collision/Set Collision Data': ('openxsi.ice_collision_cmd', {'action': 'SET_DATA'}),
    'ICE/Particles/Collision/Add Collide Capsule': ('openxsi.ice_collision_cmd', {'action': 'CAPSULE'}),
    'ICE/Particles/Collision/Add Collide Mesh': ('openxsi.ice_collision_cmd', {'action': 'MESH'}),
    'ICE/Particles/Collision/Add Collide Plane': ('openxsi.ice_collision_cmd', {'action': 'PLANE'}),
    'ICE/Particles/Collision/Add Collide Self': ('openxsi.ice_collision_cmd', {'action': 'SELF'}),
    'ICE/Particles/Collision/Add Collide Sphere': ('openxsi.ice_collision_cmd', {'action': 'SPHERE'}),
    # ICE/Deform (6)
    'ICE/Deform/Create/Sculpt': ('openxsi.ice_deform_cmd', {'action': 'SCULPT'}),
    'ICE/Deform/Create/Lagoa Fluid Shaper': ('openxsi.ice_deform_cmd', {'action': 'FLUID_SHAPER'}),
    'ICE/Deform/Create/Subframe Deformation': ('openxsi.ice_deform_cmd', {'action': 'SUBFRAME'}),
    'ICE/Deform/Simulate/Lagoa Cloth Mesh': ('openxsi.ice_deform_cmd', {'action': 'LAGOA_CLOTH'}),
    'ICE/Deform/Simulate/Syflex Cloth': ('openxsi.ice_deform_cmd', {'action': 'SYFLEX_CLOTH'}),
    'ICE/Deform/Simulate/Footprints': ('openxsi.ice_deform_cmd', {'action': 'FOOTPRINTS'}),
}

CLASSES = (
    OPENXSI_OT_ice_force_cmd,
    OPENXSI_OT_ice_collision_cmd,
    OPENXSI_OT_ice_deform_cmd,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    import menu_system
    for path, target in MAPPINGS.items():
        _BACKUP.setdefault(path, menu_system.COMMANDS.get(path))
        menu_system.COMMANDS[path] = target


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