"""Independent viewport rotoscope: Camera background images (behind 3D) + Ortho/User overlay."""
from pathlib import Path
import bpy
import layout_state
from bpy.app.handlers import persistent

SPACE_KEYS = {}
DRAW_HANDLE = None
SHADER = None
VIDEO_EXTS = {'.mov', '.mp4', '.avi', '.mkv', '.webm', '.mpg', '.mpeg', '.wmv'}


def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def changed(self, context):
    redraw()


class OPENXSI_PG_rotoscope(bpy.types.PropertyGroup):
    key: bpy.props.StringProperty()
    image: bpy.props.PointerProperty(type=bpy.types.Image, update=changed)
    enabled: bpy.props.BoolProperty(name='Rotoscope', default=True, update=changed)
    opacity: bpy.props.FloatProperty(name='Opacity', default=.35, min=0, max=1, subtype='FACTOR', update=changed)
    scale: bpy.props.FloatProperty(name='Size', default=.8, min=.01, max=10, update=changed)
    offset: bpy.props.FloatVectorProperty(name='Position', size=2, default=(0, 0), soft_min=-1, soft_max=1, update=changed)
    flip_x: bpy.props.BoolProperty(name='Flip Horizontal', update=changed)
    flip_y: bpy.props.BoolProperty(name='Flip Vertical', update=changed)


def viewport_key(context):
    win, area, space = _resolve_roto_context(context)
    if not space or not area or space.type != 'VIEW_3D' or layout_state.is_toolbar(area):
        return None
    pointer = space.as_pointer()
    if pointer not in SPACE_KEYS:
        views = sorted(layout_state.views(win.screen), key=lambda a: (-a.y, a.x))
        for index, v_area in enumerate(views):
            ptr = v_area.spaces.active.as_pointer()
            SPACE_KEYS.setdefault(ptr, f'{win.workspace.name}/{win.screen.name}/view-{index + 1}')
    return SPACE_KEYS.get(pointer)


ROTO_WINDOW_FLAG = 'openxsi_camera_roto_window'
ROTO_TARGET = {}  # {'screen_ptr': ..., 'area_ptr': ..., 'space_ptr': ...}


def _resolve_roto_context(context):
    """Find the originating VIEW_3D (when called from the floating PPG) or current VIEW_3D."""
    if context.area and context.area.type == 'VIEW_3D' and context.space_data:
        return context.window, context.area, context.space_data
    for win in bpy.context.window_manager.windows:
        if win.screen is None:
            continue
        if ROTO_TARGET.get('screen_ptr') and win.screen.as_pointer() != ROTO_TARGET['screen_ptr']:
            continue
        for area in win.screen.areas:
            if area.type == 'VIEW_3D' and area.spaces.active.as_pointer() == ROTO_TARGET.get('space_ptr'):
                return win, area, area.spaces.active
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D' and not layout_state.is_toolbar(area):
                return win, area, area.spaces.active
    return None, None, None


def active_camera(context):
    _, _, space = _resolve_roto_context(context)
    if not space or space.type != 'VIEW_3D':
        return None
    r3d = space.region_3d
    if r3d and r3d.view_perspective == 'CAMERA':
        cam = space.camera if space.use_local_camera else context.scene.camera
        if cam and cam.type == 'CAMERA':
            return cam
    return None


def settings(scene, key, create=False):
    if key is None:
        return None
    for item in scene.openxsi_rotoscopes:
        if item.key == key:
            return item
    if create:
        item = scene.openxsi_rotoscopes.add()
        item.key = key
        return item
    return None


def is_enabled(context):
    """Return True if the active viewport has a visible rotoscope image."""
    cam = active_camera(context)
    if cam is not None:
        data = cam.data
        return bool(
            data.show_background_images
            and any(bg.show_background_image and bg.image is not None for bg in data.background_images)
        )
    item = settings(context.scene, viewport_key(context))
    return bool(item and item.enabled and item.image)


def has_image(context):
    cam = active_camera(context)
    if cam is not None:
        return any(bg.image is not None for bg in cam.data.background_images)
    item = settings(context.scene, viewport_key(context))
    return bool(item and item.image)


def camera_bg(cam, create=False):
    data = cam.data
    bg = next((b for b in data.background_images if b.image is not None), None)
    if bg is None and data.background_images:
        bg = data.background_images[0]
    if bg is None and create:
        bg = data.background_images.new()
        bg.source = 'IMAGE'
        bg.display_depth = 'BACK'
        bg.frame_method = 'FIT'
        bg.alpha = 1.0
        bg.scale = 1.0
    return bg


def apply_camera_image(cam, filepath, *, enabled=True, alpha=1.0, scale=1.0, frame_method='FIT', pack_still=True):
    """Attach an image or movie clip as a camera background image behind 3D geometry."""
    import tempfile
    path = Path(filepath)
    image = bpy.data.images.load(str(path), check_existing=True)
    ext = path.suffix.lower()
    is_movie = ext in VIDEO_EXTS
    if is_movie:
        image.source = 'MOVIE'
    elif image.source != 'FILE' or min(image.size) <= 0:
        raise RuntimeError('Choose a readable still image or movie clip')
    else:
        if ext in {'.psd', '.tif', '.tiff', '.exr'} or (image.is_float and image.depth > 32):
            out_png = Path(tempfile.gettempdir()) / (path.stem + '_roto.png')
            # Blender 5.3 loads Photoshop PSD float pixels with sRGB values tagged as Linear Rec.709;
            # saving with Raw preserves exact sRGB bytes (matching Softimage) without double-gamma.
            save_vt = 'Raw' if ext == '.psd' else 'Standard'
            scene = bpy.context.scene
            prev = (
                scene.view_settings.view_transform,
                scene.view_settings.look,
                scene.view_settings.exposure,
                scene.view_settings.gamma,
                scene.render.image_settings.file_format,
                scene.render.image_settings.color_mode,
                scene.render.image_settings.color_depth,
            )
            try:
                has_alpha = False
                if image.channels >= 4:
                    import numpy as np
                    buf = np.empty(image.size[0] * image.size[1] * 4, dtype=np.float32)
                    image.pixels.foreach_get(buf)
                    has_alpha = bool(np.any(buf[3::4] < 0.999))
                scene.view_settings.view_transform = save_vt
                scene.view_settings.look = 'None'
                scene.view_settings.exposure = 0.0
                scene.view_settings.gamma = 1.0
                scene.render.image_settings.file_format = 'PNG'
                scene.render.image_settings.color_mode = 'RGBA' if has_alpha else 'RGB'
                scene.render.image_settings.color_depth = '8'
                image.save_render(str(out_png), scene=scene)
                if out_png.is_file() and out_png.stat().st_size > 0:
                    png_img = bpy.data.images.load(str(out_png), check_existing=False)
                    png_img.colorspace_settings.name = 'sRGB'
                    bpy.data.images.remove(image)
                    image = png_img
                    path = out_png
            except (OSError, RuntimeError):
                pass
            finally:
                (
                    scene.view_settings.view_transform,
                    scene.view_settings.look,
                    scene.view_settings.exposure,
                    scene.view_settings.gamma,
                    scene.render.image_settings.file_format,
                    scene.render.image_settings.color_mode,
                    scene.render.image_settings.color_depth,
                ) = prev
        if pack_still:
            try:
                image.pack()
            except RuntimeError:
                pass
    bg = camera_bg(cam, create=True)
    bg.source = 'IMAGE'
    bg.image = image
    bg.display_depth = 'BACK'
    bg.use_camera_clip = False
    bg.frame_method = frame_method
    bg.alpha = alpha
    bg.scale = scale
    bg.show_background_image = bool(enabled)
    cam.data.show_background_images = bool(enabled)
    cam['openxsi_rotoscope_source'] = str(path)
    return bg


def image_rect(width, height, image_width, image_height, scale, offset):
    if min(width, height, image_width, image_height) <= 0:
        return None
    ratio = min(width / image_width, height / image_height) * scale
    w, h = image_width * ratio, image_height * ratio
    cx, cy = width * (.5 + offset[0]), height * (.5 + offset[1])
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


def shader():
    global SHADER
    if SHADER is None:
        import gpu
        interface = gpu.types.GPUStageInterfaceInfo('openxsi_roto_interface')
        interface.smooth('VEC2', 'uv')
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', 'mvp')
        info.push_constant('FLOAT', 'opacity')
        info.push_constant('BOOL', 'display_srgb')
        info.sampler(0, 'FLOAT_2D', 'reference_image')
        info.vertex_in(0, 'VEC2', 'pos')
        info.vertex_in(1, 'VEC2', 'texCoord')
        info.vertex_out(interface)
        info.fragment_out(0, 'VEC4', 'fragColor')
        info.vertex_source('void main(){uv=texCoord;gl_Position=mvp*vec4(pos,0.0,1.0);}')
        info.fragment_source('''
            void main(){
                vec4 sampleColor=texture(reference_image,uv);
                vec3 rgb=sampleColor.rgb;
                if(display_srgb){
                    rgb=mix(12.92*rgb,1.055*pow(max(rgb,vec3(0.0)),vec3(1.0/2.4))-0.055,
                            greaterThan(rgb,vec3(0.0031308)));
                }
                fragColor=vec4(rgb,sampleColor.a*opacity);
            }''')
        SHADER = gpu.shader.create_from_info(info)
    return SHADER


def draw_image(image, rect, opacity, flip_x=False, flip_y=False):
    import gpu
    from gpu_extras.batch import batch_for_shader
    coords = [(0, 0), (1, 0), (1, 1), (0, 1)]
    coords = [(1 - u if flip_x else u, 1 - v if flip_y else v) for u, v in coords]
    program = shader()
    batch = batch_for_shader(program, 'TRIS', {'pos': rect, 'texCoord': coords}, indices=((0, 1, 2), (0, 2, 3)))
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        program.bind()
        program.uniform_float('mvp', gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix())
        program.uniform_float('opacity', opacity)
        program.uniform_bool('display_srgb', not image.colorspace_settings.is_data)
        program.uniform_sampler('reference_image', gpu.texture.from_image(image))
        batch.draw(program)
    finally:
        gpu.state.blend_set(blend)


def draw():
    context = bpy.context
    if context.screen and (context.screen.get(ROTO_WINDOW_FLAG) or context.screen.get('openxsi_camera_display_window') or context.screen.get('openxsi_ppg_title')):
        return
    # Camera views render rotoscopes natively behind 3D geometry via background_images.
    if active_camera(context) is not None:
        return
    if not context.scene.openxsi_rotoscopes:
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    item = settings(context.scene, viewport_key(context))
    if not item or not item.enabled or not item.image or item.opacity <= 0:
        return
    image = item.image
    width, height = image.size
    rect = image_rect(context.region.width, context.region.height, width, height, item.scale, item.offset)
    if rect:
        draw_image(image, rect, item.opacity, item.flip_x, item.flip_y)


class OPENXSI_OT_rotoscope_toggle(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscope_toggle'
    bl_label = 'Rotoscope'
    bl_description = 'Toggle the viewport rotoscope image (opens file browser if none is assigned)'
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        if has_image(context):
            return self.execute(context)
        return bpy.ops.openxsi.rotoscope_load('INVOKE_DEFAULT')

    def execute(self, context):
        cam = active_camera(context)
        if cam is not None:
            data = cam.data
            new_state = not (
                data.show_background_images
                and any(bg.show_background_image and bg.image is not None for bg in data.background_images)
            )
            data.show_background_images = new_state
            for bg in data.background_images:
                if bg.image is not None:
                    bg.show_background_image = new_state
            redraw()
            return {'FINISHED'}
        item = settings(context.scene, viewport_key(context))
        if item and item.image:
            item.enabled = not item.enabled
            redraw()
            return {'FINISHED'}
        self.report({'INFO'}, 'No rotoscope image assigned; use Rotoscopy Options... to load one')
        return {'CANCELLED'}


class OPENXSI_OT_rotoscope_load(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscope_load'
    bl_label = 'Load Rotoscope Image'
    bl_options = {'REGISTER', 'UNDO'}
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(
        default='*.png;*.jpg;*.jpeg;*.bmp;*.tga;*.tif;*.tiff;*.exr;*.mov;*.mp4;*.avi;*.mkv',
        options={'HIDDEN'},
    )
    viewport: bpy.props.StringProperty(options={'HIDDEN'})

    def invoke(self, context, event):
        self.viewport = viewport_key(context) or ''
        if not self.viewport and active_camera(context) is None:
            return {'CANCELLED'}
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        cam = active_camera(context)
        if cam is not None:
            try:
                apply_camera_image(cam, path, enabled=True, alpha=1.0, scale=1.0, frame_method='FIT')
            except (RuntimeError, OSError) as error:
                self.report({'ERROR'}, str(error))
                return {'CANCELLED'}
            redraw()
            return {'FINISHED'}
        key = self.viewport or viewport_key(context)
        if not key:
            self.report({'ERROR'}, 'Choose a 3D viewport first')
            return {'CANCELLED'}
        try:
            image = bpy.data.images.load(path, check_existing=True)
            if image.source != 'FILE' or min(image.size) <= 0:
                self.report({'ERROR'}, 'Choose a readable still image')
                return {'CANCELLED'}
            image.pack()
        except (RuntimeError, OSError) as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        item = settings(context.scene, key, True)
        item.image = image
        item.enabled = True
        redraw()
        return {'FINISHED'}


class OPENXSI_OT_rotoscope_clear(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscope_clear'
    bl_label = 'Clear Viewport Image'
    bl_description = 'Detach the rotoscope image from this camera/viewport'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cam = active_camera(context)
        if cam is not None:
            bg = camera_bg(cam, create=False)
            if bg is not None:
                cam.data.background_images.remove(bg)
            if not cam.data.background_images:
                cam.data.show_background_images = False
            cam.pop('openxsi_rotoscope_source', None)
            redraw()
            return {'FINISHED'}
        item = settings(context.scene, viewport_key(context))
        if item:
            item.image = None
        redraw()
        return {'FINISHED'}


class OPENXSI_OT_rotoscope_reset(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscope_reset'
    bl_label = 'Reset Image Placement'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        cam = active_camera(context)
        if cam is not None:
            bg = camera_bg(cam, create=False)
            if bg is not None:
                bg.scale = 1.0
                bg.offset = (0.0, 0.0)
                bg.rotation = 0.0
                bg.use_flip_x = False
                bg.use_flip_y = False
                bg.frame_method = 'FIT'
                bg.display_depth = 'BACK'
                bg.alpha = 1.0
            redraw()
            return {'FINISHED'}
        item = settings(context.scene, viewport_key(context))
        if item:
            item.scale = .8
            item.offset = (0, 0)
            item.flip_x = False
            item.flip_y = False
        redraw()
        return {'FINISHED'}


def controls(layout, context):
    cam = active_camera(context)
    if cam is not None:
        data = cam.data
        bg = camera_bg(cam, create=False)
        layout.label(text=f'Camera Rotoscopy: {cam.name}', icon='CAMERA_DATA')
        layout.operator('openxsi.rotoscope_load', text='Load / Replace Image...', icon='FILE_IMAGE')
        if bg is not None and bg.image is not None:
            layout.prop(data, 'show_background_images', text='Enable Rotoscope')
            w, h = tuple(bg.image.size)
            res = f' ({w} x {h})' if w > 0 and h > 0 else ''
            layout.label(text=f'{bg.image.name}{res}', icon='IMAGE_DATA')
            box = layout.box()
            box.label(text='Display & Blending', icon='IMAGE_ALPHA')
            box.prop(bg, 'alpha', text='Opacity', slider=True)
            box.prop(bg, 'display_depth', text='Depth')
            box = layout.box()
            box.label(text='Placement', icon='MOD_UVPROJECT')
            box.prop(bg, 'frame_method', text='Mode')
            box.prop(bg, 'scale', text='Scale')
            box.prop(bg, 'offset', text='Offset')
            box.prop(bg, 'rotation', text='Rotation')
            row = box.row(align=True)
            row.prop(bg, 'use_flip_x', text='Flip Horizontal')
            row.prop(bg, 'use_flip_y', text='Flip Vertical')
            row = layout.row(align=True)
            row.operator('openxsi.rotoscope_reset', text='Reset Placement')
            row.operator('openxsi.rotoscope_clear', text='Clear Image')
        else:
            layout.label(text='No rotoscope image assigned to this camera')
        layout.label(text='Renders behind 3D geometry in Camera view')
        return
    key = viewport_key(context)
    item = settings(context.scene, key)
    layout.label(text='Still image / screen attached')
    layout.operator('openxsi.rotoscope_load', text='Load / Replace Image...', icon='FILE_IMAGE')
    if item and item.image:
        layout.prop(item, 'enabled', text='Show Rotoscope')
        layout.label(text=item.image.name, icon='IMAGE_DATA')
        layout.prop(item, 'opacity', slider=True)
        layout.prop(item, 'scale')
        layout.prop(item, 'offset', text='Offset')
        row = layout.row(align=True)
        row.prop(item, 'flip_x', text='Flip X')
        row.prop(item, 'flip_y', text='Flip Y')
        layout.operator('openxsi.rotoscope_reset')
        layout.operator('openxsi.rotoscope_clear')
        layout.label(text='Image packed into .blend')
    else:
        layout.label(text='No image assigned to this viewport')
    layout.label(text='Transparent overlay for tracing')


class OPENXSI_PT_rotoscope(bpy.types.Panel):
    bl_label = 'Rotoscope'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'OpenXSI'
    bl_order = 5
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        controls(self.layout, context)


class OPENXSI_PT_rotoscope_popup(bpy.types.Panel):
    bl_label = 'Rotoscopy Options'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'

    def draw(self, context):
        controls(self.layout, context)


ROTO_PPG_HITS = {}   # window_ptr -> Painter
ROTO_PPG_MODALS = set()
ROTO_PPG_DRAW = None
ROTO_EDIT_MODE = {}   # window_ptr -> bool (inline Blender adjustments drawer toggled by Edit button)
ROTO_UI_STATE = {}    # window_ptr -> dict of Softimage cache/ratio display options


def _draw_roto_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(ROTO_WINDOW_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    import math
    import softimage_ppg as ppg

    wptr = context.window.as_pointer()
    ui_st = ROTO_UI_STATE.setdefault(wptr, {
        'fmt': 'RGB (24 bits/pixel)', 'scaling': '1.0', 'frames': 10, 'channel': 'All',
        'ratio_use': 'Camera Pixel Ratio', 'placement': 'ATTACHED', 'loop': True,
    })
    edit_on = bool(ROTO_EDIT_MODE.get(wptr, False))
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx = 6
    gw = lw - 12
    ix = gx + 8
    iw = gw - 16

    _, _, target_space = _resolve_roto_context(context)
    cam = active_camera(context) if target_space else None
    p.background('Camera Rotoscopy')
    y = 48

    if cam is not None:
        data = cam.data
        bg = camera_bg(cam, create=False)
        img = bg.image if bg else None
        img_name = img.name if img else '(none)'
        enabled = bool(data.show_background_images and bg and bg.show_background_image)

        # 1. Image group box (matches Softimage 2015: combo + Clear / Edit / New◢ + transport + live thumbnail)
        prev_h = 152 if not edit_on else 108
        img_box_h = 14 + 22 + 22 + prev_h + 10
        p.group(gx, y, gw, img_box_h, 'Image')
        ry = y + 14
        combo_w = iw - 126
        p.choice(ix, ry, combo_w, 'ENABLE_TOGGLE', '', img_name[:26], light=True)
        p.button(ix + combo_w + 4, ry, 38, 18, 'CLEAR', 'Clear')
        p.button(ix + combo_w + 45, ry, 34, 18, 'EDIT_TOGGLE', 'Edit', active=edit_on)
        p.button(ix + combo_w + 82, ry, 42, 18, 'LOAD', 'New', arrow=True)
        ry += 22

        # Softimage transport strip: Play | Pause | Stop | Loop
        is_play = bool(context.screen.is_animation_playing)
        bw = 26
        for idx, (k, active) in enumerate((('PLAY', is_play), ('PAUSE', False), ('STOP', not is_play), ('LOOP', ui_st['loop']))):
            bx_t = ix + idx * (bw + 1)
            p.border_round(bx_t, ry, bw, 19, ppg.COLORS['btn_active'] if active else ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
            ic = ppg.COLORS['header_ink'] if active else ppg.COLORS['ink']
            cx_t, cy_t = bx_t + bw * 0.5, ry + 9.5
            if k == 'PLAY':
                p.poly([(cx_t - 4, cy_t - 5), (cx_t + 5, cy_t), (cx_t - 4, cy_t + 5)], ic)
            elif k == 'PAUSE':
                p.box(cx_t - 4, cy_t - 4.5, 2.5, 9, ic)
                p.box(cx_t + 1.5, cy_t - 4.5, 2.5, 9, ic)
            elif k == 'STOP':
                p.box(cx_t - 4, cy_t - 4, 8, 8, ic)
            elif k == 'LOOP':
                p.stroke([(cx_t - 4, cy_t - 2), (cx_t - 4, cy_t - 4), (cx_t + 4, cy_t - 4), (cx_t + 4, cy_t + 4), (cx_t - 4, cy_t + 4), (cx_t - 4, cy_t + 1)], width=1.4, color=ic)
            p.hits.append(('BTN', k, bx_t, ry, bx_t + bw, ry + 19, None))
        ry += 22
        p.image_preview(ix, ry, iw, prev_h, img if enabled else None)
        y += img_box_h + 6

        if edit_on and bg is not None and img is not None:
            p.group(gx, y, gw, 152, 'Placement & Display Adjustments')
            ay = y + 15
            p.checkbox_right(ix, ay, iw, 'ENABLE', 'Enable Rotoscope', enabled)
            ay += 18
            p.slider(ix, ay, iw, 'ALPHA', 'Opacity', float(bg.alpha), 0.0, 1.0, box_x=ix + 100, val_w=42)
            ay += 19
            p.choice(ix, ay, iw, 'DEPTH', 'Depth', 'Behind 3D' if bg.display_depth == 'BACK' else 'In Front', box_x=ix + 100)
            ay += 20
            p.slider(ix, ay, iw, 'SCALE', 'Scale', float(bg.scale), 0.01, 5.0, box_x=ix + 100, val_w=42)
            ay += 19
            p.slider(ix, ay, iw, 'OFFX', 'Offset X', float(bg.offset[0]), -1.0, 1.0, box_x=ix + 100, val_w=42)
            ay += 19
            p.slider(ix, ay, iw, 'OFFY', 'Offset Y', float(bg.offset[1]), -1.0, 1.0, box_x=ix + 100, val_w=42)
            ay += 20
            p.checkbox(ix, ay, 'FLIPX', 'Flip H', bool(bg.use_flip_x))
            p.checkbox(ix + 78, ay, 'FLIPY', 'Flip V', bool(bg.use_flip_y))
            p.button(ix + iw - 92, ay - 2, 92, 18, 'RESET', 'Reset Placement')
            y += 158
        else:
            # 2. Pixel Ratio
            p.group(gx, y, gw, 54, 'Pixel Ratio')
            use_square = bool(cam.get('openxsi_roto_square_px', False))
            p.checkbox_right(ix, y + 14, iw, 'SQUARE_PX', 'Set Pixel Ratio to 1.0', use_square)
            p.choice(ix, y + 32, iw, 'RATIO_USE', 'Use:', ui_st['ratio_use'], box_x=ix + 72)
            y += 60

            # 3. Image Placement
            p.group(gx, y, gw, 56, 'Image Placement')
            p.radio(ix + 68, y + 15, 'PLACE_CAM', 'Attached to Camera', ui_st['placement'] == 'ATTACHED')
            p.radio(ix + 68, y + 33, 'PLACE_FIX', 'Fixed', ui_st['placement'] == 'FIXED')
            y += 62

            # 4. Image Cache
            p.group(gx, y, gw, 122, 'Image Cache')
            cy = y + 15
            p.choice(ix, cy, iw, 'CACHE_FMT', 'Format', ui_st['fmt'], box_x=ix + 72)
            cy += 21
            p.choice(ix, cy, iw, 'CACHE_SCALE', 'Scaling', ui_st['scaling'], box_x=ix + 72)
            cy += 21
            p.slider(ix, cy, iw, 'CACHE_FRAMES', 'Frames', float(ui_st['frames']), 1.0, 100.0, fmt='{:.0f}', box_x=ix + 72, val_w=46, dot=False)
            cy += 21
            p.choice(ix, cy, iw, 'CACHE_CH', 'Channel', ui_st['channel'], box_x=ix + 72)
            cy += 22
            p.button(ix, cy, 86, 18, 'CLEAR_CACHE', 'Clear Cache')
    else:
        item = settings(context.scene, viewport_key(context))
        img = item.image if item else None
        img_name = img.name if img else '(none)'
        p.group(gx, y, gw, 200, 'Image')
        ry = y + 15
        combo_w = iw - 86
        p.choice(ix, ry, combo_w, 'ENABLE', '', img_name[:28], light=True)
        p.button(ix + combo_w + 4, ry, 38, 18, 'CLEAR', 'Clear')
        p.button(ix + combo_w + 45, ry, 40, 18, 'LOAD', 'New', arrow=True)
        p.image_preview(ix, ry + 24, iw, 146, img if (item and item.enabled) else None)
        y += 208
        if item and item.image:
            p.group(gx, y, gw, 118, 'Image Placement')
            ry = y + 16
            p.slider(ix, ry, iw, 'ALPHA', 'Opacity', float(item.opacity), 0.0, 1.0, box_x=ix + 96, val_w=42)
            ry += 20
            p.slider(ix, ry, iw, 'SCALE', 'Scale', float(item.scale), 0.05, 5.0, box_x=ix + 96, val_w=42)
            ry += 20
            p.slider(ix, ry, iw, 'OFFX', 'Offset X', float(item.offset[0]), -1.0, 1.0, box_x=ix + 96, val_w=42)
            ry += 20
            p.slider(ix, ry, iw, 'OFFY', 'Offset Y', float(item.offset[1]), -1.0, 1.0, box_x=ix + 96, val_w=42)
            ry += 20
            p.checkbox(ix, ry, 'FLIPX', 'Flip Horizontal', bool(item.flip_x))
            p.checkbox(ix + 115, ry, 'FLIPY', 'Flip Vertical', bool(item.flip_y))

    ROTO_PPG_HITS[wptr] = p


def _apply_roto_value(context, key, val):
    import math
    cam = active_camera(context)
    if cam is not None:
        bg = camera_bg(cam, create=False)
        if not bg:
            return
        if key == 'ALPHA':
            bg.alpha = val
        elif key == 'SCALE':
            bg.scale = val
        elif key == 'OFFX':
            bg.offset = (val, bg.offset[1])
        elif key == 'OFFY':
            bg.offset = (bg.offset[0], val)
        elif key == 'ROT':
            bg.rotation = math.radians(val)
    else:
        item = settings(context.scene, viewport_key(context))
        if not item:
            return
        if key == 'ALPHA':
            item.opacity = val
        elif key == 'SCALE':
            item.scale = val
        elif key == 'OFFX':
            item.offset = (val, item.offset[1])
        elif key == 'OFFY':
            item.offset = (item.offset[0], val)
    redraw()


class OPENXSI_OT_rotoscopy_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscopy_ppg_modal'
    bl_label = 'Camera Rotoscopy Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in ROTO_PPG_MODALS:
            return {'CANCELLED'}
        ROTO_PPG_MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        if win is None or not win.screen or not win.screen.get(ROTO_WINDOW_FLAG):
            ROTO_PPG_MODALS.discard(self.win_ptr)
            return {'CANCELLED'}
        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = ROTO_PPG_HITS.get(self.win_ptr)
                if p:
                    lx = event.mouse_region_x / p.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    if key == 'CACHE_FRAMES':
                        ROTO_UI_STATE.setdefault(self.win_ptr, {})['frames'] = int(round(vmin + t * (vmax - vmin)))
                    else:
                        _apply_roto_value(context, key, vmin + t * (vmax - vmin))
                    win.screen.areas[0].tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = ROTO_PPG_HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            cam = active_camera(context)
            bg = camera_bg(cam, create=False) if cam else None
            item = settings(context.scene, viewport_key(context)) if not cam else None
            if kind == 'SLIDER':
                vmin, vmax = meta
                lx = event.mouse_region_x / p.s
                t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                if key == 'CACHE_FRAMES':
                    ROTO_UI_STATE.setdefault(self.win_ptr, {})['frames'] = int(round(vmin + t * (vmax - vmin)))
                else:
                    _apply_roto_value(context, key, vmin + t * (vmax - vmin))
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'CHECK':
                if key == 'ENABLE':
                    if cam and bg:
                        nv = not bool(cam.data.show_background_images and bg.show_background_image)
                        cam.data.show_background_images = nv
                        bg.show_background_image = nv
                    elif item:
                        item.enabled = not item.enabled
                elif key == 'FLIPX':
                    if bg:
                        bg.use_flip_x = not bg.use_flip_x
                    elif item:
                        item.flip_x = not item.flip_x
                elif key == 'FLIPY':
                    if bg:
                        bg.use_flip_y = not bg.use_flip_y
                    elif item:
                        item.flip_y = not item.flip_y
                elif key == 'SQUARE_PX' and cam:
                    cam['openxsi_roto_square_px'] = not bool(cam.get('openxsi_roto_square_px', False))
                redraw()
            elif kind == 'RADIO':
                ui_st = ROTO_UI_STATE.setdefault(self.win_ptr, {})
                if key == 'PLACE_CAM':
                    ui_st['placement'] = 'ATTACHED'
                elif key == 'PLACE_FIX':
                    ui_st['placement'] = 'FIXED'
            elif kind == 'CHOICE':
                ui_st = ROTO_UI_STATE.setdefault(self.win_ptr, {})
                if key == 'ENABLE_TOGGLE' and cam and bg:
                    nv = not bool(cam.data.show_background_images and bg.show_background_image)
                    cam.data.show_background_images = nv
                    bg.show_background_image = nv
                elif key == 'DEPTH' and bg:
                    bg.display_depth = 'FRONT' if bg.display_depth == 'BACK' else 'BACK'
                elif key == 'MODE' and bg:
                    modes = ('FIT', 'CROP', 'STRETCH')
                    cur = modes.index(bg.frame_method) if bg.frame_method in modes else 0
                    bg.frame_method = modes[(cur + 1) % len(modes)]
                elif key == 'RATIO_USE':
                    opts = ('Camera Pixel Ratio', 'Image Source Pixel Ratio')
                    cur = ui_st.get('ratio_use', opts[0])
                    ui_st['ratio_use'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
                elif key == 'CACHE_FMT':
                    opts = ('RGB (24 bits/pixel)', 'RGBA (32 bits/pixel)', 'YUV (16 bits/pixel)')
                    cur = ui_st.get('fmt', opts[0])
                    ui_st['fmt'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
                elif key == 'CACHE_SCALE':
                    opts = ('1.0', '0.5', '0.25')
                    cur = ui_st.get('scaling', opts[0])
                    ui_st['scaling'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
                elif key == 'CACHE_CH':
                    opts = ('All', 'Red', 'Green', 'Blue', 'Alpha')
                    cur = ui_st.get('channel', opts[0])
                    ui_st['channel'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
                redraw()
            elif kind == 'BTN':
                if key == 'LOAD':
                    bpy.ops.openxsi.rotoscope_load('INVOKE_DEFAULT')
                elif key == 'EDIT_TOGGLE':
                    ROTO_EDIT_MODE[self.win_ptr] = not bool(ROTO_EDIT_MODE.get(self.win_ptr, False))
                elif key == 'PLAY':
                    if not context.screen.is_animation_playing:
                        bpy.ops.screen.animation_play()
                elif key == 'PAUSE':
                    if context.screen.is_animation_playing:
                        bpy.ops.screen.animation_play()
                elif key == 'STOP':
                    if context.screen.is_animation_playing:
                        bpy.ops.screen.animation_play()
                    context.scene.frame_set(context.scene.frame_start)
                elif key == 'LOOP':
                    ui_st = ROTO_UI_STATE.setdefault(self.win_ptr, {})
                    ui_st['loop'] = not bool(ui_st.get('loop', True))
                elif key == 'RESET':
                    bpy.ops.openxsi.rotoscope_reset('EXEC_DEFAULT')
                elif key == 'CLEAR':
                    bpy.ops.openxsi.rotoscope_clear('EXEC_DEFAULT')
                elif key == 'CLEAR_CACHE' and bg and bg.image:
                    try:
                        bg.image.reload()
                    except RuntimeError:
                        pass
                    redraw()
            win.screen.areas[0].tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class OPENXSI_OT_rotoscopy_options_dialog(bpy.types.Operator):
    bl_idname = 'openxsi.rotoscopy_options_dialog'
    bl_label = 'Camera Rotoscopy'
    bl_description = 'Open persistent Softimage-style Camera Rotoscopy property editor'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and context.space_data)

    def execute(self, context):
        import softimage_ppg as ppg

        ROTO_TARGET.clear()
        ROTO_TARGET.update(
            screen_ptr=context.screen.as_pointer(),
            area_ptr=context.area.as_pointer(),
            space_ptr=context.space_data.as_pointer(),
        )
        cam = active_camera(context)
        title = f'Scene_Root : {cam.name} : Camera Rotoscopy' if cam else 'Viewport Rotoscopy'
        win, screen = ppg.open_ppg_window(context, ROTO_WINDOW_FLAG, title, 344, 532)
        if win is None or screen is None:
            return {'CANCELLED'}
        area = screen.areas[0]
        reg = next(r for r in area.regions if r.type == 'WINDOW')
        with context.temp_override(window=win, area=area, region=reg):
            bpy.ops.openxsi.rotoscopy_ppg_modal('INVOKE_DEFAULT')
        return {'FINISHED'}


class OPENXSI_PT_rotoscopy_ppg(bpy.types.Panel):
    bl_label = 'Camera Rotoscopy'
    bl_idname = 'OPENXSI_PT_rotoscopy_ppg'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(ROTO_WINDOW_FLAG))

    def draw(self, context):
        controls(self.layout, context)


CLASSES = (
    OPENXSI_PG_rotoscope,
    OPENXSI_OT_rotoscope_toggle,
    OPENXSI_OT_rotoscope_load,
    OPENXSI_OT_rotoscope_clear,
    OPENXSI_OT_rotoscope_reset,
    OPENXSI_OT_rotoscopy_ppg_modal,
    OPENXSI_OT_rotoscopy_options_dialog,
    OPENXSI_PT_rotoscopy_ppg,
    OPENXSI_PT_rotoscope,
    OPENXSI_PT_rotoscope_popup,
)


@persistent
def loaded(_):
    global SHADER
    SPACE_KEYS.clear()
    SHADER = None


def register():
    global DRAW_HANDLE, ROTO_PPG_DRAW
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.openxsi_rotoscopes = bpy.props.CollectionProperty(type=OPENXSI_PG_rotoscope)
    bpy.app.handlers.load_post.append(loaded)
    if not bpy.app.background:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')
        ROTO_PPG_DRAW = bpy.types.SpaceView3D.draw_handler_add(_draw_roto_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE, ROTO_PPG_DRAW
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    if ROTO_PPG_DRAW is not None:
        bpy.types.SpaceView3D.draw_handler_remove(ROTO_PPG_DRAW, 'WINDOW')
        ROTO_PPG_DRAW = None
    ROTO_PPG_HITS.clear()
    if loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(loaded)
    del bpy.types.Scene.openxsi_rotoscopes
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    SPACE_KEYS.clear()
