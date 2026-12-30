"""Compact Softimage 2015 Phong/Lambert/Blinn Material PPG with RGB/HLS/HSV 3-way toggle."""
import bpy, blf, sys, json, math, colorsys
from pathlib import Path
import phong_material as shader
from ppg_canvas import COLORS

ACTIVE = {}
HANDLE = None
COLOR_MODELS = ('RGB', 'HLS', 'HSV')


def target(op):
    mat = next((m for m in bpy.data.materials if str(m.as_pointer()) == op.material_pointer), None)
    node = next((n for n in mat.node_tree.nodes if str(n.as_pointer()) == op.node_pointer), None) if mat and mat.node_tree else None
    return mat, node


def _default_color_model():
    try:
        return __import__('softimage_ppg').DEFAULT_COLOR_MODEL
    except Exception:
        return 'RGB'


def color_mode(op, key):
    return getattr(op, 'color_modes', {}).get(key, _default_color_model())


def cycle_color_mode(op, key):
    modes = getattr(op, 'color_modes', None)
    if modes is None:
        op.color_modes = {}
        modes = op.color_modes
    cur = modes.get(key, _default_color_model())
    nxt = COLOR_MODELS[(COLOR_MODELS.index(cur) + 1) % len(COLOR_MODELS)]
    modes[key] = nxt
    return nxt


def rgb_to_model(op, key, rgb, mode):
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    cache = getattr(op, 'color_hue_cache', None)
    if cache is None:
        op.color_hue_cache = {}
        cache = op.color_hue_cache
    if mode == 'HLS':
        rc, gc, bc = max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b))
        h, l, s = colorsys.rgb_to_hls(rc, gc, bc)
        if s > 1e-6 and 1e-6 < l < 1.0 - 1e-6:
            cache[key] = (h, s)
        elif key in cache:
            h = cache[key][0]
            if l <= 1e-6 or l >= 1.0 - 1e-6:
                s = cache[key][1]
        return [h * 360.0, l, s], ('H', 'L', 'S'), ((0.0, 360.0), (0.0, 1.0), (0.0, 1.0))
    if mode == 'HSV':
        rc, gc, bc = max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b))
        h, s, v = colorsys.rgb_to_hsv(rc, gc, bc)
        if s > 1e-6 and v > 1e-6:
            cache[key] = (h, s)
        elif key in cache:
            h = cache[key][0]
            if v <= 1e-6:
                s = cache[key][1]
        return [h * 360.0, s, v], ('H', 'S', 'V'), ((0.0, 360.0), (0.0, 1.0), (0.0, 1.0))
    return [r, g, b], ('R', 'G', 'B'), ((0.0, 1.0), (0.0, 1.0), (0.0, 1.0))


def model_to_rgb(op, key, vals, mode):
    c0, c1, c2 = float(vals[0]), float(vals[1]), float(vals[2])
    cache = getattr(op, 'color_hue_cache', None)
    if cache is None:
        op.color_hue_cache = {}
        cache = op.color_hue_cache
    if mode == 'HLS':
        h = (c0 % 360.0) / 360.0
        l = max(0.0, min(1.0, c1))
        s = max(0.0, min(1.0, c2))
        cache[key] = (h, s)
        return list(colorsys.hls_to_rgb(h, l, s))
    if mode == 'HSV':
        h = (c0 % 360.0) / 360.0
        s = max(0.0, min(1.0, c1))
        v = max(0.0, min(1.0, c2))
        cache[key] = (h, s)
        return list(colorsys.hsv_to_rgb(h, s, v))
    return [c0, c1, c2]


def gradient_sample(vals, mode, channel, frac):
    f = max(0.0, min(1.0, float(frac)))
    if mode == 'HLS':
        hn = (vals[0] % 360.0) / 360.0
        lv = max(0.0, min(1.0, vals[1]))
        sv = max(0.0, min(1.0, vals[2]))
        if channel == 0:
            r, g, b = colorsys.hls_to_rgb(f, 0.5, 1.0)
        elif channel == 1:
            r, g, b = colorsys.hls_to_rgb(hn, f, sv)
        else:
            r, g, b = colorsys.hls_to_rgb(hn, max(0.08, min(0.92, lv)), f)
        return (r, g, b, 1.0)
    if mode == 'HSV':
        hn = (vals[0] % 360.0) / 360.0
        sv = max(0.0, min(1.0, vals[1]))
        vv = max(0.0, min(1.0, vals[2]))
        if channel == 0:
            r, g, b = colorsys.hsv_to_rgb(f, 1.0, 1.0)
        elif channel == 1:
            r, g, b = colorsys.hsv_to_rgb(hn, f, max(0.15, vv))
        else:
            r, g, b = colorsys.hsv_to_rgb(hn, sv, f)
        return (r, g, b, 1.0)
    col = [max(0.0, min(1.0, float(vals[0]))), max(0.0, min(1.0, float(vals[1]))), max(0.0, min(1.0, float(vals[2])))]
    col[channel] = f
    return (col[0], col[1], col[2], 1.0)


def rows(op):
    out = [('toolbar', '', 0, 24), ('section', '', 26, 18), ('tabs', '', 45, 36), ('name', '', 85, 19)]
    y = 108
    if op.collapsed:
        return out
    for title, keys in shader.PAGES[op.page][1]:
        start = y
        y += 18
        for key in keys:
            kind = shader.FIELDS[key][1]
            height = 52 if kind == 'COLOR' else 18 if kind == 'BOOL' else 22
            out.append((kind, key, y, height))
            y += height
        out.append(('group', title, start, y - start + 6))
        y += 16
    return out


def dimensions(op):
    return 326, max(390, max(y + h for kind, key, y, h in rows(op)) + 10)


def scale(c, op):
    w, h = dimensions(op)
    return max(.5, min(c.region.width / w, c.region.height / h))


def editable(mat, node, key):
    s = shader.socket(node, key) if node else None
    return bool(mat and not mat.library and not mat.node_tree.library and s and not s.is_linked)


def snapshot(op):
    mat, node = target(op)
    return (node.name, node.label, {k: shader.value(node, k) for k in shader.FIELDS if editable(mat, node, k)}, mat.name)


def restore(op, snap):
    mat, node = target(op)
    node.name = snap[0]
    node.label = snap[1]
    mat.name = snap[3]
    for key, value in snap[2].items():
        shader.set_value(mat, node, key, value)


def apply(op, key, value, channel=-1, remember=True):
    mat, node = target(op)
    if not mat or not node or mat.library or mat.node_tree.library:
        raise ValueError('Shader is missing or read-only')
    before = snapshot(op)
    if key == 'name':
        if not str(value).strip():
            raise ValueError('Name must not be empty')
        node.name = str(value)
        if node.get('openxsi_phong'):
            node.label = node.name
    else:
        if not editable(mat, node, key):
            raise ValueError('This control is connected or unavailable on this shader')
        if channel >= 0:
            color = list(shader.value(node, key))
            mode = color_mode(op, key)
            if mode == 'RGB':
                color[channel] = float(value)
            else:
                vals, _lbls, ranges = rgb_to_model(op, key, color, mode)
                lo, hi = ranges[channel]
                vals[channel] = max(lo, min(hi, float(value)))
                rgb_new = model_to_rgb(op, key, vals, mode)
                color[0], color[1], color[2] = rgb_new[0], rgb_new[1], rgb_new[2]
            value = color
        shader.set_value(mat, node, key, value)
    if remember:
        op.history.append(before)
    op.error = ''
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def keyframe(op, key):
    mat, node = target(op)
    s = shader.socket(node, key)
    if not editable(mat, node, key):
        raise ValueError('Cannot key a connected or unavailable control')
    s.keyframe_insert(data_path='default_value', group=node.name)


def indicator(mat, node, key, frame):
    s = shader.socket(node, key)
    if not s:
        return (.65, .65, .65, 1)
    path = s.path_from_id('default_value')
    curves = [f for f in __import__('sphere_window').curves(mat.node_tree) if f.data_path == path]
    if any(abs(k.co.x - frame) < 1e-4 for f in curves for k in f.keyframe_points):
        return (.76, .52, .48, 1)
    return (.60, .74, .55, 1)


def action(op, name):
    mat, node = target(op)
    if name == 'key':
        for kind, key, y, h in rows(op):
            if kind in {'BOOL', 'FLOAT', 'COLOR'} and editable(mat, node, key):
                keyframe(op, key)
    elif name in {'previous', 'next'}:
        curves = __import__('sphere_window').curves(mat.node_tree)
        times = sorted({round(k.co.x) for f in curves for k in f.keyframe_points})
        frame = bpy.context.scene.frame_current
        choices = [t for t in times if t < frame] if name == 'previous' else [t for t in times if t > frame]
        if choices:
            bpy.context.scene.frame_set(choices[-1] if name == 'previous' else choices[0])
    elif name == 'revert':
        if op.history:
            restore(op, op.history.pop())
    elif name == 'presets':
        bpy.ops.wm.call_menu(name='OPENXSI_MT_material_presets')
    elif name in {'up', 'back', 'forward'}:
        op.overview = not op.overview
    elif name == 'help':
        __import__('openxsi_docs').open_help('material-manager', context=bpy.context)


def draw():
    c = bpy.context
    op = ACTIVE.get(c.window.as_pointer())
    if not op or not c.screen.get('openxsi_material_window') or c.region.type != 'WINDOW':
        return
    mat, node = target(op)
    if not node:
        return
    import xsi_layout as ui, ppg_icons
    s = scale(c, op)
    h = c.region.height
    rect, rounded, polygon = ui.gpu_shapes()

    def r(x, y, w, hh, col):
        rect(x * s, h - (y + hh) * s, (x + w) * s, h - y * s, col)

    def text(x, y, t, size=11, col=None, bold=False):
        f = ui.FONT_BOLD if bold else ui.FONT
        blf.size(f, size * s)
        blf.color(f, *(col or COLORS['ink']))
        blf.position(f, x * s, h - (y + size) * s, 0)
        blf.draw(f, str(t))

    def border(x, y, w, hh, col):
        rounded(x * s, h - (y + hh) * s, (x + w) * s, h - y * s, 4 * s, COLORS['line'])
        rounded((x + 1) * s, h - (y + hh - 1) * s, (x + w - 1) * s, h - (y + 1) * s, 3 * s, col)

    r(0, 0, c.region.width / s, c.region.height / s, COLORS['background'])
    # Draw group borders before their contents.
    for kind, key, y, hh in rows(op):
        if kind != 'group':
            continue
        for x, yy, w, ht in [(8, y + 7, 310, 1), (8, y + 7, 1, hh - 7), (317, y + 7, 1, hh - 7), (8, y + hh, 310, 1)]:
            r(x, yy, w, ht, (.48, .48, .48, 1))
        r(12, y, len(key) * 6 + 6, 15, COLORS['background'])
        text(13, y, key, bold=True)
    for kind, key, y, hh in rows(op):
        if kind == 'toolbar':
            ppg_icons.draw(r, polygon, s, h, border, COLORS)
            continue
        if kind == 'section':
            r(3, y - 2, 318, 1, COLORS['line'])
            pts = [(4, y + 2), (10, y + 2), (7, y + 6)] if not op.collapsed else [(4, y), (4, y + 7), (9, y + 3)]
            polygon([(a * s, h - b * s) for a, b in pts], COLORS['ink'])
            text(14, y - 1, mat.name if op.overview else node.name, bold=True)
            border(304, y - 1, 14, 14, (.76, .76, .76, 1))
            text(308, y, '?', 10, col=(.25, .25, .25, 1), bold=True)
            continue
        if kind == 'tabs':
            for i, (x, yy, w, label) in enumerate([(4, y, 79, 'Illumination'), (84, y, 235, 'Transparency / Reflection'), (4, y + 18, 315, 'Indirect Illumination')]):
                r(x - 1, yy - 1, w, 18, (.76, .76, .76, 1) if op.page == i else (.69, .69, .69, 1))
                text(x, yy, label, bold=True)
            continue
        if kind == 'name':
            text(5, y + 2, 'Name')
            border(73, y, 246, 19, (.21, .20, .20, 1))
            text(78, y + 2, op.buffer if op.edit == ('name', -1) else mat.name if op.overview else node.name, col=(.92, .92, .92, 1))
            continue
        if op.overview:
            if kind == 'BOOL' and key in {'diffuse_inuse', 'refract_inuse', 'translucent_inuse'}:
                text(15, y, 'Shader: ' + node.name)
            continue
        if kind not in {'BOOL', 'FLOAT', 'COLOR'}:
            continue
        enabled = editable(mat, node, key)
        value = shader.value(node, key)
        ink = COLORS['ink'] if enabled else (.43, .43, .43, 1)
        r(18, y + 6, 8, 8, COLORS['line'])
        r(19, y + 7, 6, 6, indicator(mat, node, key, c.scene.frame_current) if enabled else (.65, .65, .65, 1))
        if key == 'shiny':
            text(31, y - 1, 'Specular', 10, col=ink)
            text(31, y + 9, 'Decay', 10, col=ink)
        else:
            text(31, y + 3, shader.FIELDS[key][0], col=ink)
        if kind == 'BOOL':
            for x in range(82, 273, 6):
                r(x, y + 12, 2, 1, (.49, .49, .49, 1))
            border(277, y + 3, 13, 13, (.77, .77, .77, 1))
            if value:
                polygon([((277 + a) * s, h - (y + 3 + b) * s) for a, b in [(2, 6), (4, 8), (10, 2), (11, 3), (4, 10), (1, 7)]], COLORS['ink'])
        elif kind == 'FLOAT':
            border(101, y + 1, 187, 18, COLORS['slider'])
            r(102, y + 2, 57, 16, COLORS['entry'])
            r(160, y + 2, 1, 16, COLORS['line'])
            v = float(value or 0)
            fraction = min(1, max(0, v / (100 if key == 'shiny' else 2 if key == 'index_of_refraction' else 1)))
            r(161 + fraction * 121, y + 2, 3, 16, (.3, .3, .3, 1))
            text(106, y + 2, op.buffer if op.edit == (key, -1) else format(v, '.6g') if value is not None else '—', col=ink)
        else:
            color = list(value) if value is not None else [.5, .5, .5, 1]
            mode = color_mode(op, key)
            vals, ch_labels, ranges = rgb_to_model(op, key, color, mode)
            border(104, y + 5, 22, 23, (max(0.0, min(1.0, color[0])), max(0.0, min(1.0, color[1])), max(0.0, min(1.0, color[2])), 1.0))
            # Softimage 3-way RGB / HLS / HSV toggle button beneath the swatch
            is_hov = (getattr(op, 'hover_mode_key', None) == key)
            border(103, y + 29, 24, 14, (.84, .84, .84, 1) if is_hov else (.74, .74, .74, 1))
            text(105, y + 30, mode, 8.5, col=COLORS['ink'], bold=True)
            for channel in range(3):
                label = ch_labels[channel]
                vmin, vmax = ranges[channel]
                yy = y + channel * 14
                r(141, yy, 147, 14, (.2, .19, .19, 1))
                text(130, yy, label, 10, col=ink)
                if op.edit == (key, channel):
                    val_str = op.buffer
                elif value is not None:
                    val_str = format(vals[channel], '.1f') if vmax > 1.5 else format(vals[channel], '.3f')
                else:
                    val_str = '—'
                text(145, yy, val_str, 10, col=(.94, .94, .94, 1))
                for i in range(54):
                    r(183 + i * 1.94, yy + 1, 2, 12, gradient_sample(vals, mode, channel, i / 53.0))
                span = max(1e-6, vmax - vmin)
                xx = 183 + max(0.0, min(1.0, (vals[channel] - vmin) / span)) * 103
                polygon([(xx * s, h - (yy + 9) * s), ((xx - 3) * s, h - (yy + 13) * s), ((xx + 3) * s, h - (yy + 13) * s)], COLORS['ink'])
            if not enabled:
                text(105, y + 43, 'connected' if shader.socket(node, key) else 'unavailable', 8, col=ink)
        border(300, y + 3, 12, 13, (.73, .73, .73, 1))
        polygon([((306 + math.cos(i * math.pi / 8) * 4) * s, h - (y + 9 + math.sin(i * math.pi / 8) * 4) * s) for i in range(16)], (.40, .40, .40, 1))
        r(303, y + 8, 6, 2, (.82, .82, .82, 1))
        r(305, y + 6, 2, 6, (.82, .82, .82, 1))
    if op.error:
        text(5, dimensions(op)[1] - 12, op.error[:59], 9, (.5, .1, .1, 1))
    import material_color_popup
    material_color_popup.draw(op, r, text, border, polygon, s, h)


class MaterialCanvas(bpy.types.Operator):
    bl_idname = 'openxsi.material_canvas'
    bl_label = 'Material Properties'
    material_pointer: bpy.props.StringProperty()
    node_pointer: bpy.props.StringProperty()
    object_name: bpy.props.StringProperty()

    def invoke(self, c, event):
        self.page = 0
        self.edit = None
        self.buffer = ''
        self.selected = False
        self.drag = None
        self.history = []
        self.collapsed = False
        self.overview = False
        self.error = ''
        self.color_key = 'diffuse'
        self.color_modes = {}
        self.color_hue_cache = {}
        self.hover_mode_key = None
        self.picker = None
        self.window = c.window
        self.area = c.area
        ACTIVE[c.window.as_pointer()] = self
        c.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def commit(self):
        if self.edit:
            try:
                key, channel = self.edit
                if self.overview and key == 'name':
                    mat, node = target(self)
                    if not self.buffer.strip():
                        raise ValueError('Name must not be empty')
                    if mat.library:
                        raise ValueError('Material is read-only')
                    self.history.append(snapshot(self))
                    mat.name = self.buffer
                else:
                    apply(self, key, self.buffer if key == 'name' else float(self.buffer), channel)
                self.edit = None
            except (ValueError, OverflowError) as e:
                self.error = str(e)
                return False
        return True

    def modal(self, c, event):
        if c.window != self.window or c.area != self.area:
            return {'PASS_THROUGH'}
        mat, node = target(self)
        if not node:
            ACTIVE.pop(c.window.as_pointer(), None)
            return {'CANCELLED'}
        s = scale(c, self)
        x = event.mouse_region_x / s
        y = (c.region.height - event.mouse_region_y) / s
        if event.type == 'MOUSEMOVE' and not self.drag and not self.picker:
            hov = None
            for kind_h, key_h, yy_h, hh_h in rows(self):
                if kind_h == 'COLOR' and 103 <= x <= 127 and yy_h + 29 <= y <= yy_h + 43:
                    hov = key_h
                    break
            if hov != self.hover_mode_key:
                self.hover_mode_key = hov
                self.area.tag_redraw()
        else:
            self.area.tag_redraw()
        import material_color_popup
        try:
            if material_color_popup.event(self, c, event, x, y):
                return {'RUNNING_MODAL'}
        except (ValueError, RuntimeError) as e:
            self.error = str(e)
            material_color_popup.close(self)
            return {'RUNNING_MODAL'}
        if event.type == 'ESC' and event.value == 'PRESS':
            if self.drag:
                restore(self, self.drag[3])
                self.history = self.history[:self.drag[4]]
            self.drag = None
            self.edit = None
            self.error = ''
            return {'RUNNING_MODAL'}
        if event.ctrl and event.type == 'Z' and event.value == 'PRESS' and not self.edit:
            if self.history:
                restore(self, self.history.pop())
            return {'RUNNING_MODAL'}
        if self.edit and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER', 'TAB'}:
                self.commit()
                return {'RUNNING_MODAL'}
            if event.ctrl and event.type == 'A':
                self.selected = True
            elif event.type == 'BACK_SPACE':
                self.buffer = '' if self.selected else self.buffer[:-1]
                self.selected = False
            elif event.type == 'DEL':
                self.buffer = ''
                self.selected = False
            elif event.unicode:
                self.buffer = ('' if self.selected else self.buffer) + event.unicode
                self.selected = False
            if event.type not in {'LEFTMOUSE', 'RIGHTMOUSE', 'MOUSEMOVE'}:
                return {'RUNNING_MODAL'}
        if self.drag:
            key, channel, row_y, before, count = self.drag
            if event.type == 'MOUSEMOVE':
                frac = max(0.0, min(1.0, (x - (183 if channel >= 0 else 161)) / (104 if channel >= 0 else 125)))
                if channel >= 0:
                    mode = color_mode(self, key)
                    v = frac * 360.0 if (mode in {'HLS', 'HSV'} and channel == 0) else frac
                else:
                    v = frac * (100 if key == 'shiny' else 2 if key == 'index_of_refraction' else 1)
                try:
                    apply(self, key, v, channel, False)
                except ValueError as e:
                    self.error = str(e)
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            if not self.commit():
                return {'RUNNING_MODAL'}
            hit = next(((kind, key, yy) for kind, key, yy, hh in rows(self) if kind != 'group' and yy <= y < yy + hh), None)
            if not hit:
                return {'RUNNING_MODAL'}
            kind, key, yy = hit
            try:
                if kind == 'toolbar':
                    import ppg_icons
                    for xx, name in ppg_icons.BUTTONS:
                        if xx <= x < xx + 16:
                            action(self, name)
                            break
                elif kind == 'section':
                    if x >= 300:
                        action(self, 'help')
                    else:
                        self.collapsed = not self.collapsed
                elif kind == 'tabs':
                    self.page = 2 if y >= 63 else 0 if x < 84 else 1
                    self.overview = False
                elif kind == 'name' and x >= 73:
                    self.edit = ('name', -1)
                    self.buffer = mat.name if self.overview else node.name
                    self.selected = True
                elif not self.overview and kind in {'BOOL', 'FLOAT', 'COLOR'}:
                    # Allow cycling RGB / HLS / HSV even on read-only/connected swatches for inspection
                    if kind == 'COLOR' and 103 <= x <= 127 and yy + 29 <= y <= yy + 43:
                        cycle_color_mode(self, key)
                        self.area.tag_redraw()
                        return {'RUNNING_MODAL'}
                    if not editable(mat, node, key):
                        raise ValueError('Control is connected, read-only or unavailable')
                    if x < 28:
                        keyframe(self, key)
                    elif x >= 298:
                        before = {w.as_pointer() for w in c.window_manager.windows}
                        bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
                        w = next(w for w in c.window_manager.windows if w.as_pointer() not in before)
                        a = w.screen.areas[0]
                        a.type = 'NODE_EDITOR'
                        a.spaces.active.tree_type = 'ShaderNodeTree'
                        a.spaces.active.shader_type = 'OBJECT'
                        a.spaces.active.pin = True
                        a.spaces.active.node_tree = mat.node_tree
                    elif kind == 'BOOL' and x >= 270:
                        apply(self, key, not shader.value(node, key))
                    elif kind == 'COLOR' and x >= 141:
                        ch = min(2, int((y - yy) / 14))
                        mode = color_mode(self, key)
                        if x >= 183:
                            frac = max(0.0, min(1.0, (x - 183) / 104))
                            v = frac * 360.0 if (mode in {'HLS', 'HSV'} and ch == 0) else frac
                            self.drag = (key, ch, yy, snapshot(self), len(self.history))
                            self.history.append(snapshot(self))
                            apply(self, key, v, ch, False)
                        else:
                            vals, _lbls, _rng = rgb_to_model(self, key, shader.value(node, key), mode)
                            self.edit = (key, ch)
                            self.buffer = format(vals[ch], '.6g')
                            self.selected = True
                    elif kind == 'COLOR' and 104 <= x <= 128 and y < yy + 29:
                        self.color_key = key
                        material_color_popup.open_popup(self, 104, yy + 28)
                    elif kind == 'FLOAT' and x >= 101:
                        if x >= 161:
                            self.drag = (key, -1, yy, snapshot(self), len(self.history))
                            self.history.append(snapshot(self))
                            apply(self, key, max(0, min(1, (x - 161) / 125)) * (100 if key == 'shiny' else 2 if key == 'index_of_refraction' else 1), remember=False)
                        else:
                            self.edit = (key, -1)
                            self.buffer = format(shader.value(node, key), '.6g')
                            self.selected = True
            except (ValueError, RuntimeError) as e:
                self.error = str(e)
            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}


class ColorPanel(bpy.types.Panel):
    bl_idname = 'OPENXSI_PT_material_color'
    bl_label = 'Color'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'

    def draw(self, c):
        op = ACTIVE.get(c.window.as_pointer())
        if not op:
            return
        mat, node = target(op)
        socket = shader.socket(node, op.color_key) if node else None
        if socket and editable(mat, node, op.color_key):
            self.layout.template_color_picker(socket, 'default_value', value_slider=True)
            self.layout.prop(socket, 'default_value', text='')


class Presets(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_material_presets'
    bl_label = 'Material Presets'

    def draw(self, c):
        self.layout.operator('openxsi.material_preset', text='Save Preset…').save = True
        self.layout.operator('openxsi.material_preset', text='Load Preset…').save = False


class Preset(bpy.types.Operator):
    bl_idname = 'openxsi.material_preset'
    bl_label = 'Material Preset'
    save: bpy.props.BoolProperty()
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.json', options={'HIDDEN'})

    def invoke(self, c, event):
        self.owner = c.window.as_pointer()
        self.filepath = 'Phong.json'
        c.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, c):
        op = ACTIVE.get(self.owner)
        if not op:
            return {'CANCELLED'}
        before = snapshot(op)
        try:
            if self.save:
                Path(self.filepath).write_text(json.dumps(dict(format='OpenXSI material 1', values=before[2]), indent=2))
            else:
                data = json.loads(Path(self.filepath).read_text())
                assert data['format'] == 'OpenXSI material 1'
                for key, value in data['values'].items():
                    apply(op, key, value, remember=False)
                op.history.append(before)
        except (OSError, ValueError, KeyError, TypeError, OverflowError, AssertionError) as e:
            if not self.save:
                restore(op, before)
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


def open_editor(c, obj, mat, node):
    from sphere_window import native_windows
    before = {w.as_pointer() for w in c.window_manager.windows}
    native_before = native_windows()
    bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    w = next(w for w in c.window_manager.windows if w.as_pointer() not in before)
    screen = w.screen
    for k in list(screen.keys()):
        if k.startswith('openxsi_'):
            del screen[k]
    screen['openxsi_material_window'] = True
    area = screen.areas[0]
    area.type = 'VIEW_3D'
    sp = area.spaces.active
    sp.show_region_ui = False
    sp.show_region_toolbar = False
    sp.show_region_header = False
    sp.show_region_hud = False
    sp.show_gizmo = False
    sp.overlay.show_overlays = False
    with c.temp_override(window=w, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        bpy.ops.openxsi.material_canvas('INVOKE_DEFAULT', object_name=obj.name if obj else '', material_pointer=str(mat.as_pointer()), node_pointer=str(node.as_pointer()))
    op = ACTIVE[w.as_pointer()]
    handles = native_windows() - native_before
    if sys.platform == 'win32' and len(handles) == 1:
        import window_chrome, quit_guard
        ct, wt, user, dwm, callback = window_chrome._api()
        hwnd = next(iter(handles))
        user.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.UINT]
        user.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
        rc = wt.RECT()
        user.GetWindowRect(hwnd, ct.byref(rc))
        user.SetWindowTextW(hwnd, (obj.name if obj else 'Material') + ' : ' + mat.name + ' : ' + node.name)
        import window_geometry as wg
        wg.apply_and_track('MaterialCanvas', hwnd, default_w=334, default_h=dimensions(op)[1] + 40)
        quit_guard.watch_editor(hwnd)
        op.native_handle = hwnd
    __import__('inspector_windows').opened(c, w, 'openxsi_material_window')
    return w


def cleanup():
    live = {w.as_pointer() for w in bpy.context.window_manager.windows}
    for ptr in list(ACTIVE):
        if ptr not in live:
            ACTIVE.pop(ptr, None)
            import material_color_popup
            material_color_popup.cleanup(ptr)
            continue
        op = ACTIVE[ptr]
        mat, node = target(op)
        obj = bpy.context.scene.objects.get(op.object_name)
        if mat and node and getattr(op, 'native_handle', None):
            import window_chrome
            ct, wt, user, dwm, callback = window_chrome._api()
            user.SetWindowTextW(op.native_handle, (obj.name if obj else 'Material') + ' : ' + mat.name + ' : ' + node.name)
    return .5


CLASSES = [MaterialCanvas, ColorPanel, Presets, Preset]


def register():
    global HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background:
        HANDLE = bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')
        bpy.app.timers.register(cleanup, first_interval=.5, persistent=True)


def unregister():
    global HANDLE
    import material_color_popup
    for ptr in list(material_color_popup.TIMERS):
        material_color_popup.cleanup(ptr)
    if HANDLE:
        bpy.types.SpaceView3D.draw_handler_remove(HANDLE, 'WINDOW')
        HANDLE = None
    if bpy.app.timers.is_registered(cleanup):
        bpy.app.timers.unregister(cleanup)
    ACTIVE.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
