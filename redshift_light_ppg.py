"""Authentic Softimage 2015 SP2 Redshift_Physical_Light PPG (General + Photon tabs) with live Cycles sync."""
import json
import math
import bpy

PPG_FLAG = 'openxsi_rs_light_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(obj_name, tab, scroll, popup, edit_key, edit_buf, edit_bounds)
HITS = {}       # win_ptr -> Painter
MODALS = set()

LIGHT_TYPES = ('Area', 'Point', 'Spot', 'Directional')
COLOR_MODES = ('Color', 'Temperature')
UNIT_TYPES = (
    'Image',
    'Luminous Power (lm)',
    'Luminance (cd/m^2)',
    'Radiant Power (W)',
    'Radiance (W/sr/m^2)',
)
REFR_MODES = ('Never', 'Auto', 'Always')
DECAY_TYPES = ('Inverse-square', 'Linear', 'None')
AREA_SHAPES = ('Rectangle', 'Disc', 'Sphere', 'Cylinder', 'Mesh')

DEFAULT_RS_LIGHT = {
    'on': True,
    'look_through': False,
    'light_type': 'Spot',
    'mode': 'Color',
    'color': [1.0, 1.0, 1.0],
    'temperature': 6500.0,
    'unit_type': 'Image',
    'luminous_efficacy': 17.0,
    'intensity': 100.0,
    'exposure': 0.0,
    'affects_diffuse': True,
    'affects_specular': True,
    'matte_shadow_illuminator': False,
    'affected_by_refraction': 'Auto',
    'gi_max_trace_depth': 255,
    'scale_diffuse': 1.0,
    'scale_glossy': 1.0,
    'scale_single_scattering': 1.0,
    'scale_multiple_scattering': 1.0,
    'scale_gi': 1.0,
    'decay_type': 'Inverse-square',
    'falloff_start': 0.0,
    'falloff_stop': 100.0,
    'area_shape': 'Rectangle',
    'area_object': '',
    'area_visible': True,
    'area_bidirectional': False,
    'area_normalize': False,
    'area_spread': 1.0,
    'area_samples': 16,
    'spot_cone_angle': 179.9,
    'spot_falloff_angle': 5.0,
    'spot_falloff_curve': 1.0,
    'shadow_enable': True,
    'shadow_transparency': 0.0,
    'shadow_softness': 3.0,
    'shadow_samples': 50,
    'shadow_affects_gobo': False,
    'volume_scale': 0.0,
    'volume_samples': 16,
    # Photon tab
    'emit_caustic_photons': False,
    'caustic_intensity': 1.0,
    'caustic_photons': 100000,
    'emit_gi_photons': True,
    'gi_intensity': 1.0,
    'gi_photons': 10000,
    'legacy_non_area_intensity': False,
    'legacy_soft_shadow': False,
}


def is_redshift_light(obj):
    if obj is None or obj.type != 'LIGHT':
        return False
    if obj.get('openxsi_rs_light') or obj.get('openxsi_rs_light_type'):
        return True
    name_l = obj.name.lower()
    if 'redshift' in name_l or name_l.startswith('rs_light') or name_l.startswith('rslight'):
        return True
    data = getattr(obj, 'data', None)
    if data and ('redshift' in data.name.lower() or data.get('openxsi_rs_light')):
        return True
    return False


def _kelvin_to_rgb(kelvin):
    """Approximate blackbody Kelvin (1667K-25000K) to linear-ish RGB tuple."""
    t = max(1000.0, min(40000.0, float(kelvin))) / 100.0
    if t <= 66.0:
        r = 255.0
        g = 99.4708025861 * math.log(max(1.0, t)) - 161.1195681661
        b = 0.0 if t <= 19.0 else 138.5177312231 * math.log(max(1.0, t - 10.0)) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60.0) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60.0) ** -0.0755148492)
        b = 255.0
    return (
        max(0.0, min(1.0, r / 255.0)),
        max(0.0, min(1.0, g / 255.0)),
        max(0.0, min(1.0, b / 255.0)),
    )


def get_rs_light(obj):
    data = dict(DEFAULT_RS_LIGHT)
    data['color'] = list(DEFAULT_RS_LIGHT['color'])
    if obj is None or obj.type != 'LIGHT':
        return data
    d = obj.data
    raw = obj.get('openxsi_rs_light')
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                data.update(loaded)
                if isinstance(loaded.get('color'), (list, tuple)) and len(loaded['color']) >= 3:
                    data['color'] = [float(loaded['color'][i]) for i in range(3)]
                return data
        except (ValueError, TypeError):
            pass

    # Initialize from live Blender light data
    type_map = {'AREA': 'Area', 'POINT': 'Point', 'SPOT': 'Spot', 'SUN': 'Directional'}
    lt = type_map.get(d.type, 'Spot')
    data['light_type'] = lt
    data['on'] = not bool(obj.hide_render)
    data['color'] = [float(d.color[0]), float(d.color[1]), float(d.color[2])]
    scale = 1.0 if d.type == 'SUN' else 1000.0
    data['intensity'] = round(float(d.energy) / scale, 4)
    data['exposure'] = 0.0
    data['affects_diffuse'] = bool(obj.visible_diffuse)
    data['affects_specular'] = bool(obj.visible_glossy)
    data['matte_shadow_illuminator'] = bool(obj.get('openxsi_rs_matte_illuminator', False))
    data['scale_diffuse'] = float(getattr(d, 'diffuse_factor', 1.0))
    data['scale_glossy'] = float(getattr(d, 'specular_factor', 1.0))
    data['scale_single_scattering'] = float(getattr(d, 'transmission_factor', 1.0))
    data['volume_scale'] = float(getattr(d, 'volume_factor', 0.0)) if getattr(d, 'volume_factor', 1.0) != 1.0 else 0.0
    data['area_visible'] = bool(obj.visible_camera)
    if d.type == 'AREA':
        data['area_shape'] = 'Disc' if d.shape in {'DISK', 'ELLIPSE'} else 'Rectangle'
        data['area_spread'] = round(max(0.0, min(1.0, math.degrees(getattr(d, 'spread', math.pi)) / 180.0)), 3)
        data['area_normalize'] = bool(getattr(d, 'normalize', False))
    if d.type == 'SPOT':
        cone_deg = max(0.1, min(180.0, math.degrees(d.spot_size)))
        data['spot_cone_angle'] = round(cone_deg, 2)
        data['spot_falloff_angle'] = round(max(0.0, min(90.0, float(d.spot_blend) * cone_deg * 0.5)), 2)
    data['shadow_enable'] = bool(d.use_shadow)
    if d.type == 'SUN':
        data['shadow_softness'] = round(math.degrees(d.angle), 3)
    else:
        data['shadow_softness'] = round(float(d.shadow_soft_size), 3)
    return data


def apply_rs_light(scene, obj, params):
    """Persist Redshift_Physical_Light settings and push live values onto Cycles Light."""
    if obj is None or obj.type != 'LIGHT':
        return
    p = dict(DEFAULT_RS_LIGHT)
    p.update(params)
    obj['openxsi_rs_light'] = json.dumps(p, sort_keys=True)
    obj['openxsi_rs_matte_illuminator'] = bool(p.get('matte_shadow_illuminator', False))

    d = obj.data
    if d.users > 1:
        obj.data = d.copy()
        d = obj.data

    rev_type = {'Area': 'AREA', 'Point': 'POINT', 'Spot': 'SPOT', 'Directional': 'SUN'}
    target_type = rev_type.get(p.get('light_type', 'Spot'), 'SPOT')
    if d.type != target_type:
        d.type = target_type

    is_on = bool(p.get('on', True))
    obj.hide_render = not is_on

    if p.get('mode') == 'Temperature':
        rgb = _kelvin_to_rgb(p.get('temperature', 6500.0))
    else:
        col = p.get('color', [1.0, 1.0, 1.0])
        rgb = (float(col[0]), float(col[1]), float(col[2]))
    d.color = rgb

    unit_scale = 1.0 if target_type == 'SUN' else 1000.0
    if p.get('unit_type') in {'Radiant Power (W)', 'Radiance (W/sr/m^2)'}:
        unit_scale = (float(p.get('luminous_efficacy', 17.0)) / 17.0) * (1.0 if target_type == 'SUN' else 1000.0)
    intens = max(0.0, float(p.get('intensity', 100.0)))
    exp_val = max(-12.0, min(12.0, float(p.get('exposure', 0.0))))
    d.energy = (intens * (2.0 ** exp_val) * unit_scale) if is_on else 0.0

    aff_diff = bool(p.get('affects_diffuse', True))
    aff_spec = bool(p.get('affects_specular', True))
    obj.visible_diffuse = aff_diff
    obj.visible_glossy = aff_spec
    if hasattr(d, 'diffuse_factor'):
        d.diffuse_factor = max(0.0, float(p.get('scale_diffuse', 1.0))) if aff_diff else 0.0
    if hasattr(d, 'specular_factor'):
        d.specular_factor = max(0.0, float(p.get('scale_glossy', 1.0))) if aff_spec else 0.0
    if hasattr(d, 'transmission_factor'):
        d.transmission_factor = max(0.0, float(p.get('scale_single_scattering', 1.0)))
    if hasattr(d, 'volume_factor'):
        d.volume_factor = max(0.0, float(p.get('volume_scale', 0.0)))

    if d.type == 'AREA':
        sh = p.get('area_shape', 'Rectangle')
        d.shape = 'DISK' if sh == 'Disc' else 'RECTANGLE'
        obj.visible_camera = bool(p.get('area_visible', True))
        if hasattr(d, 'spread'):
            sp_val = max(0.005, min(1.0, float(p.get('area_spread', 1.0))))
            d.spread = math.radians(sp_val * 180.0)
        if hasattr(d, 'normalize'):
            d.normalize = bool(p.get('area_normalize', False))
    elif d.type == 'SPOT':
        cone = max(0.1, min(180.0, float(p.get('spot_cone_angle', 179.9))))
        fall = max(0.0, min(90.0, float(p.get('spot_falloff_angle', 5.0))))
        d.spot_size = math.radians(cone)
        d.spot_blend = max(0.0, min(1.0, fall / max(1.0, cone * 0.5)))

    sh_en = bool(p.get('shadow_enable', True))
    d.use_shadow = sh_en
    obj.visible_shadow = sh_en
    soft = max(0.0, float(p.get('shadow_softness', 3.0)))
    if d.type == 'SUN':
        d.angle = math.radians(min(180.0, soft))
    else:
        d.shadow_soft_size = soft

    # Keep emission node neutral so d.energy / d.color directly control output
    if d.use_nodes and d.node_tree:
        em = next((n for n in d.node_tree.nodes if n.type == 'EMISSION'), None)
        if em is not None:
            em.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
            em.inputs['Strength'].default_value = 1.0

    obj.update_tag()
    try:
        import render_preview as rp
        rp.notify_scene_changed(scene)
    except Exception:
        pass


def _close_win(win_ptr):
    win = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == win_ptr), None)
    SESSIONS.pop(win_ptr, None)
    HITS.pop(win_ptr, None)
    MODALS.discard(win_ptr)
    if win is not None:
        try:
            with bpy.context.temp_override(window=win):
                bpy.ops.wm.window_close()
        except RuntimeError:
            pass


def _draw_rs_light_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    obj = context.scene.objects.get(sess['obj_name'])
    if obj is None or obj.type != 'LIGHT':
        return

    import softimage_ppg as ppg
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    lh = p.h / p.s
    sb_w = 12
    cw = lw - sb_w
    gx, gw = 6, cw - 12
    ix, iw = gx + 8, gw - 16
    bx = ix + 122
    vw = 54
    tab = sess.get('tab', 'General')
    scroll = float(sess.get('scroll', 0.0))
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    d = get_rs_light(obj)
    lt = d.get('light_type', 'Spot')
    is_area = (lt == 'Area')
    is_spot = (lt == 'Spot')
    is_temp = (d.get('mode') == 'Temperature')
    is_rad = d.get('unit_type') in {'Radiant Power (W)', 'Radiance (W/sr/m^2)'}
    is_lin_decay = (d.get('decay_type') == 'Linear')

    p.background('Redshift_Physical_Light')
    tab_end = p.tabs(44, [('General', 'General'), ('Photon', 'Photon')], tab)
    y = tab_end + 2 - scroll
    content_top = tab_end + 2

    def _vis(yy, hh=20):
        return (yy >= content_top - 2) and (yy + hh <= lh - 22)

    def _chk(yy, key, label, val, enabled=True):
        if _vis(yy, 18):
            p.checkbox_right(ix, yy, iw, f'CHK:{key}', label, bool(val), enabled=enabled)

    def _dd(yy, key, label, val, enabled=True):
        if _vis(yy, 20):
            p.choice(ix, yy, iw, f'DD:{key}', label, str(val), box_x=bx, enabled=enabled)

    def _sld(yy, key, label, val, vmin, vmax, fmt='{:.2f}', enabled=True, x_off=0):
        if _vis(yy, 20):
            p.slider(
                ix + x_off, yy, iw - x_off, f'SLD:{key}', label, float(val), vmin, vmax,
                fmt=fmt, box_x=bx, val_w=vw, enabled=enabled,
                editing=(ek == f'SLD:{key}'), edit_text=eb,
            )

    if tab == 'General':
        _chk(y, 'on', 'On', d['on'])
        y += 19
        _chk(y, 'look_through', 'Make Look-Through-Able', d['look_through'])
        y += 20
        _dd(y, 'light_type', 'Light Type', lt)
        y += 25

        # Intensity group
        g_y = y
        if g_y + 188 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 188)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Intensity' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _dd(y, 'mode', 'Mode', d['mode'])
        y += 22
        if _vis(y, 42):
            p.rgb_color(ix, y, iw, 'Color', tuple(d['color']), key_prefix='COL', enabled=(not is_temp))
        y += 44
        _sld(y, 'temperature', 'Temperature', d['temperature'], 1667.0, 25000.0, fmt='{:.0f}', enabled=is_temp)
        y += 22
        _dd(y, 'unit_type', 'Unit Type', d['unit_type'])
        y += 22
        _sld(y, 'luminous_efficacy', 'Luminous Efficacy', d['luminous_efficacy'], 0.0, 683.0, fmt='{:.1f}', enabled=is_rad)
        y += 21
        _sld(y, 'intensity', 'Intensity Multiplier', d['intensity'], 0.0, 1000.0, fmt='{:.2f}')
        y += 21
        _sld(y, 'exposure', 'Exposure', d['exposure'], -8.0, 8.0, fmt='{:.2f}')
        y = g_y + 196

        # Ray Contribution group
        g_y = y
        if g_y + 240 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 240)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Ray Contribution' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _chk(y, 'affects_diffuse', 'Affects Diffuse', d['affects_diffuse'])
        y += 19
        _chk(y, 'affects_specular', 'Affects Specular', d['affects_specular'])
        y += 19
        _chk(y, 'matte_shadow_illuminator', 'Matte Shadow Illuminator', d['matte_shadow_illuminator'])
        y += 20
        _dd(y, 'affected_by_refraction', 'Affected By Refraction', d['affected_by_refraction'], enabled=is_area)
        y += 22
        _sld(y, 'gi_max_trace_depth', 'GI Max Trace Depth', d['gi_max_trace_depth'], 0.0, 255.0, fmt='{:.0f}')
        y += 24
        # Nested Scales group
        if y + 114 >= content_top and y <= lh - 22:
            sy0 = max(content_top, y)
            sy1 = min(lh - 22, y + 114)
            if sy1 - sy0 > 12:
                p.group(ix - 2, sy0, iw + 4, sy1 - sy0, 'Scales' if y >= content_top - 2 else '')
        sy = y + 14
        _sld(sy, 'scale_diffuse', 'Diffuse', d['scale_diffuse'], 0.0, 5.0, fmt='{:.2f}', x_off=4)
        sy += 19
        _sld(sy, 'scale_glossy', 'Glossy', d['scale_glossy'], 0.0, 5.0, fmt='{:.2f}', x_off=4)
        sy += 19
        _sld(sy, 'scale_single_scattering', 'Single Scattering', d['scale_single_scattering'], 0.0, 5.0, fmt='{:.2f}', x_off=4)
        sy += 19
        _sld(sy, 'scale_multiple_scattering', 'Multiple Scattering', d['scale_multiple_scattering'], 0.0, 5.0, fmt='{:.2f}', x_off=4)
        sy += 19
        _sld(sy, 'scale_gi', 'GI', d['scale_gi'], 0.0, 5.0, fmt='{:.2f}', x_off=4)
        y = g_y + 248

        # Decay group
        g_y = y
        if g_y + 82 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 82)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Decay' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _dd(y, 'decay_type', 'Type', d['decay_type'])
        y += 21
        _sld(y, 'falloff_start', 'Falloff Start', d['falloff_start'], 0.0, 500.0, fmt='{:.2f}', enabled=is_lin_decay)
        y += 21
        _sld(y, 'falloff_stop', 'Falloff Stop', d['falloff_stop'], 0.0, 500.0, fmt='{:.2f}', enabled=is_lin_decay)
        y = g_y + 90

        # Area group
        g_y = y
        if g_y + 152 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 152)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Area' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _dd(y, 'area_shape', 'Shape', d['area_shape'], enabled=is_area)
        y += 21
        if _vis(y, 18):
            pick_on = bool(is_area and d['area_shape'] == 'Mesh')
            p.text(ix, y + 2, 'Object', size=10.0, color=ppg.COLORS['ink'] if pick_on else ppg.COLORS['disabled'])
            p.box(bx, y, iw - (bx - ix) - 38, 17, ppg.COLORS['entry_dark'] if pick_on else ppg.COLORS['entry'])
            p.text(bx + 5, y + 2, d.get('area_object', '') or '', size=9.8, color=ppg.COLORS['entry_dark_ink'])
            if pick_on:
                p.button(ix + iw - 34, y, 34, 17, 'PICK_MESH', 'Pick')
            else:
                p.border_round(ix + iw - 34, y, 34, 17, ppg.COLORS['bg'], radius=3, border=ppg.COLORS['group_border'])
                p.text(ix + iw - 28, y + 2, 'Pick', size=9.8, color=ppg.COLORS['disabled'])
        y += 21
        _chk(y, 'area_visible', 'Visible', d['area_visible'], enabled=is_area)
        y += 19
        _chk(y, 'area_bidirectional', 'Bi-directional', d['area_bidirectional'], enabled=is_area)
        y += 19
        _chk(y, 'area_normalize', 'Normalize Intensity', d['area_normalize'], enabled=is_area)
        y += 19
        _sld(y, 'area_spread', 'Spread', d['area_spread'], 0.0, 1.0, fmt='{:.2f}', enabled=is_area)
        y += 20
        _sld(y, 'area_samples', 'Samples', d['area_samples'], 1.0, 512.0, fmt='{:.0f}', enabled=is_area)
        y = g_y + 160

        # Spot group
        g_y = y
        if g_y + 82 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 82)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Spot' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _sld(y, 'spot_cone_angle', 'Cone Angle', d['spot_cone_angle'], 0.1, 180.0, fmt='{:.2f}', enabled=is_spot)
        y += 21
        _sld(y, 'spot_falloff_angle', 'Fall-off Angle', d['spot_falloff_angle'], 0.0, 90.0, fmt='{:.2f}', enabled=is_spot)
        y += 21
        _sld(y, 'spot_falloff_curve', 'Fall-off Curve', d['spot_falloff_curve'], 0.01, 10.0, fmt='{:.2f}', enabled=is_spot)
        y = g_y + 90

        # Shadow group
        g_y = y
        if g_y + 122 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 122)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Shadow' if g_y >= content_top - 2 else '')
        y = g_y + 16
        sh_on = bool(d['shadow_enable'])
        _chk(y, 'shadow_enable', 'Enable', sh_on)
        y += 20
        _sld(y, 'shadow_transparency', 'Transparency', d['shadow_transparency'], 0.0, 1.0, fmt='{:.2f}', enabled=sh_on)
        y += 21
        _sld(y, 'shadow_softness', 'Softness', d['shadow_softness'], 0.0, 25.0, fmt='{:.2f}', enabled=sh_on)
        y += 21
        _sld(y, 'shadow_samples', 'Samples', d['shadow_samples'], 1.0, 256.0, fmt='{:.0f}', enabled=sh_on)
        y += 20
        _chk(y, 'shadow_affects_gobo', 'Softness Affects Gobo', d['shadow_affects_gobo'], enabled=sh_on)
        y = g_y + 130

        # Volume group
        g_y = y
        if g_y + 62 >= content_top and g_y <= lh - 22:
            gy0 = max(content_top, g_y)
            gy1 = min(lh - 22, g_y + 62)
            if gy1 - gy0 > 12:
                p.group(gx, gy0, gw, gy1 - gy0, 'Volume' if g_y >= content_top - 2 else '')
        y = g_y + 16
        _sld(y, 'volume_scale', 'Contribution Scale', d['volume_scale'], 0.0, 5.0, fmt='{:.2f}')
        y += 21
        _sld(y, 'volume_samples', 'Samples', d['volume_samples'], 1.0, 256.0, fmt='{:.0f}')
        y = g_y + 72

    else:
        # Photon tab
        g_y = y
        if _vis(g_y, 82):
            p.group(gx, g_y, gw, 82, 'Caustics')
        y = g_y + 16
        c_on = bool(d['emit_caustic_photons'])
        _chk(y, 'emit_caustic_photons', 'Emit Caustic Photons', c_on)
        y += 20
        _sld(y, 'caustic_intensity', 'Intensity Multiplier', d['caustic_intensity'], 0.0, 10.0, fmt='{:.2f}', enabled=c_on)
        y += 21
        _sld(y, 'caustic_photons', 'Number of Photons', d['caustic_photons'], 0.0, 1000000.0, fmt='{:.0f}', enabled=c_on)
        y = g_y + 92

        g_y = y
        if _vis(g_y, 82):
            p.group(gx, g_y, gw, 82, 'GI')
        y = g_y + 16
        g_on = bool(d['emit_gi_photons'])
        _chk(y, 'emit_gi_photons', 'Emit GI Photons', g_on)
        y += 20
        _sld(y, 'gi_intensity', 'Intensity Multiplier', d['gi_intensity'], 0.0, 10.0, fmt='{:.2f}', enabled=g_on)
        y += 21
        _sld(y, 'gi_photons', 'Number of Photons', d['gi_photons'], 0.0, 1000000.0, fmt='{:.0f}', enabled=g_on)
        y = g_y + 92

        g_y = y
        if _vis(g_y, 60):
            p.group(gx, g_y, gw, 60, 'Legacy')
        y = g_y + 16
        _chk(y, 'legacy_non_area_intensity', 'Non-Area Light Intensity', d['legacy_non_area_intensity'])
        y += 20
        _chk(y, 'legacy_soft_shadow', 'Soft Shadow Technique', d['legacy_soft_shadow'])
        y = g_y + 72

    total_h = (y + scroll) - content_top + 10
    view_h = max(60.0, (lh - 22) - content_top)
    max_scroll = max(0.0, total_h - view_h)
    sess['max_scroll'] = max_scroll
    if scroll > max_scroll:
        sess['scroll'] = max_scroll

    # Vertical scrollbar
    sb_x = lw - sb_w
    p.box(sb_x, content_top, sb_w, view_h, (0.64, 0.64, 0.64, 1.0))
    p.box(sb_x, content_top, 1, view_h, ppg.COLORS['rule'])
    if max_scroll > 1.0:
        thumb_h = max(24.0, view_h * (view_h / max(view_h, total_h)))
        thumb_y = content_top + (view_h - thumb_h) * (sess['scroll'] / max_scroll)
        p.border_round(sb_x + 2, thumb_y, sb_w - 4, thumb_h, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
        p.hits.append(('SCROLLBAR', 'SB', sb_x - 2, content_top, lw, content_top + view_h, (content_top, view_h, thumb_y, thumb_h, max_scroll)))

    # Fixed footer bar
    p.box(0, lh - 22, lw, 22, ppg.COLORS['toolbar'])
    p.box(0, lh - 22, lw, 1, ppg.COLORS['rule'])
    p.text(8, lh - 17, f'{obj.name}  ({lt}, {obj.data.energy:.0f} W)', size=9.4, color=ppg.COLORS['muted'])

    # Dropdown popup overlay (on top of everything)
    pop = sess.get('popup')
    if pop:
        pkey, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        if py + ph > lh - 24:
            py = max(content_top, lh - 24 - ph)
        p.border_round(px, py, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        for idx, opt in enumerate(opts):
            oy = py + 2 + idx * 19
            if opt == d.get(pkey):
                p.box(px + 2, oy, pw - 4, 18, ppg.COLORS['tab_active'])
                p.text(px + 6, oy + 2, opt, size=10.0, color=ppg.COLORS['ink'], bold=True)
            else:
                p.text(px + 6, oy + 2, opt, size=10.0, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pkey}:{opt}', px, oy, px + pw, oy + 19, (pkey, opt)))

    HITS[wptr] = p


_DD_OPTIONS = {
    'light_type': LIGHT_TYPES,
    'mode': COLOR_MODES,
    'unit_type': UNIT_TYPES,
    'affected_by_refraction': REFR_MODES,
    'decay_type': DECAY_TYPES,
    'area_shape': AREA_SHAPES,
}

_INT_KEYS = {'gi_max_trace_depth', 'area_samples', 'shadow_samples', 'volume_samples', 'caustic_photons', 'gi_photons'}


class OPENXSI_OT_rs_light_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_light_ppg_modal'
    bl_label = 'Redshift Physical Light Interaction'
    bl_options = {'INTERNAL'}

    def invoke(self, context, _event):
        self.win_ptr = context.window.as_pointer()
        if self.win_ptr in MODALS:
            return {'CANCELLED'}
        MODALS.add(self.win_ptr)
        self.drag = None
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self.win_ptr), None)
        sess = SESSIONS.get(self.win_ptr)
        if win is None or sess is None or not win.screen or not win.screen.get(PPG_FLAG):
            import softimage_ppg as ppg
            ppg.clear_pointer_state(self.win_ptr)
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]
        obj = context.scene.objects.get(sess['obj_name'])
        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        def _commit_edit():
            ek_c = sess.get('edit_key')
            eb_c = (sess.get('edit_buf') or '').strip()
            bounds = sess.pop('edit_bounds', None)
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if ek_c and ek_c.startswith('SLD:') and eb_c and obj:
                try:
                    v = float(eb_c)
                    pk = ek_c[4:]
                    if pk in {'intensity', 'exposure', 'shadow_softness', 'temperature', 'luminous_efficacy', 'falloff_start', 'falloff_stop'}:
                        # Allow unclamped positive typing where sensible (only clamp hard physical bounds)
                        if pk == 'spot_cone_angle':
                            v = max(0.1, min(180.0, v))
                        elif pk == 'temperature':
                            v = max(1667.0, min(25000.0, v))
                        elif pk != 'exposure':
                            v = max(0.0, v)
                    elif bounds:
                        v = max(bounds[0], min(bounds[1], v))
                    d_c = get_rs_light(obj)
                    d_c[pk] = int(round(v)) if pk in _INT_KEYS else round(v, 4)
                    apply_rs_light(context.scene, obj, d_c)
                except ValueError:
                    pass

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and not sess.get('popup'):
            delta = -34.0 if event.type == 'WHEELUPMOUSE' else 34.0
            sess['scroll'] = max(0.0, min(float(sess.get('max_scroll', 0.0)), float(sess.get('scroll', 0.0)) + delta))
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if self.drag:
            kind_d, key_d, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    if kind_d == 'SCROLL':
                        ly = (p.h - event.mouse_region_y) / p.s
                        t = max(0.0, min(1.0, (ly - vmin - x0) / max(1.0, x1)))
                        sess['scroll'] = t * vmax
                        area.tag_redraw()
                    elif obj:
                        t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                        val = vmin + t * (vmax - vmin)
                        d_c = get_rs_light(obj)
                        if kind_d == 'COL':
                            import softimage_ppg as ppg
                            ch_i = {'R': 0, 'G': 1, 'B': 2}[key_d]
                            d_c['color'] = [round(c_v, 4) for c_v in ppg.apply_color_channel(d_c['color'], 'COL', ch_i, val)]
                        else:
                            d_c[key_d] = int(round(val)) if key_d in _INT_KEYS else round(val, 3)
                        apply_rs_light(context.scene, obj, d_c)
                        area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit()
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'ESC':
                sess['edit_key'] = None
                sess['edit_buf'] = ''
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'BACK_SPACE':
                sess['edit_buf'] = sess.get('edit_buf', '')[:-1]
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.unicode and ord(event.unicode) >= 32:
                sess['edit_buf'] = sess.get('edit_buf', '') + event.unicode
                area.tag_redraw()
                return {'RUNNING_MODAL'}

        if event.type == 'ESC' and event.value == 'PRESS' and sess.get('popup'):
            sess['popup'] = None
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit or not obj:
                if sess.get('popup'):
                    sess['popup'] = None
                    area.tag_redraw()
                if sess.get('edit_key'):
                    _commit_edit()
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'SLIDER_VAL' and key == sess['edit_key']):
                _commit_edit()
            if kind == 'POP_OPT':
                pkey, opt_val = meta
                d_c = get_rs_light(obj)
                d_c[pkey] = opt_val
                apply_rs_light(context.scene, obj, d_c)
                sess['popup'] = None
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if sess.get('popup'):
                sess['popup'] = None
            if kind == 'SCROLLBAR':
                c_top, v_h, th_y, th_h, m_scr = meta
                ly = (p.h - event.mouse_region_y) / p.s
                track_span = max(1.0, v_h - th_h)
                if th_y <= ly <= th_y + th_h:
                    grab_off = ly - th_y
                else:
                    grab_off = th_h * 0.5
                    t = max(0.0, min(1.0, (ly - grab_off - c_top) / track_span))
                    sess['scroll'] = t * m_scr
                self.drag = ('SCROLL', None, c_top, track_span, grab_off, m_scr)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if kind == 'TAB':
                sess['tab'] = key
                sess['scroll'] = 0.0
            elif kind == 'CHECK' and key.startswith('CHK:'):
                pk = key[4:]
                d_c = get_rs_light(obj)
                d_c[pk] = not bool(d_c.get(pk, False))
                apply_rs_light(context.scene, obj, d_c)
            elif kind == 'CHOICE' and key.startswith('DD:'):
                pk = key[3:]
                opts = _DD_OPTIONS.get(pk)
                if opts:
                    sess['popup'] = (pk, x0, y1 + 1, max(120, x1 - x0), opts)
            elif kind == 'SLIDER_VAL' and key.startswith('SLD:'):
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER':
                if key.startswith('COL_'):
                    import softimage_ppg as ppg
                    ch = key[4:]
                    vmin, vmax = meta
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    d_c = get_rs_light(obj)
                    ch_i = {'R': 0, 'G': 1, 'B': 2}[ch]
                    d_c['color'] = [round(c_v, 4) for c_v in ppg.apply_color_channel(d_c['color'], 'COL', ch_i, vmin + t * (vmax - vmin))]
                    apply_rs_light(context.scene, obj, d_c)
                    self.drag = ('COL', ch, x0, x1, vmin, vmax)
                elif key.startswith('SLD:'):
                    pk = key[4:]
                    vmin, vmax = meta
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    val = vmin + t * (vmax - vmin)
                    d_c = get_rs_light(obj)
                    d_c[pk] = int(round(val)) if pk in _INT_KEYS else round(val, 3)
                    apply_rs_light(context.scene, obj, d_c)
                    self.drag = ('SLD', pk, x0, x1, vmin, vmax)
            elif kind == 'BTN' and key == 'PICK_MESH':
                meshes = [o.name for o in context.scene.objects if o.type == 'MESH' and not o.hide_render]
                if meshes:
                    d_c = get_rs_light(obj)
                    cur_m = d_c.get('area_object', '')
                    d_c['area_object'] = meshes[(meshes.index(cur_m) + 1) % len(meshes)] if cur_m in meshes else meshes[0]
                    apply_rs_light(context.scene, obj, d_c)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_rs_light_ppg(context, obj=None):
    import softimage_ppg as ppg
    obj = obj or context.view_layer.objects.active
    if obj is None or obj.type != 'LIGHT':
        return {'CANCELLED'}
    if not obj.get('openxsi_rs_light'):
        d0 = get_rs_light(obj)
        obj['openxsi_rs_light'] = json.dumps(d0, sort_keys=True)
    full_title = f'Scene_Root : {obj.name}'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 338, 760)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'obj_name': obj.name,
        'tab': 'General',
        'scroll': 0.0,
        'max_scroll': 0.0,
        'popup': None,
        'edit_key': None,
        'edit_buf': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_light_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_light_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_light_ppg'
    bl_label = 'Redshift Physical Light'

    object_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        obj = context.scene.objects.get(self.object_name) if self.object_name else context.view_layer.objects.active
        return open_rs_light_ppg(context, obj)


CLASSES = (
    OPENXSI_OT_rs_light_ppg_modal,
    OPENXSI_OT_redshift_light_ppg,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_rs_light_ppg, (), 'WINDOW', 'POST_PIXEL')


def unregister():
    global DRAW_HANDLE
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    SESSIONS.clear()
    HITS.clear()
    MODALS.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
