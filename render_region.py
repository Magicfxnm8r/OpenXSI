"""Autodesk Softimage 2015 SP2 Interactive Render Region (Q / Shift+Q).

Matches rendering_PreviewingInteractivelywiththeRenderRegion.htm:
- Q: Activates the Render Region Tool (stays active until Esc):
    * LMB drag: Draw / redraw a Render Region (yellow border + 8 blue resize handles)
    * LMB click (no drag): Delete / close the current Render Region
    * MMB click: Hide / Unhide the Render Region
    * RMB click inside region: Refresh the Render Region
    * Esc: Deactivate the Render Region Tool (leaving the region rendered in viewport)
- Shift+Q: Hide / Unhide (toggle) the Render Region in the viewport under the pointer
- Yellow bounding border (drag border to Move) + 8 blue square handles (corners & mid-edges to Resize)
- Upper-left Softimage controls: [▾] Options/Context Menu triangle + [×] Hide button
- Right-border blue Max Samples / Accuracy slider handle (drag vertically to adjust Cycles preview samples)
- Right-click on border or click [▾]: Full Softimage Render Region menu
  (Refresh, Refresh Mode, Display, Track Selection, Render Selection Only, Options..., Save As..., Hide, Close)
- Live Track Selection (keeps the region framed around the selected object as you select/move/scrub)
- Live Render Region Options PPG (Use Current Pass Options, Refresh Mode, Display, Track Selection,
  Render Selection Only, Viewport Samples, Denoising, Max Bounces, Region Bounds)
"""
import math
import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

import layout_state
import softimage_ppg as ppg

# Maps space.as_pointer() -> dict(prev_shading, bounds, hidden, area_ptr, win_ptr,
#   refresh_mode, display_mode, track_selection, render_sel_only, use_pass_opts, hidden_objs)
ACTIVE_REGIONS = {}
SAVED_BOUNDS = {}
DRAW_HANDLE = None
KEYMAPS = []
PPG_STATES = {}
PPG_DRAW_HANDLE = None
_DRAG_PREVIEW = None  # (space_ptr, x0, y0, x1, y1)
_TRACK_TIMER_ON = False
_MENU_TARGET_PTR = 0
_TOOL_ACTIVE = False

REFRESH_MODES = (
    ('INTERACTIVE', 'Interactive'),
    ('CAM_TIME_STATE', 'Camera, Time, and Region State'),
    ('MANUAL', 'Manual'),
)
DISPLAY_MODES = (
    ('ALPHA_RGB', 'Alpha-blended RGB'),
    ('RGB', 'RGB Only'),
    ('ALPHA', 'Alpha'),
    ('RED', 'Red'),
    ('GREEN', 'Green'),
    ('BLUE', 'Blue'),
)


def _clamp_bounds(min_x, min_y, max_x, max_y):
    min_x = max(0.0, min(0.95, float(min_x)))
    min_y = max(0.0, min(0.95, float(min_y)))
    max_x = max(min_x + 0.05, min(1.0, float(max_x)))
    max_y = max(min_y + 0.05, min(1.0, float(max_y)))
    return (min_x, min_y, max_x, max_y)


def _region_pixel_rect(region, bounds):
    w, h = max(1, region.width), max(1, region.height)
    return (bounds[0] * w, bounds[1] * h, bounds[2] * w, bounds[3] * h)


def _sync_camera_render_border(context, area, space, bounds, enable):
    scene = context.scene
    rv = getattr(space, 'region_3d', None)
    if not rv or rv.view_perspective != 'CAMERA':
        return
    if not enable:
        scene.render.use_border = False
        return
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    cam = (space.camera if space.use_local_camera else scene.camera)
    if not region or not cam or cam.type != 'CAMERA':
        return
    try:
        from bpy_extras.view3d_utils import location_3d_to_region_2d
        pts = [location_3d_to_region_2d(region, rv, cam.matrix_world @ v) for v in cam.data.view_frame(scene=scene)]
        if any(p is None for p in pts):
            return
        cx0 = min(p.x for p in pts); cx1 = max(p.x for p in pts)
        cy0 = min(p.y for p in pts); cy1 = max(p.y for p in pts)
        cw = max(1.0, cx1 - cx0); ch = max(1.0, cy1 - cy0)
        x0, y0, x1, y1 = _region_pixel_rect(region, bounds)
        b_min_x = max(0.0, min(0.98, (x0 - cx0) / cw))
        b_max_x = max(b_min_x + 0.02, min(1.0, (x1 - cx0) / cw))
        b_min_y = max(0.0, min(0.98, (y0 - cy0) / ch))
        b_max_y = max(b_min_y + 0.02, min(1.0, (y1 - cy0) / ch))
        scene.render.use_border = True
        scene.render.use_crop_to_border = False
        scene.render.border_min_x = b_min_x
        scene.render.border_max_x = b_max_x
        scene.render.border_min_y = b_min_y
        scene.render.border_max_y = b_max_y
    except Exception:
        pass


def _apply_region_to_space(context, space, bounds, area=None, info=None):
    min_x, min_y, max_x, max_y = _clamp_bounds(*bounds)
    space.use_render_border = True
    space.render_border_min_x = min_x
    space.render_border_min_y = min_y
    space.render_border_max_x = max_x
    space.render_border_max_y = max_y
    if area is not None:
        _sync_camera_render_border(context, area, space, (min_x, min_y, max_x, max_y), True)

    scene = context.scene
    if scene.render.engine != 'CYCLES':
        scene.render.engine = 'CYCLES'
    try:
        import render_preview as _rp
        _rp.ensure_cycles_gpu()
        if scene.cycles.preview_samples == 0 or scene.cycles.preview_samples > 128:
            scene.cycles.preview_samples = 32
        scene.cycles.use_preview_denoising = True
    except Exception:
        pass

    # Display mode: Alpha-blended RGB uses transparent film when possible; RGB Only uses opaque background
    if info is not None:
        dm = info.get('display_mode', 'RGB')
        if dm == 'ALPHA_RGB':
            scene.render.film_transparent = True
        elif dm == 'RGB':
            scene.render.film_transparent = False
        # Sync Cycles render-pass view when inspecting Alpha
        try:
            if hasattr(space.shading, 'cycles'):
                space.shading.cycles.render_pass = 'COMBINED'
        except Exception:
            pass

    # Keep overlays ON so geometry outside the region stays visible and selectable!
    space.overlay.show_overlays = True
    if space.shading.type != 'RENDERED':
        space.shading.type = 'RENDERED'
    return (min_x, min_y, max_x, max_y)


def _restore_selection_only(context, info):
    """Restore any objects temporarily hidden by Render Selection Only."""
    hidden_names = info.pop('hidden_objs', None)
    if not hidden_names:
        return
    sc = context.scene
    for name in hidden_names:
        o = sc.objects.get(name)
        if o is not None:
            try:
                o.hide_viewport = False
            except Exception:
                pass


def _apply_selection_only(context, info):
    _restore_selection_only(context, info)
    if not info.get('render_sel_only', False):
        return
    sel = set(context.selected_objects)
    if not sel:
        return
    hidden = []
    for o in context.scene.objects:
        if o.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'GPENCIL', 'VOLUME'} and o not in sel and not o.hide_viewport:
            try:
                o.hide_viewport = True
                hidden.append(o.name)
            except Exception:
                pass
    info['hidden_objs'] = hidden


def _ensure_track_timer():
    global _TRACK_TIMER_ON
    if _TRACK_TIMER_ON or bpy.app.background:
        return
    _TRACK_TIMER_ON = True
    bpy.app.timers.register(_track_selection_tick, first_interval=0.25, persistent=True)


def _selection_screen_bounds(context, area):
    """Project active/selected object(s) bounding box to normalized [0..1] viewport bounds."""
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    rv = area.spaces.active.region_3d
    if not region or not rv:
        return None
    objs = [o for o in context.selected_objects if o.visible_get() and o.type in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'LATTICE', 'ARMATURE'}]
    if not objs:
        return None
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    xs, ys = [], []
    for obj in objs:
        for corner in obj.bound_box:
            p2 = location_3d_to_region_2d(region, rv, obj.matrix_world @ Vector(corner))
            if p2 is not None:
                xs.append(p2.x / max(1.0, float(region.width)))
                ys.append(p2.y / max(1.0, float(region.height)))
    if not xs:
        return None
    pad = 0.04
    return _clamp_bounds(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def _track_selection_tick():
    global _TRACK_TIMER_ON
    if not ACTIVE_REGIONS:
        _TRACK_TIMER_ON = False
        return None
    try:
        ctx = bpy.context
        if not ctx or not ctx.window_manager:
            return 0.3
        any_live = False
        for ptr, info in list(ACTIVE_REGIONS.items()):
            area = None
            win = None
            for w in ctx.window_manager.windows:
                for a in w.screen.areas:
                    if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == ptr:
                        win, area = w, a
                        break
                if area:
                    break
            if area is None:
                ACTIVE_REGIONS.pop(ptr, None)
                continue
            any_live = True
            if info.get('hidden'):
                continue
            space = area.spaces.active
            # Keep Camera view border synchronized whenever viewport resizes/zooms
            if space.region_3d.view_perspective == 'CAMERA':
                with ctx.temp_override(window=win, screen=win.screen, area=area):
                    _sync_camera_render_border(bpy.context, area, space, info['bounds'], True)
            # Track Selection: follow selected object(s) automatically
            if info.get('track_selection') or bool(ctx.scene.get('openxsi_region_track_selection', False)):
                with ctx.temp_override(window=win, screen=win.screen, area=area):
                    nb = _selection_screen_bounds(bpy.context, area)
                    if nb is not None:
                        old = info['bounds']
                        if max(abs(a - b) for a, b in zip(nb, old)) > 0.008:
                            nb = _apply_region_to_space(bpy.context, space, nb, area=area, info=info)
                            info['bounds'] = nb
                            SAVED_BOUNDS[ptr] = nb
                            area.tag_redraw()
        if not any_live:
            _TRACK_TIMER_ON = False
            return None
    except Exception:
        pass
    return 0.25


def _enable_region(context, area, bounds=None):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None:
        prev = space.shading.type if space.shading.type != 'RENDERED' else 'WIREFRAME'
        b = bounds or SAVED_BOUNDS.get(ptr) or (0.18, 0.16, 0.82, 0.84)
        info = {
            'prev_shading': prev,
            'bounds': b,
            'hidden': False,
            'area_ptr': area.as_pointer(),
            'win_ptr': context.window.as_pointer() if context.window else 0,
            'refresh_mode': context.scene.get('openxsi_region_refresh_mode', 'INTERACTIVE'),
            'display_mode': context.scene.get('openxsi_region_display_mode', 'RGB'),
            'track_selection': bool(context.scene.get('openxsi_region_track_selection', False)),
            'render_sel_only': False,
            'use_pass_opts': True,
        }
        ACTIVE_REGIONS[ptr] = info
    else:
        info['hidden'] = False
        b = bounds or info['bounds']
    b = _apply_region_to_space(context, space, b, area=area, info=info)
    info['bounds'] = b
    SAVED_BOUNDS[ptr] = b
    _apply_selection_only(context, info)
    _ensure_track_timer()
    area.tag_redraw()


def _hide_region(context, area):
    """Hide region (Shift+Q or [×]) while preserving its box and settings for unhiding."""
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None:
        if space.use_render_border and space.shading.type == 'RENDERED':
            space.use_render_border = False
            space.shading.type = 'WIREFRAME'
            area.tag_redraw()
        return
    SAVED_BOUNDS[ptr] = info['bounds']
    info['hidden'] = True
    _restore_selection_only(context, info)
    space.use_render_border = False
    _sync_camera_render_border(context, area, space, (0, 0, 1, 1), False)
    space.shading.type = info.get('prev_shading', 'WIREFRAME')
    area.tag_redraw()


def _close_region(context, area):
    """Close / delete region completely (clicking in view with Q tool or Close Region)."""
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.pop(ptr, None)
    if info is not None:
        SAVED_BOUNDS[ptr] = info['bounds']
        _restore_selection_only(context, info)
        space.use_render_border = False
        _sync_camera_render_border(context, area, space, (0, 0, 1, 1), False)
        space.shading.type = info.get('prev_shading', 'WIREFRAME')
    elif space.use_render_border and space.shading.type == 'RENDERED':
        space.use_render_border = False
        space.shading.type = 'WIREFRAME'
    area.tag_redraw()


def _refresh_region(context, area):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None or info.get('hidden'):
        return
    _apply_region_to_space(context, space, info['bounds'], area=area, info=info)
    if space.shading.type == 'RENDERED':
        space.shading.type = 'SOLID'
        space.shading.type = 'RENDERED'
    area.tag_redraw()


def _handle_rects(x0, y0, x1, y1, scale):
    """Softimage 8 blue square resize handles (4 corners + 4 mid-edges) + upper-left [▾] & [×] + right sample bar."""
    hs = 4.0 * scale
    mx = (x0 + x1) * 0.5
    my = (y0 + y1) * 0.5
    # (name, cx, cy, edges_mask=(left, bottom, right, top))
    handles = [
        ('BL', x0, y0, (True, True, False, False)),
        ('BR', x1, y0, (False, True, True, False)),
        ('TR', x1, y1, (False, False, True, True)),
        ('TL', x0, y1, (True, False, False, True)),
        ('B', mx, y0, (False, True, False, False)),
        ('T', mx, y1, (False, False, False, True)),
        ('L', x0, my, (True, False, False, False)),
        ('R', x1, my, (False, False, True, False)),
    ]
    # Upper-left Softimage controls: [▾] triangle menu & [×] hide button
    bs = 14.0 * scale
    top_btns = [
        ('MENU', x0 + 2 * scale, y1 + 2 * scale, x0 + 2 * scale + bs, y1 + 2 * scale + bs),
        ('HIDE', x0 + 4 * scale + bs, y1 + 2 * scale, x0 + 4 * scale + 2 * bs, y1 + 2 * scale + bs),
    ]
    # Right-border blue Max Samples / Accuracy rectangle (Softimage right-side blue rectangle)
    sb_w = 7.0 * scale
    sb_h = min(54.0 * scale, max(20.0 * scale, (y1 - y0) * 0.35))
    sb_y0 = max(y0 + 8 * scale, my + 12 * scale)
    sb_y1 = min(y1 - 8 * scale, sb_y0 + sb_h)
    sample_bar = (x1 + 2 * scale, sb_y0, x1 + 2 * scale + sb_w, sb_y1) if sb_y1 > sb_y0 + 6 * scale else None
    return hs, handles, top_btns, sample_bar


def _draw_region_overlay():
    if not ACTIVE_REGIONS and _DRAG_PREVIEW is None:
        return
    ctx = bpy.context
    area = ctx.area
    region = ctx.region
    if not area or area.type != 'VIEW_3D' or not region or layout_state.is_toolbar(area):
        return
    scn = getattr(ctx, 'screen', None)
    if scn and (scn.get('openxsi_ppg_title') or scn.get('openxsi_material_manager') or scn.get('openxsi_material_window') or scn.get('openxsi_primitive_window')):
        return
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is not None and info.get('hidden'):
        info = None
    drag = _DRAG_PREVIEW if (_DRAG_PREVIEW and _DRAG_PREVIEW[0] == ptr) else None
    if info is None and drag is None:
        return

    scale = ctx.preferences.system.ui_scale or 1.0
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    blend = gpu.state.blend_get()
    prev_lw = gpu.state.line_width_get()
    try:
        gpu.state.blend_set('ALPHA')

        def draw_rect(x0, y0, x1, y1, col):
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            b = batch_for_shader(shader, 'TRI_FAN', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        def draw_outline(x0, y0, x1, y1, col, lw=1.5):
            gpu.state.line_width_set(lw)
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            b = batch_for_shader(shader, 'LINE_STRIP', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        def draw_tri(pts, col):
            b = batch_for_shader(shader, 'TRIS', {'pos': pts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        if info is not None:
            b = info['bounds']
            x0, y0, x1, y1 = _region_pixel_rect(region, b)
            hs, handles, top_btns, sample_bar = _handle_rects(x0, y0, x1, y1, scale)

            # Softimage Render Region: dark shadow outline + iconic YELLOW border
            draw_outline(x0 - 1, y0 - 1, x1 + 1, y1 + 1, (0.06, 0.06, 0.06, 0.85), lw=2.0)
            draw_outline(x0, y0, x1, y1, (0.96, 0.88, 0.16, 0.98), lw=2.0)

            # 8 Blue resizing handles on corners and mid-edges (exact Softimage styling)
            for _name, hx, hy, _edges in handles:
                draw_rect(hx - hs, hy - hs, hx + hs, hy + hs, (0.24, 0.54, 0.92, 0.96))
                draw_outline(hx - hs, hy - hs, hx + hs, hy + hs, (0.08, 0.14, 0.24, 0.95), lw=1.0)

            # Upper-left Softimage controls: [▾] menu triangle + [×] hide button
            for aid, bx0, by0, bx1, by1 in top_btns:
                draw_rect(bx0, by0, bx1, by1, (0.72, 0.71, 0.69, 0.94))
                draw_outline(bx0, by0, bx1, by1, (0.16, 0.16, 0.16, 0.95), lw=1.0)
                cx = (bx0 + bx1) * 0.5
                cy = (by0 + by1) * 0.5
                if aid == 'MENU':
                    draw_tri([(cx - 3.5 * scale, cy + 2.0 * scale), (cx + 3.5 * scale, cy + 2.0 * scale), (cx, cy - 3.0 * scale)], (0.08, 0.08, 0.08, 1.0))
                else:
                    gpu.state.line_width_set(1.6)
                    for p_a, p_b in (
                        ((cx - 3 * scale, cy - 3 * scale), (cx + 3 * scale, cy + 3 * scale)),
                        ((cx - 3 * scale, cy + 3 * scale), (cx + 3 * scale, cy - 3 * scale)),
                    ):
                        b_x = batch_for_shader(shader, 'LINES', {'pos': [p_a, p_b]})
                        shader.bind()
                        shader.uniform_float('color', (0.08, 0.08, 0.08, 1.0))
                        b_x.draw(shader)

            # Right-edge blue Accuracy / Max Samples slider bar
            if sample_bar is not None:
                sx0, sy0, sx1, sy1 = sample_bar
                draw_rect(sx0, sy0, sx1, sy1, (0.20, 0.26, 0.34, 0.88))
                cur_s = max(1, min(128, int(ctx.scene.cycles.preview_samples or 32)))
                frac = math.log2(cur_s) / 7.0  # 1..128 log scale
                fill_y = sy0 + max(2.0, (sy1 - sy0) * frac)
                draw_rect(sx0 + 1, sy0 + 1, sx1 - 1, fill_y, (0.28, 0.62, 0.96, 0.96))
                draw_outline(sx0, sy0, sx1, sy1, (0.08, 0.12, 0.18, 0.95), lw=1.0)

        if drag is not None:
            _, dx0, dy0, dx1, dy1 = drag
            lx0, lx1 = min(dx0, dx1), max(dx0, dx1)
            ly0, ly1 = min(dy0, dy1), max(dy0, dy1)
            draw_rect(lx0, ly0, lx1, ly1, (0.96, 0.88, 0.16, 0.12))
            draw_outline(lx0, ly0, lx1, ly1, (0.96, 0.88, 0.16, 0.98), lw=2.0)
    finally:
        gpu.state.line_width_set(prev_lw)
        gpu.state.blend_set(blend)


def _notice(context, msg):
    try:
        __import__('footer_controls').notice(context, msg)
    except Exception:
        pass


class OPENXSI_OT_render_region_tool(bpy.types.Operator):
    """Softimage Q Render Region Tool (stays active until Esc)."""
    bl_idname = 'openxsi.render_region_draw'
    bl_label = 'Render Region Tool'
    bl_description = 'Activate Softimage Render Region Tool (Q): Drag to draw, Click to close, MMB to hide/unhide, RMB to refresh, Esc to exit'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def invoke(self, context, event):
        global _TOOL_ACTIVE
        self._dragging = False
        self._area = context.area
        self._region = next((r for r in self._area.regions if r.type == 'WINDOW'), context.region)
        self._space_ptr = self._area.spaces.active.as_pointer()
        self._x0 = self._x1 = 0
        self._y0 = self._y1 = 0
        _TOOL_ACTIVE = True
        context.window.cursor_modal_set('CROSSHAIR')
        context.workspace.status_text_set('Render Region Tool (Q): LMB Drag = Draw Region | LMB Click = Close Region | MMB = Hide/Unhide | RMB = Refresh | Esc = Exit Tool')
        _notice(context, 'Render Region Tool active: Drag to draw region, Click to close, Esc to exit tool')
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _find_view_under(self, context, event):
        for a in layout_state.views(context.screen):
            if a.x <= event.mouse_x < a.x + a.width and a.y <= event.mouse_y < a.y + a.height:
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg:
                    return a, reg
        return self._area, self._region

    def _exit(self, context):
        global _DRAG_PREVIEW, _TOOL_ACTIVE
        _DRAG_PREVIEW = None
        _TOOL_ACTIVE = False
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        for a in context.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()
        return {'FINISHED'}

    def modal(self, context, event):
        global _DRAG_PREVIEW
        if event.type in {'ESC', 'WINDOW_DEACTIVATE'} and (event.type == 'WINDOW_DEACTIVATE' or event.value == 'PRESS'):
            return self._exit(context)
        if event.type == 'Q' and event.value == 'PRESS' and event.shift:
            a, _ = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                info = ACTIVE_REGIONS.get(ptr)
                if info and not info.get('hidden'):
                    _hide_region(context, a)
                else:
                    _enable_region(context, a)
            return {'RUNNING_MODAL'}

        if event.type == 'MIDDLEMOUSE' and event.value == 'PRESS':
            # Softimage: Middle-click in view while Region Tool is active hides/unhides region
            a, _ = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                info = ACTIVE_REGIONS.get(ptr)
                if info and not info.get('hidden'):
                    _hide_region(context, a)
                    _notice(context, 'Render Region hidden')
                else:
                    _enable_region(context, a)
                    _notice(context, 'Render Region shown')
            return {'RUNNING_MODAL'}

        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            # Softimage: Right-click in render region while Region Tool is active refreshes it
            a, reg = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                if ptr in ACTIVE_REGIONS and not ACTIVE_REGIONS[ptr].get('hidden'):
                    _refresh_region(context, a)
                    _notice(context, 'Render Region refreshed')
                    return {'RUNNING_MODAL'}
            return self._exit(context)

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            a, reg = self._find_view_under(context, event)
            if not a or not reg:
                return {'PASS_THROUGH'}
            self._area = a
            self._region = reg
            self._space_ptr = a.spaces.active.as_pointer()
            rx = event.mouse_x - reg.x
            ry = event.mouse_y - reg.y
            self._dragging = True
            self._x0 = self._x1 = rx
            self._y0 = self._y1 = ry
            _DRAG_PREVIEW = (self._space_ptr, rx, ry, rx, ry)
            a.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and self._dragging:
            rx = event.mouse_x - self._region.x
            ry = event.mouse_y - self._region.y
            self._x1, self._y1 = rx, ry
            _DRAG_PREVIEW = (self._space_ptr, self._x0, self._y0, rx, ry)
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self._dragging:
            self._dragging = False
            rx = event.mouse_x - self._region.x
            ry = event.mouse_y - self._region.y
            _DRAG_PREVIEW = None
            w = max(1.0, float(self._region.width))
            h = max(1.0, float(self._region.height))
            if abs(rx - self._x0) >= 8 and abs(ry - self._y0) >= 8:
                b = (
                    min(self._x0, rx) / w,
                    min(self._y0, ry) / h,
                    max(self._x0, rx) / w,
                    max(self._y0, ry) / h,
                )
                _enable_region(context, self._area, bounds=b)
                _notice(context, 'Render Region updated (Esc to exit Region Tool)')
            else:
                # Softimage: click (no drag) in view closes/deletes the current render region
                _close_region(context, self._area)
                _notice(context, 'Render Region closed')
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}


class OPENXSI_OT_render_region_toggle(bpy.types.Operator):
    """Softimage Shift+Q: Hide / Unhide Render Region in active viewport."""
    bl_idname = 'openxsi.render_region_toggle'
    bl_label = 'Hide/Unhide Render Region'
    bl_description = 'Hide or unhide the Softimage Render Region in the active 3D viewport (Shift+Q)'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def execute(self, context):
        area = context.area
        ptr = area.spaces.active.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        if (info and not info.get('hidden')) or (info is None and area.spaces.active.use_render_border and area.spaces.active.shading.type == 'RENDERED'):
            _hide_region(context, area)
            _notice(context, 'Render Region hidden (Shift+Q to unhide)')
        else:
            _enable_region(context, area)
            _notice(context, 'Render Region shown (Shift+Q to hide, Q to redraw)')
        return {'FINISHED'}


class OPENXSI_OT_render_region_interact(bpy.types.Operator):
    """Interactive border Move, 8 blue handle Resize, [▾] Menu, [×] Hide, Right-click border menu, and Max Samples bar."""
    bl_idname = 'openxsi.render_region_interact'
    bl_label = 'Render Region Interaction'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        if _TOOL_ACTIVE or not ACTIVE_REGIONS:
            return False
        if not (context.area and context.area.type == 'VIEW_3D' and context.region and context.region.type == 'WINDOW'):
            return False
        info = ACTIVE_REGIONS.get(context.area.spaces.active.as_pointer())
        return bool(info and not info.get('hidden'))

    def invoke(self, context, event):
        global _MENU_TARGET_PTR
        area = context.area
        region = context.region
        space = area.spaces.active
        ptr = space.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        if not info or info.get('hidden'):
            return {'PASS_THROUGH'}
        scale = context.preferences.system.ui_scale or 1.0
        mx = event.mouse_x - region.x
        my = event.mouse_y - region.y
        b = info['bounds']
        x0, y0, x1, y1 = _region_pixel_rect(region, b)
        hs, handles, top_btns, sample_bar = _handle_rects(x0, y0, x1, y1, scale)

        # Right-click on region border opens Softimage Render Region menu
        tol = 7.0 * scale
        near_l = abs(mx - x0) <= tol and (y0 - tol <= my <= y1 + tol)
        near_r = abs(mx - x1) <= tol and (y0 - tol <= my <= y1 + tol)
        near_b = abs(my - y0) <= tol and (x0 - tol <= mx <= x1 + tol)
        near_t = abs(my - y1) <= tol and (x0 - tol <= mx <= x1 + tol)
        on_border = (near_l or near_r or near_b or near_t)

        if event.type == 'RIGHTMOUSE':
            if on_border:
                _MENU_TARGET_PTR = ptr
                bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='OPENXSI_MT_render_region_menu')
                return {'FINISHED'}
            return {'PASS_THROUGH'}

        # 1. Upper-left [▾] menu and [×] hide buttons
        for aid, bx0, by0, bx1, by1 in top_btns:
            if bx0 <= mx <= bx1 and by0 <= my <= by1:
                if aid == 'HIDE':
                    _hide_region(context, area)
                    _notice(context, 'Render Region hidden (Shift+Q to unhide)')
                    return {'FINISHED'}
                if aid == 'MENU':
                    _MENU_TARGET_PTR = ptr
                    bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='OPENXSI_MT_render_region_menu')
                    return {'FINISHED'}

        # 2. Right-edge blue Max Samples / Accuracy slider
        if sample_bar is not None:
            sx0, sy0, sx1, sy1 = sample_bar
            if sx0 - 2 * scale <= mx <= sx1 + 2 * scale and sy0 - 2 * scale <= my <= sy1 + 2 * scale:
                self._mode = 'SAMPLES'
                self._sample_bar = sample_bar
                self._area = area
                self._region = region
                self._space = space
                self._apply_sample_drag(context, my)
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}

        # 3. 8 Blue square handles -> RESIZE
        htol = hs + 3.0 * scale
        for _name, hx, hy, edges in handles:
            if abs(mx - hx) <= htol and abs(my - hy) <= htol:
                self._mode = 'RESIZE'
                self._edges = edges
                self._start_mouse = (mx, my)
                self._start_bounds = b
                self._area = area
                self._region = region
                self._space = space
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}

        # 4. Yellow border (between blue handles) -> MOVE (matches Softimage docs!)
        if on_border:
            self._mode = 'MOVE'
            self._start_mouse = (mx, my)
            self._start_bounds = b
            self._area = area
            self._region = region
            self._space = space
            context.window.cursor_modal_set('SCROLL_XY')
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}

    def _apply_sample_drag(self, context, my):
        _, sy0, _, sy1 = self._sample_bar
        t = max(0.0, min(1.0, (my - sy0) / max(1.0, sy1 - sy0)))
        samples = max(1, min(128, int(round(2.0 ** (t * 7.0)))))
        context.scene.cycles.preview_samples = samples
        _notice(context, f'Render Region Max Samples: {samples}')
        self._area.tag_redraw()

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} or (event.type == 'LEFTMOUSE' and event.value == 'RELEASE'):
            context.window.cursor_modal_restore()
            if event.type in {'ESC', 'RIGHTMOUSE'} and self._mode in {'MOVE', 'RESIZE'}:
                ptr = self._space.as_pointer()
                info = ACTIVE_REGIONS.get(ptr)
                nb = _apply_region_to_space(context, self._space, self._start_bounds, area=self._area, info=info)
                if info:
                    info['bounds'] = nb
                self._area.tag_redraw()
            return {'FINISHED'}
        if event.type == 'MOUSEMOVE':
            mx = event.mouse_x - self._region.x
            my = event.mouse_y - self._region.y
            if self._mode == 'SAMPLES':
                self._apply_sample_drag(context, my)
                return {'RUNNING_MODAL'}
            w = max(1.0, float(self._region.width))
            h = max(1.0, float(self._region.height))
            dx = (mx - self._start_mouse[0]) / w
            dy = (my - self._start_mouse[1]) / h
            x0, y0, x1, y1 = self._start_bounds
            if self._mode == 'MOVE':
                rw, rh = x1 - x0, y1 - y0
                nx0 = max(0.0, min(1.0 - rw, x0 + dx))
                ny0 = max(0.0, min(1.0 - rh, y0 + dy))
                nb = (nx0, ny0, nx0 + rw, ny0 + rh)
            else:
                nl, nb_, nr, nt = self._edges
                nx0 = (x0 + dx) if nl else x0
                ny0 = (y0 + dy) if nb_ else y0
                nx1 = (x1 + dx) if nr else x1
                ny1 = (y1 + dy) if nt else y1
                nb = _clamp_bounds(nx0, ny0, nx1, ny1)
            ptr = self._space.as_pointer()
            info = ACTIVE_REGIONS.get(ptr)
            nb = _apply_region_to_space(context, self._space, nb, area=self._area, info=info)
            if info:
                info['bounds'] = nb
            SAVED_BOUNDS[ptr] = nb
            self._area.tag_redraw()
        return {'RUNNING_MODAL'}


def _resolve_target_area(context, ptr_override=0):
    target_ptr = ptr_override or _MENU_TARGET_PTR
    if target_ptr:
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == target_ptr:
                    return a
    if context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area):
        return context.area
    for a in layout_state.views(context.screen):
        if a.spaces.active.as_pointer() in ACTIVE_REGIONS:
            return a
    views = layout_state.views(context.screen)
    return views[0] if views else None


class OPENXSI_OT_render_region_action(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_action'
    bl_label = 'Render Region Action'
    action: bpy.props.StringProperty(default='REFRESH')
    value: bpy.props.StringProperty(default='')

    def execute(self, context):
        act = self.action.upper()
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        info = ACTIVE_REGIONS.get(ptr)

        if act == 'REFRESH':
            if area and info and not info.get('hidden'):
                _refresh_region(context, area)
            else:
                for a in layout_state.views(context.screen):
                    if a.spaces.active.as_pointer() in ACTIVE_REGIONS:
                        _refresh_region(context, a)
            _notice(context, 'Render Region refreshed')
        elif act == 'HIDE' and area:
            _hide_region(context, area)
            _notice(context, 'Render Region hidden')
        elif act == 'HIDE_ALL':
            shown = [a for a in layout_state.views(context.screen) if ACTIVE_REGIONS.get(a.spaces.active.as_pointer(), {}).get('hidden') is False]
            if shown:
                for a in shown:
                    _hide_region(context, a)
                _notice(context, 'All Render Regions hidden')
            else:
                any_restored = False
                for a in layout_state.views(context.screen):
                    p_a = a.spaces.active.as_pointer()
                    if p_a in ACTIVE_REGIONS or p_a in SAVED_BOUNDS:
                        _enable_region(context, a)
                        any_restored = True
                if not any_restored and area:
                    _enable_region(context, area)
                _notice(context, 'Render Regions displayed')
        elif act == 'CLOSE' and area:
            _close_region(context, area)
            _notice(context, 'Render Region closed')
        elif act == 'COPY_ALL' and area:
            b = (info['bounds'] if info else None) or SAVED_BOUNDS.get(ptr) or (0.18, 0.16, 0.82, 0.84)
            for a in layout_state.views(context.screen):
                _enable_region(context, a, bounds=b)
            _notice(context, 'Copied Render Region to all viewports')
        elif act == 'TRACK':
            if info is not None:
                info['track_selection'] = not bool(info.get('track_selection', False))
                nxt = info['track_selection']
            else:
                nxt = not bool(context.scene.get('openxsi_region_track_selection', False))
                context.scene['openxsi_region_track_selection'] = nxt
            _ensure_track_timer()
            _notice(context, f'Render Region Track Selection: {"ON" if nxt else "OFF"}')
        elif act == 'SEL_ONLY' and info is not None:
            info['render_sel_only'] = not bool(info.get('render_sel_only', False))
            _apply_selection_only(context, info)
            if area:
                area.tag_redraw()
            _notice(context, f'Render Selection Only: {"ON" if info["render_sel_only"] else "OFF"}')
        elif act == 'REFRESH_MODE':
            mode = self.value or 'INTERACTIVE'
            if info is not None:
                info['refresh_mode'] = mode
            context.scene['openxsi_region_refresh_mode'] = mode
            _notice(context, f'Render Region Refresh Mode: {dict(REFRESH_MODES).get(mode, mode)}')
        elif act == 'DISPLAY_MODE':
            dm = self.value or 'RGB'
            if info is not None:
                info['display_mode'] = dm
                if area:
                    _apply_region_to_space(context, area.spaces.active, info['bounds'], area=area, info=info)
                    area.tag_redraw()
            context.scene['openxsi_region_display_mode'] = dm
            _notice(context, f'Render Region Display: {dict(DISPLAY_MODES).get(dm, dm)}')
        elif act == 'SAVE':
            bpy.ops.openxsi.pass_render('INVOKE_DEFAULT', animation=False, write_frame=False)
        elif act == 'OPTIONS':
            bpy.ops.openxsi.render_region_options('INVOKE_DEFAULT', space_ptr=str(ptr))
        return {'FINISHED'}


class OPENXSI_MT_render_region_refresh_mode(bpy.types.Menu):
    bl_label = 'Refresh Mode'

    def draw(self, context):
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        cur = (ACTIVE_REGIONS.get(ptr) or {}).get('refresh_mode', context.scene.get('openxsi_region_refresh_mode', 'INTERACTIVE'))
        for key, lbl in REFRESH_MODES:
            op = self.layout.operator('openxsi.render_region_action', text=lbl, icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF')
            op.action = 'REFRESH_MODE'
            op.value = key


class OPENXSI_MT_render_region_display_mode(bpy.types.Menu):
    bl_label = 'Display'

    def draw(self, context):
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        cur = (ACTIVE_REGIONS.get(ptr) or {}).get('display_mode', context.scene.get('openxsi_region_display_mode', 'RGB'))
        for key, lbl in DISPLAY_MODES:
            op = self.layout.operator('openxsi.render_region_action', text=lbl, icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF')
            op.action = 'DISPLAY_MODE'
            op.value = key


class OPENXSI_MT_render_region_menu(bpy.types.Menu):
    """Softimage Render Region upper-left triangle / right-click border menu."""
    bl_label = 'Render Region'

    def draw(self, context):
        layout = self.layout
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        info = ACTIVE_REGIONS.get(ptr) or {}
        op = layout.operator('openxsi.render_region_action', text='Refresh'); op.action = 'REFRESH'
        layout.menu('OPENXSI_MT_render_region_refresh_mode', text='Refresh Mode')
        layout.separator()
        layout.menu('OPENXSI_MT_render_region_display_mode', text='Display')
        layout.separator()
        tr_on = bool(info.get('track_selection', context.scene.get('openxsi_region_track_selection', False)))
        op = layout.operator('openxsi.render_region_action', text='Track Selection', icon='CHECKBOX_HLT' if tr_on else 'CHECKBOX_DEHLT'); op.action = 'TRACK'
        so_on = bool(info.get('render_sel_only', False))
        op = layout.operator('openxsi.render_region_action', text='Render Selection Only', icon='CHECKBOX_HLT' if so_on else 'CHECKBOX_DEHLT'); op.action = 'SEL_ONLY'
        layout.separator()
        op = layout.operator('openxsi.render_region_action', text='Options...'); op.action = 'OPTIONS'
        op = layout.operator('openxsi.render_region_action', text='Save As...'); op.action = 'SAVE'
        layout.separator()
        op = layout.operator('openxsi.render_region_action', text='Hide Region (Shift+Q)'); op.action = 'HIDE'
        op = layout.operator('openxsi.render_region_action', text='Close Region'); op.action = 'CLOSE'


def _draw_region_ppg():
    if not PPG_STATES:
        return
    ctx = bpy.context
    win = ctx.window
    if not win:
        return
    st = PPG_STATES.get(win.as_pointer())
    if not st or not ctx.region or ctx.region.type != 'WINDOW':
        return
    p = ppg.Painter(ctx.region, ctx.preferences.system.ui_scale or 1.0)
    st['painter'] = p
    lw, lh = p.background('Render Region Options', help_topic='render-region')
    y = p.tabs(50, [('Render', 'Render'), ('Region', 'Region')], st['tab'])
    sc = ctx.scene
    sp_ptr = st.get('space_ptr', 0)
    info = ACTIVE_REGIONS.get(sp_ptr) or {}
    gx, gw = 10, max(200, lw - 20)
    ix, iw = gx + 10, gw - 20
    bx = ix + 146

    if st['tab'] == 'Render':
        p.group(gx, y, gw, 214, 'Render Region Options (Cycles GPU)')
        ry = y + 18
        p.checkbox_right(ix, ry, iw, 'use_pass', 'Use Current Pass Options', bool(info.get('use_pass_opts', True)))
        ry += 22
        rm_lbl = dict(REFRESH_MODES).get(info.get('refresh_mode', sc.get('openxsi_region_refresh_mode', 'INTERACTIVE')), 'Interactive')
        p.choice(ix, ry, iw, 'refresh_mode', 'Refresh Mode', rm_lbl, box_x=bx)
        ry += 23
        dm_lbl = dict(DISPLAY_MODES).get(info.get('display_mode', sc.get('openxsi_region_display_mode', 'RGB')), 'RGB Only')
        p.choice(ix, ry, iw, 'display_mode', 'Display Mode', dm_lbl, box_x=bx)
        ry += 23
        p.slider(ix, ry, iw, 'samples', 'Max Samples (Accuracy)', float(sc.cycles.preview_samples), 1, 128, fmt='{:.0f}', box_x=bx)
        ry += 22
        p.checkbox_right(ix, ry, iw, 'denoise', 'Use Viewport Denoising', bool(sc.cycles.use_preview_denoising))
        ry += 20
        p.slider(ix, ry, iw, 'bounces', 'Max Bounces', float(sc.cycles.max_bounces), 1, 32, fmt='{:.0f}', box_x=bx)
        ry += 22
        p.checkbox_right(ix, ry, iw, 'track', 'Track Selection', bool(info.get('track_selection', sc.get('openxsi_region_track_selection', False))))
        ry += 20
        p.checkbox_right(ix, ry, iw, 'sel_only', 'Render Selection Only', bool(info.get('render_sel_only', False)))
        y += 220
        p.button(gx, y, 124, 22, 'refresh', 'Refresh Region')
        p.button(gx + 132, y, 134, 22, 'draw_box', 'Region Tool (Q)')
        p.button(gx + 274, y, 114, 22, 'close_reg', 'Hide (Shift+Q)')
    else:
        p.group(gx, y, gw, 162, 'Region Bounds (Normalized 0..1)')
        b = info.get('bounds') or SAVED_BOUNDS.get(sp_ptr) or (0.18, 0.16, 0.82, 0.84)
        ry = y + 20
        p.slider(ix, ry, iw, 'min_x', 'Left (Min X)', b[0], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_x', 'Right (Max X)', b[2], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'min_y', 'Bottom (Min Y)', b[1], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_y', 'Top (Max Y)', b[3], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 28
        p.button(ix, ry, 118, 22, 'reset_full', 'Full Viewport')
        p.button(ix + 126, ry, 128, 22, 'close_reg', 'Hide (Shift+Q)')

    pop = st.get('popup')
    if pop:
        pk, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        p.border_round(px, py, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        for idx, (val, lbl) in enumerate(opts):
            oy = py + 2 + idx * 19
            p.text(px + 6, oy + 2, lbl, size=9.6, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pk}:{idx}', px, oy, px + pw, oy + 19, (pk, val)))


class OPENXSI_OT_render_region_options(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_options'
    bl_label = 'Render Region Options'
    space_ptr: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        sp_ptr = int(self.space_ptr) if self.space_ptr.isdigit() else 0
        if not sp_ptr and context.area and context.area.type == 'VIEW_3D':
            sp_ptr = context.area.spaces.active.as_pointer()
        if not sp_ptr and ACTIVE_REGIONS:
            sp_ptr = next(iter(ACTIVE_REGIONS))
        win, _ = ppg.open_ppg_window(context, 'openxsi_render_region_ppg', 'Render Region Options', 416, 336)
        if win is None:
            return {'CANCELLED'}
        self._win_ptr = win.as_pointer()
        self._drag = None
        PPG_STATES[self._win_ptr] = {'tab': 'Render', 'space_ptr': sp_ptr, 'painter': None, 'popup': None}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _find_space_area(self, sp_ptr):
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == sp_ptr:
                    return w, a
        return None, None

    def _apply_slider(self, context, st, key, val):
        sc = context.scene
        sp_ptr = st.get('space_ptr', 0)
        w_t, a_t = self._find_space_area(sp_ptr)
        if key == 'samples':
            sc.cycles.preview_samples = max(1, int(round(val)))
        elif key == 'bounces':
            sc.cycles.max_bounces = max(1, int(round(val)))
        elif key in {'min_x', 'max_x', 'min_y', 'max_y'} and a_t:
            b = list(ACTIVE_REGIONS.get(sp_ptr, {}).get('bounds') or SAVED_BOUNDS.get(sp_ptr) or (0.18, 0.16, 0.82, 0.84))
            b[{'min_x': 0, 'min_y': 1, 'max_x': 2, 'max_y': 3}[key]] = float(val)
            with context.temp_override(window=w_t, area=a_t):
                _enable_region(bpy.context, a_t, bounds=tuple(b))

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self._win_ptr), None)
        st = PPG_STATES.get(self._win_ptr)
        if win is None or st is None:
            PPG_STATES.pop(self._win_ptr, None)
            ppg.clear_pointer_state(self._win_ptr)
            return {'FINISHED'}
        area = win.screen.areas[0] if win.screen.areas else None
        painter = st.get('painter')
        same = (context.window == win)
        ppg.update_pointer_state(self._win_ptr, area, painter, event, same_window=same)
        if not same:
            return {'PASS_THROUGH'}
        if event.type == 'ESC' and event.value == 'PRESS':
            if st.get('popup'):
                st['popup'] = None
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            PPG_STATES.pop(self._win_ptr, None)
            ppg.clear_pointer_state(self._win_ptr)
            with context.temp_override(window=win):
                bpy.ops.wm.window_close()
            return {'FINISHED'}
        if self._drag and event.type == 'MOUSEMOVE' and painter:
            key, x0, x1, vmin, vmax = self._drag
            lx = (event.mouse_x - painter.region.x) / painter.s
            t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
            self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
            if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        if self._drag and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._drag = None
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and painter:
            mx = event.mouse_x - painter.region.x
            my = event.mouse_y - painter.region.y
            hit = painter.hit_test(mx, my)
            if hit:
                kind, key, x0, y0, x1, y1, extra = hit
                sc = context.scene
                sp_ptr = st.get('space_ptr', 0)
                w_t, a_t = self._find_space_area(sp_ptr)
                info = ACTIVE_REGIONS.get(sp_ptr)
                if kind == 'POP_OPT':
                    pk, val = extra
                    if pk == 'refresh_mode':
                        sc['openxsi_region_refresh_mode'] = val
                        if info is not None: info['refresh_mode'] = val
                    elif pk == 'display_mode':
                        sc['openxsi_region_display_mode'] = val
                        if info is not None:
                            info['display_mode'] = val
                            if a_t:
                                with context.temp_override(window=w_t, area=a_t):
                                    _apply_region_to_space(bpy.context, a_t.spaces.active, info['bounds'], area=a_t, info=info)
                                a_t.tag_redraw()
                    st['popup'] = None
                    if area: area.tag_redraw()
                    return {'RUNNING_MODAL'}
                st['popup'] = None
                if kind == 'HELP':
                    try: __import__('openxsi_docs').open_topic(key or 'render-region')
                    except Exception: pass
                elif kind == 'TAB':
                    st['tab'] = key
                elif kind == 'CHOICE':
                    if key == 'refresh_mode':
                        st['popup'] = ('refresh_mode', x0, y1 + 1, max(160, x1 - x0), list(REFRESH_MODES))
                    elif key == 'display_mode':
                        st['popup'] = ('display_mode', x0, y1 + 1, max(160, x1 - x0), list(DISPLAY_MODES))
                elif kind == 'CHECK':
                    if key == 'denoise':
                        sc.cycles.use_preview_denoising = not bool(sc.cycles.use_preview_denoising)
                    elif key == 'use_pass' and info is not None:
                        info['use_pass_opts'] = not bool(info.get('use_pass_opts', True))
                    elif key == 'track':
                        nxt = not bool(info.get('track_selection', sc.get('openxsi_region_track_selection', False))) if info is not None else not bool(sc.get('openxsi_region_track_selection', False))
                        sc['openxsi_region_track_selection'] = nxt
                        if info is not None: info['track_selection'] = nxt
                        _ensure_track_timer()
                    elif key == 'sel_only' and info is not None:
                        info['render_sel_only'] = not bool(info.get('render_sel_only', False))
                        _apply_selection_only(context, info)
                        if a_t: a_t.tag_redraw()
                elif kind == 'SLIDER':
                    vmin, vmax = extra
                    lx = mx / painter.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
                    self._drag = (key, x0, x1, vmin, vmax)
                elif kind == 'BTN':
                    if key == 'refresh' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _refresh_region(bpy.context, a_t)
                    elif key == 'reset_full' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _enable_region(bpy.context, a_t, bounds=(0.02, 0.02, 0.98, 0.98))
                    elif key == 'close_reg' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _hide_region(bpy.context, a_t)
                    elif key == 'draw_box' and a_t:
                        reg = next((r for r in a_t.regions if r.type == 'WINDOW'), None)
                        with context.temp_override(window=w_t, area=a_t, region=reg):
                            bpy.ops.openxsi.render_region_draw('INVOKE_DEFAULT')
                if area: area.tag_redraw()
            else:
                st['popup'] = None
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


_CLASSES = (
    OPENXSI_OT_render_region_tool,
    OPENXSI_OT_render_region_toggle,
    OPENXSI_OT_render_region_interact,
    OPENXSI_OT_render_region_action,
    OPENXSI_MT_render_region_refresh_mode,
    OPENXSI_MT_render_region_display_mode,
    OPENXSI_MT_render_region_menu,
    OPENXSI_OT_render_region_options,
)


def register():
    global DRAW_HANDLE, PPG_DRAW_HANDLE
    for cls in _CLASSES:
        if not hasattr(bpy.types, cls.__name__):
            bpy.utils.register_class(cls)
    if not bpy.app.background:
        if DRAW_HANDLE is None:
            DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_region_overlay, (), 'WINDOW', 'POST_PIXEL')
        if PPG_DRAW_HANDLE is None:
            PPG_DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_region_ppg, (), 'WINDOW', 'POST_PIXEL')
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name, space in (('3D View', 'VIEW_3D'), ('Object Mode', 'EMPTY'), ('Mesh', 'EMPTY')):
            km = kc.keymaps.get(name) or kc.keymaps.new(name=name, space_type=space, region_type='WINDOW')
            # Softimage exact shortcuts:
            #   Q       = Activate Render Region Tool (drag to draw, click to close, Esc to exit)
            #   Shift+Q = Hide / Unhide Render Region
            k1 = km.keymap_items.new('openxsi.render_region_draw', 'Q', 'PRESS', shift=False, ctrl=False, alt=False, head=True)
            k2 = km.keymap_items.new('openxsi.render_region_toggle', 'Q', 'PRESS', shift=True, ctrl=False, alt=False, head=True)
            k3 = km.keymap_items.new('openxsi.render_region_interact', 'LEFTMOUSE', 'PRESS', head=True)
            k4 = km.keymap_items.new('openxsi.render_region_interact', 'RIGHTMOUSE', 'PRESS', head=True)
            KEYMAPS.extend([(km, k1), (km, k2), (km, k3), (km, k4)])
    try:
        import menu_system
        menu_system.COMMANDS['Render/Render/Regions/Region Tool'] = ('openxsi.render_region_draw', {})
        menu_system.COMMANDS['Render/Render/Regions/Hide/Unhide'] = ('openxsi.render_region_action', {'action': 'HIDE_ALL'})
        menu_system.COMMANDS['Render/Render/Regions/Refresh'] = ('openxsi.render_region_action', {'action': 'REFRESH'})
        menu_system.COMMANDS['Render/Render/Regions/Track Selection'] = ('openxsi.render_region_action', {'action': 'TRACK'})
        menu_system.COMMANDS['Render/Render/Regions/Save Region Image As...'] = ('openxsi.render_region_action', {'action': 'SAVE'})
        menu_system.COMMANDS['Render/Render/Regions/Active Viewport Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/All Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/Region Copy/Active Viewport to All Viewports'] = ('openxsi.render_region_action', {'action': 'COPY_ALL'})
    except Exception:
        pass


def unregister():
    global DRAW_HANDLE, PPG_DRAW_HANDLE, _TRACK_TIMER_ON
    if bpy.app.timers.is_registered(_track_selection_tick):
        bpy.app.timers.unregister(_track_selection_tick)
    _TRACK_TIMER_ON = False
    for km, item in KEYMAPS:
        try:
            km.keymap_items.remove(item)
        except Exception:
            pass
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    if PPG_DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(PPG_DRAW_HANDLE, 'WINDOW')
        PPG_DRAW_HANDLE = None
    ACTIVE_REGIONS.clear()
    PPG_STATES.clear()
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
