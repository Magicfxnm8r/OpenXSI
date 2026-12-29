"""ICE Tree workspace chrome around the native geometry graph."""
from dataclasses import dataclass, field
from math import cos, pi, sin

from time import monotonic
from types import SimpleNamespace

import bpy
from bpy_extras.io_utils import ImportHelper
from xml.etree.ElementTree import ParseError
import emission_tree_view
import ice_native_canvas
import ice_imported_topology
import compound_graph


from pathlib import Path
import json
import os


_AUDIT = json.loads(Path(__file__).with_name('ice_catalog.json').read_text(encoding='utf-8'))
TOOL_CATALOG = _AUDIT['tools']
TASK_CATALOG = {f'{task} / {category}': names
                for task, categories in _AUDIT['tasks'].items()
                for category, names in categories.items()
                if task != 'Blender'}
ENTRIES = _AUDIT['entries']
SOURCE_KINDS = {name.casefold(): entry.get('source_kind', 'node') for name, entry in ENTRIES.items()}
SOFTIMAGE_ROOT = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Autodesk' / 'Softimage 2015 SP2'
for _entry in ENTRIES.values():
    if (_compound := _entry.get('factory_compound')) and not (SOFTIMAGE_ROOT / _compound).is_file():
        _entry.pop('node', None)
        _entry['status'] = 'unsupported'
TITLE_FONT = None
CONSTRUCTION = (
    ('Secondary Shape Modeling', (.45,.16,.14,1)),
    ('Animation', (.12,.39,.28,1)),
    ('Shape Modeling', (.15,.35,.55,1)),
    ('Modeling', (.37,.27,.45,1)),
)


@dataclass
class Pane:
    tab: str = 'Tool'
    task_filter: str = 'Particles'
    category: str = 'Math Basic'
    search: str = ''
    search_original: str | None = None
    search_caret: int = 0
    search_select_all: bool = False
    left_width: float | None = None
    right_width: float | None = None
    panel_drag: tuple | None = None
    favorites: set = field(default_factory=set)
    scroll_drag: tuple | None = None
    pointer: str = 'canvas'
    wire_pointer: tuple | None = None
    show_unsupported: bool = True
    show_overview: bool = True
    category_offset: int = 0
    ice_catalog_drag: tuple | None = None
    detail_offset: int = 0
    hierarchy_offset: int = 0
    hierarchy_selection: tuple | None = None
    material_preview: tuple | None = None
    material_view: SimpleNamespace | None = None
    hierarchy_x: float = 0.
    hierarchy_drag: tuple | None = None
    last_card: tuple | None = None
    last_legolize_click: tuple | None = None
    last_tree_click: tuple | None = None
    zoom: float = 1.
    pan: tuple = (0., 0.)
    owner: int = 0
    compound_path: list = field(default_factory=list)
    compound_hover: str | None = None
    wire_preview: tuple | None = None
    selected: set = field(default_factory=set)
    gesture: tuple | None = None
    preview: dict | None = None
    marquee: tuple | None = None
    tool: str = 'SELECT'
    held_tool: str = ''
    snap: bool = False
    imported: ice_native_canvas.View = field(default_factory=ice_native_canvas.View)
    native_canvas: bool = False
    runtime_owner: int | None = None
    folded: set = field(default_factory=set)


FLOATING = 'openxsi_floating_ice_tree'
PANES = {}
WINDOWS = set()


def open_floating(context):
    from creation_properties_window import open_properties

    previous = next((window for window in context.window_manager.windows
                     if window.scene == context.scene and window.screen.get(FLOATING)), None)
    if previous:
        handle = previous.screen.get('openxsi_settings_hwnd')
        if handle:
            from quit_guard import focus_owner
            focus_owner(handle)
        previous.screen.areas[0].tag_redraw()
        return {'FINISHED'}
    screen = open_properties(context,FLOATING,'ICE Tree - OpenXSI',1280,560,remember_handle=True)
    if screen is None:
        return {'CANCELLED'}
    window = next(window for window in context.window_manager.windows if window.screen == screen)
    area = screen.areas[0]
    area.type = 'NODE_EDITOR'
    area.ui_type = 'GeometryNodeTree'
    region = next(region for region in area.regions if region.type=='WINDOW')
    with context.temp_override(window=window,area=area,region=region):
        prepare(context)

    window_id, area_id = window.as_pointer(),area.as_pointer()
    caption_checks = 0
    def settle():
        nonlocal caption_checks
        current = next((w for w in bpy.context.window_manager.windows if w.as_pointer()==window_id), None)
        if current is None or not current.screen.get(FLOATING):
            PANES.pop(area_id,None)
            WINDOWS.discard(window_id)
            return None
        handle = current.screen.get('openxsi_settings_hwnd')
        if handle and caption_checks < 3:
            from creation_properties_window import set_caption
            set_caption(handle, 'ICE Tree - OpenXSI')
        caption_checks += 1
        return .75
    bpy.app.timers.register(settle,first_interval=.15)
    return {'FINISHED'}


def active(context):
    area = context.area
    return bool(area and area.ui_type == 'GeometryNodeTree' and area.as_pointer() in PANES)


def prepare(context):
    area = context.area
    PANES.setdefault(area.as_pointer(), Pane())
    area.spaces.active.show_region_header = True
    area.spaces.active.show_region_toolbar = False
    area.spaces.active.show_region_ui = False
    window = context.window.as_pointer()
    if not bpy.app.background and window not in WINDOWS:
        bpy.ops.openxsi.ice_tree_input('INVOKE_DEFAULT')


def draw_header(header, context):
    from xsi_layout import viewport_selector

    layout = header.layout
    if context.screen.get(FLOATING):
        layout.label(text='ICE Tree')
    else:
        viewport_selector(layout, 'ICE Tree')
    layout.separator()
    layout.menu('OPENXSI_MT_ice_create', text='Create')
    layout.menu('OPENXSI_MT_ice_show', text='Show')
    layout.menu('OPENXSI_MT_ice_tools', text='Tools')
    layout.menu('OPENXSI_MT_ice_nodes', text='Nodes')
    layout.menu('OPENXSI_MT_ice_compounds', text='Compounds')
    layout.menu('OPENXSI_MT_ice_user_tools', text='User Tools')
    layout.separator()
    if context.space_data:
        layout.prop(context.space_data, 'pin', text='')
    layout.operator('openxsi.ice_frame_workflow', text='', icon='VIEWZOOM')
    layout.operator('node.group_edit', text='', icon='TRIA_LEFT').exit = True
    layout.operator('openxsi.ice_attributes', text='Attr. Editor')
    layout.menu('OPENXSI_MT_ice_tools', text='', icon='QUESTION')
    layout.separator_spacer()
    layout.operator('screen.screen_full_area', text='',
                    icon='FULLSCREEN_EXIT' if context.screen.show_fullscreen else 'FULLSCREEN_ENTER')


def created_tree_modifiers(obj):
    return {mod.name: mod for mod in obj.modifiers if mod.type == 'NODES'
            and mod.node_group and mod.node_group.get('openxsi_created_ice_tree')}


def hierarchy(root, folded, source=None, scene=None):
    if not root:
        return []

    if emission_tree_view.applies(root):
        ink = (.18,.21,.25,1)
        opened = root.name not in folded
        result = [(0, ('- ' if opened else '+ ') + root.name, ink, root.name)]
        if opened:
            result.append((1, 'Point Cloud', ink, None))
            for index, stage in enumerate(emission_tree_view.STAGES):
                result.append((2, stage, (.32,.34,.37,1), None))
                if index == 2:
                    result.extend((2, name, ink, None) for name in created_tree_modifiers(root))
                    result.append((2, root.get('openxsi_ice_tree_name', 'ICE Tree'), ink, None))
            result.extend((1, name, ink, None) for name in ('Particle Display', 'Simulation Settings'))
            result.extend((1, mat.name, HIERARCHY_MATERIAL, mat.name)
                          for mat in dict.fromkeys(slot.material for slot in root.material_slots if slot.material))
        return result

    if source:
        ink = (.16,.18,.19,1)
        owner = source.record['object']
        tree_key = source.record['root']['id']
        rows = [(0, ('+ ' if owner in folded else '− ') + owner, ink, owner)]
        if owner in folded:
            return rows
        cloud_key = tree_key + '/primitive'
        rows.append((1, ('+ ' if cloud_key in folded else '- ') + 'Point Cloud', ink, cloud_key))
        if cloud_key not in folded:
            for index, stage in enumerate(emission_tree_view.STAGES):
                color = dict(CONSTRUCTION).get(stage, (.40,.37,.45,1))
                rows.append((2, stage, color, None))
                if index == 2:
                    rows.extend((2, name, ink, None) for name in created_tree_modifiers(root))
                    rows.append((2, source.name, ink, None))
        rows.extend((1, title, ink, None) for title in ('Particle Display', 'Simulation Settings'))
        materials = {slot.material.name: slot.material.name for slot in root.material_slots if slot.material}
        if scene and scene.get('openxsi_fabric_shaver_review') and owner == 'pointcloud':
            for obj in scene.objects:
                if obj.get('openxsi_native_ice_owner') != owner:
                    continue
                for modifier in obj.modifiers:
                    group = modifier.node_group if modifier.type == 'NODES' else None
                    if group and any(node.bl_idname == 'GeometryNodeSetMaterial'
                                     and (material := node.inputs['Material'].default_value)
                                     and material.name.startswith('Fabric Shaver | Procedural Particle Color')
                                     for node in group.nodes):
                        # Source hierarchy label observed in the native Shaver scene.
                        materials['Material2'] = material.name
        rows.extend((1, name, HIERARCHY_MATERIAL, target) for name,target in materials.items())
        return rows

    def branch(obj, level):
        expanded = obj.name not in folded
        yield (level, ('- ' if expanded else '+ ') + obj.name.rsplit(':', 1)[-1],
               (.11,.14,.17,1), obj.name)
        if expanded:
            if obj.type == 'MESH':
                yield level+1, 'Polygon Mesh', (.18,.21,.25,1), None
                for label, color in CONSTRUCTION:
                    yield level+2, label, color, None
            for name in created_tree_modifiers(obj):
                yield level+2, name, (.18,.21,.25,1), None
            for material in dict.fromkeys(slot.material for slot in obj.material_slots if slot.material):
                yield level+1, material.name, HIERARCHY_MATERIAL, material.name
            for child in sorted(obj.children, key=lambda item: item.name.casefold()):
                yield from branch(child, level+1)

    return list(branch(root, 0))


def bounds(width, scale, pane=None):
    left = min(352*scale,width*.28)
    right = min(242*scale,width*.22)
    if pane and pane.left_width is not None:
        left = min(pane.left_width*scale,width*.40)
    if pane and pane.right_width is not None:
        right = min(pane.right_width*scale,width*.34)
    return left,right


def search_event(pane, event):
    if event.type == 'WINDOW_DEACTIVATE':
        pane.search_original = None
        return False
    if event.type in {'LEFTMOUSE','RIGHTMOUSE','MIDDLEMOUSE'}:
        if event.value == 'PRESS':
            pane.search_original = None
        return False
    if event.value != 'PRESS':
        return False
    if event.type == 'ESC':
        pane.search = pane.search_original
        pane.search_original = None
    elif event.type in {'RET','NUMPAD_ENTER','TAB'}:
        pane.search_original = None
    elif event.ctrl and event.type == 'A':
        pane.search_select_all = True
    elif event.type in {'LEFT_ARROW','RIGHT_ARROW','HOME','END'}:
        pos = pane.search_caret
        pane.search_caret = {'LEFT_ARROW':max(0,pos-1), 'RIGHT_ARROW':min(len(pane.search),pos+1),
                             'HOME':0, 'END':len(pane.search)}[event.type]
        pane.search_select_all = False
    elif event.type in {'BACK_SPACE','DEL'} or (
            event.unicode and event.unicode.isprintable() and not (event.ctrl or event.alt or event.oskey)):
        value = pane.search
        pos = pane.search_caret
        start,end = (0,len(value)) if pane.search_select_all else (pos,pos)
        insert = ''
        if event.type == 'BACK_SPACE' and start == end:
            start = max(0,start-1)
        elif event.type == 'DEL' and start == end:
            end += 1
        elif event.type not in {'BACK_SPACE','DEL'}:
            insert = event.unicode
        pane.search = value[:start]+insert+value[end:]
        pane.search_caret = start+len(insert)
        pane.search_select_all = False
    else:
        return False
    pane.detail_offset = 0
    return True


TASK_NAMES = ('Crowds', 'Deformation', 'Lagoa', 'Particles', 'Syflex', 'Topology')

def _task_listing(pane):
    prefix = pane.task_filter + ' / '
    return {k[len(prefix):]: v for k, v in TASK_CATALOG.items() if k.startswith(prefix)}

def catalog(pane):
    listing = TOOL_CATALOG if pane.tab == 'Tool' else _task_listing(pane)
    if not pane.show_unsupported:
        listing = {category: usable for category, names in listing.items()
                   if (usable := [name for name in names if ENTRIES[name].get('node')])}
    category = pane.category
    if pane.search or category in {'Favorites', 'All Nodes'}:
        scope = (TOOL_CATALOG, TASK_CATALOG) if pane.tab == 'Tool' else (listing,)
        available = {name for groups in scope
                     for names in groups.values() for name in names
                     if pane.show_unsupported or ENTRIES[name].get('node')}
        if pane.search:
            query = pane.search.casefold()
            details = sorted(name for name in available if query in name.casefold())
        elif category == 'Favorites':
            details = sorted(pane.favorites & available)
        else:
            details = sorted(available)
    else:
        details = listing.get(category, next(iter(listing.values()), ()))
    prefix_rows = [] if pane.tab == 'Tool' else [f'TASK_SELECT:{pane.task_filter}']
    return [*prefix_rows, 'Favorites', 'All Nodes', *listing], details

def catalog_rows(pane):
    categories, details = catalog(pane)
    active_listing = TOOL_CATALOG if pane.tab == 'Tool' else _task_listing(pane)
    if not pane.show_unsupported:
        active_listing = {c: u for c, names in active_listing.items()
                          if (u := [n for n in names if ENTRIES[n].get('node')])}
    remaining = set(details)
    rows = []
    real_cats = [c for c in categories if not c.startswith('TASK_SELECT:')]
    category = pane.category if pane.category in real_cats else next(iter(real_cats[2:]), None)
    groups = active_listing.items()
    if not pane.search and category in active_listing:
        groups = [(category, active_listing[category])]
    for title, names in groups:
        section = [name for name in names if name in remaining]
        if section:
            rows.append((title, True))
            rows.extend((name, False) for name in section)
            remaining.difference_update(section)
    if remaining:
        for name in sorted(remaining):
            rows.append((name, False))
    return categories, rows


def pane_hierarchy(context, pane):
    source = ice_imported_topology.graph(context, pane.imported)
    return source, hierarchy(context.active_object,pane.folded,source,context.scene)


def workflow_owner(pane, obj):
    if pane.owner != obj.session_uid:
        pane.owner = obj.session_uid
        pane.selected.clear()
        pane.compound_path.clear()
        pane.compound_hover = pane.wire_preview = None
        pane.gesture = pane.preview = pane.marquee = pane.last_card = None
    while pane.compound_path and not compound_graph.is_compound(obj,pane.compound_path[-1]):
        pane.compound_path.pop()
        pane.selected.clear()


def apply_selection(pane, keys, event):
    if event.shift and event.ctrl:
        pane.selected.difference_update(keys)
    elif event.ctrl:
        pane.selected.symmetric_difference_update(keys)
    elif event.shift:
        pane.selected.update(keys)
    else:
        pane.selected = set(keys)


def frame_workflow(pane, obj, left, right, height, scale, selected=False):
    graph = compound_graph.view(obj,pane.compound_path)
    layout = graph.layout
    wanted = pane.selected if selected and pane.selected else layout
    def extent():
        boxes = [box for key, _, _, _, box in emission_tree_view.cards(
            left,right,height,scale,pane.zoom,pane.pan,layout,emission_tree_view.detail_modes(obj),emission_tree_view.collapsed_groups(obj),graph) if key in wanted]
        return (min(x for x,y,w,h in boxes), max(x+w for x,y,w,h in boxes),
                min(y-h for x,y,w,h in boxes), max(y for x,y,w,h in boxes))
    pane.pan = (0.,0.)
    pane.zoom = 1.
    x1,x2,y1,y2 = extent()
    pane.zoom = min(2., max(.15,min((right-left-24)/max(1,x2-x1),(height-24)/max(1,y2-y1))))
    x1,x2,y1,y2 = extent()
    pane.pan = ((left+right-x1-x2)/2,(height-y1-y2)/2)


def overview(left,right,height,scale,layout):
    if right-left < 160*scale or height < 100*scale:
        return None
    x0,y0 = right-122*scale,height-62*scale
    x1,y1 = right-9*scale,height-9*scale
    lo = min(x for x,y in layout.values())-12
    hi = max(x+emission_tree_view.WIDTHS.get(key,165) for key,(x,y) in layout.items())+12
    top = min(y for x,y in layout.values())-10
    bottom = max(y+95 for x,y in layout.values())+10
    unit = min((x1-x0)/(hi-lo),(y1-y0)/(bottom-top))
    return x0,y0,x1,y1,lo,top,unit


def overview_pan(pane,x,y,left,right,height,scale,mini):
    x0,y0,x1,y1,lo,top,mini_unit = mini
    gx = lo+(max(x0,min(x1,x))-x0)/mini_unit
    gy = top+(y1-max(y0,min(y1,y)))/mini_unit
    unit = emission_tree_view.graph_scale(left,right,height,scale)*pane.zoom
    pane.pan = ((emission_tree_view.EXTENT/2-gx)*unit, height*.5-height*.78+gy*unit)


def switch_compound(pane, obj, region, left, right, scale, key=None):
    if key is None:
        if not pane.compound_path:
            return
        pane.compound_path.pop()
    else:
        pane.compound_path.append(key)
    pane.selected.clear()
    pane.compound_hover = pane.last_card = pane.gesture = pane.wire_preview = None
    frame_workflow(pane,obj,left,right,region.height,scale)


def compound_context_menu(context, area, region, can_create, key):
    def menu(self, _context):
        if can_create:
            self.layout.operator('openxsi.ice_create_compound',text='Create Compound')
        if key:
            self.layout.operator('openxsi.ice_open_compound',text='Edit Compound').key = key
    with context.temp_override(area=area,region=region):
        context.window_manager.popup_menu(menu,title='ICE Compound')


def wire_context_menu(context,area,region,wire):
    def draw(menu,_context):
        action=menu.layout.operator('openxsi.ice_edit_wire',text='Disconnect')
        action.wire=wire
        action.connected=False
    with context.temp_override(area=area,region=region):
        context.window_manager.popup_menu(draw,title='ICE Connection')


def workflow_event(context, area, region, pane, obj, event, x, y, left, right, scale):
    workflow_owner(pane,obj)
    height = region.height
    graph = compound_graph.view(obj,pane.compound_path)
    layout = graph.layout
    mini = overview(left,right,height,scale,layout) if pane.show_overview else None
    modes = emission_tree_view.detail_modes(obj)
    collapsed = emission_tree_view.collapsed_groups(obj)
    boxes = list(emission_tree_view.cards(left,right,height,scale,pane.zoom,pane.pan,layout,modes,collapsed,graph))
    key = next((key for key,_,_,_,(bx,by,bw,bh) in reversed(boxes)
                if bx<=x<=bx+bw and by-bh<=y<=by),None)
    unit = emission_tree_view.graph_scale(left,right,height,scale)*pane.zoom
    sockets = emission_tree_view.socket_positions(boxes,modes,unit)
    socket = next((port for port,(px,py) in sockets.items()
                   if (x-px)**2+(y-py)**2 <= max(5.,4.5*unit)**2),None)
    badge = None
    if pane.compound_hover:
        for node,_,_,_,box in boxes:
            if node == pane.compound_hover:
                cx,cy,radius = compound_graph.entry_button(box,unit)
                if (x-cx)**2+(y-cy)**2 <= (radius+3)**2:
                    badge = node
                break
    if not pane.gesture and event.type=='MOUSEMOVE':
        hover = badge or (key if key and compound_graph.is_compound(obj,key) and not graph.trace else None)
        if hover != pane.compound_hover:
            pane.compound_hover = hover
            area.tag_redraw()
        return {'PASS_THROUGH'}
    if not pane.gesture and pane.held_tool=='RECT' and event.value=='PRESS':
        if event.type in {'LEFTMOUSE','RIGHTMOUSE'}:
            pane.gesture = ('ZOOM',x,y,None,event.type,None)
            return {'RUNNING_MODAL'}
    if not pane.gesture and pane.held_tool=='PAN' and event.value=='PRESS':
        if event.type=='ESC':
            pane.tool = 'SELECT'
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'}:
            kind = 'PAN' if event.type=='LEFTMOUSE' else 'HOLD_ZOOM'
            gesture = (kind,x,y,pane.pan,event.type,None)
            pane.gesture = gesture
            if kind=='HOLD_ZOOM':
                def zoom(rate):
                    old = pane.zoom
                    pane.zoom = min(4.,max(.15,old*rate))
                    ratio = pane.zoom/old
                    cx,cy = (left+right)/2,height*.78
                    px,py = pane.pan
                    pane.pan = (x-cx+(cx+px-x)*ratio,y-cy+(cy+py-y)*ratio)
                ice_native_canvas.hold_navigation_zoom(
                    area,lambda: pane.gesture is gesture,zoom,event.type)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
    if not pane.gesture and event.value=='PRESS':
        if event.type=='LEFTMOUSE' and pane.compound_path and x<left+105 and y>height-28:
            switch_compound(pane,obj,region,left,right,scale)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'LEFTMOUSE','MIDDLEMOUSE'} and badge:
            switch_compound(pane,obj,region,left,right,scale,badge)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type=='I' and len(pane.selected)==1:
            target = next(iter(pane.selected))
            if not graph.trace and compound_graph.is_compound(obj,target):
                switch_compound(pane,obj,region,left,right,scale,target)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
    if not pane.gesture and event.value=='PRESS' and socket and pane.tool=='SELECT':
        node,index,output = socket
        if event.type=='LEFTMOUSE' and output and any(edge[0]==node and edge[2]==index for edge in graph.candidates):
            pane.gesture = ('WIRE',x,y,socket,event.type,None)
            pane.wire_preview = (sockets[socket],(x,y))
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE' and not output:
            edge = next((edge for edge in graph.links if (edge[1],edge[3],False)==socket),None)
            if edge:
                pane.gesture = ('DISCONNECT',x,y,graph.candidates[edge],event.type,None)
                pane.wire_preview = (sockets[socket],(x,y))
                return {'RUNNING_MODAL'}
        if event.type=='RIGHTMOUSE':
            edge = next((edge for edge in graph.links if
                         (edge[0],edge[2],True)==socket or (edge[1],edge[3],False)==socket),None)
            if edge is not None:
                wire_context_menu(context,area,region,graph.candidates[edge])
                return {'RUNNING_MODAL'}
    if pane.gesture:
        kind, ox, oy, initial, button, selection_mode = pane.gesture
        if event.type=='ESC' and event.value=='PRESS':
            pane.gesture = pane.preview = pane.marquee = pane.wire_preview = None
        elif event.type=='MOUSEMOVE':
            if kind in {'WIRE','DISCONNECT'}:
                pane.wire_preview = (sockets.get(initial,(ox,oy)),(x,y))
            elif kind=='MOVE' and (pane.preview is not None or abs(x-ox)+abs(y-oy)>3):
                unit = emission_tree_view.graph_scale(left,right,height,scale)*pane.zoom
                pane.preview = {k:(px+(x-ox)/unit,py-(y-oy)/unit) if k in pane.selected else (px,py)
                                for k,(px,py) in initial.items()}
                pane.last_card = None
            elif kind=='OVERVIEW':
                overview_pan(pane,x,y,left,right,height,scale,initial)
            elif kind in {'BOX','ZOOM'}:
                pane.marquee = (ox,oy,x,y)
            elif kind=='PAN':
                pane.pan = (initial[0]+x-ox,initial[1]+y-oy)
        elif event.type==button and event.value=='RELEASE':
            if kind=='WIRE' and socket and not socket[2]:
                wire = graph.candidates.get((initial[0],socket[0],initial[1],socket[1]))
                if wire:
                    with context.temp_override(area=area,region=region):
                        commit_workflow_wire(wire, connected=True)
            elif kind=='DISCONNECT' and not socket and not key and left <= x < right and 0 <= y < height and abs(x-ox)+abs(y-oy)>5:
                with context.temp_override(area=area,region=region):
                    commit_workflow_wire(initial, connected=False)
            elif kind=='MOVE' and pane.preview is not None:
                if obj.is_editable:
                    layout = pane.preview
                    if pane.snap:
                        layout = {k: grid_position(xy) if k in pane.selected else xy for k,xy in layout.items()}
                    commit_layout(context,area,region,layout)
            elif kind=='ZOOM' and pane.marquee and abs(x-ox)>4 and abs(y-oy)>4:
                width = right-left
                factor = min(width/abs(x-ox),height/abs(y-oy))
                old = pane.zoom
                pane.zoom = max(.15,min(4.,old*(factor if button=='LEFTMOUSE' else 1/factor)))
                ratio = pane.zoom/old
                cx,cy = (left+right)/2,height*.78
                pane.pan = ((cx+pane.pan[0]-(x+ox)/2)*ratio,
                            height/2-cy+(cy+pane.pan[1]-(y+oy)/2)*ratio)
            elif kind=='BOX' and pane.marquee:
                ax,bx = sorted((ox,x))
                ay,by = sorted((oy,y))
                hits = {k for k,_,_,_,(nx,ny,nw,nh) in boxes
                        if ax<=nx and nx+nw<=bx and ay<=ny-nh and ny<=by}
                apply_selection(pane,hits,selection_mode)
            pane.gesture = pane.preview = pane.marquee = pane.wire_preview = None
        else:
            return {'PASS_THROUGH'}
        area.tag_redraw()
        return {'RUNNING_MODAL'}
    if event.value not in {'PRESS','DOUBLE_CLICK'}:
        return {'PASS_THROUGH'}
    if event.type in {'A','F','HOME','SPACE','S'}:
        if event.type=='A' and event.ctrl:
            pane.selected = set(layout)
        elif event.type in {'A','F','HOME'} and not event.ctrl:
            frame_workflow(pane,obj,left,right,height,scale,event.type=='F')
        elif event.type in {'S','SPACE'}:
            pane.tool = {
                'SPACE': 'SELECT', 'S': 'PAN',
            }[event.type]
    elif event.type.startswith('WHEEL'):
        rate = 1.30 if event.ctrl else 1.06 if event.shift else 1.15
        old = pane.zoom
        pane.zoom = min(4.,max(.15,old*(rate if event.type=='WHEELUPMOUSE' else 1/rate)))
        factor = pane.zoom/old
        cx,cy = (left+right)/2,height*.78
        pane.pan = (x-cx+(cx+pane.pan[0]-x)*factor,y-cy+(cy+pane.pan[1]-y)*factor)
    elif event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'}:
        from types import SimpleNamespace
        if event.type=='LEFTMOUSE' and mini and mini[0]<=x<=mini[2] and mini[1]<=y<=mini[3]:
            overview_pan(pane,x,y,left,right,height,scale,mini)
            pane.gesture = ('OVERVIEW',x,y,mini,event.type,None)
        elif event.type=='RIGHTMOUSE':
            target = badge or (key if key and compound_graph.is_compound(obj,key) else None)
            can_create = len(pane.selected)>1 and not pane.selected & (compound_graph.BOUNDARIES | {'tree'})
            if not graph.trace and (target or can_create):
                compound_context_menu(context,area,region,can_create,target)
                return {'RUNNING_MODAL'}
            return {'PASS_THROUGH'}
        elif pane.tool=='PAN' or (event.type=='MIDDLEMOUSE' and key is None):
            pane.gesture = ('PAN',x,y,pane.pan,event.type,None)
        elif key is None:
            if not (event.ctrl or event.shift):
                pane.selected.clear()
            pane.last_card = None
            mode = SimpleNamespace(ctrl=event.ctrl,shift=event.shift)
            pane.gesture = ('BOX',x,y,None,event.type,mode)
        else:
            now = monotonic()
            previous = pane.last_card
            pane.last_card = (key,now)
            interval = context.preferences.inputs.mouse_double_click_time / 1000
            unit = emission_tree_view.graph_scale(left,right,height,scale)*pane.zoom
            _,_,rows,_,box = next(card for card in boxes if card[0]==key)
            group = emission_tree_view.group_at(rows,box,unit,x,y)
            bx,by,ex,ey = emission_tree_view.detail_button(box,unit)
            if event.type=='LEFTMOUSE' and key not in graph.extra and bx<=x<=ex and by<=y<=ey:
                if event.value=='PRESS' and obj.is_editable:
                    modes[key] = (modes[key]+1)%3
                    obj['openxsi_ice_node_details'] = modes
                pane.last_card = None
            elif event.type=='LEFTMOUSE' and group is not None and not (event.ctrl or event.shift):
                if event.value=='PRESS' and obj.is_editable:
                    collapsed.symmetric_difference_update({group})
                    obj['openxsi_ice_emitter_collapsed_groups'] = {name: True for name in collapsed}
                pane.last_card = None
            elif event.type=='LEFTMOUSE' and not (event.ctrl or event.shift) and (
                event.value=='DOUBLE_CLICK' or (previous and previous[0]==key and now-previous[1]<=interval)):
                pane.last_card = None
                with context.temp_override(area=area,region=region):
                    if key in graph.extra and compound_graph.is_compound(obj,key):
                        switch_compound(pane,obj,region,left,right,scale,key)
                    elif graph.trace:
                        owner = pane.compound_path[-1]
                        if owner=='root' and key in {'step','geometry'}:
                            owner = 'simulate'
                        emission_tree_view.inspect(context,obj,owner)
                    elif key not in graph.extra:
                        emission_tree_view.inspect(context,obj,key)
            else:
                if event.type=='MIDDLEMOUSE' or event.ctrl or event.shift or key not in pane.selected:
                    hits = {key}
                    if event.type=='MIDDLEMOUSE':
                        for _ in graph.links:
                            hits.update(source for source,target,_,_ in graph.links if target in hits)
                    apply_selection(pane,hits,event)
                if key in pane.selected and not graph.trace and key not in compound_graph.BOUNDARIES:
                    pane.gesture = ('MOVE',x,y,layout,event.type,None)
    else:
        return {'PASS_THROUGH'}
    area.tag_redraw()
    return {'RUNNING_MODAL'}


def sidebar_scrollbar(edge, height, scale, header, count, offset):
    top, bottom = height-header*scale, (30 if header == 0 else 16)*scale
    if top-bottom <= 1:
        return None
    visible = max(1, int((top-bottom)//(18*scale if header == 0 else CATALOG_ROW*scale)))
    maximum = max(0, count-visible)
    if not maximum:
        return None
    track = top-bottom
    thumb = min(track-1, max(8*scale, track*visible/count))
    travel = track-thumb
    return edge,bottom,top,thumb,travel,maximum,top-thumb-travel*min(offset,maximum)/maximum


def draw_sidebar_scrollbar(bar, scale, rect, rounded):
    if bar:
        edge,bottom,top,thumb,_,_,y = bar
        rect(edge,bottom,edge+8*scale,top,(.87,.87,.85,1))
        rounded(edge+2*scale,y,edge+6*scale,y+thumb,2*scale,(.50,.50,.48,1))


def scroll_sidebar(pane, field, y, grab, travel, maximum, top, thumb):
    fraction = (top-thumb-y+grab)/travel
    setattr(pane,field,round(maximum*max(0.,min(1.,fraction))))


CATALOG_ROW = 16
HIERARCHY_INDENT = 18
HIERARCHY_MATERIAL = (.23,.30,.49,1)


def hierarchy_inset(depth, scale, scroll):
    return (9+HIERARCHY_INDENT*depth)*scale-scroll


def preview_material(pane, obj):
    if obj and pane.material_preview and pane.material_preview[0] == obj.session_uid:
        return bpy.data.materials.get(pane.material_preview[1])
    return None


def draw_material_preview(pane, material, name, left, right, height, scale, rect, rounded, label):
    from material_manager import draw_clip
    from material_schematic import draw_graph

    def box(x,y,w,h,color):
        rect(x*scale,height-(y+h)*scale,(x+w)*scale,height-y*scale,color)

    def text(x,y,value,width=None):
        label(x*scale,height-(y+12)*scale,value,
              right-x*scale if width is None else width*scale)

    view = pane.material_view
    view.hits.clear()
    view.map = None
    draw_graph(view,material,right/scale,height/scale,scale,box,rounded,text,view.hits,draw_clip,
               left=left/scale,fit=True,output_name=name)
    label(left+8*scale,height-18*scale,'← ICE Tree',90*scale)
    if view.catalog_drag and view.catalog_pointer:
        x,y = view.catalog_pointer
        if left/scale <= x < right/scale:
            caption = next((caption for caption,kind in material_catalog(pane)
                            if kind == view.catalog_drag),'Shader Node')
            badge_width = min(145,right/scale-x)
            box(x,y,badge_width,21,(.70,.76,.73,1))
            text(x+5,y+4,caption,badge_width-10)
    cards = [hit[:4] for hit in view.hits if hit[4][0] == 'graph_node']
    if not cards or not pane.show_overview or right-left < 180*scale:
        return
    low_x,low_y = min(card[0] for card in cards),min(card[1] for card in cards)
    high_x,high_y = max(card[2] for card in cards),max(card[3] for card in cards)
    ratio = min(96/max(1,high_x-low_x),40/max(1,high_y-low_y))
    mx,my = right/scale-112,8
    ox = mx+(104-(high_x-low_x)*ratio)/2-low_x*ratio
    oy = my+(48-(high_y-low_y)*ratio)/2-low_y*ratio
    box(mx,my,104,48,(.78,.79,.77,1))
    for x0,y0,x1,y1 in cards:
        box(ox+x0*ratio,oy+y0*ratio,max(2,(x1-x0)*ratio),max(2,(y1-y0)*ratio),(.34,.38,.37,1))
    x0,y0 = max(mx,ox+left/scale*ratio),max(my,oy)
    x1,y1 = min(mx+104,ox+right/scale*ratio),min(my+48,oy+height/scale*ratio)
    if x1>x0 and y1>y0:
        for x,y,w,h in ((x0,y0,x1-x0,1),(x0,y1-1,x1-x0,1),(x0,y0,1,y1-y0),(x1-1,y0,1,y1-y0)):
            box(x,y,w,h,(.98,.98,.96,1))
    view.map = (mx,my,ox,oy,ratio)


def material_catalog(pane):
    from render_tree import matching_nodes

    return [entry for _,entries in matching_nodes(pane.search,'ALL') for entry in entries]


def material_preview_port(view, x, y, *, output=None):
    ports = [(key[1],(x-(a+c)/2)**2+(y-(b+d)/2)**2)
             for a,b,c,d,key in view.hits if key[0] == 'graph_port'
             and (output is None or key[1].is_output == output)
             and a-3 <= x <= c+3 and b-3 <= y <= d+3]
    return min(ports,key=lambda item:item[1])[0] if ports else None


def material_preview_wire(material, target, source=None):
    return ice_native_canvas.commit_canvas_edit(
        bpy.ops.openxsi.material_wire, 'Connect Shader' if source else 'Disconnect Shader',
        material=material.name,target_node=target.node.name,target_port=target.identifier,
        source_node=source.node.name if source else '',source_port=source.identifier if source else '')


class OPENXSI_OT_ice_move_shader_card(bpy.types.Operator):
    bl_idname = 'openxsi.ice_move_shader_card'
    bl_label = 'Move Shader Node'
    bl_options = {'UNDO', 'INTERNAL'}

    material: bpy.props.StringProperty()
    role: bpy.props.StringProperty()
    offset: bpy.props.FloatVectorProperty(size=2)

    def execute(self, context):
        material = bpy.data.materials.get(self.material)
        if not material or not material.is_editable or not material.node_tree or not material.node_tree.is_editable:
            return {'CANCELLED'}
        kind, _, name = self.role.partition(':')
        node = material.node_tree.nodes.get(name)
        if node is None or kind not in {'node', 'clip'}:
            return {'CANCELLED'}
        node['openxsi_ice_offset_' + kind] = tuple(self.offset)
        return {'FINISHED'}


def material_preview_input(pane, material, event, x, y, left, right, height):
    from material_schematic import NODE_DISPLAY_KEY, NODE_DISPLAY_MODES

    view = pane.material_view
    canvas = left <= x < right and 0 <= y < height
    if event.type == 'Z':
        if event.value == 'RELEASE':
            view.pan_key = False
            view.drag = None
        elif event.value == 'PRESS' and not (event.ctrl or event.alt or event.oskey):
            view.pan_key = True
    elif event.type == 'WINDOW_DEACTIVATE':
        view.pan_key = False
        view.drag = None
        if view.node_drag:
            view.graph_offsets.pop(view.node_drag[0], None)
        view.node_drag = None
        view.catalog_drag = view.graph_wire = None
    elif event.type == 'MOUSEMOVE' and view.drag:
        start_x,start_y,px,py = view.drag
        view.graph_pan = (px+x-start_x,py+y-start_y)
    elif event.type == 'MOUSEMOVE' and view.node_drag:
        role,start_x,start_y,dx,dy = view.node_drag
        if abs(x-start_x)>3 or abs(y-start_y)>3 or view.last_node_click is None:
            view.graph_offsets[role] = (dx+x-start_x,dy+y-start_y)
            view.last_node_click = None
    elif event.type == 'MOUSEMOVE' and view.graph_wire:
        view.graph_wire = (view.graph_wire[0],(x,y))
    elif event.type == 'MOUSEMOVE' and view.catalog_drag:
        view.catalog_pointer = (x,y)
    elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
        view.drag = None
        node_drag, view.node_drag = view.node_drag, None
        if node_drag:
            role, _, _, dx, dy = node_drag
            offset = view.graph_offsets.pop(role, (dx, dy))
            if offset != (dx, dy):
                ice_native_canvas.commit_canvas_edit(
                    bpy.ops.openxsi.ice_move_shader_card, 'Move Shader Node',
                    material=material.name, role=role, offset=offset)
        node_type,view.catalog_drag = view.catalog_drag,None
        wire,view.graph_wire = view.graph_wire,None
        disconnect,view.wire_origin = view.wire_origin,None
        if canvas and node_type:
            ice_native_canvas.commit_canvas_edit(
                bpy.ops.openxsi.render_tree_add_node, 'Add Shader Node', ice_preview=True,
                node_type=node_type,drop=True,canvas_position=(x,y))
        elif canvas and wire:
            origin = wire[0]
            destination = material_preview_port(view,x,y,output=not origin.is_output)
            if destination is not None:
                source,target = (origin,destination) if origin.is_output else (destination,origin)
                material_preview_wire(material,target,source)
            elif (disconnect and not origin.is_output and origin.is_linked
                  and abs(x-disconnect[0])+abs(y-disconnect[1])>5
                  and not any(key[0]=='graph_node' and a <= x <= c and b <= y <= d
                              for a,b,c,d,key in view.hits)):
                material_preview_wire(material,origin)
    elif canvas and event.type == 'RIGHTMOUSE' and event.value == 'PRESS' and not view.pan_key:
        if view.graph_wire:
            view.graph_wire = None
        elif material.is_editable and material.node_tree and material.node_tree.is_editable:
            target = material_preview_port(view,x,y,output=False)
            if target is None:
                target = next((key[2] for a,b,c,d,key in reversed(view.hits)
                               if key[0] == 'graph_wire_end' and a <= x <= c and b <= y <= d),None)
            if target is not None and target.is_linked:
                material_preview_wire(material,target)
    elif event.type == 'ESC' and event.value == 'PRESS':
        pane.material_preview = pane.material_view = pane.hierarchy_selection = None
    elif event.type == 'LEFTMOUSE' and event.value in {'PRESS','DOUBLE_CLICK'}:
        if x < left:
            if y < 24:
                if x >= 58:
                    pane.search_original = pane.search
                    pane.search_caret = len(pane.search)
                    pane.search_select_all = bool(pane.search)
                elif x >= 29:
                    pane.search = ''
            elif y >= 49:
                entries = material_catalog(pane)
                index = int((y-49)//CATALOG_ROW)+view.catalog_offset
                if index < len(entries):
                    view.catalog_drag = entries[index][1]
                    view.catalog_pointer = (x,y)
        elif view.pan_key:
            view.drag = (x,y,*view.graph_pan)
        elif x < left+100 and y < 26:
            pane.material_preview = pane.material_view = pane.hierarchy_selection = None
        elif view.map and view.map[0] <= x <= view.map[0]+104 and view.map[1] <= y <= view.map[1]+48:
            _,_,ox,oy,ratio = view.map
            px,py = view.graph_pan
            view.graph_pan = (px+(left+right)/2-(x-ox)/ratio,py+height/2-(y-oy)/ratio)
        elif material.node_tree:
            role = next((key[1] for a,b,c,d,key in reversed(view.hits)
                         if key[0] == 'graph_display' and a <= x <= c and b <= y <= d),None)
            if role:
                kind,name = role.split(':',1)
                node = material.node_tree.nodes.get(name)
                if node:
                    key = NODE_DISPLAY_KEY + ('_clip' if kind == 'clip' else '')
                    default = 'EXPANDED' if kind == 'node' and len(node.inputs) <= 5 else 'LINKED'
                    mode = view.preview_modes.get(role,node.get(key,default))
                    index = NODE_DISPLAY_MODES.index(mode) if mode in NODE_DISPLAY_MODES else 1
                    view.preview_modes[role] = NODE_DISPLAY_MODES[(index+1)%len(NODE_DISPLAY_MODES)]
            elif material.is_editable and material.node_tree.is_editable:
                source = material_preview_port(view,x,y)
                if source is None:
                    source = next((key[2] for a,b,c,d,key in reversed(view.hits)
                                   if key[0]=='graph_wire_end' and a <= x <= c and b <= y <= d),None)
                if source is not None:
                    view.graph_wire = (source,(x,y))
                    view.wire_origin = (x,y)
                    view.last_node_click = None
                else:
                    body = next((key[1] for a,b,c,d,key in reversed(view.hits)
                                 if key[0] == 'graph_node' and a <= x <= c and b <= y <= d),None)
                    now = monotonic()
                    previous = view.last_node_click
                    interval = bpy.context.preferences.inputs.mouse_double_click_time / 1000
                    repeated = (previous and previous[0] == body and now-previous[1] <= interval
                                and abs(x-previous[2]) <= 4 and abs(y-previous[3]) <= 4)
                    if body and (event.value == 'DOUBLE_CLICK' or repeated):
                        view.last_node_click = None
                        bpy.ops.openxsi.material_stage('INVOKE_DEFAULT',material=material.name,stage=body)
                    else:
                        view.last_node_click = (body,now,x,y) if body else None
                        if body:
                            kind,name = body.split(':',1)
                            node = material.node_tree.nodes.get(name)
                            if node:
                                view.node_drag = (body,x,y,*view.graph_offsets.get(
                                    body,node.get('openxsi_ice_offset_' + kind,(0,0))))
    elif x < left and event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
        visible = max(1,int((height-65)//CATALOG_ROW))
        delta = 1 if event.type == 'WHEELDOWNMOUSE' else -1
        view.catalog_offset = max(0,min(len(material_catalog(pane))-visible,view.catalog_offset+delta))


def catalog_split(left, scale):
    return min(left*.46, max(145*scale, left*.31))


def hierarchy_track(rows, right, scale):
    import blf

    blf.size(0,12*scale)
    content = max((HIERARCHY_INDENT*depth*scale+blf.dimensions(0,name)[0]+54*scale
                   for depth,name,_,_ in rows), default=0.)
    track = max(1.,right-12*scale)
    maximum = max(0.,content-track)
    thumb = min(track,max(16*scale,track*track/max(track,content)))
    return track, thumb, maximum


def draw():
    import blf
    from xsi_layout import gpu_shapes
    import workspace_switch

    context = bpy.context
    if not active(context) or not (context.screen.get(FLOATING) or workspace_switch.is_xsi(context)):
        return
    region = context.region
    width, height = region.width, region.height
    scale = context.preferences.system.ui_scale
    pane = PANES[context.area.as_pointer()]
    left, right = bounds(width, scale, pane)
    rect, rounded, poly = gpu_shapes()
    emission = emission_tree_view.applies(context.active_object) and not created_canvas(context)
    ink = (.11,.14,.17,1)

    def label(x, y, text, available, color=ink, *, size=None, bold=False, align_right=False):
        global TITLE_FONT
        if available < 8*scale:
            return
        if bold and TITLE_FONT is None:
            font_path = Path('C:/Windows/Fonts/segoeuib.ttf')
            TITLE_FONT = max(0,blf.load(str(font_path))) if font_path.is_file() else 0
        font = TITLE_FONT if bold else 0
        blf.size(font, 12*scale if size is None else size)
        if blf.dimensions(font,text)[0] > available:
            suffix = '…'
            while text and blf.dimensions(font,text+suffix)[0] > available:
                text = text[:-1]
            text += suffix
        blf.color(font, *color)
        if align_right:
            x += available - blf.dimensions(font,text)[0]
        blf.position(font, x, y, 0)
        blf.draw(font, text)

    panel = (.66,.66,.65,1)
    divider = (.52,.55,.58,1)
    tree = context.space_data.edit_tree
    tree = canvas_tree(context, pane, tree)
    imported = tree and not emission and not pane.native_canvas
    material = preview_material(pane,context.active_object)
    if material or emission or imported or not tree:
        rect(left, 0, width-right, height, (.62,.62,.61,1))
        spacing = max(1, round(24*scale))
        for x in range(round(left), round(width-right), spacing):
            rect(x, 0, x+1, height, (.57,.57,.56,1))
        for y in range(0, height, spacing):
            rect(left, y, width-right, y+1, (.57,.57,.56,1))
    if material:
        draw_material_preview(pane,material,pane.material_preview[2],left,width-right,height,scale,rect,rounded,label)
    if emission and not material:
        obj = context.active_object
        workflow_owner(pane,obj)
        graph = compound_graph.view(obj,pane.compound_path)
        layout = pane.preview or graph.layout
        pointer = None if pane.gesture or pane.held_tool else pane.wire_pointer
        mini = overview(left,width-right,height,scale,layout) if pane.show_overview else None
        if pointer and mini and mini[0] <= pointer[0] <= mini[2] and mini[1] <= pointer[1] <= mini[3]:
            pointer = None
        wire_info = emission_tree_view.draw(left,width-right,height,scale,rect,rounded,label,pane.zoom,pane.pan,
                                layout,pane.selected,emission_tree_view.detail_modes(obj),
                                emission_tree_view.collapsed_groups(obj),graph,pane.compound_hover,pane.wire_preview,pointer)
        if pane.compound_path:
            rect(left, height-25*scale, width-right, height, (.38,.40,.41,1))
            label(left+8*scale,height-17*scale,'‹ Parent Tree',98*scale,(.95,.95,.93,1))
            label(left+107*scale,height-17*scale,graph.title,width-right-left-114*scale,(.95,.95,.93,1))
        if mini:
            x0,y0,x1,y1,lo,top,unit = mini
            rect(x0,y0,x1,y1,(.41,.41,.40,1))
            rect(x0+1,y0+1,x1-1,y1-1,(.72,.72,.70,1))
            for key,(gx,gy) in layout.items():
                x,y = x0+(gx-lo)*unit,y1-(gy-top)*unit
                rect(x,y-45*unit,x+emission_tree_view.WIDTHS.get(key,165)*unit,y,
                     (.94,.94,.92,1) if key in pane.selected else (.34,.35,.34,1))
        if pane.marquee:
            ax,ay,bx,by = pane.marquee
            x1,x2 = sorted((ax,bx))
            y1,y2 = sorted((ay,by))
            for x0,y0,x3,y3 in ((x1,y1,x2,y1+1),(x1,y2,x2,y2+1),(x1,y1,x1+1,y2),(x2,y1,x2+1,y2)):
                rect(x0,y0,x3,y3,(.94,.94,.93,1))

        if wire_info:
            ice_native_canvas.wire_labels(wire_info,left,width-right,height,scale,rounded,label)

    if imported and not material:
        space = context.space_data
        source_nested = isinstance(tree,ice_imported_topology.Graph) and tree.record.get('compound')
        nested = source_nested or (space.edit_tree == tree and len(space.path) > 1)
        pane.imported.interface_bounds = (left,width-right,height,scale) if nested else None
        pointer = None if pane.held_tool or pane.imported.gesture else pane.wire_pointer
        mini = ice_native_canvas.navigator(pane.imported,tree,left,width-right,height,scale) if pane.show_overview else None
        if pointer and mini:
            a,b,c,d = mini[0]
            if a <= pointer[0] <= c and b <= pointer[1] <= d:
                pointer = None
        wire_info = ice_native_canvas.draw(pane.imported,tree,left,width-right,height,scale,rounded,label,pointer,
                                         is_compound=catalog_card_is_compound)
        if wire_info:
            ice_native_canvas.wire_labels(wire_info,left,width-right,height,scale,rounded,label)
        if source_nested:
            rect(left,height-29*scale,width-right,height,(.43,.45,.44,1))
            label(left+8*scale,height-21*scale,'↑',22*scale,(.95,.96,.94,1))
            info = [tree.name, 'Source compound']
            for label_text,key in (('Category','category'), ('Tasks','tasks')):
                if value := tree.record.get(key):
                    info.append(f'{label_text}  {value}')
            title = '  |  '.join(info)
            label(left+38*scale,height-21*scale,title,width-left-right-46*scale,(.95,.96,.94,1))
        elif isinstance(tree, ice_imported_topology.Graph):
            label(left+10*scale,height-18*scale,'Imported ICE source graph',width-left-right-20*scale)
        elif nested:
            rect(left,height-29*scale,width-right,height,(.43,.45,.44,1))
            rounded(left+4*scale,height-28*scale,left+30*scale,height-4*scale,4*scale,(.34,.38,.39,1))
            label(left+10*scale,height-21*scale,'↑',17*scale,(.98,.98,.96,1),size=16*scale)
            info = [tree.name]
            for title,key in (('Category','openxsi_ice_category'), ('Tasks','openxsi_ice_tasks')):
                if value := tree.get(key):
                    info.append(f'{title}  {value}')
            label(left+38*scale,height-20*scale,'   |   '.join(info),width-left-right-46*scale,(.95,.96,.94,1))
        elif pane.runtime_owner is not None:
            label(left+10*scale,height-18*scale,'Editable runtime ICE graph',width-left-right-20*scale)
    if imported and not material and pane.show_overview:
        ice_native_canvas.navigator(pane.imported,tree,left,width-right,height,scale,rect)
    if imported and pane.imported.gesture and pane.imported.gesture[0] == 'RECT_ZOOM':
        _, _, ax, ay = pane.imported.gesture
        bx, by = pane.imported.cursor
        x0,x1 = sorted((ax,bx))
        y0,y1 = sorted((ay,by))
        for edges in ((x0,y0,x1,y0+1),(x0,y1,x1,y1+1),(x0,y0,x0+1,y1),(x1,y0,x1+1,y1)):
            rect(*edges,(.94,.94,.93,1))

    if pane.ice_catalog_drag:
        name,x,y = pane.ice_catalog_drag
        if left <= x < width-right and 0 <= y < height:
            span = min(160*scale,width-right-x)
            rounded(x,y-19*scale,x+span,y+3*scale,3*scale,(.69,.75,.71,1))
            label(x+5*scale,y-13*scale,name,span-10*scale)
    rect(0, 0, left, height, panel)
    rect(width-right, 0, width, height, panel)
    rect(left-1, 0, left, height, divider)
    rect(width-right, 0, width-right+1, height, divider)
    rect(0,height-24*scale,left,height,(.62,.62,.60,1))
    rounded(4*scale,height-21*scale,28*scale,height-3*scale,3*scale,(.73,.73,.71,1))
    label(10*scale,height-17*scale,'≡',16*scale)
    rounded(32*scale,height-21*scale,55*scale,height-3*scale,3*scale,(.73,.73,.71,1))
    label(39*scale,height-17*scale,'×',14*scale)
    rounded(60*scale,height-21*scale,left-5*scale,height-3*scale,3*scale,(.38,.39,.38,1))
    rounded(65*scale,height-15*scale,74*scale,height-6*scale,4*scale,(.84,.85,.83,1))
    rounded(67*scale,height-13*scale,72*scale,height-8*scale,2*scale,(.38,.39,.38,1))
    poly([(72*scale,height-13*scale),(74*scale,height-13*scale),
          (78*scale,height-17*scale),(76*scale,height-17*scale)],(.84,.85,.83,1))
    search_x = 83*scale
    editing = pane.search_original is not None
    if editing:
        rect(search_x-3*scale,height-19*scale,left-7*scale,height-4*scale,
             (.38,.49,.59,1) if pane.search_select_all else (.22,.24,.26,1))
    label(search_x,height-17*scale,pane.search or (' ' if editing else 'Search'),
          left-93*scale,(.95,.95,.93,1))
    if editing and not pane.search_select_all:
        caret = min(left-10*scale,search_x+blf.dimensions(0,pane.search[:pane.search_caret])[0])
        rect(caret,height-18*scale,caret+1,height-5*scale,(.96,.96,.94,1))
    rect(0,height-48*scale,left,height-24*scale,(.58,.58,.56,1))
    rect(0,height-48*scale,left,height-47*scale,(.28,.29,.29,1))
    cut = catalog_split(left,scale)
    tabs = () if material else ('Task','Tool')
    for index, tab in enumerate(tabs):
        start, end = (0,cut) if index == 0 else (cut,left)
        if tab == pane.tab:
            rect(start+1, height-48*scale, end-1, height-25*scale, (.73,.73,.71,1))
            rect(start+1, height-26*scale, end-1, height-25*scale, (.86,.86,.84,1))
            rect(start+1, height-48*scale, start+2, height-25*scale, (.84,.84,.82,1))
            rect(end-2, height-48*scale, end-1, height-25*scale, (.32,.33,.33,1))
        tw = blf.dimensions(0,tab)[0]
        label((start+end-tw)/2,height-41*scale,tab,end-start-12*scale,bold=(tab == pane.tab))
    categories, details = ([],[]) if material else catalog_rows(pane)
    visible = max(1, int((height/scale-65)//CATALOG_ROW))
    pane.category_offset = min(pane.category_offset, max(0,len(categories)-visible))
    pane.detail_offset = min(pane.detail_offset, max(0,len(details)-visible))
    if material:
        label(8*scale,height-41*scale,'Shader Nodes',left-18*scale)
        entries = material_catalog(pane)
        view = pane.material_view
        view.catalog_offset = min(view.catalog_offset,max(0,len(entries)-visible))
        for index,(caption,node_type) in enumerate(entries[view.catalog_offset:view.catalog_offset+visible]):
            y = height-(62+index*CATALOG_ROW)*scale
            if view.catalog_drag == node_type:
                rect(1,y-3*scale,left-1,y+13*scale,(.86,.88,.89,1))
            label(9*scale,y,caption,left-18*scale)
    else:
        rect(cut, 0, cut+1, height-48*scale, divider)
    for column, entries, offset, span in (
            (0, categories, pane.category_offset, cut),
            (cut, details, pane.detail_offset, left-cut)):
        draw_sidebar_scrollbar(sidebar_scrollbar(column+span-9*scale,height,scale,49,
                                                    len(entries),offset),scale,rect,rounded)
        for index, entry in enumerate(entries[offset:offset+visible]):
            y = height-(62+index*CATALOG_ROW)*scale
            if y < 16*scale:
                break
            name, heading = (entry,False) if column == 0 else entry
            if heading:
                rect(column+1,y-3*scale,column+span-9*scale,y+13*scale,(.61,.63,.62,1))
                label(column+7*scale,y,name,span-21*scale,bold=True)
                continue
            if column == 0 and name.startswith('TASK_SELECT:'):
                task_lbl = name.split(':', 1)[1]
                bx0, by0, bx1, by1 = 3*scale, y-3*scale, cut-11*scale, y+14*scale
                rect(bx0, by0, bx1, by1, (.26,.27,.27,1))
                rect(bx0+1, by0+1, bx1-1, by1-1, (.64,.65,.64,1))
                rect(bx0+1, by1-2, bx1-1, by1-1, (.80,.81,.80,1))
                label(bx0+6*scale, y+0.5*scale, task_lbl, (bx1-bx0)-20*scale)
                label(bx1-14*scale, y+0.5*scale, '▼', 12*scale, (.12,.18,.28,1))
                continue
            active_cats = [c for c in categories if not c.startswith('TASK_SELECT:')]
            if column == 0 and active_cats and name == (pane.category if pane.category in active_cats else active_cats[0]):
                rect(1, y-3*scale, cut-9*scale, y+13*scale, (.86,.88,.89,1))
            if column == 0:
                indent = 10*scale if (pane.tab == 'Tool' and ((name.startswith('Math ') and name != 'Math') or name.startswith('Syflex '))) else 0
                disp = name[5:] if (indent and name.startswith('Math ')) else (name[7:] if (indent and name.startswith('Syflex ')) else name)
                label(column+7*scale+indent, y, disp, span-21*scale-indent)
            else:
                item = ENTRIES[name]
                draw_catalog_icon(column+10*scale,y+5*scale,scale,
                                  item.get('source_kind') == 'compound',
                                  name in pane.favorites,rounded)
                caption = ('[X] ' + name) if item['status'] == 'unsupported' else name
                label(column+19*scale, y, caption, span-33*scale,
                      (.36,.37,.38,1) if emission or item['status'] == 'unsupported' else ink)
    x0 = width-right
    source, rows = pane_hierarchy(context,pane)
    obj = context.active_object
    tree_name = source.name if source else obj.get('openxsi_ice_tree_name', 'ICE Tree') if obj else None
    if not rows:
        label(x0+9*scale, height-18*scale, 'No object selected', right-20*scale)
    visible_rows = max(1,int((height/scale-30)//18))
    pane.hierarchy_offset = min(pane.hierarchy_offset,max(0,len(rows)-visible_rows))
    draw_sidebar_scrollbar(sidebar_scrollbar(width-9*scale,height,scale,0,len(rows),
                                                pane.hierarchy_offset),scale,rect,rounded)
    guides = hierarchy_guides(rows)
    track, thumb, maximum = hierarchy_track(rows,right,scale)
    pane.hierarchy_x = min(pane.hierarchy_x,maximum)
    shift = pane.hierarchy_x
    if rows:
        offset = (track-thumb)*shift/maximum if maximum else 0.
        rect(x0+2*scale,16*scale,x0+2*scale+track,29*scale,(.87,.87,.85,1))
        rect(x0+2*scale+offset,21*scale,x0+2*scale+offset+thumb,24*scale,
             (.50,.50,.48,1))
    for index, (depth, text, color, key) in enumerate(
            rows[pane.hierarchy_offset:pane.hierarchy_offset+visible_rows]):
        y = height-(13+18*index)*scale
        if y < 30*scale:
            break
        inset = hierarchy_inset(depth,scale,shift)
        branch_y = y+6*scale
        guide_ink = (.37,.39,.40,1)
        for level, continues in guides[index+pane.hierarchy_offset]:
            branch_x = x0+(13+HIERARCHY_INDENT*level)*scale-shift
            start = branch_y-9*scale if continues else branch_y
            if branch_x >= x0:
                for step in range(0,18 if continues else 9,3):
                    dot_y = start+step*scale
                    rect(branch_x,dot_y,branch_x+scale,dot_y+scale,guide_ink)
        if depth and inset > 0:
            parent_x = x0+(13+HIERARCHY_INDENT*(depth-1))*scale-shift
            for step in range(0,HIERARCHY_INDENT+8,3):
                dot_x = parent_x+step*scale
                if x0 <= dot_x < x0+inset+12*scale:
                    rect(dot_x,branch_y,dot_x+scale,branch_y+scale,guide_ink)
        branch = key is not None and color != HIERARCHY_MATERIAL
        label_text = text[2:] if branch else text
        if branch and inset >= 0:
            left_box = x0+inset
            rect(left_box,y+2*scale,left_box+9*scale,y+11*scale,(.32,.33,.32,1))
            rect(left_box+scale,y+3*scale,left_box+8*scale,y+10*scale,(.78,.78,.75,1))
            rect(left_box+2*scale,y+6*scale,left_box+7*scale,y+7*scale,ink)
            if key in pane.folded:
                rect(left_box+4*scale,y+4*scale,left_box+5*scale,y+9*scale,ink)
        icon_x = x0+inset+12*scale
        label_x = icon_x+14*scale
        if label_x < x0:
            blf.size(0,12*scale)
            prefix = 0
            while prefix < len(label_text) and label_x+blf.dimensions(0,label_text[:prefix])[0] < x0:
                prefix += 1
            label_x += blf.dimensions(0,label_text[:prefix])[0]
            label_text = label_text[prefix:]
        is_tree = depth == 2 and (text == tree_name or (obj and text in created_tree_modifiers(obj)))
        selected = obj and pane.hierarchy_selection == (obj.session_uid,key)
        if depth == 0 or (is_tree and not material) or selected:
            blf.size(0,12*scale)
            end = min(width-10*scale,label_x+blf.dimensions(0,label_text)[0]+5*scale)
            if end>label_x-2*scale:
                rect(max(x0,label_x-2*scale),y-2*scale,end,y+13*scale,(.86,.87,.84,1))
        if x0 <= icon_x < width-24*scale:
            draw_hierarchy_icon(icon_x,y,scale,depth,text[2:] if branch else text,color,
                                is_tree,rect,rounded,poly)
        label(label_x,y,label_text,width-label_x-13*scale,ink if color == HIERARCHY_MATERIAL else color)
    if context.screen.get(FLOATING):
        rect(0,0,width,16*scale,(.69,.69,.67,1))
        for index, hint in enumerate(mouse_hints(pane)):
            label(width*(.48+index*.17),4*scale,hint,width*.16,size=10*scale)


def hierarchy_guides(rows):
    """For each row, identify ancestor guides and whether its elbow continues."""
    next_depth = []
    stack = []
    for depth, *_ in reversed(rows):
        while stack and stack[-1] > depth:
            stack.pop()
        next_depth.append(bool(stack and stack[-1] == depth))
        stack.append(depth)
    guides = []
    ancestors = []
    for (depth,*_), sibling in zip(rows,reversed(next_depth)):
        del ancestors[depth:]
        full = [(level-1,True) for level,continues in enumerate(ancestors)
                if level and continues]
        if depth:
            full.append((depth-1,sibling))
        guides.append(full)
        ancestors.append(sibling)
    return guides


def catalog_card_is_compound(node):
    if not hasattr(node, 'bl_rna'):
        return any(SOURCE_KINDS.get(name.replace('_',' ').casefold()) == 'compound'
                   for name in (node.type, node.label))
    source_kind = node.get('openxsi_ice_source_kind')
    if source_kind:
        return source_kind == 'compound'
    if node.type == 'GROUP' and node.node_tree:
        group_name = node.node_tree.name
        base, separator, number = group_name.rpartition('.')
        if separator and number.isdecimal():
            group_name = base
        return SOURCE_KINDS.get(group_name.casefold(), 'compound') == 'compound'
    return False


def draw_catalog_icon(x, y, scale, compound, favorite, rounded):
    if compound:
        dark = (.22, .23, .23, 1)
        mid = (.58, .60, .60, 1)
        hi = (.86, .88, .88, 1)
        for dx, dy, r in ((-3.5, -1.0, 2.8), (0.0, 1.2, 3.4), (3.5, -0.8, 2.7), (0.0, -1.6, 2.8)):
            rounded(x+(dx-r)*scale, y+(dy-r)*scale, x+(dx+r)*scale, y+(dy+r)*scale, r*scale, dark)
        for dx, dy, r in ((-3.5, -1.0, 2.1), (0.0, 1.2, 2.7), (3.5, -0.8, 2.0), (0.0, -1.6, 2.1)):
            rounded(x+(dx-r)*scale, y+(dy-r)*scale, x+(dx+r)*scale, y+(dy+r)*scale, r*scale, mid)
        rounded(x-2.0*scale, y+0.6*scale, x+1.4*scale, y+3.4*scale, 1.4*scale, hi)
    else:
        dark = (.18, .20, .20, 1)
        fill = (.82, .74, .28, 1) if favorite else (.46, .68, .54, 1)
        rounded(x-4.2*scale, y-3.2*scale, x+4.2*scale, y+3.2*scale, 1.5*scale, dark)
        rounded(x-3.3*scale, y-2.3*scale, x+3.3*scale, y+2.3*scale, 1.0*scale, fill)

def draw_hierarchy_icon(x,y,scale,depth,name,color,is_tree,rect,rounded,poly):
    ink = (.24,.26,.26,1)
    def box(a,b,c,d,fill):
        rect(x+a*scale,y+b*scale,x+c*scale,y+d*scale,fill)
    if is_tree:
        rounded(x+2*scale,y+2*scale,x+10*scale,y+10*scale,4*scale,ink)
        for tooth in range(8):
            angle = tooth*pi/4
            dx, dy = cos(angle), sin(angle)
            poly([(x+(6+radius*dx-side*dy)*scale,
                   y+(6+radius*dy+side*dx)*scale)
                  for radius, side in ((3,-1),(6,-1),(6,1),(3,1))],ink)
        rounded(x+4.5*scale,y+4.5*scale,x+7.5*scale,y+7.5*scale,
                1.5*scale,(.66,.66,.65,1))
    elif name in emission_tree_view.STAGES:
        box(2,0,4,11,color)
        poly([(x+4*scale,y+11*scale),(x+11*scale,y+11*scale),
              (x+8*scale,y+7*scale),(x+4*scale,y+7*scale)],color)
    elif name == 'Point Cloud':
        panel = (.66,.66,.65,1)
        for radius, fill in ((6,ink),(4.7,panel)):
            poly([(x+(6+dx*radius)*scale,y+(6+dy*radius)*scale)
                  for dx,dy in ((0,1),(1,0),(0,-1),(-1,0))],fill)
        rounded(x+3.5*scale,y+4.5*scale,x+8.5*scale,y+9.5*scale,2.5*scale,ink)
        rounded(x+4.5*scale,y+5.5*scale,x+7.5*scale,y+8.5*scale,1.5*scale,panel)
        poly([(x+a*scale,y+b*scale) for a,b in ((7,5),(8,6),(10,4),(9,3))],ink)
    elif color == HIERARCHY_MATERIAL:
        def facet(points, fill):
            poly([(x+a*scale,y+b*scale) for a,b in points],fill)
        facet(((0,7),(3,11),(8,12),(12,9),(12,6),(7,0),(3,2)),(.27,.20,.43,1))
        facet(((1,7),(4,11),(8,11),(10,9),(6,7),(4,3)),(.64,.54,.86,1))
        facet(((4,3),(6,7),(10,9),(12,7),(7,1)),(.40,.29,.70,1))
        facet(((3,9),(5,11),(8,11),(6,8)),(.91,.86,.98,1))
    elif depth==0:
        for a,b in ((2,3),(7,2),(4,7),(9,7),(6,10)):
            box(a,b,a+2,b+2,ink)
    else:
        box(2,1,9,11,ink)
        box(3,2,5,10,(.76,.77,.73,1))


def grid_position(xy):
    return tuple(round(value/24)*24 for value in xy)


def commit_workflow_wire(wire, *, connected):
    return bpy.ops.openxsi.ice_edit_wire(wire=wire, connected=connected)


def commit_layout(context, area, region, layout):
    with context.temp_override(area=area,region=region):
        return ice_native_canvas.commit_canvas_edit(
            bpy.ops.openxsi.ice_commit_layout, 'Move ICE Nodes', layout=json.dumps(layout))


class OPENXSI_OT_ice_commit_layout(bpy.types.Operator):
    bl_idname = 'openxsi.ice_commit_layout'
    bl_label = 'Move ICE Nodes'
    bl_options = {'UNDO', 'INTERNAL'}
    layout: bpy.props.StringProperty()

    def execute(self, context):
        from math import isfinite
        obj = context.active_object
        if not emission_tree_view.applies(obj) or not obj.is_editable:
            return {'CANCELLED'}
        try:
            decoded = json.loads(self.layout)
            pane=PANES.get(context.area.as_pointer()) if context.area else None
            graph=compound_graph.view(obj,pane.compound_path if pane else ())
            if graph.trace or set(decoded) != graph.layout.keys():
                return {'CANCELLED'}
            if any(len(xy)!=2 or not all(isfinite(value) for value in xy) for xy in decoded.values()):
                return {'CANCELLED'}
        except (AttributeError, ValueError, TypeError):
            return {'CANCELLED'}
        if all(tuple(xy) == tuple(graph.layout[key]) for key, xy in decoded.items()):
            return {'CANCELLED'}
        compound_graph.persist_layout(obj,decoded)
        if context.area:
            context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_layout_action(bpy.types.Operator):
    bl_idname = 'openxsi.ice_layout_action'
    bl_label = 'ICE Workspace Tool'
    action: bpy.props.EnumProperty(items=tuple((key,key.title(),'') for key in
        ('SELECT','PAN','SNAP','TOGGLE_GRID','ARRANGE')))

    def execute(self, context):
        obj = context.active_object
        area = context.area
        pane = PANES.get(area.as_pointer()) if area else None
        if pane is None or not emission_tree_view.applies(obj):
            return {'CANCELLED'}
        if self.action in {'SELECT','PAN'}:
            pane.tool = self.action
        elif self.action=='TOGGLE_GRID':
            pane.snap = not pane.snap
        else:
            graph = compound_graph.view(obj,pane.compound_path)
            if graph.trace:
                return {'CANCELLED'}
            layout = graph.layout
            if self.action=='ARRANGE':
                layout = {key:emission_tree_view.DEFAULT_POSITIONS.get(key,xy) for key,xy in layout.items()}
            else:
                layout.update({key:grid_position(layout[key]) for key in pane.selected})
            region = next(r for r in area.regions if r.type=='WINDOW')
            return commit_layout(context,area,region,layout)
        area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_edit_wire(bpy.types.Operator):
    bl_idname = 'openxsi.ice_edit_wire'
    bl_label = 'Edit ICE Connection'
    wire: bpy.props.StringProperty()
    connected: bpy.props.BoolProperty()

    def execute(self,context):
        import copy
        import particle_workflows as particles

        area,obj=context.area,context.active_object
        pane=PANES.get(area.as_pointer()) if area else None
        if not pane or not emission_tree_view.applies(obj) or not obj.is_editable or obj.get('particle_cache_loaded'):
            return {'CANCELLED'}
        graph=compound_graph.view(obj,pane.compound_path)
        if self.wire not in graph.candidates.values():
            return {'CANCELLED'}
        original=particles.config(obj)
        config=copy.deepcopy(original)
        disabled=set(config.get('ice_disconnected',()))
        if self.connected == (self.wire not in disabled):
            return {'CANCELLED'}
        if self.connected:
            disabled.remove(self.wire)
        else:
            disabled.add(self.wire)
        if disabled:
            config['ice_disconnected']=sorted(disabled)
        else:
            config.pop('ice_disconnected',None)
        particles.store(obj,config)
        try:
            particles.evaluate(obj,context.scene.frame_current,context)
        except (ValueError,RuntimeError,KeyError) as error:
            particles.store(obj,original)
            self.report({'WARNING'},str(error))
            return {'CANCELLED'}
        ice_native_canvas.push_canvas_undo('Connect ICE Nodes' if self.connected else 'Disconnect ICE Nodes')
        area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_create_compound(bpy.types.Operator):
    bl_idname = 'openxsi.ice_create_compound'
    bl_label = 'Create Compound'
    bl_description = 'Group selected ICE nodes and keep connections across the compound boundary'

    def execute(self,context):
        pane = PANES.get(context.area.as_pointer()) if context.area else None
        obj = context.active_object
        if not pane or not emission_tree_view.applies(obj) or not obj.is_editable:
            return {'CANCELLED'}
        if compound_graph.view(obj,pane.compound_path).trace:
            return {'CANCELLED'}
        key = compound_graph.create(obj,pane.compound_path,pane.selected)
        if key is None:
            return {'CANCELLED'}
        pane.selected = {key}
        ice_native_canvas.push_canvas_undo('Create Compound')
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_open_compound(bpy.types.Operator):
    bl_idname = 'openxsi.ice_open_compound'
    bl_label = 'Edit Compound'
    bl_description = 'Open the compound schematic'
    key: bpy.props.StringProperty()

    def execute(self,context):
        area, obj = context.area,context.active_object
        pane = PANES.get(area.as_pointer()) if area else None
        if not pane or not emission_tree_view.applies(obj) or not compound_graph.is_compound(obj,self.key):
            return {'CANCELLED'}
        region = next((r for r in area.regions if r.type=='WINDOW'),None)
        if region is None:
            return {'CANCELLED'}
        scale=context.preferences.system.ui_scale or 1.
        left,right=bounds(region.width,scale,pane)
        workflow_owner(pane,obj)
        switch_compound(pane,obj,region,left,region.width-right,scale,self.key)
        area.tag_redraw()
        return {'FINISHED'}


def canvas_tree(context, pane, runtime_tree):
    source = showing_imported_source(context)
    view = pane.imported
    if source and view.state_source and view.state_source[0] == source.as_pointer():
        key = ice_imported_topology.scene_edit_key(source.scene)
        if (view.state_edit_key != key
                or not ice_imported_topology.graph_scene_is_current(view.state_graph, source.scene)):
            child = source
            for name in view.state_source[1]:
                node = next((node for node in child.nodes if node.name == name),None)
                child = ice_imported_topology.source_compound_graph(child,node) if node else None
                if child is None:
                    break
            view.state_graph = child
            view.state_edit_key = key
        return view.state_graph or source
    view.state_source = view.state_graph = None
    return source or runtime_tree


class OPENXSI_MT_ice_catalog_options(bpy.types.Menu):
    bl_label = 'Node Browser'

    def draw(self, context):
        self.layout.operator('openxsi.ice_search_catalog')
        self.layout.operator('openxsi.ice_toggle_unsupported')


class OPENXSI_OT_ice_search_catalog(bpy.types.Operator):
    bl_idname = 'openxsi.ice_search_catalog'
    bl_label = 'Search ICE Nodes'
    query: bpy.props.StringProperty(name='Search')

    def invoke(self, context, _event):
        pane = PANES.get(context.area.as_pointer())
        if not pane:
            return {'CANCELLED'}
        self.query = pane.search
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def execute(self, context):
        pane = PANES.get(context.area.as_pointer()) if context.area else None
        if not pane:
            return {'CANCELLED'}
        pane.search = self.query.strip()
        pane.detail_offset = 0
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_frame_workflow(bpy.types.Operator):
    bl_idname = 'openxsi.ice_frame_workflow'
    bl_label = 'Frame ICE Graph'
    selected: bpy.props.BoolProperty()

    def execute(self, context):
        pane = PANES.get(context.area.as_pointer()) if context.area else None
        if pane is None:
            return {'CANCELLED'}
        region = next((r for r in context.area.regions if r.type=='WINDOW'),None)
        obj = context.active_object
        if not region:
            return {'CANCELLED'}
        scale = context.preferences.system.ui_scale or 1.
        left,right = bounds(region.width,scale,pane)
        if emission_tree_view.applies(obj):
            frame_workflow(pane,obj,left,region.width-right,region.height,scale,self.selected)
        elif tree := canvas_tree(context, pane, context.space_data.edit_tree):
            if pane.native_canvas:
                with context.temp_override(region=region):
                    return (bpy.ops.node.view_selected if self.selected else bpy.ops.node.view_all)()
            ice_native_canvas.frame(pane.imported,tree,left,region.width-right,region.height,self.selected)
        else:
            return {'CANCELLED'}
        context.area.tag_redraw()
        return {'FINISHED'}


def mouse_hints(pane):
    if pane.pointer == 'divider':
        return 'L  Resize panel', 'M', 'R'
    if pane.pointer == 'catalog':
        return 'L  Browse nodes', 'M', 'R  Toggle favorite'
    if pane.pointer == 'hierarchy':
        return 'L  Expand / select', 'M', 'R'
    return {
        'PAN': ('L  Pan', 'M  Zoom In', 'R  Zoom Out'),
        'RECT': ('L  Box Zoom In', 'M', 'R  Box Zoom Out'),
    }.get(pane.held_tool, ('L  Select / drag', 'M  Pan', 'R  Context menu'))


def pointer_hints(context, area, event):
    import footer_controls

    pane = PANES[area.as_pointer()]
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if region:
        scale = context.preferences.system.ui_scale or 1.
        left, right = bounds(region.width,scale,pane)
        x = event.mouse_x-region.x
        if abs(x-left)<=3*scale or abs(x-(region.width-right))<=3*scale:
            pointer = 'divider'
        else:
            pointer = 'catalog' if x < left else 'hierarchy' if x >= region.width-right else 'canvas'
        if pane.pointer != pointer:
            pane.pointer = pointer
            area.tag_redraw()
    hints = mouse_hints(pane)
    if footer_controls.HINTS != hints:
        footer_controls.HINTS = hints
        footer_controls.redraw(context)
    return hints


class OPENXSI_OT_ice_tree_input(bpy.types.Operator):
    bl_idname = 'openxsi.ice_tree_input'
    bl_label = 'ICE Tree Browser Input'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        self.window = context.window.as_pointer()
        self.navigation_cursor = False
        WINDOWS.add(self.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        from workspace_switch import is_xsi

        def cursor(enabled):
            if enabled == self.navigation_cursor or not context.window:
                return
            if enabled:
                context.window.cursor_modal_set('SCROLL_XY')
            else:
                context.window.cursor_modal_restore()
            self.navigation_cursor = enabled

        if context.screen is None:
            cursor(False)
            WINDOWS.discard(self.window)
            return {'FINISHED', 'PASS_THROUGH'}
        areas = [area for area in context.screen.areas
                 if area.ui_type == 'GeometryNodeTree']
        for area in areas:
            PANES.setdefault(area.as_pointer(), Pane())
        if not areas or not (context.screen.get(FLOATING) or is_xsi(context)):
            cursor(False)
            WINDOWS.discard(self.window)
            return {'FINISHED', 'PASS_THROUGH'}
        for area in areas:
            region = next((item for item in area.regions if item.type == 'WINDOW'), None)
            if not region:
                continue
            x, y = event.mouse_x-region.x, event.mouse_y-region.y
            pane = PANES[area.as_pointer()]
            scale = context.preferences.system.ui_scale or 1.
            left, right = bounds(region.width, scale, pane)
            if pane.search_original is not None and search_event(pane,event):
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if pane.panel_drag:
                field, start, initial, original = pane.panel_drag
                if event.type == 'MOUSEMOVE':
                    change = (x-start)/scale
                    limit = region.width/scale*(.40 if field=='left_width' else .34)
                    setattr(pane,field,min(limit,max(130,initial+(change if field=='left_width' else -change))))
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if (event.type=='LEFTMOUSE' and event.value=='RELEASE') or event.type in {'ESC','WINDOW_DEACTIVATE'}:
                    if event.type=='ESC':
                        setattr(pane,field,original)
                    pane.panel_drag = None
                    area.tag_redraw()
                    return {'PASS_THROUGH'} if event.type=='WINDOW_DEACTIVATE' else {'RUNNING_MODAL'}
            if event.type=='LEFTMOUSE' and event.value=='PRESS' and 0 <= y < region.height and not (
                    pane.held_tool or pane.gesture or pane.imported.gesture):
                field = 'left_width' if abs(x-left)<=3*scale else (
                    'right_width' if abs(x-(region.width-right))<=3*scale else None)
                if field:
                    initial = (left if field=='left_width' else right)/scale
                    pane.panel_drag = (field,x,initial,getattr(pane,field))
                    return {'RUNNING_MODAL'}
            if event.type == 'Z' and (event.ctrl or event.oskey):
                return {'PASS_THROUGH'}
            if event.type not in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE','MOUSEMOVE','WHEELUPMOUSE','WHEELDOWNMOUSE','F','HOME','A','ESC','Z','S','SPACE','I','WINDOW_DEACTIVATE'}:
                continue
            if event.type in {'MOUSEMOVE','WINDOW_DEACTIVATE'}:
                hover = (x,y) if event.type == 'MOUSEMOVE' and left <= x < region.width-right and 0 <= y < region.height else None
                if hover != pane.wire_pointer:
                    pane.wire_pointer = hover
                    area.tag_redraw()
            if pane.scroll_drag:
                if event.type == 'MOUSEMOVE':
                    field, grab, travel, maximum, top, thumb = pane.scroll_drag
                    scroll_sidebar(pane,field,y,grab,travel,maximum,top,thumb)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if (event.type == 'LEFTMOUSE' and event.value == 'RELEASE') or event.type in {'ESC','WINDOW_DEACTIVATE'}:
                    pane.scroll_drag = None
                    return {'PASS_THROUGH'} if event.type == 'WINDOW_DEACTIVATE' else {'RUNNING_MODAL'}
            if pane.hierarchy_drag:
                start, initial, ratio, maximum = pane.hierarchy_drag
                if event.type == 'MOUSEMOVE':
                    pane.hierarchy_x = max(0.,min(maximum,initial+(x-start)*ratio))
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                if (event.type == 'LEFTMOUSE' and event.value == 'RELEASE') or event.type in {'ESC','WINDOW_DEACTIVATE'}:
                    if event.type == 'ESC':
                        pane.hierarchy_x = initial
                    pane.hierarchy_drag = None
                    area.tag_redraw()
                    return {'PASS_THROUGH'} if event.type == 'WINDOW_DEACTIVATE' else {'RUNNING_MODAL'}
            obj = context.active_object
            if pane.runtime_owner is not None and (not obj or obj.session_uid != pane.runtime_owner):
                pane.runtime_owner = None
                area.spaces.active.pin = False
            inside = 0 <= x < region.width and 0 <= y < region.height
            over_canvas = inside and left <= x < region.width-right
            material = preview_material(pane,obj)
            if pane.ice_catalog_drag:
                if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                    name,_,_ = pane.ice_catalog_drag
                    pane.ice_catalog_drag = None
                    if over_canvas or (inside and x < left):
                        with context.temp_override(area=area,region=region):
                            bpy.ops.openxsi.ice_add_catalog_node(name=name,drop=over_canvas,position=(x,y))
                elif event.type in {'ESC','WINDOW_DEACTIVATE'}:
                    pane.ice_catalog_drag = None
                elif event.type == 'MOUSEMOVE':
                    pane.ice_catalog_drag = (pane.ice_catalog_drag[0],x,y)
                area.tag_redraw()
                return {'PASS_THROUGH'} if event.type == 'WINDOW_DEACTIVATE' else {'RUNNING_MODAL'}
            if material and (over_canvas or (inside and x < left) or pane.material_view.drag
                             or pane.material_view.node_drag
                             or pane.material_view.graph_wire or pane.material_view.catalog_drag or
                             event.type == 'WINDOW_DEACTIVATE' or
                             (event.type == 'Z' and event.value == 'RELEASE' and pane.material_view.pan_key)):
                with context.temp_override(area=area,region=region):
                    material_preview_input(pane,material,event,x/scale,(region.height-y)/scale,
                                           left/scale,(region.width-right)/scale,region.height/scale)
                cursor(bool(pane.material_view and pane.material_view.pan_key) and over_canvas)
                area.tag_redraw()
                if event.type != 'WINDOW_DEACTIVATE':
                    return {'RUNNING_MODAL'}
            if event.type == 'Z' and event.value == 'PRESS' and over_canvas and not (
                    event.ctrl or event.alt or event.oskey or event.is_repeat):
                if emission_tree_view.applies(obj) or (
                        not pane.native_canvas and canvas_tree(context, pane, area.spaces.active.edit_tree)):
                    pane.held_tool = 'RECT' if event.shift else 'PAN'
                    pane.imported.navigate = pane.held_tool == 'PAN'
                    pane.imported.rectangle_zoom = pane.held_tool == 'RECT'
                    pane.gesture = pane.preview = pane.marquee = pane.wire_preview = None
                    pane.imported.gesture = None
                    cursor(True)
                    pointer_hints(context, area, event)
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
            if pane.held_tool and ((event.type == 'Z' and event.value == 'RELEASE') or
                                   (event.type == 'ESC' and event.value == 'PRESS') or
                                   event.type == 'WINDOW_DEACTIVATE'):
                pane.held_tool = ''
                pane.imported.navigate = pane.imported.rectangle_zoom = False
                pane.imported.gesture = None
                pane.gesture = pane.marquee = None
                cursor(False)
                pointer_hints(context, area, event)
                area.tag_redraw()
                return {'PASS_THROUGH'} if event.type == 'WINDOW_DEACTIVATE' else {'RUNNING_MODAL'}
            if pane.held_tool and event.type == 'Z':
                return {'RUNNING_MODAL'}
            if inside or pane.gesture or pane.imported.gesture:
                pointer_hints(context, area, event)
            emission = emission_tree_view.applies(obj) and not created_canvas(context)
            if emission and (pane.gesture or (inside and left <= x < region.width-right)):
                result = workflow_event(context,area,region,pane,obj,event,x,y,left,region.width-right,scale)
                cursor(bool(pane.held_tool) and over_canvas)
                return result
            tree = canvas_tree(context, pane, area.spaces.active.edit_tree)
            if tree and not emission and not pane.native_canvas and (
                    pane.imported.gesture or (inside and left <= x < region.width-right)):
                space = area.spaces.active
                nested = (isinstance(tree,ice_imported_topology.Graph) and tree.record.get('compound')
                          or (space.edit_tree == tree and len(space.path) > 1))
                pane.imported.interface_bounds = (left,region.width-right,region.height,scale) if nested else None
                if not pane.held_tool and pane.show_overview and ice_native_canvas.handle_navigator(
                        pane.imported,tree,event,x,y,left,region.width-right,region.height,scale):
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
                result = ice_native_canvas.handle(context,area,region,pane.imported,tree,event,x,y,left,region.width-right,
                                                  is_compound=catalog_card_is_compound)
                cursor(bool(pane.held_tool) and over_canvas)
                return result
            pane.gesture = pane.preview = pane.marquee = pane.wire_preview = None
            if event.value not in {'PRESS','DOUBLE_CLICK'} or not inside:
                continue
            if (left <= x < region.width-right and event.type in {'A', 'F', 'HOME'}
                    and not (event.ctrl or event.alt or event.shift or event.oskey)
                    and area.spaces.active.edit_tree):
                with context.temp_override(area=area, region=region):
                    action = bpy.ops.node.view_selected if event.type == 'F' else bpy.ops.node.view_all
                    if action.poll():
                        action()
                        return {'RUNNING_MODAL'}
            if event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'}:
                previous = pane.last_legolize_click
                pane.last_legolize_click = None
            if left <= x < region.width-right and event.type == 'LEFTMOUSE':
                if not (event.shift or event.ctrl or event.alt or event.oskey):
                    with context.temp_override(area=area, region=region):
                        tree = context.space_data.edit_tree
                        if tree:
                            vx, vy = region.view2d.region_to_view(x, y)
                            active = tree.nodes.active
                            for candidate in reversed(list(tree.nodes)):
                                nx, ny = candidate.location_absolute
                                width, height = candidate.dimensions
                                if not (nx <= vx <= nx + width / scale and ny - height / scale <= vy <= ny):
                                    continue
                                compound = getattr(candidate, 'node_tree', None)
                                if compound and compound.get('openxsi_legolize') and vy >= ny - 24:
                                    now = monotonic()
                                    key = candidate.as_pointer()
                                    interval = context.preferences.inputs.mouse_double_click_time / 1000
                                    repeated = (previous and previous[0] == key and now - previous[1] <= interval
                                                and abs(x - previous[2]) <= 4 * scale
                                                and abs(y - previous[3]) <= 4 * scale)
                                    if candidate == active and (event.value == 'DOUBLE_CLICK' or repeated):
                                        status = bpy.ops.openxsi.ice_inspect_legolize('INVOKE_DEFAULT')
                                        if 'RUNNING_MODAL' in status:
                                            return {'RUNNING_MODAL'}
                                    pane.last_legolize_click = (key, now, x, y)
                                break
            if left <= x < region.width-right or event.type not in {'LEFTMOUSE','RIGHTMOUSE','WHEELUPMOUSE','WHEELDOWNMOUSE'}:
                return {'PASS_THROUGH'}
            pane = PANES[area.as_pointer()]
            categories, details = catalog_rows(pane)
            source, rows = pane_hierarchy(context,pane) if x >= region.width-right else (None, ())
            top = (region.height-y)/scale
            cut = catalog_split(left,scale)
            if rows and y < 30*scale and event.type == 'LEFTMOUSE':
                track, thumb, maximum = hierarchy_track(rows,right,scale)
                if event.value == 'PRESS' and y >= 16*scale and maximum and track > thumb:
                    position = x-(region.width-right+2*scale)
                    ratio = maximum/(track-thumb)
                    start = pane.hierarchy_x/ratio
                    if not start <= position <= start+thumb:
                        pane.hierarchy_x = max(0.,min(maximum,(position-thumb/2)*ratio))
                    pane.hierarchy_drag = (x,pane.hierarchy_x,ratio,maximum)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
                for edge, header, field, count in (
                        (cut-9*scale,49,'category_offset',len(categories)),
                        (left-9*scale,49,'detail_offset',len(details)),
                        (region.width-9*scale,0,'hierarchy_offset',len(rows))):
                    if not edge <= x <= edge+8*scale:
                        continue
                    bar = sidebar_scrollbar(edge,region.height,scale,header,count,getattr(pane,field))
                    if bar:
                        _, bottom, high, thumb, travel, maximum, low = bar
                        if bottom <= y <= high:
                            grab = y-low if low <= y <= low+thumb else thumb/2
                            pane.scroll_drag = (field,grab,travel,maximum,high,thumb)
                            scroll_sidebar(pane,field,y,grab,travel,maximum,high,thumb)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
            if event.type == 'RIGHTMOUSE':
                index = int((top-49)//CATALOG_ROW) + pane.detail_offset
                if cut <= x < left and top >= 49 and index < len(details) and not details[index][1]:
                    pane.favorites.symmetric_difference_update({details[index][0]})
                else:
                    return {'PASS_THROUGH'}
            elif event.type.startswith('WHEEL'):
                delta = 1 if event.type == 'WHEELDOWNMOUSE' else -1
                field, count = (
                    ('hierarchy_offset', len(rows)) if x >= region.width-right else
                    ('category_offset', len(categories)) if x < cut else
                    ('detail_offset', len(details)))
                setattr(pane, field, max(0,min(max(0,count-1),getattr(pane,field)+delta)))
            elif x < left and top < 24:
                if x < 29*scale:
                    with context.temp_override(area=area,region=region):
                        bpy.ops.wm.call_menu(name='OPENXSI_MT_ice_catalog_options')
                elif x < 58*scale:
                    pane.search = ''
                    pane.category_offset = pane.detail_offset = 0
                else:
                    pane.search_original = pane.search
                    pane.search_caret = len(pane.search)
                    pane.search_select_all = bool(pane.search)
            elif x < left and top < 48:
                pane.tab = 'Task' if x < cut else 'Tool'
                cats = [c for c in catalog(pane)[0] if not c.startswith('TASK_SELECT:')]
                pane.category = cats[0] if cats else ''
                pane.category_offset = pane.detail_offset = 0
            elif x < cut and top >= 49:
                index = int((top-49)//CATALOG_ROW) + pane.category_offset
                if index < len(categories):
                    picked = categories[index]
                    if picked.startswith('TASK_SELECT:'):
                        win = context.window
                        def _open_task_menu():
                            if win in list(bpy.context.window_manager.windows):
                                with bpy.context.temp_override(window=win):
                                    bpy.ops.wm.call_menu(name='OPENXSI_MT_ice_task_filter')
                            return None
                        bpy.app.timers.register(_open_task_menu, first_interval=0.02)
                    else:
                        pane.category = picked
                        pane.detail_offset = 0
            elif x < left and top >= 49:
                index = int((top-49)//CATALOG_ROW) + pane.detail_offset
                if (index < len(details) and not details[index][1]
                    and event.type == 'LEFTMOUSE' and event.value == 'PRESS'):
                    pane.ice_catalog_drag = (details[index][0],x,y)
            elif rows and top >= 0:
                index = int(top//18) + pane.hierarchy_offset
                if index < len(rows):
                    depth, name, color, key = rows[index]
                    if color == HIERARCHY_MATERIAL and obj and bpy.data.materials.get(key):
                        target = (obj.session_uid,key,name)
                        if pane.material_preview != target:
                            pane.material_view = SimpleNamespace(
                                graph_ports=False,graph_wire=None,graph_thumbnails=False,graph_offsets={},
                                graph_pan=(0,0),hits=[],map=None,preview_modes={},pan_key=False,drag=None,
                                catalog_drag=None,catalog_offset=0,catalog_pointer=None,last_node_click=None,
                                node_drag=None,wire_origin=None)
                        pane.material_preview = target
                        pane.hierarchy_selection = (obj.session_uid,key)
                    elif key is not None:
                        box_x = region.width-right+hierarchy_inset(depth,scale,pane.hierarchy_x)
                        row_top = top%18
                        if box_x <= x < box_x+9*scale and 2 <= row_top <= 11:
                            if event.value == 'PRESS':
                                pane.folded.symmetric_difference_update({key})
                        elif obj and x >= box_x+12*scale:
                            pane.hierarchy_selection = (obj.session_uid,key)
                    elif obj and depth == 2 and name in created_tree_modifiers(obj):
                        pane.material_preview = pane.material_view = None
                        activate_created_tree(context, created_tree_modifiers(obj)[name], pane)
                    elif obj and depth == 2 and name == (source.name if source else obj.get('openxsi_ice_tree_name', 'ICE Tree')):
                        if created_canvas(context):
                            pane.runtime_owner = None
                            context.space_data.pin = False
                            previous_modifier = next((mod for mod in obj.modifiers
                                                      if mod.type == 'NODES' and mod.node_group
                                                      and not mod.node_group.get('openxsi_created_ice_tree')), None)
                            if previous_modifier:
                                obj.modifiers.active = previous_modifier
                        pane.material_preview = None
                        pane.material_view = None
                        pane.hierarchy_selection = None
                        now = monotonic()
                        previous = pane.last_tree_click
                        interval = context.preferences.inputs.mouse_double_click_time / 1000
                        repeated = (previous and previous[0] == obj.session_uid
                                    and now-previous[1] <= interval
                                    and abs(x-previous[2]) <= 4*scale and abs(y-previous[3]) <= 4*scale)
                        with context.temp_override(area=area, region=region):
                            if event.value == 'DOUBLE_CLICK' or repeated:
                                pane.last_tree_click = None
                                bpy.ops.openxsi.ice_tree_properties('INVOKE_DEFAULT')
                            else:
                                pane.last_tree_click = (obj.session_uid,now,x,y)
                                bpy.ops.openxsi.ice_frame_workflow(selected=False)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        cursor(False)
        return {'PASS_THROUGH'}


def created_canvas(context):
    tree = getattr(context.space_data, 'edit_tree', None)
    return bool(tree and tree.get('openxsi_created_ice_tree'))


def activate_created_tree(context, modifier, pane):
    context.active_object.modifiers.active = modifier
    pane.runtime_owner = context.active_object.session_uid
    pane.native_canvas = False
    pane.material_preview = pane.material_view = None
    context.space_data.pin = True
    context.space_data.node_tree = modifier.node_group
    pane.imported.tree = None
    context.area.tag_redraw()


def add_ice_tree(obj, reserved=()):
    used = {modifier.name for modifier in obj.modifiers} | set(reserved)
    name = 'ICETree'
    index = 1
    while name in used:
        name = f'ICETree{index}'
        index += 1
    graph = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    graph['openxsi_created_ice_tree'] = True
    graph.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    graph.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    source = graph.nodes.new('NodeGroupInput')
    output = graph.nodes.new('NodeGroupOutput')
    source['openxsi_ice_hidden_input'] = True
    output['openxsi_ice_root'] = True
    output.label = name
    source.location = (-220, 0)
    output.location = (220, 0)
    graph.links.new(source.outputs['Geometry'], output.inputs['Geometry'])
    modifier = obj.modifiers.new(name, 'NODES')
    modifier.node_group = graph
    obj.modifiers.active = modifier
    return modifier


class OPENXSI_OT_ice_create_tree(bpy.types.Operator):
    bl_idname = 'openxsi.ice_create_tree'
    bl_label = 'Create ICE Tree'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return bool(obj and obj.type in {'MESH', 'CURVES', 'POINTCLOUD'}
                    and obj.is_editable and obj.mode == 'OBJECT')

    def execute(self, context):
        obj = context.active_object
        pane = PANES.get(context.area.as_pointer()) if active(context) else None
        source = ice_imported_topology.graph(context, pane.imported) if pane else None
        reserved = [source.name] if source else []
        if emission_tree_view.applies(obj):
            reserved.extend(('ICETree', obj.get('openxsi_ice_tree_name', 'ICE Tree')))
        modifier = add_ice_tree(obj, reserved)
        if active(context):
            activate_created_tree(context, modifier, pane)
        return {'FINISHED'}


class OPENXSI_OT_ice_empty_point_cloud(bpy.types.Operator):
    bl_idname = 'openxsi.ice_empty_point_cloud'
    bl_label = 'Create Empty Point Cloud'
    bl_options = {'REGISTER','UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and context.collection is not None

    def execute(self, context):
        mesh = bpy.data.meshes.new('ICE Points')
        obj = bpy.data.objects.new('SI_pointcloud', mesh)
        context.collection.objects.link(obj)

        add_ice_tree(obj)

        for selected in context.selected_objects:
            selected.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        if context.area and context.area.ui_type == 'GeometryNodeTree':
            context.space_data.pin = False
            context.area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_ice_add_catalog_node(bpy.types.Operator):
    bl_idname = 'openxsi.ice_add_catalog_node'
    bl_label = 'Add ICE Catalog Node'
    bl_options = {'INTERNAL'}
    name: bpy.props.StringProperty()
    drop: bpy.props.BoolProperty(options={'SKIP_SAVE'})
    position: bpy.props.FloatVectorProperty(size=2,options={'SKIP_SAVE'})

    def execute(self, context):
        if emission_tree_view.applies(context.active_object) and not created_canvas(context):
            self.report({'INFO'}, 'Inspect the Basic Emission workflow nodes to change settings')
            return {'CANCELLED'}
        item = ENTRIES.get(self.name, {})
        if not item.get('node'):
            self.report({'WARNING'}, self.name + ': unsupported in OpenXSI')
            return {'CANCELLED'}
        source = showing_imported_source(context)
        space = context.space_data
        tree = getattr(space,'edit_tree',None)
        if source:
            _,modifier = tree_property_targets(context)
            if modifier:
                tree = modifier.node_group
        if tree is None or not tree.is_editable:
            self.report({'INFO'}, 'Select or create a Geometry Nodes group first')
            return {'CANCELLED'}
        node = None
        try:
            if factory_compound := item.get('factory_compound'):
                from ice_compound_import import import_compound

                node = import_compound(tree, SOFTIMAGE_ROOT / factory_compound)
            elif item.get('catalog_compound'):
                from ice_catalog_compounds import add_compound

                node = add_compound(tree, self.name)
            elif self.name == 'Execute':
                from ice_execute import add_execute

                node = add_execute(tree)
            else:
                node = tree.nodes.new(item['node'])
            node['openxsi_ice_source_kind'] = item.get('source_kind', 'node')
            node['openxsi_ice_catalog_name'] = self.name
            for key, value in item['settings'].items():
                setattr(node, key, value)
            if list_item := item.get('list_item'):
                node.list_items.new(*list_item)
            for index, value in item.get('input_defaults', {}).items():
                node.inputs[int(index)].default_value = value
            if output := item.get('output'):
                for socket in node.outputs:
                    socket.hide = socket.name != output
            node.label = self.name
            if self.name == 'Add Point':
                node.inputs['Count'].default_value = 1
            elif self.name == 'Integer to Scalar':
                node.inputs[1].default_value = 0.0
        except (OSError, ParseError, KeyError, RuntimeError, TypeError, ValueError) as error:
            if node is not None:
                tree.nodes.remove(node)
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        for other in tree.nodes:
            other.select = other == node
        tree.nodes.active = node
        pane = PANES.get(context.area.as_pointer())
        if source and pane:
            pane.runtime_owner = context.active_object.session_uid
            space.pin = True
            space.node_tree = tree
            self.report({'INFO'}, 'Showing editable runtime ICE graph')
        region = context.region
        if region and region.type == 'WINDOW':
            pixel = self.position if self.drop else (region.width/2,region.height/2)
            if pane and not pane.native_canvas:
                view = pane.imported
                if view.tree != tree.as_pointer():
                    scale = context.preferences.system.ui_scale or 1.
                    left,right = bounds(region.width,scale,pane)
                    ice_native_canvas.frame(view,tree,left,region.width-right,region.height)
                node.location = tuple((value-origin)/view.zoom for value,origin in zip(pixel,view.origin))
            else:
                node.location = region.view2d.region_to_view(*map(round,pixel))
        ice_native_canvas.push_canvas_undo(f'Add ICE Node: {self.name}')
        return {'FINISHED'}


def tree_property_targets(context):
    obj = context.active_object
    if not obj:
        return None, None
    source = ice_imported_topology.graph(context, SimpleNamespace(source_key=None,source_graph=None))
    if source:
        owner = source.record['object']
        runtime = next((candidate for candidate in context.scene.objects
                        if candidate.get(ice_imported_topology.OWNER_KEY) == owner), obj)
        modifier = next((item for item in runtime.modifiers
                         if item.type == 'NODES' and item.node_group
                         and item.name in {'Procedural Particles', 'ICE Cache Playback'}), None)
    else:
        modifier = next((item for item in obj.modifiers if item.type == 'NODES' and item.node_group
                         and item.node_group.get('openxsi_particle_visual')), None)
    return source, modifier


class OPENXSI_OT_ice_show_runtime_graph(bpy.types.Operator):
    bl_idname = 'openxsi.ice_show_runtime_graph'
    bl_label = 'Open Editable Runtime Graph'

    @classmethod
    def poll(cls, context):
        if not active(context) or not context.active_object:
            return False
        source, modifier = tree_property_targets(context)
        return bool(source and modifier and modifier.node_group.is_editable)

    def execute(self, context):
        source, modifier = tree_property_targets(context)
        if not source or not modifier or not modifier.node_group.is_editable:
            return {'CANCELLED'}
        pane = PANES[context.area.as_pointer()]
        pane.runtime_owner = context.active_object.session_uid
        pane.native_canvas = False
        pane.material_preview = pane.material_view = None
        context.space_data.pin = True
        context.space_data.node_tree = modifier.node_group
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_tree_properties(bpy.types.Operator):
    bl_idname = 'openxsi.ice_tree_properties'
    bl_label = 'ICE Tree Properties'
    bl_options = {'UNDO'}

    tree_name: bpy.props.StringProperty(name='Name')
    mute: bpy.props.BoolProperty(name='Mute')

    def invoke(self, context, _event):
        obj = context.active_object
        if not obj:
            return {'CANCELLED'}
        source, modifier = tree_property_targets(context)
        self.owner = obj
        self.can_mute = modifier is not None
        self.tree_name = source.name if source else obj.get('openxsi_ice_tree_name','ICE Tree')
        self.mute = self.can_mute and not (modifier.show_viewport or modifier.show_render)
        self.original_mute = self.mute
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def draw(self, _context):
        self.layout.use_property_split = True
        self.layout.prop(self,'tree_name')
        row = self.layout.row()
        row.enabled = self.can_mute
        row.prop(self,'mute')

    def execute(self, context):
        name = self.tree_name.strip()
        if not name or context.active_object != getattr(self,'owner',None):
            return {'CANCELLED'}
        source, modifier = tree_property_targets(context)
        if source:
            ice_imported_topology.rename(source,name)
        else:
            self.owner['openxsi_ice_tree_name'] = name
        if modifier and self.mute != self.original_mute:
            modifier.show_viewport = modifier.show_render = not self.mute
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_keep_compound(bpy.types.Operator):
    bl_idname = 'openxsi.ice_keep_compound'
    bl_label = 'Mark Compound as Asset'
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        space = context.space_data
        return bool(space and space.type == 'NODE_EDITOR' and len(space.path) > 1
                    and space.edit_tree and space.edit_tree.is_editable)

    def execute(self, context):
        compound = context.space_data.edit_tree
        compound.asset_mark()
        compound.use_fake_user = True
        return {'FINISHED'}


class OPENXSI_MT_ice_task_filter(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_ice_task_filter'
    bl_label = 'Select ICE Task'
    def draw(self, context):
        pane = PANES.get(context.area.as_pointer()) if getattr(context, 'area', None) else None
        if pane is None and PANES:
            pane = next(iter(PANES.values()))
        active = pane.task_filter if pane else 'Particles'
        for tname in TASK_NAMES:
            op = self.layout.operator('openxsi.ice_set_task_filter', text=tname,
                                      icon='RADIOBUT_ON' if tname == active else 'BLANK1')
            op.task_name = tname

class OPENXSI_OT_ice_set_task_filter(bpy.types.Operator):
    bl_idname = 'openxsi.ice_set_task_filter'
    bl_label = 'Set ICE Task Filter'
    task_name: bpy.props.StringProperty(default='Particles')
    def execute(self, context):
        pane = PANES.get(context.area.as_pointer()) if getattr(context, 'area', None) else None
        if pane is None and PANES:
            pane = next(iter(PANES.values()))
        if pane is not None:
            pane.task_filter = self.task_name
            cats = [c for c in catalog(pane)[0] if not c.startswith('TASK_SELECT:')]
            pane.category = cats[0] if cats else ''
            pane.category_offset = pane.detail_offset = 0
        for win in bpy.context.window_manager.windows:
            for a in win.screen.areas:
                a.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_ice_toggle_unsupported(bpy.types.Operator):
    bl_idname = 'openxsi.ice_toggle_unsupported'
    bl_label = 'Toggle Unsupported ICE Reference'

    @classmethod
    def poll(cls, context):
        return active(context)

    def execute(self, context):
        pane = PANES[context.area.as_pointer()]
        pane.show_unsupported = not pane.show_unsupported
        categories, _ = catalog(pane)
        if pane.category not in categories:
            pane.category = next(iter(categories), '')
        pane.category_offset = pane.detail_offset = 0
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_ice_toggle_overview(bpy.types.Operator):
    bl_idname = 'openxsi.ice_toggle_overview'
    bl_label = "Bird's Eye View"

    @classmethod
    def poll(cls, context):
        return active(context) and emission_tree_view.applies(context.active_object)

    def execute(self, context):
        pane = PANES[context.area.as_pointer()]
        pane.show_overview = not pane.show_overview
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_ice_create(bpy.types.Menu):
    bl_label = 'Create'

    def draw(self, context):
        self.layout.operator('openxsi.ice_create_tree')
        self.layout.separator()
        self.layout.operator('openxsi.ice_empty_point_cloud', text='Empty Point Cloud')


class OPENXSI_OT_ice_toggle_canvas(bpy.types.Operator):
    bl_idname = 'openxsi.ice_toggle_canvas'
    bl_label = 'Switch Imported ICE Canvas'

    def execute(self, context):
        pane = PANES.get(context.area.as_pointer())
        if not pane:
            return {'CANCELLED'}
        if pane.runtime_owner is not None:
            pane.runtime_owner = None
            context.space_data.pin = False
        else:
            pane.native_canvas = not pane.native_canvas
        pane.imported.gesture = None
        pane.imported.navigate = False
        context.area.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_ice_show(bpy.types.Menu):
    bl_label = 'Show'

    def draw(self, context):
        pane = PANES.get(context.area.as_pointer())
        if pane and not emission_tree_view.applies(context.active_object):
            self.layout.operator('openxsi.ice_toggle_canvas',
                                 text=('Imported ICE Source' if pane.runtime_owner is not None
                                       else 'OpenXSI Canvas' if pane.native_canvas else 'Blender Canvas'))
        pane = PANES.get(context.area.as_pointer()) if context.area else None
        self.layout.operator('openxsi.ice_toggle_overview',
                             icon='CHECKBOX_HLT' if pane and pane.show_overview else 'CHECKBOX_DEHLT')
        self.layout.operator('openxsi.ice_attributes', text='ICE Attribute Editor')


def showing_imported_source(context):
    pane = PANES.get(context.area.as_pointer()) if context.area else None
    obj = context.active_object
    if (pane and obj and not pane.native_canvas and pane.runtime_owner != obj.session_uid
            and not emission_tree_view.applies(obj)):
        return ice_imported_topology.graph(context,pane.imported)
    return None


def editable_ice_graph(context):
    if (not active(context) or (emission_tree_view.applies(context.active_object) and not created_canvas(context))
            or showing_imported_source(context)):
        return None
    tree = getattr(context.space_data, 'edit_tree', None)
    return tree if tree and tree.is_editable else None


def ice_node_category_menu(index, category, names):
    def draw(self, _context):
        for name in names:
            self.layout.operator('openxsi.ice_add_catalog_node', text=name).name = name

    identifier = f'OPENXSI_MT_ice_nodes_{index}'
    return type(identifier, (bpy.types.Menu,), {
        '__module__': __name__, 'bl_label': category, 'draw': draw,
    })


ICE_NODE_MENUS = tuple(
    ice_node_category_menu(index, category, supported)
    for index, (category, names) in enumerate(TOOL_CATALOG.items())
    if category != 'Blender - Geometry'
    and (supported := tuple(name for name in names if ENTRIES[name].get('node')))
)


class OPENXSI_MT_ice_nodes(bpy.types.Menu):
    bl_label = 'Nodes'

    def draw(self, context):
        layout = self.layout.column()
        layout.enabled = editable_ice_graph(context) is not None
        for menu in ICE_NODE_MENUS:
            layout.menu(menu.__name__, text=menu.bl_label)


class OPENXSI_OT_ice_delete_unconnected(bpy.types.Operator):
    bl_idname = 'openxsi.ice_delete_unconnected'
    bl_label = 'Delete Unconnected Nodes'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return editable_ice_graph(context) is not None

    def execute(self, context):
        tree = editable_ice_graph(context)
        linked = {node for link in tree.links for node in (link.from_node, link.to_node)}
        protected = {'NodeGroupInput', 'NodeGroupOutput', 'NodeFrame'}
        isolated = [node for node in tree.nodes
                    if node not in linked and node.bl_idname not in protected]
        for node in isolated:
            tree.nodes.remove(node)
        if isolated:
            self.report({'INFO'}, f'Deleted {len(isolated)} unconnected nodes')
        return {'FINISHED'} if isolated else {'CANCELLED'}


class OPENXSI_MT_ice_tools(bpy.types.Menu):
    bl_label = 'ICE Tools'

    def draw(self, context):
        self.layout.operator('openxsi.ice_empty_point_cloud')
        from ice_modeling_tools import draw_tools

        draw_tools(self.layout)
        self.layout.separator()
        for part in range(1, 5):
            self.layout.operator('openxsi.ice_particle_galaxy', text=f'Particle Galaxy — Part {part}').part = part
        pane = PANES.get(context.area.as_pointer()) if context.area else None
        showing = pane and pane.show_unsupported
        self.layout.operator('openxsi.ice_toggle_unsupported',
                             text='Hide Unsupported ICE Tools' if showing else 'Show Unsupported ICE Tools')
        if emission_tree_view.applies(context.active_object):
            for action,label in (
                ('SELECT','Select and Move Tool'), ('PAN','Pan and Zoom Tool'),
                ('SNAP','Snap to Grid'), ('TOGGLE_GRID','Disable Grid Snapping' if pane and pane.snap else 'Enable Grid Snapping'),
                ('ARRANGE','Rearrange'),
            ):
                self.layout.operator('openxsi.ice_layout_action',text=label).action = action
            self.layout.operator('openxsi.ice_frame_workflow',text='Frame All')
            self.layout.operator('openxsi.ice_frame_workflow',text='Frame Selection').selected = True
        else:
            self.layout.operator('node.view_all', text='Frame All')
            self.layout.operator('node.view_selected', text='Frame Selection')
        self.layout.operator('wm.search_menu', text='Search Commands')


class OPENXSI_OT_ice_import_compound(bpy.types.Operator, ImportHelper):
    bl_idname = 'openxsi.ice_import_compound'
    bl_label = 'Import Compound'
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = '.xsicompound'
    filter_glob: bpy.props.StringProperty(default='*.xsicompound', options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return editable_ice_graph(context) is not None

    def execute(self, context):
        from ice_compound_import import import_compound

        tree = editable_ice_graph(context)
        if tree is None:
            return {'CANCELLED'}
        try:
            node = import_compound(tree, Path(self.filepath))
        except (OSError, ParseError, ValueError, KeyError, RuntimeError) as error:
            self.report({'ERROR'}, str(error))
            return {'CANCELLED'}
        for other in tree.nodes:
            other.select = other == node
        tree.nodes.active = node
        region = next((item for item in context.area.regions if item.type == 'WINDOW'), None)
        if region:
            node.location = region.view2d.region_to_view(region.width / 2, region.height / 2)
        return {'FINISHED'}


class OPENXSI_MT_ice_compound_workflows(bpy.types.Menu):
    bl_label = 'Compound Workflows'

    def draw(self, context):
        self.layout.operator('openxsi.ice_bend_strands')
        self.layout.operator('openxsi.ice_legolize_point_cloud')
        self.layout.operator('openxsi.ice_legolize')
        self.layout.operator('openxsi.ice_insert_legolize')
        self.layout.operator('openxsi.ice_inspect_legolize')
        self.layout.operator('openxsi.ice_add_bend_compound')
        self.layout.operator('openxsi.ice_variable_fk')
        self.layout.operator('openxsi.ice_workflow_properties')
        self.layout.operator('openxsi.ice_bend_profile')


class OPENXSI_MT_ice_compounds(bpy.types.Menu):
    bl_label = 'Compounds'

    def draw(self, context):
        layout = self.layout
        if emission_tree_view.applies(context.active_object):
            layout.operator('openxsi.ice_create_compound')
        else:
            layout.operator('node.group_make', text='Create Compound')
            layout.operator('node.group_edit', text='Edit Compound').exit = False
            layout.operator('node.group_ungroup', text='Explode Compound')
            if OPENXSI_OT_ice_keep_compound.poll(context):
                layout.operator('openxsi.ice_keep_compound')
        layout.separator()
        if editable_ice_graph(context) is not None:
            layout.operator('openxsi.ice_comment', text='Create Comment…')
        layout.operator('openxsi.ice_import_compound', text='Import Compound...')
        layout.operator('openxsi.ice_export_compound', text='Export Compound...')
        layout.menu('OPENXSI_MT_ice_compound_workflows')


class OPENXSI_MT_ice_user_tools(bpy.types.Menu):
    bl_label = 'ICE User Tools'

    def draw(self, context):
        self.layout.operator('openxsi.ice_delete_unconnected')
        self.layout.separator()
        for part in range(1, 5):
            self.layout.operator('openxsi.ice_particle_galaxy', text=f'Particle Galaxy - Part {part}').part = part
        self.layout.separator()
        self.layout.menu('NODE_MT_add', text='Blender Geometry Nodes')


def update_private_compound_colors(tree):
    changed = False
    for node in tree.nodes:
        definition = getattr(node, 'node_tree', None)
        if not definition or not (definition.get('openxsi_private_compound') or
                                  definition.get('openxsi_legolize')):
            continue

        def connected(socket):
            return any(wire.is_valid and not wire.is_muted for wire in socket.links)

        required = definition.get('openxsi_required_inputs')
        if required is None:
            required = ('Geometry',) if definition.get('openxsi_legolize') else (
                socket.name for socket in node.inputs if socket.type == 'GEOMETRY')
        ready = all(name in node.inputs and connected(node.inputs[name]) for name in required)
        if node.outputs:
            ready = ready and any(connected(socket) for socket in node.outputs)
        color = (.57, .25, .72) if ready else (.77, .16, .20)
        if not node.use_custom_color or any(abs(a - b) > .001 for a, b in zip(node.color, color)):
            node.use_custom_color = True
            node.color = color
            changed = True
    return changed


def ensure_input_handlers():
    if not bpy.context.window_manager:
        return
    from workspace_switch import is_openxsi_workspace

    context = bpy.context
    for window in context.window_manager.windows:
        screen = window.screen
        if not screen or not (screen.get(FLOATING) or is_openxsi_workspace(window.workspace)):
            continue
        if window.as_pointer() in WINDOWS:
            continue
        for area in screen.areas:
            if area.ui_type != 'GeometryNodeTree':
                continue
            region = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if region:
                with context.temp_override(window=window, area=area, region=region):
                    prepare(context)
                break


def refresh_private_compound_colors():
    from workspace_switch import is_openxsi_workspace

    found_node = False
    for window in bpy.context.window_manager.windows:
        if not window.screen or not (window.screen.get(FLOATING) or is_openxsi_workspace(window.workspace)):
            continue
        for area in window.screen.areas:
            if area.ui_type == 'GeometryNodeTree':
                found_node = True
                tree = area.spaces.active.edit_tree
                if tree and tree.is_editable and update_private_compound_colors(tree):
                    area.tag_redraw()
    if found_node:
        ensure_input_handlers()
        return .25
    return 1.0


def register():
    from ice_compound_export import OPENXSI_OT_ice_export_compound
    import ice_attribute_editor

    ice_attribute_editor.register()
    __import__('ice_modeling_tools').register()

    bpy.utils.register_class(OPENXSI_OT_ice_export_compound)
    bpy.utils.register_class(ice_native_canvas.OPENXSI_OT_ice_native_edit)
    bpy.utils.register_class(ice_native_canvas.OPENXSI_OT_ice_edit_source_compound)
    bpy.utils.register_class(ice_native_canvas.OPENXSI_OT_ice_compound_properties)
    bpy.utils.register_class(ice_native_canvas.OPENXSI_OT_ice_comment)
    bpy.utils.register_class(OPENXSI_OT_ice_toggle_canvas)
    from ice_legolize import (OPENXSI_OT_ice_insert_legolize, OPENXSI_OT_ice_legolize,
                               OPENXSI_OT_ice_inspect_legolize,
                              OPENXSI_OT_ice_legolize_point_cloud)
    bpy.utils.register_class(OPENXSI_OT_ice_legolize_point_cloud)
    bpy.utils.register_class(OPENXSI_OT_ice_insert_legolize)
    bpy.utils.register_class(OPENXSI_OT_ice_inspect_legolize)
    bpy.utils.register_class(OPENXSI_OT_ice_legolize)
    from ice_galaxy import OPENXSI_OT_ice_particle_galaxy
    bpy.utils.register_class(OPENXSI_OT_ice_particle_galaxy)
    bpy.utils.register_class(OPENXSI_MT_ice_catalog_options)
    bpy.utils.register_class(OPENXSI_OT_ice_search_catalog)
    bpy.utils.register_class(OPENXSI_OT_ice_frame_workflow)
    bpy.utils.register_class(OPENXSI_OT_ice_tree_properties)
    bpy.utils.register_class(OPENXSI_OT_ice_show_runtime_graph)
    bpy.utils.register_class(OPENXSI_OT_ice_keep_compound)
    bpy.utils.register_class(OPENXSI_OT_ice_create_compound)
    bpy.utils.register_class(OPENXSI_OT_ice_edit_wire)
    bpy.utils.register_class(OPENXSI_OT_ice_open_compound)
    bpy.utils.register_class(OPENXSI_OT_ice_commit_layout)
    bpy.utils.register_class(OPENXSI_OT_ice_move_shader_card)
    bpy.utils.register_class(OPENXSI_OT_ice_layout_action)
    for cls in (OPENXSI_OT_ice_tree_input, OPENXSI_OT_ice_create_tree, OPENXSI_OT_ice_empty_point_cloud, OPENXSI_OT_ice_add_catalog_node,
                OPENXSI_MT_ice_task_filter, OPENXSI_OT_ice_set_task_filter, OPENXSI_OT_ice_toggle_unsupported, OPENXSI_OT_ice_toggle_overview,
                OPENXSI_MT_ice_create, OPENXSI_MT_ice_show, OPENXSI_OT_ice_delete_unconnected,
                *ICE_NODE_MENUS, OPENXSI_MT_ice_nodes, OPENXSI_MT_ice_tools, OPENXSI_OT_ice_import_compound,
                OPENXSI_MT_ice_compound_workflows, OPENXSI_MT_ice_compounds, OPENXSI_MT_ice_user_tools):
        bpy.utils.register_class(cls)
    if not bpy.app.background:
        bpy.types.SpaceNodeEditor.draw_handler_add(draw, (), 'WINDOW', 'POST_PIXEL')
        bpy.app.timers.register(refresh_private_compound_colors, persistent=True)






















