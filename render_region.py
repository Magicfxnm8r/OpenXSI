"""Autodesk Softimage 2015 SP2 Interactive Render Region (Q / Shift+Q).

Matches rendering_PreviewingInteractivelywiththeRenderRegion.htm:
- Q: Activates the Render Region Tool (stays active until Esc):
    * LMB drag: Draw / redraw a Render Region (yellow border + 8 blue resize handles)
    * LMB click (no drag): Delete / close the current Render Region
    * MMB click: Hide / Unhide the Render Region
    * RMB click inside region: Refresh the Render Region
    * Esc: Deactivate the Render Region Tool (leaving the region rendered in viewport)
- Shift+Q: Hide / Unhide (toggle) the Render Region in the viewport under the pointer
- Camera View Render Region: True Softimage in-viewport composited Cycles GPU region!
    * Keeps the 3D viewport in crisp wireframe/shaded mode with ZERO black box and ZERO
      wireframe clutter over the rendered pixels.
    * Runs the exact same Cycles GPU + Redshift Matte Shadow/Reflection/Rotoscope pipeline
      as Render > Preview & final render, cropped strictly to the region (use_crop_to_border)
      in a non-blocking background worker, with live stage reveal and instant interrupt on edit.
    * Displays exact RGBA pixels directly inside the yellow box via GPUTexture with all 6
      Softimage Display Modes (Alpha-blended RGB, RGB Only, Alpha, Red, Green, Blue) and
      Ctrl+Hover live RGBA color value readout!
- Perspective / Ortho View Render Region: Live native Cycles GPU viewport Render Border
  with Alpha-blended RGB transparency support.
- Yellow bounding border (drag border to Move) + 8 blue square handles (corners & mid-edges to Resize)
- Upper-left Softimage controls: [▾] Options/Context Menu triangle + [×] Hide button
- Right-border blue Max Samples / Accuracy slider handle
- Live Track Selection, Render Selection Only, Refresh Mode (Interactive / Camera, Time & Region State / Manual),
  Save As..., and Render Region Options PPG.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import bpy
import blf
import gpu
import numpy as np
from bpy.app.handlers import persistent
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

import layout_state
import softimage_ppg as ppg

# Maps space.as_pointer() -> region state dict
ACTIVE_REGIONS = {}
SAVED_BOUNDS = {}
DRAW_HANDLE = None
KEYMAPS = []
PPG_STATES = {}
PPG_DRAW_HANDLE = None
_DRAG_PREVIEW = None  # (space_ptr, x0, y0, x1, y1)
_TRACK_TIMER_ON = False
_MENU_TARGET_PTR = 0
_TOOL_ACTIVE = False
_IMG_SHADER = None
_SAVING_SNAPSHOT = False
_IGNORE_DEPSGRAPH_UNTIL = 0.0
_HOVER_RGBA = None  # (space_ptr, mx, my, r, g, b, a) when Ctrl is held over region

REFRESH_MODES = (
    ('INTERACTIVE', 'Interactive'),
    ('CAM_TIME_STATE', 'Camera, Time, and Region State'),
    ('MANUAL', 'Manual'),
)
DISPLAY_MODES = (
    ('ALPHA_RGB', 'Alpha-blended RGB'),
    ('RGB', 'RGB Only'),
    ('ALPHA', 'Alpha'),
    ('RED', 'Red'),
    ('GREEN', 'Green'),
    ('BLUE', 'Blue'),
)
_DISPLAY_MODE_INDEX = {k: i for i, (k, _) in enumerate(DISPLAY_MODES)}


def _clamp_bounds(min_x, min_y, max_x, max_y):
    min_x = max(0.0, min(0.95, float(min_x)))
    min_y = max(0.0, min(0.95, float(min_y)))
    max_x = max(min_x + 0.05, min(1.0, float(max_x)))
    max_y = max(min_y + 0.05, min(1.0, float(max_y)))
    return (min_x, min_y, max_x, max_y)


def _region_pixel_rect(region, bounds):
    w, h = max(1, region.width), max(1, region.height)
    return (bounds[0] * w, bounds[1] * h, bounds[2] * w, bounds[3] * h)


def _camera_frame_rect(scene, area, space):
    """Return (cx0, cy0, cx1, cy1) in region pixel coordinates for Camera view, or None."""
    rv = getattr(space, 'region_3d', None)
    if not rv or rv.view_perspective != 'CAMERA':
        return None
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    cam = (space.camera if space.use_local_camera else scene.camera)
    if not region or not cam or cam.type != 'CAMERA':
        return None
    try:
        from bpy_extras.view3d_utils import location_3d_to_region_2d
        pts = [location_3d_to_region_2d(region, rv, cam.matrix_world @ v) for v in cam.data.view_frame(scene=scene)]
        if any(p is None for p in pts):
            return None
        cx0, cx1 = min(p.x for p in pts), max(p.x for p in pts)
        cy0, cy1 = min(p.y for p in pts), max(p.y for p in pts)
        if cx1 - cx0 < 4.0 or cy1 - cy0 < 4.0:
            return None
        return (cx0, cy0, cx1, cy1)
    except Exception:
        return None


def _camera_border_for_bounds(scene, area, space, bounds):
    """Intersect region bounds with Camera frame. Returns (b_min_x, b_min_y, b_max_x, b_max_y, ix0, iy0, ix1, iy1) or None."""
    cframe = _camera_frame_rect(scene, area, space)
    if cframe is None:
        return None
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    if not region:
        return None
    cx0, cy0, cx1, cy1 = cframe
    x0, y0, x1, y1 = _region_pixel_rect(region, bounds)
    ix0, iy0 = max(x0, cx0), max(y0, cy0)
    ix1, iy1 = min(x1, cx1), min(y1, cy1)
    if ix1 - ix0 < 4.0 or iy1 - iy0 < 4.0:
        return None
    cw, ch = max(1.0, cx1 - cx0), max(1.0, cy1 - cy0)
    bmin_x = max(0.0, min(0.98, (ix0 - cx0) / cw))
    bmax_x = max(bmin_x + 0.02, min(1.0, (ix1 - cx0) / cw))
    bmin_y = max(0.0, min(0.98, (iy0 - cy0) / ch))
    bmax_y = max(bmin_y + 0.02, min(1.0, (iy1 - cy0) / ch))
    return (bmin_x, bmin_y, bmax_x, bmax_y, ix0, iy0, ix1, iy1)


def _uses_composited_camera_mode(scene, space):
    rv = getattr(space, 'region_3d', None)
    if not rv or rv.view_perspective != 'CAMERA':
        return False
    cam = (space.camera if space.use_local_camera else scene.camera)
    return bool(cam and cam.type == 'CAMERA')


def _get_image_shader():
    global _IMG_SHADER
    if _IMG_SHADER is None:
        interface = gpu.types.GPUStageInterfaceInfo('openxsi_rr_if')
        interface.smooth('VEC2', 'uv')
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant('MAT4', 'mvp')
        info.push_constant('INT', 'display_mode')
        info.sampler(0, 'FLOAT_2D', 'img_tex')
        info.vertex_in(0, 'VEC2', 'pos')
        info.vertex_in(1, 'VEC2', 'texCoord')
        info.vertex_out(interface)
        info.fragment_out(0, 'VEC4', 'fragColor')
        info.vertex_source('void main(){ uv = texCoord; gl_Position = mvp * vec4(pos, 0.0, 1.0); }')
        info.fragment_source('''
            vec3 srgb_to_lin(vec3 s) {
                return mix(s / 12.92, pow(max((s + 0.055) / 1.055, vec3(0.0)), vec3(2.4)), greaterThan(s, vec3(0.04045)));
            }
            void main(){
                vec4 c = texture(img_tex, uv);
                vec3 lin = srgb_to_lin(c.rgb);
                if (display_mode == 0) {
                    fragColor = vec4(lin, c.a);
                } else if (display_mode == 1) {
                    fragColor = vec4(lin, 1.0);
                } else if (display_mode == 2) {
                    fragColor = vec4(vec3(c.a), 1.0);
                } else if (display_mode == 3) {
                    fragColor = vec4(lin.r, 0.0, 0.0, 1.0);
                } else if (display_mode == 4) {
                    fragColor = vec4(0.0, lin.g, 0.0, 1.0);
                } else {
                    fragColor = vec4(0.0, 0.0, lin.b, 1.0);
                }
            }
        ''')
        _IMG_SHADER = gpu.shader.create_from_info(info)
    return _IMG_SHADER


def _cancel_job(info):
    if not info:
        return
    job = info.pop('job', None)
    if job is not None:
        job['cancelled'] = True
        proc = job.get('proc')
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        td = job.get('tmp_dir')
        if td:
            shutil.rmtree(td, ignore_errors=True)
    info['rendering'] = False


def _load_texture_into_info(info, png_path, cam_border):
    """Load cropped region PNG as Raw sRGB into GPUTexture + numpy pixel cache."""
    global _SAVING_SNAPSHOT, _IGNORE_DEPSGRAPH_UNTIL
    p = Path(png_path)
    if not p.is_file():
        return False
    im = None
    _SAVING_SNAPSHOT = True
    try:
        im = bpy.data.images.load(str(p), check_existing=False)
        im.colorspace_settings.name = 'Non-Color'
        w, h = int(im.size[0]), int(im.size[1])
        if w < 1 or h < 1:
            return False
        arr = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        flat = arr.ravel()
        buf = gpu.types.Buffer('FLOAT', len(flat), flat)
        tex = gpu.types.GPUTexture((w, h), format='RGBA8', data=buf)
        info['texture'] = tex
        info['tex_size'] = (w, h)
        info['pixels'] = arr
        info['tex_border'] = cam_border[:4]
        info['last_png'] = str(p)
        return True
    except Exception:
        return False
    finally:
        if im is not None:
            try:
                bpy.data.images.remove(im)
            except Exception:
                pass
        _SAVING_SNAPSHOT = False
        _IGNORE_DEPSGRAPH_UNTIL = time.monotonic() + 0.6


def _start_camera_region_render(context, area, info):
    """Launch non-blocking background Cycles GPU worker cropped strictly to the yellow Render Region."""
    global _SAVING_SNAPSHOT, _IGNORE_DEPSGRAPH_UNTIL
    space = area.spaces.active
    scene = context.scene
    cb = _camera_border_for_bounds(scene, area, space, info['bounds'])
    if cb is None:
        return
    bmin_x, bmin_y, bmax_x, bmax_y, ix0, iy0, ix1, iy1 = cb
    cframe = _camera_frame_rect(scene, area, space)
    if cframe is None:
        return

    _cancel_job(info)

    # Target viewport pixel dimensions for sharp 1:1 display and blazing-fast turnaround!
    cw_px = max(64, int(round(cframe[2] - cframe[0])))
    ch_px = max(64, int(round(cframe[3] - cframe[1])))
    full_w = min(int(scene.render.resolution_x), max(320, cw_px))
    aspect = float(scene.render.resolution_y) / max(1.0, float(scene.render.resolution_x))
    full_h = max(180, int(round(full_w * aspect)))
    samples = max(1, min(128, int(scene.cycles.preview_samples or 16)))

    tmp_dir = Path(tempfile.mkdtemp(prefix='openxsi_rreg_'))
    snap_blend = tmp_dir / 'region_snap.blend'
    out_png = tmp_dir / 'region_out.png'
    stage_png = tmp_dir / 'region_stage.png'
    result_json = tmp_dir / 'result.json'
    worker_py = tmp_dir / 'worker.py'

    try:
        import render_preview as _rp
        has_matte = _rp._should_auto_matte_preview(scene)
    except Exception:
        has_matte = False

    cam = (space.camera if space.use_local_camera else scene.camera)
    sel_names = [o.name for o in context.selected_objects] if info.get('render_sel_only') else []
    use_roto = True
    transparent_film = (info.get('display_mode', 'ALPHA_RGB') != 'RGB')

    _SAVING_SNAPSHOT = True
    prev_cam = scene.camera
    try:
        if cam and cam != scene.camera:
            scene.camera = cam
        bpy.ops.wm.save_as_mainfile(filepath=str(snap_blend), copy=True)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return
    finally:
        if cam and prev_cam != scene.camera:
            scene.camera = prev_cam
        _SAVING_SNAPSHOT = False
        _IGNORE_DEPSGRAPH_UNTIL = time.monotonic() + 0.6

    overlay_dir = str(Path(__file__).resolve().parent)
    base_dir = str(Path(__file__).resolve().parent / 'base')
    cfg = dict(
        overlay_dir=overlay_dir,
        base_dir=base_dir,
        out_png=str(out_png),
        stage_png=str(stage_png),
        result_json=str(result_json),
        full_w=full_w,
        full_h=full_h,
        samples=samples,
        bmin_x=bmin_x, bmin_y=bmin_y, bmax_x=bmax_x, bmax_y=bmax_y,
        has_matte=has_matte,
        use_roto=use_roto,
        transparent_film=transparent_film,
        sel_names=sel_names,
        frame=int(scene.frame_current),
        denoise=bool(scene.cycles.use_preview_denoising),
        max_bounces=int(scene.cycles.max_bounces),
    )
    cfg_path = tmp_dir / 'cfg.json'
    cfg_path.write_text(json.dumps(cfg), encoding='utf-8')

    worker_py.write_text(
        "import json, sys, traceback\n"
        "from pathlib import Path\n"
        "import bpy\n"
        f"cfg = json.loads(Path({str(cfg_path)!r}).read_text(encoding='utf-8'))\n"
        "sys.path.insert(0, cfg['base_dir'])\n"
        "sys.path.insert(0, cfg['overlay_dir'])\n"
        "res = {'ok': False}\n"
        "try:\n"
        "    sc = bpy.context.scene\n"
        "    sc.frame_set(cfg['frame'])\n"
        "    sc.render.engine = 'CYCLES'\n"
        "    try:\n"
        "        import render_preview as rp\n"
        "        rp.ensure_cycles_gpu(sc)\n"
        "    except Exception:\n"
        "        pass\n"
        "    try:\n"
        "        __import__('scn_materials').configure_lights(sc)\n"
        "    except Exception:\n"
        "        pass\n"
        "    sc.render.resolution_x = cfg['full_w']\n"
        "    sc.render.resolution_y = cfg['full_h']\n"
        "    sc.render.resolution_percentage = 100\n"
        "    sc.render.use_border = True\n"
        "    sc.render.use_crop_to_border = True\n"
        "    sc.render.border_min_x = cfg['bmin_x']\n"
        "    sc.render.border_min_y = cfg['bmin_y']\n"
        "    sc.render.border_max_x = cfg['bmax_x']\n"
        "    sc.render.border_max_y = cfg['bmax_y']\n"
        "    sc.cycles.samples = cfg['samples']\n"
        "    sc.cycles.use_denoising = cfg['denoise']\n"
        "    sc.cycles.max_bounces = cfg['max_bounces']\n"
        "    if cfg['sel_names']:\n"
        "        sel_set = set(cfg['sel_names'])\n"
        "        for o in sc.objects:\n"
        "            if o.type in {'MESH','CURVE','SURFACE','META','FONT','VOLUME'} and o.name not in sel_set:\n"
        "                if not (o.get('openxsi_rs_matte') or o.get('openxsi_shadow_catcher')):\n"
        "                    o.hide_render = True\n"
        "    if cfg['has_matte']:\n"
        "        import redshift_matte_ppg as rmp\n"
        "        rmp.render_matte_composite(\n"
        "            bpy.context, output_path=cfg['out_png'],\n"
        "            use_roto_bg=cfg['use_roto'], samples=cfg['samples'],\n"
        "            stage_preview_path=cfg['stage_png'],\n"
        "        )\n"
        "    else:\n"
        "        sc.render.film_transparent = cfg['transparent_film']\n"
        "        sc.render.image_settings.file_format = 'PNG'\n"
        "        sc.render.image_settings.color_mode = 'RGBA'\n"
        "        sc.render.filepath = cfg['out_png']\n"
        "        bpy.ops.render.render(write_still=True)\n"
        "    res = {'ok': True}\n"
        "except Exception as err:\n"
        "    res = {'ok': False, 'error': str(err), 'tb': traceback.format_exc()}\n"
        "Path(cfg['result_json']).write_text(json.dumps(res), encoding='utf-8')\n",
        encoding='utf-8',
    )

    creationflags = 0x08000000 if sys.platform == 'win32' else 0
    proc = subprocess.Popen(
        [bpy.app.binary_path, '--background', '--factory-startup', str(snap_blend), '--python', str(worker_py)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    job = {
        'proc': proc,
        'tmp_dir': tmp_dir,
        'out_png': out_png,
        'stage_png': stage_png,
        'result_json': result_json,
        'cam_border': cb,
        'started': time.monotonic(),
        'last_stage_mtime': 0.0,
        'cancelled': False,
    }
    info['job'] = job
    info['rendering'] = True
    ptr = space.as_pointer()
    area.tag_redraw()

    def _poll():
        cur_info = ACTIVE_REGIONS.get(ptr)
        if job['cancelled'] or cur_info is not info or info.get('job') is not job:
            return None
        # Find live area for redraw
        live_area = None
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == ptr:
                    live_area = a
                    break
            if live_area:
                break
        if live_area is None:
            _cancel_job(info)
            return None

        if proc.poll() is None:
            try:
                if stage_png.is_file():
                    mt = stage_png.stat().st_mtime
                    if mt > job['last_stage_mtime']:
                        job['last_stage_mtime'] = mt
                        _load_texture_into_info(info, stage_png, cb)
            except OSError:
                pass
            live_area.tag_redraw()
            return 0.15

        info['rendering'] = False
        info['job'] = None
        ok = False
        try:
            if result_json.is_file():
                rd = json.loads(result_json.read_text(encoding='utf-8'))
                ok = bool(rd.get('ok'))
        except Exception:
            pass
        if ok and out_png.is_file():
            # Keep a stable copy of the final PNG for Save As...
            keep_dir = Path(tempfile.gettempdir()) / 'openxsi_render_region_cache'
            keep_dir.mkdir(parents=True, exist_ok=True)
            keep_png = keep_dir / f'region_{ptr}.png'
            try:
                shutil.copy2(out_png, keep_png)
                _load_texture_into_info(info, keep_png, cb)
            except Exception:
                _load_texture_into_info(info, out_png, cb)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        live_area.tag_redraw()
        return None

    bpy.app.timers.register(_poll, first_interval=0.15)


def _apply_region_to_space(context, space, bounds, area=None, info=None, trigger_render=True):
    min_x, min_y, max_x, max_y = _clamp_bounds(*bounds)
    scene = context.scene

    if area is not None and _uses_composited_camera_mode(scene, space):
        # True Softimage Camera Render Region: keep viewport crisp & responsive, render exact cropped region async!
        if info is not None:
            info['mode'] = 'COMPOSITED'
            info['bounds'] = (min_x, min_y, max_x, max_y)
            # Keep viewport out of Blender's broken black-box RENDERED override
            if space.use_render_border and space.shading.type == 'RENDERED':
                space.use_render_border = False
                space.shading.type = info.get('prev_shading', 'WIREFRAME')
            if trigger_render:
                _start_camera_region_render(context, area, info)
        return (min_x, min_y, max_x, max_y)

    # Non-Camera views (Persp / Top / Front / Right): live Cycles GPU viewport render border!
    if info is not None:
        info['mode'] = 'VIEWPORT'
        if 'prev_film_transparent' not in info:
            info['prev_film_transparent'] = bool(scene.render.film_transparent)
    space.use_render_border = True
    space.render_border_min_x = min_x
    space.render_border_min_y = min_y
    space.render_border_max_x = max_x
    space.render_border_max_y = max_y
    if scene.render.engine != 'CYCLES':
        scene.render.engine = 'CYCLES'
    try:
        import render_preview as _rp
        _rp.ensure_cycles_gpu()
        if scene.cycles.preview_samples == 0 or scene.cycles.preview_samples > 128:
            scene.cycles.preview_samples = 32
        scene.cycles.use_preview_denoising = True
    except Exception:
        pass
    dm = (info.get('display_mode', 'ALPHA_RGB') if info else 'ALPHA_RGB')
    scene.render.film_transparent = (dm != 'RGB')
    space.overlay.show_overlays = True
    if space.shading.type != 'RENDERED':
        space.shading.type = 'RENDERED'
    return (min_x, min_y, max_x, max_y)


def _restore_selection_only(context, info):
    hidden_names = info.pop('hidden_objs', None)
    if not hidden_names:
        return
    sc = context.scene
    for name in hidden_names:
        o = sc.objects.get(name)
        if o is not None:
            try:
                o.hide_viewport = False
            except Exception:
                pass


def _apply_selection_only(context, info):
    _restore_selection_only(context, info)
    if not info.get('render_sel_only', False) or info.get('mode') == 'COMPOSITED':
        return
    sel = set(context.selected_objects)
    if not sel:
        return
    hidden = []
    for o in context.scene.objects:
        if o.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'GPENCIL', 'VOLUME'} and o not in sel and not o.hide_viewport:
            try:
                o.hide_viewport = True
                hidden.append(o.name)
            except Exception:
                pass
    info['hidden_objs'] = hidden


def _ensure_track_timer():
    global _TRACK_TIMER_ON
    if _TRACK_TIMER_ON or bpy.app.background:
        return
    _TRACK_TIMER_ON = True
    bpy.app.timers.register(_track_selection_tick, first_interval=0.25, persistent=True)


def _selection_screen_bounds(context, area):
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    rv = area.spaces.active.region_3d
    if not region or not rv:
        return None
    objs = [o for o in context.selected_objects if o.visible_get() and o.type in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'LATTICE', 'ARMATURE'}]
    if not objs:
        return None
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    xs, ys = [], []
    for obj in objs:
        for corner in obj.bound_box:
            p2 = location_3d_to_region_2d(region, rv, obj.matrix_world @ Vector(corner))
            if p2 is not None:
                xs.append(p2.x / max(1.0, float(region.width)))
                ys.append(p2.y / max(1.0, float(region.height)))
    if not xs:
        return None
    pad = 0.04
    return _clamp_bounds(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def _track_selection_tick():
    global _TRACK_TIMER_ON
    if not ACTIVE_REGIONS:
        _TRACK_TIMER_ON = False
        return None
    try:
        ctx = bpy.context
        if not ctx or not ctx.window_manager:
            return 0.3
        now = time.monotonic()
        any_live = False
        for ptr, info in list(ACTIVE_REGIONS.items()):
            area = None
            win = None
            for w in ctx.window_manager.windows:
                for a in w.screen.areas:
                    if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == ptr:
                        win, area = w, a
                        break
                if area:
                    break
            if area is None:
                _cancel_job(info)
                ACTIVE_REGIONS.pop(ptr, None)
                continue
            any_live = True
            if info.get('hidden'):
                continue
            space = area.spaces.active
            # Debounced auto-refresh trigger for Composited Camera Render Regions
            dirty_at = info.get('dirty_at', 0.0)
            if dirty_at and now >= dirty_at and info.get('mode') == 'COMPOSITED':
                info['dirty_at'] = 0.0
                with ctx.temp_override(window=win, screen=win.screen, area=area):
                    _start_camera_region_render(bpy.context, area, info)
            # Track Selection
            if info.get('track_selection') or bool(ctx.scene.get('openxsi_region_track_selection', False)):
                with ctx.temp_override(window=win, screen=win.screen, area=area):
                    nb = _selection_screen_bounds(bpy.context, area)
                    if nb is not None:
                        old = info['bounds']
                        if max(abs(a - b) for a, b in zip(nb, old)) > 0.012:
                            nb = _apply_region_to_space(bpy.context, space, nb, area=area, info=info)
                            info['bounds'] = nb
                            SAVED_BOUNDS[ptr] = nb
                            area.tag_redraw()
        if not any_live:
            _TRACK_TIMER_ON = False
            return None
    except Exception:
        pass
    return 0.2


def _schedule_refresh(reason='SCENE'):
    """Mark visible composited regions dirty for debounced auto-refresh (respecting Refresh Mode)."""
    if not ACTIVE_REGIONS or _SAVING_SNAPSHOT or time.monotonic() < _IGNORE_DEPSGRAPH_UNTIL:
        return
    now = time.monotonic()
    for info in ACTIVE_REGIONS.values():
        if info.get('hidden') or info.get('mode') != 'COMPOSITED':
            continue
        rm = info.get('refresh_mode', 'INTERACTIVE')
        if rm == 'MANUAL':
            continue
        if rm == 'CAM_TIME_STATE' and reason == 'SCENE':
            continue
        info['dirty_at'] = now + 0.35
    _ensure_track_timer()


@persistent
def _on_depsgraph_update(scene, depsgraph=None):
    if _SAVING_SNAPSHOT or not ACTIVE_REGIONS or time.monotonic() < _IGNORE_DEPSGRAPH_UNTIL:
        return
    if depsgraph is not None:
        # Ignore pure UI / image datablock churn; only refresh on actual scene/object/material/light/world changes
        meaningful = False
        for upd in depsgraph.updates:
            id_obj = getattr(upd, 'id', None)
            if isinstance(id_obj, (bpy.types.Object, bpy.types.Material, bpy.types.Light, bpy.types.World, bpy.types.Camera, bpy.types.Mesh, bpy.types.NodeTree)):
                meaningful = True
                break
        if not meaningful:
            return
    _schedule_refresh('SCENE')


@persistent
def _on_frame_change(scene, depsgraph=None):
    if _SAVING_SNAPSHOT or not ACTIVE_REGIONS:
        return
    _schedule_refresh('TIME')


def _enable_region(context, area, bounds=None):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None:
        prev = space.shading.type if space.shading.type != 'RENDERED' else 'WIREFRAME'
        b = bounds or SAVED_BOUNDS.get(ptr) or (0.18, 0.16, 0.82, 0.84)
        info = {
            'prev_shading': prev,
            'bounds': b,
            'hidden': False,
            'area_ptr': area.as_pointer(),
            'win_ptr': context.window.as_pointer() if context.window else 0,
            'refresh_mode': context.scene.get('openxsi_region_refresh_mode', 'INTERACTIVE'),
            'display_mode': context.scene.get('openxsi_region_display_mode', 'ALPHA_RGB'),
            'track_selection': bool(context.scene.get('openxsi_region_track_selection', False)),
            'render_sel_only': False,
            'use_pass_opts': True,
            'mode': 'COMPOSITED' if _uses_composited_camera_mode(context.scene, space) else 'VIEWPORT',
            'texture': None,
            'pixels': None,
            'rendering': False,
            'dirty_at': 0.0,
        }
        ACTIVE_REGIONS[ptr] = info
    else:
        info['hidden'] = False
        b = bounds or info['bounds']
    b = _apply_region_to_space(context, space, b, area=area, info=info, trigger_render=True)
    info['bounds'] = b
    SAVED_BOUNDS[ptr] = b
    _apply_selection_only(context, info)
    _ensure_track_timer()
    area.tag_redraw()


def _hide_region(context, area):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None:
        if space.use_render_border and space.shading.type == 'RENDERED':
            space.use_render_border = False
            space.shading.type = 'WIREFRAME'
            area.tag_redraw()
        return
    _cancel_job(info)
    SAVED_BOUNDS[ptr] = info['bounds']
    info['hidden'] = True
    _restore_selection_only(context, info)
    if info.get('mode') == 'VIEWPORT':
        space.use_render_border = False
        space.shading.type = info.get('prev_shading', 'WIREFRAME')
        if 'prev_film_transparent' in info:
            context.scene.render.film_transparent = info['prev_film_transparent']
    area.tag_redraw()


def _close_region(context, area):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.pop(ptr, None)
    if info is not None:
        _cancel_job(info)
        SAVED_BOUNDS[ptr] = info['bounds']
        _restore_selection_only(context, info)
        if info.get('mode') == 'VIEWPORT':
            space.use_render_border = False
            space.shading.type = info.get('prev_shading', 'WIREFRAME')
            if 'prev_film_transparent' in info:
                context.scene.render.film_transparent = info['prev_film_transparent']
    elif space.use_render_border and space.shading.type == 'RENDERED':
        space.use_render_border = False
        space.shading.type = 'WIREFRAME'
    area.tag_redraw()


def _refresh_region(context, area):
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is None or info.get('hidden'):
        return
    if info.get('mode') == 'COMPOSITED':
        _start_camera_region_render(context, area, info)
    else:
        _apply_region_to_space(context, space, info['bounds'], area=area, info=info)
        if space.shading.type == 'RENDERED':
            space.shading.type = 'SOLID'
            space.shading.type = 'RENDERED'
    area.tag_redraw()


def _handle_rects(x0, y0, x1, y1, scale):
    hs = 4.0 * scale
    mx = (x0 + x1) * 0.5
    my = (y0 + y1) * 0.5
    handles = [
        ('BL', x0, y0, (True, True, False, False)),
        ('BR', x1, y0, (False, True, True, False)),
        ('TR', x1, y1, (False, False, True, True)),
        ('TL', x0, y1, (True, False, False, True)),
        ('B', mx, y0, (False, True, False, False)),
        ('T', mx, y1, (False, False, False, True)),
        ('L', x0, my, (True, False, False, False)),
        ('R', x1, my, (False, False, True, False)),
    ]
    bs = 14.0 * scale
    top_btns = [
        ('MENU', x0 + 2 * scale, y1 + 2 * scale, x0 + 2 * scale + bs, y1 + 2 * scale + bs),
        ('HIDE', x0 + 4 * scale + bs, y1 + 2 * scale, x0 + 4 * scale + 2 * bs, y1 + 2 * scale + bs),
    ]
    sb_w = 7.0 * scale
    sb_h = min(54.0 * scale, max(20.0 * scale, (y1 - y0) * 0.35))
    sb_y0 = max(y0 + 8 * scale, my + 12 * scale)
    sb_y1 = min(y1 - 8 * scale, sb_y0 + sb_h)
    sample_bar = (x1 + 2 * scale, sb_y0, x1 + 2 * scale + sb_w, sb_y1) if sb_y1 > sb_y0 + 6 * scale else None
    return hs, handles, top_btns, sample_bar


def _draw_region_overlay():
    if not ACTIVE_REGIONS and _DRAG_PREVIEW is None:
        return
    ctx = bpy.context
    area = ctx.area
    region = ctx.region
    if not area or area.type != 'VIEW_3D' or not region or layout_state.is_toolbar(area):
        return
    scn = getattr(ctx, 'screen', None)
    if scn and (scn.get('openxsi_ppg_title') or scn.get('openxsi_material_manager') or scn.get('openxsi_material_window') or scn.get('openxsi_primitive_window')):
        return
    space = area.spaces.active
    ptr = space.as_pointer()
    info = ACTIVE_REGIONS.get(ptr)
    if info is not None and info.get('hidden'):
        info = None
    drag = _DRAG_PREVIEW if (_DRAG_PREVIEW and _DRAG_PREVIEW[0] == ptr) else None
    if info is None and drag is None:
        return

    scale = ctx.preferences.system.ui_scale or 1.0
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    blend = gpu.state.blend_get()
    prev_lw = gpu.state.line_width_get()
    try:
        gpu.state.blend_set('ALPHA')

        def draw_rect(x0, y0, x1, y1, col):
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            b = batch_for_shader(shader, 'TRI_FAN', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        def draw_outline(x0, y0, x1, y1, col, lw=1.5):
            gpu.state.line_width_set(lw)
            verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
            b = batch_for_shader(shader, 'LINE_STRIP', {'pos': verts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        def draw_tri(pts, col):
            b = batch_for_shader(shader, 'TRIS', {'pos': pts})
            shader.bind()
            shader.uniform_float('color', col)
            b.draw(shader)

        if info is not None:
            b = info['bounds']
            x0, y0, x1, y1 = _region_pixel_rect(region, b)

            # 1. Draw the composited Cycles GPU + Redshift Matte texture right inside the yellow box!
            tex = info.get('texture')
            if info.get('mode') == 'COMPOSITED' and tex is not None:
                cframe = _camera_frame_rect(ctx.scene, area, space)
                tb = info.get('tex_border')
                if cframe is not None and tb is not None:
                    cx0, cy0, cx1, cy1 = cframe
                    cw, ch = cx1 - cx0, cy1 - cy0
                    tx0 = cx0 + tb[0] * cw
                    ty0 = cy0 + tb[1] * ch
                    tx1 = cx0 + tb[2] * cw
                    ty1 = cy0 + tb[3] * ch
                else:
                    tx0, ty0, tx1, ty1 = x0, y0, x1, y1
                img_sh = _get_image_shader()
                dm_idx = _DISPLAY_MODE_INDEX.get(info.get('display_mode', 'ALPHA_RGB'), 0)
                batch_img = batch_for_shader(
                    img_sh, 'TRI_FAN',
                    {
                        'pos': [(tx0, ty0), (tx1, ty0), (tx1, ty1), (tx0, ty1)],
                        'texCoord': [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
                    },
                )
                img_sh.bind()
                img_sh.uniform_float('mvp', gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix())
                img_sh.uniform_int('display_mode', dm_idx)
                img_sh.uniform_sampler('img_tex', tex)
                batch_img.draw(img_sh)

            hs, handles, top_btns, sample_bar = _handle_rects(x0, y0, x1, y1, scale)

            # 2. Softimage iconic YELLOW border + dark outer hairline
            draw_outline(x0 - 1, y0 - 1, x1 + 1, y1 + 1, (0.06, 0.06, 0.06, 0.85), lw=2.0)
            draw_outline(x0, y0, x1, y1, (0.96, 0.88, 0.16, 0.98), lw=2.0)

            # Subtle Softimage updating corner brackets while background render is refreshing
            if info.get('rendering'):
                blen = 12.0 * scale
                gpu.state.line_width_set(2.0)
                br_col = (0.98, 0.96, 0.42, 0.95)
                for segs in (
                    [(x0 + 4, y1 - 4 - blen), (x0 + 4, y1 - 4), (x0 + 4 + blen, y1 - 4)],
                    [(x1 - 4 - blen, y1 - 4), (x1 - 4, y1 - 4), (x1 - 4, y1 - 4 - blen)],
                    [(x0 + 4, y0 + 4 + blen), (x0 + 4, y0 + 4), (x0 + 4 + blen, y0 + 4)],
                    [(x1 - 4 - blen, y0 + 4), (x1 - 4, y0 + 4), (x1 - 4, y0 + 4 + blen)],
                ):
                    bb = batch_for_shader(shader, 'LINE_STRIP', {'pos': segs})
                    shader.bind()
                    shader.uniform_float('color', br_col)
                    bb.draw(shader)
                # Tiny updating badge next to [▾][×]
                badge_x = x0 + 36 * scale
                badge_y = y1 + 2 * scale
                draw_rect(badge_x, badge_y, badge_x + 76 * scale, badge_y + 14 * scale, (0.16, 0.22, 0.28, 0.86))
                blf.size(0, 9.5 * scale)
                blf.color(0, 0.96, 0.92, 0.38, 1.0)
                blf.position(0, badge_x + 5 * scale, badge_y + 3 * scale, 0)
                blf.draw(0, 'Rendering...')

            # 3. 8 Blue resizing handles on corners and mid-edges
            for _name, hx, hy, _edges in handles:
                draw_rect(hx - hs, hy - hs, hx + hs, hy + hs, (0.24, 0.54, 0.92, 0.96))
                draw_outline(hx - hs, hy - hs, hx + hs, hy + hs, (0.08, 0.14, 0.24, 0.95), lw=1.0)

            # 4. Upper-left Softimage controls: [▾] menu triangle + [×] hide button
            for aid, bx0, by0, bx1, by1 in top_btns:
                draw_rect(bx0, by0, bx1, by1, (0.72, 0.71, 0.69, 0.94))
                draw_outline(bx0, by0, bx1, by1, (0.16, 0.16, 0.16, 0.95), lw=1.0)
                cx = (bx0 + bx1) * 0.5
                cy = (by0 + by1) * 0.5
                if aid == 'MENU':
                    draw_tri([(cx - 3.5 * scale, cy + 2.0 * scale), (cx + 3.5 * scale, cy + 2.0 * scale), (cx, cy - 3.0 * scale)], (0.08, 0.08, 0.08, 1.0))
                else:
                    gpu.state.line_width_set(1.6)
                    for p_a, p_b in (
                        ((cx - 3 * scale, cy - 3 * scale), (cx + 3 * scale, cy + 3 * scale)),
                        ((cx - 3 * scale, cy + 3 * scale), (cx + 3 * scale, cy - 3 * scale)),
                    ):
                        b_x = batch_for_shader(shader, 'LINES', {'pos': [p_a, p_b]})
                        shader.bind()
                        shader.uniform_float('color', (0.08, 0.08, 0.08, 1.0))
                        b_x.draw(shader)

            # 5. Right-edge blue Accuracy / Max Samples slider bar
            if sample_bar is not None:
                sx0, sy0, sx1, sy1 = sample_bar
                draw_rect(sx0, sy0, sx1, sy1, (0.20, 0.26, 0.34, 0.88))
                cur_s = max(1, min(128, int(ctx.scene.cycles.preview_samples or 32)))
                frac = math.log2(cur_s) / 7.0
                fill_y = sy0 + max(2.0, (sy1 - sy0) * frac)
                draw_rect(sx0 + 1, sy0 + 1, sx1 - 1, fill_y, (0.28, 0.62, 0.96, 0.96))
                draw_outline(sx0, sy0, sx1, sy1, (0.08, 0.12, 0.18, 0.95), lw=1.0)

            # 6. Ctrl+Hover live RGBA tooltip readout (from Softimage docs!)
            if _HOVER_RGBA is not None and _HOVER_RGBA[0] == ptr:
                _, hmx, hmy, rv_, gv_, bv_, av_ = _HOVER_RGBA
                txt = f'R:{rv_:.3f}  G:{gv_:.3f}  B:{bv_:.3f}  A:{av_:.3f}'
                blf.size(0, 10.0 * scale)
                tw, th = blf.dimensions(0, txt)
                tx = min(region.width - tw - 12 * scale, hmx + 14 * scale)
                ty = min(region.height - th - 10 * scale, hmy + 14 * scale)
                draw_rect(tx - 4 * scale, ty - 3 * scale, tx + tw + 6 * scale, ty + th + 4 * scale, (0.12, 0.12, 0.12, 0.90))
                draw_outline(tx - 4 * scale, ty - 3 * scale, tx + tw + 6 * scale, ty + th + 4 * scale, (0.96, 0.88, 0.16, 0.9), lw=1.0)
                blf.color(0, 0.96, 0.96, 0.96, 1.0)
                blf.position(0, tx, ty, 0)
                blf.draw(0, txt)

        if drag is not None:
            _, dx0, dy0, dx1, dy1 = drag
            lx0, lx1 = min(dx0, dx1), max(dx0, dx1)
            ly0, ly1 = min(dy0, dy1), max(dy0, dy1)
            draw_rect(lx0, ly0, lx1, ly1, (0.96, 0.88, 0.16, 0.12))
            draw_outline(lx0, ly0, lx1, ly1, (0.96, 0.88, 0.16, 0.98), lw=2.0)
    finally:
        gpu.state.line_width_set(prev_lw)
        gpu.state.blend_set(blend)


def _notice(context, msg):
    try:
        __import__('footer_controls').notice(context, msg)
    except Exception:
        pass


class OPENXSI_OT_render_region_tool(bpy.types.Operator):
    """Softimage Q Render Region Tool (stays active until Esc)."""
    bl_idname = 'openxsi.render_region_draw'
    bl_label = 'Render Region Tool'
    bl_description = 'Activate Softimage Render Region Tool (Q): Drag to draw, Click to close, MMB to hide/unhide, RMB to refresh, Esc to exit'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def invoke(self, context, event):
        global _TOOL_ACTIVE
        self._dragging = False
        self._area = context.area
        self._region = next((r for r in self._area.regions if r.type == 'WINDOW'), context.region)
        self._space_ptr = self._area.spaces.active.as_pointer()
        self._x0 = self._x1 = 0
        self._y0 = self._y1 = 0
        _TOOL_ACTIVE = True
        context.window.cursor_modal_set('CROSSHAIR')
        context.workspace.status_text_set('Render Region Tool (Q): LMB Drag = Draw Region | LMB Click = Close Region | MMB = Hide/Unhide | RMB = Refresh | Esc = Exit Tool')
        _notice(context, 'Render Region Tool active: Drag to draw region, Click to close, Esc to exit tool')
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _find_view_under(self, context, event):
        for a in layout_state.views(context.screen):
            if a.x <= event.mouse_x < a.x + a.width and a.y <= event.mouse_y < a.y + a.height:
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg:
                    return a, reg
        return self._area, self._region

    def _exit(self, context):
        global _DRAG_PREVIEW, _TOOL_ACTIVE
        _DRAG_PREVIEW = None
        _TOOL_ACTIVE = False
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        for a in context.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()
        return {'FINISHED'}

    def modal(self, context, event):
        global _DRAG_PREVIEW
        if event.type in {'ESC', 'WINDOW_DEACTIVATE'} and (event.type == 'WINDOW_DEACTIVATE' or event.value == 'PRESS'):
            return self._exit(context)
        if event.type == 'Q' and event.value == 'PRESS' and event.shift:
            a, _ = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                info = ACTIVE_REGIONS.get(ptr)
                if info and not info.get('hidden'):
                    _hide_region(context, a)
                else:
                    _enable_region(context, a)
            return {'RUNNING_MODAL'}

        if event.type == 'MIDDLEMOUSE' and event.value == 'PRESS':
            a, _ = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                info = ACTIVE_REGIONS.get(ptr)
                if info and not info.get('hidden'):
                    _hide_region(context, a)
                    _notice(context, 'Render Region hidden')
                else:
                    _enable_region(context, a)
                    _notice(context, 'Render Region shown')
            return {'RUNNING_MODAL'}

        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS':
            a, reg = self._find_view_under(context, event)
            if a:
                ptr = a.spaces.active.as_pointer()
                if ptr in ACTIVE_REGIONS and not ACTIVE_REGIONS[ptr].get('hidden'):
                    _refresh_region(context, a)
                    _notice(context, 'Render Region refreshed')
                    return {'RUNNING_MODAL'}
            return self._exit(context)

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            a, reg = self._find_view_under(context, event)
            if not a or not reg:
                return {'PASS_THROUGH'}
            self._area = a
            self._region = reg
            self._space_ptr = a.spaces.active.as_pointer()
            rx = event.mouse_x - reg.x
            ry = event.mouse_y - reg.y
            self._dragging = True
            self._x0 = self._x1 = rx
            self._y0 = self._y1 = ry
            _DRAG_PREVIEW = (self._space_ptr, rx, ry, rx, ry)
            a.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and self._dragging:
            rx = event.mouse_x - self._region.x
            ry = event.mouse_y - self._region.y
            self._x1, self._y1 = rx, ry
            _DRAG_PREVIEW = (self._space_ptr, self._x0, self._y0, rx, ry)
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self._dragging:
            self._dragging = False
            rx = event.mouse_x - self._region.x
            ry = event.mouse_y - self._region.y
            _DRAG_PREVIEW = None
            w = max(1.0, float(self._region.width))
            h = max(1.0, float(self._region.height))
            if abs(rx - self._x0) >= 8 and abs(ry - self._y0) >= 8:
                b = (
                    min(self._x0, rx) / w,
                    min(self._y0, ry) / h,
                    max(self._x0, rx) / w,
                    max(self._y0, ry) / h,
                )
                _enable_region(context, self._area, bounds=b)
                _notice(context, 'Render Region updated (Esc to exit Region Tool)')
            else:
                _close_region(context, self._area)
                _notice(context, 'Render Region closed')
            self._area.tag_redraw()
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}


class OPENXSI_OT_render_region_toggle(bpy.types.Operator):
    """Softimage Shift+Q: Hide / Unhide Render Region in active viewport."""
    bl_idname = 'openxsi.render_region_toggle'
    bl_label = 'Hide/Unhide Render Region'
    bl_description = 'Hide or unhide the Softimage Render Region in the active 3D viewport (Shift+Q)'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area))

    def execute(self, context):
        area = context.area
        ptr = area.spaces.active.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        if (info and not info.get('hidden')) or (info is None and area.spaces.active.use_render_border and area.spaces.active.shading.type == 'RENDERED'):
            _hide_region(context, area)
            _notice(context, 'Render Region hidden (Shift+Q to unhide)')
        else:
            _enable_region(context, area)
            _notice(context, 'Render Region shown (Shift+Q to hide, Q to redraw)')
        return {'FINISHED'}


class OPENXSI_OT_render_region_hover(bpy.types.Operator):
    """Ctrl+Hover RGBA pixel readout over a composited Render Region."""
    bl_idname = 'openxsi.render_region_hover'
    bl_label = 'Render Region RGBA Inspector'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return bool(ACTIVE_REGIONS and context.area and context.area.type == 'VIEW_3D' and context.region and context.region.type == 'WINDOW')

    def invoke(self, context, event):
        global _HOVER_RGBA
        area = context.area
        region = context.region
        space = area.spaces.active
        ptr = space.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        prev = _HOVER_RGBA
        nxt = None
        if event.ctrl and info and not info.get('hidden') and info.get('pixels') is not None:
            mx = event.mouse_x - region.x
            my = event.mouse_y - region.y
            cframe = _camera_frame_rect(context.scene, area, space)
            tb = info.get('tex_border')
            if cframe is not None and tb is not None:
                cx0, cy0, cx1, cy1 = cframe
                tx0 = cx0 + tb[0] * (cx1 - cx0)
                ty0 = cy0 + tb[1] * (cy1 - cy0)
                tx1 = cx0 + tb[2] * (cx1 - cx0)
                ty1 = cy0 + tb[3] * (cy1 - cy0)
                if tx0 <= mx <= tx1 and ty0 <= my <= ty1:
                    arr = info['pixels']
                    h, w = arr.shape[0], arr.shape[1]
                    px = max(0, min(w - 1, int((mx - tx0) / max(1.0, tx1 - tx0) * w)))
                    py = max(0, min(h - 1, int((my - ty0) / max(1.0, ty1 - ty0) * h)))
                    r, g, b, a = arr[py, px]
                    nxt = (ptr, mx, my, float(r), float(g), float(b), float(a))
        if nxt != prev:
            _HOVER_RGBA = nxt
            area.tag_redraw()
        return {'PASS_THROUGH'}


class OPENXSI_OT_render_region_interact(bpy.types.Operator):
    """Interactive border Move, 8 blue handle Resize, [▾] Menu, [×] Hide, Right-click border menu, and Max Samples bar."""
    bl_idname = 'openxsi.render_region_interact'
    bl_label = 'Render Region Interaction'
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        if _TOOL_ACTIVE or not ACTIVE_REGIONS:
            return False
        if not (context.area and context.area.type == 'VIEW_3D' and context.region and context.region.type == 'WINDOW'):
            return False
        info = ACTIVE_REGIONS.get(context.area.spaces.active.as_pointer())
        return bool(info and not info.get('hidden'))

    def invoke(self, context, event):
        global _MENU_TARGET_PTR
        area = context.area
        region = context.region
        space = area.spaces.active
        ptr = space.as_pointer()
        info = ACTIVE_REGIONS.get(ptr)
        if not info or info.get('hidden'):
            return {'PASS_THROUGH'}
        scale = context.preferences.system.ui_scale or 1.0
        mx = event.mouse_x - region.x
        my = event.mouse_y - region.y
        b = info['bounds']
        x0, y0, x1, y1 = _region_pixel_rect(region, b)
        hs, handles, top_btns, sample_bar = _handle_rects(x0, y0, x1, y1, scale)

        tol = 7.0 * scale
        near_l = abs(mx - x0) <= tol and (y0 - tol <= my <= y1 + tol)
        near_r = abs(mx - x1) <= tol and (y0 - tol <= my <= y1 + tol)
        near_b = abs(my - y0) <= tol and (x0 - tol <= mx <= x1 + tol)
        near_t = abs(my - y1) <= tol and (x0 - tol <= mx <= x1 + tol)
        on_border = (near_l or near_r or near_b or near_t)

        if event.type == 'RIGHTMOUSE':
            if on_border:
                _MENU_TARGET_PTR = ptr
                bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='OPENXSI_MT_render_region_menu')
                return {'FINISHED'}
            return {'PASS_THROUGH'}

        for aid, bx0, by0, bx1, by1 in top_btns:
            if bx0 <= mx <= bx1 and by0 <= my <= by1:
                if aid == 'HIDE':
                    _hide_region(context, area)
                    _notice(context, 'Render Region hidden (Shift+Q to unhide)')
                    return {'FINISHED'}
                if aid == 'MENU':
                    _MENU_TARGET_PTR = ptr
                    bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='OPENXSI_MT_render_region_menu')
                    return {'FINISHED'}

        if sample_bar is not None:
            sx0, sy0, sx1, sy1 = sample_bar
            if sx0 - 2 * scale <= mx <= sx1 + 2 * scale and sy0 - 2 * scale <= my <= sy1 + 2 * scale:
                self._mode = 'SAMPLES'
                self._sample_bar = sample_bar
                self._area = area
                self._region = region
                self._space = space
                self._apply_sample_drag(context, my)
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}

        htol = hs + 3.0 * scale
        for _name, hx, hy, edges in handles:
            if abs(mx - hx) <= htol and abs(my - hy) <= htol:
                self._mode = 'RESIZE'
                self._edges = edges
                self._start_mouse = (mx, my)
                self._start_bounds = b
                self._area = area
                self._region = region
                self._space = space
                context.window_manager.modal_handler_add(self)
                return {'RUNNING_MODAL'}

        if on_border:
            self._mode = 'MOVE'
            self._start_mouse = (mx, my)
            self._start_bounds = b
            self._area = area
            self._region = region
            self._space = space
            context.window.cursor_modal_set('SCROLL_XY')
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}

        return {'PASS_THROUGH'}

    def _apply_sample_drag(self, context, my):
        _, sy0, _, sy1 = self._sample_bar
        t = max(0.0, min(1.0, (my - sy0) / max(1.0, sy1 - sy0)))
        samples = max(1, min(128, int(round(2.0 ** (t * 7.0)))))
        context.scene.cycles.preview_samples = samples
        _notice(context, f'Render Region Max Samples: {samples}')
        self._area.tag_redraw()

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} or (event.type == 'LEFTMOUSE' and event.value == 'RELEASE'):
            context.window.cursor_modal_restore()
            ptr = self._space.as_pointer()
            info = ACTIVE_REGIONS.get(ptr)
            if event.type in {'ESC', 'RIGHTMOUSE'} and self._mode in {'MOVE', 'RESIZE'}:
                nb = _apply_region_to_space(context, self._space, self._start_bounds, area=self._area, info=info, trigger_render=False)
                if info:
                    info['bounds'] = nb
            elif info is not None and info.get('mode') == 'COMPOSITED':
                # Refresh composited region cleanly on release (matches Softimage docs!)
                if info.get('refresh_mode', 'INTERACTIVE') != 'MANUAL':
                    _start_camera_region_render(context, self._area, info)
            self._area.tag_redraw()
            return {'FINISHED'}
        if event.type == 'MOUSEMOVE':
            mx = event.mouse_x - self._region.x
            my = event.mouse_y - self._region.y
            if self._mode == 'SAMPLES':
                self._apply_sample_drag(context, my)
                return {'RUNNING_MODAL'}
            w = max(1.0, float(self._region.width))
            h = max(1.0, float(self._region.height))
            dx = (mx - self._start_mouse[0]) / w
            dy = (my - self._start_mouse[1]) / h
            x0, y0, x1, y1 = self._start_bounds
            if self._mode == 'MOVE':
                rw, rh = x1 - x0, y1 - y0
                nx0 = max(0.0, min(1.0 - rw, x0 + dx))
                ny0 = max(0.0, min(1.0 - rh, y0 + dy))
                nb = (nx0, ny0, nx0 + rw, ny0 + rh)
            else:
                nl, nb_, nr, nt = self._edges
                nx0 = (x0 + dx) if nl else x0
                ny0 = (y0 + dy) if nb_ else y0
                nx1 = (x1 + dx) if nr else x1
                ny1 = (y1 + dy) if nt else y1
                nb = _clamp_bounds(nx0, ny0, nx1, ny1)
            ptr = self._space.as_pointer()
            info = ACTIVE_REGIONS.get(ptr)
            # While dragging, move box immediately without spawning a subprocess per pixel!
            nb = _apply_region_to_space(context, self._space, nb, area=self._area, info=info, trigger_render=False)
            if info:
                info['bounds'] = nb
            SAVED_BOUNDS[ptr] = nb
            self._area.tag_redraw()
        return {'RUNNING_MODAL'}


class OPENXSI_OT_render_region_save(bpy.types.Operator):
    """Save the rendered Render Region image directly to disk."""
    bl_idname = 'openxsi.render_region_save'
    bl_label = 'Save Render Region As'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH', default='render_region.png')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        info = ACTIVE_REGIONS.get(ptr)
        src = info.get('last_png') if info else None
        if src and Path(src).is_file():
            dst = Path(self.filepath)
            if not dst.suffix:
                dst = dst.with_suffix('.png')
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            _notice(context, f'Saved Render Region: {dst.name}')
            return {'FINISHED'}
        self.report({'WARNING'}, 'No rendered region image cached yet')
        return {'CANCELLED'}


def _resolve_target_area(context, ptr_override=0):
    target_ptr = ptr_override or _MENU_TARGET_PTR
    if target_ptr:
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == target_ptr:
                    return a
    if context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area):
        return context.area
    for a in layout_state.views(context.screen):
        if a.spaces.active.as_pointer() in ACTIVE_REGIONS:
            return a
    views = layout_state.views(context.screen)
    return views[0] if views else None


class OPENXSI_OT_render_region_action(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_action'
    bl_label = 'Render Region Action'
    action: bpy.props.StringProperty(default='REFRESH')
    value: bpy.props.StringProperty(default='')

    def execute(self, context):
        act = self.action.upper()
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        info = ACTIVE_REGIONS.get(ptr)

        if act == 'REFRESH':
            if area and info and not info.get('hidden'):
                _refresh_region(context, area)
            else:
                for a in layout_state.views(context.screen):
                    if a.spaces.active.as_pointer() in ACTIVE_REGIONS:
                        _refresh_region(context, a)
            _notice(context, 'Render Region refreshed')
        elif act == 'HIDE' and area:
            _hide_region(context, area)
            _notice(context, 'Render Region hidden')
        elif act == 'HIDE_ALL':
            shown = [a for a in layout_state.views(context.screen) if ACTIVE_REGIONS.get(a.spaces.active.as_pointer(), {}).get('hidden') is False]
            if shown:
                for a in shown:
                    _hide_region(context, a)
                _notice(context, 'All Render Regions hidden')
            else:
                any_restored = False
                for a in layout_state.views(context.screen):
                    p_a = a.spaces.active.as_pointer()
                    if p_a in ACTIVE_REGIONS or p_a in SAVED_BOUNDS:
                        _enable_region(context, a)
                        any_restored = True
                if not any_restored and area:
                    _enable_region(context, area)
                _notice(context, 'Render Regions displayed')
        elif act == 'CLOSE' and area:
            _close_region(context, area)
            _notice(context, 'Render Region closed')
        elif act == 'COPY_ALL' and area:
            b = (info['bounds'] if info else None) or SAVED_BOUNDS.get(ptr) or (0.18, 0.16, 0.82, 0.84)
            for a in layout_state.views(context.screen):
                _enable_region(context, a, bounds=b)
            _notice(context, 'Copied Render Region to all viewports')
        elif act == 'TRACK':
            if info is not None:
                info['track_selection'] = not bool(info.get('track_selection', False))
                nxt = info['track_selection']
            else:
                nxt = not bool(context.scene.get('openxsi_region_track_selection', False))
                context.scene['openxsi_region_track_selection'] = nxt
            _ensure_track_timer()
            _notice(context, f'Render Region Track Selection: {"ON" if nxt else "OFF"}')
        elif act == 'SEL_ONLY' and info is not None:
            info['render_sel_only'] = not bool(info.get('render_sel_only', False))
            _apply_selection_only(context, info)
            if info.get('mode') == 'COMPOSITED' and area:
                _start_camera_region_render(context, area, info)
            elif area:
                area.tag_redraw()
            _notice(context, f'Render Selection Only: {"ON" if info["render_sel_only"] else "OFF"}')
        elif act == 'REFRESH_MODE':
            mode = self.value or 'INTERACTIVE'
            if info is not None:
                info['refresh_mode'] = mode
            context.scene['openxsi_region_refresh_mode'] = mode
            _notice(context, f'Render Region Refresh Mode: {dict(REFRESH_MODES).get(mode, mode)}')
        elif act == 'DISPLAY_MODE':
            dm = self.value or 'ALPHA_RGB'
            if info is not None:
                info['display_mode'] = dm
                if area:
                    if info.get('mode') == 'VIEWPORT':
                        _apply_region_to_space(context, area.spaces.active, info['bounds'], area=area, info=info)
                    area.tag_redraw()
            context.scene['openxsi_region_display_mode'] = dm
            _notice(context, f'Render Region Display: {dict(DISPLAY_MODES).get(dm, dm)}')
        elif act == 'SAVE':
            if info and info.get('last_png') and Path(info['last_png']).is_file():
                bpy.ops.openxsi.render_region_save('INVOKE_DEFAULT')
            else:
                bpy.ops.openxsi.pass_render('INVOKE_DEFAULT', animation=False, write_frame=False)
        elif act == 'OPTIONS':
            bpy.ops.openxsi.render_region_options('INVOKE_DEFAULT', space_ptr=str(ptr))
        return {'FINISHED'}


class OPENXSI_MT_render_region_refresh_mode(bpy.types.Menu):
    bl_label = 'Refresh Mode'

    def draw(self, context):
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        cur = (ACTIVE_REGIONS.get(ptr) or {}).get('refresh_mode', context.scene.get('openxsi_region_refresh_mode', 'INTERACTIVE'))
        for key, lbl in REFRESH_MODES:
            op = self.layout.operator('openxsi.render_region_action', text=lbl, icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF')
            op.action = 'REFRESH_MODE'
            op.value = key


class OPENXSI_MT_render_region_display_mode(bpy.types.Menu):
    bl_label = 'Display'

    def draw(self, context):
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        cur = (ACTIVE_REGIONS.get(ptr) or {}).get('display_mode', context.scene.get('openxsi_region_display_mode', 'ALPHA_RGB'))
        for key, lbl in DISPLAY_MODES:
            op = self.layout.operator('openxsi.render_region_action', text=lbl, icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF')
            op.action = 'DISPLAY_MODE'
            op.value = key


class OPENXSI_MT_render_region_menu(bpy.types.Menu):
    """Softimage Render Region upper-left triangle / right-click border menu."""
    bl_label = 'Render Region'

    def draw(self, context):
        layout = self.layout
        area = _resolve_target_area(context)
        ptr = area.spaces.active.as_pointer() if area else 0
        info = ACTIVE_REGIONS.get(ptr) or {}
        op = layout.operator('openxsi.render_region_action', text='Refresh'); op.action = 'REFRESH'
        layout.menu('OPENXSI_MT_render_region_refresh_mode', text='Refresh Mode')
        layout.separator()
        layout.menu('OPENXSI_MT_render_region_display_mode', text='Display')
        layout.separator()
        tr_on = bool(info.get('track_selection', context.scene.get('openxsi_region_track_selection', False)))
        op = layout.operator('openxsi.render_region_action', text='Track Selection', icon='CHECKBOX_HLT' if tr_on else 'CHECKBOX_DEHLT'); op.action = 'TRACK'
        so_on = bool(info.get('render_sel_only', False))
        op = layout.operator('openxsi.render_region_action', text='Render Selection Only', icon='CHECKBOX_HLT' if so_on else 'CHECKBOX_DEHLT'); op.action = 'SEL_ONLY'
        layout.separator()
        op = layout.operator('openxsi.render_region_action', text='Options...'); op.action = 'OPTIONS'
        op = layout.operator('openxsi.render_region_action', text='Save As...'); op.action = 'SAVE'
        layout.separator()
        op = layout.operator('openxsi.render_region_action', text='Hide Region (Shift+Q)'); op.action = 'HIDE'
        op = layout.operator('openxsi.render_region_action', text='Close Region'); op.action = 'CLOSE'


def _draw_region_ppg():
    if not PPG_STATES:
        return
    ctx = bpy.context
    win = ctx.window
    if not win:
        return
    st = PPG_STATES.get(win.as_pointer())
    if not st or not ctx.region or ctx.region.type != 'WINDOW':
        return
    p = ppg.Painter(ctx.region, ctx.preferences.system.ui_scale or 1.0)
    st['painter'] = p
    lw, lh = p.background('Render Region Options', help_topic='render-region')
    y = p.tabs(50, [('Render', 'Render'), ('Region', 'Region')], st['tab'])
    sc = ctx.scene
    sp_ptr = st.get('space_ptr', 0)
    info = ACTIVE_REGIONS.get(sp_ptr) or {}
    gx, gw = 10, max(200, lw - 20)
    ix, iw = gx + 10, gw - 20
    bx = ix + 146

    if st['tab'] == 'Render':
        p.group(gx, y, gw, 214, 'Render Region Options (Cycles GPU)')
        ry = y + 18
        p.checkbox_right(ix, ry, iw, 'use_pass', 'Use Current Pass Options', bool(info.get('use_pass_opts', True)))
        ry += 22
        rm_lbl = dict(REFRESH_MODES).get(info.get('refresh_mode', sc.get('openxsi_region_refresh_mode', 'INTERACTIVE')), 'Interactive')
        p.choice(ix, ry, iw, 'refresh_mode', 'Refresh Mode', rm_lbl, box_x=bx)
        ry += 23
        dm_lbl = dict(DISPLAY_MODES).get(info.get('display_mode', sc.get('openxsi_region_display_mode', 'ALPHA_RGB')), 'Alpha-blended RGB')
        p.choice(ix, ry, iw, 'display_mode', 'Display Mode', dm_lbl, box_x=bx)
        ry += 23
        p.slider(ix, ry, iw, 'samples', 'Max Samples (Accuracy)', float(sc.cycles.preview_samples), 1, 128, fmt='{:.0f}', box_x=bx)
        ry += 22
        p.checkbox_right(ix, ry, iw, 'denoise', 'Use Viewport Denoising', bool(sc.cycles.use_preview_denoising))
        ry += 20
        p.slider(ix, ry, iw, 'bounces', 'Max Bounces', float(sc.cycles.max_bounces), 1, 32, fmt='{:.0f}', box_x=bx)
        ry += 22
        p.checkbox_right(ix, ry, iw, 'track', 'Track Selection', bool(info.get('track_selection', sc.get('openxsi_region_track_selection', False))))
        ry += 20
        p.checkbox_right(ix, ry, iw, 'sel_only', 'Render Selection Only', bool(info.get('render_sel_only', False)))
        y += 220
        p.button(gx, y, 124, 22, 'refresh', 'Refresh Region')
        p.button(gx + 132, y, 134, 22, 'draw_box', 'Region Tool (Q)')
        p.button(gx + 274, y, 114, 22, 'close_reg', 'Hide (Shift+Q)')
    else:
        p.group(gx, y, gw, 162, 'Region Bounds (Normalized 0..1)')
        b = info.get('bounds') or SAVED_BOUNDS.get(sp_ptr) or (0.18, 0.16, 0.82, 0.84)
        ry = y + 20
        p.slider(ix, ry, iw, 'min_x', 'Left (Min X)', b[0], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_x', 'Right (Max X)', b[2], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'min_y', 'Bottom (Min Y)', b[1], 0.0, 0.95, fmt='{:.2f}', box_x=bx); ry += 24
        p.slider(ix, ry, iw, 'max_y', 'Top (Max Y)', b[3], 0.05, 1.0, fmt='{:.2f}', box_x=bx); ry += 28
        p.button(ix, ry, 118, 22, 'reset_full', 'Full Viewport')
        p.button(ix + 126, ry, 128, 22, 'close_reg', 'Hide (Shift+Q)')

    pop = st.get('popup')
    if pop:
        pk, px, py, pw, opts = pop
        ph = len(opts) * 19 + 4
        p.border_round(px, py, pw, ph, ppg.COLORS['entry_dark'], radius=2, border=ppg.COLORS['line'])
        for idx, (val, lbl) in enumerate(opts):
            oy = py + 2 + idx * 19
            p.text(px + 6, oy + 2, lbl, size=9.6, color=ppg.COLORS['entry_dark_ink'])
            p.hits.append(('POP_OPT', f'{pk}:{idx}', px, oy, px + pw, oy + 19, (pk, val)))


class OPENXSI_OT_render_region_options(bpy.types.Operator):
    bl_idname = 'openxsi.render_region_options'
    bl_label = 'Render Region Options'
    space_ptr: bpy.props.StringProperty(default='')

    def invoke(self, context, event):
        sp_ptr = int(self.space_ptr) if self.space_ptr.isdigit() else 0
        if not sp_ptr and context.area and context.area.type == 'VIEW_3D':
            sp_ptr = context.area.spaces.active.as_pointer()
        if not sp_ptr and ACTIVE_REGIONS:
            sp_ptr = next(iter(ACTIVE_REGIONS))
        win, _ = ppg.open_ppg_window(context, 'openxsi_render_region_ppg', 'Render Region Options', 416, 336)
        if win is None:
            return {'CANCELLED'}
        self._win_ptr = win.as_pointer()
        self._drag = None
        PPG_STATES[self._win_ptr] = {'tab': 'Render', 'space_ptr': sp_ptr, 'painter': None, 'popup': None}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _find_space_area(self, sp_ptr):
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and a.spaces.active.as_pointer() == sp_ptr:
                    return w, a
        return None, None

    def _apply_slider(self, context, st, key, val):
        sc = context.scene
        sp_ptr = st.get('space_ptr', 0)
        w_t, a_t = self._find_space_area(sp_ptr)
        if key == 'samples':
            sc.cycles.preview_samples = max(1, int(round(val)))
        elif key == 'bounces':
            sc.cycles.max_bounces = max(1, int(round(val)))
        elif key in {'min_x', 'max_x', 'min_y', 'max_y'} and a_t:
            b = list(ACTIVE_REGIONS.get(sp_ptr, {}).get('bounds') or SAVED_BOUNDS.get(sp_ptr) or (0.18, 0.16, 0.82, 0.84))
            b[{'min_x': 0, 'min_y': 1, 'max_x': 2, 'max_y': 3}[key]] = float(val)
            info = ACTIVE_REGIONS.get(sp_ptr)
            with context.temp_override(window=w_t, area=a_t):
                _apply_region_to_space(bpy.context, a_t.spaces.active, tuple(b), area=a_t, info=info, trigger_render=False)
            if info:
                info['bounds'] = _clamp_bounds(*b)
                info['dirty_at'] = time.monotonic() + 0.35
                _ensure_track_timer()
            a_t.tag_redraw()

    def modal(self, context, event):
        win = next((w for w in context.window_manager.windows if w.as_pointer() == self._win_ptr), None)
        st = PPG_STATES.get(self._win_ptr)
        if win is None or st is None:
            PPG_STATES.pop(self._win_ptr, None)
            ppg.clear_pointer_state(self._win_ptr)
            return {'FINISHED'}
        area = win.screen.areas[0] if win.screen.areas else None
        painter = st.get('painter')
        same = (context.window == win)
        ppg.update_pointer_state(self._win_ptr, area, painter, event, same_window=same)
        if not same:
            return {'PASS_THROUGH'}
        if event.type == 'ESC' and event.value == 'PRESS':
            if st.get('popup'):
                st['popup'] = None
                if area: area.tag_redraw()
                return {'RUNNING_MODAL'}
            PPG_STATES.pop(self._win_ptr, None)
            ppg.clear_pointer_state(self._win_ptr)
            with context.temp_override(window=win):
                bpy.ops.wm.window_close()
            return {'FINISHED'}
        if self._drag and event.type == 'MOUSEMOVE' and painter:
            key, x0, x1, vmin, vmax = self._drag
            lx = (event.mouse_x - painter.region.x) / painter.s
            t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
            self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
            if area: area.tag_redraw()
            return {'RUNNING_MODAL'}
        if self._drag and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._drag = None
            _schedule_refresh('STATE')
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and painter:
            mx = event.mouse_x - painter.region.x
            my = event.mouse_y - painter.region.y
            hit = painter.hit_test(mx, my)
            if hit:
                kind, key, x0, y0, x1, y1, extra = hit
                sc = context.scene
                sp_ptr = st.get('space_ptr', 0)
                w_t, a_t = self._find_space_area(sp_ptr)
                info = ACTIVE_REGIONS.get(sp_ptr)
                if kind == 'POP_OPT':
                    pk, val = extra
                    if pk == 'refresh_mode':
                        sc['openxsi_region_refresh_mode'] = val
                        if info is not None: info['refresh_mode'] = val
                    elif pk == 'display_mode':
                        sc['openxsi_region_display_mode'] = val
                        if info is not None:
                            info['display_mode'] = val
                            if a_t:
                                if info.get('mode') == 'VIEWPORT':
                                    with context.temp_override(window=w_t, area=a_t):
                                        _apply_region_to_space(bpy.context, a_t.spaces.active, info['bounds'], area=a_t, info=info)
                                a_t.tag_redraw()
                    st['popup'] = None
                    if area: area.tag_redraw()
                    return {'RUNNING_MODAL'}
                st['popup'] = None
                if kind == 'HELP':
                    try: __import__('openxsi_docs').open_topic(key or 'render-region')
                    except Exception: pass
                elif kind == 'TAB':
                    st['tab'] = key
                elif kind == 'CHOICE':
                    if key == 'refresh_mode':
                        st['popup'] = ('refresh_mode', x0, y1 + 1, max(160, x1 - x0), list(REFRESH_MODES))
                    elif key == 'display_mode':
                        st['popup'] = ('display_mode', x0, y1 + 1, max(160, x1 - x0), list(DISPLAY_MODES))
                elif kind == 'CHECK':
                    if key == 'denoise':
                        sc.cycles.use_preview_denoising = not bool(sc.cycles.use_preview_denoising)
                        _schedule_refresh('STATE')
                    elif key == 'use_pass' and info is not None:
                        info['use_pass_opts'] = not bool(info.get('use_pass_opts', True))
                    elif key == 'track':
                        nxt = not bool(info.get('track_selection', sc.get('openxsi_region_track_selection', False))) if info is not None else not bool(sc.get('openxsi_region_track_selection', False))
                        sc['openxsi_region_track_selection'] = nxt
                        if info is not None: info['track_selection'] = nxt
                        _ensure_track_timer()
                    elif key == 'sel_only' and info is not None:
                        info['render_sel_only'] = not bool(info.get('render_sel_only', False))
                        _apply_selection_only(context, info)
                        if info.get('mode') == 'COMPOSITED' and a_t:
                            with context.temp_override(window=w_t, area=a_t):
                                _start_camera_region_render(bpy.context, a_t, info)
                        elif a_t:
                            a_t.tag_redraw()
                elif kind == 'SLIDER':
                    vmin, vmax = extra
                    lx = mx / painter.s
                    t = max(0.0, min(1.0, (lx - x0) / max(1.0, x1 - x0)))
                    self._apply_slider(context, st, key, vmin + t * (vmax - vmin))
                    self._drag = (key, x0, x1, vmin, vmax)
                elif kind == 'BTN':
                    if key == 'refresh' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _refresh_region(bpy.context, a_t)
                    elif key == 'reset_full' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _enable_region(bpy.context, a_t, bounds=(0.02, 0.02, 0.98, 0.98))
                    elif key == 'close_reg' and a_t:
                        with context.temp_override(window=w_t, area=a_t):
                            _hide_region(bpy.context, a_t)
                    elif key == 'draw_box' and a_t:
                        reg = next((r for r in a_t.regions if r.type == 'WINDOW'), None)
                        with context.temp_override(window=w_t, area=a_t, region=reg):
                            bpy.ops.openxsi.render_region_draw('INVOKE_DEFAULT')
                if area: area.tag_redraw()
            else:
                st['popup'] = None
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}


_CLASSES = (
    OPENXSI_OT_render_region_tool,
    OPENXSI_OT_render_region_toggle,
    OPENXSI_OT_render_region_hover,
    OPENXSI_OT_render_region_interact,
    OPENXSI_OT_render_region_save,
    OPENXSI_OT_render_region_action,
    OPENXSI_MT_render_region_refresh_mode,
    OPENXSI_MT_render_region_display_mode,
    OPENXSI_MT_render_region_menu,
    OPENXSI_OT_render_region_options,
)


def register():
    global DRAW_HANDLE, PPG_DRAW_HANDLE
    for cls in _CLASSES:
        if not hasattr(bpy.types, cls.__name__):
            bpy.utils.register_class(cls)
    if not bpy.app.background:
        if DRAW_HANDLE is None:
            DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_region_overlay, (), 'WINDOW', 'POST_PIXEL')
        if PPG_DRAW_HANDLE is None:
            PPG_DRAW_HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_region_ppg, (), 'WINDOW', 'POST_PIXEL')
    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)
    if _on_frame_change not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_on_frame_change)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name, space in (('3D View', 'VIEW_3D'), ('Object Mode', 'EMPTY'), ('Mesh', 'EMPTY')):
            km = kc.keymaps.get(name) or kc.keymaps.new(name=name, space_type=space, region_type='WINDOW')
            k1 = km.keymap_items.new('openxsi.render_region_draw', 'Q', 'PRESS', shift=False, ctrl=False, alt=False, head=True)
            k2 = km.keymap_items.new('openxsi.render_region_toggle', 'Q', 'PRESS', shift=True, ctrl=False, alt=False, head=True)
            k3 = km.keymap_items.new('openxsi.render_region_interact', 'LEFTMOUSE', 'PRESS', head=True)
            k4 = km.keymap_items.new('openxsi.render_region_interact', 'RIGHTMOUSE', 'PRESS', head=True)
            k5 = km.keymap_items.new('openxsi.render_region_hover', 'MOUSEMOVE', 'ANY', head=True)
            KEYMAPS.extend([(km, k1), (km, k2), (km, k3), (km, k4), (km, k5)])
    try:
        import menu_system
        menu_system.COMMANDS['Render/Render/Regions/Region Tool'] = ('openxsi.render_region_draw', {})
        menu_system.COMMANDS['Render/Render/Regions/Hide/Unhide'] = ('openxsi.render_region_action', {'action': 'HIDE_ALL'})
        menu_system.COMMANDS['Render/Render/Regions/Refresh'] = ('openxsi.render_region_action', {'action': 'REFRESH'})
        menu_system.COMMANDS['Render/Render/Regions/Track Selection'] = ('openxsi.render_region_action', {'action': 'TRACK'})
        menu_system.COMMANDS['Render/Render/Regions/Save Region Image As...'] = ('openxsi.render_region_action', {'action': 'SAVE'})
        menu_system.COMMANDS['Render/Render/Regions/Active Viewport Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/All Options...'] = ('openxsi.render_region_options', {})
        menu_system.COMMANDS['Render/Render/Regions/Region Copy/Active Viewport to All Viewports'] = ('openxsi.render_region_action', {'action': 'COPY_ALL'})
    except Exception:
        pass


def unregister():
    global DRAW_HANDLE, PPG_DRAW_HANDLE, _TRACK_TIMER_ON
    if bpy.app.timers.is_registered(_track_selection_tick):
        bpy.app.timers.unregister(_track_selection_tick)
    _TRACK_TIMER_ON = False
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)
    if _on_frame_change in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_on_frame_change)
    for info in list(ACTIVE_REGIONS.values()):
        _cancel_job(info)
    for km, item in KEYMAPS:
        try:
            km.keymap_items.remove(item)
        except Exception:
            pass
    KEYMAPS.clear()
    if DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(DRAW_HANDLE, 'WINDOW')
        DRAW_HANDLE = None
    if PPG_DRAW_HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(PPG_DRAW_HANDLE, 'WINDOW')
        PPG_DRAW_HANDLE = None
    ACTIVE_REGIONS.clear()
    PPG_STATES.clear()
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass
