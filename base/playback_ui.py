"""Compact XSI-inspired transport with real Blender timeline and transform keys."""
import bpy, bottom_strip
ORIGINAL=None

class OPENXSI_OT_transform_key(bpy.types.Operator):
    bl_idname='openxsi.transform_key';bl_label='Set Transform Key'
    bl_description='Key location, rotation and scale on selected objects at the current frame'
    bl_options={'UNDO'}
    remove:bpy.props.BoolProperty(default=False)
    @classmethod
    def poll(cls,context):return any(o.select_get() for o in context.view_layer.objects)
    def execute(self,context):
        count=0
        for obj in context.view_layer.objects:
            if not obj.select_get() or obj.library:continue
            rotation='rotation_quaternion' if obj.rotation_mode=='QUATERNION' else ('rotation_axis_angle' if obj.rotation_mode=='AXIS_ANGLE' else 'rotation_euler')
            for path in ['location',rotation,'scale']:
                if self.remove:
                    try:obj.keyframe_delete(data_path=path,frame=context.scene.frame_current)
                    except (RuntimeError,TypeError):pass
                else:obj.keyframe_insert(data_path=path,frame=context.scene.frame_current,group='Transform')
            count+=1
        if not count:return {'CANCELLED'}
        for area in context.screen.areas:area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_PT_playback(bpy.types.Panel):
    bl_label='Playback Options';bl_space_type='DOPESHEET_EDITOR';bl_region_type='HEADER'
    def draw(self,context):
        layout=self.layout;scene=context.scene
        layout.prop(scene.render,'fps',text='Frames per second')
        layout.prop(scene.render,'fps_base',text='FPS base')
        layout.prop(scene,'sync_mode',text='Sync')
        layout.prop(scene,'use_preview_range',text='Preview range')
        if scene.use_preview_range:
            layout.prop(scene,'frame_preview_start',text='Start');layout.prop(scene,'frame_preview_end',text='End')
        layout.prop(scene.tool_settings,'use_keyframe_insert_auto',text='Auto Key')
        layout.label(text='Set Key inserts object transform keys')
        op=layout.operator('openxsi.transform_key',text='Remove Transform Key');op.remove=True

def draw(self,context):
    if context.space_data.mode!='TIMELINE':return ORIGINAL(self,context)
    layout=self.layout;scene=context.scene
    layout.menu('OPENXSI_MT_view',text='Timeline')
    layout.popover(panel='OPENXSI_PT_playback',text='Playback')
    row=layout.row(align=True)
    row.prop(scene,'frame_start',text='Start');row.prop(scene,'frame_end',text='End')
    layout.separator_spacer()
    row=layout.row(align=True)
    row.operator('screen.frame_jump',text='',icon='REW').end=False
    row.operator('screen.keyframe_jump',text='',icon='PREV_KEYFRAME').next=False
    row.operator('screen.animation_play',text='',icon='PLAY_REVERSE').reverse=True
    if context.screen.is_animation_playing:row.operator('screen.animation_cancel',text='',icon='PAUSE').restore_frame=False
    else:row.operator('screen.animation_play',text='',icon='PLAY')
    row.operator('screen.keyframe_jump',text='',icon='NEXT_KEYFRAME').next=True
    row.operator('screen.frame_jump',text='',icon='FF').end=True
    layout.prop(scene,'frame_current',text='Frame')
    layout.separator_spacer()
    row=layout.row(align=True)
    row.prop(scene.tool_settings,'use_keyframe_insert_auto',text='Auto Key',toggle=True)
    row.operator('openxsi.transform_key',text='Set Key',icon='KEY_HLT')
    layout.operator('wm.search_menu',text='Command Search',icon='VIEWZOOM')

CLASSES=[OPENXSI_OT_transform_key,OPENXSI_PT_playback]
def register():
    global ORIGINAL
    for cls in CLASSES:bpy.utils.register_class(cls)
    cls=bpy.types.DOPESHEET_HT_header;ORIGINAL=cls.draw;cls.draw=draw
    bottom_strip.register()

def unregister():
    global ORIGINAL
    bottom_strip.unregister()
    if ORIGINAL:bpy.types.DOPESHEET_HT_header.draw=ORIGINAL;ORIGINAL=None
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
