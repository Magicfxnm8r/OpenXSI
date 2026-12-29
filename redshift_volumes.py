"""Redshift 3.0.67 Volume Shader (OpenVDB / Principled Volume smoke & fire) and
Height-Gradient Global Volumetric Scattering & Fog for Blender 5.3 Cycles.
"""
import bpy

PPG_FLAG = 'openxsi_rs_volume_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}
HITS = {}
MODALS = set()


def build_volume_shader(mat, density=1.2, scatter_color=(0.86, 0.88, 0.92),
                        absorption_color=(0.12, 0.14, 0.18), anisotropy=0.25,
                        blackbody_intensity=0.0, temperature=1800.0,
                        density_attr='density', temperature_attr='temperature',
                        procedural_cloud=False, noise_scale=2.8):
    """Build a Cycles Principled Volume shader matching Redshift 3.0.67 Volume Shader."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (560, 0)
    pv = nt.nodes.new('ShaderNodeVolumePrincipled')
    pv.label = 'Redshift Volume Shader'
    pv.location = (220, 0)
    pv.inputs['Color'].default_value = (*scatter_color[:3], 1.0)
    pv.inputs['Absorption Color'].default_value = (*absorption_color[:3], 1.0)
    pv.inputs['Anisotropy'].default_value = float(anisotropy)
    pv.inputs['Blackbody Intensity'].default_value = float(blackbody_intensity)
    pv.inputs['Temperature'].default_value = float(temperature)
    if procedural_cloud:
        # Procedural spherical falloff * 3D noise so artists get an instant smoke/cloud domain without a .vdb!
        tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-680, 0)
        sub = nt.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.location = (-480, 120)
        sub.inputs[1].default_value = (0.5, 0.5, 0.5)
        dist = nt.nodes.new('ShaderNodeVectorMath'); dist.operation = 'LENGTH'; dist.location = (-300, 120)
        fall = nt.nodes.new('ShaderNodeMapRange'); fall.clamp = True; fall.location = (-120, 120)
        fall.inputs['From Min'].default_value = 0.12
        fall.inputs['From Max'].default_value = 0.48
        fall.inputs['To Min'].default_value = 1.0
        fall.inputs['To Max'].default_value = 0.0
        noise = nt.nodes.new('ShaderNodeTexNoise'); noise.location = (-300, -120)
        noise.inputs['Scale'].default_value = float(noise_scale)
        noise.inputs['Detail'].default_value = 6.0
        noise.inputs['Roughness'].default_value = 0.58
        ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.clamp = True; ramp.location = (-120, -120)
        ramp.inputs['From Min'].default_value = 0.42
        ramp.inputs['From Max'].default_value = 0.78
        ramp.inputs['To Min'].default_value = 0.0
        ramp.inputs['To Max'].default_value = 1.0
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (50, 20)
        mul2 = nt.nodes.new('ShaderNodeMath'); mul2.operation = 'MULTIPLY'; mul2.location = (50, -120)
        mul2.inputs[1].default_value = float(density)
        nt.links.new(tc.outputs['Generated'], sub.inputs[0])
        nt.links.new(sub.outputs['Vector'], dist.inputs[0])
        nt.links.new(dist.outputs['Value'], fall.inputs['Value'])
        nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
        nt.links.new(noise.outputs['Fac'], ramp.inputs['Value'])
        nt.links.new(fall.outputs['Result'], mul.inputs[0])
        nt.links.new(ramp.outputs['Result'], mul.inputs[1])
        nt.links.new(mul.outputs['Value'], mul2.inputs[0])
        nt.links.new(mul2.outputs['Value'], pv.inputs['Density'])
        pv.inputs['Density Attribute'].default_value = ''
        pv.inputs['Temperature Attribute'].default_value = ''
    else:
        pv.inputs['Density'].default_value = float(density)
        pv.inputs['Density Attribute'].default_value = str(density_attr)
        pv.inputs['Temperature Attribute'].default_value = str(temperature_attr)
    nt.links.new(pv.outputs['Volume'], out.inputs['Volume'])
    mat['openxsi_redshift_shader'] = 'Redshift Volume'
    return mat


def create_procedural_cloud(context, name='RS_Cloud_Volume', size=3.2, location=(0.0, 0.0, 1.4),
                            density=3.2, anisotropy=0.35, blackbody=0.0):
    bpy.ops.mesh.primitive_cube_add(size=float(size), location=location)
    obj = context.active_object
    obj.name = name
    mat = bpy.data.materials.new(name + '_Mat')
    build_volume_shader(mat, density=density, anisotropy=anisotropy,
                        blackbody_intensity=blackbody, procedural_cloud=True)
    obj.data.materials.append(mat)
    obj['openxsi_rs_volume'] = True
    return obj


def import_vdb_volume(context, filepath, density=1.5, anisotropy=0.25, blackbody=0.0):
    res = bpy.ops.object.volume_import(filepath=filepath)
    if res != {'FINISHED'}:
        raise RuntimeError('Failed to import OpenVDB volume')
    obj = context.active_object
    mat = bpy.data.materials.new((obj.name if obj else 'RS_VDB') + '_Mat')
    build_volume_shader(mat, density=density, anisotropy=anisotropy,
                        blackbody_intensity=blackbody, procedural_cloud=False)
    if obj and hasattr(obj.data, 'materials'):
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        obj['openxsi_rs_volume'] = True
    return obj


def set_height_fog(scene, enabled=True, density=0.025, anisotropy=0.45,
                   tint=(0.88, 0.91, 0.96), height=3.0, horizon_blur=2.5):
    """Build or toggle Redshift-style global volumetric scattering with Z height falloff."""
    world = scene.world
    if world is None:
        if not enabled:
            return
        world = bpy.data.worlds.new('World')
        scene.world = world
    world.use_nodes = True
    wt = world.node_tree
    out_w = next((n for n in wt.nodes if n.type == 'OUTPUT_WORLD'), None)
    if out_w is None:
        out_w = wt.nodes.new('ShaderNodeOutputWorld')
        out_w.location = (520, 0)

    for tag in ('Redshift Global Fog', 'RS Fog Position', 'RS Fog SepZ', 'RS Fog Height'):
        old = next((n for n in wt.nodes if n.label == tag), None)
        if old is not None:
            wt.nodes.remove(old)

    if not enabled:
        return None

    geo = wt.nodes.new('ShaderNodeNewGeometry'); geo.label = 'RS Fog Position'; geo.location = (-560, -240)
    sep = wt.nodes.new('ShaderNodeSeparateXYZ'); sep.label = 'RS Fog SepZ'; sep.location = (-360, -240)
    mr = wt.nodes.new('ShaderNodeMapRange'); mr.label = 'RS Fog Height'; mr.clamp = True; mr.location = (-160, -240)
    blur = max(0.05, float(horizon_blur))
    mr.inputs['From Min'].default_value = float(height) - blur
    mr.inputs['From Max'].default_value = float(height) + blur
    mr.inputs['To Min'].default_value = float(density)
    mr.inputs['To Max'].default_value = 0.0
    vol = wt.nodes.new('ShaderNodeVolumeScatter'); vol.label = 'Redshift Global Fog'; vol.location = (120, -220)
    vol.inputs['Color'].default_value = (*tint[:3], 1.0)
    vol.inputs['Anisotropy'].default_value = float(anisotropy)
    wt.links.new(geo.outputs['Position'], sep.inputs['Vector'])
    wt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    wt.links.new(mr.outputs['Result'], vol.inputs['Density'])
    wt.links.new(vol.outputs['Volume'], out_w.inputs['Volume'])
    return vol


def _get_height_fog_state(scene):
    world = scene.world
    if not world or not world.node_tree:
        return False, 0.025, 0.45, 3.0, 2.5
    wt = world.node_tree
    out_w = next((n for n in wt.nodes if n.type == 'OUTPUT_WORLD'), None)
    vol = next((n for n in wt.nodes if n.label == 'Redshift Global Fog'), None)
    mr = next((n for n in wt.nodes if n.label == 'RS Fog Height'), None)
    enabled = bool(out_w and vol and out_w.inputs['Volume'].is_linked and out_w.inputs['Volume'].links[0].from_node == vol)
    if mr and vol:
        fmin = float(mr.inputs['From Min'].default_value)
        fmax = float(mr.inputs['From Max'].default_value)
        dens = float(mr.inputs['To Min'].default_value)
        aniso = float(vol.inputs['Anisotropy'].default_value)
        return enabled, dens, aniso, 0.5 * (fmin + fmax), 0.5 * (fmax - fmin)
    return enabled, 0.025, 0.45, 3.0, 2.5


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


def _draw_volume_ppg():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    import softimage_ppg as ppg

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx, gw = 6, lw - 12
    ix, iw = gx + 8, gw - 16

    p.background('Redshift Volume & Height Fog')
    y = 48
    p.group(gx, y, gw, 114, 'Volume Shader (OpenVDB / Cloud)')
    p.slider(ix, y + 20, iw, 'v_density', 'Density', sess['v_density'], 0.0, 8.0, fmt='{:.2f}', box_x=ix + 116, val_w=44)
    p.slider(ix, y + 43, iw, 'v_aniso', 'Anisotropy', sess['v_aniso'], -0.9, 0.9, fmt='{:.2f}', box_x=ix + 116, val_w=44)
    p.slider(ix, y + 66, iw, 'v_fire', 'Blackbody Fire', sess['v_fire'], 0.0, 5.0, fmt='{:.2f}', box_x=ix + 116, val_w=44)
    bw2 = (iw - 6) * 0.5
    p.button(ix, y + 88, bw2, 20, 'LOAD_VDB', 'Load OpenVDB (.vdb)...')
    p.button(ix + bw2 + 6, y + 88, bw2, 20, 'ADD_CLOUD', 'Create Cloud Domain')
    y += 122

    fog_on = bool(sess['fog_on'])
    p.group(gx, y, gw, 128, 'Global Height Fog (World Scattering)')
    p.checkbox_right(ix, y + 19, iw, 'FOG_ON', 'Enable World Height Fog', fog_on)
    p.slider(ix, y + 42, iw, 'f_density', 'Density (Atten.)', sess['f_density'], 0.0, 0.25, fmt='{:.3f}', box_x=ix + 116, val_w=46, enabled=fog_on)
    p.slider(ix, y + 65, iw, 'f_height', 'Fog Height (Z)', sess['f_height'], -5.0, 20.0, fmt='{:.2f}', box_x=ix + 116, val_w=46, enabled=fog_on)
    p.slider(ix, y + 88, iw, 'f_blur', 'Horizon Blur', sess['f_blur'], 0.1, 15.0, fmt='{:.2f}', box_x=ix + 116, val_w=46, enabled=fog_on)
    p.slider(ix, y + 109, iw, 'f_aniso', 'Anisotropy (Phase)', sess['f_aniso'], -0.9, 0.9, fmt='{:.2f}', box_x=ix + 116, val_w=46, enabled=fog_on)
    y += 136

    p.button(gx, y, gw, 22, 'CLOSE', 'Close')
    if sess.get('error'):
        p.text(10, (p.h / p.s) - 18, str(sess['error'])[:58], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        p.text(10, (p.h / p.s) - 18, str(sess['status'])[:58], size=9.2, color=(0.08, 0.28, 0.10, 1.0))
    HITS[wptr] = p


class OPENXSI_OT_rs_vdb_browse(bpy.types.Operator):
    bl_idname = 'openxsi.rs_vdb_browse'
    bl_label = 'Load OpenVDB Volume'
    bl_options = {'INTERNAL'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.vdb', options={'HIDDEN'})
    win_ptr: bpy.props.StringProperty(options={'HIDDEN'})

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        ptr = int(self.win_ptr) if self.win_ptr else 0
        sess = SESSIONS.get(ptr)
        if sess and self.filepath:
            try:
                obj = import_vdb_volume(context, self.filepath, density=sess['v_density'],
                                        anisotropy=sess['v_aniso'], blackbody=sess['v_fire'])
                sess['status'] = f'Loaded VDB: {obj.name}'
            except (RuntimeError, OSError, ValueError) as err:
                sess['error'] = str(err)
            win = next((w for w in context.window_manager.windows if w.as_pointer() == ptr), None)
            if win and win.screen and win.screen.areas:
                win.screen.areas[0].tag_redraw()
        return {'FINISHED'}


class OPENXSI_OT_rs_volume_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_volume_modal'
    bl_label = 'Redshift Volume PPG Interaction'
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
            MODALS.discard(self.win_ptr)
            SESSIONS.pop(self.win_ptr, None)
            HITS.pop(self.win_ptr, None)
            return {'CANCELLED'}
        area = win.screen.areas[0]

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    sess[key] = vmin + t * (vmax - vmin)
                    if key.startswith('f_'):
                        set_height_fog(context.scene, sess['fog_on'], sess['f_density'], sess['f_aniso'],
                                       height=sess['f_height'], horizon_blur=sess['f_blur'])
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            sess['error'] = ''
            sess['status'] = ''
            if kind == 'CHECK' and key == 'FOG_ON':
                sess['fog_on'] = not bool(sess['fog_on'])
                set_height_fog(context.scene, sess['fog_on'], sess['f_density'], sess['f_aniso'],
                               height=sess['f_height'], horizon_blur=sess['f_blur'])
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                sess[key] = vmin + t * (vmax - vmin)
                if key.startswith('f_'):
                    set_height_fog(context.scene, sess['fog_on'], sess['f_density'], sess['f_aniso'],
                                   height=sess['f_height'], horizon_blur=sess['f_blur'])
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'LOAD_VDB':
                    bpy.ops.openxsi.rs_vdb_browse('INVOKE_DEFAULT', win_ptr=str(self.win_ptr))
                elif key == 'ADD_CLOUD':
                    obj = create_procedural_cloud(context, density=sess['v_density'],
                                                  anisotropy=sess['v_aniso'], blackbody=sess['v_fire'])
                    sess['status'] = f'Created cloud volume: {obj.name}'
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_volume_ppg(context):
    import softimage_ppg as ppg
    fog_on, f_dens, f_aniso, f_h, f_blur = _get_height_fog_state(context.scene)
    full_title = 'Scene_Root : Redshift Volume'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 384, 370)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'v_density': 3.2, 'v_aniso': 0.35, 'v_fire': 0.0,
        'fog_on': fog_on, 'f_density': f_dens, 'f_aniso': f_aniso, 'f_height': f_h, 'f_blur': f_blur,
        'error': '', 'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_volume_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_volume_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_volume_ppg'
    bl_label = 'Redshift Volume & Height Fog'

    def execute(self, context):
        return open_volume_ppg(context)


CLASSES = (OPENXSI_OT_rs_vdb_browse, OPENXSI_OT_rs_volume_modal, OPENXSI_OT_redshift_volume_ppg)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_volume_ppg, (), 'WINDOW', 'POST_PIXEL')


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
