"""Softimage-identical Playback Menu & persistent Application : Play Control window for OpenXSI 0.647."""
import bpy
from creation_properties_window import open_properties

FLAG = 'openxsi_play_control_window'

_PRESET_RATES = {
    'FILM_24': (24, 1.0, 24.0),
    'PAL_25': (25, 1.0, 25.0),
    'NTSC_2997': (30, 1.001, 29.97),
    'FPS_30': (30, 1.0, 30.0),
    'FPS_50': (50, 1.0, 50.0),
    'FPS_60': (60, 1.0, 60.0),
}

_GUARD = False

def _current_fps(scene):
    base = scene.render.fps_base or 1.0
    return float(scene.render.fps) / float(base)

def _sync_props_from_scene(sc):
    global _GUARD
    if _GUARD:
        return
    _GUARD = True
    try:
        fps = _current_fps(sc)
        sc.openxsi_custom_fps = round(fps, 3)
        if abs(fps - 24.0) < 0.01:
            sc.openxsi_fps_format = 'FILM_24'
        elif abs(fps - 25.0) < 0.01:
            sc.openxsi_fps_format = 'PAL_25'
        elif abs(fps - 29.97) < 0.02:
            sc.openxsi_fps_format = 'NTSC_2997'
        elif abs(fps - 30.0) < 0.01:
            sc.openxsi_fps_format = 'FPS_30'
        elif abs(fps - 50.0) < 0.01:
            sc.openxsi_fps_format = 'FPS_50'
        elif abs(fps - 60.0) < 0.01:
            sc.openxsi_fps_format = 'FPS_60'
        else:
            sc.openxsi_fps_format = 'CUSTOM'
        sc.openxsi_key_frame = sc.frame_current
        if sc.openxsi_global_out <= sc.openxsi_global_in:
            sc.openxsi_global_in = sc.frame_start
            sc.openxsi_global_out = sc.frame_end
    finally:
        _GUARD = False

def _apply_fps_with_retime(scene, new_fps, new_int_fps, new_base):
    old_fps = _current_fps(scene)
    if old_fps <= 0.0 or new_fps <= 0.0:
        return
    retime_mode = getattr(scene, 'openxsi_fcurve_retime_mode', 'SECONDS')
    scene.render.fps = max(1, int(round(new_int_fps)))
    scene.render.fps_base = float(new_base)

    if retime_mode == 'SECONDS' and abs(new_fps - old_fps) > 1e-4:
        ratio = new_fps / old_fps
        scene.frame_start = max(0, int(round(scene.frame_start * ratio)))
        scene.frame_end = max(scene.frame_start + 1, int(round(scene.frame_end * ratio)))
        scene.frame_current = int(round(scene.frame_current * ratio))
        if scene.use_preview_range:
            scene.frame_preview_start = int(round(scene.frame_preview_start * ratio))
            scene.frame_preview_end = max(scene.frame_preview_start + 1, int(round(scene.frame_preview_end * ratio)))
        for action in bpy.data.actions:
            fcurves = getattr(action, 'fcurves', None)
            if fcurves is None and hasattr(action, 'layers'):
                for layer in action.layers:
                    for strip in getattr(layer, 'strips', []):
                        for bag in getattr(strip, 'channelbags', []):
                            for fc in getattr(bag, 'fcurves', []):
                                for kp in fc.keyframe_points:
                                    kp.co.x *= ratio
                                    kp.handle_left.x *= ratio
                                    kp.handle_right.x *= ratio
                                fc.update()
            elif fcurves is not None:
                for fc in fcurves:
                    for kp in fc.keyframe_points:
                        kp.co.x *= ratio
                        kp.handle_left.x *= ratio
                        kp.handle_right.x *= ratio
                    fc.update()

def _on_format_update(self, context):
    global _GUARD
    if _GUARD:
        return
    _GUARD = True
    try:
        fmt = self.openxsi_fps_format
        if fmt in _PRESET_RATES:
            int_fps, base, exact_fps = _PRESET_RATES[fmt]
            self.openxsi_custom_fps = exact_fps
            _apply_fps_with_retime(self, exact_fps, int_fps, base)
    finally:
        _GUARD = False

def _on_custom_fps_update(self, context):
    global _GUARD
    if _GUARD:
        return
    _GUARD = True
    try:
        val = max(1.0, float(self.openxsi_custom_fps))
        if abs(val - 29.97) < 0.01:
            int_fps, base = 30, 1.001
            self.openxsi_fps_format = 'NTSC_2997'
        elif abs(val - round(val)) < 1e-4:
            int_fps, base = int(round(val)), 1.0
            matched = 'CUSTOM'
            for k, (pf, pb, _) in _PRESET_RATES.items():
                if pf == int_fps and pb == 1.0:
                    matched = k
                    break
            self.openxsi_fps_format = matched
        else:
            int_fps, base = int(round(val)), round(val) / val
            self.openxsi_fps_format = 'CUSTOM'
        _apply_fps_with_retime(self, val, int_fps, base)
    finally:
        _GUARD = False

def _on_key_frame_update(self, context):
    global _GUARD
    if _GUARD:
        return
    _GUARD = True
    try:
        self.frame_set(self.openxsi_key_frame)
    finally:
        _GUARD = False

def _on_global_range_update(self, context):
    if not self.use_preview_range:
        self.frame_start = self.openxsi_global_in
        self.frame_end = max(self.openxsi_global_in + 1, self.openxsi_global_out)

class OPENXSI_OT_playback_set_mode(bpy.types.Operator):
    bl_idname = 'openxsi.playback_set_mode'
    bl_label = 'Set Playback Mode'
    mode: bpy.props.StringProperty(default='NONE')
    scale_pct: bpy.props.IntProperty(default=100)

    def execute(self, context):
        sc = context.scene
        sc.sync_mode = self.mode
        sc.openxsi_realtime_scale = self.scale_pct
        return {'FINISHED'}

class OPENXSI_MT_playback_menu(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_playback_menu'
    bl_label = 'Playback'

    def draw(self, context):
        sc = context.scene
        layout = self.layout
        sync = sc.sync_mode
        pct = getattr(sc, 'openxsi_realtime_scale', 100)

        op = layout.operator('openxsi.playback_set_mode', text='Play All Frames',
                             icon='CHECKMARK' if sync == 'NONE' else 'BLANK1')
        op.mode = 'NONE'
        op.scale_pct = 100

        for label, s_pct in (
            ('Real-Time Playback', 100),
            ('Real-Time Playback (75%)', 75),
            ('Real-Time Playback (50%)', 50),
            ('Real-Time Playback (25%)', 25),
        ):
            is_chk = (sync == 'FRAME_DROP' and pct == s_pct)
            op = layout.operator('openxsi.playback_set_mode', text=label,
                                 icon='CHECKMARK' if is_chk else 'BLANK1')
            op.mode = 'FRAME_DROP'
            op.scale_pct = s_pct

        layout.separator()
        layout.operator('openxsi.play_control', text='Playback Options...')
        layout.operator('openxsi.play_control_audio', text='Playback/Audio Preferences...', icon='SPEAKER')
        layout.separator()
        op_f = layout.operator('screen.frame_jump', text='First Frame')
        op_f.end = False
        op_l = layout.operator('screen.frame_jump', text='Last Frame')
        op_l.end = True
        op_p = layout.operator('screen.frame_offset', text='Previous Frame')
        op_p.delta = -1
        op_n = layout.operator('screen.frame_offset', text='Next Frame')
        op_n.delta = 1
        layout.separator()
        layout.operator('openxsi.viewport_start_capture', text='Flipbook...')

class OPENXSI_OT_play_control_key_jump(bpy.types.Operator):
    bl_idname = 'openxsi.play_control_key_jump'
    bl_label = 'Jump Keyframe'
    next: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        try:
            bpy.ops.screen.keyframe_jump(next=self.next)
        except Exception:
            pass
        context.scene.openxsi_key_frame = context.scene.frame_current
        return {'FINISHED'}

class OPENXSI_OT_play_control(bpy.types.Operator):
    bl_idname = 'openxsi.play_control'
    bl_label = 'Application : Play Control'
    bl_description = 'Open persistent Softimage Play Control window'

    def execute(self, context):
        _sync_props_from_scene(context.scene)
        if not bpy.app.background:
            try:
                import softimage_submenus
                tab = getattr(context.scene, 'openxsi_play_control_tab', 'OPTIONS')
                if softimage_submenus.open_play_control_ppg(context, tab) == {'FINISHED'}:
                    return {'FINISHED'}
            except Exception:
                pass
        for win in context.window_manager.windows:
            if win.screen.get(FLAG):
                win.screen.areas[0].tag_redraw()
                return {'FINISHED'}
        open_properties(context, FLAG, 'Application : Play Control', 390, 560)
        return {'FINISHED'}

class OPENXSI_OT_play_control_audio(bpy.types.Operator):
    bl_idname = 'openxsi.play_control_audio'
    bl_label = 'Playback/Audio Preferences'

    def execute(self, context):
        context.scene.openxsi_play_control_tab = 'UPDATE'
        return bpy.ops.openxsi.play_control()

class OPENXSI_PT_play_control(bpy.types.Panel):
    bl_label = 'Play Control'
    bl_idname = 'OPENXSI_PT_play_control'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(FLAG))

    def draw(self, context):
        sc = context.scene
        layout = self.layout

        hdr = layout.row(align=True)
        hdr.label(text='Play Control', icon='PLAY')
        tabs = layout.row(align=True)
        tabs.prop(sc, 'openxsi_play_control_tab', expand=True)

        tab = sc.openxsi_play_control_tab
        if tab == 'OPTIONS':
            outer = layout.box()
            outer.label(text='Scene Time')
            timing = outer.box()
            timing.label(text='Timing')
            split = timing.split(factor=0.5)

            col_l = split.column(align=True)
            col_l.prop(sc, 'frame_start', text='Frame In')
            col_l.prop(sc, 'frame_end', text='Frame Out')
            col_l.prop(sc, 'frame_current', text='Curr. Frame')
            kr = col_l.row(align=True)
            kr.prop(sc, 'openxsi_key_frame', text='Key Frame')
            op_p = kr.operator('openxsi.play_control_key_jump', text='', icon='PREV_KEYFRAME')
            op_p.next = False
            op_n = kr.operator('openxsi.play_control_key_jump', text='', icon='NEXT_KEYFRAME')
            op_n.next = True

            col_r = split.column(align=True)
            col_r.prop(sc, 'openxsi_global_in', text='Global In')
            col_r.prop(sc, 'openxsi_global_out', text='Global Out')
            sub_loop = col_r.column(align=True)
            sub_loop.enabled = sc.use_preview_range
            sub_loop.prop(sc, 'frame_preview_start', text='Loop In')
            sub_loop.prop(sc, 'frame_preview_end', text='Loop Out')
            col_r.prop(sc, 'use_preview_range', text='Loop')

            prec = layout.box()
            prec.label(text='Precision')
            prec.prop(sc, 'frame_step', text='Frame Step')
            prec.prop(sc, 'openxsi_fps_format', text='Format')
            prec.prop(sc, 'openxsi_custom_fps', text='Frame Rate')

            retime = layout.box()
            retime.label(text='Fr. Rate change: keep Fcurve timings fixed..')
            retime.prop(sc, 'openxsi_fcurve_retime_mode', expand=True)

        elif tab == 'SEQUENCER':
            seq = layout.box()
            seq.label(text='Sequencer Timing')
            seq.prop(sc, 'use_preview_range', text='Use Preview / Subrange')
            seq.prop(sc, 'frame_preview_start', text='Sequencer In')
            seq.prop(sc, 'frame_preview_end', text='Sequencer Out')
            seq.prop(sc, 'openxsi_seq_time_scale', text='Time Scale')

        else:
            upd = layout.box()
            upd.label(text='Playback & Evaluation')
            upd.prop(sc, 'sync_mode', text='Play Mode')
            upd.prop(sc, 'use_audio', text='Enable Audio Playback')
            upd.prop(sc.tool_settings, 'use_keyframe_insert_auto', text='Auto Key')

def open_playback_menu_deferred():
    def _show():
        try:
            bpy.ops.wm.call_menu(name='OPENXSI_MT_playback_menu')
        except Exception:
            pass
        return None
    bpy.app.timers.register(_show, first_interval=0.01)

_CLASSES = (
    OPENXSI_OT_playback_set_mode,
    OPENXSI_MT_playback_menu,
    OPENXSI_OT_play_control_key_jump,
    OPENXSI_OT_play_control,
    OPENXSI_OT_play_control_audio,
    OPENXSI_PT_play_control,
)

@bpy.app.handlers.persistent
def _playback_loop_guard(scene):
    """Stop playback at end frame when Softimage Loop toggle is OFF."""
    if getattr(scene, 'openxsi_playback_loop', True):
        return
    wm = getattr(bpy.context, 'window_manager', None)
    if not wm:
        return
    end_f = scene.frame_preview_end if scene.use_preview_range else scene.frame_end
    if scene.frame_current >= end_f:
        for win in wm.windows:
            if win.screen and win.screen.is_animation_playing:
                try:
                    with bpy.context.temp_override(window=win, screen=win.screen):
                        bpy.ops.screen.animation_cancel(restore_frame=False)
                except Exception:
                    pass


def register():
    bpy.types.Scene.openxsi_playback_loop = bpy.props.BoolProperty(
        name='Loop Playback',
        description='Loop playback continuously over the active range (disable for Play Once)',
        default=True,
    )
    if _playback_loop_guard not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_playback_loop_guard)
    bpy.types.Scene.openxsi_play_control_tab = bpy.props.EnumProperty(
        name='Play Control Tab',
        items=[
            ('OPTIONS', 'Options', 'Scene Time, Precision, and Frame Rate'),
            ('SEQUENCER', 'Sequencer', 'Sequencer playback range and time scale'),
            ('UPDATE', 'Update', 'Playback sync mode and evaluation update options'),
        ],
        default='OPTIONS',
    )
    bpy.types.Scene.openxsi_global_in = bpy.props.IntProperty(name='Global In', default=1, update=_on_global_range_update)
    bpy.types.Scene.openxsi_global_out = bpy.props.IntProperty(name='Global Out', default=600, update=_on_global_range_update)
    bpy.types.Scene.openxsi_key_frame = bpy.props.IntProperty(name='Key Frame', default=1, update=_on_key_frame_update)
    bpy.types.Scene.openxsi_fps_format = bpy.props.EnumProperty(
        name='Format',
        items=[
            ('FILM_24', 'Film (24 fps)', '24 frames per second'),
            ('PAL_25', 'PAL (25 fps)', '25 frames per second'),
            ('NTSC_2997', 'NTSC (29.97 fps)', '29.97 frames per second'),
            ('FPS_30', '30 fps', '30 frames per second'),
            ('FPS_50', '50 fps', '50 frames per second'),
            ('FPS_60', '60 fps', '60 frames per second'),
            ('CUSTOM', 'Custom framerate', 'Custom frame rate'),
        ],
        default='FPS_30',
        update=_on_format_update,
    )
    bpy.types.Scene.openxsi_custom_fps = bpy.props.FloatProperty(
        name='Frame Rate', default=30.0, min=1.0, max=240.0, precision=2, update=_on_custom_fps_update
    )
    bpy.types.Scene.openxsi_fcurve_retime_mode = bpy.props.EnumProperty(
        name='Fcurve Retime Mode',
        items=[
            ('SECONDS', '..in Seconds (key values in frame will change)', 'Keep wall-clock timing fixed in seconds'),
            ('FRAMES', '..in Frames (fcurves scaled to compensate)', 'Keep keyframe numbers fixed in frames'),
        ],
        default='SECONDS',
    )
    bpy.types.Scene.openxsi_seq_time_scale = bpy.props.FloatProperty(name='Time Scale', default=1.0, min=0.01, max=100.0, precision=3)
    bpy.types.Scene.openxsi_realtime_scale = bpy.props.IntProperty(name='Real-Time Scale', default=100)
    for cls in _CLASSES:
        bpy.utils.register_class(cls)

def unregister():
    if _playback_loop_guard in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_playback_loop_guard)
    if hasattr(bpy.types.Scene, 'openxsi_playback_loop'):
        del bpy.types.Scene.openxsi_playback_loop
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
