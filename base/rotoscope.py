"""Independent, scene-saved still-image reference overlays for 3D viewports."""
import bpy
import layout_state
from bpy.app.handlers import persistent

SPACE_KEYS = {}
DRAW_HANDLE = None
SHADER = None

def redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D': area.tag_redraw()

def changed(self, context): redraw()

class OPENXSI_PG_rotoscope(bpy.types.PropertyGroup):
    key: bpy.props.StringProperty()
    image: bpy.props.PointerProperty(type=bpy.types.Image, update=changed)
    enabled: bpy.props.BoolProperty(name='Rotoscope', default=True, update=changed)
    opacity: bpy.props.FloatProperty(name='Opacity', default=.35, min=0, max=1, subtype='FACTOR', update=changed)
    scale: bpy.props.FloatProperty(name='Size', default=.8, min=.01, max=10, update=changed)
    offset: bpy.props.FloatVectorProperty(name='Position', size=2, default=(0,0), soft_min=-1, soft_max=1, update=changed)
    flip_x: bpy.props.BoolProperty(name='Flip Horizontal', update=changed)
    flip_y: bpy.props.BoolProperty(name='Flip Vertical', update=changed)

def viewport_key(context):
    space = context.space_data
    if not space or space.type != 'VIEW_3D' or layout_state.is_toolbar(context.area): return None
    pointer = space.as_pointer()
    if pointer not in SPACE_KEYS:
        # Space identity survives area maximize/restore; ordered slots survive .blend reload.
        views = sorted(layout_state.views(context.screen), key=lambda a:(-a.y,a.x))
        for index, area in enumerate(views):
            ptr = area.spaces.active.as_pointer()
            SPACE_KEYS.setdefault(ptr, f'{context.workspace.name}/{context.screen.name}/view-{index+1}')
    return SPACE_KEYS.get(pointer)

def settings(scene, key, create=False):
    if key is None: return None
    for item in scene.openxsi_rotoscopes:
        if item.key == key: return item
    if create:
        item = scene.openxsi_rotoscopes.add(); item.key = key
        return item
    return None

def image_rect(width, height, image_width, image_height, scale, offset):
    if min(width,height,image_width,image_height) <= 0: return None
    ratio = min(width/image_width, height/image_height)*scale
    w,h = image_width*ratio,image_height*ratio
    cx,cy = width*(.5+offset[0]),height*(.5+offset[1])
    return [(cx-w/2,cy-h/2),(cx+w/2,cy-h/2),(cx+w/2,cy+h/2),(cx-w/2,cy+h/2)]

def shader():
    global SHADER
    if SHADER is None:
        import gpu
        interface = gpu.types.GPUStageInterfaceInfo('openxsi_roto_interface')
        interface.smooth('VEC2','uv')
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4','mvp')
        info.push_constant('FLOAT','opacity')
        info.push_constant('BOOL','display_srgb')
        info.sampler(0,'FLOAT_2D','reference_image')
        info.vertex_in(0,'VEC2','pos'); info.vertex_in(1,'VEC2','texCoord')
        info.vertex_out(interface); info.fragment_out(0,'VEC4','fragColor')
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
    coords=[(0,0),(1,0),(1,1),(0,1)]
    coords=[(1-u if flip_x else u,1-v if flip_y else v) for u,v in coords]
    program=shader()
    batch=batch_for_shader(program,'TRIS',{'pos':rect,'texCoord':coords},indices=((0,1,2),(0,2,3)))
    blend=gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        program.bind()
        program.uniform_float('mvp',gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix())
        program.uniform_float('opacity',opacity)
        program.uniform_bool('display_srgb',not image.colorspace_settings.is_data)
        program.uniform_sampler('reference_image',gpu.texture.from_image(image))
        batch.draw(program)
    finally: gpu.state.blend_set(blend)

def draw():
    context=bpy.context
    if not context.scene.openxsi_rotoscopes:return
    if not context.region or context.region.type!='WINDOW': return
    item=settings(context.scene,viewport_key(context))
    if not item or not item.enabled or not item.image or item.opacity<=0: return
    image=item.image
    # Reading size acquires packed image data lazily after a .blend reload.
    width,height=image.size
    rect=image_rect(context.region.width,context.region.height,width,height,item.scale,item.offset)
    if rect: draw_image(image,rect,item.opacity,item.flip_x,item.flip_y)

class OPENXSI_OT_rotoscope_load(bpy.types.Operator):
    bl_idname='openxsi.rotoscope_load'
    bl_label='Load Rotoscope Image'
    bl_options={'REGISTER','UNDO'}
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.png;*.jpg;*.jpeg;*.bmp;*.tga;*.tif;*.tiff;*.exr',options={'HIDDEN'})
    viewport: bpy.props.StringProperty(options={'HIDDEN'})
    def invoke(self,context,event):
        self.viewport=viewport_key(context)
        if not self.viewport: return {'CANCELLED'}
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        key=self.viewport or viewport_key(context)
        if not key:
            self.report({'ERROR'},'Choose a 3D viewport first'); return {'CANCELLED'}
        try:
            image=bpy.data.images.load(bpy.path.abspath(self.filepath),check_existing=True)
            if image.source!='FILE' or min(image.size)<=0:
                self.report({'ERROR'},'Choose a readable still image'); return {'CANCELLED'}
            # The image travels with the .blend instead of depending on a moved file.
            image.pack()
        except (RuntimeError,OSError) as error:
            self.report({'ERROR'},str(error)); return {'CANCELLED'}
        item=settings(context.scene,key,True)
        item.image=image;item.enabled=True
        redraw();return {'FINISHED'}

class OPENXSI_OT_rotoscope_clear(bpy.types.Operator):
    bl_idname='openxsi.rotoscope_clear'
    bl_label='Clear Viewport Image'
    bl_description='Detach the image from this viewport; keep the image datablock available'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        item=settings(context.scene,viewport_key(context))
        if item:item.image=None
        redraw();return {'FINISHED'}

class OPENXSI_OT_rotoscope_reset(bpy.types.Operator):
    bl_idname='openxsi.rotoscope_reset'
    bl_label='Reset Image Placement'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        item=settings(context.scene,viewport_key(context))
        if item:
            item.scale=.8;item.offset=(0,0);item.flip_x=False;item.flip_y=False
        redraw();return {'FINISHED'}

def controls(layout,context):
    key=viewport_key(context)
    item=settings(context.scene,key)
    layout.label(text='Still image / screen attached')
    layout.operator('openxsi.rotoscope_load',text='Load / Replace Image...',icon='FILE_IMAGE')
    if item and item.image:
        layout.prop(item,'enabled',text='Show Rotoscope')
        layout.label(text=item.image.name,icon='IMAGE_DATA')
        layout.prop(item,'opacity',slider=True)
        layout.prop(item,'scale');layout.prop(item,'offset',text='Offset')
        row=layout.row(align=True);row.prop(item,'flip_x',text='Flip X');row.prop(item,'flip_y',text='Flip Y')
        layout.operator('openxsi.rotoscope_reset')
        layout.operator('openxsi.rotoscope_clear')
        layout.label(text='Image packed into .blend')
    else: layout.label(text='No image assigned to this viewport')
    layout.label(text='Transparent overlay for tracing')

class OPENXSI_PT_rotoscope(bpy.types.Panel):
    bl_label='Rotoscope'
    bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
    bl_order=5
    bl_options={'DEFAULT_CLOSED'}
    def draw(self,context):controls(self.layout,context)

class OPENXSI_PT_rotoscope_popup(bpy.types.Panel):
    bl_label='Viewport Rotoscope'
    bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,context):controls(self.layout,context)

CLASSES=(OPENXSI_PG_rotoscope,OPENXSI_OT_rotoscope_load,OPENXSI_OT_rotoscope_clear,
         OPENXSI_OT_rotoscope_reset,OPENXSI_PT_rotoscope,OPENXSI_PT_rotoscope_popup)

@persistent
def loaded(_):
    global SHADER
    SPACE_KEYS.clear();SHADER=None

def register():
    global DRAW_HANDLE
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.Scene.openxsi_rotoscopes=bpy.props.CollectionProperty(type=OPENXSI_PG_rotoscope)
    bpy.app.handlers.load_post.append(loaded)
    if not bpy.app.background:
        DRAW_HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL')

def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE,'WINDOW');DRAW_HANDLE=None
    if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
    del bpy.types.Scene.openxsi_rotoscopes
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    SPACE_KEYS.clear()
