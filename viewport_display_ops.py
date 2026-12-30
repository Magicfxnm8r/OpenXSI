"""Softimage 2015 Camera Viewport Display menu flags, Bounding Box, Depth Cue, Fast Playback, and Ghosting."""
import bpy
import gpu
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader

FLAGS = (
    'override_obj_props',
    'fast_manip',
    'fast_playback',
    'mixer_ghosting',
    'anim_ghosting',
    'skel_ghosting',
    'depth_cue',
)

# Per-space state keyed by space.as_pointer().
SPACE_STATE = {}
BBOX_BACKUP = {}       # obj.as_pointer() -> previous display_type
OVERRIDE_BACKUP = {}   # obj.as_pointer() -> previous display_type
PLAYBACK_BACKUP = {}   # space_ptr -> (shading_type, color_type, light)
GHOST_HANDLE = None
GHOST_CACHE = {}       # (frame, obj_ptr) -> list of (p0, p1)
GHOST_SIG = None


def get_state(space):
    ptr = space.as_pointer()
    st = SPACE_STATE.get(ptr)
    if st is None:
        st = {k: False for k in FLAGS}
        st['override_obj_props'] = True
        st['bbox_mode'] = False
        SPACE_STATE[ptr] = st
    return st


def is_flag(space, flag):
    return bool(get_state(space).get(flag, False))


def _iter_meshes(scene):
    for obj in scene.objects:
        if obj.type == 'MESH' and not obj.hide_viewport:
            yield obj


def apply_bbox(scene, space, enable):
    st = get_state(space)
    st['bbox_mode'] = bool(enable)
    if enable:
        for obj in _iter_meshes(scene):
            ptr = obj.as_pointer()
            if ptr not in BBOX_BACKUP:
                BBOX_BACKUP[ptr] = obj.display_type
            obj.display_type = 'BOUNDS'
    else:
        for obj in scene.objects:
            ptr = obj.as_pointer()
            if ptr in BBOX_BACKUP:
                obj.display_type = BBOX_BACKUP.pop(ptr)


def _apply_override_props(scene, enable):
    if enable:
        for obj in scene.objects:
            ptr = obj.as_pointer()
            if ptr in OVERRIDE_BACKUP:
                obj.display_type = OVERRIDE_BACKUP.pop(ptr)
    else:
        # Leave object-level display overrides intact (nothing forced).
        pass


def _apply_fast_manip(space, enable):
    sh = space.shading
    if enable:
        sh.show_shadows = False
        sh.show_cavity = False
        sh.show_object_outline = False
    else:
        sh.show_object_outline = True


def _apply_depth_cue(space, enable):
    sh = space.shading
    if enable:
        sh.show_cavity = True
        sh.cavity_type = 'BOTH'
        sh.cavity_ridge_factor = 1.0
        sh.cavity_valley_factor = 1.0
        sh.show_shadows = True
        sh.shadow_intensity = 0.35
    else:
        sh.show_cavity = False
        sh.show_shadows = False


def _object_edges(eval_obj, depsgraph):
    """Collect world-space edge pairs for an evaluated mesh or armature."""
    edges = []
    if eval_obj.type == 'MESH':
        mesh = eval_obj.to_mesh(preserve_all_data_layers=False, depsgraph=depsgraph)
        try:
            mw = eval_obj.matrix_world
            verts = mesh.vertices
            # Cap extremely dense meshes so viewport ghosting stays responsive.
            step = max(1, len(mesh.edges) // 1500)
            for idx in range(0, len(mesh.edges), step):
                e = mesh.edges[idx]
                edges.append(tuple(mw @ verts[e.vertices[0]].co))
                edges.append(tuple(mw @ verts[e.vertices[1]].co))
        finally:
            eval_obj.to_mesh_clear()
    elif eval_obj.type == 'ARMATURE' and eval_obj.pose:
        mw = eval_obj.matrix_world
        for pb in eval_obj.pose.bones:
            edges.append(tuple(mw @ pb.head))
            edges.append(tuple(mw @ pb.tail))
    return edges


def _is_animated(obj):
    if obj.animation_data and (obj.animation_data.action or obj.animation_data.nla_tracks):
        return True
    if obj.parent and _is_animated(obj.parent):
        return True
    return bool(obj.constraints)


def _draw_ghosts():
    context = bpy.context
    if context.screen and (context.screen.get(DISPLAY_WINDOW_FLAG) or context.screen.get('openxsi_camera_roto_window') or context.screen.get('openxsi_ppg_title')):
        return
    space = context.space_data
    if not space or space.type != 'VIEW_3D':
        return
    st = SPACE_STATE.get(space.as_pointer())
    if not st:
        return
    show_anim = st.get('anim_ghosting') or st.get('mixer_ghosting')
    show_skel = st.get('skel_ghosting')
    if not (show_anim or show_skel):
        return
    scene = context.scene
    cur = scene.frame_current
    targets = [
        o for o in (context.selected_objects or scene.objects)
        if not o.hide_viewport and not o.hide_get()
        and (
            (show_skel and o.type == 'ARMATURE')
            or (show_anim and o.type == 'MESH' and _is_animated(o))
        )
    ]
    if not targets:
        return

    global GHOST_SIG
    sig = (scene.as_pointer(), cur, tuple(o.as_pointer() for o in targets), show_anim, show_skel)
    if sig != GHOST_SIG:
        GHOST_CACHE.clear()
        GHOST_SIG = sig
        offsets = (-10, -5, 5, 10)
        try:
            for off in offsets:
                f = max(scene.frame_start, min(scene.frame_end, cur + off))
                if f == cur:
                    continue
                scene.frame_set(f)
                dg = bpy.context.evaluated_depsgraph_get()
                for obj in targets:
                    ev = obj.evaluated_get(dg)
                    pts = _object_edges(ev, dg)
                    if pts:
                        GHOST_CACHE[(off, obj.as_pointer())] = pts
        finally:
            scene.frame_set(cur)

    if not GHOST_CACHE:
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    blend = gpu.state.blend_get()
    depth = gpu.state.depth_test_get()
    try:
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('LESS_EQUAL')
        shader.bind()
        for (off, _ptr), pts in GHOST_CACHE.items():
            # Softimage ghost colors: muted crimson before, muted slate-blue after.
            alpha = 0.55 if abs(off) == 5 else 0.30
            color = (0.72, 0.24, 0.22, alpha) if off < 0 else (0.28, 0.44, 0.78, alpha)
            shader.uniform_float('color', color)
            batch_for_shader(shader, 'LINES', {'pos': pts}).draw(shader)
    finally:
        gpu.state.blend_set(blend)
        gpu.state.depth_test_set(depth)


def _playback_timer():
    wm = bpy.context.window_manager
    if not wm:
        return 0.2
    for window in wm.windows:
        screen = window.screen
        if not screen:
            continue
        playing = screen.is_animation_playing
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            sp = area.spaces.active
            ptr = sp.as_pointer()
            st = SPACE_STATE.get(ptr)
            if not st or not st.get('fast_playback'):
                if ptr in PLAYBACK_BACKUP:
                    s_type, c_type, light = PLAYBACK_BACKUP.pop(ptr)
                    sp.shading.type = s_type
                    sp.shading.color_type = c_type
                    sp.shading.light = light
                    area.tag_redraw()
                continue
            if playing and ptr not in PLAYBACK_BACKUP:
                PLAYBACK_BACKUP[ptr] = (sp.shading.type, sp.shading.color_type, sp.shading.light)
                sp.shading.type = 'WIREFRAME'
                area.tag_redraw()
            elif not playing and ptr in PLAYBACK_BACKUP:
                s_type, c_type, light = PLAYBACK_BACKUP.pop(ptr)
                sp.shading.type = s_type
                sp.shading.color_type = c_type
                sp.shading.light = light
                area.tag_redraw()
    return 0.15


class OPENXSI_OT_display_flag(bpy.types.Operator):
    bl_idname = 'openxsi.display_flag'
    bl_label = 'Toggle Viewport Display Flag'
    bl_description = 'Toggle Softimage-style viewport display option'
    flag: bpy.props.StringProperty()

    def execute(self, context):
        space = context.space_data
        if not space or space.type != 'VIEW_3D':
            return {'CANCELLED'}
        if self.flag == 'headlight':
            sh = space.shading
            if sh.type in {'MATERIAL', 'RENDERED'}:
                sh.use_scene_lights = not sh.use_scene_lights
            else:
                sh.light = 'FLAT' if sh.light == 'STUDIO' else 'STUDIO'
            context.area.tag_redraw()
            return {'FINISHED'}
        if self.flag not in FLAGS:
            return {'CANCELLED'}
        st = get_state(space)
        val = not st[self.flag]
        st[self.flag] = val
        if self.flag == 'override_obj_props':
            _apply_override_props(context.scene, val)
        elif self.flag == 'fast_manip':
            _apply_fast_manip(space, val)
        elif self.flag == 'depth_cue':
            _apply_depth_cue(space, val)
        elif self.flag in {'anim_ghosting', 'mixer_ghosting', 'skel_ghosting'}:
            global GHOST_SIG
            GHOST_SIG = None
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_realtime_shaders(bpy.types.Menu):
    bl_label = 'Realtime Shaders'

    def draw(self, context):
        sh = context.space_data.shading
        layout = self.layout
        op = layout.operator('openxsi.viewport_shading', text='Material Preview (EEVEE)',
                             icon='RADIOBUT_ON' if sh.type == 'MATERIAL' else 'RADIOBUT_OFF')
        op.shade = 'MATERIAL'
        layout.separator()
        for value, label in [('STUDIO', 'Studio / Headlight'), ('MATCAP', 'MatCap'), ('FLAT', 'Constant / Flat')]:
            op = layout.operator('wm.context_set_enum', text=label,
                                 icon='RADIOBUT_ON' if sh.light == value else 'RADIOBUT_OFF')
            op.data_path = 'space_data.shading.light'
            op.value = value
        layout.separator()
        layout.prop(sh, 'use_scene_lights', text='Use Scene Lights')
        layout.prop(sh, 'use_scene_world', text='Use Scene World')
        layout.prop(sh, 'show_cavity', text='Ambient Occlusion / Cavity')


@persistent
def _reset_caches(_):
    global GHOST_SIG
    SPACE_STATE.clear()
    BBOX_BACKUP.clear()
    OVERRIDE_BACKUP.clear()
    PLAYBACK_BACKUP.clear()
    GHOST_CACHE.clear()
    GHOST_SIG = None


DISPLAY_WINDOW_FLAG = 'openxsi_camera_display_window'
DISPLAY_TARGET = {}  # {'screen_ptr': ..., 'area_ptr': ..., 'space_ptr': ...}


def _resolve_target_view(fallback_context=None):
    info = DISPLAY_TARGET
    for win in bpy.context.window_manager.windows:
        if win.screen is None:
            continue
        if info.get('screen_ptr') and win.screen.as_pointer() != info['screen_ptr']:
            continue
        for area in win.screen.areas:
            if area.type == 'VIEW_3D' and area.spaces.active.as_pointer() == info.get('space_ptr'):
                return win, area, area.spaces.active
    if fallback_context and fallback_context.area and fallback_context.area.type == 'VIEW_3D':
        return fallback_context.window, fallback_context.area, fallback_context.space_data
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D' and not __import__('layout_state').is_toolbar(area):
                return win, area, area.spaces.active
    return None, None, None


DISP_PPG_HITS = {}   # window_ptr -> Painter
DISP_PPG_MODALS = set()
DISP_PPG_DRAW = None


def _draw_display_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(DISPLAY_WINDOW_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    import softimage_ppg as ppg
    from viewport_behavior import display_mode

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx = 6
    gw = lw - 12
    ix = gx + 8
    iw = gw - 16
    bx = ix + 132
    sc = context.scene
    _, _, space = _resolve_target_view()

    p.background('Camera Display')
    tab = sc.openxsi_camdisp_tab
    y = p.tabs(46, [
        ('OPTIONS', 'Options'),
        ('HQ', 'High Quality'),
        ('MODES', 'Modes'),
        ('PERF', 'Performance'),
        ('GHOSTING', 'Ghosting'),
    ], tab)
    if space is None:
        p.text(12, y + 10, 'No active 3D viewport found', size=10.5)
        DISP_PPG_HITS[context.window.as_pointer()] = p
        return

    sh = space.shading
    ov = space.overlay
    st = get_state(space)

    if tab == 'OPTIONS':
        cur_mode = display_mode(space)
        # 1. Wireframe Mode
        p.group(gx, y, gw, 52, 'Wireframe Mode')
        ry = y + 15
        p.checkbox_right(ix, ry, iw, 'SIMP_SUBDIV_WF', 'Show Simplified Subdivision Wireframe', bool(st.get('simp_subdiv_wf', True)))
        ry += 17
        wf_label = 'Object Diffuse Color' if sh.wireframe_color_type == 'OBJECT' else 'Object Wireframe Color'
        p.choice(ix, ry, iw, 'COLOR_TYPE', 'Wireframe Color', wf_label, box_x=bx - 16)
        y += 57

        # 2. Shaded Mode
        p.group(gx, y, gw, 152, 'Shaded Mode')
        ry = y + 15
        xray_prop = 'show_xray_wireframe' if sh.type == 'WIREFRAME' else 'show_xray'
        alpha_prop = 'xray_alpha_wireframe' if sh.type == 'WIREFRAME' else 'xray_alpha'
        xray_on = bool(getattr(sh, xray_prop))
        p.checkbox_right(ix, ry, iw, 'XRAY', 'XRay Mode', xray_on)
        ry += 18
        xr_type = st.get('xray_type', 'Overlay')
        p.choice(ix, ry, iw, 'XRAY_TYPE', 'XRay Display Type', xr_type, box_x=bx + 20)
        ry += 20
        p.checkbox_right(ix, ry, iw, 'ENABLE_TRANS', 'Enable Transparency', bool(st.get('enable_trans', True)))
        ry += 18
        p.choice(ix, ry, iw, 'SORT_TRANS', 'Sort Transparent By', st.get('sort_trans', 'Min Depth'), box_x=bx + 20)
        ry += 20
        p.choice(ix, ry, iw, 'HL_COLOR', 'Hidden Line Surface Color', st.get('hl_color', 'Background Color'), box_x=bx + 20)
        ry += 20
        p.choice(ix, ry, iw, 'VERT_COLOR', 'Vertex Color', st.get('vert_color', 'Show RGB Color'), box_x=bx + 20)
        ry += 20
        p.checkbox_right(ix, ry, iw, 'DECAL_ALPHA', 'Blend Using Alpha In Texture Decal', bool(st.get('decal_alpha', False)), enabled=(cur_mode == 'DECAL'))
        y += 157

        # 3. Shaded Mode Wireframe Highlight
        p.group(gx, y, gw, 146, 'Shaded Mode Wireframe Highlight')
        ry = y + 15
        p.checkbox_right(ix, ry, iw, 'OUTLINE', 'Show Wireframe on Selected Objects', bool(sh.show_object_outline))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'WIRE_SHADED', 'Show Wireframe on Unselected Objects', bool(ov.show_wireframes))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'TRANS_SEL_WF', 'Show Transparent Selected Wireframe', bool(st.get('trans_sel_wf', False)))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'SIMP_SUBDIV_SH', 'Show Simplified Subdivision Wireframe', bool(st.get('simp_subdiv_sh', True)))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'SUBDIV_HULL', 'Show Subdivision Surface when Hull Visible', bool(st.get('subdiv_hull', True)))
        ry += 18
        p.number_pill(ix, ry, iw, 'WF_WIDTH', 'Wireframe Highlight Line Width', str(int(st.get('wf_width', 1))), box_x=iw - 46)
        ry += 20
        p.slider(ix, ry, iw, 'XRAY_ALPHA', 'Wireframe Highlight Opacity', float(getattr(sh, alpha_prop)), 0.0, 1.0, fmt='{:.2g}', box_x=bx + 54, val_w=46, dot=False)
        y += 151

        # 4. Depth-Cue/Fog
        p.group(gx, y, gw, 152, 'Depth-Cue/Fog')
        fog_on = bool(st.get('depth_cue'))
        ry = y + 15
        p.checkbox_right(ix, ry, iw, 'FLAG:depth_cue', 'Enable Fog', fog_on)
        ry += 18
        p.choice(ix, ry, iw, 'FOG_FALLOFF', 'Falloff', st.get('fog_falloff', 'Linear'), box_x=bx + 20)
        ry += 20
        fog_range = st.get('fog_range', 'Scene')
        p.choice(ix, ry, iw, 'FOG_RANGE', 'Depth-Cue Range', fog_range, box_x=bx + 20)
        ry += 20
        custom_rng = (fog_range == 'Custom')
        p.number_pill(ix, ry, iw, 'FOG_START', 'Start Distance', str(st.get('fog_start', 10)), box_x=bx + 20, enabled=custom_rng, dot=True)
        ry += 20
        p.number_pill(ix, ry, iw, 'FOG_END', 'End Distance', str(st.get('fog_end', 100)), box_x=bx + 20, enabled=custom_rng, dot=True)
        ry += 21
        p.rgb_color(ix, ry, iw, 'Fog Color', tuple(st.get('fog_color', (0.498, 0.498, 0.498))), key_prefix='FOG', enabled=True)
        y += 157

        # 5. Head Light (overrides all other lights)
        headlight_on = (not sh.use_scene_lights) if sh.type in {'MATERIAL', 'RENDERED'} else (sh.light == 'STUDIO')
        p.group(gx, y, gw, 96, 'Head Light (overrides all other lights)')
        ry = y + 15
        half = iw * 0.5 - 6
        p.checkbox_right(ix, ry, half, 'FLAG:headlight', 'Enable Head Light', headlight_on)
        p.checkbox_right(ix + half + 12, ry, half, 'HL_SPEC', 'Specular', bool(st.get('hl_spec', False)), enabled=headlight_on)
        ry += 19
        p.slider(ix, ry, iw, 'HL_INT', 'Intensity', float(st.get('hl_intensity', 0.75)), 0.0, 2.0, fmt='{:.2f}', box_x=bx + 20, val_w=46, enabled=headlight_on, dot=False)
        ry += 20
        p.slider(ix, ry, iw, 'HL_AZ', 'Azimuth', float(st.get('hl_azimuth', 0.0)), -90.0, 90.0, fmt='{:.0f}', box_x=bx + 20, val_w=46, enabled=headlight_on, dot=False)
        ry += 20
        p.slider(ix, ry, iw, 'HL_EL', 'Elevation', float(st.get('hl_elevation', 30.0)), -90.0, 90.0, fmt='{:.0f}', box_x=bx + 20, val_w=46, enabled=headlight_on, dot=False)

    elif tab == 'HQ':
        p.group(gx, y, gw, 72, 'High Quality Viewport')
        ry = y + 16
        p.checkbox_right(ix, ry, iw, 'SHADE_HQ', 'Enable', bool(sh.type == 'RENDERED'))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'SCENE_LIGHTS', 'Use Scene Lights', bool(sh.use_scene_lights))
        ry += 17
        p.checkbox_right(ix, ry, iw, 'SCENE_WORLD', 'Use Scene World', bool(sh.use_scene_world))
        y += 80
        p.group(gx, y, gw, 40, 'Shadows')
        p.checkbox_right(ix, y + 16, iw, 'SHADOWS', 'Enable Shadows', bool(sh.show_shadows))
        y += 48
        p.group(gx, y, gw, 82, 'Ambient Occlusion')
        ry = y + 16
        p.checkbox_right(ix, ry, iw, 'CAVITY', 'Enable Ambient Occlusion', bool(sh.show_cavity))
        ry += 20
        p.slider(ix, ry, iw, 'CAVITY_RIDGE', 'Ridge', float(sh.cavity_ridge_factor), 0.0, 2.5, box_x=bx, val_w=46)
        ry += 21
        p.slider(ix, ry, iw, 'CAVITY_VALLEY', 'Valley', float(sh.cavity_valley_factor), 0.0, 2.5, box_x=bx, val_w=46)

    elif tab == 'MODES':
        cur = display_mode(space)
        p.group(gx, y, gw, 40, 'Mixed Viewing Mode')
        p.checkbox_right(ix, y + 16, iw, 'FLAG:override_obj_props', 'Override Object Properties', bool(st.get('override_obj_props')))
        y += 48
        p.group(gx, y, gw, 122, 'Display Mode')
        bw = (iw - 8) * 0.5
        modes = (
            ('BOUNDING_BOX', 'Bounding Box'), ('WIREFRAME', 'Wireframe'),
            ('HIDDEN_LINE', 'Hidden Line Removal'), ('CONSTANT', 'Constant'),
            ('SOLID', 'Shaded'), ('TEXTURED', 'Textured'),
            ('DECAL', 'Textured Decal'), ('RENDERED', 'High Quality'),
        )
        for i, (mkey, mlabel) in enumerate(modes):
            p.button(ix + (i % 2) * (bw + 8), y + 18 + (i // 2) * 24, bw, 20, f'SHADE:{mkey}', mlabel, active=(cur == mkey))
        y += 130
        p.group(gx, y, gw, 44, 'Construction History')
        p.text(ix, y + 18, 'Construction Level Viewing Mode: Result (top)', size=10.5, color=ppg.COLORS['muted'])

    elif tab == 'PERF':
        p.group(gx, y, gw, 40, 'Culling')
        p.checkbox_right(ix, y + 16, iw, 'BACKFACE', 'Backface Culling', bool(sh.show_backface_culling))
        y += 48
        p.group(gx, y, gw, 58, 'Fast Playback')
        p.checkbox_right(ix, y + 16, iw, 'FLAG:fast_manip', 'Fast Manipulation', bool(st.get('fast_manip')))
        p.checkbox_right(ix, y + 34, iw, 'FLAG:fast_playback', 'Fast Playback (2D|3D Wireframe)', bool(st.get('fast_playback')))
        y += 66
        p.group(gx, y, gw, 60, 'Grid & Axes')
        p.checkbox(ix, y + 16, 'OV:show_floor', 'Floor Grid', bool(ov.show_floor))
        p.checkbox(ix + 140, y + 16, 'OV:show_ortho_grid', 'Ortho Grid', bool(ov.show_ortho_grid))
        p.checkbox(ix, y + 35, 'OV:show_axis_x', 'X Axis', bool(ov.show_axis_x))
        p.checkbox(ix + 95, y + 35, 'OV:show_axis_z', 'Y Axis', bool(ov.show_axis_z))
        p.checkbox(ix + 190, y + 35, 'OV:show_axis_y', 'Z Axis', bool(ov.show_axis_y))
        y += 68
        p.group(gx, y, gw, 148, 'Overlays & Object Visibility')
        p.checkbox(ix, y + 16, 'OV:show_overlays', 'Overlays', bool(ov.show_overlays))
        p.checkbox(ix + 140, y + 16, 'OV:show_extras', 'Cameras / Lights', bool(ov.show_extras))
        p.checkbox(ix, y + 34, 'OV:show_relationship_lines', 'Relationships', bool(ov.show_relationship_lines))
        p.checkbox(ix + 140, y + 34, 'OV:show_stats', 'Statistics', bool(ov.show_stats))
        p.checkbox(ix, y + 52, 'SC:openxsi_show_cluster_frame', 'Cluster Reference Frame', bool(getattr(bpy.context.scene, 'openxsi_show_cluster_frame', False)))
        p.checkbox(ix + 140, y + 52, 'SC:openxsi_show_object_pivots', 'Object Pivots', bool(getattr(bpy.context.scene, 'openxsi_show_object_pivots', False)))
        objs = (
            ('show_object_viewport_mesh', 'Polygon Meshes'),
            ('show_object_viewport_curve', 'Curves'),
            ('show_object_viewport_surface', 'Surfaces'),
            ('show_object_viewport_armature', 'Skeletons'),
            ('show_object_viewport_camera', 'Cameras'),
            ('show_object_viewport_light', 'Lights'),
            ('show_object_viewport_empty', 'Nulls / Empties'),
        )
        for i, (prop, label) in enumerate(objs):
            if hasattr(space, prop):
                p.checkbox(ix + (i % 2) * 140, y + 72 + (i // 2) * 17, f'SP:{prop}', label, bool(getattr(space, prop)))

    else:
        p.group(gx, y, gw, 40, 'Mixer Ghosting')
        p.checkbox_right(ix, y + 16, iw, 'FLAG:mixer_ghosting', 'Enable Mixer Ghosting', bool(st.get('mixer_ghosting')))
        y += 48
        p.group(gx, y, gw, 58, 'Animation Ghosting')
        p.checkbox_right(ix, y + 16, iw, 'FLAG:anim_ghosting', 'Enable Animation Ghosting', bool(st.get('anim_ghosting')))
        p.checkbox_right(ix, y + 34, iw, 'FLAG:skel_ghosting', 'Enable Skeleton FK/IK Ghosting', bool(st.get('skel_ghosting')))
        y += 66
        p.group(gx, y, gw, 44, 'Frame Options')
        p.text(ix, y + 18, 'Frames: -10, -5 (crimson) | +5, +10 (slate blue)', size=10.5, color=ppg.COLORS['muted'])

    DISP_PPG_HITS[context.window.as_pointer()] = p


class OPENXSI_OT_display_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.display_ppg_modal'
    bl_label = 'Camera Display Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in DISP_PPG_MODALS:
            return {'CANCELLED'}
        DISP_PPG_MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        if win is None or not win.screen or not win.screen.get(DISPLAY_WINDOW_FLAG):
            DISP_PPG_MODALS.discard(self.win_ptr)
            return {'CANCELLED'}
        t_win, t_area, space = _resolve_target_view()
        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'} and space:
                p = DISP_PPG_HITS.get(self.win_ptr)
                if p:
                    lx = event.mouse_region_x / p.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    st_d = get_state(space)
                    if key == 'XRAY_ALPHA':
                        alpha_prop = 'xray_alpha_wireframe' if space.shading.type == 'WIREFRAME' else 'xray_alpha'
                        setattr(space.shading, alpha_prop, val)
                    elif key == 'CAVITY_RIDGE':
                        space.shading.cavity_ridge_factor = val
                    elif key == 'CAVITY_VALLEY':
                        space.shading.cavity_valley_factor = val
                    elif key == 'HL_INT':
                        st_d['hl_intensity'] = val
                    elif key == 'HL_AZ':
                        st_d['hl_azimuth'] = val
                    elif key == 'HL_EL':
                        st_d['hl_elevation'] = val
                    elif key in {'FOG_R', 'FOG_G', 'FOG_B'}:
                        import softimage_ppg as ppg
                        rgb = list(st_d.get('fog_color', (0.498, 0.498, 0.498)))
                        ch_i = {'FOG_R': 0, 'FOG_G': 1, 'FOG_B': 2}[key]
                        st_d['fog_color'] = tuple(ppg.apply_color_channel(rgb, 'FOG', ch_i, val))
                    t_area.tag_redraw()
                    win.screen.areas[0].tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = DISP_PPG_HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if kind == 'COLOR_MODE':
                import softimage_ppg as ppg
                ppg.cycle_color_mode(key)
                win.screen.areas[0].tag_redraw()
                return {'RUNNING_MODAL'}
            if kind == 'TAB':
                context.scene.openxsi_camdisp_tab = key
            elif space is not None and t_area is not None:
                sh = space.shading
                ov = space.overlay
                st_d = get_state(space)
                if kind == 'SLIDER' and key in {'XRAY_ALPHA', 'CAVITY_RIDGE', 'CAVITY_VALLEY', 'HL_INT', 'HL_AZ', 'HL_EL', 'FOG_R', 'FOG_G', 'FOG_B'}:
                    vmin, vmax = meta
                    lx = event.mouse_region_x / p.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    if key == 'XRAY_ALPHA':
                        alpha_prop = 'xray_alpha_wireframe' if sh.type == 'WIREFRAME' else 'xray_alpha'
                        setattr(sh, alpha_prop, val)
                    elif key == 'CAVITY_RIDGE':
                        sh.cavity_ridge_factor = val
                    elif key == 'CAVITY_VALLEY':
                        sh.cavity_valley_factor = val
                    elif key == 'HL_INT':
                        st_d['hl_intensity'] = val
                    elif key == 'HL_AZ':
                        st_d['hl_azimuth'] = val
                    elif key == 'HL_EL':
                        st_d['hl_elevation'] = val
                    elif key in {'FOG_R', 'FOG_G', 'FOG_B'}:
                        import softimage_ppg as ppg
                        rgb = list(st_d.get('fog_color', (0.498, 0.498, 0.498)))
                        ch_i = {'FOG_R': 0, 'FOG_G': 1, 'FOG_B': 2}[key]
                        st_d['fog_color'] = tuple(ppg.apply_color_channel(rgb, 'FOG', ch_i, val))
                    self.drag = (key, x0, x1, vmin, vmax)
                elif kind == 'CHOICE' and key == 'XRAY_TYPE':
                    opts = ('Overlay', 'Screen', 'Transparent')
                    cur = st_d.get('xray_type', 'Overlay')
                    nxt = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Overlay'
                    st_d['xray_type'] = nxt
                    ap = 'xray_alpha_wireframe' if sh.type == 'WIREFRAME' else 'xray_alpha'
                    setattr(sh, ap, {'Overlay': 0.99, 'Screen': 0.65, 'Transparent': 0.45}[nxt])
                elif kind == 'CHOICE' and key == 'SORT_TRANS':
                    opts = ('None', 'Min Depth', 'Max Depth', 'Average Depth')
                    cur = st_d.get('sort_trans', 'Min Depth')
                    st_d['sort_trans'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Min Depth'
                elif kind == 'CHOICE' and key == 'HL_COLOR':
                    opts = ('Transparent', 'Background Color', 'Viewport Color', 'Object Diffuse Color')
                    cur = st_d.get('hl_color', 'Background Color')
                    st_d['hl_color'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Background Color'
                elif kind == 'CHOICE' and key == 'VERT_COLOR':
                    opts = ('Show RGB Color', 'Show Alpha', 'Show Off')
                    cur = st_d.get('vert_color', 'Show RGB Color')
                    st_d['vert_color'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Show RGB Color'
                elif kind == 'CHOICE' and key == 'FOG_FALLOFF':
                    opts = ('Linear', 'Exponential', 'Exponential2')
                    cur = st_d.get('fog_falloff', 'Linear')
                    st_d['fog_falloff'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Linear'
                elif kind == 'CHOICE' and key == 'FOG_RANGE':
                    opts = ('Scene', 'Selection', 'Custom')
                    cur = st_d.get('fog_range', 'Scene')
                    st_d['fog_range'] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else 'Scene'
                elif key == 'WF_WIDTH':
                    st_d['wf_width'] = (int(st_d.get('wf_width', 1)) % 4) + 1
                elif key in {'SIMP_SUBDIV_WF', 'SIMP_SUBDIV_SH', 'SUBDIV_HULL', 'ENABLE_TRANS', 'DECAL_ALPHA', 'TRANS_SEL_WF', 'HL_SPEC'}:
                    mk = key.lower()
                    st_d[mk] = not bool(st_d.get(mk, mk in {'simp_subdiv_wf', 'simp_subdiv_sh', 'subdiv_hull', 'enable_trans'}))
                elif kind == 'CHOICE' and key == 'LIGHT':
                    opts = ('STUDIO', 'MATCAP', 'FLAT')
                    cur = opts.index(sh.light) if sh.light in opts else 0
                    sh.light = opts[(cur + 1) % len(opts)]
                elif kind == 'CHOICE' and key == 'COLOR_TYPE':
                    sh.wireframe_color_type = 'THEME' if sh.wireframe_color_type == 'OBJECT' else 'OBJECT'
                elif key == 'ENABLE_TRANS':
                    sh.show_xray = not sh.show_xray
                elif key == 'SHADE_HQ':
                    reg = next(r for r in t_area.regions if r.type == 'WINDOW')
                    with context.temp_override(window=t_win, area=t_area, region=reg, space_data=space):
                        bpy.ops.openxsi.viewport_shading(shade='SOLID' if sh.type == 'RENDERED' else 'RENDERED')
                elif key == 'SCENE_LIGHTS':
                    sh.use_scene_lights = not sh.use_scene_lights
                elif key == 'SCENE_WORLD':
                    sh.use_scene_world = not sh.use_scene_world
                elif key.startswith('SHADE:'):
                    reg = next(r for r in t_area.regions if r.type == 'WINDOW')
                    with context.temp_override(window=t_win, area=t_area, region=reg, space_data=space):
                        bpy.ops.openxsi.viewport_shading(shade=key[6:])
                elif key.startswith('FLAG:'):
                    reg = next(r for r in t_area.regions if r.type == 'WINDOW')
                    with context.temp_override(window=t_win, area=t_area, region=reg, space_data=space):
                        bpy.ops.openxsi.display_flag(flag=key[5:])
                elif key == 'XRAY':
                    xp = 'show_xray_wireframe' if sh.type == 'WIREFRAME' else 'show_xray'
                    setattr(sh, xp, not getattr(sh, xp))
                elif key == 'CAVITY':
                    sh.show_cavity = not sh.show_cavity
                elif key == 'SHADOWS':
                    sh.show_shadows = not sh.show_shadows
                elif key == 'WIRE_SHADED':
                    ov.show_wireframes = not ov.show_wireframes
                elif key == 'BACKFACE':
                    sh.show_backface_culling = not sh.show_backface_culling
                elif key == 'OUTLINE':
                    sh.show_object_outline = not sh.show_object_outline
                elif key.startswith('OV:'):
                    pr = key[3:]
                    setattr(ov, pr, not getattr(ov, pr))
                elif key.startswith('SP:'):
                    pr = key[3:]
                    setattr(space, pr, not getattr(space, pr))
                elif key.startswith('SC:'):
                    pr = key[3:]
                    if hasattr(context.scene, pr):
                        setattr(context.scene, pr, not getattr(context.scene, pr))
                t_area.tag_redraw()
            win.screen.areas[0].tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class OPENXSI_OT_display_options_dialog(bpy.types.Operator):
    bl_idname = 'openxsi.display_options_dialog'
    bl_label = 'Camera Display'
    bl_description = 'Open persistent Softimage-style Camera Display property editor'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and context.space_data)

    def execute(self, context):
        import softimage_ppg as ppg

        DISPLAY_TARGET.clear()
        DISPLAY_TARGET.update(
            screen_ptr=context.screen.as_pointer(),
            area_ptr=context.area.as_pointer(),
            space_ptr=context.space_data.as_pointer(),
        )
        space = context.space_data
        cam = space.camera if (space.use_local_camera and space.camera) else context.scene.camera
        title = f'Scene_Root : {cam.name if cam else "Camera"} : Camera Display'
        win, screen = ppg.open_ppg_window(context, DISPLAY_WINDOW_FLAG, title, 368, 690)
        if win is None or screen is None:
            return {'CANCELLED'}
        area = screen.areas[0]
        reg = next(r for r in area.regions if r.type == 'WINDOW')
        with context.temp_override(window=win, area=area, region=reg):
            bpy.ops.openxsi.display_ppg_modal('INVOKE_DEFAULT')
        return {'FINISHED'}


class OPENXSI_OT_display_target_action(bpy.types.Operator):
    bl_idname = 'openxsi.display_target_action'
    bl_label = 'Viewport Display Action'
    bl_options = {'INTERNAL'}
    action: bpy.props.StringProperty()
    value: bpy.props.StringProperty()

    def execute(self, context):
        win, area, space = _resolve_target_view(context)
        if area is None or space is None:
            return {'CANCELLED'}
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        with context.temp_override(window=win, area=area, region=region, space_data=space):
            if self.action == 'FLAG':
                bpy.ops.openxsi.display_flag(flag=self.value)
            elif self.action == 'SHADE':
                bpy.ops.openxsi.viewport_shading(shade=self.value)
        area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_PT_camera_display_ppg(bpy.types.Panel):
    bl_label = 'Camera Display'
    bl_idname = 'OPENXSI_PT_camera_display_ppg'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_options = {'HIDE_HEADER'}

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.get(DISPLAY_WINDOW_FLAG))

    def draw(self, context):
        layout = self.layout
        sc = context.scene
        win, area, space = _resolve_target_view()
        hdr = layout.row(align=True)
        hdr.label(text='Camera Display', icon='SHADING_SOLID')
        if space is None:
            layout.label(text='No active 3D viewport found')
            return

        tabs = layout.row(align=True)
        tabs.prop(sc, 'openxsi_camdisp_tab', expand=True)
        layout.separator()

        sh = space.shading
        ov = space.overlay
        st = get_state(space)
        tab = sc.openxsi_camdisp_tab

        def flag_btn(parent, key, label):
            op = parent.operator(
                'openxsi.display_target_action',
                text=label,
                icon='CHECKMARK' if st.get(key) else 'BLANK1',
            )
            op.action = 'FLAG'
            op.value = key

        if tab == 'DISPLAY':
            from viewport_behavior import display_mode
            cur = display_mode(space)

            box = layout.box()
            box.label(text='Shading & Headlight')
            col = box.column(align=True)
            col.prop(sh, 'light', text='Lighting')
            xray_prop = 'show_xray_wireframe' if sh.type == 'WIREFRAME' else 'show_xray'
            alpha_prop = 'xray_alpha_wireframe' if sh.type == 'WIREFRAME' else 'xray_alpha'
            row = col.row(align=True)
            row.prop(sh, xray_prop, text='XRay')
            row.prop(sh, alpha_prop, text='Alpha', slider=True)
            row = col.row(align=True)
            row.prop(sh, 'show_cavity', text='Cavity / AO')
            row.prop(sh, 'show_shadows', text='Shadows')
            row = col.row(align=True)
            row.prop(ov, 'show_wireframes', text='Wire on Shaded')
            row.prop(sh, 'show_backface_culling', text='Backface Cull')
            col.prop(sh, 'show_object_outline', text='Selection Outline')

            box = layout.box()
            box.label(text='Viewport Display Mode')
            grid = box.grid_flow(columns=2, align=True)
            for key, label in (
                ('BOUNDING_BOX', 'Bounding Box'),
                ('WIREFRAME', 'Wireframe'),
                ('HIDDEN_LINE', 'Hidden Line'),
                ('CONSTANT', 'Constant'),
                ('SOLID', 'Shaded'),
                ('TEXTURED', 'Textured'),
                ('DECAL', 'Textured Decal'),
                ('RENDERED', 'High Quality'),
            ):
                op = grid.operator(
                    'openxsi.display_target_action',
                    text=label,
                    icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF',
                    depress=(cur == key),
                )
                op.action = 'SHADE'
                op.value = key

            box = layout.box()
            box.label(text='Performance & Behavior')
            col = box.column(align=True)
            for key, label in (
                ('override_obj_props', 'Override Object Properties'),
                ('fast_manip', 'Fast Manipulation'),
                ('fast_playback', 'Fast Playback (2D|3D Wireframe)'),
                ('depth_cue', 'Depth Cue'),
            ):
                flag_btn(col, key, label)

        elif tab == 'VISIBILITY':
            box = layout.box()
            box.label(text='Grid & Axes')
            row = box.row(align=True)
            row.prop(ov, 'show_floor', text='Floor Grid')
            row.prop(ov, 'show_ortho_grid', text='Ortho Grid')
            row = box.row(align=True)
            row.prop(ov, 'show_axis_x', text='X')
            row.prop(ov, 'show_axis_z', text='Y')
            row.prop(ov, 'show_axis_y', text='Z')

            box = layout.box()
            box.label(text='Overlays & Extras')
            col = box.column(align=True)
            row = col.row(align=True)
            row.prop(ov, 'show_overlays', text='Overlays')
            row.prop(ov, 'show_extras', text='Cameras / Lights')
            row = col.row(align=True)
            row.prop(ov, 'show_relationship_lines', text='Relationships')
            row.prop(ov, 'show_stats', text='Statistics')

            box = layout.box()
            box.label(text='Object Visibility')
            grid = box.grid_flow(columns=2, align=True)
            for prop, label in (
                ('show_object_viewport_mesh', 'Polygon Meshes'),
                ('show_object_viewport_curve', 'Curves'),
                ('show_object_viewport_surface', 'Surfaces'),
                ('show_object_viewport_armature', 'Skeletons'),
                ('show_object_viewport_camera', 'Cameras'),
                ('show_object_viewport_light', 'Lights'),
                ('show_object_viewport_empty', 'Empties / Nulls'),
            ):
                if hasattr(space, prop):
                    grid.prop(space, prop, text=label)

        else:  # GHOSTING
            box = layout.box()
            box.label(text='Ghosting Display')
            col = box.column(align=True)
            for key, label in (
                ('mixer_ghosting', 'Mixer Ghosting'),
                ('anim_ghosting', 'Animation Ghosting'),
                ('skel_ghosting', 'Skeleton FK/IK Ghosting'),
            ):
                flag_btn(col, key, label)
            box.label(text='Offsets: -10 / -5 (crimson), +5 / +10 (slate blue)')


CLASSES = (
    OPENXSI_OT_display_flag,
    OPENXSI_OT_display_target_action,
    OPENXSI_OT_display_ppg_modal,
    OPENXSI_OT_display_options_dialog,
    OPENXSI_PT_camera_display_ppg,
    OPENXSI_MT_realtime_shaders,
)


def register():
    global GHOST_HANDLE, DISP_PPG_DRAW
    bpy.types.Scene.openxsi_camdisp_tab = bpy.props.EnumProperty(
        name='Tab',
        items=[
            ('OPTIONS', 'Options', 'Wireframe, shaded, depth-cue/fog, and headlight options'),
            ('HQ', 'High Quality', 'High quality viewport, shadows, and ambient occlusion'),
            ('MODES', 'Modes', 'Mixed viewing mode, display modes, and construction history'),
            ('PERF', 'Performance', 'Culling, fast playback, grid, axes, and object visibility'),
            ('GHOSTING', 'Ghosting', 'Mixer, animation, and skeleton FK/IK ghosting'),
        ],
        default='OPTIONS',
    )
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.app.handlers.load_post.append(_reset_caches)
    if not bpy.app.background:
        GHOST_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_ghosts, (), 'WINDOW', 'POST_VIEW')
        DISP_PPG_DRAW = bpy.types.SpaceView3D.draw_handler_add(_draw_display_ppg, (), 'WINDOW', 'POST_PIXEL')
        bpy.app.timers.register(_playback_timer, first_interval=0.25, persistent=True)


def unregister():
    global GHOST_HANDLE, DISP_PPG_DRAW
    if GHOST_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(GHOST_HANDLE, 'WINDOW')
        GHOST_HANDLE = None
    if DISP_PPG_DRAW is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DISP_PPG_DRAW, 'WINDOW')
        DISP_PPG_DRAW = None
    DISP_PPG_HITS.clear()
    if bpy.app.timers.is_registered(_playback_timer):
        bpy.app.timers.unregister(_playback_timer)
    if _reset_caches in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_reset_caches)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    if hasattr(bpy.types.Scene, 'openxsi_camdisp_tab'):
        del bpy.types.Scene.openxsi_camdisp_tab
    DISPLAY_TARGET.clear()
    SPACE_STATE.clear()
    BBOX_BACKUP.clear()
    OVERRIDE_BACKUP.clear()
    PLAYBACK_BACKUP.clear()
    GHOST_CACHE.clear()
