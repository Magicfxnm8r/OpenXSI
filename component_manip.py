"""Autodesk Softimage 2015 SP2 Component Manipulation parity layer.

Implements Softimage's Component Manipulation features from sculpting_AboutComponentManipulation.htm:
- Per-tool (S/R/T) and separate Object-vs-Component reference mode memory
- Separate Object-vs-Component COG (Center of Geometry) memory
- Component modes: Global, Local, View, Obj (Object), Ref, Plane
- Scale modifiers: Uni (Uniform, also temporary via Shift), Vol (Volume-preserving)
- Transform Components Independently in Local Mode (Transform menu + Preferences > Tools > Transform)
- Show Multiple Transformation Axes (Transform menu + Preferences > Tools > Transform)
- Cluster Reference Frame overlay (Camera Visibility Shift+S + Transform menu)
- Modify > Component > Relative Mode toggle
"""
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector, Matrix

DRAW_HANDLE = None

# Per-scene memory: scene_ptr -> {('OBJ'|'COMP', tool): orient_mode}
_MODE_MEMORY = {}
# Per-scene COG memory: scene_ptr -> {'OBJ': bool, 'COMP': bool}
_COG_MEMORY = {}
# Track last observed domain ('OBJ' or 'COMP') per scene for automatic COG & mode restoration
_LAST_DOMAIN = {}

REF_PLANES = (
    ('XZ', 'XZ Plane (Floor)', 'Transform in the horizontal XZ plane'),
    ('XY', 'XY Plane (Front)', 'Transform in the vertical XY plane'),
    ('YZ', 'YZ Plane (Right)', 'Transform in the vertical YZ plane'),
    ('VIEW', 'View Plane', 'Transform in the active 3D viewport plane'),
    ('CUSTOM', 'Custom Reference Plane', 'Use the active custom Reference orientation'),
)

ORIENT_ITEMS = (
    ('GLOBAL', 'Global', 'Scene global axes'),
    ('LOCAL', 'Local', 'Component / object local reference frame'),
    ('VIEW', 'View', 'Active 3D viewport plane'),
    ('OBJECT', 'Object', 'Parent object local coordinate system'),
    ('PARENT', 'Parent', 'Parent object coordinate system'),
    ('REF', 'Ref', 'Active reference plane / custom orientation'),
    ('PLANE', 'Plane', 'Drag across active reference plane / rotate around plane normal'),
)


def is_component_mode(context):
    obj = getattr(context, 'active_object', None)
    if obj and obj.mode == 'EDIT':
        return True
    try:
        sc = context.scene
        if sc and getattr(sc, 'openxsi_selection_intent', 'OBJECT') != 'OBJECT' and obj and obj.type in {'MESH', 'CURVE', 'SURFACE', 'LATTICE'}:
            return obj.mode == 'EDIT'
    except Exception:
        pass
    return False


def domain_key(context):
    return 'COMP' if is_component_mode(context) else 'OBJ'


def active_orient(context):
    sc = context.scene
    if not sc:
        return 'GLOBAL'
    val = getattr(sc, 'openxsi_orient_mode', '')
    if val:
        return val
    try:
        return __import__('coordinates').orientation_kind(context)
    except Exception:
        return 'GLOBAL'


def set_orient(context, mode, tool=None):
    sc = context.scene
    if not sc:
        return
    mode = str(mode).upper()
    if mode not in {'GLOBAL', 'LOCAL', 'VIEW', 'OBJECT', 'PARENT', 'REF', 'PLANE'}:
        return
    sc.openxsi_orient_mode = mode
    slot = sc.transform_orientation_slots[0]
    if mode == 'GLOBAL':
        slot.type = 'GLOBAL'
    elif mode == 'LOCAL':
        slot.type = 'LOCAL'
    elif mode == 'VIEW':
        slot.type = 'VIEW'
    elif mode == 'OBJECT':
        slot.type = 'LOCAL'
    elif mode == 'PARENT':
        slot.type = 'PARENT'
    elif mode == 'REF':
        try:
            slot.type = 'OpenXSI Reference'
        except TypeError:
            pass
    elif mode == 'PLANE':
        slot.type = 'VIEW' if sc.openxsi_ref_plane == 'VIEW' else 'GLOBAL'
    dom = domain_key(context)
    t = tool or getattr(sc, 'openxsi_transform_tool', 'TRANSLATE') or 'TRANSLATE'
    if t == 'NONE':
        t = 'TRANSLATE'
    _MODE_MEMORY.setdefault(sc.as_pointer(), {})[(dom, t)] = mode
    try:
        __import__('coordinates').ensure_orientation(context)
        __import__('transform_panel').configure_tool_keymaps(context)
    except Exception:
        pass
    for a in context.screen.areas:
        a.tag_redraw()


def restore_for_tool(context, tool):
    sc = context.scene
    if not sc:
        return
    dom = domain_key(context)
    mem = _MODE_MEMORY.get(sc.as_pointer(), {})
    saved = mem.get((dom, tool))
    if saved:
        # In Scale mode, View/Plane aren't Scale modes -> fall back gracefully to Global/Local
        if tool == 'SCALE' and saved in {'VIEW', 'PLANE'}:
            saved = 'LOCAL' if dom == 'COMP' else 'GLOBAL'
        set_orient(context, saved, tool=tool)
    else:
        cur = active_orient(context)
        if tool == 'SCALE' and cur in {'VIEW', 'PLANE'}:
            set_orient(context, 'LOCAL' if dom == 'COMP' else 'GLOBAL', tool=tool)


def set_cog(context, enabled):
    sc = context.scene
    if not sc:
        return
    dom = domain_key(context)
    _COG_MEMORY.setdefault(sc.as_pointer(), {})[dom] = bool(enabled)
    sc.tool_settings.transform_pivot_point = 'MEDIAN_POINT' if enabled else 'INDIVIDUAL_ORIGINS'
    for a in context.screen.areas:
        a.tag_redraw()


def sync_domain_memory(context):
    """Switch remembered COG and per-tool reference mode when entering/leaving Component Mode."""
    sc = context.scene
    if not sc:
        return
    dom = domain_key(context)
    sptr = sc.as_pointer()
    prev = _LAST_DOMAIN.get(sptr)
    if prev == dom:
        return
    # Save previous domain's COG state before switching
    if prev is not None:
        _COG_MEMORY.setdefault(sptr, {})[prev] = (sc.tool_settings.transform_pivot_point == 'MEDIAN_POINT')
    _LAST_DOMAIN[sptr] = dom
    # Restore new domain's remembered COG state (default True = COG ON)
    cog_on = _COG_MEMORY.get(sptr, {}).get(dom, True)
    sc.tool_settings.transform_pivot_point = 'MEDIAN_POINT' if cog_on else 'INDIVIDUAL_ORIGINS'
    # Restore new domain's remembered orientation for active tool
    tool = getattr(sc, 'openxsi_transform_tool', 'NONE')
    mem = _MODE_MEMORY.get(sptr, {})
    saved = mem.get((dom, tool if tool != 'NONE' else 'TRANSLATE'))
    if saved:
        set_orient(context, saved, tool=(tool if tool != 'NONE' else 'TRANSLATE'))
    elif dom == 'OBJ' and active_orient(context) == 'OBJECT':
        set_orient(context, 'LOCAL')
    elif dom == 'COMP' and active_orient(context) == 'PARENT':
        set_orient(context, 'OBJECT')


def ref_plane_basis(context):
    """Return a 3x3 world basis whose X/Z (or X/Y) span the active Reference Plane and Y is plane normal."""
    sc = context.scene
    plane = getattr(sc, 'openxsi_ref_plane', 'XZ') if sc else 'XZ'
    if plane == 'VIEW':
        rv = getattr(context, 'region_data', None)
        if not rv:
            area = __import__('xsi_layout').target_view(context)
            rv = area.spaces.active.region_3d if area else None
        if rv:
            vm = rv.view_rotation.to_matrix()
            # X = screen right, Y = screen normal (view forward), Z = screen up -> drag spans X & Z
            return Matrix((vm.col[0], vm.col[2], vm.col[1])).transposed()
    if plane == 'CUSTOM':
        slot = sc.transform_orientation_slots[0]
        if slot.custom_orientation:
            return slot.custom_orientation.matrix.copy()
    # Softimage Y-up world axes in Blender Z-up coordinates:
    # XSI X = (1,0,0), XSI Y = (0,0,1), XSI Z = (0,-1,0)
    if plane == 'XY':
        # Drag plane: XSI X (1,0,0) and XSI Y (0,0,1); normal = XSI Z (0,-1,0)
        return Matrix(((1, 0, 0), (0, -1, 0), (0, 0, 1))).transposed()
    if plane == 'YZ':
        # Drag plane: XSI Z (0,-1,0) and XSI Y (0,0,1); normal = XSI X (1,0,0)
        return Matrix(((0, -1, 0), (1, 0, 0), (0, 0, 1))).transposed()
    # Default 'XZ' (floor plane): XSI X (1,0,0), normal = XSI Y (0,0,1), XSI Z (0,-1,0)
    return Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))).transposed()


def _notice(context, text):
    try:
        __import__('footer_controls').notice(context, text)
    except Exception:
        pass


def _sync_to_user_prefs(sc):
    try:
        import preferences_ppg as pp
        xp = pp.load_xsi_prefs()
        xp['comp_indep_local'] = bool(sc.openxsi_comp_indep_local)
        xp['show_multi_axes'] = bool(sc.openxsi_show_multi_axes)
        pp.save_xsi_prefs(xp)
    except Exception:
        pass


def _load_from_user_prefs(sc):
    try:
        import preferences_ppg as pp
        xp = pp.load_xsi_prefs()
        if 'comp_indep_local' in xp:
            sc.openxsi_comp_indep_local = bool(xp['comp_indep_local'])
        if 'show_multi_axes' in xp:
            sc.openxsi_show_multi_axes = bool(xp['show_multi_axes'])
    except Exception:
        pass


class OPENXSI_OT_comp_manip_toggle(bpy.types.Operator):
    bl_idname = 'openxsi.comp_manip_toggle'
    bl_label = 'Component Manipulation Option'
    bl_description = 'Toggle Softimage Component Manipulation modes and modifiers'

    action: bpy.props.StringProperty()
    value: bpy.props.StringProperty(default='')

    def execute(self, context):
        sc = context.scene
        act = self.action
        if act == 'INDEP_LOCAL':
            sc.openxsi_comp_indep_local = not sc.openxsi_comp_indep_local
            _sync_to_user_prefs(sc)
            _notice(context, 'Transform Components Independently in Local Mode: ' + ('ON' if sc.openxsi_comp_indep_local else 'OFF'))
        elif act == 'MULTI_AXES':
            sc.openxsi_show_multi_axes = not sc.openxsi_show_multi_axes
            _sync_to_user_prefs(sc)
            _notice(context, 'Show Multiple Transformation Axes: ' + ('ON' if sc.openxsi_show_multi_axes else 'OFF'))
        elif act == 'CLUSTER_FRAME':
            sc.openxsi_show_cluster_frame = not sc.openxsi_show_cluster_frame
            _notice(context, 'Cluster Reference Frame: ' + ('ON' if sc.openxsi_show_cluster_frame else 'OFF'))
        elif act == 'UNI':
            sc.openxsi_scale_uni = not sc.openxsi_scale_uni
            if sc.openxsi_scale_uni:
                sc.openxsi_scale_vol = False
            _notice(context, 'Uniform Scaling (Uni): ' + ('ON' if sc.openxsi_scale_uni else 'OFF'))
        elif act == 'VOL':
            sc.openxsi_scale_vol = not sc.openxsi_scale_vol
            if sc.openxsi_scale_vol:
                sc.openxsi_scale_uni = False
            _notice(context, 'Volume Scaling (Vol): ' + ('ON' if sc.openxsi_scale_vol else 'OFF'))
        elif act == 'RELATIVE_MODE':
            sc.openxsi_comp_relative_mode = not sc.openxsi_comp_relative_mode
            _notice(context, 'Component Relative Mode: ' + ('ON (local component frame)' if sc.openxsi_comp_relative_mode else 'OFF (object center)'))
        elif act == 'REF_PLANE':
            if self.value == 'FROM_SEL':
                area = __import__('xsi_layout').target_view(context)
                if area:
                    with context.temp_override(area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
                        if bpy.ops.transform.create_orientation.poll():
                            bpy.ops.transform.create_orientation(name='OpenXSI Reference', use=True, overwrite=True)
                sc.openxsi_ref_plane = 'CUSTOM'
                set_orient(context, 'PLANE')
                _notice(context, 'Reference Plane set from selection')
            elif self.value in {'XY', 'YZ', 'XZ', 'VIEW', 'CUSTOM'}:
                sc.openxsi_ref_plane = self.value
                set_orient(context, 'PLANE')
                _notice(context, f'Reference Plane: {self.value}')
        for a in context.screen.areas:
            a.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_transform_ref_plane(bpy.types.Menu):
    bl_label = 'Reference Plane'

    def draw(self, context):
        sc = context.scene
        cur = getattr(sc, 'openxsi_ref_plane', 'XZ')
        for key, label, _ in REF_PLANES:
            op = self.layout.operator(
                'openxsi.comp_manip_toggle',
                text=label,
                icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF',
            )
            op.action = 'REF_PLANE'
            op.value = key
        self.layout.separator()
        op = self.layout.operator('openxsi.comp_manip_toggle', text='Set Reference Plane from Selection')
        op.action = 'REF_PLANE'
        op.value = 'FROM_SEL'


class OPENXSI_MT_transform_options(bpy.types.Menu):
    bl_label = 'Transform'

    def draw(self, context):
        sc = context.scene
        layout = self.layout

        def chk(label, action, state):
            op = layout.operator(
                'openxsi.comp_manip_toggle',
                text=label,
                icon='CHECKBOX_HLT' if state else 'CHECKBOX_DEHLT',
            )
            op.action = action

        chk('Transform Components Independently in Local Mode', 'INDEP_LOCAL', bool(sc.openxsi_comp_indep_local))
        chk('Relative Mode (Modify > Component)', 'RELATIVE_MODE', bool(sc.openxsi_comp_relative_mode))
        layout.separator()
        chk('Cluster Reference Frame', 'CLUSTER_FRAME', bool(sc.openxsi_show_cluster_frame))
        chk('Show Multiple Transformation Axes', 'MULTI_AXES', bool(sc.openxsi_show_multi_axes))
        layout.separator()
        layout.menu('OPENXSI_MT_transform_ref_plane', text='Reference Plane')
        layout.separator()
        chk('Uniform Scaling (Uni)', 'UNI', bool(sc.openxsi_scale_uni))
        chk('Volume Scaling (Vol)', 'VOL', bool(sc.openxsi_scale_vol))
        layout.separator()
        op_pd = layout.operator(
            'openxsi.object_pivot_action',
            text='Display Object Pivots',
            icon='CHECKBOX_HLT' if bool(getattr(sc, 'openxsi_show_object_pivots', False)) else 'CHECKBOX_DEHLT',
        )
        op_pd.action = 'TOGGLE_DISPLAY'
        op_pp = layout.operator('openxsi.object_pivot_action', text='Object Pivot Properties (Ctrl+K)...')
        op_pp.action = 'OPEN_PIVOT_PPG'
        op_pc = layout.operator('openxsi.object_pivot_action', text='Set Object Pivot to 3D Cursor')
        op_pc.action = 'SET_TO_CURSOR'
        op_pr = layout.operator('openxsi.object_pivot_action', text='Reset Object Pivot')
        op_pr.action = 'RESET'


def _draw_reference_frames():
    """Draw Softimage Cluster Reference Frame & Multiple Transformation Axes in 3D viewports."""
    ctx = bpy.context
    area = getattr(ctx, 'area', None)
    if not area or area.type != 'VIEW_3D':
        return
    scn = getattr(ctx, 'screen', None)
    if scn and (scn.get('openxsi_ppg_title') or scn.get('openxsi_material_manager') or scn.get('openxsi_material_window') or scn.get('openxsi_primitive_window') or scn.get('openxsi_floating_menu')):
        return
    try:
        if __import__('layout_state').is_toolbar(area) or __import__('xsi_explorer').state(area):
            return
    except Exception:
        pass
    sc = ctx.scene
    obj = ctx.active_object
    if not sc or not obj or obj.type != 'MESH' or obj.mode != 'EDIT':
        return
    show_cluster = bool(getattr(sc, 'openxsi_show_cluster_frame', False))
    show_multi = bool(getattr(sc, 'openxsi_show_multi_axes', False))
    if not (show_cluster or show_multi):
        return

    try:
        import component_cog as ccog
        frames = ccog.preview_frames(ctx, max_frames=96 if show_multi else 1)
    except Exception:
        return
    if not frames:
        return

    rv = area.spaces.active.region_3d
    axis_len = max(0.08, min(1.5, float(getattr(rv, 'view_distance', 8.0)) * 0.085))
    r_verts, g_verts, b_verts = [], [], []
    for pivot, basis in frames:
        if basis is None:
            continue
        r_verts.extend((pivot, pivot + basis.col[0].normalized() * axis_len))
        g_verts.extend((pivot, pivot + basis.col[1].normalized() * axis_len))
        b_verts.extend((pivot, pivot + basis.col[2].normalized() * axis_len))
    if not r_verts:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    prev_depth = gpu.state.depth_test_get()
    prev_lw = gpu.state.line_width_get()
    try:
        gpu.state.depth_test_set('NONE')
        gpu.state.line_width_set(2.0)
        for verts, col in (
            (r_verts, (0.96, 0.22, 0.18, 1.0)),
            (g_verts, (0.20, 0.88, 0.26, 1.0)),
            (b_verts, (0.18, 0.44, 0.98, 1.0)),
        ):
            batch = batch_for_shader(shader, 'LINES', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            batch.draw(shader)
    finally:
        gpu.state.depth_test_set(prev_depth)
        gpu.state.line_width_set(prev_lw)


def _domain_poll():
    try:
        ctx = bpy.context
        if ctx and ctx.scene:
            sync_domain_memory(ctx)
    except Exception:
        pass
    return 0.25


CLASSES = (
    OPENXSI_OT_comp_manip_toggle,
    OPENXSI_MT_transform_ref_plane,
    OPENXSI_MT_transform_options,
)


def register():
    global DRAW_HANDLE
    bpy.types.Scene.openxsi_comp_indep_local = bpy.props.BoolProperty(
        name='Transform Components Independently in Local Mode',
        default=False,
    )
    bpy.types.Scene.openxsi_show_multi_axes = bpy.props.BoolProperty(
        name='Show Multiple Transformation Axes',
        default=False,
    )
    bpy.types.Scene.openxsi_show_cluster_frame = bpy.props.BoolProperty(
        name='Cluster Reference Frame',
        default=False,
    )
    bpy.types.Scene.openxsi_scale_uni = bpy.props.BoolProperty(
        name='Uniform Scaling (Uni)',
        default=False,
    )
    bpy.types.Scene.openxsi_scale_vol = bpy.props.BoolProperty(
        name='Volume Scaling (Vol)',
        default=False,
    )
    bpy.types.Scene.openxsi_comp_relative_mode = bpy.props.BoolProperty(
        name='Relative Mode',
        default=False,
    )
    bpy.types.Scene.openxsi_ref_plane = bpy.props.EnumProperty(
        name='Reference Plane',
        items=REF_PLANES,
        default='XZ',
    )
    bpy.types.Scene.openxsi_orient_mode = bpy.props.EnumProperty(
        name='Transform Reference Mode',
        items=ORIENT_ITEMS,
        default='GLOBAL',
    )
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    try:
        import menu_system as ms
        ms.COMMANDS['Model/Modify/Component/Relative Mode'] = ('openxsi.comp_manip_toggle', {'action': 'RELATIVE_MODE'})
    except Exception:
        pass
    if bpy.context.scene:
        _load_from_user_prefs(bpy.context.scene)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_reference_frames, (), 'WINDOW', 'POST_VIEW')
    if not bpy.app.background and not bpy.app.timers.is_registered(_domain_poll):
        bpy.app.timers.register(_domain_poll, first_interval=0.5, persistent=True)


def unregister():
    global DRAW_HANDLE
    if bpy.app.timers.is_registered(_domain_poll):
        bpy.app.timers.unregister(_domain_poll)
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    for attr in (
        'openxsi_comp_indep_local',
        'openxsi_show_multi_axes',
        'openxsi_show_cluster_frame',
        'openxsi_scale_uni',
        'openxsi_scale_vol',
        'openxsi_comp_relative_mode',
        'openxsi_ref_plane',
        'openxsi_orient_mode',
    ):
        if hasattr(bpy.types.Scene, attr):
            delattr(bpy.types.Scene, attr)
