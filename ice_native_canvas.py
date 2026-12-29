"""Editable canvas for imported ICE Geometry Nodes groups."""
import json
from dataclasses import dataclass, field
from math import cos, sin, tau

import bpy

import ice_imported_topology
import ice_execute


@dataclass
class View:
    tree: int = 0
    zoom: float = 1.0
    origin: tuple = (0.0, 0.0)
    gesture: tuple | None = None
    cursor: tuple = (0.0, 0.0)
    details: dict = field(default_factory=dict)
    navigate: bool = False
    rectangle_zoom: bool = False
    folded_groups: set = field(default_factory=set)
    source_key: tuple | None = None
    source_graph: ice_imported_topology.Graph | None = None
    interface_bounds: tuple | None = None
    parent_views: dict = field(default_factory=dict)
    state_source: tuple | None = None
    state_edit_key: tuple | None = None
    state_graph: ice_imported_topology.Graph | None = None


def catalog_name(node):
    return node.get('openxsi_ice_catalog_name', '') if hasattr(node, 'bl_rna') else ''


def build_array(node):
    return node.bl_idname == 'GeometryNodeCombineList' and catalog_name(node) == 'Build Array'


def extension_socket(socket):
    return socket.bl_idname == 'NodeSocketVirtual' and build_array(socket.node)


def expandable_input(socket):
    if socket.is_output:
        return False
    if isinstance(socket, ice_imported_topology.Port):
        return bool(socket.entry.get('extension'))
    return (extension_socket(socket) or getattr(socket, 'is_multi_input', False)
            or (ice_execute.is_execute(socket.node) and socket.name == 'New Port'))


def input_family(port):
    return port.entry.get('family', port.entry['name'])


def sockets(node):
    return ([s for s in node.inputs if s.enabled and not s.hide
             and not ice_execute.is_base_socket(s)
             and (s.bl_idname != 'NodeSocketVirtual' or extension_socket(s))],
            [s for s in node.outputs if s.enabled and not s.hide and s.bl_idname != 'NodeSocketVirtual'])


MINIMAL, CONNECTED, FULL = range(3)


def detail_mode(view, tree, node):
    nested_source = isinstance(tree,ice_imported_topology.Graph) and tree.record.get('compound')
    return view.details.get((tree.session_uid, node.name), FULL if catalog_name(node) or nested_source else CONNECTED)


def port_rows(view, tree, node, inputs, outputs):
    groups = ice_imported_topology.PORT_GROUPS.get(node.type, ())
    assigned = {name for _, names in groups for name in names}
    ungrouped = [port for port in inputs if input_family(port) not in assigned]
    if node.type == 'Simulation_Root':
        order = {'Emitter': 0, 'Forces': 1, 'Execute1': 2, 'Simulate': 3}
        ungrouped.sort(key=lambda port: order.get(input_family(port),4))
    for port in (*outputs, *ungrouped):
        yield None, (port,)
    for title, names in groups:
        ports = tuple(port for name in names for port in inputs if input_family(port) == name)
        key = (tree.session_uid, node.name, title)
        yield (title, key in view.folded_groups), ports


def cards(view, tree):
    for node in tree.nodes:
        if node.type == 'FRAME' or (hasattr(node,'bl_rna') and node.get('openxsi_ice_hidden_input')):
            continue
        inputs, outputs = sockets(node)
        mode = detail_mode(view, tree, node)
        if mode != FULL and not (created_root(node) or node.type == 'ICETree'):
            inputs = [s for s in inputs if s.is_linked or (mode == CONNECTED and expandable_input(s))]
        if mode == MINIMAL:
            outputs = [s for s in outputs if s.is_linked]
        if isinstance(tree, ice_imported_topology.Graph) and mode != MINIMAL:
            rows = []
            for group, ports in port_rows(view, tree, node, inputs, outputs):
                if group:
                    rows.append((group, ports if group[1] else ()))
                    if group[1]:
                        continue
                rows.extend((None, (port,)) for port in ports)
        else:
            rows = [(None, (port,)) for port in (*outputs, *inputs)]
        height = 26 if mode == MINIMAL else 33 + 17 * len(rows)
        name = catalog_name(node)
        width = max(104, 42+8*len(name)) if name else max(104, node.width)
        if name:
            width = max(width, *(24+6.5*len(port_label(socket)) for socket in (*inputs,*outputs)), 104)
        yield node, rows, width, height


def comment_nodes(tree):
    return (node for node in tree.nodes if node.type == 'FRAME' and hasattr(node, 'get'))


def comment_size(node):
    return max(120., node.width), max(36., node.get('openxsi_comment_height', node.dimensions.y or 90.))


def comment_rectangles(view, tree):
    zoom = view.zoom
    ox, oy = view.origin
    for node in comment_nodes(tree):
        x, y = node.location_absolute
        if view.gesture and view.gesture[0] == 'MOVE' and node.name in view.gesture[3]:
            x += (view.cursor[0]-view.gesture[1])/zoom
            y += (view.cursor[1]-view.gesture[2])/zoom
        x, y = ox+x*zoom, oy+y*zoom
        width, height = comment_size(node)
        yield node, (x,y-height*zoom,x+width*zoom,y)


def comment_header_hit(view, tree, x, y):
    bar = max(14., 20*view.zoom)
    return next((node for node,(left,bottom,right,top) in reversed(list(comment_rectangles(view,tree)))
                 if left <= x <= right and max(bottom,top-bar) <= y <= top),None)


def draw_comments(view, tree, left, right, height, rounded, text):
    from gpu import state

    previous = state.blend_get()
    state.blend_set('ALPHA')
    try:
        for node,(x,bottom,end,top) in comment_rectangles(view,tree):
            x,end = max(x,left),min(end,right)
            bottom = max(bottom,0.)
            clipped_top = min(height,top)
            if x >= end or bottom >= clipped_top:
                continue
            color = tuple(node.color) if node.use_custom_color else (.68,.61,.38)
            border = (.81,.85,.82,1) if node.select else (.24,.26,.25,1)
            rounded(x,bottom,end,clipped_top,4,border)
            fill = tuple(.58*(1-node.get('openxsi_comment_alpha',.18))
                         + channel*node.get('openxsi_comment_alpha',.18) for channel in color)
            rounded(x+1,bottom+1,end-1,clipped_top-1,3,(*fill,.68))
            bar = max(bottom,top-max(14.,20*view.zoom))
            if bar < clipped_top:
                rounded(x+1,bar,end-1,clipped_top-1,2,(*color,.94))
                ink = (.10,.11,.11,1) if sum(color) > 1.35 else (.98,.98,.96,1)
                if top <= height:
                    text(x+6,bar+3,node.label or node.name,end-x-12,ink,
                         size=max(9.,min(14.,12*view.zoom)),bold=True)
    finally:
        state.blend_set(previous)


def frame(view, tree, left, right, height, selected=False):
    layout = [(n, w, h) for n, _, w, h in cards(view, tree)]
    if view.interface_bounds:
        layout = [(n,w,h) for n,w,h in layout if n.type not in {'GROUP_INPUT','GROUP_OUTPUT'}]
    layout.extend((node,*comment_size(node)) for node in comment_nodes(tree))
    if selected and any(n.select for n, _, _ in layout):
        layout = [(n, w, h) for n, w, h in layout if n.select]
    view.tree = tree.as_pointer()
    view.gesture = None
    if not layout:
        view.zoom, view.origin = 1, ((left + right) / 2, height / 2)
        return
    x0 = min(n.location_absolute.x for n, _, _ in layout)
    x1 = max(n.location_absolute.x + w for n, w, _ in layout)
    y0 = min(n.location_absolute.y - h for n, _, h in layout)
    y1 = max(n.location_absolute.y for n, _, _ in layout)
    view.zoom = min(1.15, max(.025, min(max(1, right-left-40)/(x1-x0), max(1, height-44)/(y1-y0))))
    view.origin = ((left+right)/2 - (x0+x1)*view.zoom/2, height/2 - (y0+y1)*view.zoom/2)


def geometry(view, tree):
    z = view.zoom
    ox, oy = view.origin
    boundary = {}
    if view.interface_bounds:
        left, right, height, scale = view.interface_bounds
        for kind, x in (('GROUP_INPUT', left), ('GROUP_OUTPUT', right-20*scale)):
            node = next((n for n in tree.nodes if n.type == kind), None)
            if node:
                boundary[node.name] = (x, height, scale)
    for node, rows, width, height in cards(view, tree):
        if node.name in boundary:
            x, viewport_height, scale = boundary[node.name]
            inputs, outputs = sockets(node)
            port_x = x+14*scale if node.type == 'GROUP_INPUT' else x+6*scale
            ports = [(socket,port_x,viewport_height-(48+17*index)*scale,False)
                     for index,socket in enumerate((*inputs,*outputs))]
            yield node, (x,0,x+20*scale,viewport_height-30*scale), ports, None
            continue
        x, y = node.location_absolute
        if view.gesture and view.gesture[0] == 'MOVE' and node.name in view.gesture[3]:
            x += (view.cursor[0] - view.gesture[1])/z
            y += (view.cursor[1] - view.gesture[2])/z
        x, y = ox+x*z, oy+y*z
        ports = []
        mode = detail_mode(view, tree, node)
        groups = []
        sides = {False: [], True: []}
        if mode == MINIMAL:
            for _, (socket,) in rows:
                sides[socket.is_output].append(socket)
        for index, (group, sockets_in_row) in enumerate(rows):
            if group:
                groups.append((*group, y-(32+17*index)*z))
            for socket in sockets_in_row:
                if mode == MINIMAL:
                    side = sides[socket.is_output]
                    offset = 7 + 13 * (side.index(socket)+1)/(len(side)+1)
                else:
                    offset = 32 + 17*index
                ports.append((socket, x+width*z if socket.is_output else x, y-offset*z, group is not None))
        yield node, (x, y-height*z, x+width*z, y), ports, groups


PORT_COLORS = {
    **ice_imported_topology.COLORS,
    'GEOMETRY': (.22,.53,.42,1), 'VECTOR': (.37,.36,.72,1),
    'RGBA': (.73,.44,.18,1), 'VALUE': (.42,.57,.31,1),
    'BOOLEAN': (.66,.33,.52,1), 'INT': (.26,.49,.61,1),
}


SOURCE_PALETTE = {
    'Simple State': (.67, .54, .63, 1),
    'State Machine': (.67, .54, .63, 1),
    'PassThroughNode': (.61, .73, .40, 1),
    'ExecuteNode': (.61, .73, .40, 1),
    'IfNode': (.61, .73, .40, 1),
    'Simulation_Root': (.45, .68, .57, 1),
    'ICETree': (.45, .68, .56, 1),
    'Emit_from_Geometry': (.63, .58, .38, 1),
    'State': (.67, .54, .63, 1),
    'SceneReferenceNode': (.40, .59, .72, 1),
    'SimulateParticlesNode': (.41, .58, .71, 1),
    'Kill_Particles': (.41, .59, .72, 1),
    'Test_Inside_Geometry': (.79, .64, .34, 1),
    'Bounce_off_Surface': (.61, .73, .40, 1),
    'Randomize_Around_Value': (.61, .73, .40, 1),
    'Randomize_Color_by_Gradient': (.61, .73, .40, 1),
}


def created_root(node):
    return hasattr(node,'bl_rna') and bool(node.get('openxsi_ice_root'))


def palette(node):
    kind = node.bl_idname
    if created_root(node):
        return SOURCE_PALETTE['ICETree']
    if kind in SOURCE_PALETTE:
        return SOURCE_PALETTE[kind]
    if build_array(node):
        return (.61,.73,.40,1)
    if node.type in {'GROUP_INPUT','GROUP_OUTPUT'}:
        return (.42,.57,.53,1)
    if node.type == 'GROUP':
        return (.65,.60,.41,1)
    if any(label in kind for label in ('Raycast','ObjectInfo','Input','Sample','NamedAttribute')):
        return (.39,.56,.70,1)
    if kind.startswith(('ShaderNode','FunctionNode')) or any(
            label in kind for label in ('Proximity','Switch','Compare')):
        return (.57,.67,.40,1)
    return (.36,.59,.48,1)


def detail_button(box, zoom):
    _, _, right, top = box
    unit = max(.48, min(1.35, zoom))
    return right-18*unit, top-19*unit, right-4*unit, top-5*unit


def compound_badge(box, zoom):
    x, _, _, top = box
    radius = max(6., 8*zoom)
    return x+radius+3, top+radius+1, radius


def hovered_compound(rows, pointer, zoom, is_compound=None):
    if pointer:
        x,y = pointer
        for node, box, _, _ in reversed(rows):
            if hasattr(node, 'bl_rna') and (node.type != 'GROUP' or not node.node_tree):
                continue
            if not (is_compound(node) if is_compound is not None else hasattr(node, 'bl_rna')):
                continue
            a,b,c,d = box
            cx,cy,radius = compound_badge(box,zoom)
            over_badge = (x-cx)**2+(y-cy)**2 <= radius**2
            if (a <= x <= c and b <= y <= d) or (abs(x-cx) <= radius and d <= y <= cy+radius):
                return node, (cx,cy,radius), over_badge
    return None


def zoom_at(view, x, y, rate):
    old = view.zoom
    view.zoom = min(3.5,max(.025,old*rate))
    ratio = view.zoom/old
    view.origin = (x+(view.origin[0]-x)*ratio, y+(view.origin[1]-y)*ratio)


def hold_navigation_zoom(area, active, zoom, button):
    rate = 1.065 if button == 'MIDDLEMOUSE' else 1/1.065

    def tick():
        if not active():
            return None
        try:
            zoom(rate)
            area.tag_redraw()
        except ReferenceError:
            return None
        return .05

    if tick() is not None:
        bpy.app.timers.register(tick, first_interval=.16)


def start_navigation_zoom(area, view, x, y, button):
    gesture = ('ZOOM', button)
    view.gesture = gesture
    hold_navigation_zoom(area, lambda: view.gesture is gesture,
                         lambda rate: zoom_at(view,x,y,rate), button)


def wire_points(start, end, bend):
    x, y = start
    ex, ey = end
    points = []
    for i in range(25):
        t = i/24
        u = 1-t
        points.append((u**3*x+3*u*u*t*(x+bend)+3*u*t*t*(ex-bend)+t**3*ex,
                       (u**3+3*u*u*t)*y+(3*u*t*t+t**3)*ey))
    return points


def draw_wire(shader, points, color, width=2., *, dashed=False):
    from gpu import state
    from gpu_extras.batch import batch_for_shader

    previous = state.line_width_get()
    try:
        state.line_width_set(width)
        shader.bind()
        shader.uniform_float('color', color)
        if dashed:
            points = [point for a,b in zip(points,points[1:])
                      for point in (a,(a[0]+.55*(b[0]-a[0]),a[1]+.55*(b[1]-a[1])))]
        batch_for_shader(shader, 'LINES' if dashed else 'LINE_STRIP', {'pos': points}).draw(shader)
    finally:
        state.line_width_set(previous)


def wire_distance(points, pointer):
    x,y = pointer
    best = float('inf')
    for (ax,ay),(bx,by) in zip(points,points[1:]):
        dx,dy = bx-ax,by-ay
        length = dx*dx+dy*dy
        ratio = min(1.,max(0.,((x-ax)*dx+(y-ay)*dy)/length)) if length else 0.
        best = min(best,(x-ax-ratio*dx)**2+(y-ay-ratio*dy)**2)
    return best


def wire_labels(labels, left, right, height, scale, rounded, text):
    import blf

    if right-left < 36*scale or height < 40*scale:
        return
    blf.size(0,11*scale)
    for index,(anchor,label) in enumerate(labels):
        x,y = anchor
        if not (left <= x <= right and 16*scale <= y <= height):
            continue
        width = min(right-left-8*scale,blf.dimensions(0,label)[0]+12*scale)
        x = min(right-width-4*scale,max(left+4*scale,x-width-3*scale if index==0 else x+3*scale))
        y = min(height-23*scale,max(17*scale,y-9*scale))
        rounded(x,y,x+width,y+19*scale,1*scale,(.29,.29,.27,1))
        rounded(x+1,y+1,x+width-1,y+19*scale-1,0,(.99,.98,.90,1))
        text(x+6*scale,y+5*scale,label,width-12*scale,size=11*scale)


def port_label(port):
    if created_root(port.node):
        return 'Port1'
    if not port.is_output and ice_execute.is_execute(port.node) and port.name == 'New Port':
        count = sum(s.name.startswith('Port') for s in port.node.inputs)
        return f'New (Port{count}) …'
    if build_array(port.node):
        if port.is_output:
            return 'Array'
        if extension_socket(port):
            return f'New (Value{len(port.node.inputs)-1}) …'
        return f'Value{next(i for i, socket in enumerate(port.node.inputs,1) if socket == port)}'
    return port.name


def port_caption(port):
    return f'{port.node.label or port.node.name} : {port_label(port)}'


def draw_compound_border(rounded, box, unit, color, selected=False):
    left, bottom, right, top = box
    if min(right-left, top-bottom) <= 8*unit:
        return
    outline = (.92,.93,.90,1) if selected else (.09,.10,.10,1)
    for inset, fill in ((0, outline), (1, (.58,.60,.58,1)), (2.5, (.09,.10,.10,1)), (3.5, color)):
        pad = inset*unit
        rounded(left+pad,bottom+pad,right-pad,top-pad,(7-inset)*unit,fill)


def draw_port_ring(shader, x, y, radius, color, scale):
    muted = tuple(.55 * component + .45 * .55 for component in color[:3]) + (1,)
    points = [(x+radius*cos(tau*i/20), y+radius*sin(tau*i/20)) for i in range(21)]
    draw_wire(shader, points, muted, max(1., scale))



def draw(view, tree, left, right, height, scale, rounded, text, pointer=None, *, is_compound):
    import gpu
    from material_schematic import draw_card
    if view.tree != tree.as_pointer():
        frame(view, tree, left, right, height)
    rows = list(geometry(view, tree))
    draw_comments(view,tree,left,right,height,rounded,text)
    compound = hovered_compound(rows,pointer,view.zoom,is_compound)
    node_pointer = pointer
    blocked = set()
    if isinstance(tree,ice_imported_topology.Graph):
        errors,blocked = tree.diagnostic_nodes()
    else:
        errors = {}
        for link in tree.links:
            if not link.is_valid and not link.is_muted:
                errors.setdefault(link.to_node.name,'Invalid connection: '+link.to_socket.name)
    ports = {s.as_pointer(): (x,y) for _, _, items, _ in rows for s,x,y,_ in items}
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    hovered = None
    best = (5*scale)**2
    if pointer and any(a <= pointer[0] <= c and b <= pointer[1] <= d for _,(a,b,c,d),_,_ in rows):
        pointer = None
    for link in tree.links:
        start = ports.get(link.from_socket.as_pointer())
        end = ports.get(link.to_socket.as_pointer())
        if start and end:
            points = wire_points(start,end,max(20*view.zoom,abs(end[0]-start[0])*.48))
            interface_link = view.interface_bounds and (
                link.from_socket.node.type == 'GROUP_INPUT' or link.to_socket.node.type == 'GROUP_OUTPUT')
            draw_wire(shader,points,PORT_COLORS.get(link.from_socket.type,(.38,.40,.42,1)),2.5*scale,
                      dashed=bool(interface_link))
            if pointer:
                distance = wire_distance(points,pointer)
                if distance < best:
                    best,hovered = distance,(link,points,start,end)
    if hovered:
        draw_wire(shader,hovered[1],(.98,.98,.96,1),3*scale)
    if view.gesture and view.gesture[0] in {'WIRE','WIRE_INPUT'}:
        anchor = ports.get(view.gesture[1].as_pointer())
        if anchor:
            start, end = (view.cursor,anchor) if view.gesture[0] == 'WIRE_INPUT' else (anchor,view.cursor)
            bend = max(20*view.zoom,abs(end[0]-start[0])*.48)
            draw_wire(shader,wire_points(start,end,bend),(.27,.32,.36,1))
    z = view.zoom
    error_tip = None
    for node, (x,bottom,right_edge,top), items, groups in rows:
        if right_edge < left or x > right or top < 0 or bottom > height:
            continue
        factor = min(scale, z)
        if groups is None:
            rounded(x,bottom,right_edge,top,2*scale,(.47,.49,.48,1))
            for socket, px, py, _ in items:
                if py > 0:
                    radius = 3.5*scale
                    rounded(px-radius,py-radius,px+radius,py+radius,radius,
                            PORT_COLORS.get(socket.type,(.76,.78,.76,1)))
            continue
        compound_card = is_compound(node)
        problem = errors.get(node.name)
        if problem:
            fill_color = (.77,.29,.28,1)
        elif node.name in blocked:
            fill_color = (.83,.73,.36,1)
            problem = 'Evaluation blocked by a connection error in this branch'
        else:
            fill_color = palette(node)
        draw_card(rounded, x/factor, (height-top)/factor, (right_edge-x)/factor, (top-bottom)/factor,
                  factor, height/factor, fill_color, node.select, shadow=not compound_card)
        if compound_card:
            draw_compound_border(rounded,(x,bottom,right_edge,top),factor,fill_color,node.select)
        if problem and node_pointer and x <= node_pointer[0] <= right_edge and bottom <= node_pointer[1] <= top:
            error_tip = (node_pointer,problem)
        mode = detail_mode(view, tree, node)
        if z >= .26:
            a,b,c,d = detail_button((x,bottom,right_edge,top),z)
            text(x+8*z,top-18*z,node.label or node.name,a-x-11*z,(.025,.027,.027,1),size=14*z,bold=True)
            rounded(a,b,c,d,2*factor,(.19,.23,.24,1))
            step = (d-b)/3
            for bar in range(3):
                y = b+bar*step
                fill = (.43,.48,.48,1) if bar < 2-mode else (.80,.84,.80,1)
                rounded(a+factor,y+factor,c-factor,y+step-.5*factor,.4*factor,fill)
        if z >= .34:
            for title, folded, py in groups:
                triangle = '\u25b6' if folded else '\u25bc'
                text(x+5*z,py-5*z,triangle,15*z,size=max(8.,14*z),bold=True)
                text(x+20*z,py-4*z,title,right_edge-x-26*z,size=max(8.,11*z),bold=True)
        for socket, px, py, hidden in items:
            if hidden:
                continue
            radius = max(1.5, 3.4*z)
            port_color = PORT_COLORS.get(socket.type,(.72,.73,.73,1))
            if expandable_input(socket):
                draw_port_ring(shader, px, py, radius, port_color, scale)
            else:
                rounded(px-radius,py-radius,px+radius,py+radius,radius,(.16,.19,.21,1))
                radius *= .72
                if build_array(node):
                    port_color = (.13,.15,.12,1)
                rounded(px-radius,py-radius,px+radius,py+radius,radius,port_color)
            if z >= .34 and mode != MINIMAL:
                caption = port_label(socket)
                text(x+9*z,py-4*z,caption,right_edge-x-18*z,(.025,.027,.027,1),
                     size=11*z,align_right=socket.is_output)

    if compound:
        _,(cx,cy,radius),_ = compound
        rounded(cx-radius,cy-radius,cx+radius,cy+radius,radius,(.08,.08,.08,1))
        rounded(cx-radius+1,cy-radius+1,cx+radius-1,cy+radius-1,radius-1,(.76,.78,.77,1))
        text(cx-radius*.38,cy-radius*.48,'e',2*radius,(.025,.027,.027,1),size=radius*1.4)
    if view.gesture and view.gesture[0] == 'BOX':
        _, ax, ay, _, _ = view.gesture
        bx, by = view.cursor
        x0, x1 = sorted((ax,bx))
        y0, y1 = sorted((ay,by))
        x0, x1 = max(left,x0), min(right,x1)
        if x0 < x1:
            for bounds in ((x0,y0,x1,y0+1),(x0,y1-1,x1,y1),(x0,y0,x0+1,y1),(x1-1,y0,x1,y1)):
                rounded(*bounds,0,(.91,.93,.91,1))

    if error_tip:
        return (error_tip,)
    if hovered:
        link,_,start,end = hovered
        return ((start,port_caption(link.from_socket)),(end,port_caption(link.to_socket)))


def navigator(view, tree, left, right, height, scale, rect=None):
    if right-left < 180*scale or height < 110*scale:
        return None
    if view.tree != tree.as_pointer():
        frame(view, tree, left, right, height)
    layout = [(n.location_absolute.x, n.location_absolute.y, w, h)
              for n, _, w, h in cards(view, tree)]
    if not layout:
        return None
    lo = min(x for x,y,w,h in layout)
    bottom = min(y-h for x,y,w,h in layout)
    hi = max(x+w for x,y,w,h in layout)
    top = max(y for x,y,w,h in layout)
    a,b,c,d = right-112*scale,height-58*scale,right-8*scale,height-8*scale
    unit = min((c-a-8*scale)/(hi-lo), (d-b-8*scale)/(top-bottom))
    ox = (a+c-(lo+hi)*unit)/2
    oy = (b+d-(bottom+top)*unit)/2
    if rect:
        rect(a,b,c,d,(.78,.78,.76,1))
        rect(a+1,b+1,c-1,d-1,(.61,.61,.59,1))
        for x,y,w,h in layout:
            rect(ox+x*unit,oy+(y-h)*unit,ox+(x+w)*unit,oy+y*unit,(.32,.34,.33,1))
        vx,vy = view.origin
        ratio = unit/view.zoom
        x0,x1 = max(a+1,ox+(left-vx)*ratio),min(c-1,ox+(right-vx)*ratio)
        y0,y1 = max(b+1,oy-vy*ratio),min(d-1,oy+(height-vy)*ratio)
        if x1>x0 and y1>y0:
            for edges in ((x0,y0,x1,y0+1),(x0,y1-1,x1,y1),(x0,y0,x0+1,y1),(x1-1,y0,x1,y1)):
                rect(*edges,(.91,.91,.86,1))
    return (a,b,c,d), (ox,oy,unit)


def handle_navigator(view, tree, event, x, y, left, right, height, scale):
    if view.gesture and view.gesture[0] == 'NAVIGATOR':
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            view.gesture = None
            return True
        if event.type == 'ESC':
            view.gesture = None
            return True
        if event.type != 'MOUSEMOVE':
            return True
        ox,oy,unit = view.gesture[1]
    elif not view.gesture and event.type == 'LEFTMOUSE' and event.value == 'PRESS':
        mini = navigator(view,tree,left,right,height,scale)
        if not mini:
            return False
        (a,b,c,d), (ox,oy,unit) = mini
        if not (a <= x <= c and b <= y <= d):
            return False
        view.gesture = ('NAVIGATOR', (ox,oy,unit))
    else:
        return False
    view.origin = ((left+right)/2-(x-ox)*view.zoom/unit, height/2-(y-oy)*view.zoom/unit)
    return True


def commit_canvas_edit(operator, message, **properties):
    # Each gesture commits independently of the long-lived canvas modal.
    result = operator('EXEC_DEFAULT', False, **properties)
    if 'FINISHED' in result:
        push_canvas_undo(message)
    return result


def push_canvas_undo(message):
    if bpy.context.preferences.edit.use_global_undo and bpy.ops.ed.undo_push.poll():
        bpy.ops.ed.undo_push(message=message)


def edit(context, area, region, tree, **payload):
    with context.temp_override(area=area, region=region):
        return bpy.ops.openxsi.ice_native_edit(tree_id=str(tree.as_pointer()), payload=json.dumps(payload))


def connect_to_node(context, area, region, tree, node, anchor, prior=None, *, reverse=False):
    candidates = []
    for candidate in sockets(node)[1 if reverse else 0]:
        source, target = (candidate,anchor) if reverse else (anchor,candidate)
        if (target == prior or target.node == source.node
                or (target.type != source.type and not extension_socket(target))):
            continue
        if any(link.from_socket == source for link in target.links):
            continue
        payload = dict(source=address(source),target=address(target),
                       prior=address(prior) if prior else None)
        if not isinstance(tree,ice_imported_topology.Graph) or tree.updated(payload):
            caption = port_label(candidate)
            if candidate.is_linked and not candidate.is_output:
                caption = '• ' + caption
            candidates.append((caption,payload))
    if len(candidates) == 1:
        edit(context,area,region,tree,**candidates[0][1])
    elif candidates:
        tree_id = str(tree.as_pointer())

        def draw(menu, _context):
            for name,payload in candidates:
                action = menu.layout.operator('openxsi.ice_native_edit',text=name)
                action.tree_id = tree_id
                action.payload = json.dumps(payload)

        with context.temp_override(area=area,region=region):
            context.window_manager.popup_menu(draw,title='Connect To',icon='NODETREE')


def handle(context, area, region, view, tree, event, x, y, left, right, *, is_compound):
    if view.tree != tree.as_pointer():
        frame(view, tree, left, right, region.height)
    view.cursor = (x,y)
    if not view.gesture and not view.navigate and not view.rectangle_zoom and event.value == 'PRESS':
        space = area.spaces.active
        scale = context.preferences.system.ui_scale or 1.
        if (event.type == 'LEFTMOUSE' and isinstance(tree,ice_imported_topology.Graph)
                and tree.record.get('compound') and left <= x <= left+34*scale
                and y >= region.height-30*scale):
            if view.state_source and len(view.state_source[1]) > 1:
                root, path = view.state_source
                view.state_source = (root,path[:-1])
                view.state_edit_key = None
            else:
                view.state_source = view.state_graph = None
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and space.edit_tree == tree and len(space.path) > 1:
            if left+4*scale <= x <= left+30*scale and y >= region.height-29*scale:
                space.path.pop()
                parent = space.edit_tree
                if parent and (saved := view.parent_views.pop(parent.as_pointer(), None)):
                    view.tree = parent.as_pointer()
                    view.zoom, view.origin = saved
                area.tag_redraw()
                return {'RUNNING_MODAL'}
        source_graph = isinstance(tree, ice_imported_topology.Graph)
        if event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'} and (source_graph or space.edit_tree == tree):
            compound = hovered_compound(list(geometry(view,tree)),(x,y),view.zoom,is_compound)
            if compound and compound[2]:
                node = compound[0]
                if source_graph:
                    nested = ice_imported_topology.source_compound_graph(tree,node)
                    if nested and event.type != 'RIGHTMOUSE':
                        enter_source_compound(view,tree,node,nested)
                    else:
                        source_compound_menu(context, area, region, tree, node, editable=nested is not None)
                elif event.type == 'RIGHTMOUSE':
                    compound_menu(context, area, region, tree, node)
                else:
                    view.parent_views[tree.as_pointer()] = (view.zoom,view.origin)
                    space.path.append(node.node_tree,node=node)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
        if event.type == 'I' and space.edit_tree == tree:
            node = tree.nodes.active
            if node and node.select and is_compound(node) and node.type == 'GROUP' and node.node_tree:
                view.parent_views[tree.as_pointer()] = (view.zoom,view.origin)
                space.path.append(node.node_tree,node=node)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
    if event.type == 'ESC' and view.gesture:
        view.gesture = None
    elif view.rectangle_zoom and event.type in {'LEFTMOUSE','RIGHTMOUSE'}:
        if event.value == 'PRESS':
            view.gesture = ('RECT_ZOOM', event.type, x, y)
        elif event.value == 'RELEASE' and view.gesture and view.gesture[:2] == ('RECT_ZOOM', event.type):
            _, _, ax, ay = view.gesture
            view.gesture = None
            if abs(x-ax)>4 and abs(y-ay)>4:
                factor = min((right-left)/abs(x-ax), region.height/abs(y-ay))
                old = view.zoom
                view.zoom = min(3.5,max(.025,old*(factor if event.type=='LEFTMOUSE' else 1/factor)))
                ratio = view.zoom/old
                ox,oy = view.origin
                view.origin = ((left+right)/2+(ox-(ax+x)/2)*ratio,
                               region.height/2+(oy-(ay+y)/2)*ratio)
    elif view.navigate and event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'}:
        if event.value == 'RELEASE':
            view.gesture = None
        elif event.value == 'PRESS':
            if event.type == 'LEFTMOUSE':
                view.gesture = ('PAN',x,y,view.origin)
            else:
                start_navigation_zoom(area,view,x,y,event.type)
    elif event.type == 'MOUSEMOVE' and view.gesture:
        if view.gesture[0] == 'PAN':
            _, start_x, start_y, origin = view.gesture
            view.origin = origin[0]+x-start_x, origin[1]+y-start_y
    elif event.type == 'MIDDLEMOUSE':
        view.gesture = ('PAN', x,y,view.origin) if event.value == 'PRESS' else None
    elif event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:
        zoom_at(view,x,y,1.16 if event.type == 'WHEELUPMOUSE' else 1/1.16)
    elif event.type in {'HOME','F','A'} and event.value == 'PRESS' and not (event.ctrl or event.alt or event.shift or event.oskey):
        frame(view,tree,left,right,region.height,event.type=='F')
    elif event.type == 'LEFTMOUSE':
        rows = list(geometry(view,tree))
        if event.value == 'DOUBLE_CLICK' and not view.gesture and area.spaces.active.edit_tree == tree:
            comment = comment_header_hit(view,tree,x,y)
            if comment:
                with context.temp_override(area=area,region=region):
                    bpy.ops.openxsi.ice_comment('INVOKE_DEFAULT', node_name=comment.name)
                return {'RUNNING_MODAL'}
        if event.value == 'PRESS' and view.zoom >= .26 and not view.gesture:
            for node, box, _, groups in reversed(rows):
                if groups is None:
                    continue
                # The triangle occupies the slot before the bold group label.
                if view.zoom >= .34 and box[0]+5*view.zoom <= x < box[0]+20*view.zoom:
                    for title, folded, py in groups:
                        if abs(y-py) <= 7*view.zoom:
                            key = (tree.session_uid, node.name, title)
                            if folded:
                                view.folded_groups.discard(key)
                            else:
                                view.folded_groups.add(key)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                a,b,c,d = detail_button(box,view.zoom)
                if a <= x <= c and b <= y <= d:
                    key = (tree.session_uid,node.name)
                    mode = (detail_mode(view,tree,node)+1)%3
                    view.details[key] = mode
                    if mode == FULL:
                        view.folded_groups.difference_update(
                            (tree.session_uid,node.name,title)
                            for title,_ in ice_imported_topology.PORT_GROUPS.get(node.type,()))
                    area.tag_redraw()
                    return {'RUNNING_MODAL'}
        radius = max(5,5*view.zoom)
        port = next((s for _,_,items,_ in reversed(rows) for s,px,py,hidden in items
                     if not hidden and (px-x)**2+(py-y)**2 <= radius**2), None)
        if event.value == 'RELEASE' and view.gesture:
            gesture, view.gesture = view.gesture, None
            if gesture[0] == 'MOVE' and (abs(x-gesture[1])+abs(y-gesture[2])) > 2:
                edit(context,area,region,tree,nodes=gesture[3],delta=((x-gesture[1])/view.zoom,(y-gesture[2])/view.zoom))
            elif gesture[0] == 'BOX':
                _, ax, ay, shift, ctrl = gesture
                x0, x1 = sorted((ax,x))
                y0, y1 = sorted((ay,y))
                for node,(a,b,c,d),_,_ in rows:
                    if node.type in {'GROUP_INPUT','GROUP_OUTPUT'}:
                        continue
                    hit = a <= x1 and c >= x0 and b <= y1 and d >= y0
                    if hit:
                        node.select = not ctrl
                        if not ctrl and not isinstance(tree, ice_imported_topology.Graph):
                            tree.nodes.active = node
                    elif not (ctrl or shift):
                        node.select = False
            elif gesture[0] == 'WIRE_INPUT' and left <= x < right and 0 <= y < region.height:
                target = gesture[1]
                if port and port.is_output:
                    edit(context,area,region,tree,source=address(port),target=address(target))
                elif port is None:
                    source_node = next((n for n,(a,b,c,d),_,_ in reversed(rows)
                                        if a <= x <= c and b <= y <= d),None)
                    if source_node:
                        connect_to_node(context,area,region,tree,source_node,target,reverse=True)
            elif gesture[0] == 'WIRE' and left <= x < right and 0 <= y < region.height:
                source, prior = gesture[1:3]
                if port and port.is_output and prior:
                    edit(context,area,region,tree,source=address(port),target=address(prior))
                elif port and not port.is_output:
                    if prior != port:
                        edit(context,area,region,tree,source=address(source),target=address(port),
                             prior=address(prior) if prior else None)
                elif port is None:
                    target_node = next((n for n,(a,b,c,d),_,_ in reversed(rows)
                                        if a <= x <= c and b <= y <= d),None)
                    if target_node:
                        connect_to_node(context,area,region,tree,target_node,source,prior)
                    elif prior and abs(x-gesture[3])+abs(y-gesture[4]) > 5:
                        edit(context,area,region,tree,source=address(source),target=address(prior),disconnect=True)
        elif event.value == 'PRESS':
            if port and tree.is_editable and (port.is_output or len(port.links) == 1):
                view.gesture = ('WIRE', port if port.is_output else port.links[0].from_socket,
                                None if port.is_output else port,x,y)
            elif port and tree.is_editable and not port.is_output:
                view.gesture = ('WIRE_INPUT',port)
            elif not port:
                node = next((n for n,(a,b,c,d),_,_ in reversed(rows) if a <= x <= c and b <= y <= d),None)
                if tree.is_editable:
                    if node is None:
                        comment = comment_header_hit(view,tree,x,y)
                        if comment:
                            for candidate in tree.nodes:
                                candidate.select = candidate == comment
                            tree.nodes.active = comment
                            view.gesture = ('MOVE',x,y,[comment.name])
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        points = {s.as_pointer():(px,py) for _,_,items,_ in rows for s,px,py,_ in items}
                        nearest = None
                        threshold = 25
                        for link in tree.links:
                            start = points.get(link.from_socket.as_pointer())
                            end = points.get(link.to_socket.as_pointer())
                            if start and end:
                                curve = wire_points(start,end,max(20*view.zoom,abs(end[0]-start[0])*.48))
                                distance = wire_distance(curve,(x,y))
                                if distance < threshold:
                                    nearest,threshold = link,distance
                        if nearest:
                            view.gesture = ('WIRE',nearest.from_socket,nearest.to_socket,x,y)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        view.gesture = ('BOX',x,y,event.shift,event.ctrl)
                        area.tag_redraw()
                        return {'RUNNING_MODAL'}
                    if not event.shift and not (node and node.select):
                        for candidate in tree.nodes:
                            candidate.select = False
                    if node:
                        node.select = not node.select if event.shift else True
                        if not isinstance(tree, ice_imported_topology.Graph):
                            tree.nodes.active = node
                        if node.select:
                            view.gesture = ('MOVE',x,y,[n.name for n,_,_,_ in rows if n.select])
    elif event.type == 'RIGHTMOUSE':
        if event.value == 'PRESS' and area.spaces.active.edit_tree == tree:
            selected = [n for n in tree.nodes if n.select and n.type not in {'GROUP_INPUT','GROUP_OUTPUT'}]
            if len(selected) > 1:
                compound_menu(context, area, region, tree)
                return {'RUNNING_MODAL'}
            comment = comment_header_hit(view,tree,x,y)
            over_node = any(a <= x <= c and b <= y <= d for _,(a,b,c,d),_,_ in geometry(view,tree))
            if tree.is_editable and (comment or (view.interface_bounds and not over_node)):
                def menu(popup, _context):
                    action = popup.layout.operator('openxsi.ice_comment',
                                                   text='Edit Comment…' if comment else 'Create Comment…')
                    action.node_name = comment.name if comment else ''
                    action.position = ((x-view.origin[0])/view.zoom,(y-view.origin[1])/view.zoom)
                with context.temp_override(area=area,region=region):
                    context.window_manager.popup_menu(menu,title='Comment')
                return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}
    else:
        return {'PASS_THROUGH'}
    area.tag_redraw()
    return {'RUNNING_MODAL'}


def address(socket):
    return [socket.node.name, socket.identifier]


def enter_source_compound(view, tree, node, nested):
    root, path = view.state_source or (tree.as_pointer(), ())
    view.state_source = (root, (*path, node.name))
    view.state_graph = nested
    view.state_edit_key = ice_imported_topology.scene_edit_key(tree.scene)


class OPENXSI_OT_ice_edit_source_compound(bpy.types.Operator):
    bl_idname = 'openxsi.ice_edit_source_compound'
    bl_label = 'Edit Compound'

    parent_id: bpy.props.StringProperty(options={'SKIP_SAVE'})
    node_name: bpy.props.StringProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        import ice_tree

        area = context.area
        pane = ice_tree.PANES.get(area.as_pointer()) if area else None
        if pane is None:
            return {'CANCELLED'}
        tree = ice_tree.canvas_tree(context, pane, None)
        if not isinstance(tree, ice_imported_topology.Graph) or str(tree.as_pointer()) != self.parent_id:
            return {'CANCELLED'}
        node = next((node for node in tree.nodes if node.name == self.node_name), None)
        nested = ice_imported_topology.source_compound_graph(tree, node) if node else None
        if nested is None:
            return {'CANCELLED'}
        enter_source_compound(pane.imported, tree, node, nested)
        area.tag_redraw()
        return {'FINISHED'}


def source_compound_menu(context, area, region, tree, node, *, editable):
    parent_id = str(tree.as_pointer())

    def draw(menu, _context):
        layout = menu.layout
        row = layout.row()
        row.enabled = editable
        action = row.operator('openxsi.ice_edit_source_compound', text='Edit Compound')
        action.node_name = node.name
        action.parent_id = parent_id
        if not editable:
            layout.label(text='Compound internals are unavailable for this node')
            if bpy.ops.openxsi.ice_show_runtime_graph.poll():
                layout.operator('openxsi.ice_show_runtime_graph', text='Open Editable Runtime Graph')

    with context.temp_override(area=area,region=region):
        context.window_manager.popup_menu(draw,title=node.label)


def compound_menu(context, area, region, tree, node=None):
    if node is not None:
        for candidate in tree.nodes:
            candidate.select = candidate == node
        tree.nodes.active = node

    def draw(menu, _context):
        layout = menu.layout
        if node is not None:
            layout.operator('node.group_edit', text='Edit Compound').exit = False
        layout.operator('node.group_make', text='Create Compound')
        if node is not None:
            layout.separator()
            layout.operator('openxsi.ice_compound_properties', text='Compound Properties…')
            layout.operator('openxsi.ice_export_compound', text='Export Compound…').group_name = node.node_tree.name
            layout.separator()
            comment = layout.operator('openxsi.ice_comment', text='Create Comment…')
            comment.position = node.location_absolute
        layout.separator()
        layout.operator('node.clipboard_copy', text='Copy Nodes')

    with context.temp_override(area=area,region=region):
        context.window_manager.popup_menu(draw,title=(node.label or node.name) if node else 'Multiple Nodes Selected')


class OPENXSI_OT_ice_comment(bpy.types.Operator):
    bl_idname = 'openxsi.ice_comment'
    bl_label = 'ICE Comment'
    bl_options = {'REGISTER','UNDO'}

    node_name: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    position: bpy.props.FloatVectorProperty(size=2,options={'HIDDEN','SKIP_SAVE'})
    message: bpy.props.StringProperty(name='Comment')
    tint: bpy.props.FloatVectorProperty(name='Color',size=3,subtype='COLOR',
                                       min=0.,max=1.,default=(.77,.65,.29))
    width: bpy.props.FloatProperty(name='Width',default=300,min=120)
    height: bpy.props.FloatProperty(name='Height',default=110,min=36)

    @classmethod
    def poll(cls, context):
        tree = getattr(context.space_data,'edit_tree',None)
        return bool(tree and tree.is_editable)

    def invoke(self, context, event):
        node = context.space_data.edit_tree.nodes.get(self.node_name)
        if node and node.type == 'FRAME':
            self.message = node.label
            self.tint = node.color
            self.width,self.height = comment_size(node)
        return __import__('generic_ppg').open_operator_ppg(context, self, width=420)

    def execute(self, context):
        tree = context.space_data.edit_tree
        node = tree.nodes.get(self.node_name) if self.node_name else None
        if self.node_name and (not node or node.type != 'FRAME'):
            return {'CANCELLED'}
        if node is None:
            node = tree.nodes.new('NodeFrame')
            node.location = self.position
        node.label = self.message.strip() or 'Comment'
        node.use_custom_color = True
        node.color = self.tint
        node.shrink = False
        node.width = self.width
        node['openxsi_comment_height'] = self.height
        return {'FINISHED'}


class OPENXSI_OT_ice_compound_properties(bpy.types.Operator):
    bl_idname = 'openxsi.ice_compound_properties'
    bl_label = 'Compound Properties'
    bl_options = {'UNDO'}

    title: bpy.props.StringProperty(name='Name')
    category: bpy.props.StringProperty(name='Category')
    tasks: bpy.props.StringProperty(name='Tasks')

    @staticmethod
    def target(context):
        tree = getattr(context.space_data, 'edit_tree', None)
        node = tree.nodes.active if tree and tree.is_editable else None
        return node if node and node.type == 'GROUP' and node.node_tree and node.node_tree.is_editable else None

    def invoke(self, context, event):
        node = self.target(context)
        if node is None:
            return {'CANCELLED'}
        self.title = node.label or node.node_tree.name
        self.category = node.node_tree.get('openxsi_ice_category','')
        self.tasks = node.node_tree.get('openxsi_ice_tasks','')
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def execute(self, context):
        node = self.target(context)
        if node is None or not self.title.strip():
            return {'CANCELLED'}
        node.label = self.title.strip()
        node.node_tree['openxsi_ice_category'] = self.category
        node.node_tree['openxsi_ice_tasks'] = self.tasks
        return {'FINISHED'}


class OPENXSI_OT_ice_native_edit(bpy.types.Operator):
    bl_idname = 'openxsi.ice_native_edit'
    bl_label = 'Edit ICE Graph'
    bl_options = {'INTERNAL'}

    tree_id: bpy.props.StringProperty()
    payload: bpy.props.StringProperty()

    def execute(self, context):
        data = json.loads(self.payload)
        result = OPENXSI_OT_ice_native_edit.apply_edit(self, context, data)
        if 'FINISHED' in result:
            if 'delta' in data:
                message = 'Move ICE Nodes'
            else:
                message = 'Disconnect ICE Nodes' if data.get('disconnect') else 'Connect ICE Nodes'
            push_canvas_undo(message)
        return result

    def apply_edit(self, context, data):
        if self.tree_id.startswith('('):
            try:
                if ice_imported_topology.edit(context, self.tree_id, data):
                    return {'FINISHED'}
            except (ValueError, RuntimeError) as error:
                self.report({'WARNING'}, str(error))
                return {'CANCELLED'}
            self.report({'WARNING'}, 'Choose a compatible input without creating a cycle')
            return {'CANCELLED'}
        tree = getattr(context.space_data,'edit_tree',None)
        if not tree or not tree.is_editable or str(tree.as_pointer()) != self.tree_id:
            return {'CANCELLED'}
        if 'delta' in data:
            dx, dy = data['delta']
            for name in data['nodes']:
                node = tree.nodes.get(name)
                if node:
                    node.location.x += dx
                    node.location.y += dy
            return {'FINISHED'}

        def socket(key, output=False):
            name, identifier = data[key]
            node = tree.nodes.get(name)
            return next((s for s in (node.outputs if output else node.inputs)
                         if s.identifier==identifier),None) if node else None

        source, target = socket('source',True), socket('target')
        prior = socket('prior') if data.get('prior') else None
        if target is not None and ice_execute.is_execute(target.node) and not ice_execute.is_base_socket(target):
            disconnect = data.get('disconnect')
            if source is None or (disconnect and not any(link.from_socket == source for link in target.links)):
                return {'CANCELLED'}
            if prior is not None and prior.node != target.node:
                self.report({'WARNING'}, 'Disconnect the wire before moving it to another node')
                return {'CANCELLED'}
            try:
                ice_execute.route(tree, target.node, target, None if disconnect else source, prior)
            except ValueError as error:
                self.report({'WARNING'}, str(error))
                return {'CANCELLED'}
            return {'FINISHED'}
        if prior is not None and ice_execute.is_execute(prior.node):
            self.report({'WARNING'}, 'Disconnect the Execute wire before connecting it to another node')
            return {'CANCELLED'}
        if data.get('disconnect'):
            link = next((link for link in target.links if link.from_socket == source),None) if target else None
            if link is None:
                return {'CANCELLED'}
            tree.links.remove(link)
            return {'FINISHED'}
        extend = target is not None and extension_socket(target)
        if (source is None or target is None or source.node == target.node
                or (not extend and source.type != target.type)):
            self.report({'WARNING'}, 'Choose a compatible input on another node')
            return {'CANCELLED'}
        if any(link.from_socket == source for link in target.links):
            return {'CANCELLED'}
        original = next((l for l in prior.links if l.from_socket == source),None) if prior else None
        # Reject cycles before replacing an existing input link.
        pending, visited = [target.node], set()
        while pending:
            node = pending.pop()
            if node == source.node:
                self.report({'WARNING'}, 'This connection would create a cycle')
                return {'CANCELLED'}
            if node.name in visited:
                continue
            visited.add(node.name)
            pending.extend(l.to_node for output in node.outputs for l in output.links if l != original)
        try:
            tree.links.new(source,target,handle_dynamic_sockets=extend)
        except RuntimeError as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        if original:
            tree.links.remove(original)
        return {'FINISHED'}
