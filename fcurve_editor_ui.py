"""Softimage 2015 Animation Editor (FCurve Editor) UI, Explorer Tree & Keyframe Editing."""
from math import ceil, floor, log10, pi
import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader

locked_objects = {}
marquee_boxes = {}
explorer_collapsed = {}
node_expanded = {}
hle_sessions = {}

HLE_MODE_MAP = {'ABS': 'OFFSET', 'REL': 'RELATIVE', 'SCL': 'SCALE'}

def get_hle(area):
    if not area:
        return None
    return hle_sessions.get(area.as_pointer())

def hle_curve_factor(hle, idx):
    if hle is not None and hle.mode == 'RELATIVE' and idx < len(hle.slaves):
        return curve_factor(hle.slaves[idx])
    return 1.0

def close_hle(ptr):
    hle = hle_sessions.pop(ptr, None)
    if hle is not None:
        try:
            hle.apply()
        except Exception:
            pass
        try:
            hle.close()
        except Exception:
            pass

def toggle_hle(context, area):
    from animation_viewport import object_curves, plot_selection, plot_views
    if not area:
        return False
    ptr = area.as_pointer()
    if ptr in hle_sessions:
        close_hle(ptr)
        plot_views.pop(ptr, None)
        area.tag_redraw()
        return False
    obj = get_target_object(context, area)
    if obj is None:
        return False
    sel_ch = plot_selection.get(ptr)
    candidates = filtered_curves(area, obj, list(object_curves(obj)), sel_ch, apply_isolate=True)
    if sel_ch:
        matched = [c for c in candidates if (obj.as_pointer(), c.data_path, c.array_index) == sel_ch]
        if matched:
            candidates = matched
    slaves = [c for c in candidates if not c.lock]
    if not slaves:
        return False
    from fcurve_tools import HighLevelEdit
    mode = HLE_MODE_MAP.get(context.scene.openxsi_anim_offset_mode, 'OFFSET')
    hle_sessions[ptr] = HighLevelEdit(slaves, mode)
    plot_views.pop(ptr, None)
    sync_key_fields(context)
    area.tag_redraw()
    return True

def toggle_hle_detached(context, area):
    hle = get_hle(area)
    if hle is None:
        return False
    hle.detached = not hle.detached
    area.tag_redraw()
    return hle.detached

def _on_hle_mode_change(self, context):
    from animation_viewport import plot_views
    area = context.area
    if not area:
        return
    ptr = area.as_pointer()
    hle = hle_sessions.get(ptr)
    if hle is None:
        return
    new_mode = HLE_MODE_MAP.get(self.openxsi_anim_offset_mode, 'OFFSET')
    if hle.mode == new_mode:
        return
    slaves = list(hle.slaves)
    close_hle(ptr)
    from fcurve_tools import HighLevelEdit
    hle_sessions[ptr] = HighLevelEdit(slaves, new_mode)
    plot_views.pop(ptr, None)
    sync_key_fields(context)
    area.tag_redraw()

TOP_BAR_H = 26.0

def editor_mode(area):
    if not area:
        return 'FCURVES'
    if area.id_data.get('openxsi_floating_anim_editor'):
        return area.id_data.get('openxsi_anim_editor_mode', 'FCURVES')
    return 'DOPESHEET' if area.ui_type == 'DOPESHEET' else area.id_data.get('openxsi_anim_editor_mode', 'FCURVES')

def channel_filter_mode(area):
    if not area: return 'ROT'
    return area.id_data.get('openxsi_channel_filter', 'ROT')

def is_animated_only(area):
    if not area: return True
    return bool(area.id_data.get('openxsi_anim_only', True))

def is_isolate_mode(area):
    if not area: return False
    return bool(area.id_data.get('openxsi_isolate_curve', False))

def is_ripple_mode(area):
    if not area: return False
    return bool(area.id_data.get('openxsi_ripple_mode', False))

def is_snap_frames(area):
    return bool(area and area.id_data.get('openxsi_snap_frames', False))

def is_auto_frame(area):
    return bool(area and area.id_data.get('openxsi_auto_frame', False))

def is_show_buffer(area):
    return bool(area and area.id_data.get('openxsi_show_buffer', False))

def is_unsel_keys(area):
    return bool(area.id_data.get('openxsi_unsel_keys', True)) if area else True

def is_unsel_slopes(area):
    return bool(area and area.id_data.get('openxsi_unsel_slopes', False))

def is_key_coords(area):
    return bool(area and area.id_data.get('openxsi_key_coords', False))

def is_curve_labels(area):
    return bool(area and area.id_data.get('openxsi_curve_labels', False))

def is_classic_mode(area):
    return bool(area.id_data.get('openxsi_classic_mode', True)) if area else True

def is_tangent_priority(area):
    return bool(area and area.id_data.get('openxsi_tangent_priority', False))

def ds_paste_mode(area):
    return area.id_data.get('openxsi_ds_paste_mode', 'MERGE') if area else 'MERGE'

def is_ds_align_tree(area):
    return bool(area.id_data.get('openxsi_ds_align_tree', True)) if area else True

def is_ds_show_summary(area):
    return bool(area.id_data.get('openxsi_ds_show_summary', True)) if area else True

def is_ds_show_scene_summary(area):
    return bool(area and area.id_data.get('openxsi_ds_show_scene_summary', False))

hidden_ds_tracks = {}
ds_regions = {}
KEY_CLIPBOARD = []

def _has_real_animation(curve):
    kps = curve.keyframe_points
    if len(kps) < 2:
        return False
    v0 = kps[0].co.y
    return any(abs(kp.co.y - v0) > 1e-5 for kp in kps)

def channel_axis_filter(area):
    return area.id_data.get('openxsi_axis_filter', 'ALL') if area else 'ALL'

def matches_channel_filter(curve, mode, anim_only=True, axis='ALL'):
    if mode == 'NONE': return False
    p = curve.data_path
    if mode == 'ROT' and 'rotation' not in p: return False
    if mode == 'POS' and 'location' not in p: return False
    if mode == 'SCL' and 'scale' not in p: return False
    if axis in {'0', '1', '2'} and str(curve.array_index) != axis: return False
    if mode == 'XFORM' and not any(k in p for k in ('location', 'rotation', 'scale')): return False
    if anim_only and mode != 'ROT':
        return _has_real_animation(curve)
    return True

def filtered_curves(area, obj, curves, selected_channel=None, apply_isolate=False):
    f_mode = channel_filter_mode(area)
    a_only = is_animated_only(area)
    ax_f = channel_axis_filter(area)
    res = [c for c in curves if matches_channel_filter(c, f_mode, a_only, ax_f)]
    if editor_mode(area) == 'DOPESHEET' and area is not None:
        hid = hidden_ds_tracks.get(area.as_pointer())
        if hid:
            res = [c for c in res if (c.data_path, c.array_index) not in hid]
    if apply_isolate and is_isolate_mode(area) and selected_channel and obj is not None:
        isolated = [c for c in res if (obj.as_pointer(), c.data_path, c.array_index) == selected_channel]
        if isolated:
            res = isolated
    return res

def visible_explorer_rows(area, curves):
    ax_f = channel_axis_filter(area)
    rows = []
    seen = set()
    for c in curves:
        p = c.data_path
        if is_rot(c):
            ax_list = [int(ax_f)] if ax_f in {'0', '1', '2'} else [0, 1, 2]
            for ax in ax_list:
                key = (p, ax)
                if key not in seen:
                    seen.add(key)
                    rows.append(key)
        else:
            key = (p, c.array_index)
            if key not in seen:
                seen.add(key)
                rows.append(key)
    return rows

def is_rot_filter(area):
    return channel_filter_mode(area) == 'ROT'

def is_rot(curve):
    return curve.data_path.rsplit('.', 1)[-1] == 'rotation_euler'

def curve_factor(curve):
    return 180.0 / pi if is_rot(curve) else 1.0

def get_target_object(context, area=None):
    ptr = area.as_pointer() if area else (context.area.as_pointer() if context.area else None)
    if ptr and ptr in locked_objects:
        obj = bpy.data.objects.get(locked_objects[ptr])
        if obj is not None:
            return obj
    return context.view_layer.objects.active

def explorer_width(area, scale):
    ptr = area.as_pointer() if area else 0
    return 14.0 * scale if explorer_collapsed.get(ptr, False) else 196.0 * scale

SINGLE_ROW_MIN_W = 1900.0

def is_single_row_fcurve(area, region=None, scale=1.0):
    if editor_mode(area) != 'FCURVES':
        return False
    w = region.width if region is not None else (area.width if area is not None else 0)
    return w >= SINGLE_ROW_MIN_W * max(0.5, scale)

def toolbar2_height(scale):
    return 26.0 * scale

def effective_row2_height(area, scale, region=None):
    if editor_mode(area) == 'DOPESHEET' or is_single_row_fcurve(area, region, scale):
        return 0.0
    return toolbar2_height(scale)

def content_height(region, scale, area=None):
    return region.height - TOP_BAR_H * scale - effective_row2_height(area, scale, region)

def dopesheet_layout(area, region, scale):
    ch = content_height(region, scale, area)
    ruler_h = 20.0 * scale
    ruler_y1 = ch - ruler_h
    sum_y2 = ruler_y1 - 4.0 * scale
    sum_y1 = sum_y2 - 26.0 * scale
    root_y2 = sum_y1 - 12.0 * scale
    root_y1 = root_y2 - 18.0 * scale
    return ch, ruler_y1, sum_y1, sum_y2, root_y1, root_y2

def dopesheet_frame_lines(vb, rect, scale):
    left, _, right, _ = rect
    span = max(1e-6, vb[1] - vb[0])
    px_per_frame = (right - left) / span
    if px_per_frame < 4.0 * scale:
        return []
    f_lo, f_hi = ceil(vb[0]), floor(vb[1])
    if f_hi - f_lo > 2000:
        return []
    out = []
    for f_int in range(f_lo, f_hi + 1):
        sx, _ = to_screen(float(f_int), 0.0, vb, rect)
        if left <= sx <= right:
            out.append((f_int, sx))
    return out

def dopesheet_key_span(frame_x, vb, rect, scale):
    kx1, _ = to_screen(frame_x, 0.0, vb, rect)
    kx2, _ = to_screen(frame_x + 1.0, 0.0, vb, rect)
    min_w = 2.0 * scale
    if kx2 - kx1 < min_w:
        kx2 = kx1 + min_w
    return kx1, kx2

def ds_region_rect(area, region, scale, curves, vb, ds_reg):
    rect = plot_rect(area, region, scale)
    rx1, _ = to_screen(ds_reg['f1'], 0.0, vb, rect)
    rx2, _ = to_screen(ds_reg['f2'], 0.0, vb, rect)
    _, _, _, _, root_y1, _ = dopesheet_layout(area, region, scale)
    ry2 = root_y1 - ds_reg['r1'] * 18.0 * scale
    ry1 = root_y1 - (ds_reg['r2'] + 1) * 18.0 * scale
    return rx1, ry1, rx2, ry2

def ds_region_handles(rx1, ry1, rx2, ry2):
    mx, my = 0.5 * (rx1 + rx2), 0.5 * (ry1 + ry2)
    return {'L': (rx1, my), 'R': (rx2, my), 'T': (mx, ry2), 'B': (mx, ry1), 'C': (mx, my)}

def hit_test_ds_region(area, region, scale, curves, vb, mx, my):
    if not area:
        return None
    ds_reg = ds_regions.get(area.as_pointer())
    if not ds_reg or not visible_explorer_rows(area, curves):
        return None
    rx1, ry1, rx2, ry2 = ds_region_rect(area, region, scale, curves, vb, ds_reg)
    tol = 6.5 * scale
    for name, (hx, hy) in ds_region_handles(rx1, ry1, rx2, ry2).items():
        if abs(mx - hx) <= tol and abs(my - hy) <= tol:
            return name
    if (rx1 - 2.0 * scale) <= mx <= (rx2 + 2.0 * scale) and (ry1 - 2.0 * scale) <= my <= (ry2 + 2.0 * scale):
        return 'INSIDE'
    return None

def ds_region_from_box(area, region, scale, curves, vb, x1, y1, x2, y2):
    rect = plot_rect(area, region, scale)
    rows = visible_explorer_rows(area, curves)
    if not rows:
        return None
    f_a, _ = to_view(min(x1, x2), 0.0, vb, rect)
    f_b, _ = to_view(max(x1, x2), 0.0, vb, rect)
    f1 = float(floor(f_a))
    f2 = float(max(f1 + 1.0, ceil(f_b)))
    _, _, _, _, root_y1, _ = dopesheet_layout(area, region, scale)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    hit_rows = []
    for idx in range(len(rows)):
        ry2 = root_y1 - idx * 18.0 * scale
        ry1 = ry2 - 18.0 * scale
        if ry2 >= lo_y and ry1 <= hi_y:
            hit_rows.append(idx)
    if not hit_rows:
        return None
    return {'f1': f1, 'f2': f2, 'r1': min(hit_rows), 'r2': max(hit_rows)}

def apply_ds_region_selection(area, curves, ds_reg, additive=False):
    if not additive:
        clear_selection(curves)
    if not ds_reg:
        return
    rows = visible_explorer_rows(area, curves)
    rmap = {key: idx for idx, key in enumerate(rows)}
    for curve in curves:
        r_idx = rmap.get((curve.data_path, curve.array_index))
        if r_idx is None or not (ds_reg['r1'] <= r_idx <= ds_reg['r2']):
            continue
        for kp in curve.keyframe_points:
            if kp.co.x < ds_reg['f2'] - 1e-4 and (kp.co.x + 1.0) > ds_reg['f1'] + 1e-4:
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True

def header_offset(area, region):
    hdr = next((r for r in area.regions if r.type == 'HEADER'), None)
    if hdr and hdr.height > 4 and hdr.y >= region.y and hdr.y < region.y + region.height:
        return float(hdr.height)
    return TOP_BAR_H

def plot_rect(area, region, scale):
    ew = explorer_width(area, scale)
    ch = content_height(region, scale, area)
    if editor_mode(area) == 'DOPESHEET':
        ch, ruler_y1, _, _, _, _ = dopesheet_layout(area, region, scale)
        return ew + 16.0 * scale, 8.0 * scale, region.width - 10.0 * scale, ruler_y1
    return ew + 46.0 * scale, 24.0 * scale, region.width - 10.0 * scale, ch - 10.0 * scale

def to_screen(frame, val, vb, rect):
    left, bottom, right, top = rect
    start, end, low, high = vb
    sx = left + (frame - start) / max(1e-6, end - start) * (right - left)
    sy = bottom + (val - low) / max(1e-6, high - low) * (top - bottom)
    return sx, sy

def to_view(sx, sy, vb, rect):
    left, bottom, right, top = rect
    start, end, low, high = vb
    frame = start + (sx - left) / max(1.0, right - left) * (end - start)
    val = low + (sy - bottom) / max(1.0, top - bottom) * (high - low)
    return frame, val

def _ticks(low, high, count, min_step=None):
    if high <= low or count < 1:
        return []
    raw = (high - low) / count
    unit = 10.0 ** floor(log10(max(1e-6, raw)))
    step = next(m * unit for m in (1, 2, 5, 10) if m * unit >= raw)
    if min_step is not None and step < min_step:
        step = float(min_step)
    return [i * step for i in range(ceil(low / step), floor(high / step) + 1)]

def hide_blender_chrome(area):
    sp = area.spaces.active if area else None
    if not sp:
        return
    for attr in ('show_region_ui', 'show_region_toolbar', 'show_region_hud', 'show_region_tool_header', 'show_region_asset_shelf', 'show_gizmo', 'show_cursor'):
        if hasattr(sp, attr) and getattr(sp, attr, False):
            setattr(sp, attr, False)
    if hasattr(sp, 'overlay') and hasattr(sp.overlay, 'show_overlays') and sp.overlay.show_overlays:
        sp.overlay.show_overlays = False

def draw_softimage_editor(context, area, region, scale, obj, curves, vb, selected_channel):
    ptr = area.as_pointer()
    mode = editor_mode(area)
    all_filtered = filtered_curves(area, obj, curves, selected_channel, apply_isolate=False)
    plot_curves = filtered_curves(area, obj, curves, selected_channel, apply_isolate=True)
    collapsed = explorer_collapsed.get(ptr, False)
    ew = explorer_width(area, scale)
    rect = plot_rect(area, region, scale)
    left, bottom, right, top = rect
    w, h = region.width, region.height
    hide_blender_chrome(area)
    if right <= left + 20 or top <= bottom + 20:
        return

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')

    def fill(x1, y1, x2, y2, col):
        shader.bind()
        shader.uniform_float('color', col)
        batch_for_shader(shader, 'TRI_FAN', {'pos': [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]}).draw(shader)

    def stroke(pts, col):
        shader.bind()
        shader.uniform_float('color', col)
        batch_for_shader(shader, 'LINE_STRIP', {'pos': pts}).draw(shader)

    def dotted_h(y_pos, x_a, x_b, col):
        step = 4.0 * scale
        pts, x = [], x_a
        while x < x_b:
            pts.extend([(x, y_pos), (min(x_b, x + 1.5 * scale), y_pos)])
            x += step
        if pts:
            shader.bind()
            shader.uniform_float('color', col)
            batch_for_shader(shader, 'LINES', {'pos': pts}).draw(shader)

    def dotted_v(x_pos, y_a, y_b, col):
        step = 4.0 * scale
        pts, y = [], y_a
        while y < y_b:
            pts.extend([(x_pos, y), (x_pos, min(y_b, y + 1.5 * scale))])
            y += step
        if pts:
            shader.bind()
            shader.uniform_float('color', col)
            batch_for_shader(shader, 'LINES', {'pos': pts}).draw(shader)

    def label(x, y, txt, col=(0.08, 0.09, 0.10, 1.0), size=11):
        blf.size(0, size * scale)
        blf.color(0, *col)
        blf.position(0, x, y, 0)
        blf.draw(0, txt)

    gpu.state.blend_set('NONE')
    fill(0, 0, w, h, (0.70, 0.71, 0.72, 1.0))
    gpu.state.blend_set('ALPHA')
    fill(left, bottom, right, top, (0.71, 0.72, 0.73, 1.0))

    th = effective_row2_height(area, scale, region)
    top_vis = h - (TOP_BAR_H * scale)
    content_h = top_vis - th
    split_x = ew - 8.0 * scale
    exp_rows = visible_explorer_rows(area, all_filtered)
    axis_colors = ((0.76, 0.12, 0.12, 1.0), (0.08, 0.48, 0.14, 1.0), (0.10, 0.24, 0.76, 1.0))
    row_y = content_h - 18.0 * scale
    exp = node_expanded.get(ptr, True) and bool(all_filtered)
    cur_f_exp = context.scene.frame_current_final
    curve_map_exp = {(c.data_path, c.array_index): c for c in all_filtered}
    if not collapsed:
        fill(0, 0, split_x, content_h, (0.73, 0.74, 0.75, 1.0))
        if obj is not None:
            bx, by, bs = 8.0 * scale, row_y + 2.0 * scale, 9.0 * scale
            stroke([(bx, by), (bx + bs, by), (bx + bs, by + bs), (bx, by + bs), (bx, by)], (0.25, 0.25, 0.25, 1.0))
            stroke([(bx + 2 * scale, by + bs * 0.5), (bx + bs - 2 * scale, by + bs * 0.5)], (0.1, 0.1, 0.1, 1.0))
            if not exp:
                stroke([(bx + bs * 0.5, by + 2 * scale), (bx + bs * 0.5, by + bs - 2 * scale)], (0.1, 0.1, 0.1, 1.0))
            fill(22.0 * scale, row_y - 3.0 * scale, split_x - 4.0 * scale, row_y + 13.0 * scale, (0.96, 0.96, 0.96, 1.0))
            label(25.0 * scale, row_y, obj.name.rsplit(':', 1)[-1][:20], (0.05, 0.05, 0.05, 1.0), 11)

            if exp:
                for idx, (p, ax) in enumerate(exp_rows):
                    cy = row_y - (20.0 + idx * 18.0) * scale
                    if cy < 12.0 * scale:
                        break
                    ch_key = (obj.as_pointer(), p, ax)
                    if selected_channel == ch_key:
                        fill(24.0 * scale, cy - 3.0 * scale, split_x - 4.0 * scale, cy + 12.0 * scale, (0.85, 0.88, 0.92, 1.0))
                    dotted_v(12.5 * scale, cy + 5.0 * scale, row_y + 1.0 * scale, (0.35, 0.35, 0.35, 1.0))
                    dotted_h(cy + 5.0 * scale, 13.0 * scale, 24.0 * scale, (0.35, 0.35, 0.35, 1.0))
                    ix, iy = 25.0 * scale, cy + 1.0 * scale
                    stroke([(ix, iy), (ix + 9 * scale, iy), (ix + 9 * scale, iy + 9 * scale), (ix, iy + 9 * scale), (ix, iy)], (0.3, 0.3, 0.3, 1.0))
                    stroke([(ix + 1.5 * scale, iy + 2 * scale), (ix + 4.5 * scale, iy + 7 * scale), (ix + 7.5 * scale, iy + 3 * scale)], (0.15, 0.45, 0.20, 1.0))
                    ax_ch = 'xyz'[ax] if ax < 3 else str(ax)
                    pname = p.rsplit('.', 1)[-1]
                    base_lbl = f'rot{ax_ch}' if pname == 'rotation_euler' else f'{pname[:8]}.{ax_ch}'
                    c_exp = curve_map_exp.get((p, ax))
                    lbl = base_lbl + (f' = {c_exp.evaluate(cur_f_exp) * curve_factor(c_exp):.3f}' if c_exp is not None else '')
                    col = axis_colors[ax % 3] if ax < 3 else (0.1, 0.1, 0.1, 1.0)
                    label(38.0 * scale, cy, lbl, col, 11)

    fill(split_x, 0, ew, content_h, (0.66, 0.67, 0.68, 1.0))
    stroke([(split_x, 0), (split_x, content_h)], (0.45, 0.46, 0.47, 1.0))
    stroke([(ew, 0), (ew, content_h)], (0.85, 0.86, 0.87, 1.0))
    mid_y = content_h * 0.5
    fill(split_x + 1, mid_y - 14 * scale, ew - 1, mid_y + 14 * scale, (0.76, 0.77, 0.78, 1.0))
    label(split_x + 1.5 * scale, mid_y - 4 * scale, '►' if collapsed else '◄', (0.15, 0.15, 0.15, 1.0), 8)

    grid_col = (0.54, 0.55, 0.56, 1.0)
    if mode in {'EXPRESSION', 'SCRIPTED_OP'}:
        hdr_title = 'Expression Editor' if mode == 'EXPRESSION' else 'Scripted Operator Editor'
        px1, py1, px2, py2 = ew + 6.0 * scale, 10.0 * scale, w - 10.0 * scale, content_h - 4.0 * scale
        fill(px1, py1, px2, py2, (0.76, 0.77, 0.78, 1.0))
        stroke([(px1, py1), (px2, py1), (px2, py2), (px1, py2), (px1, py1)], (0.35, 0.36, 0.37, 1.0))
        fill(px1, py2 - 22.0 * scale, px2, py2, (0.62, 0.64, 0.66, 1.0))
        stroke([(px1, py2 - 22.0 * scale), (px2, py2 - 22.0 * scale)], (0.38, 0.39, 0.40, 1.0))
        label(px1 + 8.0 * scale, py2 - 15.0 * scale, hdr_title, (0.06, 0.07, 0.08, 1.0), 11)
        body_y = py2 - 42.0 * scale
        target_lbl = 'No object selected'
        if obj is not None:
            oname = obj.name.rsplit(':', 1)[-1]
            if selected_channel and selected_channel[0] == obj.as_pointer():
                pname = selected_channel[1].rsplit('.', 1)[-1]
                ax_ch = 'xyz'[selected_channel[2]] if selected_channel[2] < 3 else str(selected_channel[2])
                target_lbl = f'Parameter: {oname}.' + (f'rot{ax_ch}' if pname == 'rotation_euler' else f'{pname}.{ax_ch}')
            else:
                target_lbl = f'Object: {oname}'
        label(px1 + 10.0 * scale, body_y, target_lbl, (0.08, 0.09, 0.10, 1.0), 11)
        ed_x1, ed_y1, ed_x2, ed_y2 = px1 + 10.0 * scale, py1 + 12.0 * scale, px2 - 10.0 * scale, body_y - 12.0 * scale
        if ed_y2 > ed_y1 + 20.0 * scale:
            fill(ed_x1, ed_y1, ed_x2, ed_y2, (0.95, 0.95, 0.94, 1.0))
            stroke([(ed_x1, ed_y1), (ed_x2, ed_y1), (ed_x2, ed_y2), (ed_x1, ed_y2), (ed_x1, ed_y1)], (0.40, 0.41, 0.42, 1.0))
            lines_txt = []
            if mode == 'EXPRESSION' and obj is not None and obj.animation_data and obj.animation_data.drivers:
                for drv_fc in obj.animation_data.drivers:
                    expr = drv_fc.driver.expression if drv_fc.driver else ''
                    ax_ch = 'xyz'[drv_fc.array_index] if drv_fc.array_index < 3 else str(drv_fc.array_index)
                    lines_txt.append(f'{drv_fc.data_path}.{ax_ch} = {expr}')
            if not lines_txt:
                lines_txt = [
                    'No expression assigned to the selected parameter.'
                    if mode == 'EXPRESSION'
                    else 'No scripted operator assigned to the selected parameter.'
                ]
            for li, ltxt in enumerate(lines_txt):
                ly = ed_y2 - (18.0 + li * 16.0) * scale
                if ly < ed_y1 + 6.0 * scale:
                    break
                label(ed_x1 + 8.0 * scale, ly, ltxt, (0.12, 0.12, 0.14, 1.0), 10)
        if th > 0.0:
            __import__('fcurve_row2').draw_row2(area, scale, w, content_h, top_vis)
        return

    if mode == 'DOPESHEET':
        # Softimage 2015 DopeSheet: single toolbar row, top ruler, DopeSheet Summary,
        # aligned cream/slate tracks, crisp vertical key ticks, live "= value" readouts.
        ch, ruler_y1, sum_y1, sum_y2, root_y1, root_y2 = dopesheet_layout(area, region, scale)
        split_x = ew - 4.0 * scale
        stat_x1 = ew + 2.0 * scale
        stat_x2 = left - 2.0 * scale
        bg_gray = (0.706, 0.702, 0.690, 1.0)
        tan_sum = (0.722, 0.698, 0.631, 1.0)
        cream_row = (0.831, 0.824, 0.773, 1.0)
        slate_obj = (0.624, 0.643, 0.675, 1.0)
        purple_key = (0.45, 0.14, 0.50, 1.0)
        green_on = (0.21, 0.52, 0.21, 1.0)
        gray_off = (0.48, 0.48, 0.48, 1.0)
        grid_dark = (0.26, 0.26, 0.25, 1.0)
        border_dark = (0.36, 0.36, 0.35, 1.0)

        gpu.state.blend_set('NONE')
        fill(0, 0, w, ch, bg_gray)
        gpu.state.blend_set('ALPHA')

        # Top timeline ruler strip (right of splitter)
        fill(ew, ruler_y1, right, ch, (0.690, 0.686, 0.675, 1.0))
        stroke([(ew, ruler_y1), (right, ruler_y1)], border_dark)
        stroke([(split_x, 0), (split_x, ch)], (0.42, 0.42, 0.41, 1.0))
        stroke([(ew, 0), (ew, ch)], (0.88, 0.88, 0.87, 1.0))

        # Collapse grip on splitter
        mid_y = ch * 0.5
        if collapsed:
            fill(split_x, mid_y - 14 * scale, ew, mid_y + 14 * scale, (0.76, 0.77, 0.78, 1.0))
            label(split_x + 0.5 * scale, mid_y - 4 * scale, '►', (0.15, 0.15, 0.15, 1.0), 8)

        # Compute ruler ticks + single-frame divisions
        px_per_frame = (right - left) / max(1e-6, vb[1] - vb[0])
        frame_lines = dopesheet_frame_lines(vb, rect, scale)
        frame_grid_col = (0.56, 0.56, 0.54, 0.85)
        frame_grid_sum = (0.52, 0.50, 0.45, 0.80)
        frame_grid_slate = (0.44, 0.46, 0.49, 0.85)

        def draw_vlines(xs, y_a, y_b, col):
            if not xs:
                return
            pts = []
            for vx in xs:
                pts.extend([(vx, y_a), (vx, y_b)])
            shader.bind()
            shader.uniform_float('color', col)
            batch_for_shader(shader, 'LINES', {'pos': pts}).draw(shader)

        frame_xs = [sx for _, sx in frame_lines]
        if frame_xs:
            draw_vlines(frame_xs, ruler_y1, ruler_y1 + 5.0 * scale, (0.35, 0.35, 0.34, 0.90))

        f_ticks = _ticks(vb[0], vb[1], max(4, int((right - left) / (46.0 * scale))), min_step=1)
        tick_xs = []
        for f_tick in f_ticks:
            sx, _ = to_screen(f_tick, 0.0, vb, rect)
            if left <= sx <= right:
                tick_xs.append(sx)
                stroke([(sx, ruler_y1), (sx, ch - 4.0 * scale)], (0.15, 0.15, 0.15, 1.0))
                label(sx + 2.0 * scale, ruler_y1 + 5.0 * scale, f'{int(round(f_tick))}', (0.08, 0.08, 0.08, 1.0), 10)

        # DopeSheet Summary band (label + green square + tan track)
        any_active = any(not c.mute for c in plot_curves) if plot_curves else False
        all_frames = {}
        for c in plot_curves:
            for kp in c.keyframe_points:
                fk = round(kp.co.x, 3)
                all_frames[fk] = all_frames.get(fk, False) or kp.select_control_point
        key_outline = (0.06, 0.06, 0.06, 1.0)
        sel_key_col = (0.97, 0.97, 0.97, 1.0)

        def draw_ds_key(kx1, kx2, y_a, y_b, col):
            fill(kx1, y_a, kx2, y_b, col)
            stroke([(kx1, y_a), (kx2, y_a), (kx2, y_b), (kx1, y_b), (kx1, y_a)], key_outline)

        if is_ds_show_summary(area):
            if not collapsed:
                fill(0, sum_y1, split_x - 2.0 * scale, sum_y2, tan_sum)
                label(8.0 * scale, sum_y1 + 7.0 * scale, 'DopeSheet Summary', (0.05, 0.05, 0.05, 1.0), 11)
            fill(stat_x1, sum_y1 + 2.0 * scale, stat_x2, sum_y2 - 2.0 * scale, green_on if any_active else gray_off)
            stroke([(stat_x1, sum_y1 + 2.0 * scale), (stat_x2, sum_y1 + 2.0 * scale), (stat_x2, sum_y2 - 2.0 * scale), (stat_x1, sum_y2 - 2.0 * scale), (stat_x1, sum_y1 + 2.0 * scale)], (0.12, 0.12, 0.12, 1.0))
            fill(left, sum_y1, right, sum_y2, tan_sum)
            stroke([(left, sum_y1), (right, sum_y1), (right, sum_y2), (left, sum_y2), (left, sum_y1)], border_dark)
            draw_vlines(frame_xs, sum_y1, sum_y2, frame_grid_sum)
            draw_vlines(tick_xs, sum_y1, sum_y2, grid_dark)
            gpu.state.scissor_test_set(True)
            gpu.state.scissor_set(int(left), int(bottom), max(1, int(right - left)), max(1, int(top - bottom)))
            for fk, is_sel in all_frames.items():
                kx1, kx2 = dopesheet_key_span(fk, vb, rect, scale)
                if kx2 >= left and kx1 <= right:
                    scol = sel_key_col if is_sel else purple_key
                    draw_ds_key(kx1, kx2, sum_y1, sum_y2, scol)
            gpu.state.scissor_test_set(False)

        # Object root row + aligned channel rows
        curve_map = {(c.data_path, c.array_index): c for c in plot_curves}
        cur_f = context.scene.frame_current_final
        if obj is not None:
            if not collapsed:
                fill(0, root_y1, split_x - 2.0 * scale, root_y2, cream_row)
                bx, by, bs = 8.0 * scale, root_y1 + 4.0 * scale, 9.0 * scale
                stroke([(bx, by), (bx + bs, by), (bx + bs, by + bs), (bx, by + bs), (bx, by)], (0.25, 0.25, 0.25, 1.0))
                stroke([(bx + 2 * scale, by + bs * 0.5), (bx + bs - 2 * scale, by + bs * 0.5)], (0.1, 0.1, 0.1, 1.0))
                if not exp:
                    stroke([(bx + bs * 0.5, by + 2 * scale), (bx + bs * 0.5, by + bs - 2 * scale)], (0.1, 0.1, 0.1, 1.0))
                fill(22.0 * scale, root_y1 + 1.0 * scale, split_x - 6.0 * scale, root_y2 - 1.0 * scale, (0.97, 0.97, 0.96, 1.0))
                label(26.0 * scale, root_y1 + 4.0 * scale, obj.name.rsplit(':', 1)[-1][:18], (0.05, 0.05, 0.05, 1.0), 11)
            fill(stat_x1, root_y1 + 1.0 * scale, stat_x2, root_y2 - 1.0 * scale, green_on if any_active else gray_off)
            stroke([(stat_x1, root_y1 + 1.0 * scale), (stat_x2, root_y1 + 1.0 * scale), (stat_x2, root_y2 - 1.0 * scale), (stat_x1, root_y2 - 1.0 * scale), (stat_x1, root_y1 + 1.0 * scale)], (0.12, 0.12, 0.12, 1.0))
            fill(left, root_y1, right, root_y2, slate_obj)
            stroke([(left, root_y1), (right, root_y1), (right, root_y2), (left, root_y2), (left, root_y1)], border_dark)
            draw_vlines(frame_xs, root_y1, root_y2, frame_grid_slate)
            draw_vlines(tick_xs, root_y1, root_y2, grid_dark)
            gpu.state.scissor_test_set(True)
            gpu.state.scissor_set(int(left), int(bottom), max(1, int(right - left)), max(1, int(top - bottom)))
            for fk, is_sel in all_frames.items():
                kx1, kx2 = dopesheet_key_span(fk, vb, rect, scale)
                if kx2 >= left and kx1 <= right:
                    draw_ds_key(kx1, kx2, root_y1, root_y2, sel_key_col if is_sel else purple_key)
            gpu.state.scissor_test_set(False)

            if exp:
                row_tints = (cream_row, (0.67, 0.68, 0.69, 1.0), (0.66, 0.69, 0.65, 1.0))
                for idx, (p, ax) in enumerate(exp_rows):
                    ry2 = root_y1 - idx * 18.0 * scale
                    ry1 = ry2 - 18.0 * scale
                    if ry1 < bottom:
                        break
                    c = curve_map.get((p, ax))
                    is_sel_row = (selected_channel == (obj.as_pointer(), p, ax))
                    ac = axis_colors[ax % 3] if ax < 3 else (0.15, 0.15, 0.15, 1.0)
                    row_bg = (0.88, 0.90, 0.93, 1.0) if is_sel_row else row_tints[ax % 3]
                    if not collapsed:
                        fill(0, ry1, split_x - 2.0 * scale, ry2, row_bg)
                        dotted_v(12.5 * scale, ry1 + 9.0 * scale, root_y1 + 2.0 * scale, (0.35, 0.35, 0.35, 1.0))
                        dotted_h(ry1 + 9.0 * scale, 13.0 * scale, 24.0 * scale, (0.35, 0.35, 0.35, 1.0))
                        ix, iy = 25.0 * scale, ry1 + 4.0 * scale
                        stroke([(ix, iy), (ix + 9 * scale, iy), (ix + 9 * scale, iy + 9 * scale), (ix, iy + 9 * scale), (ix, iy)], (0.3, 0.3, 0.3, 1.0))
                        stroke([(ix + 1.5 * scale, iy + 2 * scale), (ix + 4.5 * scale, iy + 7 * scale), (ix + 7.5 * scale, iy + 3 * scale)], (0.15, 0.45, 0.20, 1.0))
                        ax_ch = 'xyz'[ax] if ax < 3 else str(ax)
                        pname = p.rsplit('.', 1)[-1]
                        base_lbl = f'rot{ax_ch}' if pname == 'rotation_euler' else f'{pname[:8]}.{ax_ch}'
                        val_txt = ''
                        if c is not None:
                            ev = c.evaluate(cur_f) * curve_factor(c)
                            val_txt = f' = {ev:.3f}'
                        label(38.0 * scale, ry1 + 4.0 * scale, base_lbl + val_txt, ac, 11)
                    fill(stat_x1, ry1 + 1.0 * scale, stat_x2, ry2 - 1.0 * scale, (green_on if (c is not None and not c.mute) else gray_off))
                    stroke([(stat_x1, ry1 + 1.0 * scale), (stat_x2, ry1 + 1.0 * scale), (stat_x2, ry2 - 1.0 * scale), (stat_x1, ry2 - 1.0 * scale), (stat_x1, ry1 + 1.0 * scale)], (0.12, 0.12, 0.12, 1.0))
                    fill(left, ry1, right, ry2, row_bg)
                    stroke([(left, ry1), (right, ry1)], border_dark)
                    draw_vlines(frame_xs, ry1, ry2, frame_grid_col)
                    draw_vlines(tick_xs, ry1, ry2, grid_dark)
                    if c is not None and c.keyframe_points:
                        gpu.state.scissor_test_set(True)
                        gpu.state.scissor_set(int(left), int(bottom), max(1, int(right - left)), max(1, int(top - bottom)))
                        for kp in c.keyframe_points:
                            kx1, kx2 = dopesheet_key_span(kp.co.x, vb, rect, scale)
                            if kx2 < left or kx1 > right:
                                continue
                            sel = kp.select_control_point
                            if sel:
                                draw_ds_key(kx1, kx2, ry1, ry2, sel_key_col)
                            else:
                                kcol = gray_off if c.mute else (ac[0], ac[1], ac[2], 1.0)
                                draw_ds_key(kx1, kx2, ry1, ry2, kcol)
                        gpu.state.scissor_test_set(False)

        # Persistent Softimage DopeSheet Region box + 5 square handles (L, R, T, B, C)
        ds_reg = ds_regions.get(ptr)
        if ds_reg and exp_rows and obj is not None:
            rx1, ry1, rx2, ry2 = ds_region_rect(area, region, scale, plot_curves, vb, ds_reg)
            rx1_c, rx2_c = max(left, rx1), min(right, rx2)
            if rx2_c > rx1_c and ry2 > ry1:
                def dash_seg(x_a, y_a, x_b, y_b):
                    dx, dy = x_b - x_a, y_b - y_a
                    dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
                    n = max(2, int(dist / (4.0 * scale)))
                    for si in range(n):
                        t0, t1 = si / n, min(1.0, (si + 1) / n)
                        col = (0.12, 0.12, 0.12, 0.95) if (si % 2 == 0) else (0.98, 0.98, 0.98, 0.95)
                        stroke([(x_a + dx * t0, y_a + dy * t0), (x_a + dx * t1, y_a + dy * t1)], col)
                dash_seg(rx1, ry1, rx2, ry1)
                dash_seg(rx2, ry1, rx2, ry2)
                dash_seg(rx2, ry2, rx1, ry2)
                dash_seg(rx1, ry2, rx1, ry1)
                hs = 2.8 * scale
                for hx, hy in ds_region_handles(rx1, ry1, rx2, ry2).values():
                    if left - hs <= hx <= right + hs:
                        fill(hx - hs, hy - hs, hx + hs, hy + hs, (0.98, 0.98, 0.98, 1.0))
                        stroke([(hx - hs, hy - hs), (hx + hs, hy - hs), (hx + hs, hy + hs), (hx - hs, hy + hs), (hx - hs, hy - hs)], (0.06, 0.06, 0.06, 1.0))

        # Red vertical playhead line + top red frame badge (spanning ruler to bottom)
        px, _ = to_screen(cur_f, 0.0, vb, rect)
        if left - 4.0 * scale <= px <= right + 4.0 * scale:
            f_txt = f'{int(round(cur_f))}'
            bw = max(14.0, len(f_txt) * 6.5 + 5.0) * scale
            fill(px - 0.8 * scale, 0.0, px + 0.8 * scale, ch, (0.92, 0.08, 0.08, 1.0))
            fill(px - 1.0 * scale, ruler_y1 + 1.0 * scale, px + bw, ch - 2.0 * scale, (0.92, 0.08, 0.08, 1.0))
            label(px + 2.0 * scale, ruler_y1 + 5.0 * scale, f_txt, (1.0, 1.0, 1.0, 1.0), 9)

        box = marquee_boxes.get(ptr)
        if box:
            x1, y1, x2, y2 = box
            stroke([(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)], (1.0, 1.0, 1.0, 0.95))
        return

    for f_tick in _ticks(vb[0], vb[1], max(3, int((right - left) / (58.0 * scale)))):
        sx, _ = to_screen(f_tick, 0.0, vb, rect)
        if left <= sx <= right:
            dotted_v(sx, bottom, top, grid_col)
            stroke([(sx, bottom - 5.0 * scale), (sx, bottom)], (0.15, 0.15, 0.15, 1.0))
            label(sx - 6.0 * scale, bottom - 16.0 * scale, f'{f_tick:g}', (0.10, 0.10, 0.10, 1.0), 10)

    for v_tick in _ticks(vb[2], vb[3], max(3, int((top - bottom) / (42.0 * scale)))):
        _, sy = to_screen(0.0, v_tick, vb, rect)
        if bottom <= sy <= top:
            dotted_h(sy, left, right, grid_col)
            stroke([(left - 6.0 * scale, sy), (left, sy)], (0.15, 0.15, 0.15, 1.0))
            label(left - 36.0 * scale, sy - 3.5 * scale, f'{v_tick:g}', (0.10, 0.10, 0.10, 1.0), 10)

    x0, y0 = to_screen(0.0, 0.0, vb, rect)
    if left <= x0 <= right:
        stroke([(x0, bottom), (x0, top)], (0.08, 0.08, 0.08, 1.0))
    if bottom <= y0 <= top:
        stroke([(left, y0), (right, y0)], (0.08, 0.08, 0.08, 1.0))
    stroke([(left, bottom), (right, bottom), (right, top), (left, top), (left, bottom)], (0.35, 0.36, 0.37, 1.0))

    samples = max(80, min(500, int((right - left) / 2)))
    sample_frames = [vb[0] + (vb[1] - vb[0]) * i / samples for i in range(samples + 1)]
    r_key = 3.0 * scale
    r_hdl = 2.8 * scale

    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(int(left), int(bottom), max(1, int(right - left)), max(1, int(top - bottom)))
    hle = get_hle(area)
    if hle is not None:
        # Softimage HLE mode: pale-blue unselectable slaves + white sculpting curve(s) with green keys
        slave_col = (0.58, 0.72, 0.88, 0.90)
        for s_curve in hle.slaves:
            fac = curve_factor(s_curve)
            kps = s_curve.keyframe_points
            first_x = kps[0].co.x if kps else vb[0]
            last_x = kps[-1].co.x if kps else vb[1]
            seg_pts = []
            for f in sample_frames:
                if first_x <= f <= last_x:
                    sx, sy = to_screen(f, s_curve.evaluate(f) * fac, vb, rect)
                    if bottom <= sy <= top:
                        seg_pts.append((sx, sy))
                    elif len(seg_pts) > 1:
                        stroke(seg_pts, slave_col)
                        seg_pts = []
                    else:
                        seg_pts = []
            if len(seg_pts) > 1:
                stroke(seg_pts, slave_col)
        for h_idx, h_curve in enumerate(hle.curves):
            fac = hle_curve_factor(hle, h_idx)
            kps = h_curve.keyframe_points
            first_x = kps[0].co.x if kps else vb[0]
            last_x = kps[-1].co.x if kps else vb[1]
            seg_pts = []
            for f in sample_frames:
                if first_x <= f <= last_x:
                    sx, sy = to_screen(f, h_curve.evaluate(f) * fac, vb, rect)
                    if bottom <= sy <= top:
                        seg_pts.append((sx, sy))
                    elif len(seg_pts) > 1:
                        stroke(seg_pts, (1.0, 1.0, 1.0, 1.0))
                        seg_pts = []
                    else:
                        seg_pts = []
            if len(seg_pts) > 1:
                stroke(seg_pts, (1.0, 1.0, 1.0, 1.0))
            n_kps = len(kps)
            for idx_kp, kp in enumerate(kps):
                kx, ky = to_screen(kp.co.x, kp.co.y * fac, vb, rect)
                if not (left - 6 <= kx <= right + 6 and bottom - 6 <= ky <= top + 6):
                    continue
                sel = kp.select_control_point
                if sel and kp.interpolation == 'BEZIER':
                    h_col = (0.06, 0.06, 0.06, 1.0)
                    for has_seg, h_vec in ((idx_kp > 0, kp.handle_left), (idx_kp < n_kps - 1, kp.handle_right)):
                        if not has_seg:
                            continue
                        hx, hy = to_screen(h_vec.x, h_vec.y * fac, vb, rect)
                        dx_h, dy_h = hx - kx, hy - ky
                        dist = max(1.0, (dx_h * dx_h + dy_h * dy_h) ** 0.5)
                        steps_h = max(2, int(dist / (4.0 * scale)))
                        pts_h = []
                        for s_i in range(steps_h):
                            t0, t1 = s_i / steps_h, min(1.0, (s_i + 0.55) / steps_h)
                            pts_h.extend([(kx + dx_h * t0, ky + dy_h * t0), (kx + dx_h * t1, ky + dy_h * t1)])
                        if pts_h:
                            shader.bind()
                            shader.uniform_float('color', h_col)
                            batch_for_shader(shader, 'LINES', {'pos': pts_h}).draw(shader)
                        fill(hx - r_hdl, hy - r_hdl, hx + r_hdl, hy + r_hdl, h_col)
                fill(kx - r_key - 1, ky - r_key - 1, kx + r_key + 1, ky + r_key + 1, (0.05, 0.05, 0.05, 1.0))
                fill(kx - r_key, ky - r_key, kx + r_key, ky + r_key, (0.88, 0.12, 0.12, 1.0) if sel else (0.14, 0.80, 0.18, 1.0))
        ordered_curves = []
    else:
        ordered_curves = sorted(plot_curves, key=lambda c: 1 if (obj is not None and selected_channel == (obj.as_pointer(), c.data_path, c.array_index)) else 0)
    for curve in ordered_curves:
        fac = curve_factor(curve)
        col = axis_colors[curve.array_index % 3]
        is_sel_ch = (obj is not None and selected_channel == (obj.as_pointer(), curve.data_path, curve.array_index))
        c_col = (1.0, 1.0, 1.0, 1.0) if is_sel_ch else col
        kps = curve.keyframe_points
        first_x = kps[0].co.x if kps else vb[0]
        last_x = kps[-1].co.x if kps else vb[1]

        seg_pts = []
        for f in sample_frames:
            if first_x <= f <= last_x:
                sx, sy = to_screen(f, curve.evaluate(f) * fac, vb, rect)
                if bottom <= sy <= top:
                    seg_pts.append((sx, sy))
                elif len(seg_pts) > 1:
                    stroke(seg_pts, c_col)
                    seg_pts = []
                else:
                    seg_pts = []
        if len(seg_pts) > 1:
            stroke(seg_pts, c_col)

        for ext_a, ext_b in ((vb[0], first_x), (last_x, vb[1])):
            if ext_b <= ext_a:
                continue
            ext_pts = []
            n_ext = max(12, min(160, int((ext_b - ext_a) / 2)))
            for i in range(n_ext + 1):
                f = ext_a + (ext_b - ext_a) * i / n_ext
                sx, sy = to_screen(f, curve.evaluate(f) * fac, vb, rect)
                if left <= sx <= right and bottom <= sy <= top:
                    ext_pts.append((sx, sy))
            if len(ext_pts) > 1:
                stroke(ext_pts, c_col)

        n_kps = len(kps)
        show_k_coords = is_key_coords(area)
        show_unsel_k = is_unsel_keys(area)
        show_unsel_s = is_unsel_slopes(area)
        is_any_sel_ch = (selected_channel is not None)
        for idx_kp, kp in enumerate(kps):
            kx, ky = to_screen(kp.co.x, kp.co.y * fac, vb, rect)
            if not (left - 6 <= kx <= right + 6 and bottom - 6 <= ky <= top + 6):
                continue
            sel = kp.select_control_point
            if not sel and not is_sel_ch and is_any_sel_ch and not show_unsel_k:
                continue
            if (sel or show_unsel_s) and kp.interpolation == 'BEZIER':
                h_col = (0.06, 0.06, 0.06, 1.0)
                for has_seg, h_vec in ((idx_kp > 0, kp.handle_left), (idx_kp < n_kps - 1, kp.handle_right)):
                    if not has_seg:
                        continue
                    hx, hy = to_screen(h_vec.x, h_vec.y * fac, vb, rect)
                    dx_h, dy_h = hx - kx, hy - ky
                    dist = max(1.0, (dx_h * dx_h + dy_h * dy_h) ** 0.5)
                    steps_h = max(2, int(dist / (4.0 * scale)))
                    pts_h = []
                    for s_i in range(steps_h):
                        t0, t1 = s_i / steps_h, min(1.0, (s_i + 0.55) / steps_h)
                        pts_h.extend([(kx + dx_h * t0, ky + dy_h * t0), (kx + dx_h * t1, ky + dy_h * t1)])
                    if pts_h:
                        shader.bind()
                        shader.uniform_float('color', h_col)
                        batch_for_shader(shader, 'LINES', {'pos': pts_h}).draw(shader)
                    fill(hx - r_hdl, hy - r_hdl, hx + r_hdl, hy + r_hdl, h_col)
            fill(kx - r_key - 1, ky - r_key - 1, kx + r_key + 1, ky + r_key + 1, (0.05, 0.05, 0.05, 1.0))
            fill(kx - r_key, ky - r_key, kx + r_key, ky + r_key, (0.88, 0.12, 0.12, 1.0) if sel else (0.06, 0.06, 0.06, 1.0))
            if sel and show_k_coords:
                label(kx + 6.0 * scale, ky + 6.0 * scale, f'({kp.co.x:.1f}, {kp.co.y * fac:.2f})', (0.06, 0.06, 0.06, 1.0), 9)
        if is_curve_labels(area) and kps:
            ax_ch = 'xyz'[curve.array_index] if curve.array_index < 3 else str(curve.array_index)
            pname = curve.data_path.rsplit('.', 1)[-1]
            c_lbl = f'rot{ax_ch}' if pname == 'rotation_euler' else f'{pname[:8]}.{ax_ch}'
            lx, ly = to_screen(last_x, kps[-1].co.y * fac, vb, rect)
            label(min(right - 44.0 * scale, lx + 4.0 * scale), ly + 3.0 * scale, c_lbl, c_col, 9)

    if hle is None and is_show_buffer(area) and obj is not None:
        buf_snap = __import__('fcurve_row2').BUFFER_SNAPSHOT.get(obj.as_pointer())
        if buf_snap:
            buf_col = (0.28, 0.28, 0.30, 0.72)
            for curve in ordered_curves:
                pts = buf_snap.get((curve.data_path, curve.array_index))
                if not pts or len(pts) < 2:
                    continue
                fac = curve_factor(curve)
                b_scr = [to_screen(p[0], p[1] * fac, vb, rect) for p in pts]
                for i_b in range(len(b_scr) - 1):
                    stroke([b_scr[i_b], b_scr[i_b + 1]], buf_col)

    gpu.state.scissor_test_set(False)
    cur_f = context.scene.frame_current_final
    px, _ = to_screen(cur_f, 0.0, vb, rect)
    if left - 4.0 * scale <= px <= right + 4.0 * scale:
        f_txt = f'{int(round(cur_f))}'
        bh = max(10.0, len(f_txt) * 3.8 + 4.0) * scale
        fill(px - 0.8 * scale, bottom - 18.0 * scale, px + 0.8 * scale, top + 4.0 * scale, (0.92, 0.08, 0.08, 1.0))
        fill(px - bh, bottom - 17.0 * scale, px + bh, bottom - 3.0 * scale, (0.92, 0.08, 0.08, 1.0))
        label(px - bh + 3.5 * scale, bottom - 14.0 * scale, f_txt, (1.0, 1.0, 1.0, 1.0), 9)

    if th > 0.0:
        __import__('fcurve_row2').draw_row2(area, scale, w, content_h, top_vis)

    box = marquee_boxes.get(ptr)
    if box:
        x1, y1, x2, y2 = box
        stroke([(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)], (1.0, 1.0, 1.0, 0.95))

def _dopesheet_row_y_map(area, region, scale, curves):
    _, _, _, _, root_y1, _ = dopesheet_layout(area, region, scale)
    rows = visible_explorer_rows(area, curves)
    return {(p, ax): root_y1 - (idx + 0.5) * 18.0 * scale for idx, (p, ax) in enumerate(rows)}

def hit_test_curve(area, region, scale, curves, vb, mx, my):
    rect = plot_rect(area, region, scale)
    if mx < rect[0] or mx > rect[2] or my < rect[1] or my > rect[3]:
        return None
    tol = 8.0 * scale
    frame, _ = to_view(mx, my, vb, rect)
    best, best_d = None, tol
    for curve in curves:
        fac = curve_factor(curve)
        # Check exact frame and tiny neighbor offsets for steep slopes
        for df_px in (-3.0 * scale, 0.0, 3.0 * scale):
            f_s, _ = to_view(mx + df_px, my, vb, rect)
            _, sy = to_screen(f_s, curve.evaluate(f_s) * fac, vb, rect)
            d = hypot((mx + df_px) - mx, sy - my)
            if d <= best_d:
                best_d = d
                best = curve
    return best

def _curve_fac(curve, fac_map=None):
    if fac_map is not None and curve.as_pointer() in fac_map:
        return fac_map[curve.as_pointer()]
    return curve_factor(curve)

def hit_test(area, region, scale, curves, vb, mx, my, allow_handles=True, fac_map=None):
    rect = plot_rect(area, region, scale)
    if editor_mode(area) == 'DOPESHEET':
        ymap = _dopesheet_row_y_map(area, region, scale, curves)
        for curve in curves:
            ry = ymap.get((curve.data_path, curve.array_index))
            if ry is None:
                continue
            if abs(my - ry) > 8.5 * scale:
                continue
            for kp in curve.keyframe_points:
                kx1, kx2 = dopesheet_key_span(kp.co.x, vb, rect, scale)
                if (kx1 - 2.0 * scale) <= mx <= (kx2 + 2.0 * scale):
                    return ('KEY', curve, kp, None)
        return None

    tol_hdl = (11.0 if is_tangent_priority(area) else 7.0) * scale
    tol_key = 8.0 * scale
    if allow_handles:
        for curve in curves:
            fac = _curve_fac(curve, fac_map)
            n_kps = len(curve.keyframe_points)
            for idx_kp, kp in enumerate(curve.keyframe_points):
                if kp.select_control_point and kp.interpolation == 'BEZIER':
                    for side, has_seg, h_vec in (('LEFT', idx_kp > 0, kp.handle_left), ('RIGHT', idx_kp < n_kps - 1, kp.handle_right)):
                        if not has_seg:
                            continue
                        hx, hy = to_screen(h_vec.x, h_vec.y * fac, vb, rect)
                        if abs(mx - hx) <= tol_hdl and abs(my - hy) <= tol_hdl:
                            return ('HANDLE', curve, kp, side)

    for curve in curves:
        fac = _curve_fac(curve, fac_map)
        for kp in curve.keyframe_points:
            kx, ky = to_screen(kp.co.x, kp.co.y * fac, vb, rect)
            if abs(mx - kx) <= tol_key and abs(my - ky) <= tol_key:
                return ('KEY', curve, kp, None)
    return None

def selected_keys(curves, fac_map=None):
    res = []

    for curve in curves:
        fac = _curve_fac(curve, fac_map)
        for kp in curve.keyframe_points:
            if kp.select_control_point:
                res.append((curve, kp, fac, kp.co.x, kp.co.y, kp.handle_left.x, kp.handle_left.y, kp.handle_right.x, kp.handle_right.y))
    return res

def clear_selection(curves):
    for curve in curves:
        for kp in curve.keyframe_points:
            kp.select_control_point = kp.select_left_handle = kp.select_right_handle = False

def select_in_box(area, region, scale, curves, vb, x1, y1, x2, y2, additive=False, fac_map=None):
    rect = plot_rect(area, region, scale)
    lo_x, hi_x = min(x1, x2), max(x1, x2)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    if not additive:
        clear_selection(curves)

    if editor_mode(area) == 'DOPESHEET':
        ymap = _dopesheet_row_y_map(area, region, scale, curves)
        for curve in curves:
            ry = ymap.get((curve.data_path, curve.array_index))
            if ry is None:
                continue
            if not (lo_y - 6.0 * scale <= ry <= hi_y + 6.0 * scale):
                continue
            for kp in curve.keyframe_points:
                kx1, kx2 = dopesheet_key_span(kp.co.x, vb, rect, scale)
                if lo_x <= kx2 and hi_x >= kx1:
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
        return

    for curve in curves:
        fac = _curve_fac(curve, fac_map)
        for kp in curve.keyframe_points:
            kx, ky = to_screen(kp.co.x, kp.co.y * fac, vb, rect)
            if lo_x <= kx <= hi_x and lo_y <= ky <= hi_y:
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True

class OPENXSI_OT_fcurve_drag(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_drag'
    bl_label = 'Edit FCurve Keyframes'
    bl_options = {'REGISTER', 'UNDO'}
    button: bpy.props.StringProperty(default='LEFTMOUSE')

    def invoke(self, context, event):
        from animation_viewport import object_curves, plot_views, plot_selection
        area = context.area
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        obj = get_target_object(context, area)
        vb = plot_views.get(area.as_pointer())
        if region is None or obj is None or vb is None:
            return {'CANCELLED'}
        scale = context.preferences.system.ui_scale or 1.0
        sel_ch = plot_selection.get(area.as_pointer())
        self._hle = get_hle(area)
        if self._hle is not None:
            all_c = list(self._hle.curves)
            self._fac_map = {c.as_pointer(): hle_curve_factor(self._hle, i) for i, c in enumerate(all_c)}
        else:
            all_c = filtered_curves(area, obj, list(object_curves(obj)), sel_ch, apply_isolate=True)
            self._fac_map = None
        self._all_filtered = all_c
        self._curves = all_c
        self._mode_name = editor_mode(area)
        self._active_tool = __import__('fcurve_row2').ACTIVE_TOOL.get(area.as_pointer(), 'SEL')
        self._vb = vb
        self._scale = scale
        self._start_mx = event.mouse_region_x
        self._start_my = event.mouse_region_y
        self._axis_lock = None
        self._mode = 'NONE'
        rect = plot_rect(area, region, scale)

        is_ruler = (self._start_my < rect[1]) if self._mode_name != 'DOPESHEET' else (self._start_my >= rect[3])
        reg_hit = hit_test_ds_region(area, region, scale, self._curves, vb, self._start_mx, self._start_my) if self._mode_name == 'DOPESHEET' else None
        if self.button == 'LEFTMOUSE' and is_ruler and (self._start_mx >= (explorer_width(area, scale) if self._mode_name == 'DOPESHEET' else rect[0])):
            self._mode = 'SCRUB'
            f_val, _ = to_view(self._start_mx, self._start_my, vb, rect)
            context.scene.frame_set(int(round(f_val)))
        elif self.button == 'LEFTMOUSE' and reg_hit in {'L', 'R', 'T', 'B'}:
            self._mode = 'DS_REG_RESIZE'
            self._reg_handle = reg_hit
            self._reg_orig = dict(ds_regions[area.as_pointer()])
        elif self.button == 'LEFTMOUSE' and (reg_hit == 'C' or (reg_hit == 'INSIDE' and self._active_tool == 'BOX')):
            self._mode = 'DS_REG_MOVE'
            self._reg_orig = dict(ds_regions[area.as_pointer()])
        elif self.button == 'MIDDLEMOUSE' and reg_hit in {'L', 'R'}:
            self._mode = 'DS_REG_SCALE_KEYS'
            self._reg_handle = reg_hit
            self._reg_orig = dict(ds_regions[area.as_pointer()])
            apply_ds_region_selection(area, self._curves, self._reg_orig)
            self._items = selected_keys(self._curves, self._fac_map)
            self._all_key_orig = [
                (c, kp, kp.co.x, kp.handle_left.x, kp.handle_right.x)
                for c in self._curves for kp in c.keyframe_points
            ]
            context.window.cursor_set('SCROLL_X')
        elif self.button == 'MIDDLEMOUSE':
            if reg_hit == 'INSIDE' or reg_hit == 'C':
                apply_ds_region_selection(area, self._curves, ds_regions[area.as_pointer()])
            self._items = selected_keys(self._curves, self._fac_map)
            if not self._items:
                return {'CANCELLED'}
            self._mode = 'MOVE_KEYS'
            context.window.cursor_set('SCROLL_XY')
        elif self._active_tool == 'SEL_CRV' and self._mode_name == 'FCURVES':
            hit_c = hit_test_curve(area, region, scale, self._curves, vb, self._start_mx, self._start_my)
            if hit_c is not None:
                plot_selection[area.as_pointer()] = (obj.as_pointer(), hit_c.data_path, hit_c.array_index)
            elif not event.shift:
                plot_selection.pop(area.as_pointer(), None)
            area.tag_redraw()
            return {'FINISHED'}
        elif self._active_tool == 'BOX':
            if not event.shift:
                clear_selection(self._curves)
                if self._mode_name == 'DOPESHEET':
                    ds_regions.pop(area.as_pointer(), None)
            self._mode = 'MARQUEE'
            marquee_boxes[area.as_pointer()] = (self._start_mx, self._start_my, self._start_mx, self._start_my)
        elif self._active_tool == 'INS':
            target_c = None
            if self._mode_name == 'FCURVES':
                target_c = hit_test_curve(area, region, scale, self._curves, vb, self._start_mx, self._start_my)
            if target_c is None and sel_ch:
                target_c = next((c for c in self._curves if (obj.as_pointer(), c.data_path, c.array_index) == sel_ch), None)
            if target_c is None and self._curves:
                target_c = self._curves[0]
            if target_c is not None:
                f_val, v_val = to_view(self._start_mx, self._start_my, vb, rect)
                if event.ctrl or self._mode_name == 'DOPESHEET':
                    f_val = float(round(f_val))
                ins_v = target_c.evaluate(f_val) if self._mode_name == 'DOPESHEET' else (v_val / curve_factor(target_c))
                clear_selection(self._curves)
                kp = target_c.keyframe_points.insert(f_val, ins_v)
                if kp is not None:
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
                target_c.update()
                sync_key_fields(context)
            area.tag_redraw()
            return {'FINISHED'}
        elif self._active_tool == 'DEL':
            hit = hit_test(area, region, scale, self._curves, vb, self._start_mx, self._start_my, allow_handles=False)
            if hit is not None and hit[0] == 'KEY':
                _, curve, kp, _ = hit
                if len(curve.keyframe_points) > 1:
                    curve.keyframe_points.remove(kp, fast=True)
                    curve.update()
                    sync_key_fields(context)
            area.tag_redraw()
            return {'FINISHED'}
        else:
            allow_handles = (self._active_tool in {'SEL', 'MOV'} and self._mode_name == 'FCURVES')
            hit = hit_test(area, region, scale, self._curves, vb, self._start_mx, self._start_my, allow_handles=allow_handles, fac_map=self._fac_map)
            if hit is not None:
                kind, curve, kp, side = hit
                if kind == 'HANDLE':
                    self._mode = 'MOVE_HANDLE'
                    self._handle_info = (curve, kp, side, _curve_fac(curve, self._fac_map),
                                         kp.handle_left.x, kp.handle_left.y, kp.handle_right.x, kp.handle_right.y)
                    kp.handle_left_type = 'FREE'
                    kp.handle_right_type = 'FREE'
                else:
                    if event.shift:
                        kp.select_control_point = not kp.select_control_point
                    elif not kp.select_control_point:
                        clear_selection(self._curves)
                        kp.select_control_point = True
                    kp.select_left_handle = kp.select_right_handle = kp.select_control_point
                    self._items = selected_keys(self._curves, self._fac_map)
                    self._mode = 'MOVE_KEYS'
            elif self._active_tool == 'RETIME' and selected_keys(self._curves, self._fac_map):
                self._items = selected_keys(self._curves, self._fac_map)
                self._mode = 'MOVE_KEYS'
            else:
                if not event.shift:
                    clear_selection(self._curves)
                    if self._mode_name == 'DOPESHEET':
                        ds_regions.pop(area.as_pointer(), None)
                self._mode = 'MARQUEE'
                marquee_boxes[area.as_pointer()] = (self._start_mx, self._start_my, self._start_mx, self._start_my)

        area.tag_redraw()
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        area = context.area
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region is None:
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            mx, my = event.mouse_region_x, event.mouse_region_y
            rect = plot_rect(area, region, self._scale)
            if self._mode == 'SCRUB':
                f_val, _ = to_view(mx, my, self._vb, rect)
                context.scene.frame_set(int(round(f_val)))
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            dx_px = mx - self._start_mx
            dy_px = my - self._start_my
            if self._mode_name == 'DOPESHEET' and self._mode not in {'DS_REG_RESIZE', 'DS_REG_MOVE', 'MARQUEE'}:
                dy_px = 0
            elif self._mode_name != 'DOPESHEET' and event.shift and self._axis_lock is None and (abs(dx_px) > 4 or abs(dy_px) > 4):
                self._axis_lock = 'X' if abs(dx_px) >= abs(dy_px) else 'Y'
            elif not event.shift:
                self._axis_lock = None
            if self._axis_lock == 'X':
                dy_px = 0
            elif self._axis_lock == 'Y':
                dx_px = 0

            f0, v0 = to_view(self._start_mx, self._start_my, self._vb, rect)
            f1, v1 = to_view(self._start_mx + dx_px, self._start_my + dy_px, self._vb, rect)
            df, dv = (f1 - f0), (v1 - v0)

            if self._mode == 'DS_REG_RESIZE':
                reg = dict(self._reg_orig)
                n_rows = max(1, len(visible_explorer_rows(area, self._curves)))
                dr = int(round(-dy_px / max(1.0, 18.0 * self._scale)))
                if self._reg_handle == 'L':
                    reg['f1'] = min(reg['f2'] - 1.0, round(self._reg_orig['f1'] + df))
                elif self._reg_handle == 'R':
                    reg['f2'] = max(reg['f1'] + 1.0, round(self._reg_orig['f2'] + df))
                elif self._reg_handle == 'T':
                    reg['r1'] = max(0, min(reg['r2'], self._reg_orig['r1'] + dr))
                elif self._reg_handle == 'B':
                    reg['r2'] = min(n_rows - 1, max(reg['r1'], self._reg_orig['r2'] + dr))
                ds_regions[area.as_pointer()] = reg
                apply_ds_region_selection(area, self._curves, reg)
                sync_key_fields(context)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if self._mode == 'DS_REG_MOVE':
                reg = dict(self._reg_orig)
                n_rows = max(1, len(visible_explorer_rows(area, self._curves)))
                df_i = float(round(df))
                reg['f1'] = self._reg_orig['f1'] + df_i
                reg['f2'] = self._reg_orig['f2'] + df_i
                dr = int(round(-dy_px / max(1.0, 18.0 * self._scale)))
                height_r = self._reg_orig['r2'] - self._reg_orig['r1']
                r1 = max(0, min(n_rows - 1 - height_r, self._reg_orig['r1'] + dr))
                reg['r1'], reg['r2'] = r1, r1 + height_r
                ds_regions[area.as_pointer()] = reg
                apply_ds_region_selection(area, self._curves, reg)
                sync_key_fields(context)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if self._mode == 'DS_REG_SCALE_KEYS':
                orig = self._reg_orig
                span_o = max(1.0, orig['f2'] - orig['f1'])
                if self._reg_handle == 'R':
                    new_f2 = max(orig['f1'] + 1.0, round(orig['f2'] + df))
                    new_f1 = orig['f1']
                    piv = orig['f1']
                    s_fac = (new_f2 - new_f1) / span_o
                else:
                    new_f1 = min(orig['f2'] - 1.0, round(orig['f1'] + df))
                    new_f2 = orig['f2']
                    piv = orig['f2']
                    s_fac = (new_f2 - new_f1) / span_o
                shift_r = new_f2 - orig['f2']
                ripple = is_ripple_mode(area)
                sel_kps = {kp.as_pointer() for _, kp, *_ in self._items}
                for c, kp, ox, hlx, hrx in self._all_key_orig:
                    if kp.as_pointer() in sel_kps:
                        nf = round(piv + (ox - piv) * s_fac) if is_snap_frames(area) or self._mode_name == 'DOPESHEET' else (piv + (ox - piv) * s_fac)
                        dx_k = nf - kp.co.x
                        kp.co.x = nf
                        kp.handle_left.x += dx_k
                        kp.handle_right.x += dx_k
                    elif ripple and ox >= orig['f2'] - 1e-4 and abs(shift_r) > 1e-4:
                        nf = ox + shift_r
                        dx_k = nf - kp.co.x
                        kp.co.x = nf
                        kp.handle_left.x += dx_k
                        kp.handle_right.x += dx_k
                ds_regions[area.as_pointer()] = {'f1': new_f1, 'f2': new_f2, 'r1': orig['r1'], 'r2': orig['r2']}
                sync_key_fields(context)
                area.tag_redraw()
                return {'RUNNING_MODAL'}

            if self._mode == 'MOVE_KEYS':
                active_tool = self._active_tool
                snap_x = (event.ctrl or self._mode_name == 'DOPESHEET' or is_snap_frames(area))
                if active_tool == 'SCL':
                    piv_f = float(context.scene.frame_current)
                    sx_fac = max(0.05, 1.0 + dx_px / 120.0)
                    sy_fac = max(0.05, 1.0 - dy_px / 120.0) if self._mode_name == 'FCURVES' else 1.0
                    for curve, kp, fac, ox, oy, hlx, hly, hrx, hry in self._items:
                        nf = piv_f + (ox - piv_f) * sx_fac if self._axis_lock != 'Y' else ox
                        nv = oy * sy_fac if self._axis_lock != 'X' else oy
                        if snap_x:
                            nf = round(nf)
                        kp.co.x = nf
                        kp.co.y = nv
                        kp.handle_left.x = piv_f + (hlx - piv_f) * sx_fac
                        kp.handle_left.y = hly * sy_fac
                        kp.handle_right.x = piv_f + (hrx - piv_f) * sx_fac
                        kp.handle_right.y = hry * sy_fac
                elif active_tool == 'RETIME':
                    piv_f = float(context.scene.frame_current)
                    sx_fac = max(0.05, 1.0 + dx_px / 120.0)
                    for curve, kp, fac, ox, oy, hlx, hly, hrx, hry in self._items:
                        nf = piv_f + (ox - piv_f) * sx_fac
                        if snap_x:
                            nf = round(nf)
                        kp.co.x = nf
                        kp.handle_left.x = piv_f + (hlx - piv_f) * sx_fac
                        kp.handle_right.x = piv_f + (hrx - piv_f) * sx_fac
                else:
                    for curve, kp, fac, ox, oy, hlx, hly, hrx, hry in self._items:
                        new_f = round(ox + df) if snap_x else (ox + df)
                        new_v = oy + (dv / fac) if self._mode_name == 'FCURVES' else oy
                        kp.co.x = new_f
                        kp.co.y = new_v
                        kp.handle_left.x = hlx + (new_f - ox)
                        kp.handle_left.y = hly + (new_v - oy)
                        kp.handle_right.x = hrx + (new_f - ox)
                        kp.handle_right.y = hry + (new_v - oy)
            elif self._mode == 'MOVE_HANDLE':
                curve, kp, side, fac, hlx, hly, hrx, hry = self._handle_info
                if side == 'LEFT':
                    kp.handle_left.x = min(kp.co.x - 0.001, hlx + df)
                    kp.handle_left.y = hly + (dv / fac)
                else:
                    kp.handle_right.x = max(kp.co.x + 0.001, hrx + df)
                    kp.handle_right.y = hry + (dv / fac)
            elif self._mode == 'MARQUEE':
                marquee_boxes[area.as_pointer()] = (self._start_mx, self._start_my, mx, my)
                select_in_box(area, region, self._scale, self._curves, self._vb, self._start_mx, self._start_my, mx, my, event.shift, fac_map=self._fac_map)
            if self._hle is not None and self._mode in {'MOVE_KEYS', 'MOVE_HANDLE'}:
                for c in self._curves:
                    try:
                        c.update()
                    except Exception:
                        pass
                self._hle.apply()
            sync_key_fields(context)
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == self.button and event.value == 'RELEASE':
            if self._mode == 'MARQUEE' and self._mode_name == 'DOPESHEET':
                box = marquee_boxes.get(area.as_pointer())
                if box and (abs(box[2] - box[0]) >= 3.0 or abs(box[3] - box[1]) >= 3.0):
                    new_reg = ds_region_from_box(area, region, self._scale, self._curves, self._vb, *box)
                    if new_reg is not None:
                        ds_regions[area.as_pointer()] = new_reg
                        apply_ds_region_selection(area, self._curves, new_reg, additive=event.shift)
            for c in getattr(self, '_curves', ()):
                try:
                    c.update()
                except Exception:
                    pass
            if getattr(self, '_hle', None) is not None and self._mode in {'MOVE_KEYS', 'MOVE_HANDLE'}:
                self._hle.apply()
            marquee_boxes.pop(area.as_pointer(), None)
            context.window.cursor_set('DEFAULT')
            sync_key_fields(context)
            area.tag_redraw()
            return {'FINISHED'}
        if event.type == 'ESC' and event.value == 'PRESS':
            marquee_boxes.pop(area.as_pointer(), None)
            context.window.cursor_set('DEFAULT')
            area.tag_redraw()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}

_FIELD_GUARD = False

def _first_selected_kp(context):
    from animation_viewport import object_curves
    hle = get_hle(context.area)
    if hle is not None:
        for idx, c in enumerate(hle.curves):
            for kp in c.keyframe_points:
                if kp.select_control_point:
                    return c, kp
        return None, None
    obj = get_target_object(context)
    if obj is None:
        return None, None
    for c in object_curves(obj):
        for kp in c.keyframe_points:
            if kp.select_control_point:
                return c, kp
    return None, None

from math import atan2, degrees, radians, cos, sin, hypot

def _sync_slope_fields(sc, c, kp):
    fac = curve_factor(c)
    dlx, dly = (kp.handle_left.x - kp.co.x), ((kp.handle_left.y - kp.co.y) * fac)
    drx, dry = (kp.handle_right.x - kp.co.x), ((kp.handle_right.y - kp.co.y) * fac)
    sc.openxsi_anim_l_angle = round(degrees(atan2(dly, max(1e-5, abs(dlx)))), 2)
    sc.openxsi_anim_l_len = round(hypot(dlx, dly), 2)
    sc.openxsi_anim_r_angle = round(degrees(atan2(dry, max(1e-5, abs(drx)))), 2)
    sc.openxsi_anim_r_len = round(hypot(drx, dry), 2)

def _on_slope_field_edit(self, context):
    global _FIELD_GUARD
    if _FIELD_GUARD:
        return
    c, kp = _first_selected_kp(context)
    if kp is None:
        return
    _FIELD_GUARD = True
    try:
        fac = curve_factor(c)
        kp.interpolation = 'BEZIER'
        kp.handle_left_type = kp.handle_right_type = 'FREE'
        la, ll = radians(float(self.openxsi_anim_l_angle)), max(0.05, float(self.openxsi_anim_l_len))
        ra, rl = radians(float(self.openxsi_anim_r_angle)), max(0.05, float(self.openxsi_anim_r_len))
        kp.handle_left.x = kp.co.x - cos(la) * ll
        kp.handle_left.y = kp.co.y + (sin(la) * ll) / fac
        kp.handle_right.x = kp.co.x + cos(ra) * rl
        kp.handle_right.y = kp.co.y + (sin(ra) * rl) / fac
        c.update()
        hle = get_hle(context.area)
        if hle is not None:
            hle.apply()
        if context.area:
            context.area.tag_redraw()
    finally:
        _FIELD_GUARD = False
def sync_key_fields(context):
    global _FIELD_GUARD
    if _FIELD_GUARD:
        return
    c, kp = _first_selected_kp(context)
    _FIELD_GUARD = True
    try:
        sc = context.scene
        if kp is not None:
            hle = get_hle(context.area)
            if hle is not None and c in list(hle.curves):
                fac = hle_curve_factor(hle, list(hle.curves).index(c))
            else:
                fac = curve_factor(c)
            sc.openxsi_anim_key_frame = round(kp.co.x, 3)
            sc.openxsi_anim_key_value = round(kp.co.y * fac, 3)
            _sync_slope_fields(sc, c, kp)
        else:
            sc.openxsi_anim_key_frame = float(sc.frame_current)
            sc.openxsi_anim_key_value = 0.0
    finally:
        _FIELD_GUARD = False

def _on_key_field_edit(self, context):
    global _FIELD_GUARD
    if _FIELD_GUARD:
        return
    c, kp = _first_selected_kp(context)
    if kp is None:
        return
    _FIELD_GUARD = True
    try:
        hle = get_hle(context.area)
        if hle is not None and c in list(hle.curves):
            fac = hle_curve_factor(hle, list(hle.curves).index(c))
        else:
            fac = curve_factor(c)
        dx = float(self.openxsi_anim_key_frame) - kp.co.x
        dy = (float(self.openxsi_anim_key_value) / fac) - kp.co.y
        kp.co.x += dx
        kp.co.y += dy
        kp.handle_left.x += dx
        kp.handle_left.y += dy
        kp.handle_right.x += dx
        kp.handle_right.y += dy
        c.update()
        if hle is not None:
            hle.apply()
        if context.area:
            context.area.tag_redraw()
    finally:
        _FIELD_GUARD = False

class OPENXSI_OT_fcurve_insert_key(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_insert_key'
    bl_label = 'Insert Key at Current Frame'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from animation_viewport import object_curves, plot_selection
        area = context.area
        obj = get_target_object(context, area)
        if obj is None:
            return {'CANCELLED'}
        frame = float(context.scene.frame_current)
        sel_ch = plot_selection.get(area.as_pointer()) if area else None
        curves = filtered_curves(area, obj, list(object_curves(obj)), sel_ch, apply_isolate=True)
        if sel_ch:
            matched = [c for c in curves if (obj.as_pointer(), c.data_path, c.array_index) == sel_ch]
            if matched:
                curves = matched
        if not curves:
            return {'CANCELLED'}
        clear_selection(curves)
        for c in curves:
            kp = c.keyframe_points.insert(frame, c.evaluate(frame))
            if kp is not None:
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
            c.update()
        sync_key_fields(context)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_delete_keys(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_delete_keys'
    bl_label = 'Delete Selected Keys'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from animation_viewport import object_curves
        area = context.area
        obj = get_target_object(context, area)
        if obj is None:
            return {'CANCELLED'}
        for c in list(object_curves(obj)):
            to_del = [kp for kp in c.keyframe_points if kp.select_control_point]
            if to_del and len(c.keyframe_points) > len(to_del):
                for kp in reversed(to_del):
                    c.keyframe_points.remove(kp, fast=True)
                c.update()
        sync_key_fields(context)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_frame_all(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_frame_all'
    bl_label = 'Frame All Curves (F)'

    def execute(self, context):
        from animation_viewport import plot_views
        if context.area:
            plot_views.pop(context.area.as_pointer(), None)
            context.area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_lock(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_lock'
    bl_label = 'Lock Animation Explorer'

    def execute(self, context):
        area = context.area
        if not area:
            return {'CANCELLED'}
        ptr = area.as_pointer()
        if ptr in locked_objects:
            locked_objects.pop(ptr, None)
        elif context.view_layer.objects.active:
            locked_objects[ptr] = context.view_layer.objects.active.name
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_update(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_update'
    bl_label = 'Update Animation Explorer'

    def execute(self, context):
        from animation_viewport import focused_objects, plot_views
        area = context.area
        if not area:
            return {'CANCELLED'}
        ptr = area.as_pointer()
        active = context.view_layer.objects.active
        if ptr in locked_objects and active:
            locked_objects[ptr] = active.name
        focused_objects.pop(ptr, None)
        plot_views.pop(ptr, None)
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_fcurve_context(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_context'
    bl_label = 'FCurve Context'

    def draw(self, context):
        layout = self.layout
        layout.operator('openxsi.curve_interpolation', text='Stepped').mode = 'CONSTANT'
        layout.operator('openxsi.curve_interpolation', text='Linear').mode = 'LINEAR'
        layout.operator('openxsi.curve_interpolation', text='Spline').mode = 'BEZIER'
        layout.separator()
        layout.menu('OPENXSI_MT_animation_extrapolation', text='Pre/Post Extrapolation')
        layout.separator()
        layout.operator('openxsi.fcurve_insert_key', text='Insert Key at Playhead (I)', icon='KEY_HLT')
        layout.operator('openxsi.fcurve_delete_keys', text='Delete Selected Keys (Del)', icon='X')
        layout.separator()
        layout.operator('openxsi.fcurve_frame_all', text='Frame All (F)', icon='VIEWZOOM')

_CLASSES = (
    OPENXSI_OT_fcurve_drag,
    OPENXSI_OT_fcurve_insert_key,
    OPENXSI_OT_fcurve_delete_keys,
    OPENXSI_OT_fcurve_frame_all,
    OPENXSI_OT_fcurve_lock,
    OPENXSI_OT_fcurve_update,
    OPENXSI_MT_fcurve_context,
)

def register():
    bpy.types.Scene.openxsi_anim_key_frame = bpy.props.FloatProperty(
        name='Frame', default=1.0, precision=2, update=_on_key_field_edit
    )
    bpy.types.Scene.openxsi_anim_key_value = bpy.props.FloatProperty(
        name='Value', default=0.0, precision=3, update=_on_key_field_edit
    )
    bpy.types.Scene.openxsi_anim_offset_mode = bpy.props.EnumProperty(
        name='Offset',
        items=[
            ('REL', 'Relative Offset', 'One smoothed HLE curve per curve (10:1 resampled)'),
            ('ABS', 'Absolute Offset', 'One shared HLE curve adding an offset to all slave curves'),
            ('SCL', 'Absolute Scaling', 'One shared HLE curve scaling all slave curves by ratio'),
        ],
        default='ABS',
        update=_on_hle_mode_change,
    )
    bpy.types.Scene.openxsi_anim_l_angle = bpy.props.FloatProperty(name='L Slope', default=0.0, precision=2, update=_on_slope_field_edit)
    bpy.types.Scene.openxsi_anim_l_len = bpy.props.FloatProperty(name='L Length', default=10.0, min=0.05, precision=1, update=_on_slope_field_edit)
    bpy.types.Scene.openxsi_anim_r_angle = bpy.props.FloatProperty(name='R Slope', default=0.0, precision=2, update=_on_slope_field_edit)
    bpy.types.Scene.openxsi_anim_r_len = bpy.props.FloatProperty(name='R Length', default=10.0, min=0.05, precision=1, update=_on_slope_field_edit)
    for cls in _CLASSES:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)






def draw_softimage_header():
    context = bpy.context
    if not (context.screen and context.screen.get('openxsi_floating_anim_editor')):
        return
    region = context.region
    if not region:
        return
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('NONE')
    shader.bind()
    shader.uniform_float('color', (0.73, 0.74, 0.75, 1.0))
    batch_for_shader(shader, 'TRI_FAN', {'pos': [(0, 0), (region.width, 0), (region.width, region.height), (0, region.height)]}).draw(shader)
