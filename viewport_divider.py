"""Coupled four-view divider: drag vertical line (X), horizontal line (Y), or center (XY).

All four viewports scale together with ui_scale-aware minimum bounds so no pane or
header gets clipped. Intercepts Blender's corner split/join action zones around the
center intersection so dragging the center only resizes all four viewports together.
"""
import bpy

ENABLED = False
WATCHERS = set()
DRAGS = set()
KEYMAPS = []

CENTER_HIT = 11       # Click/press radius (leaves bottom-left pane maximize button clickable).
CENTER_DRAG_HIT = 22  # Drag radius (covers Blender's entire 4-way corner split/join zone).
LINE_HIT = 7


def _ui_scale():
    try:
        return float(bpy.context.preferences.system.ui_scale or 1.0)
    except Exception:
        return 1.0


def grid(screen):
    import layout_state
    if screen.get('openxsi_primitive_window') or screen.get('openxsi_layout_building'):
        return None
    areas = layout_state.views(screen)
    if len(areas) != 4:
        return None
    top = sorted(areas, key=lambda a: (-a.y, a.x))[:2]
    bottom = [a for a in areas if a not in top]
    tl, tr = sorted(top, key=lambda a: a.x)
    bl, br = sorted(bottom, key=lambda a: a.x)
    if abs(tl.y - tr.y) > 8 or abs(bl.y - br.y) > 8 or abs(tl.x - bl.x) > 8 or abs(tr.x - br.x) > 8:
        return None
    if abs(tl.y - (bl.y + bl.height)) > 12:
        return None
    if abs((tl.x + tl.width) - (bl.x + bl.width)) > 12:
        return None
    return tl, tr, bl, br


def center(g):
    tl, tr, bl, br = g
    vx = round((tl.x + tl.width + tr.x + bl.x + bl.width + br.x) / 4)
    hy = round((bl.y + bl.height + tl.y + br.y + br.height + tr.y) / 4)
    return vx, hy


def bounds(g):
    """Return safe (min_x, max_x, min_y, max_y) so no viewport or header clips."""
    tl, tr, bl, br = g
    scale = _ui_scale()
    left = max(tl.x, bl.x)
    right = min(tr.x + tr.width, br.x + br.width)
    bottom = max(bl.y, br.y)
    top = min(tl.y + tl.height, tr.y + tr.height)

    min_w = max(220, round(260 * scale))
    min_h = max(120, round(150 * scale))

    min_x = left + min_w
    max_x = right - min_w
    if max_x < min_x:
        mid_x = (left + right) // 2
        min_x = max_x = mid_x

    min_y = bottom + min_h
    max_y = top - min_h
    if max_y < min_y:
        mid_y = (bottom + top) // 2
        min_y = max_y = mid_y

    return min_x, max_x, min_y, max_y


def hit_zone(g, x, y, *, for_drag=False):
    """Return 'CENTER', 'VERT', 'HORIZ', or None for pointer (x, y) in window coords."""
    if not g:
        return None
    tl, tr, bl, br = g
    cx, cy = center(g)
    scale = _ui_scale()
    c_tol = round((CENTER_DRAG_HIT if for_drag else CENTER_HIT) * scale)
    l_tol = round(LINE_HIT * scale)
    in_v_span = (min(bl.y, br.y) + 8) < y < (max(tl.y + tl.height, tr.y + tr.height) - 8)
    in_h_span = (min(tl.x, bl.x) + 8) < x < (max(tr.x + tr.width, br.x + br.width) - 8)
    if abs(x - cx) <= c_tol and abs(y - cy) <= c_tol:
        return 'CENTER'
    if abs(x - cx) <= l_tol and in_v_span:
        return 'VERT'
    if abs(y - cy) <= l_tol and in_h_span:
        return 'HORIZ'
    return None


def hit(g, x, y, *, for_drag=False):
    return hit_zone(g, x, y, for_drag=for_drag) is not None


def cursor_for_zone(zone):
    return {
        'CENTER': 'SCROLL_XY',
        'VERT': 'MOVE_X',
        'HORIZ': 'MOVE_Y',
    }.get(zone)


def owns(window, event):
    if not ENABLED:
        return False
    if window.as_pointer() in DRAGS:
        return True
    if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'LEFTMOUSE'}:
        is_drag = event.value in {'CLICK_DRAG', 'ANY'}
        return hit(grid(window.screen), event.mouse_x, event.mouse_y, for_drag=is_drag)
    return False


def move(window, x, y, *, axis='CENTER'):
    """Move vertical delimiter (X), horizontal delimiter (Y), or both ('CENTER')."""
    g = grid(window.screen)
    if not g:
        return False
    min_x, max_x, min_y, max_y = bounds(g)
    tl, tr, bl, br = g
    cx, cy = center(g)

    target_x = cx if axis == 'HORIZ' else max(min_x, min(max_x, round(x)))
    target_y = cy if axis == 'VERT' else max(min_y, min(max_y, round(y)))

    with bpy.context.temp_override(window=window, area=None, region=None):
        if axis in {'CENTER', 'VERT'}:
            top_edge = tl.x + tl.width
            bot_edge = bl.x + bl.width
            if abs(top_edge - bot_edge) > 1:
                if target_x != top_edge:
                    bpy.ops.screen.area_move(x=top_edge, y=tl.y + tl.height // 2, delta=target_x - top_edge)
                g2 = grid(window.screen)
                if g2:
                    _, _, bl2, _ = g2
                    be2 = bl2.x + bl2.width
                    if target_x != be2:
                        bpy.ops.screen.area_move(x=be2, y=bl2.y + bl2.height // 2, delta=target_x - be2)
            elif target_x != top_edge:
                bpy.ops.screen.area_move(x=top_edge, y=tl.y + tl.height // 2, delta=target_x - top_edge)

        g = grid(window.screen)
        if not g:
            return False
        tl, tr, bl, br = g

        if axis in {'CENTER', 'HORIZ'}:
            left_edge = bl.y + bl.height
            right_edge = br.y + br.height
            if abs(left_edge - right_edge) > 1:
                if target_y != left_edge:
                    bpy.ops.screen.area_move(x=bl.x + bl.width // 2, y=left_edge, delta=target_y - left_edge)
                g2 = grid(window.screen)
                if g2:
                    _, _, _, br2 = g2
                    re2 = br2.y + br2.height
                    if target_y != re2:
                        bpy.ops.screen.area_move(x=br2.x + br2.width // 2, y=re2, delta=target_y - re2)
            elif target_y != left_edge:
                bpy.ops.screen.area_move(x=bl.x + bl.width // 2, y=left_edge, delta=target_y - left_edge)

    for area in window.screen.areas:
        area.tag_redraw()
    return True


def _run_drag_modal(op, e):
    screen_ptr, orig_xy, offset_xy, axis = op.drag
    if op.window.screen.as_pointer() != screen_ptr or not grid(op.window.screen):
        op.drag = None
        DRAGS.discard(op.token)
        op.set_cursor(None)
        return {'PASS_THROUGH'}
    if e.type in {'ESC', 'RIGHTMOUSE'} and e.value == 'PRESS':
        move(op.window, orig_xy[0], orig_xy[1], axis='CENTER')
        op.drag = None
        DRAGS.discard(op.token)
        op.set_cursor(None)
        return {'RUNNING_MODAL'}
    if e.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
        move(op.window, e.mouse_x - offset_xy[0], e.mouse_y - offset_xy[1], axis=axis)
        return {'RUNNING_MODAL'}
    if e.type == 'LEFTMOUSE' and e.value == 'RELEASE':
        move(op.window, e.mouse_x - offset_xy[0], e.mouse_y - offset_xy[1], axis=axis)
        op.drag = None
        DRAGS.discard(op.token)
        op.set_cursor(None)
        return {'RUNNING_MODAL'}
    return {'RUNNING_MODAL'}


class _DividerCursorMixin:
    def set_cursor(self, shape):
        if shape == self.active_cursor:
            return
        if self.active_cursor is not None:
            self.window.cursor_modal_restore()
        if shape is not None:
            self.window.cursor_modal_set(shape)
        self.active_cursor = shape


class OPENXSI_OT_divider_grab(_DividerCursorMixin, bpy.types.Operator):
    """High-priority keymap guard that overrides Blender's corner split/join action zone."""
    bl_idname = 'openxsi.divider_grab'
    bl_label = 'Resize Four Viewports'
    bl_options = {'INTERNAL'}

    def invoke(self, c, e):
        if not ENABLED or not c.window or c.window.as_pointer() in DRAGS:
            return {'PASS_THROUGH'}
        g = grid(c.window.screen)
        is_drag = e.value == 'CLICK_DRAG'
        zone = hit_zone(g, e.mouse_x, e.mouse_y, for_drag=is_drag)
        if zone is None:
            return {'PASS_THROUGH'}
        self.window = c.window
        self.token = c.window.as_pointer()
        self.active_cursor = None
        xy = center(g)
        self.set_cursor(cursor_for_zone(zone))
        DRAGS.add(self.token)
        self.drag = (
            self.window.screen.as_pointer(),
            xy,
            (e.mouse_x - xy[0], e.mouse_y - xy[1]),
            zone,
        )
        c.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, c, e):
        if not ENABLED or not self.drag:
            self.set_cursor(None)
            DRAGS.discard(getattr(self, 'token', None))
            return {'CANCELLED'}
        result = _run_drag_modal(self, e)
        if self.drag is None:
            return {'FINISHED'} if result == {'RUNNING_MODAL'} else result
        return result


class OPENXSI_OT_center_divider(_DividerCursorMixin, bpy.types.Operator):
    bl_idname = 'openxsi.center_divider'
    bl_label = 'Resize four OpenXSI views'
    bl_options = {'INTERNAL'}

    def invoke(self, c, e):
        self.window = c.window
        self.token = c.window.as_pointer()
        self.drag = None
        self.active_cursor = None
        if self.token in WATCHERS:
            return {'CANCELLED'}
        WATCHERS.add(self.token)
        c.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, c, e):
        if not ENABLED:
            self.set_cursor(None)
            WATCHERS.discard(self.token)
            DRAGS.discard(self.token)
            return {'CANCELLED'}
        if self.drag:
            return _run_drag_modal(self, e)
        if self.token in DRAGS:
            return {'PASS_THROUGH'}

        g = grid(self.window.screen)
        is_drag = e.value == 'CLICK_DRAG'
        zone = hit_zone(g, e.mouse_x, e.mouse_y, for_drag=is_drag)
        if e.type == 'MOUSEMOVE':
            self.set_cursor(cursor_for_zone(zone))
            if zone is not None:
                return {'RUNNING_MODAL'}
        if zone is not None and e.type == 'LEFTMOUSE' and e.value in {'PRESS', 'CLICK_DRAG', 'DOUBLE_CLICK'}:
            if e.value == 'DOUBLE_CLICK':
                return {'RUNNING_MODAL'}
            xy = center(g)
            self.set_cursor(cursor_for_zone(zone))
            DRAGS.add(self.token)
            self.drag = (
                self.window.screen.as_pointer(),
                xy,
                (e.mouse_x - xy[0], e.mouse_y - xy[1]),
                zone,
            )
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def ensure():
    if not ENABLED:
        return None
    WATCHERS.intersection_update(w.as_pointer() for w in bpy.context.window_manager.windows)
    DRAGS.intersection_update(WATCHERS | {w.as_pointer() for w in bpy.context.window_manager.windows})
    for w in bpy.context.window_manager.windows:
        if grid(w.screen) and w.as_pointer() not in WATCHERS:
            with bpy.context.temp_override(window=w):
                bpy.ops.openxsi.center_divider('INVOKE_DEFAULT')
    return 0.5


def register():
    global ENABLED
    ENABLED = True
    bpy.utils.register_class(OPENXSI_OT_divider_grab)
    bpy.utils.register_class(OPENXSI_OT_center_divider)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        for km_name in ('Screen Editing', 'Screen'):
            km = kc.keymaps.new(name=km_name, space_type='EMPTY')
            for value in ('PRESS', 'CLICK_DRAG'):
                kmi = km.keymap_items.new('openxsi.divider_grab', 'LEFTMOUSE', value, head=True)
                KEYMAPS.append((km, kmi))
    if not bpy.app.background:
        bpy.app.timers.register(ensure, first_interval=1)


def unregister():
    global ENABLED
    ENABLED = False
    if bpy.app.timers.is_registered(ensure):
        bpy.app.timers.unregister(ensure)
    for km, kmi in KEYMAPS:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    KEYMAPS.clear()
    bpy.utils.unregister_class(OPENXSI_OT_center_divider)
    bpy.utils.unregister_class(OPENXSI_OT_divider_grab)
