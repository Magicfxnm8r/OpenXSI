"""Softimage-style transform activation, independently remembered axis masks, and Object Pivot gizmo placement."""
import bpy

PREVIEWS = None
TOOLS = []
NAMES = {'SCALE': 'scale', 'ROTATE': 'rotate', 'TRANSLATE': 'translate'}


def axes(scene, tool):
    return tuple(getattr(scene, 'openxsi_axes_' + tool.lower()))


def set_axes(c, tool, index=-1, shift=False, ctrl=False):
    mask = list(axes(c.scene, tool))
    if index < 0:
        mask = [not v for v in mask] if ctrl else [True] * 3
    elif ctrl:
        mask[index] = not mask[index]
    elif shift:
        mask[index] = True
    else:
        mask = [i == index for i in range(3)]
    setattr(c.scene, 'openxsi_axes_' + tool.lower(), mask)
    activate(c, tool)
    return tuple(mask)


def activate(c, tool):
    c.scene.openxsi_transform_tool = tool
    __import__('coordinates').ensure_orientation(c)
    import xsi_layout
    area = xsi_layout.target_view(c)
    if area and not bpy.app.background:
        with c.temp_override(area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
            mode = c.mode
            name = 'openxsi.' + NAMES[tool] if mode in {'OBJECT', 'EDIT_MESH', 'EDIT_LATTICE', 'EDIT_CURVE', 'EDIT_SURFACE'} else 'builtin.' + {'TRANSLATE': 'move', 'ROTATE': 'rotate', 'SCALE': 'scale'}[tool]
            bpy.ops.wm.tool_set_by_id(name=name)
    for view in c.screen.areas:
        if view.type == 'VIEW_3D' and not __import__('layout_state').is_toolbar(view):
            view.spaces.active.show_gizmo = True
            view.spaces.active.show_gizmo_tool = True
            view.spaces.active.show_gizmo_context = True
    configure_tool_keymaps(c)
    for area in c.screen.areas:
        area.tag_redraw()


def configure_tool_keymaps(c):
    for config in c.window_manager.keyconfigs:
        for km in config.keymaps:
            if 'OpenXSI' not in km.name:
                continue
            for item in km.keymap_items:
                if item.idname == 'openxsi.axis_transform':
                    item.active = any(axes(c.scene, item.properties.tool))


class OPENXSI_OT_transform_axis(bpy.types.Operator):
    bl_idname = 'openxsi.transform_axis'
    bl_label = 'Transform Axes'
    bl_description = 'Click: one axis. Shift: add axis. Ctrl: toggle. Stacked icon: all axes; Ctrl toggles all'
    tool: bpy.props.EnumProperty(items=[(k, k, '') for k in NAMES])
    axis: bpy.props.IntProperty(default=-1, min=-1, max=2)

    def execute(self, c):
        set_axes(c, self.tool, self.axis)
        return {'FINISHED'}

    def invoke(self, c, event):
        set_axes(c, self.tool, self.axis, event.shift, event.ctrl)
        return {'FINISHED'}


def icon(index, enabled):
    return PREVIEWS[str(index) if enabled else 'off'].icon_id if PREVIEWS else 0


class OPENXSI_GGT_transform(bpy.types.GizmoGroup):
    bl_idname = 'OPENXSI_GGT_transform'
    bl_label = 'OpenXSI Transform Handles'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT'}

    @classmethod
    def poll(cls, c):
        import layout_state
        return bool(
            c.area and not layout_state.is_toolbar(c.area)
            and c.active_object and c.active_object.select_get()
            and c.scene.openxsi_transform_tool != 'NONE'
            and (c.workspace.name.startswith('OpenXSI') or c.screen.get('openxsi_left_toolbar', False))
        )

    def build(self, c):
        for gizmo in list(self.gizmos):
            self.gizmos.remove(gizmo)
        self.tool = c.scene.openxsi_transform_tool
        self.handles = []
        self.operators = []
        for i, color in enumerate([(1, .08, .05), (.05, 1, .08), (.08, .2, 1)]):
            gizmo = self.gizmos.new('GIZMO_GT_dial_3d' if self.tool == 'ROTATE' else 'GIZMO_GT_arrow_3d')
            if self.tool != 'ROTATE':
                gizmo.draw_style = 'BOX' if self.tool == 'SCALE' else 'NORMAL'
            gizmo.color = color
            gizmo.alpha = 1
            gizmo.color_highlight = (1, 1, .1)
            gizmo.alpha_highlight = 1
            gizmo.line_width = 2
            gizmo.scale_basis = .85
            op = gizmo.target_set_operator('openxsi.axis_transform')
            op.tool = self.tool
            op.axis = i
            op.release_confirm = True
            self.handles.append(gizmo)
            self.operators.append(op)

    def setup(self, c):
        self.build(c)

    def draw_prepare(self, c):
        from mathutils import Matrix, Vector
        if self.tool != c.scene.openxsi_transform_tool:
            self.build(c)
        obj = c.active_object
        pivot = obj.matrix_world.translation.copy()
        if obj.type == 'MESH' and obj.mode == 'EDIT':
            import bmesh
            vertices = [v for v in bmesh.from_edit_mesh(obj.data).verts if v.select]
            if vertices:
                pivot = obj.matrix_world @ (sum((v.co for v in vertices), Vector()) / len(vertices))
        elif obj.type == 'LATTICE' and obj.mode == 'EDIT':
            points = [p.co_deform for p in obj.data.points if p.select]
            if points:
                pivot = obj.matrix_world @ (sum(points, Vector()) / len(points))
        elif obj.type in {'CURVE', 'SURFACE'} and obj.mode == 'EDIT':
            points = [
                p.co if s.type == 'BEZIER' else Vector(p.co[:3])
                for s in obj.data.splines
                for p in (s.bezier_points if s.type == 'BEZIER' else s.points)
                if (p.select_control_point if s.type == 'BEZIER' else p.select)
            ]
            if points:
                pivot = obj.matrix_world @ (sum(points, Vector()) / len(points))
        elif c.scene.tool_settings.transform_pivot_point == 'CURSOR':
            pivot = c.scene.cursor.location.copy()
        else:
            # Softimage Object Mode: use active Object Pivot (unless overridden by CURSOR/Ref/multi-COG)
            try:
                obj_piv = __import__('object_pivot').effective_manipulation_pivot(c, obj)
                if obj_piv is not None:
                    pivot = obj_piv
                elif len(c.selected_objects) > 1:
                    pivot = sum((o.matrix_world.translation for o in c.selected_objects), Vector()) / len(c.selected_objects)
            except Exception:
                if len(c.selected_objects) > 1:
                    pivot = sum((o.matrix_world.translation for o in c.selected_objects), Vector()) / len(c.selected_objects)
        if obj.mode == 'EDIT' and c.scene.tool_settings.transform_pivot_point == 'INDIVIDUAL_ORIGINS' and __import__('coordinates').orientation_kind(c) != 'LOCAL':
            pivot = obj.matrix_world.translation.copy()
        if __import__('component_cog').needed(c) and __import__('coordinates').orientation_kind(c) == 'LOCAL':
            cog = __import__('component_cog').active_frame(c)
            if cog:
                pivot = cog[0]
        basis = __import__('coordinates').basis(c)
        mask = axes(c.scene, self.tool)
        for i, (gizmo, op) in enumerate(zip(self.handles, self.operators)):
            direction = basis.col[i].normalized()
            rotation = Vector((0, 0, 1)).rotation_difference(direction).to_matrix().to_4x4()
            gizmo.matrix_basis = Matrix.Translation(pivot) @ rotation
            gizmo.hide = not mask[i]
            op.tool = self.tool
            op.axis = i
            op.release_confirm = True


def register():
    global PREVIEWS
    bpy.types.Scene.openxsi_transform_tool = bpy.props.EnumProperty(items=[(k, k, '') for k in ['NONE', *NAMES]], default='NONE')
    for tool in NAMES:
        setattr(bpy.types.Scene, 'openxsi_axes_' + tool.lower(), bpy.props.BoolVectorProperty(size=3, default=(True, True, True)))
    bpy.utils.register_class(OPENXSI_OT_transform_axis)
    bpy.utils.register_class(OPENXSI_GGT_transform)
    if bpy.app.background:
        return
    from bpy.utils import previews
    PREVIEWS = previews.new()
    for key, color in [('0', (.95, .18, .15, 1)), ('1', (.2, .85, .25, 1)), ('2', (.15, .4, 1, 1)), ('off', (.53, .53, .53, 1))]:
        preview = PREVIEWS.new(key)
        preview.icon_size = (16, 16)
        preview.icon_pixels_float = [
            v for y in range(16) for x in range(16)
            for v in ((.2, .2, .2, 1) if x in {1, 14} or y in {1, 14} else (color if 1 < x < 14 and 1 < y < 14 else (0, 0, 0, 0)))
        ]
    for mode in ['OBJECT', 'EDIT_MESH', 'EDIT_LATTICE', 'EDIT_CURVE', 'EDIT_SURFACE']:
        for tool, label in [('SCALE', 'Scale'), ('ROTATE', 'Rotate'), ('TRANSLATE', 'Translate')]:
            cls = type('OPENXSI_WST_' + tool + '_' + mode, (bpy.types.WorkSpaceTool,), {
                'bl_space_type': 'VIEW_3D', 'bl_context_mode': mode, 'bl_idname': 'openxsi.' + NAMES[tool],
                'bl_widget': 'OPENXSI_GGT_transform', 'bl_label': 'OpenXSI ' + label,
                'bl_description': 'Drag using the active axes from the Transform panel',
                'bl_icon': 'ops.transform.' + {'SCALE': 'resize', 'ROTATE': 'rotate', 'TRANSLATE': 'translate'}[tool],
                'bl_keymap': (('openxsi.axis_transform', {'type': 'LEFTMOUSE', 'value': 'CLICK_DRAG'}, {'properties': [('tool', tool), ('release_confirm', True)]}),),
            })
            bpy.utils.register_tool(cls, after={'builtin.move'}, separator=False, group=False)
            TOOLS.append(cls)


def unregister():
    global PREVIEWS
    for cls in reversed(TOOLS):
        bpy.utils.unregister_tool(cls)
    TOOLS.clear()
    if PREVIEWS:
        from bpy.utils import previews
        previews.remove(PREVIEWS)
        PREVIEWS = None
    bpy.utils.unregister_class(OPENXSI_GGT_transform)
    bpy.utils.unregister_class(OPENXSI_OT_transform_axis)
    del bpy.types.Scene.openxsi_transform_tool
    for tool in NAMES:
        delattr(bpy.types.Scene, 'openxsi_axes_' + tool.lower())
