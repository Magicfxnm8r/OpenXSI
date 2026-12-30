"""Softimage 2015 Animation Editor Classic Row 2 Toolbar (official Softimage PNG icons)."""
import os
import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader

ACTIVE_TOOL = {}
HOVER_TIP = {}
BUFFER_SNAPSHOT = {}
_TEXTURES = {}
ICON_DIR = os.path.join(os.path.dirname(__file__), 'icons', 'fcurve')

# Exact 30-button Classic Row 2 layout in official Softimage 2015 left-to-right order
GROUPS = [
    [
        ('SEL', 'Select Tool (Y)', 'GUID-29122195-57C0-4EB1-90AE-BF3B0F6D0846-low.png'),
        ('SEL_CRV', 'Select Curve Tool (Space)', 'GUID-7994106B-C77B-4D8D-80D1-D301EF09895B-low.png'),
        ('SEL_KEY', 'Select Key Tool (T)', 'GUID-C83B63EF-2568-4856-A260-06F04A26F0B6-low.png'),
        ('BOX', 'Region Keys Tool (Q)', 'GUID-249F59D9-F93F-4535-A907-4B7D9B3147D8-low.png'),
        ('RETIME', 'Retime Keys Tool', 'GUID-1945AB9B-1EE6-496F-8030-1BDD4CEFAE7D-low.png'),
        ('SCL', 'Scale Keys Tool (B)', 'GUID-2DBC0411-8B7C-480D-9CDD-033EF17834C2-low.png'),
        ('MOV', 'Edit Key Tool (Shift+E)', 'GUID-CC13C2C1-98BE-4F21-91EB-E6BC299C442B-low.png'),
        ('INS', 'Add Key Tool (I)', 'GUID-F18DD05F-43B6-495D-8209-A9063690815F-low.png'),
        ('DEL', 'Remove Key Tool (D)', 'GUID-169E1C45-8841-4ADB-8487-2AC4974B1082-low.png'),
    ],
    [
        ('UNIFY_O', 'Unified Slope Orientation (O)', 'GUID-267A46D3-0F5B-4503-A5E2-10777E60BF64-low.png'),
        ('UNIFY_L', 'Unified Slope Length (L)', 'GUID-53C3E8BB-69B3-42D1-A3FA-381BE3A08EE7-low.png'),
    ],
    [
        ('MANUAL', 'Manual Slope', 'GUID-6D1A34FD-CA2B-4112-A6EC-4E7AB1CB7B4D-low.png'),
        ('AUTO', 'Auto Slope (Shift+A)', 'GUID-E5CA5C0E-B3E0-42F4-AE91-A76E29A1596B-low.png'),
        ('SPL_T', 'Spline Slope', 'GUID-6D3B014F-8C33-40DD-9AFE-CFDE9D9927BD-low.png'),
        ('FLAT', 'Zero Slope Orientation (Shift+0)', 'GUID-97D38A51-88A8-4D46-9562-D752F1187F5D-low.png'),
        ('PLAT', 'Plateau Slope (Shift+-)', 'GUID-73878D85-4CC8-41EB-A69D-4D8F2B1444C9-low.png'),
        ('LIN_T', 'Point at Neighboring Keys', 'GUID-3465CE0C-3139-4BEE-B8C2-4A35494B6E12-low.png'),
        ('MIRROR', 'Mirror Slope Orientation', 'GUID-A968D36C-8E4C-48E2-A86C-7B25D96F3BAB-low.png'),
        ('ZERO', 'Zero Slope Length / Break Point (Shift+B)', 'GUID-17FC0C5E-0070-4155-A48C-D8F645434B6E-low.png'),
    ],
    [
        ('LIN', 'Curves > Linear', 'GUID-7C6BE82C-C821-46BB-947C-C7F3214D4272-low.png'),
        ('SPL', 'Curves > Spline', 'GUID-A16F68DC-20AB-4D81-9466-CF404C8D8FD2-low.png'),
        ('BUF_SNAP', 'Curves > Buffer Curve Snapshot', 'GUID-6ED41AC3-0C41-4B27-BD10-E1C7B78D056B-low.png'),
        ('BUF_SWAP', 'Curves > Swap Buffer Curve', 'GUID-FADB5728-D75F-440B-871D-F308833F4D4B-low.png'),
        ('RIPPLE', 'Edit > Ripple', 'GUID-D171C997-15FF-4E89-9E41-130F3D609406-low.png'),
        ('ANIM_P', 'View > Animated Parameters (7)', 'GUID-21AFF3AA-B63A-4614-A72F-705B25044762-low.png'),
        ('MARK_P', 'View > Marked Parameters (8)', 'GUID-58A5A731-5A13-43A7-AFEF-D484FA8A6CFC-low.png'),
        ('SEL_P', 'View > Selected Parameters (9)', 'GUID-3CF59BEB-EE3D-45C1-BDFB-D4EA1C88A934-low.png'),
        ('PREFS', 'File > Preferences', 'GUID-BDBADB2D-7A10-417F-8FC8-4B98902DD6B8-low.png'),
    ],
    [
        ('ISOLATE', 'View > Isolate Curve', 'GUID-4EF14E97-E7C5-4AA4-9215-3C6DB4D9D4C1-low.png'),
        ('HELP', 'FCurve Editor Help', ''),
    ],
]

def _get_tex(fname):
    if not fname:
        return None
    if fname in _TEXTURES:
        return _TEXTURES[fname]
    path = os.path.join(ICON_DIR, fname)
    if not os.path.exists(path):
        _TEXTURES[fname] = None
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = 'Non-Color'
    tex = gpu.texture.from_image(img)
    _TEXTURES[fname] = tex
    return tex

def button_rects(scale, y1, y2):
    bw = 23.0 * scale
    by1, by2 = y1 + 2.0 * scale, y2 - 2.0 * scale
    x = 4.0 * scale
    res = []
    for grp in GROUPS:
        gx1 = x
        for code, tip, fname in grp:
            res.append((code, tip, fname, x, by1, x + bw, by2))
            x += bw
        gx2 = x
        res.append(('GROUP_FRAME', '', '', gx1, by1, gx2, by2))
        x += 4.0 * scale
    return res

def active_dep_set(area):
    ptr = area.as_pointer() if area else 0
    active = ACTIVE_TOOL.get(ptr, 'SEL')
    fe = __import__('fcurve_editor_ui')
    dep_set = {active}
    if area:
        if fe.is_ripple_mode(area):
            dep_set.add('RIPPLE')
        if fe.is_isolate_mode(area):
            dep_set.add('ISOLATE')
            dep_set.add('SEL_P')
        elif fe.is_animated_only(area):
            dep_set.add('ANIM_P')
        else:
            dep_set.add('MARK_P')
    return dep_set

def draw_row2(area, scale, w, y1, y2):
    ptr = area.as_pointer()
    dep_set = active_dep_set(area)
    u_sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    i_sh = gpu.shader.from_builtin('IMAGE')

    def fill(x1, a1, x2, a2, col):
        u_sh.bind()
        u_sh.uniform_float('color', col)
        batch_for_shader(u_sh, 'TRI_FAN', {'pos': [(x1, a1), (x2, a1), (x2, a2), (x1, a2)]}).draw(u_sh)

    def stroke(pts, col):
        u_sh.bind()
        u_sh.uniform_float('color', col)
        batch_for_shader(u_sh, 'LINE_STRIP', {'pos': pts}).draw(u_sh)

    def txt(x, y, s, col=(0.08, 0.08, 0.08, 1.0), sz=10):
        blf.size(0, sz * scale)
        blf.color(0, *col)
        blf.position(0, x, y, 0)
        blf.draw(0, s)

    fill(0, y1, w, y2, (0.72, 0.73, 0.74, 1.0))
    stroke([(0, y1), (w, y1)], (0.40, 0.41, 0.42, 1.0))
    stroke([(0, y2 - 1), (w, y2 - 1)], (0.88, 0.89, 0.90, 1.0))

    for code, tip, fname, bx1, by1, bx2, by2 in button_rects(scale, y1, y2):
        if code == 'GROUP_FRAME':
            stroke([(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2), (bx1, by1)], (0.40, 0.41, 0.42, 1.0))
            continue
        dep = (code in dep_set)
        fill(bx1, by1, bx2, by2, (0.92, 0.93, 0.94, 1.0) if dep else (0.82, 0.83, 0.84, 1.0))
        stroke([(bx2, by1), (bx2, by2)], (0.55, 0.56, 0.57, 1.0))
        stroke([(bx1 + 1, by2 - 1), (bx2 - 1, by2 - 1)], (0.52, 0.53, 0.54, 1.0) if dep else (0.91, 0.92, 0.93, 1.0))
        tex = _get_tex(fname)
        if tex is not None:
            pad = 2.0 * scale
            i_sh.bind()
            i_sh.uniform_sampler('image', tex)
            batch_for_shader(i_sh, 'TRI_FAN', {
                'pos': [(bx1 + pad, by1 + pad), (bx2 - pad, by1 + pad), (bx2 - pad, by2 - pad), (bx1 + pad, by2 - pad)],
                'texCoord': [(0, 0), (1, 0), (1, 1), (0, 1)],
            }).draw(i_sh)
        elif code == 'HELP':
            txt((bx1 + bx2) * 0.5 - 3.0 * scale, by1 + 4.0 * scale, '?', (0.08, 0.08, 0.08, 1.0), 11)

    tip_info = HOVER_TIP.get(ptr)
    if tip_info:
        tx, ty, tip_str = tip_info
        tw = (len(tip_str) * 6.0 + 10.0) * scale
        tx1 = min(w - tw - 4.0 * scale, max(4.0 * scale, tx))
        ty1 = y2 + 3.0 * scale
        ty2 = ty1 + 18.0 * scale
        fill(tx1, ty1, tx1 + tw, ty2, (1.0, 0.99, 0.86, 1.0))
        stroke([(tx1, ty1), (tx1 + tw, ty1), (tx1 + tw, ty2), (tx1, ty2), (tx1, ty1)], (0.25, 0.25, 0.25, 1.0))
        txt(tx1 + 5.0 * scale, ty1 + 4.0 * scale, tip_str, (0.05, 0.05, 0.05, 1.0), 10)

def _set_zero_slope(context, area):
    import fcurve_editor_ui as fe
    from animation_viewport import object_curves
    obj = fe.get_target_object(context, area)
    if obj is None:
        return
    for c in fe.filtered_curves(area, obj, list(object_curves(obj))):
        for kp in c.keyframe_points:
            if kp.select_control_point:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'FREE'
                kp.handle_left.y = kp.co.y
                kp.handle_right.y = kp.co.y
        c.update()

def _set_zero_length(context, area):
    import fcurve_editor_ui as fe
    from animation_viewport import object_curves
    obj = fe.get_target_object(context, area)
    if obj is None:
        return
    for c in fe.filtered_curves(area, obj, list(object_curves(obj))):
        for kp in c.keyframe_points:
            if kp.select_control_point:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'FREE'
                kp.handle_left = kp.co.copy()
                kp.handle_right = kp.co.copy()
        c.update()

def buffer_snapshot(context, area):
    import fcurve_editor_ui as fe
    from animation_viewport import object_curves
    obj = fe.get_target_object(context, area)
    if obj is None:
        return
    BUFFER_SNAPSHOT[obj.as_pointer()] = {
        (c.data_path, c.array_index): [
            (kp.co.x, kp.co.y, kp.interpolation, kp.handle_left.x, kp.handle_left.y, kp.handle_right.x, kp.handle_right.y)
            for kp in c.keyframe_points
        ] for c in fe.filtered_curves(area, obj, list(object_curves(obj)))
    }

def buffer_swap(context, area):
    import fcurve_editor_ui as fe
    from animation_viewport import object_curves
    obj = fe.get_target_object(context, area)
    if obj is None or obj.as_pointer() not in BUFFER_SNAPSHOT:
        return
    old_snap = BUFFER_SNAPSHOT[obj.as_pointer()]
    buffer_snapshot(context, area)
    for c in fe.filtered_curves(area, obj, list(object_curves(obj))):
        pts = old_snap.get((c.data_path, c.array_index))
        if not pts:
            continue
        while len(c.keyframe_points) > 0:
            c.keyframe_points.remove(c.keyframe_points[-1], fast=True)
        for fx, fy, interp, hlx, hly, hrx, hry in pts:
            kp = c.keyframe_points.insert(fx, fy, options={'FAST'})
            kp.interpolation = interp
            kp.handle_left_type = kp.handle_right_type = 'FREE'
            kp.handle_left = (hlx, hly)
            kp.handle_right = (hrx, hry)
        c.update()

def _show_help_popup(context):
    def draw_help(self, _ctx):
        col = self.layout.column(align=True)
        col.label(text='Softimage 2015 Classic Animation Editor Shortcuts:')
        col.separator()
        for line in (
            'Y / Space / T / Q / B / Shift+E : Select / Curve / Key / Region / Scale / Edit Key',
            'I / D (Del) : Insert Key / Delete Selected Keys',
            'O / L : Unified Slope Orientation / Length',
            'Shift+A / Shift+0 / Shift+- / Shift+B : Auto / Flat / Plateau / Zero Length',
            ', / . : Previous / Next Keyframe',
            'Z (LMB pan, MMB/RMB zoom) | F, A : Frame All | R : Reset Range',
            '7 / 8 / 9 : Animated / All / Isolate Selected',
        ):
            col.label(text=line)
    try:
        if __import__('openxsi_docs').open_help('animation-editor', context=context):
            return
    except Exception:
        pass
    context.window_manager.popup_menu(draw_help, title='Animation Editor Help', icon='HELP')

def execute_row2_action(context, area, code):
    ptr = area.as_pointer()
    from animation_viewport import plot_views
    if code in {'SEL', 'SEL_CRV', 'SEL_KEY', 'BOX', 'RETIME', 'SCL', 'MOV'}:
        ACTIVE_TOOL[ptr] = code
    elif code == 'INS':
        ACTIVE_TOOL[ptr] = 'INS'
        bpy.ops.openxsi.fcurve_insert_key()
    elif code == 'DEL':
        ACTIVE_TOOL[ptr] = 'DEL'
        bpy.ops.openxsi.fcurve_delete_keys()
    elif code in {'UNIFY_O', 'UNIFY_L', 'SPL_T'}:
        bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='ALIGNED')
    elif code in {'MANUAL', 'MIRROR'}:
        bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='FREE')
    elif code in {'AUTO', 'PLAT'}:
        bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='AUTO_CLAMPED')
    elif code == 'FLAT':
        _set_zero_slope(context, area)
    elif code == 'LIN_T':
        bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='VECTOR')
    elif code == 'ZERO':
        _set_zero_length(context, area)
    elif code == 'LIN':
        bpy.ops.openxsi.curve_interpolation(mode='LINEAR')
    elif code == 'SPL':
        bpy.ops.openxsi.curve_interpolation(mode='BEZIER')
    elif code == 'BUF_SNAP':
        buffer_snapshot(context, area)
    elif code == 'BUF_SWAP':
        buffer_swap(context, area)
    elif code == 'RIPPLE':
        area.id_data['openxsi_ripple_mode'] = not bool(area.id_data.get('openxsi_ripple_mode', False))
    elif code == 'ANIM_P':
        area.id_data['openxsi_anim_only'] = True
        area.id_data['openxsi_isolate_curve'] = False
        if area.id_data.get('openxsi_channel_filter', 'ROT') == 'NONE':
            area.id_data['openxsi_channel_filter'] = 'ALL'
            area.id_data['openxsi_more_choice'] = ''
        plot_views.pop(ptr, None)
    elif code == 'MARK_P':
        area.id_data['openxsi_anim_only'] = False
        area.id_data['openxsi_isolate_curve'] = False
        area.id_data['openxsi_channel_filter'] = 'ALL'
        area.id_data['openxsi_more_choice'] = ''
        area.id_data['openxsi_axis_filter'] = 'ALL'
        area.id_data['openxsi_rot_only'] = False
        plot_views.pop(ptr, None)
    elif code in {'SEL_P', 'ISOLATE'}:
        area.id_data['openxsi_isolate_curve'] = not bool(area.id_data.get('openxsi_isolate_curve', False))
        plot_views.pop(ptr, None)
    elif code == 'PREFS':
        bpy.ops.openxsi.preferences_ppg('INVOKE_DEFAULT', category='ANIMATION')
    elif code == 'HELP':
        _show_help_popup(context)

def hover_row2(area, region, scale, x, y):
    ptr = area.as_pointer()
    fe = __import__('fcurve_editor_ui')
    if fe.effective_row2_height(area, scale, region) <= 0.0:
        if ptr in HOVER_TIP:
            HOVER_TIP.pop(ptr, None)
            area.tag_redraw()
        return False
    top_h = fe.TOP_BAR_H * scale
    y2 = region.height - top_h; y1 = y2 - 26.0 * scale
    if y1 <= y <= y2:
        for code, tip, fname, bx1, by1, bx2, by2 in button_rects(scale, y1, y2):
            if code != 'GROUP_FRAME' and bx1 <= x <= bx2:
                if HOVER_TIP.get(ptr) != (bx1, y1, tip):
                    HOVER_TIP[ptr] = (bx1, y1, tip)
                    area.tag_redraw()
                return True
    if ptr in HOVER_TIP:
        HOVER_TIP.pop(ptr, None)
        area.tag_redraw()
    return False

def click_row2(context, area, region, scale, x, y):
    fe = __import__('fcurve_editor_ui')
    if fe.effective_row2_height(area, scale, region) <= 0.0:
        return False
    top_h = fe.TOP_BAR_H * scale
    y2 = region.height - top_h; y1 = y2 - 26.0 * scale
    if not (y1 <= y <= y2):
        return False
    for code, tip, fname, bx1, by1, bx2, by2 in button_rects(scale, y1, y2):
        if code == 'GROUP_FRAME' or not (bx1 <= x <= bx2):
            continue
        with context.temp_override(area=area, region=region):
            execute_row2_action(context, area, code)
        area.tag_redraw()
        return True
    return True
