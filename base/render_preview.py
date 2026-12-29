"""Live scene-rendered viewport controls for Cycles and EEVEE."""
import bpy
import time
import layout_state

ENGINES = {'CYCLES': 'Cycles', 'BLENDER_EEVEE': 'EEVEE'}


def target(context):
    if context.screen is None:
        return None
    import xsi_explorer
    views = layout_state.views(context.screen)
    area = context.area if context.area in views else __import__('xsi_layout').target_view(context)
    if area and not xsi_explorer.state(area):
        return area
    return next((view for view in views if not xsi_explorer.state(view)), None)


def active(context):
    area = target(context)
    return bool(area and area.spaces.active.shading.type == 'RENDERED')


def apply(context, action='CURRENT'):
    area = target(context)
    if area is None:
        raise ValueError('Open a 3D viewport to use Render Preview')
    render = context.scene.render
    rendered = area.spaces.active.shading.type == 'RENDERED'
    stop = action == 'STOP' or (action == 'TOGGLE' and rendered)
    if stop:
        if rendered:
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with context.temp_override(area=area, region=region):
                if 'FINISHED' not in bpy.ops.view3d.toggle_shading(type='RENDERED'):
                    raise ValueError('The viewport could not exit Render Preview')
    else:
        engine = action if action in ENGINES else render.engine
        if engine not in ENGINES:
            raise ValueError('Select Cycles or EEVEE in Scene Render Options')
        if render.engine != engine:
            render.engine = engine
        __import__('scn_materials').configure_lights(context.scene)
        if not rendered:
            # Let Blender remember the previous viewport shading mode.
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with context.temp_override(area=area, region=region):
                if 'FINISHED' not in bpy.ops.view3d.toggle_shading(type='RENDERED'):
                    raise ValueError('The viewport could not start Render Preview')
    area.tag_redraw()


def render_window(context, engine=None, animation=False):
    __import__('pass_manager').prepare_render(context,engine)
    engine = context.scene.render.engine
    if context.scene.camera is None:
        raise ValueError('Choose a render camera before starting Preview')
    if bpy.app.is_job_running('RENDER'):
        raise ValueError('A render is already running')
    context.scene.render.engine = engine
    __import__('scn_materials').configure_lights(context.scene)
    frames = __import__('pass_manager').begin_animation(context.scene) if animation else None
    preferences = context.preferences.view
    previous = preferences.render_display_type
    preferences.render_display_type = 'WINDOW'
    started = time.monotonic()
    render_scene = context.scene
    try:
        result = bpy.ops.render.render('INVOKE_DEFAULT', layer=context.view_layer.name, animation=animation)
    except Exception:
        preferences.render_display_type = previous
        __import__('pass_manager').end_animation(render_scene, frames)
        raise

    def restore_display():
        if bpy.app.is_job_running('RENDER'):
            return .25
        if time.monotonic() - started < 2:
            return .25
        preferences.render_display_type = previous
        __import__('pass_manager').end_animation(render_scene, frames)
        return None

    bpy.app.timers.register(restore_display, first_interval=.25)
    return result


class RenderPreview(bpy.types.Operator):
    bl_idname = 'openxsi.render_preview'
    bl_label = 'Render Preview'
    bl_description = 'Render the current camera in a separate resizable preview window'
    action: bpy.props.EnumProperty(items=[
        ('CURRENT', 'Current Renderer', ''),
        *[(engine, label, '') for engine, label in ENGINES.items()],
        ('STOP', 'Stop Preview', ''),
    ])

    @classmethod
    def poll(cls, context):
        return bool(context.window and context.scene and context.scene.camera)

    def invoke(self, context, event):
        return self.execute(context)

    def execute(self, context):
        try:
            if self.action == 'STOP':
                apply(context, self.action)
                return {'FINISHED'}
            engine = self.action if self.action in ENGINES else None
            return render_window(context, engine)
        except (ValueError, RuntimeError, TypeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}
