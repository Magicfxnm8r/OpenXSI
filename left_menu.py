"""Compact, button-anchored workflow menus with hover cascades.

OpenXSI 0.647 override: keeps menu panels strictly inside an unbroken SpaceView3D
WINDOW region so Blender 5.3's rounded area borders and viewport headers never
slice a popup menu in half across stacked viewports (e.g. Top A / Front C).
"""
import bpy, blf, time
import menu_system

ACTIVE = None
HANDLES = []


def entries(key):
    result = []
    for kind, label, path in menu_system.entries(key):
        if key == 'Model/Create/Surf. Mesh' and label in {'Blend', 'Assemble'}:
            result.append(('separator', '', ''))
        result.append((kind, label, path))
    return result


def dimensions(items, scale, measure, max_width=None):
    width = max(168 * scale, max((measure(label) + 38 * scale for kind, label, path in items), default=0))
    heights = [(7 if kind == 'separator' else 18) * scale for kind, label, path in items]
    return min(width, 360 * scale, max_width if max_width is not None else 360 * scale), heights


def elide(text, width, measure):
    if measure(text) <= width:
        return text
    suffix = '...'
    if measure(suffix) > width:
        return ''
    while text and measure(text + suffix) > width:
        text = text[:-1]
    return text + suffix


def available(c, path):
    if path in menu_system.TOGGLES:
        return True
    if path not in menu_system.COMMANDS:
        return False
    import xsi_layout
    view = xsi_layout.target_view(c)
    if not view:
        return False
    try:
        with c.temp_override(area=view, region=next(r for r in view.regions if r.type == 'WINDOW')):
            namespace, name = menu_system.COMMANDS[path][0].split('.')
            return menu_system.allowed(path, c) and getattr(getattr(bpy.ops, namespace), name).poll()
    except (RuntimeError, AttributeError):
        return False


def redraw(c):
    for area in c.screen.areas:
        area.tag_redraw()


_MENU_SPACE_NAMES = (
    'SpaceView3D', 'SpaceNodeEditor', 'SpaceOutliner', 'SpaceGraphEditor',
    'SpaceDopeSheetEditor', 'SpaceImageEditor', 'SpaceProperties',
    'SpaceFileBrowser', 'SpaceTextEditor', 'SpaceInfo', 'SpaceNLA',
    'SpaceSpreadsheet', 'SpaceSequenceEditor',
)


def _clear_draw_handlers():
    for space_type, handle, region in HANDLES:
        try:
            space_type.draw_handler_remove(handle, region)
        except Exception:
            pass
    HANDLES.clear()


def _install_draw_handlers():
    """Attach left_menu.draw at the tail of POST_PIXEL handlers so menus draw ON TOP of XSI Explorer & editors."""
    _clear_draw_handlers()
    if bpy.app.background:
        return
    for name in _MENU_SPACE_NAMES:
        st = getattr(bpy.types, name, None)
        if st is None:
            continue
        regions = ('WINDOW', 'HEADER') if name == 'SpaceView3D' else ('WINDOW',)
        for reg in regions:
            try:
                HANDLES.append((st, st.draw_handler_add(draw, (), reg, 'POST_PIXEL'), reg))
            except Exception:
                pass


def _view_window_rects(c):
    """Return list of (x0, y0, x1, y1) WINDOW regions for main workspace viewports (including XSI Explorer/editors)."""
    import layout_state
    rects = []
    if not c or not c.screen:
        return rects
    for area in c.screen.areas:
        if layout_state.is_toolbar(area):
            continue
        if area.type == 'CONSOLE' and area.height < 260:
            continue
        if area.type == 'PROPERTIES' and area.x > c.window.width * 0.72:
            continue
        reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if reg and reg.width > 40 and reg.height > 40:
            rects.append((reg.x, reg.y, reg.x + reg.width, reg.y + reg.height))
    return rects


def _fit_panel_to_viewport(c, x, top, width, content_h, scale):
    """Keep a menu panel cleanly inside one unbroken 3D viewport WINDOW region."""
    pad = 4 * scale
    rects = _view_window_rects(c)
    if not rects:
        maxh = max(100 * scale, c.window.height - 60 * scale)
        h = min(content_h, maxh)
        t = max(h + 12 * scale, min(top, c.window.height - 32 * scale))
        nx = max(1, min(x, c.window.width - width - 1))
        return nx, t, h

    # Choose horizontal column of viewports overlapping [x, x + width], preferring anchor's x.
    def horiz_overlap(r):
        return max(0.0, min(x + width, r[2]) - max(x, r[0]))

    # Find viewport column containing x (or nearest x)
    col_rects = [r for r in rects if r[0] - 4 * scale <= x < r[2]]
    if not col_rects:
        best_ov = max(horiz_overlap(r) for r in rects)
        if best_ov > 0:
            col_rects = [r for r in rects if horiz_overlap(r) >= best_ov * 0.5]
        else:
            nearest_x = min(rects, key=lambda r: min(abs(x - r[0]), abs(x - r[2])))[0]
            col_rects = [r for r in rects if abs(r[0] - nearest_x) <= 8 * scale]

    # Pick best vertical viewport band in that column:
    # 1) Prefer the band whose vertical range contains `top`, provided the menu fits
    #    (or if neither band fits completely, prefer the taller band).
    anchor_band = next((r for r in col_rects if r[1] <= top <= r[3]), None)
    if anchor_band is None:
        anchor_band = min(col_rects, key=lambda r: min(abs(top - r[1]), abs(top - r[3])))

    usable_h = lambda r: max(60 * scale, (r[3] - r[1]) - 2 * pad)
    band = anchor_band
    if content_h > usable_h(anchor_band):
        tallest = max(col_rects, key=usable_h)
        if usable_h(tallest) > usable_h(anchor_band) + 16 * scale:
            band = tallest

    bx0, by0, bx1, by1 = band
    h = min(content_h, usable_h(band))
    # Clamp vertically strictly inside the chosen WINDOW region
    min_top = by0 + pad + h
    max_top = by1 - pad
    t = max(min_top, min(top, max_top))
    # Clamp horizontally inside the chosen viewport if width fits, avoiding vertical seams too
    if width <= (bx1 - bx0) - 2 * pad:
        nx = max(bx0 + pad, min(x, bx1 - pad - width))
    else:
        nx = max(1, min(x, c.window.width - width - 1))
    return nx, t, h


def draw():
    c = bpy.context
    op = ACTIVE
    if op is None or c.window != op.window:
        return
    import xsi_layout as ui
    rect, rounded, polygon = ui.gpu_shapes()
    s = op.scale
    ox = c.region.x
    oy = c.region.y
    for panel in op.panels:
        x, y, w, h = panel['x'] - ox, panel['top'] - oy, panel['width'], panel['height']
        rect(x + 2 * s, y - h - 3 * s, x + w + 3 * s, y - 2 * s, (.48, .48, .48, 1))
        rect(x, y - h, x + w, y, (.22, .22, .22, 1))
        rect(x + s, y - h + s, x + w - s, y - s, (.87, .87, .87, 1))
        rect(x + s, y - s, x + w - s, y, (.97, .97, .97, 1))
        if panel['offset'] > 0:
            polygon([(x + w / 2 - 3 * s, y - 2 * s), (x + w / 2 + 3 * s, y - 2 * s), (x + w / 2, y + s)], (.20, .20, .20, 1))
        if sum(panel['heights']) + 8 * s - panel['offset'] > h:
            polygon([(x + w / 2 - 3 * s, y - h + 2 * s), (x + w / 2 + 3 * s, y - h + 2 * s), (x + w / 2, y - h - s)], (.20, .20, .20, 1))
        top = y - 4 * s + panel['offset']
        for index, ((kind, label, path), height) in enumerate(zip(panel['items'], panel['heights'])):
            bottom = top - height
            if top > y - 3 * s or bottom < y - h + 3 * s:
                top = bottom
                continue
            if kind == 'separator':
                rect(x + 5 * s, bottom + 3 * s, x + w - 5 * s, bottom + 4 * s, (.5, .5, .5, 1))
                rect(x + 5 * s, bottom + 2 * s, x + w - 5 * s, bottom + 3 * s, (.98, .98, .98, 1))
            else:
                enabled = panel['enabled'][index]
                if kind == 'section':
                    rect(x + s, bottom, x + w - s, top, (.62, .62, .62, 1))
                elif panel['hover'] == index:
                    rect(x + 2 * s, bottom, x + w - 2 * s, top, (.72, .78, .80, 1))
                font = ui.FONT_BOLD if kind == 'section' else ui.FONT
                blf.size(font, 11 * s)
                blf.color(font, *((.04, .04, .04, 1) if enabled or kind == 'section' else (.48, .48, .48, 1)))
                blf.position(font, x + 23 * s, bottom + 4 * s, 0)
                blf.draw(font, elide(label, max(0, w - 38 * s), lambda text: blf.dimensions(font, text)[0]))
                if kind == 'branch':
                    xx = x + w - 9 * s
                    yy = bottom + height / 2
                    polygon([(xx - 2 * s, yy + 3 * s), (xx + 2 * s, yy), (xx - 2 * s, yy - 3 * s)], (.05, .05, .05, 1) if enabled else (.48, .48, .48, 1))
                elif menu_system.checked(path, c):
                    polygon([
                        (x + 6 * s, bottom + 9 * s), (x + 9 * s, bottom + 6 * s),
                        (x + 15 * s, bottom + 13 * s), (x + 14 * s, bottom + 14 * s),
                        (x + 9 * s, bottom + 9 * s), (x + 7 * s, bottom + 11 * s),
                    ], (.08, .08, .08, 1))
            top = bottom


class OPENXSI_OT_left_menu(bpy.types.Operator):
    bl_idname = 'openxsi.left_menu'
    bl_label = 'Workflow Menu'
    key: bpy.props.StringProperty()
    anchor_x: bpy.props.FloatProperty()
    anchor_y: bpy.props.FloatProperty()

    def make_panel(self, c, key, x, top):
        import xsi_layout as ui
        items = entries(key)
        blf.size(ui.FONT, 11 * self.scale)
        width, heights = dimensions(items, self.scale, lambda text: blf.dimensions(ui.FONT, text)[0], max(1, c.window.width - 2))
        content_h = sum(heights) + 8 * self.scale
        x, top, height = _fit_panel_to_viewport(c, x, top, width, content_h, self.scale)
        return dict(
            key=key, x=x, top=top, width=width, height=height,
            items=items, heights=heights, hover=-1,
            enabled=[(kind == 'branch' and path in menu_system.CATALOG) or (kind == 'command' and available(c, path)) for kind, label, path in items],
            offset=0,
        )

    def invoke(self, c, event):
        global ACTIVE
        if ACTIVE is not None:
            return {'CANCELLED'}
        # Re-attach draw handlers at the end so popup menus ALWAYS paint on top of XSI Explorer & overlays!
        _install_draw_handlers()
        self.window_size = (c.window.width, c.window.height)
        self.window = c.window
        self.scale = c.preferences.system.ui_scale or 1
        self.panels = [self.make_panel(c, self.key, self.anchor_x, self.anchor_y)]
        ACTIVE = self
        c.window_manager.modal_handler_add(self)
        redraw(c)
        return {'RUNNING_MODAL'}

    def finish(self, c):
        global ACTIVE
        ACTIVE = None
        redraw(c)

    def locate(self, x, y):
        for depth in range(len(self.panels) - 1, -1, -1):
            panel = self.panels[depth]
            if panel['x'] <= x <= panel['x'] + panel['width'] and panel['top'] - panel['height'] <= y <= panel['top']:
                top = panel['top'] - 4 * self.scale + panel['offset']
                for index, height in enumerate(panel['heights']):
                    if top - height <= y <= top and top <= panel['top'] - 3 * self.scale and top - height >= panel['top'] - panel['height'] + 3 * self.scale:
                        return depth, index, top
                    top -= height
                return depth, -1, top
        return None

    def hover(self, c, depth, index, top, expand=True):
        panel = self.panels[depth]
        changed = panel['hover'] != index
        panel['hover'] = index
        if changed:
            self.panels = self.panels[:depth + 1]
        if index < 0:
            return
        kind, label, path = panel['items'][index]
        if expand and kind == 'branch' and panel['enabled'][index] and len(self.panels) == depth + 1:
            x = panel['x'] + panel['width'] - self.scale
            child = self.make_panel(c, path, x, top + 4 * self.scale)
            if child['x'] < x and panel['x'] - child['width'] + self.scale >= 1:
                child['x'] = max(1, min(c.window.width - child['width'] - 1, panel['x'] - child['width'] + self.scale))
            self.panels.append(child)

    def open_branch(self, c, depth, index):
        panel = self.panels[depth]
        if index < 0 or panel['items'][index][0] != 'branch' or not panel['enabled'][index]:
            return False
        top = panel['top'] - 4 * self.scale - sum(panel['heights'][:index]) + panel['offset']
        self.hover(c, depth, index, top)
        child = self.panels[-1]
        child['hover'] = next((i for i, item in enumerate(child['items']) if item[0] in {'branch', 'command'} and child['enabled'][i]), -1)
        index = child['hover']
        if index >= 0:
            before = sum(child['heights'][:index])
            end = before + child['heights'][index]
            child['offset'] = max(0, min(child['offset'], before))
            if end - child['offset'] > child['height'] - 8 * self.scale:
                child['offset'] = end - child['height'] + 8 * self.scale
        return True

    def choose(self, c, depth, index):
        if index < 0:
            return {'RUNNING_MODAL'}
        panel = self.panels[depth]
        kind, label, path = panel['items'][index]
        if kind == 'branch':
            self.open_branch(c, depth, index)
            redraw(c)
            return {'RUNNING_MODAL'}
        if kind != 'command' or not panel['enabled'][index]:
            return {'RUNNING_MODAL'}
        self.finish(c)
        if path in menu_system.TOGGLES:
            import xsi_layout
            view = xsi_layout.target_view(c)
            if view:
                prop = menu_system.TOGGLES[path]
                setattr(view.spaces.active, prop, not getattr(view.spaces.active, prop))
        elif path in menu_system.COMMANDS:
            bpy.ops.openxsi.toolbar_command('INVOKE_DEFAULT', path=path)
        return {'FINISHED'}

    def typeahead(self, c, text):
        now = time.monotonic()
        previous = getattr(self, 'search_text', '') if now - getattr(self, 'search_at', 0) < .9 else ''
        query = previous + text.casefold()
        panel = self.panels[-1]
        indexes = [i for i, (kind, label, path) in enumerate(panel['items']) if kind in {'branch', 'command'} and panel['enabled'][i]]
        matches = [i for i in indexes if panel['items'][i][1].casefold().startswith(query)]
        if not matches:
            query = text.casefold()
            matches = [i for i in indexes if panel['items'][i][1].casefold().startswith(query)]
        if matches:
            current = panel['hover']
            index = next((i for i in matches if i > current), matches[0]) if query == text.casefold() else matches[0]
            before = sum(panel['heights'][:index])
            end = before + panel['heights'][index]
            panel['offset'] = max(0, min(panel['offset'], before))
            if end - panel['offset'] > panel['height'] - 8 * self.scale:
                panel['offset'] = end - panel['height'] + 8 * self.scale
            self.hover(c, len(self.panels) - 1, index, panel['top'] - 4 * self.scale - before + panel['offset'], expand=False)
        self.search_text = query
        self.search_at = now
        redraw(c)

    def modal(self, c, event):
        if getattr(self, 'window_size', None) is not None and self.window_size != (c.window.width, c.window.height):
            self.finish(c)
            return {'CANCELLED'}
        if event.type == 'WINDOW_DEACTIVATE' or (event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS'):
            self.finish(c)
            return {'CANCELLED'}
        if event.value == 'PRESS' and getattr(event, 'unicode', '').isprintable() and getattr(event, 'unicode', '').strip() and not (event.ctrl or event.alt or event.oskey):
            self.typeahead(c, event.unicode)
            return {'RUNNING_MODAL'}
        hit = self.locate(event.mouse_x, event.mouse_y)
        if event.type == 'MOUSEMOVE':
            if hit:
                self.hover(c, *hit)
            redraw(c)
        elif event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            if not hit:
                self.finish(c)
                return {'CANCELLED'}
            self.hover(c, *hit)
            redraw(c)
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and hit:
            return self.choose(c, *hit[:2])
        elif event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and hit:
            panel = self.panels[hit[0]]
            maximum = max(0, sum(panel['heights']) + 8 * self.scale - panel['height'])
            panel['offset'] = min(maximum, max(0, panel['offset'] + (36 * self.scale if event.type == 'WHEELDOWNMOUSE' else -36 * self.scale)))
            self.panels = self.panels[:hit[0] + 1]
            redraw(c)
        elif event.value == 'PRESS' and event.type in {'UP_ARROW', 'DOWN_ARROW', 'LEFT_ARROW', 'RIGHT_ARROW', 'RET', 'NUMPAD_ENTER', 'HOME', 'END', 'PAGE_UP', 'PAGE_DOWN'}:
            depth = len(self.panels) - 1
            panel = self.panels[depth]
            if event.type == 'LEFT_ARROW':
                if depth:
                    self.panels.pop()
            elif event.type in {'RET', 'NUMPAD_ENTER'}:
                return self.choose(c, depth, panel['hover'])
            elif event.type == 'RIGHT_ARROW':
                index = panel['hover']
                if index >= 0:
                    self.open_branch(c, depth, index)
            else:
                indexes = [i for i, item in enumerate(panel['items']) if item[0] in {'branch', 'command'} and panel['enabled'][i]]
                if indexes:
                    current = panel['hover']
                    step = -1 if event.type in {'UP_ARROW', 'PAGE_UP'} else 1
                    if event.type in {'PAGE_UP', 'PAGE_DOWN'}:
                        step *= max(1, int((panel['height'] - 8 * self.scale) / (18 * self.scale)) - 1)
                    index = (indexes[0] if event.type == 'HOME' else indexes[-1]) if event.type in {'HOME', 'END'} else (
                        indexes[(indexes.index(current) + step) % len(indexes)] if current in indexes else (indexes[-1] if step < 0 else indexes[0])
                    )
                    before = sum(panel['heights'][:index])
                    end = before + panel['heights'][index]
                    panel['offset'] = max(0, min(panel['offset'], before))
                    if end - panel['offset'] > panel['height'] - 8 * self.scale:
                        panel['offset'] = end - panel['height'] + 8 * self.scale
                    top = panel['top'] - 4 * self.scale - before + panel['offset']
                    self.hover(c, depth, index, top, expand=False)
            redraw(c)
        return {'RUNNING_MODAL'}

    def cancel(self, c):
        self.finish(c)


def register():
    bpy.utils.register_class(OPENXSI_OT_left_menu)
    _install_draw_handlers()


def unregister():
    global ACTIVE
    ACTIVE = None
    _clear_draw_handlers()
    bpy.utils.unregister_class(OPENXSI_OT_left_menu)
