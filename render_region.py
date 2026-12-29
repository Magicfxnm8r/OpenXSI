"""Softimage-authentic in-viewport interactive Render Region (Q / Shift+Q).

Uses Blender's native Cycles GPU progressive viewport Render Border
(space.shading.type = 'RENDERED' + space.use_render_border = True)
with a Softimage-styled dashed frame, live corner/edge resize handles,
title bar controls, and a Softimage Render Region Options PPG.
Zero idle overhead when no region is active.
"""
import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader

import layout_state
import softimage_ppg as ppg

# Maps space.as_pointer() -> dict(prev_shading, min_x, max_x, min_y, max_y, area_ptr, win_ptr)
ACTIVE_REGIONS = {}
SAVED_BOUNDS = {}
DRAW_HANDLE = None
KEYMAPS = []
PPG_STATES = {}
PPG_DRAW_HANDLE = None
_DRAG_PREVIEW = None  # (space_ptr, x0, y0, x1, y1) during Shift+Q rubber-band draw


def _clamp_bounds(min_x, min_y, max_x, max_y):
    min_x = max(0.0, min(0.95, float(min_x)))
    min_y = max(0.0, min(0.95, float(min_y)))
    max_x = max(min_x + 0.05, min(1.0, float(max_x)))
    max_y = max(min_y + 0.05, min(1.0, float(max_y)))
    return min_x, min_y, max_x, max_y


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
        scene.render.use_border = True
        scene.render.use_crop_to_border = False
        scene.render.border_min_x = max(0.0, min(0.98, (x0 - cx0) / cw))
        scene.render.border_max_x = max(scene.render.border_min_x + 0.02, min(1.0, (x1 - cx0) / cw))
        scene.render.border_min_y = max(0.0, min(0.98, (y0 - cy0) / ch))
        scene.render.border_max_y = max(scene.render.border_min_y + 0.02, min(1.0, (y1 - cy0) / ch))
    except Exception:
        pass


def _apply_region_to_space(context, space, bounds, area=None):
    min_x, min_y, max_x, max_y = _clamp_bounds(*bounds)
    space.use_render_border = True
    space.render_border_min_x = min_x
    space.render_border_min_y = min_y
    space.render_border_max_x = max_x
    space.render_border_max_y = max_y
    if area is not None:
        _sync_camera_render_border(context, area, space, (min_x, min_y, max_x, max_y), True)
    # Ensure Cycles GPU is ready for fast interactive viewport rendering
    scene = context.scene
    if scene.render.engine != 'CYCLES':
        scene.render.engine = 'CYCLES'
    try:
        import render_preview as _rp
        _rp.ensure_cycles_gpu()
        if scene.cycles.preview_samples > 64 or scene.cycles.preview_samples == 0:
            scene.cycles.preview_samples = 32
        scene.cycles.use_preview_denoising = True
    except Exception:
        pass
    if space.shading.type != 'RENDERED':
        space.shading.type = 'RENDERED'
    return (min_x, min_y, max_x, max_y)


def _enable_region(context, area, bounds=None):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None:
        prev = space.shading.type if space.shading.type != 'RENDERED' else 'WIREFRAME'
        b = bounds or SAVED_BOUNDS.get(ptr) or (0.18, 0.16, 0.82, 0.84)
        b = _apply_region_to_space(context, space, b, area=area)
        ACTIVE_REGIONS[ptr] = {
            'prev_shading': prev,
            'bounds': b,
            'area_ptr': area.as_pointer(),
            'win_ptr': context.window.as_pointer() if context.window else 0,
        }
        SAVED_BOUNDS[ptr] = b
    else:
        b = _apply_region_to_space(context, space, bounds or info['bounds'], area=area)
        info['bounds'] = b
        SAVED_BOUNDS[ptr] = b
    area.tag_redraw()


def _disable_region(context, area):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.pop(ptr, None)
    if info is not None:
        SAVED_BOUNDS[ptr] = (
            space.render_border_min_x,
            space.render_border_min_y,
            space.render_border_max_x,
            space.render_border_max_y,
        )
        space.use_render_border = False
        _sync_camera_render_border(context, area, space, (0, 0, 1, 1), False)
        space.shading.type = info.get('prev_shading', 'WIREFRAME')
    elif space.use_render_border and space.shading.type == 'RENDERED':
        space.use_render_border = False
        space.shading.type = 'WIREFRAME'
    area.tag_redraw()


def _region_pixel_rect(region, bounds):
    w, h = max(1, region.width), max(1, region.height)
    x0 = bounds[0] * w
    y0 = bounds[1] * h
    x1 = bounds[2] * w
    y1 = bounds[3] * h
    return x0, y0, x1, y1


def _region_bar_buttons(x0, y1, scale):
    bh = 18 * scale
    by0 = y1 + 1 * scale
    by1 = by0 + bh
    # Top-left Softimage Render Region mini title bar + action buttons
    btns = []
    cx = x0
    title_w = 88 * scale
    btns.append(('MOVE', cx, by0, cx + title_w, by1, 'Render Region'))
    cx += title_w + 2 * scale
    for aid, lbl, bw in (('REFRESH', 'R', 18), ('OPTIONS', 'Opt', 28), ('CLOSE', '×', 18)):
        w = bw * scale
        btns.append((aid, cx, by0, cx + w, by1, lbl))
        cx += w + 2 * scale
    return btns


def _draw_region_overlay():
    if not ACTIVE_REGIONS and _DRAG_PREVIEW is None:
        return
    ctx = bpy.context
    area = ctx.area
    region = ctx.region
    if not area or area.type != 'VIEW_3D' or not region or layout_state.is_toolbar(area):
        return
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    drag = _DRAG_PREVIEW if (_DRAG_PREVIEW and _DRAG_PREVIEW[0] == ptr) else None
    if info is None and drag is None:
        return

    scale = ctx.preferences.system.ui_scale or 1.0
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    blend = gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')

        def draw_rect(x0, y0, x1, y1, col):
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            b = batch_for_shader(shader, 'TRI_FAN', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        def draw_outline(x0, y0, x1, y1, col):
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            b = batch_for_shader(shader, 'LINE_STRIP', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        if info is not None:
            # Keep synced with Blender's space render border
            b = (space.render_border_min_x, space.render_border_min_y,
                 space.render_border_max_x, space.render_border_max_y)
            info['bounds'] = b
            x0, y0, x1, y1 = _region_pixel_rect(region, b)
            # Outer Softimage shadow frame + bright inner border
            draw_outline(x0 - 1, y0 - 1, x1 + 1, y1 + 1, (0.08, 0.08, 0.08, 0.85))
            draw_outline(x0, y0, x1, y1, (0.86, 0.90, 0.94, 0.95))
            # Corner resize handles (6px squares)
            hs = 3.5 * scale
            for hx, hy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                draw_rect(hx - hs, hy - hs, hx + hs, hy + hs, (0.88, 0.90, 0.92, 0.95))
                draw_outline(hx - hs, hy - hs, hx + hs, hy + hs, (0.12, 0.12, 0.12, 0.95))
            # Mini top-left Softimage bar
            for aid, bx0, by0, bx1, by1, lbl in _region_bar_buttons(x0, y1, scale):
                bg = (0.31, 0.42, 0.54, 0.92) if aid == 'MOVE' else (0.64, 0.63, 0.62, 0.94)
                fg = (0.96, 0.97, 0.98, 1.0) if aid == 'MOVE' else (0.08, 0.08, 0.08, 1.0)
                draw_rect(bx0, by0, bx1, by1, bg)
                draw_outline(bx0, by0, bx1, by1, (0.20, 0.20, 0.20, 0.9))
                blf.size(0, 10.5 * scale)
                tw, th = blf.dimensions(0, lbl)
                blf.color(0, *fg)
                blf.position(0, bx0 + (bx1 - bx0 - tw) * 0.5, by0 + (by1 - by0 - th) * 0.5 + 1, 0)
                blf.draw(0, lbl)

        if drag is not None:
            _, dx0, dy0, dx1, dy1 = drag
            lx0, lx1 = min(dx0, dx1), max(dx0, dx1)
            ly0, ly1 = min(dy0, dy1), max(dy0, dy1)
            draw_rect(lx0, ly0, lx1, ly1, (0.35, 0.55, 0.78, 0.16))
            draw_outline(lx0, ly0, lx1, ly1, (0.92, 0.96, 1.0, 0.95))
    finally:
        gpu.state.blend_set(blend)


class OPENXSI_OT_render_region_toggle(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_toggle'
    bl_label = 'Render Region (Active Viewport)'
    bl_description = 'Toggle Softimage interactive Render Region in the active 3D viewport (Q)'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def execute(self, context):
        area = context.area
        ptr = area.spaces.active.as_pointer()
        if ptr in ACTIVE_REGIONS or (area.spaces.active.use_render_border and area.spaces.active.shading.type == 'RENDERED'):
            _disable_region(context, area)
            try:
                __import__('footer_controls').notice(context, 'Render Region: OFF')
            except Exception:
                pass
        else:
            _enable_region(context, area)
            try:
                __import__('footer_controls').notice(context, 'Render Region: ON (Q to hide, Shift+Q to redraw box)')
            except Exception:
                pass
        return {'FINISHED'}


class OPENXSI_OT_render_region_draw(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_draw'
    bl_label = 'Draw Render Region'
    bl_description = 'Drag a rectangle in the viewport to define an interactive Softimage Render Region (Shift+Q)'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def invoke(self, context, event):
        self._area = context.area
        self._region = next((r for r in self._area.regions if r.type == 'WINDOW'), context.region)
        self._space_ptr = self._area.spaces.active.as_pointer()
        self._dragging = False
        self._x0 = self._x1 = event.mouse_x - self._region.x
        self._y0 = self._y1 = event.mouse_y - self._region.y
        context.window.cursor_modal_set('CROSSHAIR')
        context.workspace.status_text_set('OpenXSI Render Region: Drag a box with LMB | RMB/Esc cancels')
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _end(self, context, cancel=False):
        global _DRAG_PREVIEW
        _DRAG_PREVIEW = None
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        if self._area:
            self._area.tag_redraw()
        return {'CANCELLED'} if cancel else {'FINISHED'}

    def modal(self, context, event):
        global _DRAG_PREVIEW
        if event.type in {'ESC', 'RIGHTMOUSE', 'WINDOW_DEACTIVATE'}:
            return self._end(context, cancel=True)
        rx = event.mouse_x - self._region.x
        ry = event.mouse_y - self._region.y
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self._dragging = True
            self._x0 = self._x1 = rx
            self._y0 = self._y1 = ry
            _DRAG_PREVIEW = (self._space_ptr, rx, ry, rx, ry)
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE' and self._dragging:
            self._x1, self._y1 = rx, ry
            _DRAG_PREVIEW = (self._space_ptr, self._x0, self._y0, rx, ry)
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self._dragging:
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
            return self._end(context, cancel=False)
        return {'RUNNING_MODAL'}


class OPENXSI_OT_render_region_interact(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_interact'
    bl_label = 'Render Region Handle Drag'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return bool(
            ACTIVE_REGIONS and context.area and context.area.type == 'VIEW_3D'
            and context.area.spaces.active.as_pointer() in ACTIVE_REGIONS
            and context.region and context.region.type == 'WINDOW'
        )

    def invoke(self, context, event):
        area = context.area
        region = context.region
        space = area.spaces.active
        ptr = space.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        if not info:
            return {'PASS_THROUGH'}
        scale = context.preferences.system.ui_scale or 1.0
        mx = event.mouse_x - region.x
        my = event.mouse_y - region.y
        b = (space.render_border_min_x, space.render_border_min_y,
             space.render_border_max_x, space.render_border_max_y)
        x0, y0, x1, y1 = _region_pixel_rect(region, b)

        # Check mini bar buttons first
        for aid, bx0, by0, bx1, by1, _ in _region_bar_buttons(x0, y1, scale):
            if bx0 <= mx <= bx1 and by0 <= my <= by1:
                if aid == 'CLOSE':
                    _disable_region(context, area)
                    return {'FINISHED'}
                if aid == 'REFRESH':
                    space.shading.type = 'SOLID'
                    space.shading.type = 'RENDERED'
                    area.tag_redraw()
                    return {'FINISHED'}
                if aid == 'OPTIONS':
                    bpy.ops.openxsi.render_region_options('INVOKE_DEFAULT', space_ptr=str(ptr))
                    return {'FINISHED'}
                if aid == 'MOVE':
                    self._mode = 'MOVE'
                    self._start_mouse = (mx, my)
                    self._start_bounds = b
                    self._area = area
                    self._region = region
                    self._space = space
                    context.window_manager.modal_handler_add(self)
                    return {'RUNNING_MODAL'}

        # Check border edges/corners within 7px tolerance
        tol = 7.0 * scale
        near_l = abs(mx - x0) <= tol and (y0 - tol <= my <= y1 + tol)
        near_r = abs(mx - x1) <= tol and (y0 - tol <= my <= y1 + tol)
        near_b = abs(my - y0) <= tol and (x0 - tol <= mx <= x1 + tol)
        near_t = abs(my - y1) <= tol and (x0 - tol <= mx <= x1 + tol)
        if not (near_l or near_r or near_b or near_t):
            return {'PASS_THROUGH'}
        self._mode = 'RESIZE'
        self._edges = (near_l, near_b, near_r, near_t)
        self._start_mouse = (mx, my)
        self._start_bounds = b
        self._area = area
        self._region = region
        self._space = space
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} or (event.type == 'LEFTMOUSE' and event.value == 'RELEASE'):
            if event.type in {'ESC', 'RIGHTMOUSE'}:
                _apply_region_to_space(context, self._space, self._start_bounds, area=self._area)
                self._area.tag_redraw()
            return {'FINISHED'}
        if event.type == 'MOUSEMOVE':
            w = max(1.0, float(self._region.width))
            h = max(1.0, float(self._region.height))
            mx = event.mouse_x - self._region.x
            my = event.mouse_y - self._region.y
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
            nb = _apply_region_to_space(context, self._space, nb, area=self._area)
            ptr = self._space.as_pointer()
            if ptr in ACTIVE_REGIONS:
                ACTIVE_REGIONS[ptr]['bounds'] = nb
            SAVED_BOUNDS[ptr] = nb
            self._area.tag_redraw()
        return {'RUNNING_MODAL'}


class OPENXSI_OT_render_region_action(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_action'
    bl_label = 'Render Region Action'
    action: bpy.props.StringProperty(default='REFRESH')

    def execute(self, context):
        act = self.action.upper()
        area = context.area
        if not area or area.type != 'VIEW_3D' or layout_state.is_toolbar(area):
            area = next((a for a in layout_state.views(context.screen) if a.spaces.active.as_pointer() in ACTIVE_REGIONS), None)
            if area is None:
                views = layout_state.views(context.screen)
                area = views[0] if views else None
        if act == 'REFRESH' and area:
            sp = area.spaces.active
            if sp.shading.type == 'RENDERED':
                sp.shading.type = 'SOLID'
                sp.shading.type = 'RENDERED'
                area.tag_redraw()
            try:
                __import__('footer_controls').notice(context, 'Render Region refreshed')
            except Exception:
                pass
        elif act == 'COPY_ALL' and area:
            b = ACTIVE_REGIONS.get(area.spaces.active.as_pointer(), {}).get('bounds', (0.18, 0.16, 0.82, 0.84))
            for a in layout_state.views(context.screen):
                _enable_region(context, a, bounds=b)
        elif act == 'TRACK':
            cur = bool(context.scene.get('openxsi_region_track_selection', False))
            context.scene['openxsi_region_track_selection'] = not cur
            try:
                __import__('footer_controls').notice(context, f'Render Region Track Selection: {"ON" if not cur else "OFF"}')
            except Exception:
                pass
        elif act == 'SAVE':
            bpy.ops.openxsi.pass_render('INVOKE_DEFAULT', animation=False, write_frame=False)
        else:
            try:
                __import__('footer_controls').notice(context, f'Render Region: {self.action}')
            except Exception:
                pass
        return {'FINISHED'}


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
    lw, lh = p.background('Render Region Options')
    y = p.tabs(50, [('Render', 'Render'), ('Region', 'Region')], st['tab'])
    sc = ctx.scene
    gx, gw = 10, max(200, lw - 20)
    ix, iw = gx + 10, gw - 20
    bx = ix + 132
    if st['tab'] == 'Render':
        p.group(gx, y, gw, 148, 'Cycles Viewport Render Region')
        ry = y + 20
        p.slider(ix, ry, iw, 'samples', 'Viewport Samples', float(sc.cycles.preview_samples), 1, 256, fmt='{:.0f}', box_x=bx)
        ry += 24
        p.checkbox_right(ix, ry, iw, 'denoise', 'Use Viewport Denoising', bool(sc.cycles.use_preview_denoising))
        ry += 22
        p.slider(ix, ry, iw, 'bounces', 'Max Bounces', float(sc.cycles.max_bounces), 1, 32, fmt='{:.0f}', box_x=bx)
        ry += 24
        p.checkbox_right(ix, ry, iw, 'track', 'Track Selection', bool(sc.get('openxsi_region_track_selection', False)))
        ry += 26
        p.button(ix, ry, 118, 22, 'refresh', 'Refresh Region')
        p.button(ix + 126, ry, 134, 22, 'draw_box', 'Draw Box (Shift+Q)')
    else:
        p.group(gx, y, gw, 152, 'Region Bounds (Normalized 0..1)')
        sp_ptr = st.get('space_ptr', 0)
        b = ACTIVE_REGIONS.get(sp_ptr, {}).get('bounds') or SAVED_BOUNDS.get(sp_ptr) or (0.18, 0.16, 0.82, 0.84)
        ry = y + 20
        p.slider(ix, ry, iw, 'min_x', 'Left (Min X)', b[0], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_x', 'Right (Max X)', b[2], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'min_y', 'Bottom (Min Y)', b[1], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_y', 'Top (Max Y)', b[3], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 26
        p.button(ix, ry, 118, 22, 'reset_full', 'Full Viewport')
        p.button(ix + 126, ry, 128, 22, 'close_reg', 'Hide Region (Q)')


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
        win, _ = ppg.open_ppg_window(context, 'openxsi_render_region_ppg', 'Render Region Options', 410, 260)
        if win is None:
            return {'CANCELLED'}
        self._win_ptr = win.as_pointer()
        self._drag = None
        PPG_STATES[self._win_ptr] = {'tab': 'Render', 'space_ptr': sp_ptr, 'painter': None}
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
                if kind == 'TAB':
                    st['tab'] = key
                elif kind == 'CHECK':
                    if key == 'denoise':
                        sc.cycles.use_preview_denoising = not bool(sc.cycles.use_preview_denoising)
                    elif key == 'track':
                        sc['openxsi_region_track_selection'] = not bool(sc.get('openxsi_region_track_selection', False))
                elif kind == 'SLIDER':
                    vmin, vmax = extra
                    lx = mx / painter.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
                    self._drag = (key, x0, x1, vmin, vmax)
                elif kind == 'BTN':
                    if key == 'refresh' and a_t:
                        sp = a_t.spaces.active
                        if sp.shading.type == 'RENDERED':
                            sp.shading.type = 'SOLID'
                            sp.shading.type = 'RENDERED'
                            a_t.tag_redraw()
                    elif key == 'reset_full' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _enable_region(bpy.context, a_t, bounds=(0.02, 0.02, 0.98, 0.98))
                    elif key == 'close_reg' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _disable_region(bpy.context, a_t)
                    elif key == 'draw_box' and a_t:
                        reg = next((r for r in a_t.regions if r.type == 'WINDOW'), None)
                        with context.temp_override(window=w_t, area=a_t, region=reg):
                            bpy.ops.openxsi.render_region_draw('INVOKE_DEFAULT')
                if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


_CLASSES = (
    OPENXSI_OT_render_region_toggle,
    OPENXSI_OT_render_region_draw,
    OPENXSI_OT_render_region_interact,
    OPENXSI_OT_render_region_action,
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
            k1 = km.keymap_items.new('openxsi.render_region_toggle', 'Q', 'PRESS', head=True)
            k2 = km.keymap_items.new('openxsi.render_region_draw', 'Q', 'PRESS', shift=True, head=True)
            k3 = km.keymap_items.new('openxsi.render_region_interact', 'LEFTMOUSE', 'PRESS', head=True)
            KEYMAPS.extend([(km, k1), (km, k2), (km, k3)])
    try:
        import menu_system
        menu_system.COMMANDS['Render/Render/Regions/Region Tool'] = ('openxsi.render_region_draw', {})
        menu_system.COMMANDS['Render/Render/Regions/Hide/Unhide'] = ('openxsi.render_region_toggle', {})
        menu_system.COMMANDS['Render/Render/Regions/Refresh'] = ('openxsi.render_region_action', {'action': 'REFRESH'})
        menu_system.COMMANDS['Render/Render/Regions/Track Selection'] = ('openxsi.render_region_action', {'action': 'TRACK'})
        menu_system.COMMANDS['Render/Render/Regions/Save Region Image As...'] = ('openxsi.render_region_action', {'action': 'SAVE'})
        menu_system.COMMANDS['Render/Render/Regions/Active Viewport Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/All Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/Region Copy/Active Viewport to All Viewports'] = ('openxsi.render_region_action', {'action': 'COPY_ALL'})
    except Exception:
        pass


def unregister():
    global DRAW_HANDLE, PPG_DRAW_HANDLE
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
