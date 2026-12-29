"""Softimage 2015 SP2 Redshift Options PPG wired to Cycles (Output / Sampling / GI / Volume)
with direct-to-video (.mp4 / .mov) rendering & automatic matte shadow/reflection compositing.
"""
import os
import re
import shutil
import tempfile
from pathlib import Path

import bpy

PPG_FLAG = 'openxsi_rs_options_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(tab, edit_key, edit_buf, error, status, out_mode, out_dir, name_tpl, ...)
HITS = {}       # win_ptr -> Painter
MODALS = set()

OUTPUT_MODES = (
    'Composite Video (.mp4)',
    'ProRes Video (.mov)',
    'MultiLayer EXR (.exr)',
    'Image Sequence (.png)',
)


def default_out_dir():
    try:
        import project_manager as pm
        rp = pm.render_pictures_dir(create=False)
        if rp is not None:
            return str(rp)
    except Exception:
        pass
    blend = bpy.data.filepath
    if blend:
        return str(Path(blend).resolve().parent / 'renders')
    return str(Path(tempfile.gettempdir()) / 'openxsi_renders')


def resolve_filename(tpl, pass_name, framebuffer='Main', frame=1, ext='.png'):
    """Expand Softimage tokens ([Pass], [Framebuffer], [Frame], ####) into a clean filename."""
    s = (tpl or '[Pass].####').strip()
    s = re.sub(r'\[pass\]', pass_name or 'Pass', s, flags=re.I)
    s = re.sub(r'\[framebuffer\]', framebuffer or 'Main', s, flags=re.I)
    if re.search(r'\[frame\]', s, flags=re.I):
        s = re.sub(r'\[frame\]', f'{int(frame):04d}', s, flags=re.I)
    elif '#' in s:
        s = re.sub(r'#+', lambda m: f'{int(frame):0{len(m.group(0))}d}', s, count=1)
    elif ext in {'.png', '.exr'}:
        s = f'{s}.{int(frame):04d}'
    p = Path(s)
    if p.suffix.lower() != ext:
        s = s + ext
    return s


def mode_ext(mode):
    if '.mp4' in mode:
        return '.mp4'
    if '.mov' in mode:
        return '.mov'
    if '.exr' in mode:
        return '.exr'
    return '.png'


def _get_world_fog_node(scene, create=False):
    world = scene.world
    if world is None:
        if not create:
            return None, None
        world = bpy.data.worlds.new('World')
        scene.world = world
    wt = world.node_tree
    if wt is None:
        return None, None
    out_w = next((n for n in wt.nodes if n.type == 'OUTPUT_WORLD'), None)
    if out_w is None:
        if not create:
            return None, None
        out_w = wt.nodes.new('ShaderNodeOutputWorld')
    vol = next((n for n in wt.nodes if n.type == 'VOLUME_SCATTER' and n.label == 'Redshift Global Fog'), None)
    if vol is None and create:
        vol = wt.nodes.new('ShaderNodeVolumeScatter')
        vol.label = 'Redshift Global Fog'
        vol.inputs['Density'].default_value = 0.02
        vol.inputs['Anisotropy'].default_value = 0.4
        vol.inputs['Color'].default_value = (0.88, 0.91, 0.96, 1.0)
    return out_w, vol


def is_fog_enabled(scene):
    out_w, vol = _get_world_fog_node(scene, create=False)
    return bool(out_w and vol and out_w.inputs['Volume'].is_linked and out_w.inputs['Volume'].links[0].from_node == vol)


def set_fog_enabled(scene, enabled):
    out_w, vol = _get_world_fog_node(scene, create=enabled)
    if out_w is None:
        return
    wt = scene.world.node_tree
    for lk in list(out_w.inputs['Volume'].links):
        if vol and lk.from_node == vol:
            wt.links.remove(lk)
    if enabled and vol is not None:
        wt.links.new(vol.outputs['Volume'], out_w.inputs['Volume'])


def _encode_frames_to_video(context, frame_paths, out_video_path, fps, codec='H264'):
    """Use Blender 5.3's native Video Sequencer + FFmpeg to wrap numbered stills into 1 video file."""
    if not frame_paths:
        raise ValueError('No frames available to encode')
    # Render the video from a fresh isolated temporary scene so the user's timeline/VSE stay spotless.
    vid_scene = bpy.data.scenes.new('_OpenXSI_VideoEncode')
    prev_scene = context.window.scene if context.window else context.scene
    try:
        seq = vid_scene.sequence_editor_create()
        first = Path(frame_paths[0])
        img_i = bpy.data.images.load(str(first), check_existing=False)
        w, h = img_i.size[0], img_i.size[1]
        bpy.data.images.remove(img_i)
        strip = seq.strips.new_image(
            name='OpenXSI_Seq',
            filepath=str(first),
            channel=1,
            frame_start=1,
        )
        for fp in frame_paths[1:]:
            strip.elements.append(Path(fp).name)
        vid_scene.frame_start = 1
        vid_scene.frame_end = len(frame_paths)
        vid_scene.render.resolution_x = w
        vid_scene.render.resolution_y = h
        vid_scene.render.resolution_percentage = 100
        vid_scene.render.fps = int(round(fps))
        vid_scene.render.fps_base = 1.0
        vid_scene.render.use_sequencer = True
        vid_scene.render.use_compositing = False
        vid_scene.view_settings.view_transform = 'Raw'
        vid_scene.view_settings.look = 'None'
        img_s = vid_scene.render.image_settings
        if hasattr(img_s, 'media_type'):
            img_s.media_type = 'VIDEO'
        img_s.file_format = 'FFMPEG'
        if codec == 'PRORES':
            vid_scene.render.ffmpeg.format = 'QUICKTIME'
            vid_scene.render.ffmpeg.codec = 'PRORES'
        else:
            vid_scene.render.ffmpeg.format = 'MPEG4'
            vid_scene.render.ffmpeg.codec = 'H264'
            vid_scene.render.ffmpeg.constant_rate_factor = 'HIGH'
        Path(out_video_path).parent.mkdir(parents=True, exist_ok=True)
        vid_scene.render.filepath = str(out_video_path)
        with context.temp_override(scene=vid_scene):
            bpy.ops.render.render(animation=True, scene=vid_scene.name)
        return str(out_video_path)
    finally:
        if context.window and prev_scene is not None:
            context.window.scene = prev_scene
        bpy.data.scenes.remove(vid_scene)


def render_output(context, st, single_frame=False):
    """Render 1 frame, an image sequence (.png/.exr), or a single auto-composited video (.mp4/.mov)."""
    sc = context.scene
    pass_name = context.view_layer.name
    mode = st['out_mode']
    ext = mode_ext(mode)
    out_dir = Path(bpy.path.abspath(st['out_dir']) if st['out_dir'].startswith('//') else st['out_dir'])
    out_dir.mkdir(parents=True, exist_ok=True)
    s_f = sc.frame_current if single_frame else int(st['start'])
    e_f = sc.frame_current if single_frame else int(st['end'])
    step = 1 if single_frame else max(1, int(st['step']))
    if s_f > e_f:
        raise ValueError('Start Frame must be <= End Frame')

    has_matte = bool(st.get('auto_matte')) and any(
        o.type == 'MESH' and not o.hide_render and (o.get('openxsi_rs_matte') or o.get('openxsi_shadow_catcher'))
        for o in sc.objects
    )
    prev_frame = sc.frame_current
    prev_fmt = sc.render.image_settings.file_format
    prev_media = getattr(sc.render.image_settings, 'media_type', None)
    prev_fp = sc.render.filepath
    prev_engine = sc.render.engine
    is_video = (ext in {'.mp4', '.mov'}) and not single_frame

    tmp_dir = Path(tempfile.mkdtemp(prefix='openxsi_vid_')) if is_video else None
    rendered = []
    try:
        sc.render.engine = 'CYCLES'
        if ext == '.exr' and not is_video:
            if prev_media is not None:
                sc.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
            sc.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
        else:
            if prev_media is not None:
                sc.render.image_settings.media_type = 'IMAGE'
            sc.render.image_settings.file_format = 'PNG'

        for f in range(s_f, e_f + 1, step):
            sc.frame_set(f)
            if is_video:
                target = tmp_dir / f'frame_{f:04d}.png'
            else:
                target = out_dir / resolve_filename(st['name_tpl'], pass_name, 'Main', f, '.png' if (single_frame and is_video) else ext)
                if st.get('skip_existing') and target.is_file() and not single_frame:
                    rendered.append(str(target))
                    continue
            if has_matte and ext != '.exr':
                import redshift_matte_ppg as rm
                out_p, *_ = rm.render_matte_composite(context, output_path=str(target), use_roto_bg=True)
                rendered.append(out_p)
            else:
                sc.render.filepath = str(target)
                bpy.ops.render.render(write_still=True)
                rendered.append(str(target))

        if is_video:
            vid_name = resolve_filename(st['name_tpl'].replace('#', '').rstrip('.'), pass_name, 'Main', s_f, ext)
            vid_path = out_dir / vid_name
            fps = float(sc.render.fps) / max(0.001, float(sc.render.fps_base or 1.0))
            codec = 'PRORES' if ext == '.mov' else 'H264'
            final_vid = _encode_frames_to_video(context, rendered, str(vid_path), fps, codec=codec)
            return final_vid, len(rendered)
        return rendered[-1], len(rendered)
    finally:
        sc.frame_set(prev_frame)
        if prev_media is not None and hasattr(sc.render.image_settings, 'media_type'):
            sc.render.image_settings.media_type = prev_media
        sc.render.image_settings.file_format = prev_fmt
        sc.render.filepath = prev_fp
        sc.render.engine = prev_engine
        if tmp_dir is not None and tmp_dir.is_dir():
            shutil.rmtree(tmp_dir, ignore_errors=True)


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


def _commit_edit(sess, sc):
    ek = sess.get('edit_key')
    if not ek:
        return
    buf = (sess.get('edit_buf') or '').strip()
    bounds = sess.pop('edit_bounds', None)
    sess['edit_key'] = None
    sess['edit_buf'] = ''
    if not buf:
        return
    if ek.startswith('SLD:') or ek in {'FOG_DENSITY', 'FOG_ANISO'}:
        try:
            v = float(buf)
            if bounds:
                v = max(bounds[0], min(bounds[1], v))
            _apply_slider(sc, sess, ek, v)
        except (ValueError, TypeError):
            pass
        return
    if ek in {'start', 'end', 'step', 'res_x', 'res_y', 'res_pct'}:
        try:
            v = int(round(float(buf)))
            if ek == 'step':
                v = max(1, min(100, v))
            elif ek in {'res_x', 'res_y'}:
                v = max(16, min(16384, v))
                if ek == 'res_x':
                    sc.render.resolution_x = v
                else:
                    sc.render.resolution_y = v
            elif ek == 'res_pct':
                v = max(1, min(200, v))
                sc.render.resolution_percentage = v
            sess[ek] = v
        except (ValueError, TypeError):
            pass
    elif ek in {'name_tpl', 'out_dir'}:
        sess[ek] = buf or sess.get(ek, '')


_RS_META_KEY = 'openxsi_rs_options_ui'
_RS_DEFAULTS = {
    'prog_enable': False,
    'prog_passes': 1024,
    'prog_fast': 'Region',
    'show_samples': False,
    'no_auto_reduce': False,
    'aov_deep': False,
    'aov_clamp': False,
    'aov_no_imp': False,
    'aov_halo': True,
    'ov_refl': False,
    'ov_refr': False,
    'ov_ao': False,
    'ov_light': False,
    'ov_vol': False,
    'ov_sss_single': False,
    'ov_sss_multi': False,
    'mb_deform': False,
    'mb_tsteps': 2,
    'mb_fdur': 1.0,
    'mb_sstart': 0.25,
    'mb_send': 0.75,
    'mb_eff': 1.0,
    'gamma_out': 'Automatic',
    'gamma_out_val': 1.0,
    'gamma_samp': 'Use Display Gamma',
    'gamma_samp_val': 2.2,
    'gamma_auto_col': False,
}

FILTER_MAP = (('GAUSSIAN', 'Gauss'), ('BOX', 'Box'), ('BLACKMAN_HARRIS', 'Blackman-Harris'))
MB_POS_MAP = (('CENTER', 'Center on Frame'), ('START', 'Start on Frame'), ('END', 'End on Frame'))


def _load_rs_ui(sc):
    d = dict(_RS_DEFAULTS)
    raw = sc.get(_RS_META_KEY)
    if raw:
        try:
            import json
            saved = json.loads(raw)
            if isinstance(saved, dict):
                d.update(saved)
        except (ValueError, TypeError):
            pass
    return d


def _save_rs_ui(sc, d):
    import json
    sc[_RS_META_KEY] = json.dumps(d)


def _draw_rs_options():
    context = bpy.context
    if not context.screen or not context.screen.get(PPG_FLAG):
        return
    if not context.region or context.region.type != 'WINDOW':
        return
    wptr = context.window.as_pointer()
    sess = SESSIONS.get(wptr)
    if not sess:
        return
    import gpu
    import softimage_ppg as ppg

    sc = context.scene
    cy = sc.cycles
    ui = _load_rs_ui(sc)
    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw, lh = p.background('Redshift Options')

    tabs = [
        ('OUT', 'Output'),
        ('OPT', 'Optimizations'),
        ('GI', 'Global Illumination'),
        ('VOL', 'Volume'),
        ('SYS', 'System'),
        ('FILES', 'File / Video'),
    ]
    y0 = p.tabs(46, tabs, sess['tab'])
    tab = sess['tab']

    footer_h = 34.0
    body_top = y0 - 2.0
    body_bot = lh - footer_h
    body_h = max(140.0, body_bot - body_top)
    scroll_max = max(0.0, float(sess.get('content_h', 820.0)) - body_h)
    scroll = max(0.0, min(scroll_max, float(sess.get('scroll', 0.0))))
    sess['scroll'] = scroll
    n_pre_hits = len(p.hits)

    sb_w = 12.0 if scroll_max > 1.0 else 0.0
    gx, gw = 6.0, lw - 12.0 - sb_w
    ix, iw = gx + 8.0, gw - 16.0
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')
    sx = ix + 150.0

    def _sl(yy, skey, slbl, sval, vmin, vmax, fmt='{:.2f}', en=True, bx=None):
        p.slider(ix, yy, iw, skey, slbl, sval, vmin, vmax, fmt=fmt, box_x=(sx if bx is None else bx), val_w=46, enabled=en, editing=(ek == skey), edit_text=eb)

    prev_box = gpu.state.scissor_get() if hasattr(gpu.state, 'scissor_get') else None
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(
        0,
        max(0, int((lh - body_bot) * scale)),
        max(1, int(lw * scale)),
        max(1, int(body_h * scale)),
    )

    y = body_top + 2.0 - scroll
    try:
        if tab == 'OUT':
            # 1. Progressive Rendering
            p.group(gx, y, gw, 82, 'Progressive Rendering')
            p.checkbox_right(ix, y + 16, iw, 'UI:prog_enable', 'Enable', bool(ui['prog_enable']))
            _sl(y + 36, 'SLD:ui_prog_passes', 'Passes', float(ui['prog_passes']), 1.0, 4096.0, fmt='{:.0f}')
            p.choice(ix, y + 58, iw, 'UI_CH:prog_fast', 'Fast Preprocessing', str(ui['prog_fast']), box_x=sx)
            y += 88.0

            # 2. Unified Sampling (wired live to Cycles!)
            p.group(gx, y, gw, 142, 'Unified Sampling')
            _sl(y + 16, 'SLD:adaptive_min_samples', 'Min Samples', float(cy.adaptive_min_samples), 0.0, 256.0, fmt='{:.0f}')
            _sl(y + 37, 'SLD:samples', 'Max Samples', float(cy.samples), 1.0, 4096.0, fmt='{:.0f}')
            _sl(y + 58, 'SLD:adaptive_threshold', 'Adaptive Error Threshold', float(cy.adaptive_threshold), 0.001, 0.2, fmt='{:.3f}')
            p.checkbox_right(ix, y + 79, iw, 'UI:show_samples', 'Show Samples', bool(ui['show_samples']))
            p.checkbox_right(ix, y + 99, iw, 'UI:no_auto_reduce', "Don't Auto-Reduce Other Effects", bool(ui['no_auto_reduce']))
            p.checkbox_right(ix, y + 119, iw, 'CHK:use_animated_seed', 'Randomize Pattern on Each Frame', bool(cy.use_animated_seed))
            y += 148.0

            # 3. Sample Filtering (wired live to Cycles!)
            p.group(gx, y, gw, 104, 'Sample Filtering')
            f_lbl = next((lbl for code, lbl in FILTER_MAP if code == cy.pixel_filter_type), 'Gauss')
            p.choice(ix, y + 16, iw, 'CH:filter_type', 'Filter Type', f_lbl, box_x=sx)
            _sl(y + 39, 'SLD:filter_width', 'Filter Size', float(cy.filter_width), 0.01, 10.0, fmt='{:.2f}')
            _sl(y + 60, 'SLD:sample_clamp_direct', 'Max Subsample Intensity', float(cy.sample_clamp_direct), 0.0, 20.0, fmt='{:.1f}')
            _sl(y + 81, 'SLD:sample_clamp_indirect', 'Max Secondary Ray Intensity', float(cy.sample_clamp_indirect), 0.0, 20.0, fmt='{:.1f}')
            y += 110.0

            # 4. AOV Processing
            p.group(gx, y, gw, 96, 'AOV Processing (Color and AO channels only)')
            p.checkbox_right(ix, y + 16, iw, 'UI:aov_deep', 'Enable Deep Output', bool(ui['aov_deep']))
            p.checkbox_right(ix, y + 36, iw, 'UI:aov_clamp', 'Enable Clamping', bool(ui['aov_clamp']))
            p.checkbox_right(ix, y + 56, iw, 'UI:aov_no_imp', 'Disable Importance-based Optimizations', bool(ui['aov_no_imp']))
            p.checkbox_right(ix, y + 76, iw, 'UI:aov_halo', 'Adjust Raw AOVs To Fix Halo Artifacts', bool(ui['aov_halo']))
            y += 102.0

            # 5. Sampling Overrides
            p.group(gx, y, gw, 156, 'Sampling Overrides')
            for oi, (okey, olbl) in enumerate((
                ('ov_refl', 'Reflection — Override Samples'),
                ('ov_refr', 'Refraction — Override Samples'),
                ('ov_ao', 'AO — Override Samples'),
                ('ov_light', 'Light — Override Samples'),
                ('ov_vol', 'Volume — Override Samples'),
                ('ov_sss_single', 'Single-Scattering — Override Samples'),
                ('ov_sss_multi', 'Sub-Surface Multiple-Scattering'),
            )):
                p.checkbox_right(ix, y + 16 + oi * 19, iw, f'UI:{okey}', olbl, bool(ui[okey]))
            y += 162.0

            # 6. Motion Blur (wired live to Blender Render Motion Blur!)
            mb_en = bool(sc.render.use_motion_blur)
            p.group(gx, y, gw, 168, 'Motion Blur')
            p.checkbox_right(ix, y + 16, iw, 'CHK_R:use_motion_blur', 'Enable', mb_en)
            p.checkbox_right(ix, y + 36, iw, 'UI:mb_deform', 'Enable Deformation Blur', bool(ui['mb_deform']), enabled=mb_en)
            _sl(y + 56, 'SLD:ui_mb_tsteps', 'Transformation Steps', float(ui['mb_tsteps']), 1.0, 16.0, fmt='{:.0f}', en=mb_en)
            _sl(y + 77, 'SLD:mb_shutter', 'Frame Duration', float(sc.render.motion_blur_shutter), 0.0, 2.0, fmt='{:.2f}', en=mb_en)
            _sl(y + 98, 'SLD:ui_mb_sstart', 'Shutter Start', float(ui['mb_sstart']), 0.0, 1.0, fmt='{:.2f}', en=mb_en)
            mb_lbl = next((lbl for code, lbl in MB_POS_MAP if code == sc.render.motion_blur_position), 'Center on Frame')
            p.choice(ix, y + 120, iw, 'CH:mb_pos', 'Shutter Position', mb_lbl, box_x=sx, enabled=mb_en)
            _sl(y + 144, 'SLD:ui_mb_eff', 'Shutter Efficiency', float(ui['mb_eff']), 0.0, 1.0, fmt='{:.2f}', en=mb_en)
            y += 174.0

            # 7. Gamma (Display Gamma wired live to scene.view_settings.gamma!)
            p.group(gx, y, gw, 144, 'Gamma')
            _sl(y + 16, 'SLD:view_gamma', 'Display', float(sc.view_settings.gamma), 0.2, 3.0, fmt='{:.2f}')
            p.choice(ix, y + 38, iw, 'UI_CH:gamma_out', 'File Output', str(ui['gamma_out']), box_x=sx)
            _sl(y + 61, 'SLD:ui_gamma_out_val', 'Output Gamma', float(ui['gamma_out_val']), 0.2, 3.0, fmt='{:.2f}', en=(ui['gamma_out'] == 'Custom'))
            p.choice(ix, y + 83, iw, 'UI_CH:gamma_samp', 'Sampling', str(ui['gamma_samp']), box_x=sx)
            _sl(y + 105, 'SLD:ui_gamma_samp_val', 'Sampling Gamma', float(ui['gamma_samp_val']), 0.2, 3.0, fmt='{:.2f}', en=(ui['gamma_samp'] == 'Custom'))
            p.checkbox_right(ix, y + 125, iw, 'UI:gamma_auto_col', 'Automatically Correct Color Inputs', bool(ui['gamma_auto_col']))
            y += 152.0

        elif tab == 'OPT':
            p.group(gx, y, gw, 128, 'Denoising & Render Optimizations')
            p.checkbox_right(ix, y + 18, iw, 'CHK:use_denoising', 'Enable Denoising', bool(cy.use_denoising))
            p.choice(ix, y + 40, iw, 'CH:denoiser', 'Denoiser', str(getattr(cy, 'denoiser', 'OPTIX')), box_x=sx, enabled=bool(cy.use_denoising))
            p.checkbox_right(ix, y + 64, iw, 'CHK:use_adaptive_sampling', 'Adaptive Sampling', bool(cy.use_adaptive_sampling))
            p.checkbox_right(ix, y + 84, iw, 'CHK_R:use_persistent_data', 'Persistent Data (Cache VRAM)', bool(getattr(sc.render, 'use_persistent_data', False)))
            p.checkbox_right(ix, y + 104, iw, 'CHK_R:film_transparent', 'Transparent Background', bool(sc.render.film_transparent))
            y += 136.0

            p.group(gx, y, gw, 66, 'Caustics')
            p.checkbox_right(ix, y + 18, iw, 'CHK:caustics_reflective', 'Reflective Caustics', bool(cy.caustics_reflective))
            p.checkbox_right(ix, y + 39, iw, 'CHK:caustics_refractive', 'Refractive Caustics', bool(cy.caustics_refractive))
            y += 74.0

        elif tab == 'GI':
            p.group(gx, y, gw, 174, 'Global Illumination (Brute-Force Path Tracing)')
            p.choice(ix, y + 18, iw, 'GI_INFO', 'Primary GI Engine', 'Brute Force (Cycles)', box_x=sx, enabled=False)
            _sl(y + 42, 'SLD:max_bounces', 'Max Bounces', float(cy.max_bounces), 0.0, 32.0, fmt='{:.0f}')
            _sl(y + 66, 'SLD:diffuse_bounces', 'Diffuse Bounces', float(cy.diffuse_bounces), 0.0, 16.0, fmt='{:.0f}')
            _sl(y + 90, 'SLD:glossy_bounces', 'Glossy Bounces', float(cy.glossy_bounces), 0.0, 16.0, fmt='{:.0f}')
            _sl(y + 114, 'SLD:transmission_bounces', 'Transmission Bounces', float(cy.transmission_bounces), 0.0, 16.0, fmt='{:.0f}')
            _sl(y + 138, 'SLD:transparent_max_bounces', 'Transparency Bounces', float(cy.transparent_max_bounces), 0.0, 32.0, fmt='{:.0f}')
            y += 182.0

        elif tab == 'VOL':
            p.group(gx, y, gw, 94, 'Volume Sampling')
            _sl(y + 20, 'SLD:volume_bounces', 'Volume Bounces', float(cy.volume_bounces), 0.0, 16.0, fmt='{:.0f}')
            _sl(y + 44, 'SLD:volume_step_rate', 'Step Rate', float(cy.volume_step_rate), 0.1, 10.0, fmt='{:.2f}')
            _sl(y + 68, 'SLD:volume_max_steps', 'Max Steps', float(cy.volume_max_steps), 16.0, 2048.0, fmt='{:.0f}')
            y += 102.0

            fog_on = is_fog_enabled(sc)
            _, vol = _get_world_fog_node(sc, create=False)
            dens = float(vol.inputs['Density'].default_value) if vol else 0.02
            aniso = float(vol.inputs['Anisotropy'].default_value) if vol else 0.4
            tint = tuple(vol.inputs['Color'].default_value[:3]) if vol else (0.88, 0.91, 0.96)
            p.group(gx, y, gw, 126, 'Global Fog / Volumetric Scattering')
            p.checkbox_right(ix, y + 19, iw, 'FOG_ENABLE', 'Enable World Volume Scattering', fog_on)
            _sl(y + 44, 'FOG_DENSITY', 'Density (Attenuation)', dens, 0.0, 0.5, fmt='{:.3f}', en=fog_on)
            _sl(y + 68, 'FOG_ANISO', 'Anisotropy (Phase)', aniso, -0.9, 0.9, fmt='{:.2f}', en=fog_on)
            p.text(ix, y + 96, 'Tint', size=10.5, color=ppg.COLORS['ink'] if fog_on else ppg.COLORS['disabled'])
            p.dots(ix + 28, sx - 4, y + 104)
            p.border_round(sx, y + 92, 32, 20, (*tint, 1.0), radius=2, border=ppg.COLORS['line'])
            if fog_on:
                p.hits.append(('BTN', 'FOG_TINT', sx, y + 92, sx + 32, y + 112, None))
            p.button(sx + 38, y + 92, iw - (sx - ix) - 38, 20, 'OPEN_VOL_PPG', 'Volume / .vdb...')
            y += 134.0

        elif tab == 'SYS':
            p.group(gx, y, gw, 166, 'Compute Devices & System')
            p.choice(ix, y + 18, iw, 'CH:device', 'Compute Device', str(cy.device), box_x=sx)
            cp = context.preferences.addons.get('cycles')
            backend = cp.preferences.compute_device_type if cp else 'NONE'
            active_devs = [d.name for d in cp.preferences.devices if d.use] if cp else []
            p.text(ix, y + 44, f'Backend: {backend}   Active GPUs: {len(active_devs)}', size=9.8)
            for di, dname in enumerate(active_devs[:3]):
                p.text(ix + 8, y + 60 + di * 15, f'- {dname[:38]}', size=9.4, color=ppg.COLORS['muted'])
            _sl(y + 110, 'SLD:tile_size', 'Tile Size', float(cy.tile_size), 64.0, 4096.0, fmt='{:.0f}')
            p.button(ix, y + 136, iw, 20, 'OPEN_BLENDER_PROPS', 'Open Blender Render Properties...')
            y += 174.0

        else:  # FILES
            p.group(gx, y, gw, 120, 'Output Format')
            p.choice(ix, y + 18, iw, 'OUT_MODE', 'Output Mode', sess['out_mode'], box_x=ix + 106)
            p.text_field(ix, y + 40, iw, 'name_tpl', 'Filename', eb if ek == 'name_tpl' else sess['name_tpl'], box_x=ix + 106, active=(ek == 'name_tpl'))
            d_disp = eb if ek == 'out_dir' else (('...' + sess['out_dir'][-22:]) if len(sess['out_dir']) > 25 else sess['out_dir'])
            p.text_field(ix, y + 62, iw - 28, 'out_dir', 'Output Dir', d_disp, box_x=ix + 106, active=(ek == 'out_dir'))
            p.button(ix + iw - 24, y + 62, 24, 18, 'BROWSE_OUT', '...')
            ext = mode_ext(sess['out_mode'])
            sample_name = resolve_filename(
                sess['name_tpl'].replace('#', '').rstrip('.') if ext in {'.mp4', '.mov'} else sess['name_tpl'],
                context.view_layer.name, 'Main', sess['start'], ext,
            )
            p.text(ix, y + 86, f'Resolved: {sample_name[:42]}', size=9.4, color=ppg.COLORS['muted'])
            p.text(ix, y + 101, 'Tokens: [Pass]  [Framebuffer]  [Frame]  ####', size=9.0, color=ppg.COLORS['muted'])
            y += 128.0

            p.group(gx, y, gw, 142, 'Frame Range & Resolution')
            bw3 = (iw - 12) / 3.0
            p.text_field(ix, y + 18, bw3, 'start', 'Start', eb if ek == 'start' else str(sess['start']), box_x=ix + 40, active=(ek == 'start'))
            p.text_field(ix + bw3 + 6, y + 18, bw3, 'end', 'End', eb if ek == 'end' else str(sess['end']), box_x=ix + bw3 + 42, active=(ek == 'end'))
            p.text_field(ix + 2 * (bw3 + 6), y + 18, bw3, 'step', 'Step', eb if ek == 'step' else str(sess['step']), box_x=ix + 2 * (bw3 + 6) + 38, active=(ek == 'step'))
            p.text_field(ix, y + 42, bw3, 'res_x', 'W', eb if ek == 'res_x' else str(sc.render.resolution_x), box_x=ix + 24, active=(ek == 'res_x'))
            p.text_field(ix + bw3 + 6, y + 42, bw3, 'res_y', 'H', eb if ek == 'res_y' else str(sc.render.resolution_y), box_x=ix + bw3 + 28, active=(ek == 'res_y'))
            p.text_field(ix + 2 * (bw3 + 6), y + 42, bw3, 'res_pct', '%', eb if ek == 'res_pct' else str(sc.render.resolution_percentage), box_x=ix + 2 * (bw3 + 6) + 24, active=(ek == 'res_pct'))
            p.checkbox_right(ix, y + 69, iw, 'AUTO_MATTE', 'Auto-Composite Matte Shadow + Reflection', bool(sess['auto_matte']))
            p.checkbox_right(ix, y + 90, iw, 'SKIP_EXIST', 'Skip Existing Frames (Sequence)', bool(sess['skip_existing']), enabled=(ext in {'.png', '.exr'}))
            y += 150.0

            bw2 = (gw - 8) * 0.5
            p.button(gx, y, bw2, 22, 'RENDER_FRAME', 'Render Current Frame')
            p.button(gx + bw2 + 8, y, bw2, 22, 'RENDER_SEQ', 'Render Sequence / Video')
            y += 30.0
    finally:
        if prev_box is not None:
            gpu.state.scissor_set(*prev_box)
        gpu.state.scissor_test_set(False)

    # Clamp scrolled hits
    kept = p.hits[:n_pre_hits]
    for kind, key, x0, y0, x1, y1, meta in p.hits[n_pre_hits:]:
        cy0 = max(body_top, y0)
        cy1 = min(body_bot, y1)
        if cy1 > cy0 + 1.0:
            kept.append((kind, key, x0, cy0, x1, cy1, meta))
    p.hits = kept

    sess['content_h'] = (y + scroll) - body_top + 8.0

    # Scrollbar
    if scroll_max > 1.0:
        sb_x = lw - 11.0
        p.box(sb_x, body_top, 9, body_h, ppg.COLORS['slider_track'])
        thumb_h = max(24.0, body_h * (body_h / max(1.0, sess['content_h'])))
        thumb_y = body_top + (scroll / scroll_max) * (body_h - thumb_h)
        p.border_round(sb_x + 1, thumb_y, 7, thumb_h, ppg.COLORS['btn'], radius=2, border=ppg.COLORS['line'])
        p.hits.append(('SCROLLBAR', 'SB', sb_x - 2, body_top, lw, body_top + body_h, (body_top, body_h, thumb_y, thumb_h, scroll_max)))

    # Fixed footer bar
    fy = lh - footer_h
    p.box(0, fy, lw, footer_h, ppg.COLORS['toolbar'])
    p.box(0, fy, lw, 1, ppg.COLORS['rule'])
    bw_sh = (lw - 20.0) * 0.5
    p.button(6, fy + 6, bw_sh, 21, 'OPEN_SHADERS', 'Shaders & Presets...')
    p.button(6 + bw_sh + 8, fy + 6, bw_sh, 21, 'CLOSE', 'Close')
    if sess.get('error'):
        p.text(8, fy - 15, str(sess['error'])[:54], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        p.text(8, fy - 15, str(sess['status'])[:54], size=9.2, color=(0.08, 0.28, 0.10, 1.0))
    HITS[wptr] = p


def _apply_slider(sc, sess, key, val):
    cy = sc.cycles
    if key == 'FOG_DENSITY':
        _, vol = _get_world_fog_node(sc, create=True)
        if vol:
            vol.inputs['Density'].default_value = float(val)
    elif key == 'FOG_ANISO':
        _, vol = _get_world_fog_node(sc, create=True)
        if vol:
            vol.inputs['Anisotropy'].default_value = float(val)
    elif key == 'SLD:mb_shutter':
        sc.render.motion_blur_shutter = max(0.0, min(2.0, float(val)))
    elif key == 'SLD:view_gamma':
        sc.view_settings.gamma = max(0.2, min(3.0, float(val)))
    elif key.startswith('SLD:ui_'):
        uk = key[7:]
        ui = _load_rs_ui(sc)
        ui[uk] = int(round(val)) if uk in {'prog_passes', 'mb_tsteps'} else round(float(val), 3)
        _save_rs_ui(sc, ui)
    elif key.startswith('SLD:'):
        pk = key[4:]
        if pk in {'samples', 'adaptive_min_samples', 'tile_size', 'max_bounces', 'diffuse_bounces', 'glossy_bounces', 'transmission_bounces', 'transparent_max_bounces', 'volume_bounces', 'volume_max_steps'}:
            setattr(cy, pk, max(0, int(round(val))))
        else:
            setattr(cy, pk, float(val))
    try:
        __import__('render_preview').notify_scene_changed(sc)
    except Exception:
        pass


class OPENXSI_OT_rs_options_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_options_modal'
    bl_label = 'Redshift Options Interaction'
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
        sc = context.scene
        if not self.drag:
            import softimage_ppg as ppg
            ppg.update_pointer_state(self.win_ptr, area, HITS.get(self.win_ptr), event, same_window=(context.window == win))
        if context.window != win:
            return {'PASS_THROUGH'}

        if self.drag:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    if key == '__SCROLL__':
                        ly = (p.h - event.mouse_region_y) / p.s
                        t = max(0.0, min(1.0, (ly - vmin - x0) / max(1.0, x1)))
                        sess['scroll'] = t * vmax
                    else:
                        t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                        _apply_slider(sc, sess, key, vmin + t * (vmax - vmin))
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.value == 'PRESS':
            delta = -36.0 if event.type == 'WHEELUPMOUSE' else 36.0
            sess['scroll'] = max(0.0, float(sess.get('scroll', 0.0)) + delta)
            area.tag_redraw()
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_edit(sess, sc)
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

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = HITS.get(self.win_ptr)
            hit = p.hit_test(event.mouse_region_x, event.mouse_region_y) if p else None
            if not hit:
                if sess.get('edit_key'):
                    _commit_edit(sess, sc)
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'TEXT' and key == sess['edit_key']):
                _commit_edit(sess, sc)
            sess['error'] = ''
            sess['status'] = ''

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
                self.drag = ('__SCROLL__', c_top, track_span, grab_off, m_scr)
                area.tag_redraw()
                return {'RUNNING_MODAL'}
            if kind == 'TAB':
                sess['tab'] = key
                sess['scroll'] = 0.0
            elif kind == 'TEXT':
                sess['edit_key'] = key
                if key == 'res_x':
                    sess['edit_buf'] = str(sc.render.resolution_x)
                elif key == 'res_y':
                    sess['edit_buf'] = str(sc.render.resolution_y)
                elif key == 'res_pct':
                    sess['edit_buf'] = str(sc.render.resolution_percentage)
                else:
                    sess['edit_buf'] = str(sess.get(key, ''))
            elif kind == 'SLIDER_VAL':
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER':
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                _apply_slider(sc, sess, key, vmin + t * (vmax - vmin))
                self.drag = (key, x0, x1, vmin, vmax)
            elif kind == 'CHECK':
                if key == 'AUTO_MATTE':
                    sess['auto_matte'] = not bool(sess['auto_matte'])
                elif key == 'SKIP_EXIST':
                    sess['skip_existing'] = not bool(sess['skip_existing'])
                elif key == 'FOG_ENABLE':
                    set_fog_enabled(sc, not is_fog_enabled(sc))
                elif key.startswith('CHK_R:'):
                    rk = key[6:]
                    setattr(sc.render, rk, not bool(getattr(sc.render, rk)))
                elif key.startswith('UI:'):
                    uk = key[3:]
                    ui = _load_rs_ui(sc)
                    ui[uk] = not bool(ui.get(uk, False))
                    _save_rs_ui(sc, ui)
                elif key.startswith('CHK:'):
                    pk = key[4:]
                    setattr(sc.cycles, pk, not bool(getattr(sc.cycles, pk)))
            elif kind == 'CHOICE':
                if key == 'OUT_MODE':
                    cur = sess['out_mode']
                    sess['out_mode'] = OUTPUT_MODES[(OUTPUT_MODES.index(cur) + 1) % len(OUTPUT_MODES)]
                elif key == 'CH:device':
                    sc.cycles.device = 'GPU' if sc.cycles.device == 'CPU' else 'CPU'
                elif key == 'CH:denoiser':
                    sc.cycles.denoiser = 'OPENIMAGEDENOISE' if sc.cycles.denoiser == 'OPTIX' else 'OPTIX'
                elif key == 'CH:filter_type':
                    codes = [c for c, _ in FILTER_MAP]
                    cur = sc.cycles.pixel_filter_type if sc.cycles.pixel_filter_type in codes else 'GAUSSIAN'
                    sc.cycles.pixel_filter_type = codes[(codes.index(cur) + 1) % len(codes)]
                elif key == 'CH:mb_pos':
                    codes = [c for c, _ in MB_POS_MAP]
                    cur = sc.render.motion_blur_position if sc.render.motion_blur_position in codes else 'CENTER'
                    sc.render.motion_blur_position = codes[(codes.index(cur) + 1) % len(codes)]
                elif key.startswith('UI_CH:'):
                    uk = key[6:]
                    opts = {
                        'prog_fast': ('Region', 'Always', 'Never'),
                        'gamma_out': ('Automatic', 'Linear', 'sRGB', 'Custom'),
                        'gamma_samp': ('Use Display Gamma', 'Custom'),
                    }.get(uk, ())
                    if opts:
                        ui = _load_rs_ui(sc)
                        cur = ui.get(uk, opts[0])
                        ui[uk] = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
                        _save_rs_ui(sc, ui)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'OPEN_BLENDER_PROPS':
                    import pass_manager as pm
                    new = pm.editor_window(context)
                    if new:
                        a0 = new.screen.areas[0]
                        a0.type = 'PROPERTIES'
                        a0.spaces.active.context = 'RENDER'
                if key == 'OPEN_SHADERS':
                    __import__('redshift_shaders').open_shader_ppg(context)
                elif key == 'OPEN_VOL_PPG':
                    __import__('redshift_volumes').open_volume_ppg(context)
                if key == 'BROWSE_OUT':
                    bpy.ops.openxsi.rs_opt_browse('INVOKE_DEFAULT', win_ptr=str(self.win_ptr))
                elif key == 'FOG_TINT':
                    _, vol = _get_world_fog_node(sc, create=True)
                    if vol:
                        presets = [(0.88, 0.91, 0.96), (1.0, 0.88, 0.72), (0.76, 0.86, 0.96), (0.68, 0.92, 0.90)]
                        cur = tuple(round(float(x), 2) for x in vol.inputs['Color'].default_value[:3])
                        nxt = presets[(presets.index(cur) + 1) % len(presets)] if cur in presets else presets[1]
                        vol.inputs['Color'].default_value = (*nxt, 1.0)
                elif key in {'RENDER_FRAME', 'RENDER_SEQ'}:
                    try:
                        out_p, n_f = render_output(context, sess, single_frame=(key == 'RENDER_FRAME'))
                        sess['status'] = f'Saved ({n_f}f): {Path(out_p).name}'
                    except (ValueError, RuntimeError, OSError) as err:
                        sess['error'] = str(err)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


class OPENXSI_OT_rs_opt_browse(bpy.types.Operator):
    bl_idname = 'openxsi.rs_opt_browse'
    bl_label = 'Choose Output Directory'
    bl_options = {'INTERNAL'}

    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    win_ptr: bpy.props.StringProperty(options={'HIDDEN'})

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        ptr = int(self.win_ptr) if self.win_ptr else 0
        sess = SESSIONS.get(ptr)
        if sess and self.directory:
            sess['out_dir'] = self.directory.rstrip('\\/')
            win = next((w for w in context.window_manager.windows if w.as_pointer() == ptr), None)
            if win and win.screen and win.screen.areas:
                win.screen.areas[0].tag_redraw()
        return {'FINISHED'}


def open_rs_options(context, tab='OUT'):
    import softimage_ppg as ppg
    sc = context.scene
    full_title = 'Passes : Redshift Options (Pass, Renderer)'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 388, 720)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {
        'tab': tab,
        'scroll': 0.0,
        'content_h': 880.0,
        'out_mode': OUTPUT_MODES[0],
        'out_dir': default_out_dir(),
        'name_tpl': '[Pass].####',
        'start': int(sc.frame_start),
        'end': int(sc.frame_end),
        'step': 1,
        'auto_matte': True,
        'skip_existing': False,
        'edit_key': None,
        'edit_buf': '',
        'error': '',
        'status': '',
    }
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_options_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_options_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_options_ppg'
    bl_label = 'Redshift Options'

    def execute(self, context):
        return open_rs_options(context)


class OPENXSI_OT_delete_unused_images(bpy.types.Operator):
    bl_idname = 'openxsi.delete_unused_images'
    bl_label = 'Delete Unused Image Sources'
    bl_options = {'REGISTER', 'UNDO'}

    include_clips: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        removed = 0
        protected = {'Render Result', 'Viewer Node'}
        for img in list(bpy.data.images):
            if img.name in protected or img.name.startswith(('OpenXSI ', '_')):
                continue
            if img.users == 0:
                bpy.data.images.remove(img)
                removed += 1
            elif self.include_clips and img.use_fake_user and img.users == 1:
                img.use_fake_user = False
                bpy.data.images.remove(img)
                removed += 1
        label = 'image sources and clips' if self.include_clips else 'image sources'
        self.report({'INFO'}, f'Deleted {removed} unused {label}')
        return {'FINISHED'}


CLASSES = (
    OPENXSI_OT_rs_options_modal,
    OPENXSI_OT_rs_opt_browse,
    OPENXSI_OT_redshift_options_ppg,
    OPENXSI_OT_delete_unused_images,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_rs_options, (), 'WINDOW', 'POST_PIXEL')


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
