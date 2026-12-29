"""Interactive OpenXSI emitter controls, drawn in the floating editor."""
from dataclasses import dataclass, field, replace
import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from basic_emission import EMISSION_WINDOW, emission_curves, load_emission_draft, open_root, parameter_path, valid_emission

BACKGROUND = (.65, .65, .64, 1)
CARD = BACKGROUND
FIELD = (.83, .83, .82, 1)
TRACK = (.53, .53, .52, 1)
ACCENT = (.27, .32, .37, 1)
TEXT = (.12, .12, .12, 1)
MUTED = (.32, .32, .32, 1)
KEYED = (.63, .29, .05, 1)
OUTLINE = (.24, .24, .24, 1)
DARK_FIELD = (.27, .27, .27, 1)
LIGHT_TEXT = (.96, .98, .97, 1)
OPEN_EDITS = {}
ACTIVE = {}
PAGES = {}
BASELINES = {}
EMISSION_SETTINGS = ('rate', 'speed', 'seed', 'position_emission')
CENTERED_SLIDERS = {'rate', 'seed', 'end_angle', 'speed'}


@dataclass(frozen=True)
class Control:
    kind: str
    x: float
    y: float
    width: float
    label: str = ''
    key: str = ''
    index: int = -1

    def contains(self, x, y):
        return self.x <= x < self.x + self.width and self.y <= y < self.y + 20


@dataclass
class NumberEdit:
    item: Control
    text: str
    replace: bool = True


def numeric_text(value):
    return format(value, '.8g') if isinstance(value, float) else str(value)


def edit_character(event):
    character = event.unicode
    if character and character in '0123456789.-+eE':
        return character
    keys = ('ZERO', 'ONE', 'TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT', 'NINE')
    if event.type in keys:
        return str(keys.index(event.type))
    if event.type.startswith('NUMPAD_') and event.type[7:].isdigit():
        return event.type[7:]
    return {'PERIOD': '.', 'NUMPAD_PERIOD': '.', 'MINUS': '-', 'NUMPAD_MINUS': '-',
            'NUMPAD_PLUS': '+', 'E': 'e'}.get(event.type, '')


def controls(width):
    result = []

    def parameter(key, label, y, *, x=16, w=None, index=-1, kind='slider', caption=128):
        w = width - 2*x if w is None else w
        if key != 'color':
            result.append(Control('key', x, y, 16, '', key, index))
        result.append(Control('label', x + 21, y, caption - 22, label))
        left = x + caption
        available = w - caption
        if kind == 'slider':
            entry = min(59, available * .42)
            result.append(Control('number', left, y, entry, '', key, index))
            result.append(Control('track', left + entry, y, available - entry, '', key, index))
        else:
            result.append(Control(kind, left, y, available, '', key, index))

    def title(text, y):
        result.append(Control('section', 15, y, width - 30, text))

    def vector(key, labels, y, kind='slider'):
        step = (width - 37) / len(labels)
        for index, label in enumerate(labels):
            x = 18 + index*step
            result.append(Control('key', x, y-21, 16, '', key, index))
            result.append(Control('label', x+18, y-21, step-23, label))
            entry = step-7 if kind == 'number' else (step-7)*.54
            result.append(Control('number', x, y, entry, '', key, index))
            if kind == 'slider':
                result.append(Control('track', x+entry, y, step-7-entry, '', key, index))

    parameter('enable', 'Enable', 65, kind='toggle', caption=width-53)
    title('Emission Parameters', 98)
    result.append(Control('label', 16, 119, 100, 'Emit Position'))
    vector('position', 'XYZ', 153)
    parameter('rate_type', 'Select Rate Type', 175, kind='menu')
    parameter('rate', 'Rate', 200)
    parameter('seed', 'Seed', 225)
    title('Direction and Speed', 267)
    result.append(Control('label', 16, 288, 100, 'Direction'))
    vector('direction', 'XYZ', 322)
    parameter('start_angle', 'Randomize Direction\nStart Angle', 344)
    parameter('end_angle', 'Randomize Direction\nEnd Angle', 369)
    parameter('speed', 'Speed', 394)
    title('Initial Values', 436)
    parameter('mass', 'Mass', 464)
    parameter('size', 'Size', 489)
    result.extend((Control('key', 16, 514, 16, '', 'color'),
                   Control('label', 37, 514, 75, 'Color'),
                   Control('swatch', 115, 514, 20, '', 'color')))
    for index, label in enumerate('RGBA'):
        parameter('color', label, 514 + index*23, x=141, w=width - 156, index=index, caption=32)
    parameter('shape', 'Shape', 607, kind='menu')
    result.append(Control('label', 16, 631, 110, 'Orientation'))
    vector('orientation', ('X', 'Y', 'Z', 'Angle'), 673, 'number')
    parameter('state', 'State ID', 700, kind='menu')
    toolbar = [
        Control('header', 0, 0, width),
        Control('tool', 10, 27, 24, key='keys'),
        Control('jump', 36, 27, 22, index=0),
        Control('jump', 60, 27, 22, index=1),
        Control('tool', width-136, 27, 22, key='parent'),
        Control('tool', width-112, 27, 22, key='back'),
        Control('tool', width-88, 27, 22, key='forward'),
        Control('tool', width-61, 27, 22, key='revert'),
        Control('tool', width-38, 27, 24, '?', 'help'),
        Control('tool', 10, 53, width-54, 'Emit from Position', 'collapse'),
        Control('tool', width-38, 53, 24, '?', 'help'),
    ]
    return toolbar + [replace(item, y=item.y+24) for item in result]


@dataclass
class PageHistory:
    objects: list = field(default_factory=list)
    index: int = -1


    def visit(self, obj):
        if self.index >= 0 and self.objects[self.index] == obj.session_uid:
            return
        del self.objects[self.index+1:]
        self.objects.append(obj.session_uid)
        self.index = len(self.objects)-1


def navigation_target(context, forward):
    history = PAGES.get(context.window.as_pointer())
    if history is None:
        return None
    direction = 1 if forward else -1
    objects = {obj.session_uid: obj for obj in context.scene.objects if obj.get('openxsi_particles')}
    for index in range(history.index+direction, len(history.objects) if forward else -1, direction):
        if obj := objects.get(history.objects[index]):
            return index, obj
    return None


def save_baseline(window, obj):
    import particle_workflows as particles

    config = particles.config(obj)
    BASELINES[window.as_pointer()] = {key: config[key] for key in EMISSION_SETTINGS}


def navigate(context, forward):
    found = navigation_target(context, forward)
    if found is None:
        return
    index, obj = found
    PAGES[context.window.as_pointer()].index = index
    context.screen.openxsi_settings_object = obj
    load_emission_draft(context.screen, obj, context.scene.frame_current_final)
    save_baseline(context.window, obj)


class OPENXSI_OT_revert_emitter_page(bpy.types.Operator):
    bl_idname = 'openxsi.revert_emitter_page'
    bl_label = 'Reset Emitter Changes'
    bl_options = {'UNDO', 'INTERNAL'}

    def execute(self, context):
        import particle_workflows as particles

        obj = context.screen.openxsi_emission_object
        baseline = BASELINES.get(context.window.as_pointer())
        if not context.screen.get(EMISSION_WINDOW) or obj is None or baseline is None:
            return {'CANCELLED'}
        config = particles.config(obj)
        config.update(baseline)
        particles.store(obj, config)
        load_emission_draft(context.screen, obj, context.scene.frame_current_final)
        particles.evaluate(obj, context.scene.frame_current, context, force=True)
        return {'FINISHED'}


def value_of(draft, item):
    value = getattr(draft, item.key)
    return value if item.index < 0 else value[item.index]


def assign(draft, item, value):
    if draft.bl_rna.properties[item.key].type == 'INT':
        value = round(value)
    if item.index < 0:
        setattr(draft, item.key, value)
    else:
        getattr(draft, item.key)[item.index] = value


def track_fraction(key, prop, value):
    low, high = prop.soft_min, prop.soft_max
    value = max(low, min(high, value))
    if key in CENTERED_SLIDERS:
        center = prop.default
        if value <= center:
            return .5 * (value-low)/(center-low)
        return .5 + .5 * (value-center)/(high-center)
    return (value-low)/(high-low)


def track_value(key, prop, fraction):
    low, high = prop.soft_min, prop.soft_max
    fraction = max(0., min(1., fraction))
    if key in CENTERED_SLIDERS:
        center = prop.default
        if fraction <= .5:
            return low + 2*fraction*(center-low)
        return center + (2*fraction-1)*(high-center)
    return low + fraction*(high-low)


def editor_geometry(context):
    region = context.region
    scale = min(context.preferences.system.ui_scale or 1, region.width / 370, region.height / 778)
    return scale, region.width / scale


def composite(rgb, background, alpha):
    return tuple(channel * alpha + background * (1 - alpha) for channel in rgb) + (1,)


def draw():
    context = bpy.context
    if not context.screen or not context.screen.get(EMISSION_WINDOW) or context.area.type != 'IMAGE_EDITOR':
        return
    obj = context.screen.openxsi_emission_object
    if obj is None:
        return
    draft = context.screen.openxsi_emission_draft
    edit = OPEN_EDITS.get(context.window.as_pointer())
    scale, width = editor_geometry(context)
    height = context.region.height
    from xsi_layout import gpu_shapes
    rectangle, rounded_shape, polygon = gpu_shapes()

    def box(x, y, w, h, color):
        rectangle(x*scale, height-(y+h)*scale, (x+w)*scale, height-y*scale, color)

    def rounded(x, y, w, h, color):
        box(x+3, y, w-6, h, color)
        box(x+1, y+2, w-2, h-4, color)
        box(x, y+4, w, h-8, color)

    def outlined(x, y, w, h, fill):
        rounded(x, y, w, h, OUTLINE)
        rounded(x+1, y+1, w-2, h-2, fill)

    def arrow(x, y, right, color=TEXT):
        for step in range(5):
            dx = step if right else 4-step
            box(x+dx, y+step, 1, 9-2*step, color)

    def triangle(points, color):
        polygon([(x*scale, height-y*scale) for x, y in points], color)

    def key_icon(x, y):
        rectangle((x+6)*scale, height-(y+16)*scale,
                  (x+8)*scale, height-(y+9)*scale, TEXT)
        box(x+8, y+13, 4, 2, TEXT)
        box(x+8, y+16, 3, 1, TEXT)
        rounded_shape((x+4)*scale, height-(y+11)*scale, (x+12)*scale,
                      height-(y+3)*scale, 4*scale, TEXT)
        rounded_shape((x+6)*scale, height-(y+9)*scale, (x+10)*scale,
                      height-(y+5)*scale, 2*scale, CARD)

    def text(x, y, label, color=TEXT, size=12):
        blf.size(0, size*scale)
        blf.color(0, *color)
        blf.position(0, x*scale, height-(y+14)*scale, 0)
        blf.draw(0, label)

    def ramp(x, y, w, h, first, last):
        left, right = x*scale, (x+w)*scale
        bottom, top = height-(y+h)*scale, height-y*scale
        shader = gpu.shader.from_builtin('SMOOTH_COLOR')
        batch = batch_for_shader(shader, 'TRI_FAN', {
            'pos': ((left, bottom, 0), (right, bottom, 0), (right, top, 0), (left, top, 0)),
            'color': (first, last, last, first),
        })
        batch.draw(shader)

    box(0, 0, width, height/scale, BACKGROUND)
    box(0, 0, width, 23, (.34, .39, .45, 1))
    box(0, 23, width, 26, BACKGROUND)
    box(0, 49, width, 26, CARD)
    collapsed = context.screen.get('openxsi_emission_collapsed', False)
    items = controls(width)
    if collapsed:
        items = [item for item in items if item.y < 75]
    else:
        for top, bottom in ((89, 253), (258, 422), (427, 729)):
            outlined(8, top+24, width-16, bottom-top, CARD)
        for top, bottom in ((117, 175), (286, 344), (632, 695)):
            outlined(13, top+24, width-26, bottom-top, BACKGROUND)
        outlined(145, 535, width-160, 92, DARK_FIELD)
    for number in (item for item in items if item.kind == 'number'):
        track = next((item for item in items if item.kind == 'track'
                      and item.key == number.key and item.index == number.index), None)
        if track:
            outlined(number.x, number.y, number.width+track.width, 20, FIELD)

    frame = context.scene.frame_current_final
    curves = emission_curves(obj)
    for item in items:
        kind, x, y, w = item.kind, item.x, item.y, item.width
        if kind == 'header':
            text(12, 3, obj.name + '  |  Point Cloud', LIGHT_TEXT, 13)
        elif kind == 'tool':
            if item.key == 'collapse':
                text(x, y, ('▸  ' if collapsed else '▾  ') + item.label, TEXT, 13)
            else:
                outlined(x, y, w, 20, CARD)
                if item.key == 'keys':
                    key_icon(x+3, y)
                elif item.key == 'parent':
                    triangle(((x+5,y+10),(x+11,y+4),(x+17,y+10)), TEXT)
                    box(x+9,y+10,4,6,TEXT)
                elif item.key in {'back', 'forward'}:
                    forward = item.key == 'forward'
                    color = TEXT if navigation_target(context, forward) else MUTED
                    if color == MUTED:
                        color = (.48, .48, .47, 1)
                    arrow(x+8, y+6, forward, color)
                    box(x+(4 if forward else 12),y+9,5,3,color)
                elif item.key == 'revert':
                    for dx, dy in ((5,7),(6,5),(8,4),(10,4),(12,5),(13,7),(13,9),(13,11),(13,13)):
                        box(x+dx,y+dy,2,2,TEXT)
                    triangle(((x+10,y+12),(x+18,y+12),(x+14,y+17)),TEXT)
                else:
                    text(x+4, y, item.label, TEXT, 11)
        elif kind in {'label', 'section'}:
            lines = item.label.splitlines()
            if len(lines) > 1:
                for line_index, line in enumerate(lines):
                    text(x, y-5+line_index*11, line, TEXT, 11)
                continue
            text(x, y, item.label,
                 ACCENT if kind == 'section' else LIGHT_TEXT if x == 162 and y in (538, 561, 584, 607) else TEXT,
                 13 if kind == 'section' else 12)
            if kind == 'label' and x == 37:
                start = x + int(blf.dimensions(0, item.label)[0]/scale) + 5
                stop = width-42 if item.label == 'Enable' else 111 if item.label == 'Color' else 141
                for dot in range(start, int(stop), 4):
                    box(dot, y+13, 1, 1, OUTLINE)
        elif kind == 'jump':
            outlined(x, y, w, 20, CARD)
            arrow(x+9, y+6, bool(item.index))
        elif kind == 'key':
            matches = [curve for (path, index), curve in curves.items()
                       if path == parameter_path(item.key) and (item.index < 0 or item.index == index)]
            keyed = any(abs(point.co.x - frame) < 1e-4 for curve in matches for point in curve.keyframe_points)
            box(x+3, y+6, 9, 9, OUTLINE)
            box(x+4, y+7, 7, 7, KEYED if keyed else ACCENT if matches else (.73, .82, .74, 1))

        elif kind == 'track':
            value = value_of(draft, item)
            prop = draft.bl_rna.properties[item.key]
            fraction = track_fraction(item.key, prop, value)
            box(x, y+2, 2, 16, OUTLINE)
            if item.key == 'color':
                rgb = list(draft.color[:3])
                if item.index < 3:
                    rgb[item.index] = 0
                    first = (*rgb, 1)
                    rgb[item.index] = 1
                    ramp(x+1, y+2, w-2, 16, first, (*rgb, 1))
                else:
                    tiles = max(1, int((w-2)/7))
                    for tile in range(tiles):
                        start = tile/tiles
                        for row in range(2):
                            shade = .42 if (tile+row)%2 else .72
                            ramp(x+1+(w-2)*start, y+2+8*row, (w-2)/tiles, 8,
                                 composite(rgb, shade, start), composite(rgb, shade, (tile+1)/tiles))
            else:
                box(x+2, y+2, w-6, 16, TRACK)
                box(x+2, y+2, (w-6)*fraction, 16, (.70, .70, .69, 1))
            marker = x + 2 + (w-6)*fraction
            if item.key == 'color':
                marker = x + 5 + (w-10)*fraction
                triangle(((marker-4,y+18),(marker+4,y+18),(marker,y+11)), TEXT)
                triangle(((marker-2,y+17),(marker+2,y+17),(marker,y+13)), LIGHT_TEXT)
            else:
                box(marker-1, y+1, 3, 18, FIELD)
                box(marker, y+2, 1, 16, TEXT)
        elif kind == 'toggle':
            outlined(x, y, 20, 20, ACCENT if draft.enable else FIELD)
            text(x+4, y, '✓' if draft.enable else '–')
        elif kind == 'swatch':
            box(x+2, y+2, w, w, (.36, .36, .35, 1))
            box(x, y, w, w, TEXT)
            box(x+1, y+1, w-2, w-2, tuple(draft.color[:3]) + (1,))
        else:
            editing = edit is not None and edit.item == item
            dark = kind == 'menu' or item.key in {'orientation', 'color'}
            if dark:
                outlined(x, y, w, 20, DARK_FIELD)
            if editing:
                box(x+4, y+2, w-7, 16, FIELD)
            value = value_of(draft, item)
            if item.key in {'rate_type', 'shape'}:
                label = draft.bl_rna.properties[item.key].enum_items[value].name
            elif kind == 'menu':
                label = f'State {value}'
            else:
                label = edit.text if editing else format(value, '.5g') if isinstance(value, float) else str(value)
            text(x+6, y, label, LIGHT_TEXT if dark and not editing else TEXT)
            if editing:
                box(x, y+18, w, 2, ACCENT)
            if kind == 'menu':
                text(x+w-18, y, '▾', MUTED)
    if not collapsed and not valid_emission(draft):
        text(16, 754, 'Use a nonzero direction and an ordered angle range', KEYED, 11)


def open_popup(context, item, *, animation=False):
    draft = context.screen.openxsi_emission_draft

    def build(menu, _context):
        layout = menu.layout
        if animation:
            for label, action, option in (
                ('Set Key', 'key_emission_parameter', {}),
                ('Remove Key', 'key_emission_parameter', {'remove': True}),
                ('Previous Key', 'jump_emission_key', {'forward': False}),
                ('Next Key', 'jump_emission_key', {'forward': True}),
                ('Restore Default', 'reset_emission_parameter', {}),
            ):
                op = layout.operator('openxsi.' + action, text=label)
                op.parameter, op.component = item.key, item.index
                for key, value in option.items():
                    setattr(op, key, value)
        else:
            layout.prop(draft, item.key, index=item.index)


    title = draft.bl_rna.properties[item.key].name
    context.window_manager.popup_menu(build, title=title)


class OPENXSI_OT_emission_choices(bpy.types.Operator):
    bl_idname = 'openxsi.emission_choices'
    bl_label = 'Emitter Choices'

    parameter: bpy.props.EnumProperty(items=(
        ('state', 'State ID', ''),
        ('rate_type', 'Select Rate Type', ''),
        ('shape', 'Shape', ''),
    ))

    def invoke(self, context, _event):
        if not context.screen or not context.screen.get(EMISSION_WINDOW):
            return {'CANCELLED'}
        return context.window_manager.invoke_popup(self, width=250)

    def draw(self, context):
        draft = context.screen.openxsi_emission_draft
        layout = self.layout
        layout.label(text=draft.bl_rna.properties[self.parameter].name)
        if self.parameter == 'state':
            for state in sorted({0, 1, 2, draft.state}):
                icon = 'RADIOBUT_ON' if state == draft.state else 'RADIOBUT_OFF'
                layout.operator('openxsi.set_emission_state', text=f'State {state}', icon=icon).state = state
            layout.prop(draft, 'state', text='Custom ID')
        else:
            for option in draft.bl_rna.properties[self.parameter].enum_items:
                layout.prop_enum(draft, self.parameter, option.identifier)

    def execute(self, _context):
        return {'FINISHED'}


class OPENXSI_OT_emission_color_picker(bpy.types.Operator):
    bl_idname = 'openxsi.emission_color_picker'
    bl_label = 'Emitter Color'

    def invoke(self, context, _event):
        if not context.screen or not context.screen.get(EMISSION_WINDOW):
            return {'CANCELLED'}
        return context.window_manager.invoke_popup(self, width=260)

    def draw(self, context):
        draft = context.screen.openxsi_emission_draft
        self.layout.template_color_picker(draft, 'color', value_slider=True)
        self.layout.prop(draft, 'color', text='RGBA')

    def execute(self, _context):
        return {'FINISHED'}


def emission_snapshot(context):
    import particle_workflows as particles

    obj = context.screen.openxsi_emission_object
    return particles.config(obj) if obj else None


def commit_emission_edit(context, before, label):
    if emission_snapshot(context) != before:
        from ice_native_canvas import push_canvas_undo

        push_canvas_undo(label)


class OPENXSI_OT_emission_canvas(bpy.types.Operator):
    bl_idname = 'openxsi.emission_canvas'
    bl_label = 'Emitter Editor'

    def invoke(self, context, _event):
        self.drag = None
        self.window_pointer = context.window.as_pointer()
        ACTIVE[self.window_pointer] = self
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def finish_edit(self, context, *, commit=True):
        pointer = context.window.as_pointer()
        edit = OPEN_EDITS.pop(pointer, None)
        if edit is None or not commit:
            return True
        draft = context.screen.openxsi_emission_draft
        try:
            value = float(edit.text)
            if not math.isfinite(value):
                raise ValueError
        except ValueError:
            OPEN_EDITS[pointer] = edit
            self.report({'WARNING'}, 'Enter a finite number')
            return False
        prop = draft.bl_rna.properties[edit.item.key]
        before = emission_snapshot(context)
        assign(draft, edit.item, max(prop.hard_min, min(prop.hard_max, value)))
        commit_emission_edit(context, before, 'Edit Emitter Parameter')
        return True

    def edit_input(self, context, event, edit):
        if event.value != 'PRESS':
            return False
        if event.type == 'ESC':
            self.finish_edit(context, commit=False)
        elif event.type in {'RET', 'NUMPAD_ENTER'}:
            self.finish_edit(context)
        elif event.type == 'A' and event.ctrl:
            edit.replace = True
        elif event.type == 'V' and event.ctrl:
            incoming = context.window_manager.clipboard.strip()
            if len(incoming) <= 32:
                edit.text, edit.replace = incoming, False
        elif event.type in {'BACK_SPACE', 'DEL'}:
            edit.text = '' if edit.replace else edit.text[:-1]
            edit.replace = False
        elif character := edit_character(event):
            if edit.replace or len(edit.text) < 32:
                edit.text = character if edit.replace else edit.text + character
                edit.replace = False
        else:
            return False
        context.area.tag_redraw()
        return True

    def cancel(self, _context):
        if ACTIVE.get(self.window_pointer) == self:
            ACTIVE.pop(self.window_pointer, None)
            OPEN_EDITS.pop(self.window_pointer, None)

    def modal(self, context, event):
        if (ACTIVE.get(self.window_pointer) != self or not context.screen
                or not context.screen.get(EMISSION_WINDOW)):
            self.cancel(context)
            return {'FINISHED'}
        if context.area is None or context.area.type != 'IMAGE_EDITOR' or context.region is None:
            return {'PASS_THROUGH'}
        draft = context.screen.openxsi_emission_draft
        if self.drag:
            item, origin, value, before = self.drag
            if event.type == 'MOUSEMOVE':
                prop = draft.bl_rna.properties[item.key]
                scale, _ = editor_geometry(context)
                delta = (event.mouse_x-origin)/(item.width*scale)
                if event.shift:
                    delta *= .1
                fraction = track_fraction(item.key, prop, value) + delta
                assign(draft, item, track_value(item.key, prop, fraction))
            elif event.type == 'ESC' and event.value == 'PRESS':
                assign(draft, item, value)
                self.drag = None
            elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                commit_emission_edit(context, before, 'Edit Emitter Parameter')
            else:
                return {'PASS_THROUGH'}
            context.area.tag_redraw()
            return {'RUNNING_MODAL'}

        edit = OPEN_EDITS.get(self.window_pointer)
        if edit and self.edit_input(context, event, edit):
            return {'RUNNING_MODAL'}
        if event.type not in {'LEFTMOUSE', 'RIGHTMOUSE'} or event.value != 'PRESS':
            return {'PASS_THROUGH'}
        scale, width = editor_geometry(context)
        x = (event.mouse_x-context.region.x)/scale
        y = (context.region.height-event.mouse_y+context.region.y)/scale
        item = next((item for item in controls(width)
                     if item.kind not in {'label', 'section', 'header'}
                     and (item.y < 75 or not context.screen.get('openxsi_emission_collapsed'))
                     and item.contains(x, y)), None)
        if edit and not self.finish_edit(context):
            return {'RUNNING_MODAL'}
        if item is None:
            context.area.tag_redraw()
            return {'PASS_THROUGH'}
        if event.type == 'RIGHTMOUSE':
            if item.kind in {'jump', 'tool'}:
                return {'PASS_THROUGH'}
            open_popup(context, item, animation=item.kind == 'key')
        elif item.kind == 'tool':
            if item.key == 'collapse':
                screen = context.screen
                screen['openxsi_emission_collapsed'] = not screen.get('openxsi_emission_collapsed', False)
            elif item.key == 'parent':
                open_root(context, context.screen.openxsi_emission_object)
            elif item.key in {'back', 'forward'}:
                navigate(context, item.key == 'forward')
            elif item.key == 'help':
                __import__('openxsi_docs').open_help('ice-and-particles', context=context)
            elif item.key == 'revert':
                bpy.ops.openxsi.revert_emitter_page()
            else:
                def build(menu, _context):
                    if item.key == 'keys':
                        for label, forward in (('Previous Emitter Key', False), ('Next Emitter Key', True)):
                            menu.layout.operator('openxsi.jump_emission_key', text=label).forward = forward
                    else:
                        menu.layout.label(text='Click a value to type. Drag its track to adjust.')
                        menu.layout.label(text='Right-click a key indicator for animation commands.')
                context.window_manager.popup_menu(build, title='Emitter Keys' if item.key == 'keys' else 'Emit from Position')
        elif item.kind == 'menu':
            bpy.ops.openxsi.emission_choices('INVOKE_DEFAULT', parameter=item.key)
        elif item.kind == 'swatch':
            bpy.ops.openxsi.emission_color_picker('INVOKE_DEFAULT')
        elif item.kind == 'number':
            OPEN_EDITS[self.window_pointer] = NumberEdit(item, numeric_text(value_of(draft, item)))
        elif item.kind == 'track':
            self.drag = (item, event.mouse_x, value_of(draft, item), emission_snapshot(context))
        elif item.kind == 'key':
            bpy.ops.openxsi.key_emission_parameter(parameter=item.key, component=item.index)
        elif item.kind == 'jump':
            bpy.ops.openxsi.jump_emission_key(forward=bool(item.index))
        elif item.kind == 'toggle':
            before = emission_snapshot(context)
            draft.enable = not draft.enable
            commit_emission_edit(context, before, 'Toggle Emitter')
        else:
            open_popup(context, item)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}


def prune_windows(context):
    import emission_window_chrome
    windows = context.window_manager.windows
    emission_window_chrome.prune(windows)
    for window in windows:
        if window.screen.get(EMISSION_WINDOW):
            area = window.screen.areas[0]
            if area.type == 'IMAGE_EDITOR' and area.spaces.active.show_region_hud:
                with context.temp_override(window=window, area=area, region=None):
                    area.spaces.active.show_region_hud = False
                area.tag_redraw()
            emission_window_chrome.apply(window)
    live = {window.as_pointer() for window in windows}
    for pointer in PAGES.keys() - live:
        PAGES.pop(pointer, None)
        BASELINES.pop(pointer, None)
    for pointer in ACTIVE.keys() - live:
        ACTIVE.pop(pointer)
        OPEN_EDITS.pop(pointer, None)


def finish_window(context, window):
    import emission_window_chrome
    emission_window_chrome.restore(window)
    pointer = window.as_pointer()
    operator = ACTIVE.pop(pointer, None)
    if operator is not None:
        with context.temp_override(window=window, area=window.screen.areas[0], region=None):
            operator.finish_edit(context)
    OPEN_EDITS.pop(pointer, None)


def activate(window):
    obj = window.screen.openxsi_emission_object
    PAGES.setdefault(window.as_pointer(), PageHistory()).visit(obj)
    save_baseline(window, obj)
    area = window.screen.areas[0]
    area.type = 'IMAGE_EDITOR'
    area.spaces.active.show_region_header = False
    area.spaces.active.show_region_ui = False
    area.spaces.active.show_region_toolbar = False
    region = next(region for region in area.regions if region.type == 'WINDOW')
    with bpy.context.temp_override(window=window, area=area, region=region):
        area.spaces.active.show_region_hud = False
        bpy.ops.openxsi.emission_canvas('INVOKE_DEFAULT')
    import emission_window_chrome
    emission_window_chrome.apply(window)


def register():
    bpy.utils.register_class(OPENXSI_OT_revert_emitter_page)
    bpy.utils.register_class(OPENXSI_OT_emission_choices)
    bpy.utils.register_class(OPENXSI_OT_emission_color_picker)
    bpy.utils.register_class(OPENXSI_OT_emission_canvas)
    if not bpy.app.background:
        bpy.types.SpaceImageEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')














