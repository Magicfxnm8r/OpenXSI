"""Read the supported Basic Emission workflow from the particle object."""
import json

NODES = (
    ('emitter', 'Emit from Position', ('Enable', 'Emit Position', 'Rate Type', 'Rate', 'Seed',
                                      'Direction', 'Speed', 'Mass', 'Size', 'Color', 'Shape', 'State ID'),
     (.65, .60, .41, 1)),
    ('root', 'Simulation Root', ('Emitter', 'Simulate', 'Use State Machine', 'Primary State',
                                 'State ID', 'State Color', 'Trigger 1'), (.36, .59, .48, 1)),
    ('simulate', 'Simulate Particles', ('Particle Lifetime', 'Maximum Points'), (.39, .56, .70, 1)),
    ('tree', 'ICE Tree', ('Execute',), (.42, .57, .53, 1)),
)

STAGES = ('Secondary Shape Modeling', 'Post-Simulation', 'Simulation',
          'Animation', 'Shape Modeling', 'Modeling')


# Visible internals of Softimage's Simple State compound in the supplied reference.
# OpenXSI evaluates the supported state settings in its particle engine.
SIMPLE_STATE_REFERENCE = (
    'Boolean', 'Set Particle Color', 'State Transition Group', 'Execute', 'If', 'If',
    'Get Particle State ID', 'Get Data', 'Combine Logic', 'Execute', 'Pass Through',
    'Get Data', 'Execute', 'Set One Data', 'If', 'Execute', 'Execute', 'Compare',
    'Compare', 'Pass Through', 'ICE Comment', 'ICE Comment', 'ICE Comment', 'ICE Comment',
)


def applies(obj):
    if not obj or not obj.get('openxsi_particles'):
        return False
    try:
        return 'position_emission' in json.loads(obj['openxsi_particle_config'])
    except (KeyError, TypeError, ValueError):
        return False


def inspect(context, obj, node):
    import basic_emission
    if node == 'emitter':
        return basic_emission.open_emitter(context, obj)
    if node in {'root', 'simple_state'}:
        return basic_emission.open_root(context, obj)
    if node == 'simulate':
        return basic_emission.open_simulation_settings(context, obj, basic_emission.SIMULATION_NODE)
    return {'CANCELLED'}


LINKS = (('emitter', 'root', 0, 0), ('simulate', 'root', 0, 1), ('root', 'tree', 0, 0))
DEFAULT_POSITIONS = {'emitter': (0, 0), 'root': (205, 19), 'simulate': (25, 119), 'tree': (449, 21)}
MINIMAL, CONNECTED, FULL = range(3)
INPUTS = {
    'emitter': ('Enable', 'Emit Position', 'Rate Type', 'Rate', 'Seed', 'Direction',
                'Randomize Direction Start Angle', 'Randomize Direction End Angle', 'Speed',
                'Mass', 'Size', 'Color', 'Shape', 'Orientation', 'State ID'),
    'root': ('Emitter', 'Simulate', 'Use State Machine', 'State ID',
             'Set Particle Color to State Color', 'State Color', 'Trigger 1', 'Change State on Trigger 1'),
    'simulate': ('Particle Lifetime', 'Maximum Points'),
    'tree': ('Port1',),
}
OUTPUTS = {
    'emitter': ('Emit',), 'root': ('Execute',), 'simulate': ('Simulate', 'Out Name'), 'tree': (),
}
CONNECTED_PORTS = {(source,out,True) for source,_,out,_ in LINKS} | {
    (target,inp,False) for _,target,_,inp in LINKS
}


def detail_modes(obj):
    stored = obj.get('openxsi_ice_node_details', {})
    return {key: stored.get(key, CONNECTED) for key in DEFAULT_POSITIONS}


EMITTER_GROUPS = {
    'Emission Parameters': range(0, 5),
    'Direction and Speed': range(5, 9),
    'Initial Values': range(9, 15),
}


def collapsed_groups(obj):
    return set(obj.get('openxsi_ice_emitter_collapsed_groups', ())) & EMITTER_GROUPS.keys()


def port_rows(key, mode, collapsed=()):
    outputs = [(index, True, name) for index,name in enumerate(OUTPUTS[key])]
    inputs = [(index, False, name) for index,name in enumerate(INPUTS[key])]
    if mode != FULL:
        outputs = [row for row in outputs if (key,*row[:2]) in CONNECTED_PORTS]
        inputs = [row for row in inputs if (key,*row[:2]) in CONNECTED_PORTS]
    if key == 'emitter' and mode == CONNECTED:
        for title, indices in EMITTER_GROUPS.items():
            outputs.append((title, False, title))
            if title not in collapsed:
                outputs.extend(row for row in inputs if row[0] in indices)
        return outputs
    return outputs + inputs


def group_at(rows, box, unit, x, y):
    bx,by,_,_ = box
    if unit >= .15 and bx+8*unit <= x <= bx+15*unit:
        for row,(index,_,_) in enumerate(rows):
            if isinstance(index,str) and abs(y-(by-(27+14*row)*unit)) <= 4*unit:
                return index
    return None


def detail_button(box, unit):
    x,y,w,_ = box
    return x+w-21*unit, y-18*unit, x+w-7*unit, y-5*unit


WIDTHS = {'emitter': 174, 'root': 202, 'simulate': 149, 'tree': 86}
EXTENT = 535


def positions(obj):
    stored = obj.get('openxsi_ice_node_positions', {})
    return {key: tuple(stored.get(key, xy)) for key, xy in DEFAULT_POSITIONS.items()}


def graph_scale(left, right, height, scale):
    return max(.01, min(scale, (right-left-20*scale)/EXTENT, (height-26*scale)/205))


def cards(left, right, height, scale, zoom=1., pan=(0., 0.), layout=None, modes=None, collapsed=(), view=None):
    unit = graph_scale(left, right, height, scale)*zoom
    start = (left+right-EXTENT*unit)/2 + pan[0]
    top = height*.78 + pan[1]
    layout = DEFAULT_POSITIONS if layout is None else layout
    extras = {} if view is None else view.extra
    definitions = {key: (title,color) for key,title,_,color in NODES}
    for key,(x,y) in layout.items():
        if key in extras:
            title,ports,color,width = extras[key]
            yield key,title,ports,color,(start+x*unit,top-y*unit,width*unit,(25+14*len(ports))*unit)
            continue
        title,color = definitions[key]
        mode = CONNECTED if modes is None else modes[key]
        ports = port_rows(key, mode, collapsed)
        height_units = 24 if mode == MINIMAL else 25+14*len(ports)
        yield key, title, ports, color, (start+x*unit, top-y*unit, WIDTHS[key]*unit, height_units*unit)


def upstream(key):
    result = {key}
    for _ in LINKS:
        result.update(source for source, target, _, _ in LINKS if target in result)
    return result


def socket_positions(nodes,modes,unit):
    result = {}
    for key,_,rows,_,(x,y,w,_) in nodes:
        for row,(index,output,_) in enumerate(rows):
            if isinstance(index,str):
                continue
            offset = (8+5*row) if modes.get(key,CONNECTED)==MINIMAL else (27+14*row)
            result[key,index,output] = x+w if output else x,y-offset*unit
    return result


def draw(left, right, height, scale, rect, rounded, label, zoom, pan, layout, selected, modes, collapsed=(), view=None, hover=None, wire_preview=None, pointer=None):
    from math import hypot
    import gpu
    from gpu_extras.batch import batch_for_shader

    from compound_graph import BOUNDARIES, BUILT_INS, entry_button
    from ice_native_canvas import draw_compound_border, draw_wire, wire_distance, wire_points
    nodes = list(cards(left, right, height, scale, zoom, pan, layout, modes, collapsed, view))
    links = LINKS if view is None else view.links
    extra = {} if view is None else view.extra
    unit = graph_scale(left, right, height, scale)*zoom
    if unit < .15:
        return
    bounds = {key: box for key, _, _, _, box in nodes}
    ink = (.18, .20, .20, 1)

    ports = socket_positions(nodes,modes,unit)
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    if wire_preview:
        shader.bind()
        shader.uniform_float('color',(.96,.79,.38,1))
        batch_for_shader(shader,'LINES',{'pos':wire_preview}).draw(shader)
    hovered = None
    best = (5*scale)**2
    if pointer and any(x <= pointer[0] <= x+w and y-h <= pointer[1] <= y
                       for _,_,_,_,(x,y,w,h) in nodes):
        pointer = None
    for source, target, output_row, input_row in links:
        if (source,output_row,True) not in ports or (target,input_row,False) not in ports:
            continue
        x1,y1 = ports[source, output_row, True]
        x2,y2 = ports[target, input_row, False]
        reach = max(20*unit, hypot(x2-x1,y2-y1)*.35)
        curve = wire_points((x1,y1),(x2,y2),reach)
        draw_wire(shader,curve,ink,2.5*scale)
        if pointer:
            distance = wire_distance(curve,pointer)
            if distance < best:
                best,hovered = distance,(source,target,output_row,input_row,curve)

    if hovered:
        draw_wire(shader,hovered[4],(.98,.98,.96,1),3*scale)

    for key,title,rows,color,box in nodes:
        x,y,w,h = box
        bright = (.97,.97,.95,1)
        compound = key in BUILT_INS or (view and not view.trace and key in extra and key not in BOUNDARIES)
        if not compound:
            rounded(x+2,y-h-3,x+w+3,y-2,6*unit,(.37,.37,.36,1))
        rounded(x,y-h,x+w,y,6*unit,bright if key in selected else ink)
        rounded(x+2,y-h+2,x+w-2,y-2,5*unit,color)
        if compound:
            draw_compound_border(rounded,(x,y-h,x+w,y),unit,color,key in selected)
        label(x+9*unit,y-16*unit,title,w-34*unit,bright if key in selected else ink,size=14*unit,bold=True)
        mode = modes.get(key,CONNECTED)
        if key not in extra:
            x1,y1,x2,y2 = detail_button(box,unit)
            rounded(x1,y1,x2,y2,2*unit,ink)
            bar = (y2-y1-2*unit)/3
            for index in range(3):
                bottom = y1+unit+index*bar
                fill = (.35,.35,.34,1) if index < 2-mode else (.74,.75,.71,1)
                rect(x1+unit,bottom,x2-unit,bottom+bar-.55*unit,fill)
        if mode != MINIMAL:
            for row,(index,output,caption) in enumerate(rows):
                if isinstance(index,str):
                    px,py = x+8*unit,y-(27+14*row)*unit
                    for step in range(4) if key not in extra else ():
                        if index in collapsed:
                            rect(px+step*unit,py-(3-step)*unit,px+(step+1)*unit,py+(4-step)*unit,ink)
                        else:
                            rect(px+step*unit,py+(2-step)*unit,px+(7-step)*unit,py+(3-step)*unit,ink)
                    label(px+10*unit,py-3*unit,caption,w-23*unit,ink,size=11*unit)
                    continue
                px,py = ports[key,index,output]
                left_edge = px-(min(w/unit-16, len(caption)*5.7)+8)*unit if output else px+9*unit
                label(left_edge,py-3*unit,caption,w-18*unit,ink,size=11*unit)

    for (key,index,output),(x,y) in ports.items():
        radius = max(1.4,3.1*unit)
        rounded(x-radius,y-radius,x+radius,y+radius,radius,ink)
        radius *= .58
        attached = {(source,out,True) for source,_,out,_ in links} | {(target,inp,False) for _,target,_,inp in links}
        color = (.66,.75,.65,1) if (key,index,output) in attached else (.53,.55,.52,1)
        rounded(x-radius,y-radius,x+radius,y+radius,radius,color)

    if hovered:
        source,target,out_port,in_port,curve = hovered
        def caption(key,index,is_output):
            if key in extra:
                title,rows,_,_ = extra[key]
                name = next((name for row,output,name in rows if row==index and output==is_output),str(index))
            else:
                title = next(title for node,title,_,_ in NODES if node == key)
                ports = (OUTPUTS if is_output else INPUTS)[key]
                name = ports[index]
            return f'{title} : {name}'
        return ((curve[0],caption(source,out_port,True)), (curve[-1],caption(target,in_port,False)))



    for key,_,_,_,box in nodes:
        if key==hover:
            x,y,radius = entry_button(box,unit)
            rounded(x-radius,y-radius,x+radius,y+radius,radius,(.15,.18,.19,1))
            rounded(x-radius+1,y-radius+1,x+radius-1,y+radius-1,radius-1,(.82,.85,.83,1))
            label(x-3.4*unit,y-3.5*unit,'e',15*unit,ink,size=10*unit)

