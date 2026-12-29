"""Cache and initial-state commands for the ICE Particles Simulation menu."""
from pathlib import Path

import bpy
import particle_workflows as particles
from creation_properties_window import open_properties


PREFIX = 'ICE/Particles/Simulation/'
FLAG = 'openxsi_particle_cache_window'


def active(context):
    if context.mode != 'OBJECT':
        return None
    if context.screen and context.screen.get(FLAG):
        return context.screen.openxsi_cache_object
    return particles.active(context)


class OPENXSI_OT_particle_initial_state(bpy.types.Operator):
    bl_idname = 'openxsi.particle_initial_state'
    bl_label = 'Particle Initial State'
    bl_options = {'UNDO'}

    remove: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return particles.active(context) is not None and context.mode == 'OBJECT'

    def execute(self, context):
        label = 'Remove Initial State' if self.remove else 'Set Initial State'
        return bpy.ops.openxsi.particle_workflow('EXEC_DEFAULT', path=PREFIX+label, action='KEEP')


class OPENXSI_OT_particle_snapshot(bpy.types.Operator):
    bl_idname = 'openxsi.particle_snapshot'
    bl_label = 'Particle Cache Snapshot'
    bl_options = {'UNDO'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.json', options={'HIDDEN'})
    write: bpy.props.BoolProperty()
    object_uid: bpy.props.IntProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return active(context) is not None

    def invoke(self, context, _event):
        obj = active(context)
        self.object_uid = obj.session_uid
        if self.write and not self.filepath:
            self.filepath = bpy.path.clean_name(obj.name) + '.json'
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        obj = (next((item for item in context.scene.objects if item.session_uid == self.object_uid), None)
               if self.object_uid else active(context))
        if obj is None or not obj.get('openxsi_particles') or not obj.is_editable:
            self.report({'WARNING'}, 'The selected particle cloud is unavailable or read-only')
            return {'CANCELLED'}
        path = self.filepath
        if self.write and path and not Path(path).suffix:
            path += '.json'
        try:
            if self.write:
                particles.cache_save(obj, path)
            else:
                particles.cache_load(obj, path)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        self.report({'INFO'}, 'Particle snapshot saved' if self.write else 'Particle snapshot loaded')
        return {'FINISHED'}


class OPENXSI_OT_particle_cache_manager(bpy.types.Operator):
    bl_idname = 'openxsi.particle_cache_manager'
    bl_label = 'Particle Cache Manager'

    @classmethod
    def poll(cls, context):
        return active(context) is not None and context.area is not None

    def execute(self, context):
        obj = active(context)
        if any(window.screen.get(FLAG) and window.screen.openxsi_cache_object == obj
               for window in context.window_manager.windows):
            return {'FINISHED'}
        screen = open_properties(context, FLAG, 'Particle Cache Manager', 440, 315)
        if screen is None:
            return {'CANCELLED'}
        screen.openxsi_cache_object = obj
        screen.openxsi_cache_tab = 'READ'
        return {'FINISHED'}


class OPENXSI_PT_particle_cache(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Particle Cache Manager'

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(FLAG))

    def draw(self, context):
        screen = context.screen
        layout = self.layout
        obj = screen.openxsi_cache_object
        if obj is None:
            layout.label(text='Point cloud is unavailable')
            return
        layout.prop(screen, 'openxsi_cache_tab', expand=True)
        page = layout.box()
        page.label(text=obj.name, icon='OUTLINER_OB_POINTCLOUD')
        if screen.openxsi_cache_tab == 'SIMULATION':
            page.label(text=f'Start Frame  {particles.config(obj)["start"]}')
            page.label(text='Initial State Stored' if obj.get('particle_initial') else 'No Initial State')
            page.label(text='Snapshot Loaded' if obj.get('particle_cache_loaded') else 'Live Simulation')
        else:
            write = screen.openxsi_cache_tab == 'WRITE'
            page.label(text='OpenXSI JSON · Single Frame')
            page.operator_context = 'INVOKE_DEFAULT'
            page.operator('openxsi.particle_snapshot',
                          text='Save Snapshot…' if write else 'Load Snapshot…').write = write


def register(menu_system):
    bpy.types.Screen.openxsi_cache_object = bpy.props.PointerProperty(type=bpy.types.Object)
    bpy.types.Screen.openxsi_cache_tab = bpy.props.EnumProperty(items=(
        ('READ', 'Read', ''), ('WRITE', 'Write', ''), ('SIMULATION', 'Simulation', '')))
    for cls in (OPENXSI_OT_particle_initial_state, OPENXSI_OT_particle_snapshot,
                OPENXSI_OT_particle_cache_manager, OPENXSI_PT_particle_cache):
        bpy.utils.register_class(cls)
    for label, operator, props in (
        ('Set Initial State', 'particle_initial_state', {'remove': False}),
        ('Remove Initial State', 'particle_initial_state', {'remove': True}),
        ('Save Cache on Selection', 'particle_snapshot', {'write': True}),
        ('Load Cache from Selection', 'particle_snapshot', {'write': False}),
        ('Cache Manager...', 'particle_cache_manager', {}),
    ):
        menu_system.COMMANDS[PREFIX+label] = ('openxsi.'+operator, props)
