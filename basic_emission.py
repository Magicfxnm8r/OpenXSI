"""Emit from Position options for the OpenXSI Basic Emission command."""
import math
import bpy
from mathutils import Vector, Quaternion
import particle_workflows as particles

PATH = 'ICE/Particles/Create/Particles/Basic Emission'
ROOT_WINDOW = 'openxsi_simulation_root_window'
EMISSION_WINDOW = 'openxsi_emission_window'
INSPECT_PATHS = {
    'ICE/Particles/Simulation/Inspect Emitter...': EMISSION_WINDOW,
    'ICE/Particles/Simulation/Inspect Simulation Root...': ROOT_WINDOW,
    'ICE/Particles/Simulation/Inspect Simulation Node...': 'openxsi_simulate_particles_window',
    'ICE/Particles/Simulation/Inspect Environment': 'openxsi_particle_environment_window',
}
SIMULATION_NODE = INSPECT_PATHS['ICE/Particles/Simulation/Inspect Simulation Node...']
ENVIRONMENT = INSPECT_PATHS['ICE/Particles/Simulation/Inspect Environment']


def births(emission, rate, elapsed, dt):
    if not emission['enable']:
        return 0
    per_frame = rate * dt if emission['rate_type'] == 'SECOND' else rate
    return math.floor((elapsed + 1) * per_frame + 1e-9) - math.floor(elapsed * per_frame + 1e-9)


def initial_particle(emission, rng, index, cfg):
    def z_up(value):
        x, y, z = value
        return Vector((x, -z, y))

    axis = z_up(emission['direction']).normalized()
    angle = math.radians(rng.uniform(*emission['angles']))
    azimuth = rng.uniform(0, math.tau)
    tangent = axis.orthogonal().normalized()
    normal = axis * math.cos(angle) + (tangent * math.cos(azimuth)
             + axis.cross(tangent) * math.sin(azimuth)) * math.sin(angle)
    velocity = normal * cfg['speed'] if cfg.get('ice_execution', {}).get('velocity', True) else Vector()
    p = particles.record(index, z_up(emission['position']), velocity,
                         cfg['life'], emission['size'])
    p.update(mass=emission['mass'], color=emission['color'], state=emission['state'])
    root = cfg.get('simulation_root', {})
    if root.get('enabled'):
        p['state'] = root['next_state'] if root.get('trigger') else root['state']
        if root.get('use_color'):
            p['color'] = root['color']
    orientation = z_up(emission['orientation'][:3])
    if orientation.length_squared:
        p['rotation'] = list(Quaternion(orientation.normalized(),
                                       math.radians(emission['orientation'][3])).to_euler())
    return p, normal


class OPENXSI_OT_emit_from_position(bpy.types.Operator):
    bl_idname = 'openxsi.emit_from_position'
    bl_label = 'Emit from Position'
    bl_options = {'UNDO'}

    enable: bpy.props.BoolProperty(name='Enable', default=True)
    position: bpy.props.FloatVectorProperty(name='Emit Position', size=3, soft_min=-20, soft_max=20)
    rate_type: bpy.props.EnumProperty(name='Select Rate Type', items=(
        ('SECOND', 'Number of Particles Per Second', ''),
        ('FRAME', 'Number of Particles Per Frame', '')))
    rate: bpy.props.IntProperty(name='Rate', default=100, min=0, max=10000, soft_max=500)
    seed: bpy.props.IntProperty(name='Seed', default=89012, min=0, soft_max=100000)
    direction: bpy.props.FloatVectorProperty(name='Direction', default=(0, 1, 0), soft_min=-1, soft_max=1)
    start_angle: bpy.props.FloatProperty(name='Randomize Direction Start Angle', min=0, max=180)
    end_angle: bpy.props.FloatProperty(name='Randomize Direction End Angle', default=30, min=0, max=180)
    speed: bpy.props.FloatProperty(name='Speed', default=5, min=0, soft_max=50)
    mass: bpy.props.FloatProperty(name='Mass', default=.1, min=0, soft_max=1)
    size: bpy.props.FloatProperty(name='Size', default=.1, min=0, soft_max=1)
    color: bpy.props.FloatVectorProperty(name='Color', subtype='COLOR', size=4, default=(1, 1, 0, 1), min=0, max=1)
    shape: bpy.props.EnumProperty(name='Shape', items=(('POINT', 'Point', ''),))
    orientation: bpy.props.FloatVectorProperty(name='Orientation', size=4, default=(1, 0, 0, 0))
    state: bpy.props.IntProperty(name='State ID', min=0)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, _event):
        result = self.execute(context)
        if result == {'FINISHED'} and context.area and not bpy.app.background:
            open_emitter(context, context.active_object)
        return result

    def draw(self, _context):
        draw_fields(self.layout, self)

    def execute(self, context):
        if not valid_emission(self):
            self.report({'WARNING'}, 'Use a nonzero direction and an end angle at or above the start angle')
            return {'CANCELLED'}
        mesh = bpy.data.meshes.new('Particle Data')
        obj = bpy.data.objects.new('SI_pointcloud', mesh)
        context.collection.objects.link(obj)
        obj['openxsi_particles'] = True
        config = dict(schema=1, start=context.scene.frame_current, life=3, ops=[],
                      max_points=particles.MAX_POINTS)
        save_emission(obj, config, self)
        particles.visual(obj)
        particles.evaluate(obj, context.scene.frame_current, force=True)
        for other in context.selected_objects:
            other.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {'FINISHED'}


def save_emission(obj, config, settings):
    config.update(rate=settings.rate, speed=settings.speed, seed=settings.seed,
                  position_emission=dict(enable=settings.enable, position=list(settings.position),
                      rate_type=settings.rate_type, direction=list(settings.direction),
                      angles=[settings.start_angle, settings.end_angle], size=settings.size,
                      color=list(settings.color), mass=settings.mass,
                      orientation=list(settings.orientation), state=settings.state))
    particles.store(obj, config)


class SimulationRootDraft(bpy.types.PropertyGroup):
    enabled: bpy.props.BoolProperty(name='Use State Machine')
    state: bpy.props.IntProperty(name='State ID', min=0, soft_max=10)
    use_color: bpy.props.BoolProperty(name='Set Particle Color to State Color')
    color: bpy.props.FloatVectorProperty(name='State Color', subtype='COLOR',
                                        size=4, default=(.548,.835,.841,1), min=0, max=1)
    trigger: bpy.props.BoolProperty(name='Trigger 1')
    next_state: bpy.props.IntProperty(name='Change State on Trigger 1', default=1, min=0, soft_max=10)


def open_simulation_settings(context, obj, flag):
    from creation_properties_window import open_properties

    title = 'Simulate Particles' if flag == SIMULATION_NODE else 'Simulation Environment'
    screen = open_properties(context, flag, f'{obj.name} — {title}', 390, 415)
    if screen is None:
        return {'CANCELLED'}
    screen.openxsi_emission_object = obj
    return {'FINISHED'}


def open_root(context, obj):
    from creation_properties_window import open_properties

    if any(window.screen.get(ROOT_WINDOW) and window.screen.openxsi_emission_object == obj
           for window in context.window_manager.windows):
        return {'FINISHED'}
    screen = open_properties(context, ROOT_WINDOW, obj.name + ' — Simulation Root', 500, 395)
    if screen:
        screen.openxsi_emission_object = obj
        values = particles.config(obj).get('simulation_root', {})
        for key, value in values.items():
            setattr(screen.openxsi_simulation_root, key, value)
        return {'FINISHED'}
    return {'CANCELLED'}


def open_emitter(context, obj):
    from creation_properties_window import open_properties

    if any(window.screen.get(EMISSION_WINDOW) and window.screen.openxsi_emission_object == obj
           for window in context.window_manager.windows):
        return {'FINISHED'}
    screen = open_properties(context, EMISSION_WINDOW, obj.name + " - Emit from Position", 430, 755)
    if screen is None:
        return {'CANCELLED'}
    screen.pop(ROOT_WINDOW, None)
    screen.openxsi_settings_object = obj
    load_emission_draft(screen, obj, context.scene.frame_current_final)
    import emission_canvas
    window = next(window for window in context.window_manager.windows if window.screen == screen)
    emission_canvas.activate(window)
    return {'FINISHED'}


class OPENXSI_OT_edit_position_emission(bpy.types.Operator):
    bl_idname = 'openxsi.edit_position_emission'
    bl_label = 'Emit from Position'

    def execute(self, context):
        obj = context.screen.openxsi_emission_object
        if obj is None:
            return {'CANCELLED'}
        return open_emitter(context, obj)


class OPENXSI_OT_inspect_position_simulation(bpy.types.Operator):
    bl_idname = 'openxsi.inspect_position_simulation'
    bl_label = 'Inspect Particle Properties'

    path: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return particles.active(context) is not None

    def invoke(self, context, _event):
        return self.execute(context)

    def execute(self, context):
        obj = particles.active(context)
        if self.path not in INSPECT_PATHS:
            return {'CANCELLED'}
        flag = INSPECT_PATHS[self.path]
        cfg = particles.config(obj)
        if flag in {SIMULATION_NODE, ENVIRONMENT} and not cfg.get('bullet'):
            return open_simulation_settings(context, obj, flag)
        if not cfg.get('position_emission'):
            return bpy.ops.openxsi.particle_workflow('INVOKE_DEFAULT', path=self.path)
        if flag == ROOT_WINDOW:
            return open_root(context, obj)
        return open_emitter(context, obj)


class OPENXSI_PT_particle_simulation_details(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Particle Simulation'

    @classmethod
    def poll(cls, context):
        return bool(context.screen and (context.screen.get(SIMULATION_NODE) or context.screen.get(ENVIRONMENT)))

    def draw(self, context):
        obj = context.screen.openxsi_emission_object
        layout = self.layout
        if obj is None or not obj.get('openxsi_particles'):
            layout.label(text='Point cloud is unavailable')
            return
        cfg = particles.config(obj)
        if context.screen.get(SIMULATION_NODE):
            box = layout.box()
            box.label(text='Simulate Particles')
            box.label(text='Reference  ' + obj.name)
            box.label(text=f'Particles  {len(obj.data.vertices)}')
            if obj.get('particle_error'):
                layout.label(text=obj['particle_error'], icon='ERROR')
            return
        timing = layout.box()
        timing.label(text='Simulation Time Control')
        timing.label(text=f'Start Frame  {cfg["start"]}')
        timing.label(text=f'Frame Rate  {context.scene.render.fps / context.scene.render.fps_base:g} fps')
        forces = layout.box()
        forces.label(text='Forces')
        for op in cfg['ops']:
            if '/Force/' in op['path']:
                forces.label(text=op['path'].rsplit('/', 1)[-1])
        if not any('/Force/' in op['path'] for op in cfg['ops']):
            forces.label(text='No force operators')
        cache = layout.box()
        cache.label(text='Cache')
        cache.label(text='Loaded' if obj.get('particle_cache_loaded') else 'No cache loaded')


class OPENXSI_OT_apply_simulation_root(bpy.types.Operator):
    bl_idname = 'openxsi.apply_simulation_root'
    bl_label = 'Apply Simulation Root'
    bl_options = {'UNDO'}

    def execute(self, context):
        obj = context.screen.openxsi_emission_object
        if obj is None:
            return {'CANCELLED'}
        draft = context.screen.openxsi_simulation_root
        cfg = particles.config(obj)
        cfg['simulation_root'] = {key: getattr(draft, key) for key in SimulationRootDraft.__annotations__
                                  if key != 'color'}
        cfg['simulation_root']['color'] = list(draft.color)
        particles.store(obj, cfg)
        particles.evaluate(obj, context.scene.frame_current, context, force=True)
        return {'FINISHED'}


class OPENXSI_PT_simulation_root(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Simulation Root'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(ROOT_WINDOW))

    def draw(self, context):
        draft = context.screen.openxsi_simulation_root
        layout = self.layout
        layout.label(text='Simulation Root')
        state = layout.box().column(align=True)
        state.label(text='State Machine')

        def field(parent, key, label, *, slider=False):
            row = parent.split(factor=0.48)
            row.label(text=label)
            value = row.row()
            if key in {'enabled', 'use_color', 'trigger'}:
                value.alignment = 'RIGHT'
            value.prop(draft, key, text='', slider=slider)

        field(state, 'enabled', 'Use State Machine')
        primary = state.box().column(align=True)
        primary.label(text='Primary State')
        primary.enabled = draft.enabled
        field(primary, 'state', 'State ID', slider=True)
        field(primary, 'use_color', 'Set Particle Color to State Color')
        field(primary, 'color', 'State Color')
        field(primary, 'trigger', 'Trigger 1')
        field(primary, 'next_state', 'State on Trigger 1')
        actions = layout.row(align=True)
        actions.operator('openxsi.apply_simulation_root', text='Apply')
        actions.operator('openxsi.edit_position_emission')


RATE_TYPES = ('SECOND', 'FRAME')

KEY_PREFIX = 'ICE Emit • '


def emission_curves(obj):
    data = obj.animation_data
    if not data or not data.action or not data.action_slot:
        return {}
    return {
        (curve.data_path, curve.array_index): curve
        for layer in data.action.layers for strip in layer.strips
        if strip.type == 'KEYFRAME' and (bag := strip.channelbag(data.action_slot))
        for curve in bag.fcurves if curve.data_path.startswith('["' + KEY_PREFIX) and not curve.mute
    }


def parameter_path(key):
    return '["' + KEY_PREFIX + key + '"]'


def emission_at_frame(config, frame, curves):
    if not curves:
        return config
    sampled = dict(config)
    emission = sampled['position_emission'] = dict(config['position_emission'])
    for (path, index), curve in curves.items():
        key = path[len(KEY_PREFIX) + 2:-2]
        group = sampled if key in {'rate', 'speed', 'seed'} else emission
        if key in {'start_angle', 'end_angle'}:
            index = int(key == 'end_angle')
            key = 'angles'
        if key not in group:
            continue
        original = group[key]
        value = curve.evaluate(frame)
        if key == 'rate_type':
            group[key] = RATE_TYPES[max(0, min(len(RATE_TYPES) - 1, round(value)))]
        elif isinstance(original, list):
            values = list(original)
            values[index] = value
            group[key] = values
        else:
            group[key] = type(original)(round(value) if isinstance(original, int) else value)
    emission['angles'] = sorted(emission['angles'])
    if not Vector(emission['direction']).length_squared:
        emission['direction'] = config['position_emission']['direction']
    sampled['rate'] = max(0, sampled['rate'])
    return sampled


def load_emission_draft(screen, obj, frame):
    cfg = emission_at_frame(particles.config(obj), frame, emission_curves(obj))
    values = dict(cfg['position_emission'])
    values['start_angle'], values['end_angle'] = values.pop('angles')
    values.update({key: cfg[key] for key in ('rate', 'speed', 'seed')})
    screen.openxsi_emission_object = None
    try:
        for key, value in values.items():
            setattr(screen.openxsi_emission_draft, key, value)
    finally:
        screen.openxsi_emission_object = obj


@bpy.app.handlers.persistent
def refresh_emission_editors(scene, *_args):
    manager = bpy.context.window_manager
    if manager:
        for window in manager.windows:
            screen = window.screen
            if window.scene == scene and screen.get(EMISSION_WINDOW):
                obj = screen.openxsi_emission_object
                if obj and obj.get('openxsi_particles'):
                    load_emission_draft(screen, obj, scene.frame_current_final)

class OPENXSI_OT_key_emission_parameter(bpy.types.Operator):
    bl_idname = 'openxsi.key_emission_parameter'
    bl_label = 'Set Emitter Keyframe'
    bl_description = 'Set or replace this parameter key at the current frame'
    bl_options = {'UNDO'}

    parameter: bpy.props.StringProperty()
    component: bpy.props.IntProperty(default=-1, min=-1)
    remove: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        screen = context.screen
        if not screen or not screen.get(EMISSION_WINDOW):
            return {'CANCELLED'}
        draft = screen.openxsi_emission_draft
        obj = screen.openxsi_emission_object
        key = self.parameter
        if obj is None or key not in OPENXSI_OT_emit_from_position.__annotations__ or not valid_emission(draft):
            return {'CANCELLED'}
        value = getattr(draft, key)
        if key == 'rate_type':
            value = RATE_TYPES.index(value)
        elif isinstance(value, str):
            return {'CANCELLED'}
        name = KEY_PREFIX + key
        path = parameter_path(key)
        if self.remove:
            if name not in obj or not obj.keyframe_delete(data_path=path, index=self.component):
                return {'CANCELLED'}
            load_emission_draft(screen, obj, context.scene.frame_current_final)
            particles.evaluate(obj, context.scene.frame_current, context, force=True)
            return {'FINISHED'}
        if getattr(draft.bl_rna.properties[key], 'is_array', False):
            values = list(obj.get(name, list(value)))
            if self.component >= len(values):
                return {'CANCELLED'}
            if self.component >= 0:
                values[self.component] = value[self.component]
            else:
                values = list(value)
            obj[name] = values
        else:
            obj[name] = value
        if not obj.keyframe_insert(data_path=path, index=self.component, group='Emit from Position'):
            return {'CANCELLED'}
        particles.evaluate(obj, context.scene.frame_current, context, force=True)
        return {'FINISHED'}



def emission_animation_context(self, context):
    screen = context.screen
    button = getattr(context, 'button_operator', None)
    if (screen is None or not screen.get(EMISSION_WINDOW) or button is None
            or button.bl_rna.identifier != 'OPENXSI_OT_key_emission_parameter'):
        return
    self.layout.separator()
    key = self.layout.operator('openxsi.key_emission_parameter', text='Set Key', icon='KEY_HLT')
    key.parameter, key.component = button.parameter, button.component
    delete = self.layout.operator('openxsi.key_emission_parameter', text='Remove Key', icon='KEY_DEHLT')
    delete.parameter, delete.component, delete.remove = button.parameter, button.component, True
    reset = self.layout.operator('openxsi.reset_emission_parameter', text='Restore Default')
    reset.parameter, reset.component = button.parameter, button.component
    for forward, label in ((False, 'Previous Key'), (True, 'Next Key')):
        jump = self.layout.operator('openxsi.jump_emission_key', text=label)
        jump.forward, jump.parameter, jump.component = forward, button.parameter, button.component

class OPENXSI_OT_jump_emission_key(bpy.types.Operator):
    bl_idname = 'openxsi.jump_emission_key'
    bl_label = 'Go to Emitter Keyframe'
    bl_description = 'Move the timeline to the previous or next emitter keyframe'

    forward: bpy.props.BoolProperty(default=True)
    parameter: bpy.props.StringProperty()
    component: bpy.props.IntProperty(default=-1, min=-1)

    def execute(self, context):
        screen = context.screen
        obj = screen.openxsi_emission_object if screen and screen.get(EMISSION_WINDOW) else None
        if obj is None:
            return {'CANCELLED'}
        frame = context.scene.frame_current_final
        path = parameter_path(self.parameter) if self.parameter else None
        keys = [
            point.co.x
            for (data_path, index), curve in emission_curves(obj).items()
            if (path is None or path == data_path) and (self.component < 0 or self.component == index)
            for point in curve.keyframe_points
        ]
        candidates = [value for value in keys if (value > frame + 1e-4 if self.forward else value < frame - 1e-4)]
        if not candidates:
            self.report({'INFO'}, 'No emitter key in that direction')
            return {'CANCELLED'}
        destination = min(candidates) if self.forward else max(candidates)
        whole = math.floor(destination)
        context.scene.frame_set(whole, subframe=destination - whole)
        return {'FINISHED'}


class OPENXSI_OT_set_emission_state(bpy.types.Operator):
    bl_idname = 'openxsi.set_emission_state'
    bl_label = 'Set State ID'
    bl_options = {'UNDO'}

    state: bpy.props.IntProperty(min=0)

    def execute(self, context):
        if not context.screen or not context.screen.get(EMISSION_WINDOW):
            return {'CANCELLED'}
        context.screen.openxsi_emission_draft.state = self.state
        return {'FINISHED'}


class OPENXSI_MT_emission_states(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_emission_states'
    bl_label = 'State ID'

    def draw(self, context):
        draft = context.screen.openxsi_emission_draft
        for state in sorted({0, 1, 2, draft.state}):
            icon = 'RADIOBUT_ON' if state == draft.state else 'RADIOBUT_OFF'
            self.layout.operator('openxsi.set_emission_state', text=f'State {state}', icon=icon).state = state
        self.layout.prop(draft, 'state', text='Custom ID')


def draw_fields(layout, settings, *, obj=None, frame=0):
    curves = emission_curves(obj) if obj else {}

    def indicator(row, key, index=-1):
        if obj is None or isinstance(getattr(settings, key), str):
            return
        path = parameter_path(key)
        channels = [curve for (data_path, component), curve in curves.items()
                    if data_path == path and (index < 0 or index == component)]
        keyed = any(abs(point.co.x - frame) < 0.0001
                    for curve in channels for point in curve.keyframe_points)
        icon = 'KEYFRAME_HLT' if keyed else 'KEYFRAME' if channels else 'DECORATE_ANIMATE'
        button = row.operator('openxsi.key_emission_parameter', text='', icon=icon, emboss=False)
        button.parameter = key
        button.component = index

    def numeric(parent, key, index=-1):
        parent.prop(settings, key, index=index, text='', slider=True)
    def labeled_row(parent, label):
        row = parent.split(factor=0.27, align=False)
        return row.row(align=True), row.row(align=True)

    def field(parent, key, label, *, slider=False):
        caption, value = labeled_row(parent, label)
        indicator(caption, key)
        caption.label(text=label)
        if slider:
            numeric(value, key)
        else:
            value.prop(settings, key, text='')

    def vector(parent, key, title, axes, *, slider=True):
        parent.label(text=title)
        row = parent.row(align=False)
        for index, axis in enumerate(axes):
            component = row.split(factor=0.32 if len(axes) == 3 else 0.42)
            caption = component.row(align=True)
            indicator(caption, key, index)
            caption.label(text=axis)
            if slider:
                numeric(component, key, index)
            else:
                component.prop(settings, key, index=index, text='')

    layout.use_property_split = False
    layout.use_property_decorate = False
    if obj is not None:
        header = layout.box().row(align=True)
        header.label(text='Emit from Position', icon='OUTLINER_OB_POINTCLOUD')
        header.label(text=obj.name)
        keys = header.row(align=True)
        keys.alignment = 'RIGHT'
        keys.enabled = bool(curves)
        keys.operator('openxsi.jump_emission_key', text='', icon='PREV_KEYFRAME').forward = False
        keys.operator('openxsi.jump_emission_key', text='', icon='NEXT_KEYFRAME').forward = True
    enabled = layout.row()
    indicator(enabled, 'enable')
    enabled.label(text='Enable')
    toggle = enabled.row()
    toggle.alignment = 'RIGHT'
    toggle.prop(settings, 'enable', text='')

    emission = layout.box().column(align=True)
    emission.label(text='Emission Parameters')
    vector(emission, 'position', 'Emit Position', ('X', 'Y', 'Z'))
    field(emission, 'rate_type', 'Select Rate Type')
    field(emission, 'rate', 'Rate', slider=True)
    field(emission, 'seed', 'Seed', slider=True)

    direction = layout.box().column(align=True)
    direction.label(text='Direction and Speed')
    vector(direction, 'direction', 'Direction', ('X', 'Y', 'Z'))
    field(direction, 'start_angle', 'Randomize Start Angle', slider=True)
    field(direction, 'end_angle', 'Randomize End Angle', slider=True)
    field(direction, 'speed', 'Speed', slider=True)

    initial = layout.box().column(align=True)
    initial.label(text='Initial Values')
    field(initial, 'mass', 'Mass', slider=True)
    field(initial, 'size', 'Size', slider=True)
    caption, values = labeled_row(initial, 'Color')
    indicator(caption, 'color')
    caption.label(text='Color')
    color = values.split(factor=0.18)
    swatch = color.column()
    swatch.label(text='RGBA')
    swatch.prop(settings, 'color', text='')
    channels = color.column(align=True)
    for index, label in enumerate(('R', 'G', 'B', 'A')):
        channel = channels.split(factor=0.15)
        caption = channel.row(align=True)
        indicator(caption, 'color', index)
        caption.label(text=label)
        if obj is not None:
            controls = channel.split(factor=0.13, align=True)
            chip = controls.row()
            chip.enabled = False
            chip.prop(settings, 'channel_' + label.lower(), text='')
            numeric(controls, 'color', index)
        else:
            numeric(channel, 'color', index)
    field(initial, 'shape', 'Shape')
    vector(initial, 'orientation', 'Orientation', ('X', 'Y', 'Z', 'Angle'), slider=False)
    if obj is None:
        field(initial, 'state', 'State ID')
    else:
        caption, choice = labeled_row(initial, 'State ID')
        indicator(caption, 'state')
        caption.label(text='State ID')
        choice.menu('OPENXSI_MT_emission_states', text=f'State {settings.state}')


def valid_emission(settings):
    return settings.start_angle <= settings.end_angle and bool(Vector(settings.direction).length_squared)


def update_emission(draft, context):
    screen = draft.id_data
    obj = screen.openxsi_emission_object
    if not screen.get(EMISSION_WINDOW) or obj is None or not valid_emission(draft):
        return
    config = particles.config(obj)
    if not config.get('position_emission') or obj.name not in context.scene.objects:
        return
    save_emission(obj, config, draft)
    particles.evaluate(obj, context.scene.frame_current, context, force=True)


class EmissionDraft(bpy.types.PropertyGroup):
    __annotations__ = {
        key: prop.function(**prop.keywords, update=update_emission)
        for key, prop in OPENXSI_OT_emit_from_position.__annotations__.items()
    }

    channel_r: bpy.props.FloatVectorProperty(subtype='COLOR_GAMMA', size=4, get=lambda _: (.88, .23, .25, 1))
    channel_g: bpy.props.FloatVectorProperty(subtype='COLOR_GAMMA', size=4, get=lambda _: (.28, .68, .34, 1))
    channel_b: bpy.props.FloatVectorProperty(subtype='COLOR_GAMMA', size=4, get=lambda _: (.33, .49, .88, 1))
    channel_a: bpy.props.FloatVectorProperty(subtype='COLOR_GAMMA', size=4,
                                            get=lambda draft: (*draft.color[:3], draft.color[3] * .5))


class OPENXSI_OT_reset_emission_parameter(bpy.types.Operator):
    bl_idname = 'openxsi.reset_emission_parameter'
    bl_label = 'Restore Parameter Default'
    bl_options = {'UNDO'}
    bl_description = 'Restore this emitter parameter or channel to its default value'

    parameter: bpy.props.StringProperty()
    component: bpy.props.IntProperty(default=-1, min=-1)

    def execute(self, context):
        if not context.screen or not context.screen.get(EMISSION_WINDOW):
            return {'CANCELLED'}
        if self.parameter not in OPENXSI_OT_emit_from_position.__annotations__:
            return {'CANCELLED'}
        draft = context.screen.openxsi_emission_draft
        if self.component < 0:
            draft.property_unset(self.parameter)
            update_emission(draft, context)
        else:
            default = getattr(draft.bl_rna.properties[self.parameter], 'default_array', ())
            if self.component >= len(default):
                return {'CANCELLED'}
            getattr(draft, self.parameter)[self.component] = default[self.component]
        return {'FINISHED'}

class OPENXSI_PT_position_emission(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Emit from Position'
    bl_order = -100
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get('openxsi_emission_window'))

    def draw(self, context):
        draft = context.screen.openxsi_emission_draft
        draw_fields(self.layout, draft, obj=context.screen.openxsi_emission_object,
                    frame=context.scene.frame_current_final)
        if not valid_emission(draft):
            self.layout.label(text='Use a nonzero direction and an ordered angle range', icon='ERROR')


@bpy.app.handlers.persistent
def refresh_emission_after_undo(*_args):
    scene = bpy.context.scene
    if scene:
        refresh_emission_editors(scene)


def register(menu_system):
    for cls in (OPENXSI_OT_emit_from_position, EmissionDraft, SimulationRootDraft,
                OPENXSI_OT_inspect_position_simulation,
                OPENXSI_OT_edit_position_emission, OPENXSI_OT_apply_simulation_root,
                OPENXSI_PT_simulation_root, OPENXSI_OT_key_emission_parameter,
                OPENXSI_OT_jump_emission_key, OPENXSI_OT_set_emission_state, OPENXSI_MT_emission_states, OPENXSI_OT_reset_emission_parameter, OPENXSI_PT_position_emission,
                OPENXSI_PT_particle_simulation_details):
        bpy.utils.register_class(cls)
    bpy.types.Screen.openxsi_emission_draft = bpy.props.PointerProperty(type=EmissionDraft)
    bpy.types.Screen.openxsi_simulation_root = bpy.props.PointerProperty(type=SimulationRootDraft)
    bpy.types.Screen.openxsi_emission_object = bpy.props.PointerProperty(type=bpy.types.Object)
    bpy.types.UI_MT_button_context_menu.append(emission_animation_context)
    import emission_canvas
    emission_canvas.register()
    bpy.app.handlers.frame_change_post.append(refresh_emission_editors)
    bpy.app.handlers.undo_post.append(refresh_emission_after_undo)
    bpy.app.handlers.redo_post.append(refresh_emission_after_undo)
    menu_system.COMMANDS[PATH] = (OPENXSI_OT_emit_from_position.bl_idname, {})
    for path in INSPECT_PATHS:
        menu_system.COMMANDS[path] = (OPENXSI_OT_inspect_position_simulation.bl_idname, {'path': path})

















