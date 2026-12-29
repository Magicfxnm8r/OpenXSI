"""Create Nulls immediately and inspect their viewport glyph on double-click."""
from time import monotonic

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from mathutils.geometry import intersect_point_line

import null_parameters
import primitive_canvas
import workspace_switch

listeners = set()


def pick_null(context, mouse):
    region = context.region
    view = context.region_data
    depsgraph = context.evaluated_depsgraph_get()
    best_distance = (6 * context.preferences.system.ui_scale) ** 2
    picked = None
    for obj in context.visible_objects:
        if not null_parameters.editable(obj) or obj.hide_select:
            continue
        source = obj.evaluated_get(depsgraph)
        params = source.get('openxsi_primitive')
        if not params:
            continue
        for shadow in (False, True):
            paths, _ = null_parameters.geometry(source, params, shadow)
            for path in paths:
                projected = [location_3d_to_region_2d(region, view, point) for point in path]
                for start, end in zip(projected, projected[1:]):
                    if start is None or end is None:
                        continue
                    if start == end:
                        nearest = start
                    else:
                        _, fraction = intersect_point_line(mouse, start, end)
                        nearest = start.lerp(end, min(1, max(0, fraction)))
                    distance = (mouse - nearest).length_squared
                    if distance < best_distance:
                        best_distance, picked = distance, obj
    return picked


class OPENXSI_OT_create_null(bpy.types.Operator):
    bl_idname = 'openxsi.create_null'
    bl_label = 'Null'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        null_parameters.create(context)
        return {'FINISHED'}


class OPENXSI_OT_inspect_null_click(bpy.types.Operator):
    bl_idname = 'openxsi.inspect_null_click'
    bl_label = 'Open Null Properties'
    bl_options = {'INTERNAL'}

    def execute(self, context):
        self.window_id = context.window.as_pointer()
        self.last_click = None
        listeners.add(self.window_id)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def cancel(self, _context):
        listeners.discard(self.window_id)

    def modal(self, context, event):
        if not workspace_switch.is_xsi(context):
            self.cancel(context)
            return {'FINISHED', 'PASS_THROUGH'}
        if (context.mode != 'OBJECT' or event.type != 'LEFTMOUSE'
                or event.value not in {'PRESS', 'DOUBLE_CLICK'} or event.alt
                or event.ctrl or event.shift or event.oskey):
            return {'PASS_THROUGH'}
        for area in context.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for region in area.regions:
                if (region.type == 'WINDOW'
                        and region.x <= event.mouse_x < region.x + region.width
                        and region.y <= event.mouse_y < region.y + region.height):
                    with context.temp_override(area=area, region=region):
                        import xsi_explorer
                        explorer = xsi_explorer.state(area)
                        if explorer and event.mouse_x - region.x < xsi_explorer.tree_width(region, explorer):
                            self.last_click = None
                            return {'PASS_THROUGH'}
                        return self.inspect_click(context, event, region)
        self.last_click = None
        return {'PASS_THROUGH'}

    def inspect_click(self, context, event, region):
        overlay = context.space_data.overlay
        if not context.region_data or not (overlay.show_overlays and overlay.show_extras):
            self.last_click = None
            return {'PASS_THROUGH'}
        mouse = Vector((event.mouse_x - region.x, event.mouse_y - region.y))
        obj = pick_null(context, mouse)
        if obj is None:
            self.last_click = None
            return {'PASS_THROUGH'}
        now = monotonic()
        target = (region.as_pointer(), obj.as_pointer())
        previous = self.last_click
        self.last_click = (target, mouse, now)
        interval = context.preferences.inputs.mouse_double_click_time / 1000
        if event.value != 'DOUBLE_CLICK' and not (
            previous and previous[0] == target and now - previous[2] <= interval
            and (mouse - previous[1]).length <= 6 * context.preferences.system.ui_scale
        ):
            return {'PASS_THROUGH'}
        self.last_click = None
        primitive_canvas.open_editor(context, obj)
        return {'RUNNING_MODAL'}


def start_listeners():
    context = bpy.context
    windows = list(context.window_manager.windows)
    listeners.intersection_update(window.as_pointer() for window in windows)
    for window in windows:
        if window.as_pointer() not in listeners:
            with context.temp_override(window=window):
                if workspace_switch.is_xsi(context):
                    bpy.ops.openxsi.inspect_null_click()
    return 1.5


def restart_listeners(_file):
    listeners.clear()


def register(menu_system):
    bpy.utils.register_class(OPENXSI_OT_create_null)
    bpy.utils.register_class(OPENXSI_OT_inspect_null_click)
    menu_system.COMMANDS[menu_system.PRIMITIVE + '/Null'] = (OPENXSI_OT_create_null.bl_idname, {})
    if not bpy.app.background:
        bpy.app.handlers.load_post.append(bpy.app.handlers.persistent(restart_listeners))
        bpy.app.timers.register(start_listeners, persistent=True)

