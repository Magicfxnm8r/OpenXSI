"""Render Tree controls shared by OpenXSI viewport panes."""
import bpy

HEADER_HANDLE = None


def in_material_graph(context):
    from material_manager import state
    manager = state(context)
    return manager is not None and context.area == manager.bottom


def in_render_tree(context):
    area = context.area
    if not area or not context.screen or area.ui_type != 'ShaderNodeTree':
        return False
    if in_material_graph(context):
        return True
    from right_panel import DISPLAYS
    if area.as_pointer() in DISPLAYS:
        return True
    if context.screen.get('openxsi_footer_preset') != 'editor':
        return False
    from footer_controls import content
    panes = content(context)
    return bool(panes and panes[-1] == area)


def editable_graph_target(context):
    from material_manager import active, state
    if in_material_graph(context) and context.area.type=='VIEW_3D':
        pane=state(context)
        material=active(pane) if pane.tab=='Render Tree' else None
        return material.node_tree if material and material.is_editable else None
    return context.space_data.edit_tree if in_render_tree(context) else None

def target_tree(context, source):
    if source == 'WORLD':
        target = context.scene.world
    else:
        obj = context.active_object
        target = obj.active_material if obj else None
    return target.node_tree if target else None


class OPENXSI_OT_render_tree_target(bpy.types.Operator):
    bl_idname = 'openxsi.render_tree_target'
    bl_label = 'Render Tree Target'
    action: bpy.props.EnumProperty(items=[
        ('OBJECT', 'Object Material', ''),
        ('WORLD', 'Scene World', ''),
        ('REFRESH', 'Refresh from Selection', ''),
        ('CLEAR', 'Clear View', ''),
        ('SLOT', 'Choose Material Slot', ''),
        ('MATERIAL', 'Inspect Scene Material', ''),
    ])
    slot: bpy.props.IntProperty(default=-1)
    material_name: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return in_render_tree(context)

    def execute(self, context):
        from material_manager import viewport_graph
        pane = viewport_graph(context)
        space = context.space_data
        if self.action == 'CLEAR':
            if not pane or pane.native_graph:
                return {'CANCELLED'}
            pane.graph_cleared = True
            context.area.tag_redraw()
            return {'FINISHED'}
        elif self.action == 'REFRESH':
            tree = target_tree(context, space.shader_type)
            if tree is None:
                self.report({'INFO'}, 'The current selection has no shader graph')
                return {'CANCELLED'}
            space.pin = True
            space.node_tree = tree
        elif self.action == 'MATERIAL':
            material = bpy.data.materials.get(self.material_name)
            if not material or not material.node_tree:
                return {'CANCELLED'}
            space.shader_type = 'OBJECT'
            space.pin = True
            space.node_tree = material.node_tree
            frame_graph(context, context.area)
        elif self.action == 'SLOT':
            obj = context.active_object
            if not obj or not 0 <= self.slot < len(obj.material_slots):
                return {'CANCELLED'}
            obj.active_material_index = self.slot
            space.shader_type = 'OBJECT'
            space.pin = True
            space.node_tree = target_tree(context, 'OBJECT')
        else:
            space.shader_type = self.action
            space.pin = True
            space.node_tree = target_tree(context, self.action)
        if pane:
            pane.graph_cleared = False
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_render_tree_source(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_source'
    bl_label = 'Graph Source'

    def draw(self, context):
        space = context.space_data
        for source, label in (('OBJECT', 'Object Material'), ('WORLD', 'Scene World')):
            icon = 'RADIOBUT_ON' if space.shader_type == source else 'RADIOBUT_OFF'
            self.layout.operator('openxsi.render_tree_target', text=label, icon=icon).action = source


class OPENXSI_MT_render_tree_materials(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_materials'
    bl_label = 'Object Material Slots'

    def draw(self, context):
        obj = context.active_object
        if not obj or not obj.material_slots:
            self.layout.label(text='No material slots on the active object')
            return
        for index, slot in enumerate(obj.material_slots):
            icon = 'RADIOBUT_ON' if index == obj.active_material_index else 'RADIOBUT_OFF'
            action = self.layout.operator('openxsi.render_tree_target',
                                          text=slot.name or 'Empty Slot', icon=icon)
            action.action = 'SLOT'
            action.slot = index


class OPENXSI_MT_render_tree_library(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_library'
    bl_label = 'Scene Materials'

    def draw(self, context):
        materials = sorted((m for m in bpy.data.materials if m.node_tree and m.users),
                           key=lambda m: m.name.casefold())
        if not materials:
            self.layout.label(text='No shader materials')
        for material in materials:
            action = self.layout.operator('openxsi.render_tree_target', text=material.name)
            action.action = 'MATERIAL'
            action.material_name = material.name


def frame_graph(context, area):
    if bpy.app.background or not context.window:
        return
    window_id = context.window.as_pointer()
    screen_id = context.screen.as_pointer()
    area_id = area.as_pointer()
    space_id = area.spaces.active.as_pointer()
    attempts = 0

    def frame_after_draw():
        nonlocal attempts
        window = next((item for item in bpy.context.window_manager.windows
                       if item.as_pointer() == window_id), None)
        if not window or window.screen.as_pointer() != screen_id:
            return None
        pane = next((item for item in window.screen.areas if item.as_pointer() == area_id), None)
        if not pane or pane.ui_type != 'ShaderNodeTree' or pane.spaces.active.as_pointer() != space_id:
            return None
        region = next((item for item in pane.regions if item.type == 'WINDOW'), None)
        tree = pane.spaces.active.edit_tree
        attempts += 1
        if not region or not tree or not tree.nodes or any(
                node.dimensions.x <= 0 for node in tree.nodes if node.type != 'FRAME'):
            return .04 if attempts < 20 else None
        with bpy.context.temp_override(window=window, area=pane, region=region):
            if bpy.ops.node.view_all.poll():
                bpy.ops.node.view_all()
        return None

    area.tag_redraw()
    bpy.app.timers.register(frame_after_draw, first_interval=.04)

def prepare_pane(context, area, *, fallback_material=True):
    space = area.spaces.active
    space.show_region_header = True
    space.show_region_ui = False
    space.show_region_toolbar = False
    if not space.pin:
        tree = target_tree(context, space.shader_type)
        if fallback_material and tree is None and space.shader_type == 'OBJECT':
            objects = [*context.selected_objects, *context.view_layer.objects]
            tree = next((obj.active_material.node_tree for obj in objects
                         if obj.active_material and obj.active_material.node_tree), None)
        space.pin = True
        space.node_tree = tree
    frame_graph(context, area)
    from material_manager import attach_viewport_graph
    attach_viewport_graph(context, area)


NODE_CATEGORIES = (
    ('Redshift', (
        ('Redshift_StandardMaterial', 'ShaderNodeBsdfPrincipled'),
        ('Redshift_Material', 'ShaderNodeBsdfPrincipled'),
        ('Redshift_MaterialBlender', 'ShaderNodeMixShader'),
        ('Redshift_CarPaint', 'ShaderNodeBsdfPrincipled'),
        ('Redshift_Hair', 'ShaderNodeBsdfHairPrincipled'),
        ('Redshift_Skin', 'ShaderNodeBsdfPrincipled'),
        ('Redshift_Incandescent', 'ShaderNodeEmission'),
        ('Redshift_BumpMap', 'ShaderNodeBump'),
        ('Redshift_DisplacementMap', 'ShaderNodeDisplacement'),
        ('Redshift_AmbientOcclusion', 'ShaderNodeAmbientOcclusion'),
        ('Redshift_RoundCorners', 'ShaderNodeBevel'),
        ('Redshift_Fresnel', 'ShaderNodeFresnel'),
        ('Redshift_RaySwitch', 'ShaderNodeLightPath'),
        ('Redshift_Wireframe', 'ShaderNodeWireframe'),
        ('Redshift_ColorCorrection', 'ShaderNodeHueSaturation'),
        ('Redshift_ColorLayer', 'ShaderNodeMix'),
        ('Redshift_AttributeColor', 'ShaderNodeAttribute'),
        ('Redshift_Noise', 'ShaderNodeTexNoise'),
        ('Redshift_Ramp', 'ShaderNodeValToRGB'),
        ('Redshift_TextureSampler', 'ShaderNodeTexImage'),
        ('Color to Scalar (RGB to BW)', 'ShaderNodeRGBToBW'),
        ('Invert', 'ShaderNodeInvert'),
        ('Gamma', 'ShaderNodeGamma'),
        ('Layer Weight (Fresnel)', 'ShaderNodeLayerWeight'),
    )),
    ('Redshift (Deprecated)', (
        ('Redshift_Architectural (Deprecated)', 'ShaderNodeBsdfPrincipled'),
        ('Redshift_NormalMap (Deprecated - use BumpMap)', 'ShaderNodeNormalMap'),
    )),
    ('Shaders', (
        ('Add Shader', 'ShaderNodeAddShader'),
        ('Background', 'ShaderNodeBackground'),
        ('Emission', 'ShaderNodeEmission'),
        ('Glass BSDF', 'ShaderNodeBsdfGlass'),
        ('Glossy BSDF', 'ShaderNodeBsdfGlossy'),
        ('Hair BSDF', 'ShaderNodeBsdfHair'),
        ('Holdout', 'ShaderNodeHoldout'),
        ('Lambert / Diffuse BSDF', 'ShaderNodeBsdfDiffuse'),
        ('Light Accumulation', 'ShaderNodeLightAccumulation'),
        ('Metallic BSDF', 'ShaderNodeBsdfMetallic'),
        ('Mix Shader', 'ShaderNodeMixShader'),
        ('Principled BSDF', 'ShaderNodeBsdfPrincipled'),
        ('Principled Hair BSDF', 'ShaderNodeBsdfHairPrincipled'),
        ('Principled Volume', 'ShaderNodeVolumePrincipled'),
        ('Ray Portal BSDF', 'ShaderNodeBsdfRayPortal'),
        ('Refraction BSDF', 'ShaderNodeBsdfRefraction'),
        ('Sheen BSDF', 'ShaderNodeBsdfSheen'),
        ('Specular BSDF', 'ShaderNodeEeveeSpecular'),
        ('Subsurface Scattering', 'ShaderNodeSubsurfaceScattering'),
        ('Toon BSDF', 'ShaderNodeBsdfToon'),
        ('Translucent BSDF', 'ShaderNodeBsdfTranslucent'),
        ('Transparent BSDF', 'ShaderNodeBsdfTransparent'),
        ('Volume Absorption', 'ShaderNodeVolumeAbsorption'),
        ('Volume Coefficients', 'ShaderNodeVolumeCoefficients'),
        ('Volume Scatter', 'ShaderNodeVolumeScatter'),
    )),
    ('Textures', (('Image Texture', 'ShaderNodeTexImage'),
                  ('Environment Texture', 'ShaderNodeTexEnvironment'),
                  ('Noise Texture', 'ShaderNodeTexNoise'), ('Voronoi Texture', 'ShaderNodeTexVoronoi'))),
    ('Color and Math', (('Color Ramp', 'ShaderNodeValToRGB'), ('Mix Color', 'ShaderNodeMix'),
                        ('Math', 'ShaderNodeMath'), ('Map Range', 'ShaderNodeMapRange'))),
    ('Mapping and Surface', (('Texture Coordinate', 'ShaderNodeTexCoord'),
                             ('UV Map', 'ShaderNodeUVMap'),
                             ('Mapping', 'ShaderNodeMapping'), ('Bump', 'ShaderNodeBump'),
                             ('Normal Map', 'ShaderNodeNormalMap'))),
)
NODE_TYPES = {node_type for _, entries in NODE_CATEGORIES for _, node_type in entries}


def matching_nodes(query, category):
    words = query.casefold().split()
    for name, entries in NODE_CATEGORIES:
        if category not in {'ALL', name}:
            continue
        matches = [(label, node_type) for label, node_type in entries
                   if all(word in (name + ' ' + label).casefold() for word in words)]
        if matches:
            yield name, matches


class OPENXSI_OT_render_tree_add_node(bpy.types.Operator):
    bl_idname = 'openxsi.render_tree_add_node'
    bl_label = 'Add Shader Node'
    bl_options = {'REGISTER', 'UNDO'}

    node_type: bpy.props.StringProperty()
    node_label: bpy.props.StringProperty(default='')
    image_name: bpy.props.StringProperty()
    drop: bpy.props.BoolProperty(options={'SKIP_SAVE'})
    canvas_position: bpy.props.FloatVectorProperty(size=2, options={'SKIP_SAVE'})
    input_node: bpy.props.StringProperty(options={'SKIP_SAVE'})
    input_socket: bpy.props.StringProperty(options={'SKIP_SAVE'})
    ice_preview: bpy.props.BoolProperty(options={'SKIP_SAVE','HIDDEN'})

    @classmethod
    def poll(cls, context):
        from ice_tree import active, PANES, preview_material
        from material_manager import viewport_graph
        if active(context):
            material = preview_material(PANES[context.area.as_pointer()],context.active_object)
            return bool(material and material.is_editable and material.node_tree and material.node_tree.is_editable)
        pane=viewport_graph(context)
        if pane and getattr(pane,'graph_cleared',False) and not pane.native_graph:
            return False
        tree = editable_graph_target(context)
        return tree is not None and tree.is_editable

    def execute(self, context):
        if self.node_type not in NODE_TYPES:
            return {'CANCELLED'}
        preview = None
        if self.ice_preview:
            from ice_tree import active, PANES, preview_material
            if not active(context):
                return {'CANCELLED'}
            pane = PANES[context.area.as_pointer()]
            material = preview_material(pane,context.active_object)
            if not material or not material.is_editable or not material.node_tree or not material.node_tree.is_editable:
                return {'CANCELLED'}
            preview = pane.material_view
            tree = material.node_tree
        else:
            tree = editable_graph_target(context)
        if tree is None:
            return {'CANCELLED'}
        image = bpy.data.images.get(self.image_name) if self.image_name else None
        if self.image_name and (image is None or self.node_type != 'ShaderNodeTexImage'):
            return {'CANCELLED'}
        target = None
        if self.input_node:
            destination = tree.nodes.get(self.input_node)
            target = next((socket for socket in destination.inputs
                           if socket.identifier == self.input_socket),None) if destination else None
            if target is None:
                return {'CANCELLED'}
        region = next((item for item in context.area.regions if item.type == 'WINDOW'), None)
        if region is None:
            return {'CANCELLED'}
        pixel = (region.width // 2, region.height // 2)
        if self.drop:
            scale = context.preferences.system.ui_scale or 1
            x,y = self.canvas_position
            pixel = (round(x*scale),round(region.height-y*scale))
        position = region.view2d.region_to_view(*pixel) if context.area.type=='NODE_EDITOR' else (0,0)
        try:
            node = tree.nodes.new(self.node_type)
        except RuntimeError as exc:
            self.report({'WARNING'}, str(exc))
            return {'CANCELLED'}
        if self.node_type == 'ShaderNodeMix':
            node.data_type = 'RGBA'
        if self.node_label:
            node.label = self.node_label
        if self.ice_preview and self.node_type == 'ShaderNodeBsdfDiffuse':
            node.label = 'Lambert'
        if image:
            node.image = image
        if target is not None:
            from material_schematic import connect_ports
            outputs = [socket for socket in node.outputs if socket.enabled]
            source = next((socket for socket in outputs if socket.type==target.type),None)
            try:
                if source is None:
                    if not outputs:
                        raise ValueError('This node has no output')
                    source=outputs[0]
                connect_ports(tree,source,target)
            except (ValueError,RuntimeError,TypeError) as exc:
                tree.nodes.remove(node)
                self.report({'WARNING'},str(exc))
                return {'CANCELLED'}
        node.location = position
        set_node_display(node, context.window_manager.openxsi_render_tree_new_display)
        for other in tree.nodes:
            other.select = other == node
        tree.nodes.active = node
        if preview and self.drop:
            from material_schematic import graph_view

            zoom, pan_x, pan_y = graph_view(preview)
            x, y = self.canvas_position
            node['openxsi_ice_drop_position'] = ((x-pan_x)/zoom, (y-pan_y)/zoom)
        from material_manager import active, viewport_graph
        pane = viewport_graph(context)
        if pane:
            pane.graph_clip=None
            material=active(pane)
            if self.drop and material and material.node_tree==tree:
                pane.node_placement=(material.as_pointer(),node.name,*self.canvas_position)
        context.area.tag_redraw()
        return {'FINISHED'}


NODE_SEARCH_ITEMS = tuple(sorted(
    list({node_type: (node_type, label, category) for category, entries in NODE_CATEGORIES for label, node_type in entries}.values()),
    key=lambda item: item[1].casefold()))


class OPENXSI_OT_render_tree_search_nodes(bpy.types.Operator):
    bl_idname = 'openxsi.render_tree_search_nodes'
    bl_label = 'Find Shader Node'
    bl_property = 'node_type'
    node_type: bpy.props.EnumProperty(items=NODE_SEARCH_ITEMS)

    @classmethod
    def poll(cls, context):
        return OPENXSI_OT_render_tree_add_node.poll(context)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        return bpy.ops.openxsi.render_tree_add_node(node_type=self.node_type)


def is_user_clip(image):
    if image is None or image.source not in {'FILE', 'GENERATED', 'SEQUENCE', 'MOVIE', 'TILED'}:
        return False
    nm = image.name
    if nm.startswith('_OpenXSI_') or nm in {'OpenXSI Matte Composite', 'Render Result', 'Viewer Node'}:
        return False
    return True


class OPENXSI_MT_render_tree_clips(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_clips'
    bl_label = 'Clips'

    def draw(self, context):
        if not OPENXSI_OT_render_tree_add_node.poll(context):
            self.layout.label(text='Open an editable material graph', icon='INFO')
            return
        self.layout.operator('image.open', text='New from File...', icon='FILE_FOLDER')
        self.layout.separator()
        images = sorted((image for image in bpy.data.images if is_user_clip(image)),
                        key=lambda image: image.name.casefold())
        if not images:
            self.layout.label(text='No image clips in this file')
        self.layout.operator_context = 'EXEC_DEFAULT'
        for image in images:
            action = self.layout.operator('openxsi.render_tree_add_node', text=image.name, icon='IMAGE_DATA')
            action.node_type = 'ShaderNodeTexImage'
            action.image_name = image.name


def node_category_menu(index, label, entries):
    name = f'OPENXSI_MT_render_tree_nodes_{index}'

    def draw(self, context):
        for lbl, node_type in entries:
            op = self.layout.operator('openxsi.render_tree_add_node', text=lbl)
            op.node_type = node_type
            if lbl.startswith('Redshift_'):
                op.node_label = lbl

    return type(name, (bpy.types.Menu,), {
        '__module__': __name__, 'bl_idname': name, 'bl_label': label, 'draw': draw,
    })


NODE_CATEGORY_MENUS = tuple(node_category_menu(index, label, entries)
                            for index, (label, entries) in enumerate(NODE_CATEGORIES))


class OPENXSI_MT_render_tree_nodes(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_nodes'
    bl_label = 'Nodes'

    def draw(self, context):
        if not OPENXSI_OT_render_tree_add_node.poll(context):
            self.layout.label(text='Open an editable material graph', icon='INFO')
            return
        for menu in NODE_CATEGORY_MENUS:
            self.layout.menu(menu.bl_idname)


class OPENXSI_PT_render_tree_browser(bpy.types.Panel):
    bl_idname = 'OPENXSI_PT_render_tree_browser'
    bl_label = 'Render Tree Nodes'
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = 'Tool'
    bl_order = -10

    @classmethod
    def poll(cls, context):
        return in_render_tree(context)

    def draw(self, context):
        layout = self.layout
        settings = context.window_manager
        layout.prop(settings, 'openxsi_render_tree_search', text='', icon='VIEWZOOM')
        layout.prop(settings, 'openxsi_render_tree_category', text='')
        if not OPENXSI_OT_render_tree_add_node.poll(context):
            layout.label(text='Open an editable material or world graph', icon='INFO')
            return
        groups = list(matching_nodes(settings.openxsi_render_tree_search,
                                    settings.openxsi_render_tree_category))
        if not groups:
            layout.label(text='No matching nodes')
        for name, entries in groups:
            column = layout.column(align=True)
            column.label(text=name)
            for label, node_type in entries:
                column.operator('openxsi.render_tree_add_node', text=label).node_type = node_type


DISPLAY_MODES = (
    ('EXPAND', 'Expand', ''),
    ('LINKED', 'Connections Only', ''),
    ('COLLAPSE', 'Collapse', ''),
)


def set_node_display(node, mode):
    node.hide = mode == 'COLLAPSE'
    if node.hide:
        return
    node.show_options = mode == 'EXPAND'
    for socket in (*node.inputs, *node.outputs):
        if socket.enabled:
            socket.hide = mode == 'LINKED' and not socket.is_linked


class OPENXSI_OT_render_tree_display(bpy.types.Operator):
    bl_idname = 'openxsi.render_tree_display'
    bl_label = 'Render Tree Node Display'
    bl_options = {'UNDO'}

    mode: bpy.props.EnumProperty(items=DISPLAY_MODES)
    selected_only: bpy.props.BoolProperty()
    color_by_role: bpy.props.BoolProperty()
    new_nodes: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return OPENXSI_OT_render_tree_add_node.poll(context)

    def execute(self, context):
        if self.new_nodes:
            context.window_manager.openxsi_render_tree_new_display = self.mode
        else:
            for node in context.space_data.edit_tree.nodes:
                if not self.selected_only or node.select:
                    set_node_display(node, self.mode)
                    if self.color_by_role and not node.use_custom_color:
                        if node.type == 'FRAME':
                            continue
                        node.use_custom_color = True
                        if node.type.startswith('OUTPUT') or node.type in {'TEX_IMAGE', 'TEX_ENVIRONMENT'}:
                            node.color = (.54,.36,.22)
                        elif any(socket.type == 'SHADER' for socket in node.outputs):
                            node.color = (.31,.46,.28)
                        else:
                            node.color = (.24,.42,.44)
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_render_tree_show(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_render_tree_show'
    bl_label = 'Show'

    def draw(self, context):
        layout = self.layout
        for selected_only in (False, True):
            target = 'Selected' if selected_only else 'All'
            for mode, label, _ in DISPLAY_MODES:
                action = layout.operator('openxsi.render_tree_display', text=f'{label} ({target})')
                action.mode = mode
                action.selected_only = selected_only
            layout.separator()
        layout.prop(context.window_manager, 'openxsi_render_tree_new_display', text='New Browser Nodes')
        layout.prop(context.space_data, 'show_region_ui', text='Sidebar')
        layout.prop(context.space_data.overlay, 'show_wire_color', text='Colored Connections')
        layout.operator('node.view_all', text='Frame Graph')


def draw_graph_context(self, context):
    if not in_render_tree(context):
        return
    layout = self.layout
    layout.separator()
    layout.operator('node.view_selected', text='Frame Selection')
    layout.operator('node.view_all', text='Frame All')
    for selected in (False, True):
        layout.separator()
        for mode, label, _ in DISPLAY_MODES:
            action = layout.operator('openxsi.render_tree_display',
                                     text=label + (' Selected' if selected else ' All'))
            action.mode = mode
            action.selected_only = selected


def draw_pane_chrome():
    context = bpy.context
    if in_render_tree(context) and not in_material_graph(context):
        from xsi_layout import draw_viewport_header_details
        draw_viewport_header_details(context, 'Render Tree')


def draw_header(self, context):
    layout = self.layout
    manager_graph = in_material_graph(context)
    from material_manager import viewport_graph
    viewport = viewport_graph(context)
    if manager_graph:
        layout.template_header()
    else:
        pane = layout.row(align=True)
        pane.label(text='   ')
        selector = pane.row(align=True)
        selector.ui_units_x = 6
        selector.menu('OPENXSI_MT_view', text='Render Tree  ▾')
    row = layout.row(align=True)
    space = context.space_data
    if manager_graph:
        row.label(text='Render Tree')
    if viewport:
        row.operator('openxsi.viewport_graph_mode', text='Compact Canvas' if viewport.native_graph else 'Shader Editor')
    if not viewport or viewport.native_graph:
        row.menu('OPENXSI_MT_render_tree_show', text='Show')
        row.menu('NODE_MT_view', text='View')
        row.menu('NODE_MT_add', text='Nodes')
        row.menu('NODE_MT_node', text='Node')
        row.operator('node.view_all', text='Frame All')
        compact = row.operator('openxsi.render_tree_display', text='Compact')
        compact.mode = 'LINKED'
        compact.color_by_role = True
    row.popover(panel='OPENXSI_PT_render_tree_browser', text='Browse Nodes')
    row.prop(space, 'show_region_ui', text='', icon='MENU_PANEL')
    layout.separator()
    row = layout.row(align=True)
    if manager_graph:
        from material_manager import active, state
        material = active(state(context))
        row.label(text=material.name if material else 'Select a material from the shelf')
        return
    row.menu('OPENXSI_MT_render_tree_source', text='World' if space.shader_type == 'WORLD' else 'Material')
    if space.shader_type == 'OBJECT':
        row.menu('OPENXSI_MT_render_tree_materials', text='Slots')
        row.menu('OPENXSI_MT_render_tree_library', text='Scene Materials')
    row.operator('openxsi.render_tree_target', text='', icon='FILE_REFRESH').action = 'REFRESH'
    graph = None if viewport and getattr(viewport,'graph_cleared',False) else space.edit_tree
    if graph is None:
        row.label(text='Choose a material or world')
    elif space.shader_type == 'WORLD':
        row.label(text=context.scene.world.name if not space.pin and context.scene.world else graph.name)
    else:
        owner = next((m for m in bpy.data.materials if m.node_tree == graph), None)
        row.label(text=owner.name if owner else graph.name)

CLASSES = (OPENXSI_OT_render_tree_target, OPENXSI_MT_render_tree_source,
           OPENXSI_MT_render_tree_materials, OPENXSI_OT_render_tree_add_node,
           OPENXSI_PT_render_tree_browser, OPENXSI_MT_render_tree_library,
           OPENXSI_OT_render_tree_display, OPENXSI_MT_render_tree_show,
           *NODE_CATEGORY_MENUS, OPENXSI_MT_render_tree_nodes,
           OPENXSI_OT_render_tree_search_nodes, OPENXSI_MT_render_tree_clips)


def register():
    global HEADER_HANDLE
    if not bpy.app.background:
        HEADER_HANDLE = bpy.types.SpaceNodeEditor.draw_handler_add(draw_pane_chrome, (), 'HEADER', 'POST_PIXEL')
    bpy.types.WindowManager.openxsi_render_tree_new_display = bpy.props.EnumProperty(
        name='New Nodes', items=DISPLAY_MODES, options={'SKIP_SAVE'})
    bpy.types.WindowManager.openxsi_render_tree_search = bpy.props.StringProperty(
        name='Search Shader Nodes', options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'})
    bpy.types.WindowManager.openxsi_render_tree_category = bpy.props.EnumProperty(
        name='Node Category', items=[('ALL', 'All Nodes', '')] +
        [(name, name, '') for name, _ in NODE_CATEGORIES], options={'SKIP_SAVE'})
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.NODE_MT_context_menu.append(draw_graph_context)


def unregister():
    global HEADER_HANDLE
    if HEADER_HANDLE is not None:
        bpy.types.SpaceNodeEditor.draw_handler_remove(HEADER_HANDLE, 'HEADER')
        HEADER_HANDLE = None
    bpy.types.NODE_MT_context_menu.remove(draw_graph_context)
    del bpy.types.WindowManager.openxsi_render_tree_new_display
    del bpy.types.WindowManager.openxsi_render_tree_search
    del bpy.types.WindowManager.openxsi_render_tree_category
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
