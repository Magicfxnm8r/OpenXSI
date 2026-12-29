"""Softimage-identical Capture Viewport Dialog Box (flip26.htm) for OpenXSI 0.647."""
import os
import bpy

_LAST_SEQ = [1, 100]

def _default_output_path(scene):
    base_dir = bpy.path.abspath(scene.render.filepath) if scene.render.filepath else ""
    if not base_dir or base_dir.startswith("/tmp") or base_dir.startswith("C:\\tmp"):
        desktop = os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")
        if not os.path.isdir(desktop):
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        base_dir = desktop if os.path.isdir(desktop) else os.path.expanduser("~")
    else:
        base_dir = os.path.dirname(base_dir) if os.path.splitext(base_dir)[1] else base_dir
    os.makedirs(base_dir, exist_ok=True)
    return os.path.join(base_dir, "Capture.mp4")

def _even_dim(val):
    v = max(2, int(round(val)))
    return v + (v % 2)

class OPENXSI_OT_viewport_start_capture(bpy.types.Operator):
    bl_idname = 'openxsi.viewport_start_capture'
    bl_label = 'Capture Viewport'
    bl_description = 'Capture animation in the active viewport (Softimage Flipbook)'

    filepath: bpy.props.StringProperty(name='Output Filename', subtype='FILE_PATH', default='')
    format_mode: bpy.props.EnumProperty(
        name='Format',
        items=[
            ('MP4', 'MP4 (*.mp4)', 'MPEG-4 H.264 Movie'),
            ('AVI', 'AVI (*.avi)', 'AVI H.264 Movie'),
            ('PNG', 'PNG (*.png)', 'PNG Image Sequence'),
            ('JPEG', 'JPEG (*.jpg)', 'JPEG Image Sequence'),
        ],
        default='MP4',
    )
    codec_mode: bpy.props.EnumProperty(
        name='Codec',
        items=[
            ('H264', 'H.264 (High Quality)', 'H.264 / AVC video codec'),
            ('MPEG4', 'MPEG-4', 'Standard MPEG-4 codec'),
        ],
        default='H264',
    )
    padding: bpy.props.StringProperty(name='Padding', default='(fn).#(ext)')
    image_width: bpy.props.IntProperty(name='Image Size X', default=1280, min=64, max=7680)
    image_height: bpy.props.IntProperty(name='Image Size Y', default=720, min=64, max=4320)
    scale_mode: bpy.props.EnumProperty(
        name='Scale',
        items=[
            ('100', '1', 'Full size (1/1)'),
            ('50', '1/2', 'Half size (1/2)'),
            ('25', '1/4', 'Quarter size (1/4)'),
            ('12', '1/8', 'Eighth size (1/8)'),
        ],
        default='100',
    )
    pixel_ratio: bpy.props.FloatProperty(name='Pixel Ratio', default=1.0, min=0.1, max=4.0, precision=3)
    user_pixel_ratio: bpy.props.BoolProperty(name='User Pixel Ratio', default=False)
    record_audio: bpy.props.BoolProperty(name='Record Audio Track', default=False)
    frame_from: bpy.props.IntProperty(name='From', default=1)
    frame_to: bpy.props.IntProperty(name='To', default=100)
    remember_last_seq: bpy.props.BoolProperty(name='Remember Last Sequence', default=False)
    return_to_frame: bpy.props.BoolProperty(name='Return to Current Frame When Done', default=True)
    launch_flipbook: bpy.props.BoolProperty(name='Launch Flipbook When Done', default=False)
    play_native: bpy.props.BoolProperty(name='Play Videos With Native Players', default=True)
    opengl_aa: bpy.props.BoolProperty(name='OpenGL Anti-Aliasing (multi-pass)', default=True)
    show_overlays: bpy.props.BoolProperty(name='Show Viewport Overlays / HUD', default=False)
    frame_rate: bpy.props.FloatProperty(name='Frame Rate', default=30.0, min=1.0, max=240.0, precision=2)

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D')

    def invoke(self, context, event):
        scene = context.scene
        if not self.filepath:
            self.filepath = _default_output_path(scene)
        self.image_width = scene.render.resolution_x
        self.image_height = scene.render.resolution_y
        base = scene.render.fps_base or 1.0
        self.frame_rate = round(float(scene.render.fps) / float(base), 2)
        if self.remember_last_seq:
            self.frame_from, self.frame_to = _LAST_SEQ
        else:
            self.frame_from = scene.frame_start
            self.frame_to = scene.frame_end
        return __import__('generic_ppg').open_operator_ppg(context, self, width=460)

    def draw(self, context):
        layout = self.layout
        layout.label(text='Output Filename')
        layout.prop(self, 'filepath', text='')

        row = layout.row(align=True)
        row.prop(self, 'format_mode', text='Format')
        row.prop(self, 'codec_mode', text='Codec')
        row.prop(self, 'padding', text='Padding')

        pic = layout.box()
        pic.label(text='Picture Settings')
        r1 = pic.row(align=True)
        r1.label(text='Image Size')
        r1.prop(self, 'image_width', text='')
        r1.label(text='x')
        r1.prop(self, 'image_height', text='')
        r1.prop(self, 'scale_mode', text='Scale')

        r2 = pic.row(align=True)
        sub = r2.row(align=True)
        sub.enabled = self.user_pixel_ratio
        sub.prop(self, 'pixel_ratio', text='Pixel Ratio')
        r2.prop(self, 'user_pixel_ratio')
        pic.prop(self, 'record_audio')

        seq = layout.box()
        seq.label(text='Sequence')
        sr = seq.row(align=True)
        sr.prop(self, 'frame_from', text='From')
        sr.prop(self, 'frame_to', text='To')
        seq.prop(self, 'remember_last_seq')

        bot = layout.split(factor=0.62)
        col_l = bot.column(align=True)
        col_l.prop(self, 'return_to_frame')
        col_l.prop(self, 'launch_flipbook')
        col_l.prop(self, 'play_native')
        col_l.prop(self, 'opengl_aa')
        col_l.prop(self, 'show_overlays')
        col_r = bot.column(align=True)
        col_r.prop(self, 'frame_rate', text='Frame Rate:')

    def execute(self, context):
        global _LAST_SEQ
        scene = context.scene
        render = scene.render
        space = context.space_data
        _LAST_SEQ = [self.frame_from, self.frame_to]

        raw_path = bpy.path.abspath(self.filepath) or _default_output_path(scene)
        base_no_ext, _ = os.path.splitext(raw_path)
        os.makedirs(os.path.dirname(base_no_ext) or ".", exist_ok=True)

        prev = (
            render.filepath, render.image_settings.media_type, render.image_settings.file_format,
            render.ffmpeg.format, render.ffmpeg.codec, render.ffmpeg.audio_codec,
            render.resolution_x, render.resolution_y, render.resolution_percentage,
            render.fps, render.fps_base, scene.frame_start, scene.frame_end, scene.frame_current,
            space.overlay.show_overlays if space else True,
        )
        try:
            scene.frame_start = self.frame_from
            scene.frame_end = max(self.frame_from, self.frame_to)
            scale_factor = int(self.scale_mode) / 100.0
            render.resolution_x = _even_dim(self.image_width * scale_factor)
            render.resolution_y = _even_dim(self.image_height * scale_factor)
            render.resolution_percentage = 100

            fps_val = max(1.0, float(self.frame_rate))
            if abs(fps_val - 29.97) < 0.02:
                render.fps, render.fps_base = 30, 1.001
            elif abs(fps_val - round(fps_val)) < 1e-4:
                render.fps, render.fps_base = int(round(fps_val)), 1.0
            else:
                render.fps, render.fps_base = int(round(fps_val)), round(fps_val) / fps_val

            if space:
                space.overlay.show_overlays = bool(self.show_overlays)

            if self.format_mode in ('MP4', 'AVI'):
                ext = '.mp4' if self.format_mode == 'MP4' else '.avi'
                out_path = base_no_ext + ext
                render.filepath = out_path
                render.image_settings.media_type = 'VIDEO'
                render.ffmpeg.format = 'MPEG4' if self.format_mode == 'MP4' else 'AVI'
                render.ffmpeg.codec = self.codec_mode
                render.ffmpeg.audio_codec = 'AAC' if self.record_audio else 'NONE'
            else:
                out_path = base_no_ext + '.'
                render.filepath = out_path
                render.image_settings.media_type = 'IMAGE'
                render.image_settings.file_format = self.format_mode

            bpy.ops.render.opengl(animation=True, view_context=True)
            final_file = out_path if self.format_mode in ('MP4', 'AVI') else render.frame_path(frame=self.frame_from)
            self.report({'INFO'}, f'Capture Viewport finished: {final_file}')
            if self.launch_flipbook:
                bpy.ops.render.play_rendered_anim()
            elif self.play_native and os.path.exists(final_file):
                os.startfile(final_file)
        finally:
            (
                render.filepath, render.image_settings.media_type, render.image_settings.file_format,
                render.ffmpeg.format, render.ffmpeg.codec, render.ffmpeg.audio_codec,
                render.resolution_x, render.resolution_y, render.resolution_percentage,
                render.fps, render.fps_base, scene.frame_start, scene.frame_end, orig_frame, orig_overlays,
            ) = prev
            if space:
                space.overlay.show_overlays = orig_overlays
            if self.return_to_frame:
                scene.frame_set(orig_frame)
        return {'FINISHED'}

def register():
    bpy.utils.register_class(OPENXSI_OT_viewport_start_capture)

def unregister():
    bpy.utils.unregister_class(OPENXSI_OT_viewport_start_capture)
