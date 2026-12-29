"""Compact presentation of editable material graphs."""
from collections import defaultdict, deque

import bpy
from mathutils import Vector


def stages(material):
    if not material or not material.node_tree:
        return None
    tree = material.node_tree
    output = next((node for node in tree.nodes if node.type == 'OUTPUT_MATERIAL'
                   and node.is_active_output and node.label == 'Material2'), None)
    shader = tree.nodes.get('Principled BSDF')
    adapter = tree.nodes.get('Group')
    invert = tree.nodes.get('Invert Color')
    image = tree.nodes.get('Image Texture')
    if (len(tree.nodes) == 5 and output and shader and adapter and
            adapter.label == 'Lambert Transparency' and invert and image and
            invert.type == 'INVERT' and image.type == 'TEX_IMAGE' and
            any(link.from_node == adapter and link.to_socket == shader.inputs.get('Alpha')
                for link in tree.links)):
        return image, invert, shader, output
    return None


BLOCKS = (
    ('clip', 0, 106, 164, (.86,.55,.30,1)),
    ('image', 192, 93, 115, (.66,.80,.74,1)),
    ('invert', 338, 93, 99, (.66,.80,.74,1)),
    ('lambert', 472, 49, 164, (.53,.68,.46,1)),
    ('output', 670, 49, 119, (.86,.55,.30,1)),
)


def node_for_role(material, role):
    if not material or not material.node_tree:
        return None
    if role.startswith(('node:', 'clip:')):
        return material.node_tree.nodes.get(role[5:])
    nodes = stages(material)
    if nodes:
        return dict(zip(('image', 'invert', 'lambert', 'output'), nodes)).get(
            'image' if role == 'clip' else role)
    return None


def card_selected(session, material, role):
    if role == 'clip' or role.startswith('clip:'):
        return getattr(session,'graph_clip',None)==(material.as_pointer(),role)
    node = node_for_role(material, role)
    return bool(node and node.select)


def image_container_names(tree):
    images=(node for node in tree.nodes if node.type=='TEX_IMAGE')
    return {node.name:f'Image{index or ""}' for index,node in enumerate(images)}
SECTIONS = (
    ('Illumination', ('Diffuse Color',)),
    ('Transparency', ('Transparency', 'Thin Wall', 'Invert Strength')),
    ('Reflection', ('Roughness', 'IOR')),
)


def graph_view(session):
    zoom = getattr(session,'graph_zoom',1)
    x,y = getattr(session,'graph_pan',(0,0))
    return zoom,x,y


def draw_graph(session, material, w, h, scale, box, rounded, text, hits, draw_clip, *, left=0,
               fit=False, output_name=None):
    # Fine Softimage 2015 Render Tree 18px warm-gray grid
    grid_top = 28
    grid_bot = max(grid_top, h - 24)
    for x in range(int(left), int(w), 18):
        box(x, grid_top, 1, grid_bot - grid_top, (.615,.61,.60,1))
    for y in range(grid_top, int(grid_bot), 18):
        box(left, y, w-left, 1, (.615,.61,.60,1))
    zoom,dx,dy=graph_view(session)
    local_hits=[]
    def move(x,y):
        return x*zoom+dx,y*zoom+dy
    def graph_box(x,y,width,height,color):
        box(*move(x,y),width*zoom,height*zoom,color)
    def graph_rounded(x1,y1,x2,y2,radius,color):
        shift=(h*(1-zoom)-dy)*scale
        rounded(x1*zoom+dx*scale,y1*zoom+shift,x2*zoom+dx*scale,y2*zoom+shift,radius*zoom,color)
    def graph_text(x,y,label,width=None):
        text(*move(x,y),label,None if width is None else width*zoom)
    def graph_clip(image,x,y,size,_scale,_h):
        return draw_clip(image,*move(x,y),size*zoom,scale,h)
    if fit:
        draw_material(session,material,w,h,scale,graph_box,graph_rounded,graph_text,local_hits,
                      graph_clip,left,fit=True,output_name=output_name)
    else:
        draw_cards(session,material,w,h,scale,graph_box,graph_rounded,graph_text,local_hits,graph_clip,left)
    for x1,y1,x2,y2,key in local_hits:
        hits.append((*move(x1,y1),*move(x2,y2),key))


NODE_DISPLAY_MODES = ('COMPACT', 'LINKED', 'EXPANDED')
NODE_DISPLAY_KEY = 'openxsi_graph_display'


def cycle_node_display(node, default='LINKED', *, clip=False):
    key = NODE_DISPLAY_KEY + '_clip' if clip else NODE_DISPLAY_KEY
    mode = node.get(key, default)
    index = NODE_DISPLAY_MODES.index(mode) if mode in NODE_DISPLAY_MODES else 1
    node[key] = NODE_DISPLAY_MODES[(index + 1) % len(NODE_DISPLAY_MODES)]


def display_sockets(sockets, connected, mode, drag_socket=None):
    return [socket for socket in sockets if socket == drag_socket or
            (mode == 'LINKED' and socket in connected) or
            (mode == 'EXPANDED' and (socket.enabled or socket in connected))]


def draw_display_button(box, hits, x, y, width, factor, role, mode):
    size = 14 * factor
    left, top = x + width - size - 5 * factor, y + 4 * factor
    box(left, top + factor, size, size - 2 * factor, (.18,.18,.18,1))
    active = NODE_DISPLAY_MODES.index(mode)
    for index in range(3):
        shade = .78 if index == active else .46
        box(left + 2 * factor, top + (2 + index * 4) * factor,
            size - 4 * factor, 2 * factor, (shade,shade,shade,1))
    hits.append((left,top,left+size,top+size,('graph_display',role)))

def draw_cards(session, material, w, h, scale, box, rounded, text, hits, draw_clip,left):
    has_overrides = material and material.node_tree and any(
        (NODE_DISPLAY_KEY in node or NODE_DISPLAY_KEY + '_clip' in node) for node in material.node_tree.nodes)
    nodes = None if session.graph_ports or has_overrides else stages(material)
    if not nodes:
        draw_material(session, material, w, h, scale, box, rounded, text, hits, draw_clip, left)
        return
    image, _, _, _ = nodes
    factor = min(1, max(.15, (w-left-32)/790))
    origin = left+(w-left-790*factor)/2
    labels = (image.image.name if image.image else 'Image Clip', 'Image', 'Invert', 'Lambert', material.name)
    bounds = {}
    for (role, x, y, width, color), label in zip(BLOCKS, labels):
        dx,dy = session.graph_offsets.get(role,(0,0))
        rows = []
        if role == 'image': rows = [('tex',None)]
        if role == 'invert': rows = [('Input',None)]
        if role == 'output': rows = [('Surface',None)]
        if role == 'lambert':
            for section, properties in SECTIONS:
                opened = section in session.graph_sections
                rows.append((('− ' if opened else '+ ')+section,section))
                if opened:
                    rows.extend(('  '+prop,section) for prop in properties)
        height = 25 + 18*len(rows)
        if role == 'clip' and session.graph_thumbnails and image.image:
            height += min(72, max(12,width*factor-12)) + 10
        bounds[role] = (origin+x*factor+dx, min(y+dy,max(34,h-52)), width*factor,height,color,label,rows)
    image, invert, shader, output = nodes
    tree = material.node_tree
    anchors = {}
    for role, socket in (('image', image.outputs['Color']), ('invert', invert.outputs[0]),
                         ('lambert', shader.outputs[0])):
        x,y,width,*_ = bounds[role]
        anchors[socket] = (x+width,y+13)
    for role, socket in (('invert', invert.inputs['Color']), ('output', output.inputs['Surface'])):
        x,y,*_ = bounds[role]
        anchors[socket] = (x,y+34)
    x,y,_,_,_,_,rows = bounds['lambert']
    socket_rows = {'Transparency': tree.nodes['Group'].inputs[0], 'Thin Wall': shader.inputs['Thin Wall'],
                   'Diffuse Color': shader.inputs['Base Color'], 'Roughness': shader.inputs['Roughness'],
                   'IOR': shader.inputs['IOR']}
    for index, (caption, _) in enumerate(rows):
        if caption.startswith('  ') and caption.strip() in socket_rows:
            anchors[socket_rows[caption.strip()]] = (x,y+34+18*index)
    for role,(x,y,width,height,color,label,rows) in bounds.items():
        draw_card(rounded,x,y,width,height,scale,h,color,card_selected(session,material,role))
        text(x+7,y+4,label,max(1,width-26))
        if role == 'clip' and height > 25:
            size = height-35
            thumb_x = x+(width-size)/2
            box(thumb_x,y+29,size,size,(.22,.24,.27,1))
            if not draw_clip(image.image,thumb_x,y+29,size,scale,h):
                text(x+7,y+34,'Preview unavailable',max(1,width-14))
        hits.append((x,y,x+width,y+height,('graph_node',role)))
        draw_display_button(box,hits,x,y,width,1,role,
                            'EXPANDED' if role == 'clip' and session.graph_thumbnails else 'LINKED')
        for index,(caption,section) in enumerate(rows):
            top=y+25+18*index
            text(x+7,top+1,caption,max(1,width-14))
            if section:
                kind='graph_section' if not caption.startswith('  ') else 'graph_property'
                hits.append((x,top,x+width,top+18,(kind,section)))

    x,y,width,*_ = bounds['clip']
    tx,ty,*_ = bounds['image']
    draw_wires(session, tree, anchors, scale, h, rounded, hits,
               asset_wires=[((x+width,y+13) if image.image else None,(tx,ty+34),image,True,True)])



def material_columns(nodes, links):
    """Order nodes from sources to outputs with right-to-left barycenter sorting to avoid wire crossings."""
    incoming = dict.fromkeys(nodes, 0)
    outgoing = defaultdict(list)
    depth = dict.fromkeys(nodes, 0)
    for link in links:
        incoming[link.to_node] += 1
        outgoing[link.from_node].append(link.to_node)
    ready = deque(node for node in nodes if not incoming[node])
    while ready:
        source = ready.popleft()
        for target in outgoing[source]:
            depth[target] = max(depth[target], depth[source] + 1)
            incoming[target] -= 1
            if not incoming[target]:
                ready.append(target)
    columns = defaultdict(list)
    for node in nodes:
        columns[depth[node]].append(node)
    ordered_cols = [columns[index] for index in sorted(columns)]
    # Sort each column from right to left so upstream branches line up with their downstream targets (zero crossings)
    # Propagate displacement-branch membership backward from OUTPUT_MATERIAL.Displacement so displacement chains sit cleanly on top
    disp_branch = set()
    for lk in links:
        if lk.to_node.type == 'OUTPUT_MATERIAL' and lk.to_socket.name == 'Displacement':
            disp_branch.add(lk.from_node)
    changed = True
    while changed:
        changed = False
        for lk in links:
            if lk.to_node in disp_branch and lk.from_node not in disp_branch:
                disp_branch.add(lk.from_node)
                changed = True
    if len(ordered_cols) >= 2:
        node_rank = {}
        for idx, n in enumerate(ordered_cols[-1]):
            node_rank[n] = float(idx)
        for col_idx in range(len(ordered_cols) - 2, -1, -1):
            col = ordered_cols[col_idx]
            orig_idx = {n: i for i, n in enumerate(col)}
            def _bary(nd):
                if nd in disp_branch:
                    return -10.0 + orig_idx.get(nd, 0) * 0.01
                targets = []
                for lk in links:
                    if lk.from_node == nd and lk.to_node in node_rank:
                        sock_idx = 0
                        for si, s in enumerate(lk.to_node.inputs):
                            if s == lk.to_socket:
                                sock_idx = si; break
                        targets.append(node_rank[lk.to_node] + sock_idx * 0.12)
                if targets:
                    return sum(targets) / len(targets)
                return 99.0 + orig_idx.get(nd, 0)
            col.sort(key=_bary)
            for idx, n in enumerate(col):
                node_rank[n] = float(idx)
    return ordered_cols


def image_projection_helpers(tree):
    """Fold private image placement (UVMap + Softimage image repeats) into the Image card."""
    repeat_nodes = set()
    uv_nodes = set()
    for node in tree.nodes:
        if node.type != 'TEX_IMAGE':
            continue
        vec_in = node.inputs.get('Vector')
        if vec_in is None or not vec_in.is_linked:
            continue
        up = vec_in.links[0].from_node
        if up.type == 'UVMAP':
            uv_nodes.add(up)
            continue
        if up.type == 'VECT_MATH' and (up.get('openxsi_image_projection_helper') or up.label == 'Softimage image repeats'):
            repeat_socket = up.inputs[1] if len(up.inputs) > 1 else None
            if repeat_socket is None or not repeat_socket.is_linked:
                link = next(iter(up.inputs[0].links), None) if up.inputs else None
                if link and link.from_node.type == 'UVMAP':
                    repeat_nodes.add(up)
                    uv_nodes.add(link.from_node)
    return repeat_nodes | {uv for uv in uv_nodes if all(
        (link.to_node in repeat_nodes or link.to_node.type == 'TEX_IMAGE')
        for socket in uv.outputs for link in socket.links)}

_REDSHIFT_INTERNAL_LABELS = {
    'Redshift Fresnel Facing', 'Redshift Fresnel Curve', 'Redshift Fresnel Range',
    'Redshift Custom Fresnel Reflectivity', 'Redshift Custom Fresnel Glossy',
    'Redshift Reflection Mix', 'Diffuse weight', 'Glossiness to roughness',
    'Disp input offset', 'Disp input scale', 'Disp output offset',
    'Bump input offset', 'Bump input scale', 'Bump output offset',
    'Approximate reflection weight', 'Coat glossiness to roughness',
    'Redshift translucency weight', 'Redshift Translucent BSDF',
    'Redshift translucency tint', 'Redshift Translucency Mix',
    'Redshift Translucency Add',
    'Redshift thin transparency', 'Redshift Thin Transparent BSDF',
    'Redshift Thin Transparency Mix', 'Glossiness min roughness',
    'Redshift Fresnel energy balance',
}


def redshift_internal_helpers(material, tree):
    """Hide synthetic Cycles BRDF/range helper nodes in Material Manager Render Tree so Redshift graphs match Softimage."""
    if not material or not material.get('openxsi_redshift_conversion') or not tree:
        return set(), []
    hidden = {n for n in tree.nodes if n.label in _REDSHIFT_INTERNAL_LABELS}
    if not hidden:
        return set(), []
    bsdf = next((n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    out = next((n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    disp = next((n for n in tree.nodes if n.type == 'DISPLACEMENT'), None)
    bump = next((n for n in tree.nodes if n.type in {'BUMP', 'NORMAL_MAP'}), None)
    # Walk through hidden helpers to synthesize clean direct Softimage-style links (e.g. Image -> Redshift_Architectural -> Output).
    virtual = []
    seen = set()
    def _add_virt(src_sock, dst_sock):
        if src_sock and dst_sock and (src_sock, dst_sock) not in seen:
            seen.add((src_sock, dst_sock))
            virtual.append((src_sock, dst_sock))
    def _trace_sources(sock, depth=0):
        if depth > 8 or not sock.is_linked:
            return []
        found = []
        for lk in sock.links:
            fn = lk.from_node
            if fn in hidden:
                for inp in fn.inputs:
                    if inp.is_linked:
                        found.extend(_trace_sources(inp, depth + 1))
            else:
                found.append(lk.from_socket)
        return found
    if bsdf and out and out.inputs['Surface'].is_linked and out.inputs['Surface'].links[0].from_node in hidden:
        _add_virt(bsdf.outputs['BSDF'], out.inputs['Surface'])
    # Authentic Softimage Redshift visual parity: fan Surface shader output to Shadow (Volume) & Photon (Thickness) when unlinked
    if out and out.inputs['Surface'].is_linked:
        surf_src = out.inputs['Surface'].links[0].from_socket
        if surf_src.node in hidden and bsdf:
            surf_src = bsdf.outputs['BSDF']
        if surf_src and surf_src.node not in hidden:
            for extra_nm in ('Volume', 'Thickness'):
                ex_in = out.inputs.get(extra_nm)
                if ex_in and not ex_in.is_linked:
                    _add_virt(surf_src, ex_in)
    if bsdf:
        for inp_name in ('Base Color', 'Roughness', 'Coat Roughness'):
            s_in = bsdf.inputs.get(inp_name)
            if s_in and s_in.is_linked and s_in.links[0].from_node in hidden:
                for src in _trace_sources(s_in):
                    _add_virt(src, s_in)
        # Re-route reflectivity texture feeding hidden custom-Fresnel multiplier into bsdf Specular IOR Level
        refl_mul = next((n for n in hidden if n.label == 'Redshift Custom Fresnel Reflectivity'), None)
        if refl_mul:
            spec_sock = bsdf.inputs.get('Specular IOR Level')
            if spec_sock:
                for inp in refl_mul.inputs:
                    for src in _trace_sources(inp):
                        _add_virt(src, spec_sock)
    if disp and disp.inputs['Height'].is_linked and disp.inputs['Height'].links[0].from_node in hidden:
        for src in _trace_sources(disp.inputs['Height']):
            _add_virt(src, disp.inputs['Height'])
    if bump and 'Height' in bump.inputs and bump.inputs['Height'].is_linked and bump.inputs['Height'].links[0].from_node in hidden:
        for src in _trace_sources(bump.inputs['Height']):
            _add_virt(src, bump.inputs['Height'])
    return hidden, virtual


def draw_material(session, material, w, h, scale, box, rounded, text, hits, draw_clip, left=0,
                  *, fit=False, output_name=None):
    tree = material.node_tree if material else None
    helpers = image_projection_helpers(tree) if tree else set()
    rs_hidden, rs_virtual = redshift_internal_helpers(material, tree)
    helpers = helpers | rs_hidden
    nodes = [node for node in tree.nodes if node.type != 'FRAME' and node not in helpers] if tree else []
    if not nodes:
        text(left+12, 52, 'No shader nodes in this material' if material else 'Select a material')
        return
    visible = set(nodes)
    links = [link for link in tree.links if link.is_valid and
             link.from_node in visible and link.to_node in visible]
    virt_links = [(s, t) for s, t in rs_virtual if s.node in visible and t.node in visible]
    class _LinkProxy:
        __slots__ = ('from_node', 'to_node', 'from_socket', 'to_socket')
        def __init__(self, s, t):
            self.from_socket = s; self.to_socket = t
            self.from_node = s.node; self.to_node = t.node
    all_links = links + [_LinkProxy(s, t) for s, t in virt_links]
    columns = material_columns(nodes, all_links)
    connected = {socket for link in all_links for socket in (link.from_socket, link.to_socket)}
    cards = []
    clip_column = any(node.type == 'TEX_IMAGE' and node.image for node in nodes)
    image_names = image_container_names(tree)
    def _clean_node_label(nd):
        raw = (output_name or material.name) if nd.type == 'OUTPUT_MATERIAL' else image_names.get(nd.name, nd.label or nd.name)
        if raw == 'Redshift Architectural (approximate)':
            return 'Redshift_Architectural'
        if raw.startswith('Redshift displacement'):
            return 'Redshift_DisplacementMap'
        if raw == 'Redshift normal map':
            return 'Redshift_BumpMap'
        if '.' in raw and nd.type == 'RGBTOBW':
            return raw.rsplit('.', 1)[-1]
        return raw
    def _card_width(nd, lbl):
        base = max(92.0, min(204.0, len(lbl) * 7.2 + 34.0))
        if nd.type == 'OUTPUT_MATERIAL':
            return max(112.0, min(168.0, base))
        if nd.type == 'TEX_IMAGE':
            return max(94.0, min(132.0, base))
        if nd.type == 'BSDF_PRINCIPLED':
            return max(158.0, min(198.0, base))
        return base
    column_widths = []
    column_heights = []
    total_height = 0
    for col, column in enumerate(columns):
        y = 0
        col_w = 104.0
        for node in column:
            image = node.image if node.type == 'TEX_IMAGE' else None
            # Softimage default: show only linked ports (keeps Image, Displacement, Color_to_Scalar compact!),
            # except Output Material which always shows Surface / Displacement / Shadow / Photon.
            default = 'EXPANDED' if (session.graph_ports or node.type == 'OUTPUT_MATERIAL') else 'LINKED'
            mode = getattr(session,'preview_modes',{}).get('node:'+node.name,node.get(NODE_DISPLAY_KEY, default))
            if mode not in NODE_DISPLAY_MODES:
                mode = default
            wire_drag = session.graph_wire
            inputs = display_sockets(node.inputs, connected, mode)
            if node.type == 'TEX_IMAGE' and any(link.from_node in helpers for link in node.inputs['Vector'].links):
                inputs = [socket for socket in inputs if socket != node.inputs['Vector']]
            # Reorder Output Material inputs into authentic Softimage order: Surface, Displacement, Shadow, Photon
            if node.type == 'OUTPUT_MATERIAL' and material and material.get('openxsi_redshift_conversion'):
                order_map = {'Surface': 0, 'Displacement': 1, 'Volume': 2, 'Thickness': 3}
                inputs = sorted(inputs, key=lambda s: order_map.get(s.name, 9))
            outputs = display_sockets(node.outputs, connected, mode, wire_drag[0] if wire_drag else None)
            if hasattr(session,'preview_modes') and mode == 'LINKED':
                outputs = [socket for socket in node.outputs if socket.enabled]
                if wire_drag and wire_drag[0].is_output:
                    source = wire_drag[0]
                    inputs = [socket for socket in node.inputs if socket in inputs or
                              (socket.enabled and compatible_port_types(source,socket))]
            show_asset = node.type == 'TEX_IMAGE' and mode != 'COMPACT'
            lbl = _clean_node_label(node)
            cw_node = _card_width(node, lbl)
            col_w = max(col_w, cw_node)
            in_rows = len(inputs) + int(show_asset)
            out_rows = len(outputs)
            if mode == 'COMPACT':
                height = 24
            elif node.type == 'OUTPUT_MATERIAL':
                height = 24 + 16 * max(1, in_rows) + 6
            else:
                height = 24 + (14 if out_rows else 0) + 16 * max(1, in_rows) + 4
            clip_mode = getattr(session,'preview_modes',{}).get('clip:'+node.name,
                        node.get(NODE_DISPLAY_KEY + '_clip','EXPANDED' if session.graph_thumbnails else 'LINKED'))
            clip_height = 88 if image and clip_mode == 'EXPANDED' else 24
            cards.append((node, col, y, cw_node, height, inputs, outputs, image, mode, show_asset, clip_mode, lbl))
            y += max(height, clip_height if image else 0) + 22
        column_widths.append(col_w)
        column_heights.append(max(1, y - 22))
        total_height = max(total_height, max(1, y - 22))

    col_gap = 46.0
    clip_w = 118.0
    col_x_offsets = []
    cur_x = (clip_w + col_gap) if clip_column else 0.0
    for cw_c in column_widths:
        col_x_offsets.append(cur_x)
        cur_x += cw_c + col_gap
    total_width = max(120.0, cur_x - col_gap)
    factor = min(1.0, max(.15 if fit else .88, min((w - left - 44) / total_width, (h - 86) / max(1, total_height))))
    origin = left + max(18, (w - left - total_width * factor) / 2)
    top = max(44, (h - 24 - total_height * factor) / 2 + 12)
    anchors = {}
    asset_wires = []
    hidden_ports = set()
    is_rs = bool(material and material.get('openxsi_redshift_conversion'))
    for node, col, y, cw_node, height, inputs, outputs, image, mode, show_asset, clip_mode, raw_lbl in cards:
        role = 'node:' + node.name
        dx, dy = session.graph_offsets.get(role, node.get('openxsi_ice_offset_node', (0, 0)) if fit else (0, 0))
        base_x = origin + col_x_offsets[col] * factor
        # Align single-node shader/displacement lanes cleanly with Softimage (displacement top lane, surface lower lane)
        if len(columns[col]) == 1 and node.type == 'BSDF_PRINCIPLED' and total_height > height + 40:
            base_y = top + (total_height - height) * 0.62 * factor
        elif node.type == 'DISPLACEMENT' and col > 0 and total_height > height + 40:
            base_y = top + 12 * factor
        elif node.type == 'RGBTOBW' and col > 0 and len(columns[col]) >= 2 and total_height > height + 40:
            base_y = top + (total_height - height - 10) * factor
        else:
            base_y = top + (y + (total_height - column_heights[col]) / 2) * factor
        placement = getattr(session,'node_placement',None)
        if placement and placement[:2]==(material.as_pointer(),node.name):
            zoom,pan_x,pan_y=graph_view(session)
            dx,dy=(placement[2]-pan_x)/zoom-base_x,(placement[3]-pan_y)/zoom-base_y
            session.graph_offsets[role]=(dx,dy)
            session.node_placement=None
        drop_position = node.get('openxsi_ice_drop_position') if fit else None
        x, y = base_x + dx, base_y + dy
        if drop_position is not None:
            x, y = drop_position[0] + dx, drop_position[1] + dy
        width = cw_node * factor
        # Authentic Softimage 2015 node card palette (tan output, mint-sage texture/util, olive-sage shader)
        color = (.84,.63,.39,1) if node.type == 'OUTPUT_MATERIAL' else (.63,.75,.70,1)
        if any(socket.type == 'SHADER' for socket in node.outputs) and not image:
            color = (.54,.67,.48,1)
        draw_card(rounded, x, y, width, height*factor, scale, h, color, node.select)
        text(x+7, y+4, raw_lbl, max(1, width-25*factor))
        text(x+7.6, y+4, raw_lbl, max(1, width-25*factor))
        hits.append((x,y,x+width,y+height*factor,('graph_node',role)))
        draw_display_button(box,hits,x,y,width,factor,role,mode)
        if mode == 'COMPACT':
            for socket in (*node.inputs, *node.outputs):
                if socket in connected:
                    anchors[socket] = (x+width if socket.is_output else x, y+12*factor)
                    hidden_ports.add(socket)
        else:
            out_y_base = y + 21 * factor
            for i, socket in enumerate(outputs):
                row_y = out_y_base + 15 * i * factor
                anchors[socket] = (x + width, row_y + 6 * factor)
                out_lbl = 'out' if (len(outputs) == 1 and node.type in {'TEX_IMAGE', 'RGBTOBW', 'INVERT', 'BSDF_PRINCIPLED', 'BSDF_GLOSSY', 'MIX_SHADER', 'DISPLACEMENT', 'NORMAL_MAP', 'BUMP'}) else socket.name
                est_w = min(width * 0.44, max(18.0, len(out_lbl) * 6.4 * factor))
                text(x + width - est_w - 7, row_y, out_lbl, width * 0.44)
            in_y_base = y + ((22 if node.type == 'OUTPUT_MATERIAL' else (34 if outputs else 24)) * factor)
            in_max_w = max(24.0, width - 16 * factor)
            for i, socket in enumerate(inputs):
                row_y = in_y_base + 16 * i * factor
                anchors[socket] = (x, row_y + 6 * factor)
                s_lbl = socket.name
                if is_rs and node.type == 'BSDF_PRINCIPLED':
                    s_lbl = {'Base Color': 'diffuse', 'Specular IOR Level': 'reflectivity', 'Roughness': 'refl_gloss', 'Transmission Weight': 'transparency', 'Normal': 'bump_input', 'Diffuse Roughness': 'diffuse_roughness'}.get(s_lbl, s_lbl)
                elif is_rs and node.type == 'OUTPUT_MATERIAL':
                    disp_is_bump = (s_lbl == 'Displacement' and socket.is_linked and socket.links[0].from_node.type in {'BUMP', 'NORMAL_MAP'})
                    s_lbl = {'Surface': 'Surface', 'Volume': 'Shadow', 'Displacement': 'Bump Map' if disp_is_bump else 'Displacement', 'Thickness': 'Photon'}.get(s_lbl, s_lbl)
                elif is_rs and node.type == 'DISPLACEMENT' and s_lbl == 'Height':
                    s_lbl = 'texMap'
                elif is_rs and node.type in {'NORMAL_MAP', 'BUMP'} and s_lbl in {'Color', 'Height'}:
                    s_lbl = 'input'
                elif is_rs and node.type == 'RGBTOBW' and s_lbl == 'Color':
                    s_lbl = 'input'
                text(x + 8, row_y, s_lbl, in_max_w)
        if image:
            clip_role = 'clip:' + node.name
            clip_dx, clip_dy = session.graph_offsets.get(
                clip_role, node.get('openxsi_ice_offset_clip', (0, 0)) if fit else (0, 0))
            cx = origin + clip_dx
            cy = base_y + clip_dy
            cw = clip_w * factor
            ch = (88 if clip_mode == 'EXPANDED' else 24) * factor
            draw_card(rounded, cx, cy, cw, ch, scale, h, (.84,.63,.39,1),
                      card_selected(session,material,clip_role))
            import re as _re
            clip_lbl = _re.sub(r'\s*\[Redshift[^\]]*\]$', '', image.name)
            text(cx+7, cy+4, clip_lbl, max(1, cw-25*factor))
            text(cx+7.6, cy+4, clip_lbl, max(1, cw-25*factor))
            hits.append((cx,cy,cx+cw,cy+ch,('graph_node',clip_role)))
            draw_display_button(box,hits,cx,cy,cw,factor,clip_role,clip_mode)
            if clip_mode == 'EXPANDED':
                size = 56 * factor
                box(cx+(cw-size)/2-1, cy+24*factor, size+2, size+2, (.22,.22,.22,1))
                draw_clip(image,cx+(cw-size)/2,cy+25*factor,size,scale,h)
        if node.type == 'TEX_IMAGE':
            asset_y = y + ((34 + 16 * len(inputs) + 6) if show_asset else 12) * factor
            if show_asset:
                text(x + 8, asset_y - 6 * factor, 'tex', max(1, width * 0.45))
            start = (cx+cw,cy+11*factor) if image else None
            asset_wires.append((start,(x,asset_y),node,show_asset,clip_mode != 'COMPACT'))

    draw_wires(session, tree, anchors, scale, h, rounded, hits, asset_wires=asset_wires, hidden_ports=hidden_ports, virtual_links=virt_links)


def draw_card(rounded, x, y, w, height, scale, h, color, selected=False, *, shadow=True):
    from gpu import state

    left, bottom, right, top = x*scale, (h-y-height)*scale, (x+w)*scale, (h-y)*scale
    if w <= 2 or height <= 2:
        return
    if shadow:
        # Text and thumbnail drawing can change the blend mode between cards.
        previous_blend = state.blend_get()
        state.blend_set('ALPHA')
        try:
            dx,dy = 2*scale,-3*scale
            for spread, opacity in ((4,.07),(3,.10),(2,.14),(1,.18),(0,.22)):
                inset = spread*scale
                rounded(left+dx-inset,bottom+dy-inset,right+dx+inset,top+dy+inset,
                        (7+spread)*scale,(0,0,0,opacity))
        finally:
            state.blend_set(previous_blend)
    rounded(left,bottom,right,top,7*scale,(1,1,1,1) if selected else (.035,.035,.035,1))
    rounded(left+scale,bottom+scale,right-scale,top-scale,6*scale,color)


PORT_COLORS = {
    'RGBA': (.88, .12, .12, 1), 'BOOLEAN': (.93, .49, .11, 1),
    'VALUE': (.14, .82, .26, 1), 'INT': (.14, .82, .26, 1),
    'VECTOR': (.16, .36, .92, 1), 'SHADER': (.88, .12, .12, 1),
    'BUMP': (.86, .75, .18, 1),
}


def port_color(socket):
    nd = getattr(socket, 'node', None)
    nm = getattr(socket, 'name', '')
    if nd and nd.type == 'DISPLACEMENT':
        if getattr(socket, 'is_output', False):
            return PORT_COLORS['VALUE']
        if nm == 'Height' and getattr(socket, 'is_linked', False):
            return PORT_COLORS['RGBA']
    if nd and nd.type == 'OUTPUT_MATERIAL':
        if nm in {'Surface', 'Volume', 'Thickness'}:
            return PORT_COLORS['SHADER']
        if nm == 'Displacement' and getattr(socket, 'is_linked', False):
            if socket.links[0].from_node.type == 'DISPLACEMENT':
                return PORT_COLORS['VALUE']
            if socket.links[0].from_node.type in {'BUMP', 'NORMAL_MAP'}:
                return PORT_COLORS['BUMP']
    if getattr(socket, 'type', '') == 'VECTOR' and nd and nd.type in {'BUMP', 'NORMAL_MAP'}:
        return PORT_COLORS['BUMP']
    if nm in {'Normal', 'bump_input'}:
        return PORT_COLORS['BUMP']
    return PORT_COLORS.get(socket.type, (.29, .31, .34, 1))


def draw_wires(session, tree, anchors, scale, h, rounded, hits, asset_wires=(), hidden_ports=(), virtual_links=()):
    import gpu
    from gpu_extras.batch import batch_for_shader

    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    zoom,dx,dy=graph_view(session)

    def wire(start, end, color, sockets=None):
        x, y = start
        tx, ty = end
        if getattr(session,'graph_orthogonal',False):
            middle=(x+tx)/2
            path=((x,y),(middle,y),(middle,ty),(tx,ty))
        else:
            ctrl = max(24.0, abs(tx - x) * 0.48)
            c1x, c1y = x + ctrl, y
            c2x, c2y = tx - ctrl, ty
            path = []
            for step in range(29):
                t = step / 28.0
                mt = 1.0 - t
                px = mt*mt*mt*x + 3*mt*mt*t*c1x + 3*mt*t*t*c2x + t*t*t*tx
                py = mt*mt*mt*y + 3*mt*mt*t*c1y + 3*mt*t*t*c2y + t*t*t*ty
                path.append((px, py))
        path=list(path)
        points=[((px*zoom+dx)*scale,(h-py*zoom-dy)*scale) for px,py in path]
        prev_w = gpu.state.line_width_get()
        try:
            gpu.state.line_width_set(max(1.5, 1.7 * scale))
            shader.bind()
            shader.uniform_float('color',color)
            batch_for_shader(shader,'LINE_STRIP',{'pos':points}).draw(shader)
        finally:
            gpu.state.line_width_set(prev_w)
        if sockets:
            reach=26/zoom
            padding=4/zoom
            for (ax,ay),(bx,by) in zip(reversed(path[:-1]),reversed(path[1:])):
                length=((bx-ax)**2+(by-ay)**2)**.5
                if length==0:continue
                fraction=min(1,reach/length)
                ax,ay=bx+(ax-bx)*fraction,by+(ay-by)*fraction
                hits.append((min(ax,bx)-padding,min(ay,by)-padding,
                             max(ax,bx)+padding,max(ay,by)+padding,
                             ('graph_wire_end',*sockets)))
                reach-=length
                if reach<=0:break

    clip_drag = getattr(session,'clip_wire_drag',None)
    for start, end, node, show_input, show_output in asset_wires:
        if start:
            wire(start, end, PORT_COLORS['VECTOR'])
            if clip_drag and clip_drag[1]==node.name:
                px,py=clip_drag[3]
                wire(start,((px-dx)/zoom,(py-dy)/zoom),PORT_COLORS['VECTOR'])
    # Draw these after actual shader links so the virtual sockets remain visible.
    for link in tree.links:
        source, target = link.from_socket, link.to_socket
        if link.is_valid and source in anchors and target in anchors:
            wire(anchors[source], anchors[target], port_color(source),(source,target))
    for source, target in virtual_links:
        if source in anchors and target in anchors:
            wire(anchors[source], anchors[target], port_color(source))
    if session.graph_wire:
        source, pointer = session.graph_wire
        if source in anchors:
            end = ((pointer[0]-dx)/zoom,(pointer[1]-dy)/zoom)
            start, end = (anchors[source],end) if source.is_output else (end,anchors[source])
            wire(start,end,port_color(source))
    def _port_dot(px, py, col):
        r_out = 4.2 * scale
        r_in = 3.2 * scale
        rounded(px - r_out, py - r_out, px + r_out, py + r_out, r_out, (.08, .08, .08, 1))
        rounded(px - r_in, py - r_in, px + r_in, py + r_in, r_in, col)
    for socket, (x, y) in anchors.items():
        if socket in hidden_ports:
            continue
        px, py = x*scale, (h-y)*scale
        _port_dot(px, py, port_color(socket))
        hits.append((x-6,y-5,x+6,y+5,('graph_port',socket)))

    for start, end, node, show_input, show_output in asset_wires:
        for point, kind in ((start,'clip_output'),(end,'clip_input')):
            if point is None or not (show_input if kind == 'clip_input' else show_output):
                continue
            x,y=point
            px,py=x*scale,(h-y)*scale
            _port_dot(px, py, PORT_COLORS['VECTOR'])
            hits.append((x-6,y-5,x+6,y+5,(kind,node.name)))

CONVERSION_PORTS = {
    'RGBA': ('Color','NodeSocketColor'),
    'BOOLEAN': ('Boolean','NodeSocketBool'),
    'INT': ('Integer','NodeSocketInt'),
    'VALUE': ('Value','NodeSocketFloat'),
    'VECTOR': ('Vector','NodeSocketVector'),
}


def insert_port_conversion(tree, source, target):
    input_name,input_type=CONVERSION_PORTS[source.type]
    output_name,output_type=CONVERSION_PORTS[target.type]
    name=f'{input_name} to {output_name}'
    group = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    node = None
    try:
        group.interface.new_socket(name=input_name, in_out='INPUT', socket_type=input_type)
        group.interface.new_socket(name=output_name, in_out='OUTPUT', socket_type=output_type)
        incoming = group.nodes.new('NodeGroupInput')
        outgoing = group.nodes.new('NodeGroupOutput')
        parts=[incoming]
        if source.type=='RGBA' and target.type=='BOOLEAN':
            luminance=group.nodes.new('ShaderNodeRGBToBW')
            compare=group.nodes.new('ShaderNodeMath')
            compare.operation='GREATER_THAN'
            compare.inputs[1].default_value=0
            parts.extend((luminance,compare))
        parts.append(outgoing)
        for index, part in enumerate(parts):
            part.location.x = 180 * index
        for left,right in zip(parts,parts[1:]):
            group.links.new(left.outputs[0],right.inputs[0])
        node = tree.nodes.new('ShaderNodeGroup')
        node.node_tree = group
        node.label = name
        node.location = (source.node.location_absolute + target.node.location_absolute) / 2
        tree.links.new(source, node.inputs[0])
        tree.links.new(node.outputs[0], target)
    except Exception:
        if node is not None:
            tree.nodes.remove(node)
        bpy.data.node_groups.remove(group)
        raise


def compatible_port_types(source, target):
    return source.type==target.type or {source.type,target.type}<=CONVERSION_PORTS.keys()


def connect_ports(tree, source, target):
    if not source.is_output or target.is_output or not source.enabled or not target.enabled:
        raise ValueError('Connect an output to an available input')
    if any(link.from_socket == source and link.to_socket == target for link in target.links):
        return False
    if not compatible_port_types(source,target):
        raise ValueError('These port types cannot be connected')
    outgoing = defaultdict(set)
    for link in tree.links:
        outgoing[link.from_node].add(link.to_node)
    pending = [target.node]
    visited = set()
    while pending:
        node = pending.pop()
        if node == source.node:
            raise ValueError('This connection would create a loop')
        if node not in visited:
            visited.add(node)
            pending.extend(outgoing[node] - visited)
    if source.type != target.type:
        insert_port_conversion(tree, source, target)
    else:
        tree.links.new(source, target)
    return True


class OPENXSI_OT_material_wire(bpy.types.Operator):
    bl_idname = 'openxsi.material_wire'
    bl_label = 'Edit Material Wire'
    bl_options = {'UNDO'}
    material: bpy.props.StringProperty()
    source_node: bpy.props.StringProperty()
    source_port: bpy.props.StringProperty()
    target_node: bpy.props.StringProperty()
    target_port: bpy.props.StringProperty()
    disconnect: bpy.props.EnumProperty(items=[
        ('PORT', 'Port', ''), ('INPUTS', 'Inputs', ''),
        ('OUTPUTS', 'Outputs', ''), ('ALL', 'All', ''),
        ('LINK', 'Single Wire', ''),
    ], default='PORT')

    def execute(self, context):
        material = bpy.data.materials.get(self.material)
        if not material or not material.is_editable or not material.node_tree:
            return {'CANCELLED'}
        tree = material.node_tree
        target_node = tree.nodes.get(self.target_node)
        if self.disconnect in {'INPUTS','OUTPUTS','ALL'}:
            links = [link for link in tree.links if
                     (self.disconnect in {'INPUTS', 'ALL'} and link.to_node == target_node) or
                     (self.disconnect in {'OUTPUTS', 'ALL'} and link.from_node == target_node)]
            for link in links:
                tree.links.remove(link)
            return {'FINISHED'} if links else {'CANCELLED'}
        target = next((s for s in target_node.inputs if s.identifier == self.target_port), None) if target_node else None
        if target is None:
            return {'CANCELLED'}
        if not self.source_node:
            if self.disconnect=='LINK':
                return {'CANCELLED'}
            links = list(target.links)
            for link in links:
                tree.links.remove(link)
            return {'FINISHED'} if links else {'CANCELLED'}
        source_node = tree.nodes.get(self.source_node)
        source = next((s for s in source_node.outputs if s.identifier == self.source_port), None) if source_node else None
        if source is None:
            return {'CANCELLED'}
        if self.disconnect=='LINK':
            link=next((link for link in target.links if link.from_socket==source),None)
            if link is None:
                return {'CANCELLED'}
            tree.links.remove(link)
            return {'FINISHED'}
        try:
            return {'FINISHED'} if connect_ports(tree, source, target) else {'CANCELLED'}
        except (RuntimeError, ValueError, TypeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}


def connect_menu_inputs(source, target_node):
    if target_node==source.node:
        return []
    return [(socket.name,socket.identifier,port_color(socket),compatible_port_types(source,socket))
            for socket in target_node.inputs if socket.enabled]


class OPENXSI_OT_material_clip_wire(bpy.types.Operator):
    bl_idname = 'openxsi.material_clip_wire'
    bl_label = 'Assign Image Clip'
    bl_options = {'UNDO'}
    material: bpy.props.StringProperty()
    target_node: bpy.props.StringProperty()
    image: bpy.props.StringProperty()

    def execute(self, context):
        material=bpy.data.materials.get(self.material)
        if not material or not material.is_editable or not material.node_tree:
            return {'CANCELLED'}
        node=material.node_tree.nodes.get(self.target_node)
        image=bpy.data.images.get(self.image) if self.image else None
        if not node or node.type!='TEX_IMAGE' or (self.image and not image):
            return {'CANCELLED'}
        node.image=image
        return {'FINISHED'}


class OPENXSI_OT_delete_graph_nodes(bpy.types.Operator):
    bl_idname = 'openxsi.delete_graph_nodes'
    bl_label = 'Delete Selected Shader Nodes'
    bl_options = {'UNDO'}
    material: bpy.props.StringProperty()
    clip_role: bpy.props.StringProperty()

    def execute(self, context):
        material=bpy.data.materials.get(self.material)
        if not material or not material.is_editable or not material.node_tree:
            return {'CANCELLED'}
        if self.clip_role:
            node=node_for_role(material,self.clip_role)
            if not node or node.type!='TEX_IMAGE' or not node.image:
                return {'CANCELLED'}
            node.image=None
        else:
            nodes=material.node_tree.nodes
            selected=[node for node in nodes if node.select and node.type!='FRAME']
            if not selected:
                return {'CANCELLED'}
            for node in selected:
                nodes.remove(node)
        return {'FINISHED'}


class OPENXSI_OT_image_shader_menu(bpy.types.Operator):
    bl_idname = 'openxsi.image_shader_menu'
    bl_label = 'Image Shader'
    material: bpy.props.StringProperty()
    node_name: bpy.props.StringProperty()

    def invoke(self, context, event):
        material = bpy.data.materials.get(self.material)
        node = material.node_tree.nodes.get(self.node_name) if material and material.node_tree else None
        if not node:
            return {'CANCELLED'}

        def draw(menu, _context):
            layout = menu.layout
            controls = layout.column()
            controls.enabled = material.is_editable
            for direction, label in (
                ('INPUTS', 'Disconnect All Inputs'),
                ('OUTPUTS', 'Disconnect All Outputs'),
                ('ALL', 'Disconnect All'),
            ):
                op = controls.operator('openxsi.material_wire', text=label)
                op.material, op.target_node, op.disconnect = material.name, node.name, direction
            layout.separator()
            layout.operator_context = 'INVOKE_DEFAULT'
            op = layout.operator('openxsi.material_stage', text='Edit Shader Settings…')
            op.material, op.stage = material.name, 'node:' + node.name

        context.window_manager.popup_menu(draw, title=node.label or node.name)
        return {'FINISHED'}


SURFACE_SECTIONS = (
    ('SURFACE', 'Surface', ''),
    ('SPECULAR', 'Specular', ''),
    ('TRANSMISSION', 'Transmission', ''),
    ('DETAIL', 'Detail', ''),
)

IMAGE_SECTIONS = (
    ('TEXTURE', 'Texture', ''),
    ('FILTERING', 'Image Filtering', ''),
    ('ADVANCED', 'Advanced', ''),
)


def surface_section(name):
    if name.startswith(('Specular', 'Anisotropic', 'Tangent', 'Coat', 'Sheen', 'Thin Film')):
        return 'SPECULAR'
    if name.startswith(('Transmission', 'Alpha', 'Thin Wall')):
        return 'TRANSMISSION'
    if name.startswith(('Subsurface', 'Emission')):
        return 'DETAIL'
    return 'SURFACE'


REPEAT_LABEL = 'Softimage image repeats'


def image_repeat_socket(node):
    vector = node.inputs['Vector']
    if not vector.is_linked:
        return None
    link = vector.links[0]
    source = link.from_node
    if (source.type == 'VECT_MATH' and source.operation == 'MULTIPLY'
            and source.label == REPEAT_LABEL and link.from_socket == source.outputs[0]
            and len(link.from_socket.links) == 1):
        return source.inputs[1]
    return None


class OPENXSI_OT_enable_image_repeats(bpy.types.Operator):
    bl_idname = 'openxsi.enable_image_repeats'
    bl_label = 'Enable Texture Repeats'
    bl_options = {'UNDO'}
    material: bpy.props.StringProperty()
    node_name: bpy.props.StringProperty()

    def execute(self, context):
        material = bpy.data.materials.get(self.material)
        if not material or not material.is_editable or not material.node_tree:
            return {'CANCELLED'}
        tree = material.node_tree
        node = tree.nodes.get(self.node_name)
        if not node or node.type != 'TEX_IMAGE' or image_repeat_socket(node) is not None:
            return {'CANCELLED'}
        vector = node.inputs['Vector']
        upstream = vector.links[0].from_socket if vector.is_linked else None
        created = []
        try:
            multiplier = tree.nodes.new('ShaderNodeVectorMath')
            created.append(multiplier)
            multiplier.parent = node.parent
            multiplier.location = node.location + Vector((-190, 0))
            multiplier.label = REPEAT_LABEL
            multiplier.operation = 'MULTIPLY'
            multiplier.inputs[1].default_value = (1, 1, 1)
            source = upstream
            if source is None:
                uv = tree.nodes.new('ShaderNodeTexCoord')
                created.append(uv)
                uv.parent = node.parent
                uv.location = multiplier.location + Vector((-190, 0))
                source = uv.outputs['UV']
            tree.links.new(source, multiplier.inputs[0])
            tree.links.new(multiplier.outputs[0], vector)
        except (RuntimeError, ValueError, TypeError) as error:
            for added in reversed(created):
                tree.nodes.remove(added)
            if upstream and not vector.is_linked:
                tree.links.new(upstream, vector)
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


def draw_image_repeats(layout, material, node):
    repeats = image_repeat_socket(node)
    box = layout.box()
    box.label(text='Texture Repeats')
    if repeats is not None:
        fields = box.row(align=True)
        fields.enabled = not repeats.is_linked
        for index, axis in enumerate('XYZ'):
            fields.prop(repeats, 'default_value', index=index, text=axis)
        if repeats.is_linked:
            box.label(text='Driven by a connection', icon='LINKED')
    else:
        add = box.operator('openxsi.enable_image_repeats')
        add.material, add.node_name = material.name, node.name


class OPENXSI_PG_material_properties(bpy.types.PropertyGroup):
    material: bpy.props.StringProperty(options={'SKIP_SAVE'})
    stage: bpy.props.StringProperty(options={'SKIP_SAVE'})
    section: bpy.props.EnumProperty(items=SURFACE_SECTIONS, options={'SKIP_SAVE'})
    image_section: bpy.props.EnumProperty(items=IMAGE_SECTIONS, options={'SKIP_SAVE'})

    def draw_settings(self, context, layout):
        material = bpy.data.materials.get(self.material)
        node = node_for_role(material,self.stage)
        if self.stage=='clip' or self.stage.startswith('clip:'):
            if node and node.type == 'TEX_IMAGE':
                layout.label(text=node.image.name if node.image else 'Image Clip')
                layout.template_ID_preview(node,'image',open='image.open')
                if node.image:
                    layout.prop(node.image, 'filepath')
                    layout.prop(node.image.colorspace_settings, 'name', text='Color Space')
            return
        if self.stage.startswith('node:') or self.stage in {'image','invert','lambert','output'}:
            if node:
                name=image_container_names(material.node_tree).get(node.name,node.label or node.name)
                layout.label(text=f'{material.name} / {name}')
                layout = layout.column()
                layout.enabled = material.is_editable
                if node.type == 'TEX_IMAGE':
                    tabs = layout.row(align=True)
                    for identifier, label, _ in IMAGE_SECTIONS:
                        tabs.prop_enum(self, 'image_section', identifier, text=label)
                    if self.image_section=='TEXTURE':
                        layout.template_ID_preview(node,'image',open='image.open')
                        if node.image:
                            layout.label(text=f'{node.image.size[0]} × {node.image.size[1]} pixels')
                        layout.prop(node,'projection')
                        if node.projection=='BOX':
                            layout.prop(node,'projection_blend')
                        vector=node.inputs.get('Vector')
                        if vector and vector.is_linked:
                            layout.label(text=f'Coordinates from {vector.links[0].from_node.name}',icon='LINKED')
                    elif self.image_section=='FILTERING':
                        layout.prop(node,'interpolation')
                    else:
                        draw_image_repeats(layout, material, node)
                        layout.prop(node,'extension',text='Wrap Mode')
                        if node.image:
                            layout.prop(node.image.colorspace_settings,'name',text='Color Space')
                            layout.prop(node.image,'alpha_mode')
                    return
                layout.prop(node,'label',text='Display Name')
                if node.type == 'OUTPUT_MATERIAL':
                    layout.prop(node, 'target')
                    display=layout.box()
                    display.label(text='Viewport Display')
                    for prop in ('diffuse_color','metallic','roughness'):
                        display.prop(material,prop)
                draw_buttons = getattr(node, 'draw_buttons', None)
                if draw_buttons:
                    draw_buttons(context, layout)
                if node.type == 'BSDF_PRINCIPLED':
                    tabs = layout.row(align=True)
                    for identifier, label, _ in SURFACE_SECTIONS:
                        tabs.prop_enum(self, 'section', identifier, text=label)
                shown = False
                for socket in node.inputs:
                    if not socket.enabled or socket.hide:
                        continue
                    if node.type == 'BSDF_PRINCIPLED' and surface_section(socket.name) != self.section:
                        continue
                    if socket.is_linked:
                        layout.label(text=f'{socket.name} · Connected', icon='LINKED')
                        shown = True
                    elif hasattr(socket,'default_value'):
                        layout.prop(socket,'default_value',text=socket.name)
                        shown = True
                if not shown and not draw_buttons and node.type != 'OUTPUT_MATERIAL':
                    layout.label(text='No editable inputs')
                if node.type in {'RGB','VALUE'}:
                    layout.prop(node.outputs[0],'default_value',text=node.outputs[0].name)
            return
        nodes = stages(material)
        if not nodes:
            return
        image, invert, shader, output = nodes
        if self.stage == 'Transparency':
            layout.prop(invert.inputs[0], 'default_value', text='Invert Strength')
        elif self.stage == 'Illumination':
            layout.prop(shader.inputs['Base Color'], 'default_value', text='Diffuse Color')
        elif self.stage == 'Reflection':
            layout.prop(shader.inputs['Roughness'], 'default_value')
            layout.prop(shader.inputs['IOR'], 'default_value')


class OPENXSI_PT_material_properties(bpy.types.Panel):
    bl_label = 'Material Properties'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_options = {'HIDE_HEADER'}
    bl_order = -100

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.screen.openxsi_material_properties.material)

    def draw(self, context):
        settings = context.screen.openxsi_material_properties
        settings.draw_settings(context, self.layout)


class OPENXSI_OT_material_stage(bpy.types.Operator):
    bl_idname = 'openxsi.material_stage'
    bl_label = 'Material Properties'
    material: bpy.props.StringProperty()
    stage: bpy.props.StringProperty()

    def execute(self, context):
        if bpy.app.background or not context.area or not context.window:
            return {'CANCELLED'}
        material = bpy.data.materials.get(self.material)
        node = node_for_role(material, self.stage)
        if not node and (self.stage not in {'Transparency','Illumination','Reflection'} or not stages(material)):
            return {'CANCELLED'}
        # Double-clicking an orange Image Clip card opens our authentic Softimage Clips PPG!
        if (self.stage == 'clip' or self.stage.startswith('clip:')) and node and node.type == 'TEX_IMAGE' and node.image:
            try:
                import image_clip_ppg
                image_clip_ppg.open_clip_ppg(context, node.image)
                return {'FINISHED'}
            except Exception:
                pass
        # All other Render Tree shader nodes open our authentic Softimage Shader Node PPG
        # (never Blender's raw Scene Properties editor!).
        try:
            import shader_node_ppg
            return shader_node_ppg.open_node_ppg(context, material, node)
        except Exception:
            pass
        return {'CANCELLED'}
