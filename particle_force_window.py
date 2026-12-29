"""Dedicated creation properties for the supported ICE particle forces."""
import bpy

import particle_workflows as particles
from creation_properties_window import open_properties


PREFIX = 'ICE/Particles/Force/Particles/'
FORCES = ('Gravity', 'Drag', 'Wind')
FLAG = 'openxsi_particle_force_window'


class ForceDraft(bpy.types.PropertyGroup):
    target: bpy.props.PointerProperty(type=bpy.types.Object)
    force: bpy.props.StringProperty()
    strength: bpy.props.FloatProperty(name='Strength', default=1, min=-10000, max=10000)
    direction: bpy.props.FloatVectorProperty(name='Direction', default=(0, 0, -1),
                                             min=-10000, max=10000)


class OPENXSI_OT_particle_force_window(bpy.types.Operator):
    bl_idname = 'openxsi.particle_force_window'
    bl_label = 'Particle Force Properties'

    force: bpy.props.EnumProperty(items=[(name, name, '') for name in FORCES])

    @classmethod
    def poll(cls, context):
        obj = particles.active(context)
        return bool(obj and context.mode == 'OBJECT' and not particles.config(obj).get('bullet'))

    def execute(self, context):
        obj = particles.active(context)
        if context.area is None:
            return {'CANCELLED'}
        screen = open_properties(context, FLAG, self.force + ' Force', 390, 315)
        if screen is None:
            return {'CANCELLED'}
        draft = screen.openxsi_force_draft
        draft.target = obj
        draft.force = self.force
        return {'FINISHED'}


class OPENXSI_OT_apply_particle_force(bpy.types.Operator):
    bl_idname = 'openxsi.apply_particle_force'
    bl_label = 'Add Particle Force'

    def execute(self, context):
        if not context.screen.get(FLAG):
            return {'CANCELLED'}
        draft = context.screen.openxsi_force_draft
        obj = draft.target
        if obj is None or obj.name not in context.scene.objects or draft.force not in FORCES:
            self.report({'WARNING'}, 'The original point cloud is unavailable')
            return {'CANCELLED'}
        with context.temp_override(object=obj, active_object=obj):
            result = bpy.ops.openxsi.particle_workflow('EXEC_DEFAULT', True, path=PREFIX+draft.force,
                                                       amount=draft.strength, vector=draft.direction)
        if result == {'FINISHED'}:
            self.report({'INFO'}, draft.force + ' added to ' + obj.name)
        return result


class OPENXSI_PT_particle_force(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Particle Force'

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(FLAG))

    def draw(self, context):
        draft = context.screen.openxsi_force_draft
        layout = self.layout
        if draft.target is None:
            layout.label(text='Point cloud is unavailable')
            return
        box = layout.box()
        box.label(text=draft.force + ' Force')
        box.use_property_split = True
        box.prop(draft, 'strength')
        if draft.force in {'Gravity', 'Wind'}:
            box.label(text='Direction (Blender Z Up)')
            row = box.row(align=True)
            row.use_property_split = False
            for index, axis in enumerate('XYZ'):
                row.prop(draft, 'direction', index=index, text=axis)
        layout.operator('openxsi.apply_particle_force', text='Add ' + draft.force)


def register(menu_system):
    for cls in (ForceDraft, OPENXSI_OT_particle_force_window,
                OPENXSI_OT_apply_particle_force, OPENXSI_PT_particle_force):
        bpy.utils.register_class(cls)
    bpy.types.Screen.openxsi_force_draft = bpy.props.PointerProperty(type=ForceDraft)
    for force in FORCES:
        menu_system.COMMANDS[PREFIX+force] = (OPENXSI_OT_particle_force_window.bl_idname, {'force': force})
