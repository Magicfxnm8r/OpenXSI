"""Softimage 2015 SP2 Redshift_Matte_Parameters PPG + 1-click Cycles Matte Shadow/Reflection Composite."""
import json
import os
import tempfile
from pathlib import Path

import bpy
import numpy as np

PPG_FLAG = 'openxsi_rs_matte_ppg_window'
DRAW_HANDLE = None
SESSIONS = {}   # win_ptr -> dict(obj_name, title, error, status)
HITS = {}       # win_ptr -> Painter
MODALS = set()

DEFAULT_MATTE = {
    'MatteEnable': True,
    'MatteShowBackground': False,
    'MatteApplyToSecondaryRays': True,
    'MatteAffectedByMatteLights': False,
    'MatteIncludeInPuzzleMatte': False,
    'MatteAlpha': 1.0,
    'MatteReflectionScale': 1.0,
    'MatteRefractionScale': 0.0,
    'MatteDiffuseScale': 0.0,
    'MatteShadowEnable': True,
    'MatteReceiveShadowsFromMattes': True,
    'MatteShadowAffectsAlpha': False,
    'MatteShadowColor_R': 0.0,
    'MatteShadowColor_G': 0.0,
    'MatteShadowColor_B': 0.0,
    'MatteShadowTransparency': 0.3,
    'NoSelfShadow': False,
}


def get_matte(obj):
    raw = obj.get('openxsi_rs_matte') if obj else None
    data = dict(DEFAULT_MATTE)
    if raw:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                data.update(loaded)
        except (ValueError, TypeError):
            pass
    return data


def save_matte(scene, obj, params):
    if obj is None or obj.type != 'MESH':
        return
    obj['openxsi_rs_matte'] = json.dumps(params, sort_keys=True)
    matte_on = bool(params.get('MatteEnable', False))
    shadow_on = bool(params.get('MatteShadowEnable', False))
    refl_scale = float(params.get('MatteReflectionScale', 0.0))
    sh_transp = float(params.get('MatteShadowTransparency', 0.0))
    obj['openxsi_rs_matte_reflection_scale'] = refl_scale
    obj['openxsi_rs_matte_shadow_transparency'] = sh_transp
    obj['openxsi_rs_matte_needs_refl_pass'] = bool(matte_on and refl_scale > 0.0)
    if hasattr(obj, 'is_shadow_catcher'):
        obj.is_shadow_catcher = bool(matte_on and shadow_on)
    obj['openxsi_shadow_catcher'] = bool(matte_on and shadow_on)
    for vl in scene.view_layers:
        if hasattr(vl, 'cycles') and hasattr(vl.cycles, 'use_pass_shadow_catcher'):
            vl.cycles.use_pass_shadow_catcher = False
        # Match Redshift default Max Subsample Intensity (16.0) when unclamped so intense lights don't produce single-pixel fireflies
        if hasattr(scene.cycles, 'sample_clamp_direct') and float(scene.cycles.sample_clamp_direct) <= 0.0:
            scene.cycles.sample_clamp_direct = 16.0
    try:
        __import__('render_preview').notify_scene_changed(scene)
    except Exception:
        pass


def _srgb_to_linear(arr):
    arr = np.clip(arr, 0.0, 1.0)
    return np.where(arr <= 0.04045, arr / 12.92, np.power((arr + 0.055) / 1.055, 2.4))


def _linear_to_srgb(arr):
    arr = np.clip(arr, 0.0, 1.0)
    return np.where(arr <= 0.0031308, arr * 12.92, 1.055 * np.power(arr, 1.0 / 2.4) - 0.055)


def _extract_refl_settings(obj):
    """Read reflection roughness, color, weight, and custom Fresnel curve from object's Redshift shader metadata."""
    rough = 0.085
    weight = 0.824
    color = (1.0, 1.0, 1.0)
    use_ior = False
    f0, f90, fcurve = 0.468, 1.0, 5.0
    for slot in obj.material_slots:
        mat = slot.material
        if not mat:
            continue
        raw = mat.get('openxsi_source_shader_graph')
        if raw:
            try:
                entry = json.loads(raw)
                nodes = entry.get('nodes', {})
                root = nodes.get(entry.get('root', ''), {})
                surf = nodes.get(root.get('links', {}).get('surface', ''), {})
                p = surf.get('parameters', {})
                weight = float(p.get('reflectivity', weight))
                rough = max(0.0, min(1.0, 1.0 - float(p.get('refl_gloss', 1.0 - rough))))
                rc = p.get('refl_color')
                if isinstance(rc, (list, tuple)) and len(rc) >= 3:
                    color = tuple(float(x) for x in rc[:3])
                use_ior = bool(p.get('brdf_fresnel', False))
                f0 = float(p.get('brdf_0_degree_refl', f0))
                f90 = float(p.get('brdf_90_degree_refl', f90))
                fcurve = float(p.get('brdf_curve', fcurve))
                break
            except (ValueError, TypeError, KeyError):
                pass
        if mat.node_tree:
            bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf:
                if not bsdf.inputs['Roughness'].is_linked:
                    rough = float(bsdf.inputs['Roughness'].default_value)
                st = bsdf.inputs.get('Specular Tint')
                if st is not None and not st.is_linked:
                    color = tuple(float(x) for x in st.default_value[:3])
    return dict(rough=rough, weight=weight, color=color, use_ior=use_ior, f0=f0, f90=f90, fcurve=fcurve)


def _find_camera_bg_image(scene):
    cam = scene.camera
    if cam and cam.type == 'CAMERA' and cam.data.show_background_images:
        for bg in cam.data.background_images:
            if bg.show_background_image and bg.image is not None:
                return bg.image
    # Fallback: Redshift_Environment Back-Plate (tex1 when backPlateEnabled=True)
    w = scene.world
    if w and w.get('openxsi_native_environment'):
        try:
            em = json.loads(w['openxsi_native_environment'])
            ep = em.get('parameters', {})
            if ep.get('backPlateEnabled'):
                bp_key = (em.get('links') or {}).get('tex1') or ''
                if bp_key:
                    stem = bp_key.split('.')[-1].lower()
                    for im in bpy.data.images:
                        if im.size[0] > 0 and stem.startswith(Path(im.name).stem.lower()):
                            return im
        except (ValueError, TypeError):
            pass
    return None


def has_active_matte(scene):
    """Return True if any visible mesh in the scene has Redshift Matte Options enabled."""
    for o in scene.objects:
        if o.type == 'MESH' and not o.hide_render and (o.get('openxsi_rs_matte') or o.get('openxsi_shadow_catcher')):
            if get_matte(o).get('MatteEnable', True):
                return True
    return False


def render_matte_composite(context, output_path=None, use_roto_bg=True, samples=None, progress_cb=None, stage_preview_path=None):
    """Render full Redshift Matte Options composite:
    - Matte Enable, Show Background, Apply To Secondary Rays, Affected By Matte Lights, Alpha
    - Reflection Scale, Refraction Scale, Diffuse Scale (indirect GI + Matte Shadow Illuminators)
    - Shadow Enable, Receive Shadows From Mattes, Affects Alpha, Color, Transparency
    """
    def _prog(msg):
        if progress_cb is not None:
            try:
                progress_cb(msg)
            except Exception:
                pass

    def _crop_bg_for_border(bg_image, target_w, target_h):
        """Return sRGB (target_h, target_w, 3) background plate aligned cleanly even when use_crop_to_border=True."""
        r = context.scene.render
        full_w = max(1, int(round(r.resolution_x * r.resolution_percentage / 100.0)))
        full_h = max(1, int(round(r.resolution_y * r.resolution_percentage / 100.0)))
        tb = bg_image.copy()
        tb.colorspace_settings.name = 'Non-Color'
        try:
            if r.use_border and r.use_crop_to_border and (target_w < full_w or target_h < full_h):
                if tb.size[0] != full_w or tb.size[1] != full_h:
                    tb.scale(full_w, full_h)
                full_arr = np.array(tb.pixels[:], dtype=np.float32).reshape(full_h, full_w, 4)[:, :, :3]
                x0 = max(0, min(full_w - target_w, int(round(r.border_min_x * full_w))))
                y0 = max(0, min(full_h - target_h, int(round(r.border_min_y * full_h))))
                return full_arr[y0:y0 + target_h, x0:x0 + target_w, :].copy()
            if tb.size[0] != target_w or tb.size[1] != target_h:
                tb.scale(target_w, target_h)
            return np.array(tb.pixels[:], dtype=np.float32).reshape(target_h, target_w, 4)[:, :, :3].copy()
        finally:
            bpy.data.images.remove(tb)

    def _emit_stage_preview(beauty_path, bg_image, shadow_path=None, sh_transp=0.3):
        """Write an instant intermediate preview (Beauty or Beauty+Shadows over plate) while later passes run."""
        if not stage_preview_path or not beauty_path.is_file():
            return
        try:
            b_im = bpy.data.images.load(str(beauty_path), check_existing=False)
            b_im.colorspace_settings.name = 'Non-Color'
            sw, sh = b_im.size[0], b_im.size[1]
            ba = np.array(b_im.pixels[:], dtype=np.float32).reshape(sh, sw, 4)
            bpy.data.images.remove(b_im)
            fg_l = _srgb_to_linear(ba[:, :, :3])
            fg_a = np.clip(ba[:, :, 3:4], 0.0, 1.0)
            if bg_image is not None:
                bg_l = _srgb_to_linear(_crop_bg_for_border(bg_image, sw, sh))
            else:
                bg_l = np.zeros((sh, sw, 3), dtype=np.float32)
            if shadow_path is not None and shadow_path.is_file():
                s_im = bpy.data.images.load(str(shadow_path), check_existing=False)
                s_im.colorspace_settings.name = 'Non-Color'
                sa = np.clip(np.array(s_im.pixels[:], dtype=np.float32).reshape(sh, sw, 4)[:, :, 3:4], 0.0, 1.0)
                bpy.data.images.remove(s_im)
                bg_l = bg_l * (1.0 - sa * (1.0 - sh_transp))
            comp_l = fg_l * fg_a + bg_l * (1.0 - fg_a)
            rgba = np.empty((sh, sw, 4), dtype=np.float32)
            rgba[:, :, :3] = _linear_to_srgb(comp_l)
            rgba[:, :, 3:4] = 1.0
            sp_p = Path(stage_preview_path)
            sp_tmp = sp_p.with_suffix('.tmp.png')
            im_out = bpy.data.images.new('_OpenXSI_StagePrev', width=sw, height=sh, alpha=True)
            im_out.colorspace_settings.name = 'Non-Color'
            im_out.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).ravel())
            im_out.filepath_raw = str(sp_tmp)
            im_out.file_format = 'PNG'
            im_out.save()
            bpy.data.images.remove(im_out)
            if sp_tmp.is_file():
                sp_tmp.replace(sp_p)
        except Exception:
            pass
    scene = context.scene
    matte_objs = [
        o for o in scene.objects
        if o.type == 'MESH' and not o.hide_render
        and (o.get('openxsi_rs_matte') or o.get('openxsi_shadow_catcher'))
    ]
    if not matte_objs:
        raise ValueError('No visible Redshift Matte / Shadow Catcher mesh found in scene')

    active_mattes = []
    for o in matte_objs:
        mp = get_matte(o)
        if mp.get('MatteEnable', True):
            active_mattes.append((o, mp))
    if not active_mattes:
        raise ValueError('No enabled Redshift Matte objects found (enable Matte > Enable)')

    tmp_dir = Path(tempfile.mkdtemp(prefix='openxsi_matte_'))
    p_beauty = tmp_dir / 'pass_beauty.png'
    p_shadow = tmp_dir / 'pass_shadow.png'
    p_ao = tmp_dir / 'pass_contact_ao.png'
    p_refl = tmp_dir / 'pass_glossy_refl.png'
    p_rmask = tmp_dir / 'pass_refl_mask.png'
    p_diff = tmp_dir / 'pass_diffuse_gi.png'
    p_refr = tmp_dir / 'pass_refract.png'
    out_file = Path(output_path) if output_path else (tmp_dir / 'matte_composite.png')

    # Save scene settings to restore cleanly in finally.
    prev_engine = scene.render.engine
    prev_transp = scene.render.film_transparent
    prev_fmt = scene.render.image_settings.file_format
    prev_cmode = scene.render.image_settings.color_mode
    prev_fp = scene.render.filepath
    prev_samples = scene.cycles.samples
    prev_clamp_dir = getattr(scene.cycles, 'sample_clamp_direct', 0.0)
    prev_persist = getattr(scene.render, 'use_persistent_data', False)
    prev_denoise = getattr(scene.cycles, 'use_denoising', True)
    prev_denoiser = getattr(scene.cycles, 'denoiser', 'OPTIX')
    prev_bounces = (
        scene.cycles.max_bounces,
        scene.cycles.diffuse_bounces,
        scene.cycles.glossy_bounces,
        scene.cycles.transmission_bounces,
    )
    prev_world = scene.world
    prev_vt = scene.view_settings.view_transform
    prev_look = scene.view_settings.look
    prev_sc_pass = [(vl, vl.cycles.use_pass_shadow_catcher) for vl in scene.view_layers if hasattr(vl, 'cycles')]
    prev_cam_vis = {o.name: o.visible_camera for o in scene.objects if o.type == 'MESH'}
    prev_sh_vis = {o.name: o.visible_shadow for o in scene.objects if o.type == 'MESH'}
    prev_hide_r = {o.name: o.hide_render for o in scene.objects if o.type in {'MESH', 'LIGHT'}}
    prev_is_sc = {o.name: o.is_shadow_catcher for o, _ in active_mattes}
    prev_matte_slots = []
    temp_objs = []
    temp_mats = []
    temp_worlds = []

    try:
        scene.render.engine = 'CYCLES'
        try:
            __import__('render_preview').ensure_cycles_gpu(scene)
        except Exception:
            pass
        if hasattr(scene.render, 'use_persistent_data'):
            scene.render.use_persistent_data = True
        if samples is not None:
            scene.cycles.samples = max(1, int(samples))
        scene.render.film_transparent = True
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGBA'
        # Use Standard view transform for accurate linear <-> sRGB compositing over the back-plate.
        try:
            scene.view_settings.view_transform = 'Standard'
            scene.view_settings.look = 'None'
        except (TypeError, ValueError):
            pass
        for vl, _ in prev_sc_pass:
            vl.cycles.use_pass_shadow_catcher = False
        # Match Redshift default Max Subsample Intensity (16.0) when unclamped so intense lights don't produce single-pixel fireflies
        if hasattr(scene.cycles, 'sample_clamp_direct') and float(scene.cycles.sample_clamp_direct) <= 0.0:
            scene.cycles.sample_clamp_direct = 16.0

        # Read Redshift_Environment GI Affects Matte Objects flag (default False when Redshift_Environment is present)
        gi_affects_matte = False
        if prev_world and prev_world.get('openxsi_native_environment'):
            try:
                em = json.loads(prev_world['openxsi_native_environment'])
                gi_affects_matte = bool(em.get('parameters', {}).get('giAffectsMatteShadow', False))
            except (ValueError, TypeError):
                gi_affects_matte = False

        matte_set = {o for o, _ in active_mattes}
        need_shadow = any(bool(mp.get('MatteShadowEnable', True)) for _, mp in active_mattes)
        need_refl = any(float(mp.get('MatteReflectionScale', 0.0)) > 1e-4 for _, mp in active_mattes)
        need_diff = any(float(mp.get('MatteDiffuseScale', 0.0)) > 1e-4 for _, mp in active_mattes)
        need_refr = any(float(mp.get('MatteRefractionScale', 0.0)) > 1e-4 for _, mp in active_mattes)
        show_bg_any = any(bool(mp.get('MatteShowBackground', True)) for _, mp in active_mattes)
        affects_alpha_any = any(bool(mp.get('MatteShadowAffectsAlpha', False)) for _, mp in active_mattes)
        affected_by_matte_lights = any(bool(mp.get('MatteAffectedByMatteLights', False)) for _, mp in active_mattes)

        sh_transp_avg = 0.0
        matte_alpha_avg = 0.0
        sh_color_avg = [0.0, 0.0, 0.0]
        for _o, mp in active_mattes:
            st_v = max(0.0, min(1.0, float(mp.get('MatteShadowTransparency', 0.3))))
            sh_transp_avg += st_v
            matte_alpha_avg += max(0.0, min(1.0, float(mp.get('MatteAlpha', 1.0))))
            sh_color_avg[0] += float(mp.get('MatteShadowColor_R', 0.0))
            sh_color_avg[1] += float(mp.get('MatteShadowColor_G', 0.0))
            sh_color_avg[2] += float(mp.get('MatteShadowColor_B', 0.0))
        n_m = float(len(active_mattes))
        sh_transp_avg /= n_m
        matte_alpha_avg /= n_m
        sh_color_avg = [c / n_m for c in sh_color_avg]

        def _is_matte_illuminator(light_obj):
            return bool(light_obj.get('openxsi_rs_matte_illuminator') or (light_obj.data and light_obj.data.get('openxsi_rs_matte_illuminator')))

        # Sample mean countertop back-plate color so Pass B illuminates CG undersides with natural upward granite GI bounce.
        bg_bounce_lin = (0.28, 0.24, 0.22)
        bg_probe = _find_camera_bg_image(scene) if (use_roto_bg and show_bg_any) else None
        if bg_probe is not None and bg_probe.size[0] > 0 and bg_probe.size[1] > 0:
            try:
                tmp_p = bg_probe.copy()
                tmp_p.colorspace_settings.name = 'Non-Color'
                tmp_p.scale(32, 18)
                pbuf = _srgb_to_linear(np.array(tmp_p.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3])
                bpy.data.images.remove(tmp_p)
                mc = np.clip(pbuf.mean(axis=0) * 1.65, 0.18, 0.85)
                bg_bounce_lin = (float(mc[0]), float(mc[1]), float(mc[2]))
            except Exception:
                pass

        # Pass A: Beauty — honors MatteApplyToSecondaryRays per matte object!
        # When Apply To Secondary Rays = True: matte object is hidden so CG sees unobstructed 360-deg room environment.
        # When Apply To Secondary Rays = False: matte object is camera-invisible but secondary rays see its original material.
        _prog(f'Pass 1/4: Beauty ({scene.render.resolution_x} x {scene.render.resolution_y})...')
        for o, mp in active_mattes:
            if bool(mp.get('MatteApplyToSecondaryRays', True)):
                o.hide_render = True
            else:
                o.hide_render = False
                o.visible_camera = False
                o.is_shadow_catcher = False
        scene.render.filepath = str(p_beauty)
        bpy.ops.render.render(write_still=True)
        _emit_stage_preview(p_beauty, bg_probe)

        # Pass S: Dedicated Raytraced Shadow Catcher pass
        # Honors Shadow Enable, Receive Shadows From Mattes, GI Affects Matte Objects, and Matte Shadow Illuminator lights!
        if need_shadow:
            sc_mat = bpy.data.materials.new('_OpenXSI_RS_ShadowCatcher')
            temp_mats.append(sc_mat)
            sct = sc_mat.node_tree
            sct.nodes.clear()
            sc_out = sct.nodes.new('ShaderNodeOutputMaterial')
            sc_diff = sct.nodes.new('ShaderNodeBsdfDiffuse')
            sc_diff.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
            sct.links.new(sc_diff.outputs['BSDF'], sc_out.inputs['Surface'])

            prev_light_sh = {}
            rs_light_transps = []
            any_shadow_caster = False
            for o in scene.objects:
                if o.type == 'LIGHT':
                    # Per Redshift Matte Options: Matte Shadow Illuminator lights do NOT cast matte shadows.
                    if _is_matte_illuminator(o):
                        o.hide_render = True
                    elif o.data is not None:
                        prev_light_sh[o.name] = (bool(o.data.use_shadow), bool(o.visible_shadow))
                        rs_sh_en = bool(o.data.use_shadow)
                        raw_rsl = o.get('openxsi_rs_light')
                        if raw_rsl:
                            try:
                                rsl = json.loads(raw_rsl)
                                rs_sh_en = bool(rsl.get('shadow_enable', True))
                                if rs_sh_en and not o.hide_render:
                                    rs_light_transps.append(max(0.0, min(1.0, float(rsl.get('shadow_transparency', 0.0)))))
                            except (ValueError, TypeError):
                                pass
                        o.data.use_shadow = rs_sh_en
                        o.visible_shadow = rs_sh_en
                        if rs_sh_en and not o.hide_render and float(getattr(o.data, 'energy', 0.0)) > 1e-6:
                            any_shadow_caster = True
                    continue
                if o.type != 'MESH':
                    continue
                if o in matte_set:
                    mp = next(m for obj, m in active_mattes if obj == o)
                    sh_en = bool(mp.get('MatteShadowEnable', True))
                    recv_m = bool(mp.get('MatteReceiveShadowsFromMattes', True))
                    o.hide_render = not sh_en
                    o.visible_camera = True
                    o.visible_shadow = recv_m
                    o.is_shadow_catcher = sh_en
                    if sh_en:
                        for slot in o.material_slots:
                            prev_matte_slots.append((slot, slot.link, slot.material))
                            slot.link = 'OBJECT'
                            slot.material = sc_mat
                        if not o.material_slots:
                            o.data.materials.append(sc_mat)
                            prev_matte_slots.append((o.material_slots[0], 'DATA', None))
                else:
                    # Keep CG objects casting raytraced shadows, invisible to camera so alpha = pure shadow!
                    o.visible_camera = False

            if not gi_affects_matte:
                sh_world = bpy.data.worlds.new('_OpenXSI_ShadowWorld')
                temp_worlds.append(sh_world)
                sh_world.use_nodes = True
                sh_bg = next((n for n in sh_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
                if sh_bg:
                    sh_bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
                    sh_bg.inputs['Strength'].default_value = 0.0
                scene.world = sh_world

            prev_s_sh = scene.cycles.samples
            try:
                if any_shadow_caster or gi_affects_matte:
                    _prog('Pass 2/4: Raytraced Shadows...')
                    scene.cycles.samples = min(prev_s_sh, 12)
                    scene.cycles.max_bounces = 1
                    scene.cycles.diffuse_bounces = 0
                    scene.cycles.glossy_bounces = 0
                    scene.cycles.transmission_bounces = 0
                    scene.render.filepath = str(p_shadow)
                    bpy.ops.render.render(write_still=True)
                    _emit_stage_preview(p_beauty, bg_probe, p_shadow, sh_transp_avg)

                    # Fast GPU hemisphere contact GI occlusion on shadow catcher (no ShaderNodeAmbientOcclusion PTX stall!)
                    _prog('Pass 2/4: Contact Shadow Occlusion...')
                    ao_world = bpy.data.worlds.new('_OpenXSI_RS_ContactAOWorld')
                    temp_worlds.append(ao_world)
                    ao_world.use_nodes = True
                    ao_bg = next((n for n in ao_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
                    if ao_bg:
                        ao_bg.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
                        ao_bg.inputs['Strength'].default_value = 1.0
                    for o in scene.objects:
                        if o.type == 'LIGHT':
                            o.hide_render = True
                    for o, mp in active_mattes:
                        if bool(mp.get('MatteShadowEnable', True)):
                            o.is_shadow_catcher = False
                    scene.world = ao_world
                    scene.cycles.samples = min(prev_s_sh, 8)
                    scene.cycles.max_bounces = 1
                    scene.cycles.diffuse_bounces = 1
                    scene.cycles.glossy_bounces = 0
                    scene.cycles.transmission_bounces = 0
                    scene.cycles.use_denoising = prev_denoise
                    try:
                        scene.cycles.denoiser = 'OPTIX'
                    except (TypeError, ValueError):
                        pass
                    scene.render.filepath = str(p_ao)
                    bpy.ops.render.render(write_still=True)
            finally:
                scene.cycles.samples = prev_s_sh
                scene.cycles.use_denoising = prev_denoise
                try:
                    scene.cycles.denoiser = prev_denoiser
                except (TypeError, ValueError):
                    pass
                (
                    scene.cycles.max_bounces,
                    scene.cycles.diffuse_bounces,
                    scene.cycles.glossy_bounces,
                    scene.cycles.transmission_bounces,
                ) = prev_bounces
                scene.world = prev_world
                for o, _ in active_mattes:
                    o.is_shadow_catcher = prev_is_sc.get(o.name, True)
                for o in scene.objects:
                    if o.type == 'LIGHT':
                        if o.name in prev_hide_r:
                            o.hide_render = prev_hide_r[o.name]
                        if o.name in prev_light_sh and o.data is not None:
                            o.data.use_shadow, o.visible_shadow = prev_light_sh[o.name]
                    elif o.type == 'MESH' and o.name in prev_sh_vis:
                        o.visible_shadow = prev_sh_vis[o.name]
                for slot, prev_link, prev_mat in prev_matte_slots:
                    try:
                        slot.link = prev_link
                        slot.material = prev_mat
                    except ReferenceError:
                        pass
                prev_matte_slots.clear()

        # Pass B: Reflection-Only of 360-deg lit CG objects on matte surfaces
        if need_refl:
            refl_world = prev_world.copy() if prev_world else bpy.data.worlds.new('_OpenXSI_ReflWorld')
            temp_worlds.append(refl_world)
            wt = refl_world.node_tree
            if wt:
                out_w = next((n for n in wt.nodes if n.type == 'OUTPUT_WORLD'), None)
                if out_w and out_w.inputs['Surface'].is_linked:
                    orig_surf = out_w.inputs['Surface'].links[0].from_socket
                    wt.links.remove(out_w.inputs['Surface'].links[0])
                    bg_zero = wt.nodes.new('ShaderNodeBackground')
                    bg_zero.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
                    bg_zero.inputs['Strength'].default_value = 0.0
                    # Lift lower-hemisphere Diffuse GI with bright countertop bounce so CG undersides are lit all around
                    # when reflected in counter_reflection (matching Softimage Redshift Show Background + Secondary Rays!).
                    geom_w = wt.nodes.new('ShaderNodeNewGeometry')
                    tc_w = wt.nodes.new('ShaderNodeTexCoord')
                    sep_w = wt.nodes.new('ShaderNodeSeparateXYZ')
                    wt.links.new(tc_w.outputs['Generated'], sep_w.inputs['Vector'])
                    # World Generated vector points along the ray direction: downward diffuse rays from CG undersides have Z < 0
                    is_down = wt.nodes.new('ShaderNodeMath'); is_down.operation = 'LESS_THAN'
                    is_down.inputs[1].default_value = 0.0
                    wt.links.new(sep_w.outputs['Z'], is_down.inputs[0])
                    lp = wt.nodes.new('ShaderNodeLightPath')
                    down_diff = wt.nodes.new('ShaderNodeMath'); down_diff.operation = 'MULTIPLY'
                    wt.links.new(is_down.outputs['Value'], down_diff.inputs[0])
                    wt.links.new(lp.outputs['Is Diffuse Ray'], down_diff.inputs[1])
                    bg_bounce = wt.nodes.new('ShaderNodeBackground')
                    bg_bounce.inputs['Color'].default_value = (*bg_bounce_lin, 1.0)
                    bg_bounce.inputs['Strength'].default_value = 5.5
                    mix_bounce = wt.nodes.new('ShaderNodeMixShader')
                    wt.links.new(down_diff.outputs['Value'], mix_bounce.inputs['Fac'])
                    wt.links.new(orig_surf, mix_bounce.inputs[1])
                    wt.links.new(bg_bounce.outputs['Background'], mix_bounce.inputs[2])
                    gd_lt = wt.nodes.new('ShaderNodeMath'); gd_lt.operation = 'LESS_THAN'
                    gd_lt.inputs[1].default_value = 1.5
                    wt.links.new(lp.outputs['Glossy Depth'], gd_lt.inputs[0])
                    gl_first = wt.nodes.new('ShaderNodeMath'); gl_first.operation = 'MULTIPLY'
                    wt.links.new(lp.outputs['Is Glossy Ray'], gl_first.inputs[0])
                    wt.links.new(gd_lt.outputs['Value'], gl_first.inputs[1])
                    mask = wt.nodes.new('ShaderNodeMath'); mask.operation = 'MAXIMUM'
                    wt.links.new(lp.outputs['Is Camera Ray'], mask.inputs[0])
                    wt.links.new(gl_first.outputs['Value'], mask.inputs[1])
                    mix_w = wt.nodes.new('ShaderNodeMixShader')
                    wt.links.new(mask.outputs['Value'], mix_w.inputs['Fac'])
                    wt.links.new(mix_bounce.outputs['Shader'], mix_w.inputs[1])
                    wt.links.new(bg_zero.outputs['Background'], mix_w.inputs[2])
                    wt.links.new(mix_w.outputs['Shader'], out_w.inputs['Surface'])
            scene.world = refl_world

            prev_light_gl = {}
            for o in scene.objects:
                if o.type == 'LIGHT':
                    # Prevent matte surface from reflecting direct specular blobs of overhead CG lights
                    # (especially at Softness=0 where a point/spot singularity produces a huge white disc!).
                    prev_light_gl[o.name] = bool(o.visible_glossy)
                    o.visible_glossy = False
                    continue
                if o.type != 'MESH':
                    continue
                if o in matte_set:
                    o.hide_render = True
                else:
                    o.hide_render = prev_hide_r.get(o.name, False)
                    o.visible_camera = False

            for o, mp in active_mattes:
                rs = float(mp.get('MatteReflectionScale', 0.0))
                if rs <= 1e-4:
                    continue
                cfg = _extract_refl_settings(o)
                rmat = bpy.data.materials.new(f'_OpenXSI_RS_Refl_{o.name}')
                temp_mats.append(rmat)
                rt = rmat.node_tree
                rt.nodes.clear()
                r_out = rt.nodes.new('ShaderNodeOutputMaterial')
                r_gloss = rt.nodes.new('ShaderNodeBsdfGlossy')
                r_gloss.inputs['Color'].default_value = (*cfg['color'], 1.0)
                r_gloss.inputs['Roughness'].default_value = cfg['rough']
                lw = rt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
                pw = rt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = cfg['fcurve']
                fm = rt.nodes.new('ShaderNodeMix'); fm.data_type = 'FLOAT'; fm.clamp_factor = True; fm.clamp_result = True
                fm.inputs['A'].default_value = 0.04 if cfg['use_ior'] else cfg['f0']
                fm.inputs['B'].default_value = 1.0 if cfg['use_ior'] else cfg['f90']
                mul = rt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
                mul.inputs[1].default_value = cfg['weight'] * rs
                rt.links.new(lw.outputs['Facing'], pw.inputs[0])
                rt.links.new(pw.outputs[0], fm.inputs['Factor'])
                rt.links.new(fm.outputs['Result'], mul.inputs[0])
                vm = rt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'
                vm.inputs[0].default_value = cfg['color']
                rt.links.new(mul.outputs[0], vm.inputs['Scale'])
                rt.links.new(vm.outputs[0], r_gloss.inputs['Color'])
                rt.links.new(r_gloss.outputs['BSDF'], r_out.inputs['Surface'])

                ro = bpy.data.objects.new(f'_OpenXSI_RS_Refl_{o.name}', o.data)
                scene.collection.objects.link(ro)
                ro.parent = o
                ro.hide_viewport = True
                ro.visible_shadow = False
                ro.visible_diffuse = False
                ro.visible_glossy = False
                ro.visible_transmission = False
                if ro.material_slots:
                    ro.material_slots[0].link = 'OBJECT'
                    ro.material_slots[0].material = rmat
                else:
                    ro.data.materials.append(rmat)
                temp_objs.append(ro)

            _prog('Pass 3/4: Matte Reflections...')
            scene.cycles.max_bounces = min(prev_bounces[0], 3)
            scene.cycles.diffuse_bounces = min(prev_bounces[1], 1)
            scene.cycles.glossy_bounces = min(prev_bounces[2], 2)
            try:
                scene.cycles.denoiser = 'OPTIX'
            except (TypeError, ValueError):
                pass
            scene.render.filepath = str(p_refl)
            bpy.ops.render.render(write_still=True)

            # Pass B2: Pure-black-world Fresnel reflection coverage mask (F * hit_CG)
            _prog('Pass 4/4: Reflection Coverage Mask...')
            mask_em = bpy.data.materials.new('_OpenXSI_RS_ReflMaskCG')
            temp_mats.append(mask_em)
            mt = mask_em.node_tree
            mt.nodes.clear()
            m_out = mt.nodes.new('ShaderNodeOutputMaterial')
            m_em = mt.nodes.new('ShaderNodeEmission')
            m_em.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
            m_em.inputs['Strength'].default_value = 1.0
            mt.links.new(m_em.outputs['Emission'], m_out.inputs['Surface'])

            cg_slot_backup = []
            refl_temp_set = set(temp_objs)
            for o in scene.objects:
                if o.type != 'MESH' or o in matte_set or o in refl_temp_set or o.hide_render:
                    continue
                for sl in o.material_slots:
                    cg_slot_backup.append((sl, sl.link, sl.material))
                    sl.link = 'OBJECT'
                    sl.material = mask_em
                if not o.material_slots:
                    o.data.materials.append(mask_em)
                    cg_slot_backup.append((o.material_slots[0], 'DATA', None))
            prev_s_b2 = scene.cycles.samples
            mask_world = bpy.data.worlds.new('_OpenXSI_ReflMaskWorld')
            temp_worlds.append(mask_world)
            mask_world.use_nodes = True
            mw_bg = next((n for n in mask_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
            if mw_bg:
                mw_bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
                mw_bg.inputs['Strength'].default_value = 0.0
            try:
                # Pass B2 only captures glossy hits on CG meshes; hide all scene lights so zero light glare leaks into mask!
                for o in scene.objects:
                    if o.type == 'LIGHT':
                        o.hide_render = True
                scene.world = mask_world
                scene.cycles.samples = min(prev_s_b2, 8)
                scene.cycles.use_denoising = False
                scene.cycles.max_bounces = 1
                scene.cycles.diffuse_bounces = 0
                scene.cycles.glossy_bounces = 1
                scene.cycles.transmission_bounces = 0
                scene.render.filepath = str(p_rmask)
                bpy.ops.render.render(write_still=True)
            finally:
                for o in scene.objects:
                    if o.type == 'LIGHT':
                        if o.name in prev_hide_r:
                            o.hide_render = prev_hide_r[o.name]
                        if o.name in prev_light_gl:
                            o.visible_glossy = prev_light_gl[o.name]
                scene.world = prev_world
                scene.cycles.samples = prev_s_b2
                scene.cycles.use_denoising = prev_denoise
                (
                    scene.cycles.max_bounces,
                    scene.cycles.diffuse_bounces,
                    scene.cycles.glossy_bounces,
                    scene.cycles.transmission_bounces,
                ) = prev_bounces
                for sl, plink, pmat in cg_slot_backup:
                    try:
                        sl.link = plink
                        sl.material = pmat
                    except ReferenceError:
                        pass
            for ro in list(temp_objs):
                bpy.data.objects.remove(ro, do_unlink=True)
            temp_objs.clear()

        # Pass D (optional): Diffuse / Indirect GI + Matte Shadow Illuminator light capture (runs ONLY when Diffuse Scale > 0)
        if need_diff:
            diff_world = bpy.data.worlds.new('_OpenXSI_DiffGIWorld')
            temp_worlds.append(diff_world)
            diff_world.use_nodes = True
            dw_bg = next((n for n in diff_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
            if dw_bg:
                dw_bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
                dw_bg.inputs['Strength'].default_value = 0.0
            scene.world = diff_world

            for o in scene.objects:
                if o.type == 'LIGHT':
                    # Only Matte Shadow Illuminator lights illuminate matte surfaces directly (when Affected By Matte Lights=True)
                    allow_l = affected_by_matte_lights and _is_matte_illuminator(o)
                    o.hide_render = not allow_l
                elif o.type == 'MESH':
                    if o in matte_set:
                        o.hide_render = True
                    else:
                        o.hide_render = prev_hide_r.get(o.name, False)
                        o.visible_camera = False

            for o, mp in active_mattes:
                ds = float(mp.get('MatteDiffuseScale', 0.0))
                if ds <= 1e-4:
                    continue
                dcol = (1.0, 1.0, 1.0)
                for sl in o.material_slots:
                    if sl.material and sl.material.node_tree:
                        b = next((n for n in sl.material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                        if b and not b.inputs['Base Color'].is_linked:
                            dcol = tuple(float(c) for c in b.inputs['Base Color'].default_value[:3])
                            break
                dmat = bpy.data.materials.new(f'_OpenXSI_RS_Diff_{o.name}')
                temp_mats.append(dmat)
                dt = dmat.node_tree; dt.nodes.clear()
                d_out = dt.nodes.new('ShaderNodeOutputMaterial')
                d_bsdf = dt.nodes.new('ShaderNodeBsdfDiffuse')
                d_bsdf.inputs['Color'].default_value = (dcol[0] * ds, dcol[1] * ds, dcol[2] * ds, 1.0)
                dt.links.new(d_bsdf.outputs['BSDF'], d_out.inputs['Surface'])
                do = bpy.data.objects.new(f'_OpenXSI_RS_Diff_{o.name}', o.data)
                scene.collection.objects.link(do)
                do.parent = o; do.hide_viewport = True
                do.visible_shadow = False; do.visible_diffuse = False; do.visible_glossy = False
                if do.material_slots:
                    do.material_slots[0].link = 'OBJECT'; do.material_slots[0].material = dmat
                else:
                    do.data.materials.append(dmat)
                temp_objs.append(do)
            try:
                scene.render.filepath = str(p_diff)
                bpy.ops.render.render(write_still=True)
            finally:
                scene.world = prev_world
                for o in scene.objects:
                    if o.type == 'LIGHT' and o.name in prev_hide_r:
                        o.hide_render = prev_hide_r[o.name]
                for do in list(temp_objs):
                    bpy.data.objects.remove(do, do_unlink=True)
                temp_objs.clear()

        # Pass R (optional): Refraction capture (runs ONLY when Refraction Scale > 0)
        if need_refr:
            refr_world = bpy.data.worlds.new('_OpenXSI_RefrWorld')
            temp_worlds.append(refr_world)
            refr_world.use_nodes = True
            rw_bg = next((n for n in refr_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
            if rw_bg:
                rw_bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
                rw_bg.inputs['Strength'].default_value = 0.0
            scene.world = refr_world
            for o in scene.objects:
                if o.type == 'MESH':
                    if o in matte_set:
                        o.hide_render = True
                    else:
                        o.hide_render = prev_hide_r.get(o.name, False)
                        o.visible_camera = False
            for o, mp in active_mattes:
                rf = float(mp.get('MatteRefractionScale', 0.0))
                if rf <= 1e-4:
                    continue
                rfmat = bpy.data.materials.new(f'_OpenXSI_RS_Refr_{o.name}')
                temp_mats.append(rfmat)
                rft = rfmat.node_tree; rft.nodes.clear()
                rf_out = rft.nodes.new('ShaderNodeOutputMaterial')
                rf_bsdf = rft.nodes.new('ShaderNodeBsdfRefraction')
                rf_bsdf.inputs['Color'].default_value = (rf, rf, rf, 1.0)
                rf_bsdf.inputs['Roughness'].default_value = 0.05
                rf_bsdf.inputs['IOR'].default_value = 1.45
                rft.links.new(rf_bsdf.outputs['BSDF'], rf_out.inputs['Surface'])
                rfo = bpy.data.objects.new(f'_OpenXSI_RS_Refr_{o.name}', o.data)
                scene.collection.objects.link(rfo)
                rfo.parent = o; rfo.hide_viewport = True
                rfo.visible_shadow = False; rfo.visible_diffuse = False; rfo.visible_glossy = False
                if rfo.material_slots:
                    rfo.material_slots[0].link = 'OBJECT'; rfo.material_slots[0].material = rfmat
                else:
                    rfo.data.materials.append(rfmat)
                temp_objs.append(rfo)
            try:
                scene.render.filepath = str(p_refr)
                bpy.ops.render.render(write_still=True)
            finally:
                scene.world = prev_world
                for rfo in list(temp_objs):
                    bpy.data.objects.remove(rfo, do_unlink=True)
                temp_objs.clear()

        # Load passes as Raw/Non-Color so we do exact IEC sRGB <-> linear math with zero double-gamma!
        _prog('Compositing Matte + Background...')
        pa_img = bpy.data.images.load(str(p_beauty), check_existing=False)
        pa_img.colorspace_settings.name = 'Non-Color'
        w, h = pa_img.size[0], pa_img.size[1]
        pa = np.array(pa_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
        bpy.data.images.remove(pa_img)

        fg_lin = _srgb_to_linear(pa[:, :, :3])
        fg_alpha = np.clip(pa[:, :, 3:4], 0.0, 1.0)

        sh_alpha = np.zeros((h, w, 1), dtype=np.float32)
        if need_shadow and p_shadow.is_file():
            ps_img = bpy.data.images.load(str(p_shadow), check_existing=False)
            ps_img.colorspace_settings.name = 'Non-Color'
            ps = np.array(ps_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(ps_img)
            sh_alpha = np.clip(ps[:, :, 3:4], 0.0, 1.0)
        if need_shadow and p_ao.is_file():
            pao_img = bpy.data.images.load(str(p_ao), check_existing=False)
            pao_img.colorspace_settings.name = 'Non-Color'
            pao = np.array(pao_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(pao_img)
            ao_cov = np.clip(pao[:, :, 3:4], 0.0, 1.0)
            ao_val = np.clip(_srgb_to_linear(pao[:, :, :3]).mean(axis=2, keepdims=True), 0.0, 1.0)
            # Smooth contact occlusion right beneath bodies/feet (1 - ao) where matte plane exists
            ao_sh = np.clip((1.0 - ao_val) * 1.15, 0.0, 1.0) * ao_cov
            sh_alpha = np.clip(1.0 - (1.0 - sh_alpha) * (1.0 - ao_sh * 0.78), 0.0, 1.0)
        light_sh_transp = (sum(rs_light_transps) / len(rs_light_transps)) if (need_shadow and rs_light_transps) else 0.0
        eff_sh = sh_alpha * (1.0 - sh_transp_avg) * (1.0 - light_sh_transp)
        is_shadow = sh_alpha > 0.01

        refl_lin = np.zeros((h, w, 3), dtype=np.float32)
        refl_cov = np.zeros((h, w, 1), dtype=np.float32)
        if need_refl and p_refl.is_file():
            pb_img = bpy.data.images.load(str(p_refl), check_existing=False)
            pb_img.colorspace_settings.name = 'Non-Color'
            pb = np.array(pb_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(pb_img)
            refl_lin = _srgb_to_linear(pb[:, :, :3])
            if p_rmask.is_file():
                pm_img = bpy.data.images.load(str(p_rmask), check_existing=False)
                pm_img.colorspace_settings.name = 'Non-Color'
                pm_arr = np.array(pm_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
                bpy.data.images.remove(pm_img)
                refl_cov = np.clip(_srgb_to_linear(pm_arr[:, :, :3]).mean(axis=2, keepdims=True), 0.0, 1.0)
                refl_lin = np.where(refl_cov > 1e-4, refl_lin, 0.0)

        diff_lin = np.zeros((h, w, 3), dtype=np.float32)
        if need_diff and p_diff.is_file():
            pd_img = bpy.data.images.load(str(p_diff), check_existing=False)
            pd_img.colorspace_settings.name = 'Non-Color'
            pd = np.array(pd_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(pd_img)
            diff_lin = _srgb_to_linear(pd[:, :, :3])

        refr_lin = np.zeros((h, w, 3), dtype=np.float32)
        if need_refr and p_refr.is_file():
            prf_img = bpy.data.images.load(str(p_refr), check_existing=False)
            prf_img.colorspace_settings.name = 'Non-Color'
            prf = np.array(prf_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
            bpy.data.images.remove(prf_img)
            refr_lin = _srgb_to_linear(prf[:, :, :3])

        bg_img = _find_camera_bg_image(scene) if (use_roto_bg and show_bg_any) else None
        sh_col = np.array(sh_color_avg, dtype=np.float32).reshape(1, 1, 3)
        if bg_img is not None:
            matte_bg = _srgb_to_linear(_crop_bg_for_border(bg_img, w, h))
        else:
            # Per Redshift Matte Options: when Show Background is unchecked (or no back-plate), matte surface is black.
            matte_bg = np.zeros((h, w, 3), dtype=np.float32)

        # 1. Matte surface: Back-plate + Energy-conserving glossy CG reflection + Diffuse/GI + Refraction
        comp_surf = matte_bg * (1.0 - refl_cov) + refl_lin + diff_lin + refr_lin
        # 2. Multiply-composite Redshift Matte shadows LAST over the matte surface so reflections
        #    NEVER cover or wash out the shadows! (Exact multiply when Shadow Color = black.)
        shadow_mul = (1.0 - eff_sh) + sh_col * eff_sh
        comp_shadowed = comp_surf * shadow_mul
        # 3. Clean alpha-over CG beauty
        comp_lin = fg_lin * fg_alpha + comp_shadowed * (1.0 - fg_alpha)

        # Exact Redshift Matte Alpha + Shadow Affects Alpha calculation
        matte_a = np.full((h, w, 1), matte_alpha_avg, dtype=np.float32)
        if affects_alpha_any:
            matte_a = np.maximum(matte_a, eff_sh)
        if bg_img is None and matte_alpha_avg <= 1e-4:
            # Transparent compositing mode (Alpha=0): still capture reflections/diffuse/refraction luminance in alpha
            extra_a = np.clip(np.maximum(refl_cov, np.max(diff_lin + refr_lin, axis=2, keepdims=True)), 0.0, 1.0)
            matte_a = np.maximum(matte_a, extra_a)
        out_a = np.clip(fg_alpha + (1.0 - fg_alpha) * matte_a, 0.0, 1.0)

        out_rgba = np.empty((h, w, 4), dtype=np.float32)
        out_rgba[:, :, :3] = _linear_to_srgb(comp_lin)
        out_rgba[:, :, 3:4] = out_a

        out_file.parent.mkdir(parents=True, exist_ok=True)
        res_img = bpy.data.images.get('OpenXSI Matte Composite')
        if res_img is not None:
            bpy.data.images.remove(res_img)
        res_img = bpy.data.images.new('OpenXSI Matte Composite', width=w, height=h, alpha=True)
        res_img.colorspace_settings.name = 'Non-Color'
        res_img.pixels.foreach_set(np.clip(out_rgba, 0.0, 1.0).ravel())
        res_img.filepath_raw = str(out_file)
        res_img.file_format = 'PNG'
        res_img.save()
        res_img.colorspace_settings.name = 'sRGB'
        return str(out_file), w, h, float(refl_lin.max()), int(is_shadow.sum())
    finally:
        for slot, prev_link, prev_mat in prev_matte_slots:
            try:
                slot.link = prev_link
                slot.material = prev_mat
            except ReferenceError:
                pass
        for ro in temp_objs:
            bpy.data.objects.remove(ro, do_unlink=True)
        for rm in temp_mats:
            bpy.data.materials.remove(rm, do_unlink=True)
        scene.world = prev_world
        for tw in temp_worlds:
            bpy.data.worlds.remove(tw)
        for o in scene.objects:
            if o.name in prev_cam_vis:
                o.visible_camera = prev_cam_vis[o.name]
            if o.name in prev_sh_vis:
                o.visible_shadow = prev_sh_vis[o.name]
            if o.name in prev_hide_r:
                o.hide_render = prev_hide_r[o.name]
        for o, _ in active_mattes:
            if o.name in prev_is_sc:
                o.is_shadow_catcher = prev_is_sc[o.name]
        for vl, val in prev_sc_pass:
            vl.cycles.use_pass_shadow_catcher = val
        scene.render.engine = prev_engine
        scene.render.film_transparent = prev_transp
        scene.render.image_settings.file_format = prev_fmt
        scene.render.image_settings.color_mode = prev_cmode
        scene.render.filepath = prev_fp
        scene.cycles.samples = prev_samples
        if hasattr(scene.cycles, 'sample_clamp_direct'):
            scene.cycles.sample_clamp_direct = prev_clamp_dir
        if hasattr(scene.render, 'use_persistent_data'):
            scene.render.use_persistent_data = prev_persist
        scene.cycles.use_denoising = prev_denoise
        try:
            scene.cycles.denoiser = prev_denoiser
        except (TypeError, ValueError):
            pass
        (
            scene.cycles.max_bounces,
            scene.cycles.diffuse_bounces,
            scene.cycles.glossy_bounces,
            scene.cycles.transmission_bounces,
        ) = prev_bounces
        scene.view_settings.view_transform = prev_vt
        scene.view_settings.look = prev_look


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


def _draw_matte_ppg():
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
    obj = context.scene.objects.get(sess['obj_name'])
    if obj is None:
        return
    mp = get_matte(obj)

    scale = float(context.preferences.system.ui_scale or 1.0)
    p = ppg.Painter(context.region, scale)
    lw = p.w / p.s
    gx, gw = 6, lw - 12
    ix, iw = gx + 8, gw - 16
    ek = sess.get('edit_key')
    eb = sess.get('edit_buf', '')

    p.background('Redshift_Matte_Parameters')
    y = 48

    # Exact Softimage 2015 SP2 Redshift_Matte_Parameters layout from user capture!
    p.group(gx, y, gw, 200, 'Matte')
    m_on = bool(mp.get('MatteEnable', True))
    p.checkbox_right(ix, y + 16, iw, 'CHK:MatteEnable', 'Enable', m_on)
    p.checkbox_right(ix, y + 35, iw, 'CHK:MatteShowBackground', 'Show Background', bool(mp.get('MatteShowBackground')), enabled=m_on)
    p.checkbox_right(ix, y + 54, iw, 'CHK:MatteApplyToSecondaryRays', 'Apply To Secondary Rays', bool(mp.get('MatteApplyToSecondaryRays')), enabled=m_on)
    p.checkbox_right(ix, y + 73, iw, 'CHK:MatteAffectedByMatteLights', 'Affected By Matte Lights', bool(mp.get('MatteAffectedByMatteLights')), enabled=m_on)
    p.checkbox_right(ix, y + 92, iw, 'CHK:MatteIncludeInPuzzleMatte', 'Include in Puzzle-Mattes', bool(mp.get('MatteIncludeInPuzzleMatte')), enabled=m_on)
    p.slider(ix, y + 114, iw, 'SLD:MatteAlpha', 'Alpha', float(mp.get('MatteAlpha', 1.0)), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 118, val_w=42, enabled=m_on, editing=(ek == 'SLD:MatteAlpha'), edit_text=eb)
    p.slider(ix, y + 135, iw, 'SLD:MatteReflectionScale', 'Reflection Scale', float(mp.get('MatteReflectionScale', 1.0)), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 118, val_w=42, enabled=m_on, editing=(ek == 'SLD:MatteReflectionScale'), edit_text=eb)
    p.slider(ix, y + 156, iw, 'SLD:MatteRefractionScale', 'Refraction Scale', float(mp.get('MatteRefractionScale', 0.0)), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 118, val_w=42, enabled=m_on, editing=(ek == 'SLD:MatteRefractionScale'), edit_text=eb)
    p.slider(ix, y + 177, iw, 'SLD:MatteDiffuseScale', 'Diffuse Scale', float(mp.get('MatteDiffuseScale', 0.0)), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 118, val_w=42, enabled=m_on, editing=(ek == 'SLD:MatteDiffuseScale'), edit_text=eb)
    y += 206

    p.group(gx, y, gw, 160, 'Shadow')
    s_on = bool(mp.get('MatteShadowEnable', True)) and m_on
    p.checkbox_right(ix, y + 16, iw, 'CHK:MatteShadowEnable', 'Enable', bool(mp.get('MatteShadowEnable', True)), enabled=m_on)
    p.checkbox_right(ix, y + 35, iw, 'CHK:MatteReceiveShadowsFromMattes', 'Receive Shadows From Mattes', bool(mp.get('MatteReceiveShadowsFromMattes', True)), enabled=s_on)
    p.checkbox_right(ix, y + 54, iw, 'CHK:MatteShadowAffectsAlpha', 'Affects Alpha', bool(mp.get('MatteShadowAffectsAlpha', False)), enabled=s_on)
    # Shadow Color swatch row
    p.text(ix, y + 76, 'Color', size=10.5, color=ppg.COLORS['ink'] if s_on else ppg.COLORS['disabled'])
    p.dots(ix + 34, ix + 114, y + 84)
    sc_rgb = (
        float(mp.get('MatteShadowColor_R', 0.0)),
        float(mp.get('MatteShadowColor_G', 0.0)),
        float(mp.get('MatteShadowColor_B', 0.0)),
        1.0,
    )
    p.border_round(ix + 118, y + 73, 24, 20, sc_rgb, radius=2, border=ppg.COLORS['line'])
    if s_on:
        p.hits.append(('BTN', 'COLOR_CYCLE', ix + 118, y + 73, ix + 142, y + 93, None))
    p.slider(ix, y + 98, iw, 'SLD:MatteShadowTransparency', 'Transparency', float(mp.get('MatteShadowTransparency', 0.3)), 0.0, 1.0, fmt='{:.2f}', box_x=ix + 118, val_w=42, enabled=s_on, editing=(ek == 'SLD:MatteShadowTransparency'), edit_text=eb)
    p.text(ix + 12, y + 117, '(0.0 = opaque shadow, 1.0 = transparent)', size=8.8, color=ppg.COLORS['muted'])
    p.checkbox_right(ix, y + 134, iw, 'CHK:NoSelfShadow', 'No Self Shadow (deprecated)', bool(mp.get('NoSelfShadow', False)), enabled=s_on)
    y += 168

    bw = (gw - 8) * 0.62
    p.button(gx, y, bw, 22, 'RENDER', 'Render Matte Composite')
    p.button(gx + bw + 8, y, gw - bw - 8, 22, 'CLOSE', 'Close')

    if sess.get('error'):
        p.text(10, (p.h / p.s) - 18, str(sess['error'])[:58], size=9.2, color=(0.55, 0.08, 0.08, 1.0))
    elif sess.get('status'):
        p.text(10, (p.h / p.s) - 18, str(sess['status'])[:58], size=9.2, color=(0.08, 0.28, 0.10, 1.0))

    HITS[wptr] = p


class OPENXSI_OT_rs_matte_ppg_modal(bpy.types.Operator):
    bl_idname = 'openxsi.rs_matte_ppg_modal'
    bl_label = 'Redshift Matte Parameters Interaction'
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

        def _commit_matte_edit():
            ek_c = sess.get('edit_key')
            eb_c = (sess.get('edit_buf') or '').strip()
            bounds = sess.pop('edit_bounds', None)
            sess['edit_key'] = None
            sess['edit_buf'] = ''
            if ek_c and ek_c.startswith('SLD:') and eb_c and obj:
                try:
                    v = float(eb_c)
                    if bounds:
                        v = max(bounds[0], min(bounds[1], v))
                    mp_c = get_matte(obj)
                    mp_c[ek_c[4:]] = round(v, 3)
                    save_matte(context.scene, obj, mp_c)
                except ValueError:
                    pass

        if self.drag and obj:
            key, x0, x1, vmin, vmax = self.drag
            if event.type in {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE'}:
                p = HITS.get(self.win_ptr)
                if p:
                    t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                    mp = get_matte(obj)
                    mp[key] = vmin + t * (vmax - vmin)
                    save_matte(context.scene, obj, mp)
                    area.tag_redraw()
                return {'RUNNING_MODAL'}
            if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
                self.drag = None
                return {'RUNNING_MODAL'}
            return {'RUNNING_MODAL'}

        if sess.get('edit_key') and event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                _commit_matte_edit()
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
            if not hit or not obj:
                if sess.get('edit_key'):
                    _commit_matte_edit()
                    area.tag_redraw()
                return {'PASS_THROUGH'}
            kind, key, x0, y0, x1, y1, meta = hit
            if sess.get('edit_key') and not (kind == 'SLIDER_VAL' and key == sess['edit_key']):
                _commit_matte_edit()
            sess['error'] = ''
            sess['status'] = ''
            mp = get_matte(obj)
            if kind == 'CHECK' and key.startswith('CHK:'):
                pk = key[4:]
                mp[pk] = not bool(mp.get(pk, False))
                save_matte(context.scene, obj, mp)
            elif kind == 'SLIDER_VAL' and key.startswith('SLD:'):
                vmin, vmax, cur_v = meta
                sess['edit_key'] = key
                sess['edit_buf'] = f'{cur_v:g}'
                sess['edit_bounds'] = (vmin, vmax)
            elif kind == 'SLIDER' and key.startswith('SLD:'):
                pk = key[4:]
                vmin, vmax = meta
                t = max(0.0, min(1.0, (event.mouse_region_x / p.s - x0) / max(1.0, x1 - x0)))
                mp[pk] = vmin + t * (vmax - vmin)
                save_matte(context.scene, obj, mp)
                self.drag = (pk, x0, x1, vmin, vmax)
            elif kind == 'BTN':
                if key == 'CLOSE':
                    _close_win(self.win_ptr)
                    return {'FINISHED'}
                if key == 'COLOR_CYCLE':
                    presets = [(0.0, 0.0, 0.0), (0.05, 0.05, 0.08), (0.15, 0.15, 0.15), (0.04, 0.06, 0.10), (1.0, 0.0, 0.0)]
                    cur = (round(float(mp.get('MatteShadowColor_R', 0.0)), 2),
                           round(float(mp.get('MatteShadowColor_G', 0.0)), 2),
                           round(float(mp.get('MatteShadowColor_B', 0.0)), 2))
                    nxt = presets[(presets.index(cur) + 1) % len(presets)] if cur in presets else presets[1]
                    mp['MatteShadowColor_R'], mp['MatteShadowColor_G'], mp['MatteShadowColor_B'] = nxt
                    save_matte(context.scene, obj, mp)
                elif key == 'RENDER':
                    try:
                        out_p, w, h, _rm, n_sh = render_matte_composite(context)
                        sess['status'] = f'Rendered {w}x{h} -> {Path(out_p).name}'
                    except (ValueError, RuntimeError, OSError) as err:
                        sess['error'] = str(err)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


def open_matte_ppg(context, obj=None):
    import softimage_ppg as ppg
    obj = obj or context.view_layer.objects.active
    if obj is None or obj.type != 'MESH':
        return {'CANCELLED'}
    if not obj.get('openxsi_rs_matte'):
        save_matte(context.scene, obj, dict(DEFAULT_MATTE))
    full_title = f'Scene_Root : {obj.name} : Redshift_Matte_Parameters'
    win, screen = ppg.open_ppg_window(context, PPG_FLAG, full_title, 344, 484)
    if win is None or screen is None:
        return {'CANCELLED'}
    wptr = win.as_pointer()
    screen['openxsi_ppg_title'] = full_title
    SESSIONS[wptr] = {'obj_name': obj.name, 'title': full_title, 'error': '', 'status': '', 'edit_key': None, 'edit_buf': ''}
    area = screen.areas[0]
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    with context.temp_override(window=win, area=area, region=reg):
        bpy.ops.openxsi.rs_matte_ppg_modal('INVOKE_DEFAULT')
    area.tag_redraw()
    return {'FINISHED'}


class OPENXSI_OT_redshift_matte_ppg(bpy.types.Operator):
    bl_idname = 'openxsi.redshift_matte_ppg'
    bl_label = 'Redshift Matte Parameters'

    object_name: bpy.props.StringProperty(default='')

    def execute(self, context):
        obj = context.scene.objects.get(self.object_name) if self.object_name else context.view_layer.objects.active
        return open_matte_ppg(context, obj)


class OPENXSI_OT_render_matte_composite(bpy.types.Operator):
    bl_idname = 'openxsi.render_matte_composite'
    bl_label = 'Render Matte Composite'

    filepath: bpy.props.StringProperty(default='', subtype='FILE_PATH')
    use_roto_bg: bpy.props.BoolProperty(default=True)
    samples: bpy.props.IntProperty(default=0, min=0, max=4096)

    def execute(self, context):
        try:
            out_p, w, h, rmax, nsh = render_matte_composite(
                context,
                output_path=(self.filepath or None),
                use_roto_bg=bool(self.use_roto_bg),
                samples=(self.samples if self.samples > 0 else None),
            )
            self.report({'INFO'}, f'Matte composite saved ({w}x{h}, shadow_px={nsh}, refl_max={rmax:.3f}): {out_p}')
            return {'FINISHED'}
        except (ValueError, RuntimeError, OSError) as err:
            self.report({'WARNING'}, str(err))
            return {'CANCELLED'}


CLASSES = (
    OPENXSI_OT_rs_matte_ppg_modal,
    OPENXSI_OT_redshift_matte_ppg,
    OPENXSI_OT_render_matte_composite,
)


def register():
    global DRAW_HANDLE
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    if not bpy.app.background and DRAW_HANDLE is None:
        DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_matte_ppg, (), 'WINDOW', 'POST_PIXEL')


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
