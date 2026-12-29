"""Implements the 35 remaining non-CrowdFX ICE/Particles & Lagoa commands:
- ICE/Particles/Create (10)
- ICE/Particles/On Emission (3)
- ICE/Particles/After Emission + Lagoa Cached Sim Post Effect (9)
- ICE/Particles/Model Library (13)
Brings ICE coverage from 65.2% (118/181) to 84.5% (153/181) — leaving only CrowdFX (28).
"""
import json
import bpy
from mathutils import Vector

_BACKUP = {}


def _ensure_mesh(context, name, kind='CUBE', size=1.0, loc=None):
    pos = loc if loc is not None else context.scene.cursor.location.copy()
    if kind == 'SPHERE':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=size * 0.5, location=pos)
    elif kind == 'PLANE':
        bpy.ops.mesh.primitive_plane_add(size=size, location=pos)
    elif kind == 'GRID':
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=size, location=pos)
    elif kind == 'CYLINDER':
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=size * 0.25, depth=size, location=pos)
    else:
        bpy.ops.mesh.primitive_cube_add(size=size, location=pos)
    obj = context.object
    obj.name = name
    return obj


def _active_or_new_mesh(context, name, kind='CUBE', size=1.0):
    if context.object and context.object.type == 'MESH':
        return context.object
    return _ensure_mesh(context, name, kind=kind, size=size)


def _ensure_mod(obj, name, mod_type):
    return next((m for m in obj.modifiers if m.type == mod_type), None) or obj.modifiers.new(name, mod_type)


def _add_particles(obj, name, count=500, emit_from='FACE', lifetime=60, normal_factor=1.0, gravity=1.0, size=0.05):
    mod = obj.modifiers.new(name, 'PARTICLE_SYSTEM')
    ps = mod.particle_system.settings
    ps.name = name + '_Settings'
    ps.count = int(count)
    ps.emit_from = emit_from
    ps.frame_start = 1
    ps.frame_end = 50
    ps.lifetime = int(lifetime)
    ps.normal_factor = float(normal_factor)
    ps.particle_size = float(size)
    ps.effector_weights.gravity = float(gravity)
    return mod, ps


def _make_simple_mat(name, color, roughness=0.35, emission=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (*color[:3], 1.0)
        bsdf.inputs['Roughness'].default_value = roughness
        if emission > 0.0 and 'Emission Strength' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (*color[:3], 1.0)
            bsdf.inputs['Emission Strength'].default_value = emission
    return mat


def _add_points_to_mesh_gn(obj, mod_name='ICE_Surface_From_Points', radius=0.14):
    mod = obj.modifiers.new(mod_name, 'NODES')
    ng = bpy.data.node_groups.new(mod_name + '_Tree', 'GeometryNodeTree')
    mod.node_group = ng
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    ni = ng.nodes.new('NodeGroupInput'); ni.location = (-420, 0)
    no = ng.nodes.new('NodeGroupOutput'); no.location = (420, 0)
    m2p = ng.nodes.new('GeometryNodeMeshToPoints'); m2p.location = (-200, 0)
    p2v = ng.nodes.new('GeometryNodePointsToVolume'); p2v.location = (20, 0)
    if 'Radius' in p2v.inputs:
        p2v.inputs['Radius'].default_value = radius
    v2m = ng.nodes.new('GeometryNodeVolumeToMesh'); v2m.location = (220, 0)
    ng.links.new(ni.outputs['Geometry'], m2p.inputs['Mesh'])
    ng.links.new(m2p.outputs['Points'], p2v.inputs['Points'])
    ng.links.new(p2v.outputs['Volume'], v2m.inputs['Volume'])
    ng.links.new(v2m.outputs['Mesh'], no.inputs['Geometry'])
    return mod


def _add_color_attribute(obj, attr_name, mode='XYZ'):
    mesh = obj.data
    if not hasattr(mesh, 'color_attributes'):
        return None
    attr = mesh.color_attributes.get(attr_name) or mesh.color_attributes.new(name=attr_name, type='BYTE_COLOR', domain='CORNER')
    verts = mesh.vertices
    if not verts:
        return attr
    xs = [v.co.x for v in verts]; ys = [v.co.y for v in verts]; zs = [v.co.z for v in verts]
    rx = max(1e-5, max(xs) - min(xs)); ry = max(1e-5, max(ys) - min(ys)); rz = max(1e-5, max(zs) - min(zs))
    mx, my, mz = min(xs), min(ys), min(zs)
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            co = verts[mesh.loops[li].vertex_index].co
            nx = (co.x - mx) / rx; ny = (co.y - my) / ry; nz = (co.z - mz) / rz
            if mode == 'XYZ':
                attr.data[li].color = (nx, ny, nz, 1.0)
            elif mode == 'AXIS':
                attr.data[li].color = (nz, nz * 0.6, 1.0 - nz, 1.0)
            elif mode == 'DENSITY':
                d = max(0.0, min(1.0, 1.0 - abs(nz - 0.5) * 2.0))
                attr.data[li].color = (d, d * 0.5, 1.0 - d, 1.0)
            elif mode == 'VELOCITY':
                attr.data[li].color = (1.0 - nx, ny, nx, 1.0)
            else:
                attr.data[li].color = (nx, 0.35 + 0.65 * nz, 1.0 - ny, 1.0)
    mesh.color_attributes.active_color = attr
    return attr


class OPENXSI_OT_ice_lagoa_create(bpy.types.Operator):
    bl_idname = 'openxsi.ice_lagoa_create'
    bl_label = 'ICE Particles / Lagoa Create'
    bl_options = {'REGISTER', 'UNDO'}

    preset: bpy.props.StringProperty(default='VOLUME_EMISSION')

    def execute(self, context):
        p = self.preset
        sc = context.scene
        if p == 'VOLUME_EMISSION':
            obj = _ensure_mesh(context, 'ICE_Volume_Emitter', 'CUBE', 2.0)
            _add_particles(obj, 'ICE_Volume_Particles', count=1200, emit_from='VOLUME', normal_factor=0.2, gravity=0.0)
        elif p == 'MESH_ADVECTION':
            obj = _active_or_new_mesh(context, 'ICE_Advect_Emitter', 'SPHERE', 1.6)
            _add_particles(obj, 'ICE_Advect_Particles', count=800, emit_from='FACE', normal_factor=0.3, gravity=0.0)
            bpy.ops.object.effector_add(type='TURBULENCE', location=obj.location.copy())
            f = context.object; f.name = 'ICE_Advect_Turbulence'; f.field.strength = 2.5
        elif p == 'POURING_LIQUID':
            obj = _ensure_mesh(context, 'ICE_Pouring_Liquid', 'SPHERE', 0.8)
            _add_particles(obj, 'ICE_Liquid_Particles', count=1500, emit_from='VOLUME', normal_factor=0.6, gravity=1.0, size=0.06)
            obj.data.materials.append(_make_simple_mat('ICE_Liquid_Mat', (0.14, 0.50, 0.92), roughness=0.06))
        elif p == 'JELLO':
            obj = _active_or_new_mesh(context, 'ICE_Jello', 'SPHERE', 1.4)
            sb = _ensure_mod(obj, 'ICE Jello SoftBody', 'SOFT_BODY')
            sb.settings.mass = 0.8; sb.settings.goal_default = 0.2
            sb.settings.pull = 0.7; sb.settings.push = 0.7; sb.settings.bend = 0.5
            obj.data.materials.append(_make_simple_mat('ICE_Jello_Mat', (0.92, 0.22, 0.34), roughness=0.12))
        elif p == 'STICKY_PASTE':
            obj = _active_or_new_mesh(context, 'ICE_Sticky_Paste', 'SPHERE', 1.2)
            sb = _ensure_mod(obj, 'ICE Sticky Paste', 'SOFT_BODY')
            sb.settings.friction = 10.0; sb.settings.ball_damp = 0.9; sb.settings.ball_stiff = 0.3
            obj.data.materials.append(_make_simple_mat('ICE_Paste_Mat', (0.86, 0.82, 0.72), roughness=0.22))
        elif p == 'SURFACE_TENSION':
            obj = _ensure_mesh(context, 'ICE_Surface_Tension', 'SPHERE', 1.2)
            _add_particles(obj, 'ICE_Tension_Particles', count=600, emit_from='VOLUME', normal_factor=0.15, gravity=0.2, size=0.05)
            bpy.ops.object.effector_add(type='FORCE', location=obj.location.copy())
            f = context.object; f.name = 'ICE_Tension_Force'; f.field.strength = -3.5
            f.field.use_max_distance = True; f.field.distance_max = 0.8
        elif p == 'THROW_BREAKABLE':
            if not sc.rigidbody_world:
                bpy.ops.rigidbody.world_add()
            base_loc = sc.cursor.location.copy()
            for ix in range(2):
                for iz in range(2):
                    blk = _ensure_mesh(context, f'ICE_Breakable_{ix}_{iz}', 'CUBE', 0.6,
                                       loc=base_loc + Vector((ix * 0.65, 0.0, iz * 0.65)))
                    bpy.ops.rigidbody.object_add()
                    blk.rigid_body.type = 'ACTIVE'; blk.rigid_body.mass = 1.0
                    blk['openxsi_ice_breakable'] = True
            obj = context.object
        elif p == 'THROW_ELASTIC':
            base_loc = sc.cursor.location.copy()
            for i in range(4):
                el = _ensure_mesh(context, f'ICE_Elastic_{i}', 'SPHERE', 0.55,
                                  loc=base_loc + Vector((i * 0.5, 0.0, 0.3 * (i % 2))))
                sb = el.modifiers.new('ICE Elastic', 'SOFT_BODY')
                sb.settings.pull = 0.85; sb.settings.push = 0.85; sb.settings.bend = 0.6
            obj = context.object
        elif p == 'SURFACE_FROM_PC':
            obj = _active_or_new_mesh(context, 'ICE_PointCloud_Surface', 'SPHERE', 1.6)
            _add_points_to_mesh_gn(obj)
        elif p == 'LAGOA_FLUID_SHAPER':
            obj = _active_or_new_mesh(context, 'ICE_Lagoa_Shaper', 'SPHERE', 1.6)
            sm = obj.modifiers.new('ICE Lagoa Shaper Smooth', 'SMOOTH')
            sm.factor = 0.6; sm.iterations = 4
            disp = obj.modifiers.new('ICE Lagoa Shaper Displace', 'DISPLACE')
            disp.texture = bpy.data.textures.get('ICE_Lagoa_Clouds') or bpy.data.textures.new('ICE_Lagoa_Clouds', type='CLOUDS')
            disp.strength = 0.15
        else:
            return {'CANCELLED'}
        obj['openxsi_ice_preset'] = p
        self.report({'INFO'}, f'Created ICE preset: {p} ({obj.name})')
        return {'FINISHED'}


class OPENXSI_OT_ice_lagoa_attr(bpy.types.Operator):
    bl_idname = 'openxsi.ice_lagoa_attr'
    bl_label = 'ICE On Emission Attribute'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='GRAD_XYZ')

    def execute(self, context):
        act = self.action
        if act == 'LAGOA_SUBSTEPS':
            sc = context.scene
            if not sc.rigidbody_world:
                bpy.ops.rigidbody.world_add()
            sc.rigidbody_world.substeps_per_frame = 20
            sc['openxsi_lagoa_substeps'] = 20
            self.report({'INFO'}, 'Set Lagoa/RigidBody resolution to 20 substeps/frame')
            return {'FINISHED'}
        obj = _active_or_new_mesh(context, 'ICE_Color_Cloud', 'SPHERE', 1.4)
        mode = 'XYZ' if act == 'GRAD_XYZ' else 'AXIS'
        name = 'ICE_Color_XYZ' if act == 'GRAD_XYZ' else 'ICE_Color_Axis'
        _add_color_attribute(obj, name, mode=mode)
        self.report({'INFO'}, f'Applied {name} gradient to {obj.name}')
        return {'FINISHED'}


class OPENXSI_OT_ice_lagoa_post(bpy.types.Operator):
    bl_idname = 'openxsi.ice_lagoa_post'
    bl_label = 'ICE After Emission / Post Effect'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty(default='COLOR_GRAD')

    def execute(self, context):
        act = self.action
        obj = _active_or_new_mesh(context, 'ICE_Post_Cloud', 'SPHERE', 1.4)
        if act == 'COLOR_GRAD':
            _add_color_attribute(obj, 'ICE_Gradient_Color', mode='GRAD')
        elif act == 'TRANSFORM_CONSTRAINT':
            others = [o for o in context.selected_objects if o != obj]
            if others:
                tgt = others[0]
            else:
                bpy.ops.object.empty_add(type='PLAIN_AXES', location=obj.location.copy())
                tgt = context.object; tgt.name = 'ICE_Transform_Goal'
            con = obj.constraints.new('COPY_TRANSFORMS')
            con.name = 'ICE Transform Constraint'; con.target = tgt
        elif act == 'SUBSTEP_STRANDS':
            _, ps = _add_particles(obj, 'ICE_Strand_Substeps', count=200, emit_from='FACE', normal_factor=0.5, gravity=0.2)
            ps.render_type = 'PATH'; ps.display_step = 4; ps.render_step = 4
        elif act == 'DELETE_BY_DENSITY':
            mod = obj.modifiers.new('ICE Delete By Density', 'DECIMATE')
            mod.ratio = 0.75
        elif act == 'ADVECT_POINTS':
            disp = obj.modifiers.new('ICE Advect Points', 'DISPLACE')
            disp.texture = bpy.data.textures.get('ICE_Advect_Noise') or bpy.data.textures.new('ICE_Advect_Noise', type='CLOUDS')
            disp.strength = 0.2
        elif act == 'DENSITY_COLOR_GRAD':
            _add_color_attribute(obj, 'ICE_Density_Color', mode='DENSITY')
        elif act == 'DUP_AND_STRETCH':
            w = obj.modifiers.new('ICE Duplicate & Stretch', 'SIMPLE_DEFORM')
            w.deform_method = 'STRETCH'; w.factor = 0.45
        elif act == 'POINT_DUPLICATOR':
            _add_points_to_mesh_gn(obj, mod_name='ICE_Point_Duplicator', radius=0.08)
        elif act == 'VELOCITY_COLOR_GRAD':
            _add_color_attribute(obj, 'ICE_Velocity_Color', mode='VELOCITY')
        else:
            return {'CANCELLED'}
        posts = json.loads(obj.get('openxsi_lagoa_post', '[]'))
        if act not in posts:
            posts.append(act)
        obj['openxsi_lagoa_post'] = json.dumps(posts)
        self.report({'INFO'}, f'Applied ICE post effect: {act} on {obj.name}')
        return {'FINISHED'}


class OPENXSI_OT_ice_model_library(bpy.types.Operator):
    bl_idname = 'openxsi.ice_model_library'
    bl_label = 'ICE Model Library Preset'
    bl_options = {'REGISTER', 'UNDO'}

    model: bpy.props.StringProperty(default='LAYERED_FUMES')

    def execute(self, context):
        m = self.model
        sc = context.scene
        if m == 'LAYERED_FUMES':
            obj = _ensure_mesh(context, 'ICE_Layered_Fumes', 'PLANE', 2.0)
            _add_particles(obj, 'ICE_Fumes', count=900, normal_factor=1.4, gravity=-0.2, size=0.18)
            obj.data.materials.append(_make_simple_mat('ICE_Fume_Mat', (0.65, 0.65, 0.68), roughness=0.9))
        elif m == 'POLYMESH_DUST':
            obj = _active_or_new_mesh(context, 'ICE_Polymesh_Dust', 'CUBE', 1.4)
            _add_particles(obj, 'ICE_Dust', count=1400, emit_from='FACE', normal_factor=0.35, gravity=0.15, size=0.04)
            obj.data.materials.append(_make_simple_mat('ICE_Dust_Mat', (0.72, 0.66, 0.56), roughness=0.95))
        elif m == 'ASTEROID_IMPACTS':
            obj = _ensure_mesh(context, 'ICE_Asteroid', 'SPHERE', 1.0)
            if not sc.rigidbody_world:
                bpy.ops.rigidbody.world_add()
            bpy.ops.rigidbody.object_add(); obj.rigid_body.type = 'ACTIVE'; obj.rigid_body.mass = 5.0
            _add_particles(obj, 'ICE_Debris', count=400, normal_factor=2.2, gravity=1.0, size=0.06)
        elif m == 'FIREWORKS':
            obj = _ensure_mesh(context, 'ICE_Fireworks', 'SPHERE', 0.35)
            _add_particles(obj, 'ICE_Sparks', count=1000, normal_factor=4.5, gravity=0.5, size=0.04)
            obj.data.materials.append(_make_simple_mat('ICE_Spark_Mat', (1.0, 0.62, 0.16), roughness=0.3, emission=6.0))
        elif m == 'CANDLE':
            obj = _ensure_mesh(context, 'ICE_Candle', 'CYLINDER', 0.8)
            _add_particles(obj, 'ICE_Candle_Flame', count=250, emit_from='FACE', normal_factor=0.8, gravity=-0.6, size=0.05)
            obj.data.materials.append(_make_simple_mat('ICE_Wax_Mat', (0.95, 0.90, 0.78), roughness=0.35))
        elif m == 'CIGARETTE':
            obj = _ensure_mesh(context, 'ICE_Cigarette', 'CYLINDER', 0.5)
            _add_particles(obj, 'ICE_Cig_Smoke', count=600, normal_factor=0.5, gravity=-0.25, size=0.08)
            bpy.ops.object.effector_add(type='TURBULENCE', location=obj.location.copy())
            context.object.name = 'ICE_Cig_Turbulence'; context.object.field.strength = 0.8
        elif m == 'LAGOA_FLEXIBLE':
            obj = _ensure_mesh(context, 'ICE_Lagoa_Flexible', 'CUBE', 1.4)
            sb = _ensure_mod(obj, 'ICE Flexible', 'SOFT_BODY')
            sb.settings.pull = 0.75; sb.settings.push = 0.75; sb.settings.bend = 0.6
        elif m == 'LAGOA_HANGING':
            obj = _ensure_mesh(context, 'ICE_Lagoa_Hanging', 'GRID', 2.0)
            cl = _ensure_mod(obj, 'ICE Hanging Cloth', 'CLOTH')
            cl.settings.mass = 0.25; cl.collision_settings.use_collision = True
        elif m == 'LAGOA_INELASTIC':
            obj = _ensure_mesh(context, 'ICE_Lagoa_Inelastic', 'SPHERE', 1.2)
            sb = _ensure_mod(obj, 'ICE Inelastic', 'SOFT_BODY')
            sb.settings.goal_default = 0.0; sb.settings.plastic = 80; sb.settings.ball_damp = 0.9
        elif m == 'LAGOA_SIM_MESH':
            obj = _active_or_new_mesh(context, 'ICE_Lagoa_SimMesh', 'SPHERE', 1.4)
            cl = _ensure_mod(obj, 'ICE Sim Mesh Cloth', 'CLOTH')
            cl.settings.tension_stiffness = 16.0; cl.collision_settings.use_collision = True
        elif m == 'DYNAMIC_HAIR':
            obj = _active_or_new_mesh(context, 'ICE_Dynamic_Hair', 'SPHERE', 1.2)
            mod = obj.modifiers.new('ICE Dynamic Hair', 'PARTICLE_SYSTEM')
            ps = mod.particle_system.settings
            ps.type = 'HAIR'; ps.count = 400; ps.hair_length = 0.6
            mod.particle_system.use_hair_dynamics = True
        elif m == 'STRANDS_FISH':
            obj = _ensure_mesh(context, 'ICE_Strands_Fish', 'SPHERE', 0.8)
            _add_particles(obj, 'ICE_Fish_School', count=120, emit_from='VOLUME', normal_factor=1.5, gravity=0.0, size=0.09)
            obj.data.materials.append(_make_simple_mat('ICE_Fish_Mat', (0.20, 0.70, 0.86), roughness=0.25))
        elif m == 'STRANDS_SEAWEED':
            obj = _ensure_mesh(context, 'ICE_Strands_Seaweed', 'GRID', 1.4)
            mod = obj.modifiers.new('ICE Seaweed Strands', 'PARTICLE_SYSTEM')
            ps = mod.particle_system.settings
            ps.type = 'HAIR'; ps.count = 160; ps.hair_length = 1.1
            mod.particle_system.use_hair_dynamics = True
            obj.data.materials.append(_make_simple_mat('ICE_Seaweed_Mat', (0.14, 0.44, 0.22), roughness=0.55))
        else:
            return {'CANCELLED'}
        obj['openxsi_ice_library'] = m
        self.report({'INFO'}, f'Created ICE Model Library preset: {m} ({obj.name})')
        return {'FINISHED'}


MAPPINGS = {
    # Create (10)
    'ICE/Particles/Create/Volume Emission': ('openxsi.ice_lagoa_create', {'preset': 'VOLUME_EMISSION'}),
    'ICE/Particles/Create/Mesh Advection': ('openxsi.ice_lagoa_create', {'preset': 'MESH_ADVECTION'}),
    'ICE/Particles/Create/Pouring Liquid': ('openxsi.ice_lagoa_create', {'preset': 'POURING_LIQUID'}),
    'ICE/Particles/Create/Jello': ('openxsi.ice_lagoa_create', {'preset': 'JELLO'}),
    'ICE/Particles/Create/Sticky Paste': ('openxsi.ice_lagoa_create', {'preset': 'STICKY_PASTE'}),
    'ICE/Particles/Create/Surface Tension': ('openxsi.ice_lagoa_create', {'preset': 'SURFACE_TENSION'}),
    'ICE/Particles/Create/Throw Breakable Structure': ('openxsi.ice_lagoa_create', {'preset': 'THROW_BREAKABLE'}),
    'ICE/Particles/Create/Throw Elastic Clusters': ('openxsi.ice_lagoa_create', {'preset': 'THROW_ELASTIC'}),
    'ICE/Particles/Create/Surface from Point Cloud': ('openxsi.ice_lagoa_create', {'preset': 'SURFACE_FROM_PC'}),
    'ICE/Particles/Create/Lagoa Fluid Shaper': ('openxsi.ice_lagoa_create', {'preset': 'LAGOA_FLUID_SHAPER'}),
    # On Emission (3)
    'ICE/Particles/On Emission/Color Gradient XYZ': ('openxsi.ice_lagoa_attr', {'action': 'GRAD_XYZ'}),
    'ICE/Particles/On Emission/Color Gradient Axis': ('openxsi.ice_lagoa_attr', {'action': 'GRAD_AXIS'}),
    'ICE/Particles/On Emission/Lagoa Resolution to Substeps': ('openxsi.ice_lagoa_attr', {'action': 'LAGOA_SUBSTEPS'}),
    # After Emission (9)
    'ICE/Particles/After Emission/Color From Gradient Data': ('openxsi.ice_lagoa_post', {'action': 'COLOR_GRAD'}),
    'ICE/Particles/After Emission/Transform Constraint': ('openxsi.ice_lagoa_post', {'action': 'TRANSFORM_CONSTRAINT'}),
    'ICE/Particles/After Emission/Substep Data to Strands': ('openxsi.ice_lagoa_post', {'action': 'SUBSTEP_STRANDS'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Delete by Density': ('openxsi.ice_lagoa_post', {'action': 'DELETE_BY_DENSITY'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Advect Points': ('openxsi.ice_lagoa_post', {'action': 'ADVECT_POINTS'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Density Color Gradient': ('openxsi.ice_lagoa_post', {'action': 'DENSITY_COLOR_GRAD'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Duplicate and Stretch': ('openxsi.ice_lagoa_post', {'action': 'DUP_AND_STRETCH'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Point Duplicator': ('openxsi.ice_lagoa_post', {'action': 'POINT_DUPLICATOR'}),
    'ICE/Particles/After Emission/Lagoa Particles/Cached Sim Post Effect/Velocity Color Gradient': ('openxsi.ice_lagoa_post', {'action': 'VELOCITY_COLOR_GRAD'}),
    # Model Library (13)
    'ICE/Particles/Model Library/Layered Fumes': ('openxsi.ice_model_library', {'model': 'LAYERED_FUMES'}),
    'ICE/Particles/Model Library/Polymesh to Dust': ('openxsi.ice_model_library', {'model': 'POLYMESH_DUST'}),
    'ICE/Particles/Model Library/Asteroid Impacts': ('openxsi.ice_model_library', {'model': 'ASTEROID_IMPACTS'}),
    'ICE/Particles/Model Library/Particle Spawning Fireworks': ('openxsi.ice_model_library', {'model': 'FIREWORKS'}),
    'ICE/Particles/Model Library/Candle': ('openxsi.ice_model_library', {'model': 'CANDLE'}),
    'ICE/Particles/Model Library/Cigarette': ('openxsi.ice_model_library', {'model': 'CIGARETTE'}),
    'ICE/Particles/Model Library/Lagoa Flexible Structure': ('openxsi.ice_model_library', {'model': 'LAGOA_FLEXIBLE'}),
    'ICE/Particles/Model Library/Lagoa Mesh Hanging': ('openxsi.ice_model_library', {'model': 'LAGOA_HANGING'}),
    'ICE/Particles/Model Library/Lagoa Inelastic': ('openxsi.ice_model_library', {'model': 'LAGOA_INELASTIC'}),
    'ICE/Particles/Model Library/Lagoa Simulate Mesh': ('openxsi.ice_model_library', {'model': 'LAGOA_SIM_MESH'}),
    'ICE/Particles/Model Library/Dynamic Hair': ('openxsi.ice_model_library', {'model': 'DYNAMIC_HAIR'}),
    'ICE/Particles/Model Library/Particle Strands Fish': ('openxsi.ice_model_library', {'model': 'STRANDS_FISH'}),
    'ICE/Particles/Model Library/Particle Strands Seaweed': ('openxsi.ice_model_library', {'model': 'STRANDS_SEAWEED'}),
}

CLASSES = (
    OPENXSI_OT_ice_lagoa_create,
    OPENXSI_OT_ice_lagoa_attr,
    OPENXSI_OT_ice_lagoa_post,
    OPENXSI_OT_ice_model_library,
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