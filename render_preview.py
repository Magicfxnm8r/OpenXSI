"""Live scene-rendered viewport controls for Cycles and EEVEE."""
import bpy
import time
import layout_state

ENGINES = {'CYCLES': 'Cycles', 'BLENDER_EEVEE': 'EEVEE'}


def ensure_cycles_gpu(scene=None):
    """Enable all available Cycles GPUs (prefers OptiX on NVIDIA for GPU AI denoising + fast multi-GPU)."""
    try:
        addon = bpy.context.preferences.addons.get('cycles')
        if addon is None:
            return None, []
        cp = addon.preferences
        chosen_backend = None
        enabled_names = []

        for backend in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                cp.compute_device_type = backend
                cp.refresh_devices()
                gpu_devs = [d for d in cp.devices if d.type == backend]
                if gpu_devs:
                    for d in cp.devices:
                        d.use = (d.type == backend)
                    chosen_backend = backend
                    enabled_names = [d.name for d in gpu_devs]
                    break
            except Exception:
                continue

        if chosen_backend:
            targets = [scene] if scene is not None else list(bpy.data.scenes)
            for sc in targets:
                if sc is not None and hasattr(sc, 'cycles'):
                    sc.cycles.device = 'GPU'
                    # Use fast OptiX GPU denoiser for interactive previews (sub-second on GTX 1080 Ti; CPU OIDN adds ~10s per matte pass)
                    if chosen_backend == 'OPTIX':
                        try:
                            sc.cycles.denoiser = 'OPTIX'
                        except (TypeError, ValueError):
                            pass
                    if hasattr(sc.cycles, 'denoising_use_gpu'):
                        sc.cycles.denoising_use_gpu = True
                    if hasattr(sc.render, 'use_persistent_data'):
                        sc.render.use_persistent_data = True
        return chosen_backend, enabled_names
    except Exception:
        return None, []


def target(context):
    if context.screen is None:
        return None
    import xsi_explorer
    views = layout_state.views(context.screen)
    area = context.area if context.area in views else __import__('xsi_layout').target_view(context)
    if area and not xsi_explorer.state(area):
        return area
    return next((view for view in views if not xsi_explorer.state(view)), None)


def active(context):
    area = target(context)
    return bool(area and area.spaces.active.shading.type == 'RENDERED')


def apply(context, action='CURRENT'):
    area = target(context)
    if area is None:
        raise ValueError('Open a 3D viewport to use Render Preview')
    render = context.scene.render
    rendered = area.spaces.active.shading.type == 'RENDERED'
    stop = action == 'STOP' or (action == 'TOGGLE' and rendered)
    if stop:
        if rendered:
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with context.temp_override(area=area, region=region):
                if 'FINISHED' not in bpy.ops.view3d.toggle_shading(type='RENDERED'):
                    raise ValueError('The viewport could not exit Render Preview')
    else:
        engine = action if action in ENGINES else render.engine
        if engine not in ENGINES:
            raise ValueError('Select Cycles or EEVEE in Scene Render Options')
        if render.engine != engine:
            render.engine = engine
        if engine == 'CYCLES':
            ensure_cycles_gpu(context.scene)
        __import__('scn_materials').configure_lights(context.scene)
        if not rendered:
            # Let Blender remember the previous viewport shading mode.
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with context.temp_override(area=area, region=region):
                if 'FINISHED' not in bpy.ops.view3d.toggle_shading(type='RENDERED'):
                    raise ValueError('The viewport could not start Render Preview')
    area.tag_redraw()


_pending_preview = None
_active_matte_job = None
_INTERNAL_UPDATE = False
_IGNORE_DEPSGRAPH_UNTIL = 0.0
_LAST_RENDERED_FP = None
_AUTO_REFRESH_TIMER = None
_AUTO_REFRESH_DEADLINE = 0.0
_AUTO_REFRESH_DIRTY = False


def _scene_render_fingerprint(scene):
    """Fast deterministic fingerprint of render-affecting scene/light/material/world/matte state.
    Prevents spurious depsgraph timers or internal preview setup from ever causing restart loops.
    """
    if scene is None:
        return None
    parts = [
        int(scene.frame_current),
        round(float(scene.view_settings.exposure), 4),
        round(float(scene.view_settings.gamma), 4),
        int(getattr(scene, 'openxsi_preview_percent', 50) or 50),
        int(scene.cycles.samples),
        int(scene.cycles.max_bounces),
        bool(scene.render.use_motion_blur),
        round(float(scene.render.motion_blur_shutter), 4),
        scene.openxsi_pass_active if hasattr(scene, 'openxsi_pass_active') else '',
    ]
    cam = scene.camera
    if cam is not None:
        parts.append((cam.name, tuple(round(v, 4) for v in cam.matrix_world.translation),
                      tuple(round(v, 4) for v in cam.rotation_euler),
                      round(float(getattr(cam.data, 'lens', 0.0)), 3),
                      bool(getattr(cam.data, 'show_background_images', False))))
    w = scene.world
    if w is not None:
        w_sig = [w.name, str(w.get('openxsi_native_environment', ''))]
        if w.use_nodes and w.node_tree:
            for n in w.node_tree.nodes:
                if n.type == 'BACKGROUND':
                    w_sig.append((n.name, round(float(n.inputs['Strength'].default_value), 4),
                                  tuple(round(x, 4) for x in n.inputs['Color'].default_value[:3])))
                elif n.type == 'MAPPING':
                    w_sig.append((n.name,
                                  tuple(round(x, 4) for x in n.inputs['Location'].default_value),
                                  tuple(round(x, 4) for x in n.inputs['Rotation'].default_value),
                                  tuple(round(x, 4) for x in n.inputs['Scale'].default_value)))
                elif n.type == 'VECTOR_MATH' and n.operation == 'SCALE':
                    w_sig.append((n.name, round(float(n.inputs['Scale'].default_value), 4)))
                elif n.type == 'TEX_ENVIRONMENT':
                    im = n.image
                    w_sig.append((n.name, n.projection, im.name if im else '',
                                  im.colorspace_settings.name if im else '',
                                  str(im.get('openxsi_clip_props', '')) if im else ''))
        parts.append(tuple(w_sig))
    for o in scene.objects:
        if o.type == 'LIGHT':
            d = o.data
            parts.append((
                'L', o.name, bool(o.hide_render),
                tuple(round(v, 3) for v in o.matrix_world.translation),
                tuple(round(v, 3) for v in o.rotation_euler),
                str(d.type),
                round(float(d.energy), 4),
                tuple(round(c, 4) for c in d.color),
                round(float(getattr(d, 'shadow_soft_size', 0.0)), 4),
                round(float(getattr(d, 'spot_size', 0.0)), 4),
                round(float(getattr(d, 'spot_blend', 0.0)), 4),
                bool(getattr(d, 'use_shadow', True)),
                str(o.get('openxsi_rs_light', '')),
                bool(o.get('openxsi_rs_matte_illuminator', False)),
            ))
        elif o.type == 'MESH':
            parts.append((
                'M', o.name, bool(o.hide_render), bool(o.is_shadow_catcher),
                tuple(round(v, 3) for v in o.matrix_world.translation),
                tuple(round(v, 3) for v in o.rotation_euler),
                tuple(round(v, 3) for v in o.scale),
                str(o.get('openxsi_rs_matte', '')),
                str(o.get('openxsi_rs_mesh', '')),
                tuple(sl.material.name if sl.material else '' for sl in o.material_slots),
            ))
    for m in bpy.data.materials:
        if m.users <= 0 or m.name.startswith('_OpenXSI_'):
            continue
        ms = [m.name]
        if m.use_nodes and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type in {'BSDF_PRINCIPLED', 'BSDF_GLOSSY', 'MIX_SHADER', 'BUMP', 'DISPLACEMENT'}:
                    vals = []
                    for inp in n.inputs:
                        if not inp.is_linked and hasattr(inp, 'default_value'):
                            dv = inp.default_value
                            if isinstance(dv, (int, float)):
                                vals.append(round(float(dv), 4))
                            elif hasattr(dv, '__len__'):
                                vals.append(tuple(round(float(x), 4) for x in dv[:3]))
                    ms.append((n.name, tuple(vals)))
        parts.append(tuple(ms))
    return hash(repr(parts))


def preview_queued():
    return _pending_preview is not None and bpy.app.timers.is_registered(_pending_preview)


def is_rendering():
    return bool(bpy.app.is_job_running('RENDER') or _active_matte_job is not None)


def cancel_active_preview():
    """Terminate any in-flight background matte preview cleanly."""
    global _active_matte_job
    job = _active_matte_job
    _active_matte_job = None
    if job is None:
        return False
    proc = job.get('proc')
    if proc is not None:
        try:
            if proc.poll() is None:
                proc.terminate()
        except Exception:
            pass
    tmp_dir = job.get('tmp_dir')
    if tmp_dir is not None:
        import shutil
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass
    return True


def notify_scene_changed(scene=None, *, force=False):
    """Softimage live-preview trigger: restarts unlocked Preview ONLY when actual render state changed."""
    global _AUTO_REFRESH_TIMER, _AUTO_REFRESH_DEADLINE, _AUTO_REFRESH_DIRTY
    if _INTERNAL_UPDATE or bpy.app.background:
        return
    if not force and time.monotonic() < _IGNORE_DEPSGRAPH_UNTIL:
        return
    win = _find_preview_window()
    if win is None:
        return
    import render_preview_ui as rpu
    if rpu.is_locked(win):
        return
    sc = scene or win.scene or bpy.context.scene
    cur_fp = _scene_render_fingerprint(sc)
    if not force and _LAST_RENDERED_FP is not None and cur_fp == _LAST_RENDERED_FP:
        return
    # Cancel any stale background render; NEVER mutate bpy.data inside depsgraph_update_post!
    if _active_matte_job is not None:
        cancel_active_preview()
        rw, rh, _fw, _fh, pct = preview_dimensions(sc)
        rpu.set_session_progress(win, 0.04, f'Scene updated — restarting Preview ({rw} x {rh}, {pct}%)...', rendering=True)
    _AUTO_REFRESH_DIRTY = True
    _AUTO_REFRESH_DEADLINE = time.monotonic() + 0.85

    def _run_auto_refresh():
        global _AUTO_REFRESH_TIMER, _AUTO_REFRESH_DIRTY
        if not _AUTO_REFRESH_DIRTY:
            _AUTO_REFRESH_TIMER = None
            return None
        rem = _AUTO_REFRESH_DEADLINE - time.monotonic()
        if rem > 0.02:
            return min(0.15, rem)
        _AUTO_REFRESH_DIRTY = False
        _AUTO_REFRESH_TIMER = None
        w_cur = _find_preview_window()
        if w_cur is None or rpu.is_locked(w_cur):
            return None
        sc_now = w_cur.scene or bpy.context.scene
        if _LAST_RENDERED_FP is not None and _scene_render_fingerprint(sc_now) == _LAST_RENDERED_FP:
            return None
        origin = next((w for w in bpy.context.window_manager.windows if w != w_cur and getattr(w, 'workspace', None) and w.screen and any(a.type == 'VIEW_3D' for a in w.screen.areas)), w_cur)
        area = next((a for a in origin.screen.areas if a.type == 'VIEW_3D'), origin.screen.areas[0])
        reg = next((r for r in area.regions if r.type == 'WINDOW'), None)
        try:
            with bpy.context.temp_override(window=origin, area=area, region=reg):
                render_window(bpy.context, preview=True)
        except Exception:
            pass
        return None

    if _AUTO_REFRESH_TIMER is None or not bpy.app.timers.is_registered(_AUTO_REFRESH_TIMER):
        _AUTO_REFRESH_TIMER = _run_auto_refresh
        bpy.app.timers.register(_run_auto_refresh, first_interval=0.2)


def on_depsgraph_update(scene, depsgraph):
    """Auto-restart unlocked Render Preview when render-affecting scene/material/light/world/camera state actually changes."""
    if _INTERNAL_UPDATE or bpy.app.background or time.monotonic() < _IGNORE_DEPSGRAPH_UNTIL:
        return
    win = _find_preview_window()
    if win is None:
        return
    import render_preview_ui as rpu
    if rpu.is_locked(win):
        return
    notify_scene_changed(scene)


def _resolved_base_resolution(scene):
    """Return full Scene/Pass render pixel dimensions (width, height) before preview scaling."""
    try:
        import pass_manager as pm
        p = pm.active(scene)
        if p is not None:
            src = scene.openxsi_pass_scene if p.use_scene_resolution else p
            w = int(getattr(src, 'width', 0) or 0)
            h = int(getattr(src, 'height', 0) or 0)
            pct = int(getattr(src, 'percentage', 100) or 100)
            if w > 0 and h > 0:
                return max(4, w * pct // 100), max(4, h * pct // 100)
    except Exception:
        pass
    r = scene.render
    return (
        max(4, int(r.resolution_x * r.resolution_percentage // 100)),
        max(4, int(r.resolution_y * r.resolution_percentage // 100)),
    )


def preview_dimensions(scene, scale_percent=None):
    """Return (pw, ph, full_w, full_h, pct) applying 5%..100% Preview Scale."""
    full_w, full_h = _resolved_base_resolution(scene)
    if scale_percent is None:
        pct = int(getattr(scene, 'openxsi_preview_percent', 50) or 50)
    else:
        pct = int(scale_percent)
    pct = max(5, min(100, pct))
    pw = max(4, round(full_w * pct / 100.0))
    ph = max(4, round(full_h * pct / 100.0))
    cap = int(getattr(scene, 'openxsi_preview_size', 0) or 0)
    if cap > 0 and max(pw, ph) > cap:
        sf = cap / float(max(pw, ph))
        pw = max(4, round(pw * sf))
        ph = max(4, round(ph * sf))
    return pw, ph, full_w, full_h, pct


def render_window(context, engine=None, animation=False, write_frame=False, *, preview=False, scale_percent=None):
    global _pending_preview
    if preview and _active_matte_job is not None:
        cancel_active_preview()
    if is_rendering() or preview_queued():
        raise ValueError('A render is already running or queued')
    if not preview or bpy.app.background:
        return _render_window(context, engine, animation, write_frame, preview=preview, scale_percent=scale_percent)

    window = context.window
    scene = context.scene

    def start_preview():
        if window not in bpy.context.window_manager.windows[:] or window.scene != scene:
            return None
        if bpy.app.is_job_running('RENDER_PREVIEW') or bpy.app.is_job_running('SHADER_COMPILATION'):
            return .1
        area = next((area for area in window.screen.areas if area.type == 'VIEW_3D'), None)
        region = next((region for region in area.regions if region.type == 'WINDOW'), None) if area else None
        with bpy.context.temp_override(window=window, area=area, region=region):
            try:
                result = _render_window(bpy.context, engine, animation, write_frame, preview=True, scale_percent=scale_percent)
                if 'CANCELLED' in result:
                    __import__('footer_controls').notice(bpy.context, 'Render Preview was cancelled')
            except (ValueError, RuntimeError, TypeError) as error:
                __import__('footer_controls').notice(bpy.context, str(error))
        return None

    # The menu must release its temporary context before the render operator starts.
    _pending_preview = start_preview
    bpy.app.timers.register(start_preview, first_interval=.05)
    return {'FINISHED'}


def fit_preview_window(before, native_before, image_size, owner=None):
    """Size the separate result window once its image region exists."""
    import sys

    deadline = time.monotonic() + 2
    frame_ready = False

    def fit():
        nonlocal frame_ready
        windows = [window for window in bpy.context.window_manager.windows
                   if window.as_pointer() not in before]
        targets = [(window, area, region) for window in windows for area in window.screen.areas
                   if area.type == 'IMAGE_EDITOR' and area.spaces.active.image
                   and (area.spaces.active.image.type == 'RENDER_RESULT' or window.screen.get('openxsi_render_preview_window'))
                   for region in area.regions if region.type == 'WINDOW' and region.width > 0]
        if len(targets) != 1:
            return .05 if time.monotonic() < deadline else None
        window, area, region = targets[0]
        ratio = 1.0
        if sys.platform == 'win32':
            handles = __import__('sphere_window').native_windows() - native_before
            if len(handles) != 1:
                return .05 if time.monotonic() < deadline else None
            import window_chrome
            ct, wt, user, _, _ = window_chrome._api()
            handle = next(iter(handles))
            user.GetWindowLongPtrW.argtypes = [wt.HWND, ct.c_int]
            user.GetWindowLongPtrW.restype = ct.c_ssize_t
            user.SetWindowLongPtrW.argtypes = [wt.HWND, ct.c_int, ct.c_ssize_t]
            user.SetWindowLongPtrW.restype = ct.c_ssize_t
            user.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ct.c_int, ct.c_int,
                                          ct.c_int, ct.c_int, wt.UINT]
            if not frame_ready:
                if owner in native_before:
                    user.SetWindowLongPtrW(handle, -8, owner)
                style = user.GetWindowLongPtrW(handle, -16)  # GWL_STYLE
                thick_frame = 0x00040000  # WS_THICKFRAME
                frame_ready = True
                if style and not style & thick_frame:
                    user.SetWindowLongPtrW(handle, -16, style | thick_frame)
                    # Recalculate the non-client frame before measuring the editor.
                    user.SetWindowPos(handle, None, 0, 0, 0, 0, 0x0037)
                    return .1

            user.GetWindowRect.argtypes = [wt.HWND, ct.POINTER(wt.RECT)]
            user.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
            user.MonitorFromWindow.restype = wt.HANDLE

            class MonitorInfo(ct.Structure):
                _fields_ = [('size', wt.DWORD), ('monitor', wt.RECT),
                            ('work', wt.RECT), ('flags', wt.DWORD)]

            user.GetMonitorInfoW.argtypes = [wt.HANDLE, ct.POINTER(MonitorInfo)]
            rect, info = wt.RECT(), MonitorInfo()
            info.size = ct.sizeof(info)
            monitor = user.MonitorFromWindow(handle, 2)
            if not user.GetWindowRect(handle, ct.byref(rect)) or not user.GetMonitorInfoW(monitor, ct.byref(info)):
                return None
            extra_w = max(0, rect.right - rect.left - region.width)
            scale = float(bpy.context.preferences.system.ui_scale or 1.0)
            image_w, image_h = image_size
            top_h = 26.0 if image_w >= 780 else 50.0
            chrome_h = round((top_h + 20.0) * scale)
            extra_h = max(0, rect.bottom - rect.top - region.height) + chrome_h
            work = info.work
            ratio = min(1.0, max(1, work.right-work.left-extra_w)/image_w,
                        max(1, work.bottom-work.top-extra_h)/image_h)
            width = max(round(520 * scale), min(work.right-work.left, round(image_w*ratio) + extra_w))
            height = min(work.bottom-work.top, round(image_h*ratio) + extra_h)
            x = max(work.left, min(rect.left, work.right-width))
            y = max(work.top, min(rect.top, work.bottom-height))
            try:
                import window_geometry as wg
                if wg.get_saved('RenderPreview') is not None:
                    wg.apply_and_track('RenderPreview', handle, default_w=width, default_h=height)
                else:
                    if not user.SetWindowPos(handle, None, x, y, width, height, 0x0004 | 0x0010):
                        return None
                    wg.track('RenderPreview', handle)
            except Exception:
                if not user.SetWindowPos(handle, None, x, y, width, height, 0x0004 | 0x0010):
                    return None
            __import__('render_preview_ui').set_hwnd(window, handle)
            try:
                __import__('quit_guard').watch_editor(handle)
            except Exception:
                pass

        def zoom():
            if window in bpy.context.window_manager.windows[:] and area in window.screen.areas[:]:
                with bpy.context.temp_override(window=window, area=area, region=region):
                    if bpy.ops.image.view_zoom_ratio.poll():
                        bpy.ops.image.view_zoom_ratio(ratio=ratio)
            return None

        bpy.app.timers.register(zoom, first_interval=.1)
        return None

    bpy.app.timers.register(fit, first_interval=.05)

def _open_preview_window(origin, result_image, size, pass_name, matte_bg=False):
    import sys
    before = {window.as_pointer() for window in bpy.context.window_manager.windows}
    native_before, owner = set(), None
    if sys.platform == 'win32':
        from sphere_window import native_windows
        from window_chrome import _api

        native_before = native_windows()
        _, wt, user, _, _ = _api()
        user.GetForegroundWindow.restype = wt.HWND
        foreground = user.GetForegroundWindow()
        if foreground in native_before:
            owner = foreground
        elif len(native_before) == 1:
            owner = next(iter(native_before))
    source_area = next((area for area in origin.screen.areas if area.type == 'VIEW_3D'), None)
    if source_area is None or result_image is None:
        return None
    source_region = next((region for region in source_area.regions if region.type == 'WINDOW'), None)
    if source_region is None:
        return None
    with bpy.context.temp_override(window=origin, area=source_area, region=source_region):
        bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    result_window = next((window for window in bpy.context.window_manager.windows
                          if window.as_pointer() not in before), None)
    if result_window is None:
        return None
    editor = result_window.screen.areas[0]
    editor.type = 'IMAGE_EDITOR'
    editor.spaces.active.image = result_image
    result_window.screen['openxsi_pass_switch_exempt'] = True
    __import__('render_preview_ui').attach(
        result_window, size,
        pass_name=pass_name or 'Render Preview',
        matte_bg=matte_bg,
    )
    fit_preview_window(before, native_before, size, owner)
    return result_window


def _should_auto_matte_preview(scene):
    try:
        import redshift_matte_ppg as rmp
        return rmp.has_active_matte(scene)
    except Exception:
        return False


def _find_preview_window():
    for win in bpy.context.window_manager.windows:
        if not getattr(win, 'workspace', None):
            continue
        if win.screen and win.screen.get('openxsi_render_preview_window') and win.screen.areas:
            return win
    return None


def _ensure_blank_preview_image(w, h):
    """Return a clean dark blank canvas matching the target aspect ratio (clears stale previous preview!)."""
    global _INTERNAL_UPDATE
    _INTERNAL_UPDATE = True
    try:
        bw = max(8, min(128, int(w)))
        bh = max(8, int(round(bw * float(h) / max(1.0, float(w)))))
        img = bpy.data.images.get('_OpenXSI_Preview_Blank')
        if img is not None and (img.size[0] != bw or img.size[1] != bh):
            bpy.data.images.remove(img)
            img = None
        if img is None:
            img = bpy.data.images.new('_OpenXSI_Preview_Blank', width=bw, height=bh, alpha=True)
            img.generated_color = (0.14, 0.14, 0.14, 1.0)
        return img
    finally:
        _INTERNAL_UPDATE = False


def _start_async_matte_preview(context, origin, rw, rh, pct, pass_name, samples=12):
    """Run Redshift Matte Composite in a background Blender process so OpenXSI never freezes."""
    global _active_matte_job, _INTERNAL_UPDATE, _IGNORE_DEPSGRAPH_UNTIL, _LAST_RENDERED_FP, _AUTO_REFRESH_DIRTY
    import json
    import shutil
    import subprocess
    import sys
    import tempfile
    from pathlib import Path
    import render_preview_ui as rpu

    cancel_active_preview()
    _AUTO_REFRESH_DIRTY = False
    _LAST_RENDERED_FP = _scene_render_fingerprint(context.scene)
    _IGNORE_DEPSGRAPH_UNTIL = time.monotonic() + 1.2

    # Immediately clear previous preview image to a fresh dark canvas (matches Softimage!)
    blank = _ensure_blank_preview_image(rw, rh)
    prev_win = _find_preview_window()
    init_status = f'Rendering Preview ({rw} x {rh}, {pct}%) — preparing scene...'
    _INTERNAL_UPDATE = True
    try:
        if prev_win is not None:
            rpu.update_session_image(prev_win, blank, (rw, rh), status=init_status, rendering=True, progress=0.06)
            preview_win = prev_win
        else:
            preview_win = _open_preview_window(origin, blank, (rw, rh), pass_name, matte_bg=True)
            if preview_win is not None:
                rpu.set_session_progress(preview_win, 0.06, init_status, rendering=True)
    finally:
        _INTERNAL_UPDATE = False

    tmp_dir = Path(tempfile.mkdtemp(prefix='openxsi_prev_job_'))
    tmp_blend = tmp_dir / 'scene_snapshot.blend'
    job_json = tmp_dir / 'job.json'
    status_file = tmp_dir / 'status.json'
    stage_png = tmp_dir / 'stage_preview.png'
    result_file = tmp_dir / 'result.json'
    out_png = tmp_dir / 'matte_composite.png'

    # Temporarily suspend save AND depsgraph handlers during the internal preview snapshot so
    # UI/depsgraph handlers never re-enter scene_graph_update_tagged() mid-save (fixes BKE_view_layer_synced_ensure crash!).
    saved_pre = list(bpy.app.handlers.save_pre)
    saved_post = list(bpy.app.handlers.save_post)
    saved_deg_pre = list(bpy.app.handlers.depsgraph_update_pre)
    saved_deg_post = list(bpy.app.handlers.depsgraph_update_post)
    _INTERNAL_UPDATE = True
    try:
        bpy.app.handlers.save_pre.clear()
        bpy.app.handlers.save_post.clear()
        bpy.app.handlers.depsgraph_update_pre.clear()
        bpy.app.handlers.depsgraph_update_post.clear()
        bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend), copy=True, relative_remap=True)
    except Exception as err:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if preview_win is not None:
            rpu.set_session_progress(preview_win, 0.0, f'Preview snapshot failed: {err}', rendering=False)
        raise
    finally:
        bpy.app.handlers.save_pre[:] = saved_pre
        bpy.app.handlers.save_post[:] = saved_post
        bpy.app.handlers.depsgraph_update_pre[:] = saved_deg_pre
        bpy.app.handlers.depsgraph_update_post[:] = saved_deg_post
        _INTERNAL_UPDATE = False

    root_dir = Path(__file__).resolve().parent
    worker_py = root_dir / 'preview_matte_worker.py'
    job_data = {
        'root': str(root_dir),
        'width': int(rw),
        'height': int(rh),
        'frame': int(context.scene.frame_current),
        'pass_name': pass_name,
        'samples': int(samples),
        'use_roto_bg': True,
        'output_path': str(out_png),
        'stage_preview_path': str(stage_png),
        'status_path': str(status_file),
        'result_path': str(result_file),
    }
    job_json.write_text(json.dumps(job_data), encoding='utf-8')
    status_file.write_text(json.dumps({'stage': f'Rendering Preview ({rw} x {rh}, {pct}%)...', 'pct': 0.10}), encoding='utf-8')

    cflags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
    proc = subprocess.Popen(
        [
            bpy.app.binary_path,
            '--background',
            '--factory-startup',
            str(tmp_blend),
            '--python',
            str(worker_py),
            '--',
            str(job_json),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=cflags,
    )
    started_at = time.monotonic()
    my_job = {
        'proc': proc,
        'tmp_dir': tmp_dir,
        'win_ptr': preview_win.as_pointer() if preview_win else 0,
        'rw': rw,
        'rh': rh,
        'pct': pct,
        'last_stage_mtime': 0.0,
    }
    _active_matte_job = my_job
    rpu._redraw_toolbars(context)

    def _swap_preview_png(win_t, src_png, fw, fh, *, rendering_flag, prog_val, status_txt):
        global _INTERNAL_UPDATE, _IGNORE_DEPSGRAPH_UNTIL
        _INTERNAL_UPDATE = True
        try:
            final_png = Path(tempfile.gettempdir()) / ('openxsi_matte_preview_stage.png' if rendering_flag else 'openxsi_matte_preview_latest.png')
            shutil.copy2(src_png, final_png)
            old_img = bpy.data.images.get('OpenXSI Matte Composite')
            comp_img = bpy.data.images.load(str(final_png), check_existing=False)
            rpu.update_session_image(win_t, comp_img, (fw, fh), status=status_txt, rendering=rendering_flag, progress=prog_val)
            if old_img is not None and old_img != comp_img:
                try:
                    bpy.data.images.remove(old_img)
                except Exception:
                    pass
            comp_img.name = 'OpenXSI Matte Composite'
        finally:
            _INTERNAL_UPDATE = False
            _IGNORE_DEPSGRAPH_UNTIL = time.monotonic() + 0.5

    def _poll():
        global _active_matte_job
        if _active_matte_job is not my_job:
            # Superseded or cancelled cleanly by a newer edit/preview!
            return None
        win = next((w for w in bpy.context.window_manager.windows if w.as_pointer() == my_job['win_ptr']), None)
        if win is None:
            cancel_active_preview()
            rpu._redraw_toolbars(bpy.context)
            return None

        if proc.poll() is None:
            elapsed = time.monotonic() - started_at
            stage = 'Rendering...'
            prog_v = 0.12
            try:
                if status_file.is_file():
                    raw_s = status_file.read_text(encoding='utf-8').strip()
                    if raw_s.startswith('{'):
                        sd = json.loads(raw_s)
                        stage = str(sd.get('stage', stage))
                        prog_v = float(sd.get('pct', prog_v))
                    elif raw_s:
                        stage = raw_s
            except (OSError, ValueError):
                pass
            msg = f'{stage}  [{rw}x{rh} @ {pct}%, {elapsed:.0f}s]'
            # Live progressive stage reveal (Beauty -> Beauty+Shadows) as passes finish!
            try:
                if stage_png.is_file():
                    mt = stage_png.stat().st_mtime
                    if mt > my_job['last_stage_mtime']:
                        my_job['last_stage_mtime'] = mt
                        _swap_preview_png(win, stage_png, rw, rh, rendering_flag=True, prog_val=prog_v, status_txt=msg)
                        return 0.2
            except OSError:
                pass
            rpu.set_session_progress(win, prog_v, msg, rendering=True)
            return 0.2

        # Background render finished!
        _active_matte_job = None
        try:
            res = json.loads(result_file.read_text(encoding='utf-8')) if result_file.is_file() else {'ok': False, 'error': 'Worker exited without result'}
        except Exception as err:
            res = {'ok': False, 'error': str(err)}

        if res.get('ok') and out_png.is_file():
            fw = int(res.get('width', rw))
            fh = int(res.get('height', rh))
            _swap_preview_png(win, out_png, fw, fh, rendering_flag=False, prog_val=1.0, status_txt='')
        else:
            rpu.set_session_progress(win, 0.0, f"Preview error: {res.get('error', 'unknown')}", rendering=False)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        rpu._redraw_toolbars(bpy.context)
        return None

    bpy.app.timers.register(_poll, first_interval=0.2)
    return {'FINISHED'}


def _render_window(context, engine=None, animation=False, write_frame=False, *, preview=False, scale_percent=None):
    global _INTERNAL_UPDATE, _IGNORE_DEPSGRAPH_UNTIL
    if is_rendering():
        raise ValueError('A render is already running')
    _INTERNAL_UPDATE = True
    try:
        __import__('pass_manager').prepare_render(context,engine)
        engine = context.scene.render.engine
        if context.scene.camera is None:
            raise ValueError('Choose a render camera before rendering')
        if is_rendering():
            raise ValueError('A render is already running')
        context.scene.render.engine = engine
        if engine == 'CYCLES':
            ensure_cycles_gpu(context.scene)
        __import__('scn_materials').configure_lights(context.scene)
    finally:
        _INTERNAL_UPDATE = False
        _IGNORE_DEPSGRAPH_UNTIL = time.monotonic() + 1.0

    # Full Redshift Matte Options pipeline across Preview, Current Frame, and Current Pass!
    if engine == 'CYCLES' and _should_auto_matte_preview(context.scene):
        import redshift_matte_ppg as rmp
        from pathlib import Path
        render_scene = context.scene
        render = render_scene.render
        origin = context.window
        if preview and not animation and not write_frame and not bpy.app.background:
            rw, rh, _fw, _fh, pct = preview_dimensions(render_scene, scale_percent)
            pass_name = render_scene.openxsi_pass_active or 'Render Preview'
            return _start_async_matte_preview(context, origin, rw, rh, pct, pass_name, samples=12)
        if write_frame or animation:
            frames_info = __import__('pass_manager').begin_animation(render_scene) if animation else None
            prev_frame = render_scene.frame_current
            try:
                f_list = (
                    range(render_scene.frame_start, render_scene.frame_end + 1, max(1, render_scene.frame_step))
                    if animation else [render_scene.frame_current]
                )
                last_out = None
                for fr in f_list:
                    render_scene.frame_set(fr)
                    fp = Path(render.frame_path(frame=fr))
                    if fp.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.tif', '.tiff', '.exr'}:
                        fp = fp.with_suffix('.png')
                    res = rmp.render_matte_composite(context, output_path=str(fp), use_roto_bg=True)
                    last_out = res
                if last_out and not bpy.app.background and origin in bpy.context.window_manager.windows[:]:
                    comp_img = bpy.data.images.get('OpenXSI Matte Composite') or bpy.data.images.load(str(last_out[0]), check_existing=False)
                    _open_preview_window(
                        origin, comp_img, (last_out[1], last_out[2]),
                        render_scene.openxsi_pass_active or 'Render Pass',
                        matte_bg=True,
                    )
            finally:
                render_scene.frame_set(prev_frame)
                __import__('pass_manager').end_animation(render_scene, frames_info)
            return {'FINISHED'}

    frames = __import__('pass_manager').begin_animation(context.scene) if animation else None
    preferences = context.preferences.view
    previous = preferences.render_display_type
    # Keep the native result window out of renderer startup for desktop previews.
    deferred_view = preview and not bpy.app.background
    preferences.render_display_type = 'NONE' if deferred_view else 'WINDOW'
    origin = context.window
    finished = False

    def mark_finished(scene):
        nonlocal finished
        if scene == render_scene:
            finished = True
    started = time.monotonic()
    render_scene = context.scene
    render = render_scene.render
    output_prefix = render.filepath
    prev_use_border = bool(render.use_border)
    preview_settings = None
    if preview:
        preview_settings = (render.resolution_x, render.resolution_y,
                            render.resolution_percentage, render_scene.cycles.samples)

    def restore():
        if deferred_view and mark_finished in bpy.app.handlers.render_complete:
            bpy.app.handlers.render_complete.remove(mark_finished)
        preferences.render_display_type = previous
        render.filepath = output_prefix
        render.use_border = prev_use_border
        if preview_settings is not None:
            (render.resolution_x, render.resolution_y,
             render.resolution_percentage, render_scene.cycles.samples) = preview_settings
        __import__('pass_manager').end_animation(render_scene, frames)

    try:
        # Never let an active viewport Render Region crop a full-frame Render Preview / Pass Render
        if prev_use_border and bool(__import__('render_region').ACTIVE_REGIONS):
            render.use_border = False
        if preview_settings is not None:
            pw, ph, _fw, _fh, _pct = preview_dimensions(render_scene, scale_percent)
            render.resolution_x = pw
            render.resolution_y = ph
            render.resolution_percentage = 100
            if engine == 'CYCLES':
                render_scene.cycles.samples = min(render_scene.cycles.samples, 8)
        if write_frame:
            render_scene.render.filepath = render_scene.render.frame_path()
        if deferred_view:
            bpy.app.handlers.render_complete.append(mark_finished)
        mode = 'EXEC_DEFAULT' if bpy.app.background else 'INVOKE_DEFAULT'
        result = bpy.ops.render.render(mode, layer=render_scene.openxsi_pass_active,
                                       animation=animation, write_still=write_frame)
    except Exception:
        restore()
        raise

    def restore_display():
        if bpy.app.is_job_running('RENDER') or time.monotonic() - started < 2:
            return .25
        size = (max(1, render.resolution_x * render.resolution_percentage // 100),
                max(1, render.resolution_y * render.resolution_percentage // 100))
        restore()
        if deferred_view and finished and origin in bpy.context.window_manager.windows[:]:
            try:
                _open_preview_window(
                    origin, bpy.data.images.get('Render Result'), size,
                    render_scene.openxsi_pass_active or 'Render Preview',
                    matte_bg=False,
                )
            finally:
                preferences.render_display_type = previous
        return None

    if 'RUNNING_MODAL' in result:
        bpy.app.timers.register(restore_display, first_interval=.25)
    else:
        restore()
    return result


class RenderPreview(bpy.types.Operator):
    bl_idname = 'openxsi.render_preview'
    bl_label = 'Render Preview Size'
    bl_description = 'Render the current camera in a separate resizable preview window'
    action: bpy.props.EnumProperty(items=[
        ('CURRENT', 'Current Renderer', ''),
        *[(engine, label, '') for engine, label in ENGINES.items()],
        ('STOP', 'Stop Preview', ''),
    ])
    scale_percent: bpy.props.IntProperty(
        name='Preview Size',
        description='Percentage of Scene/Pass render resolution (5% to 100%)',
        default=50,
        min=5,
        max=100,
        subtype='PERCENTAGE',
    )
    ask_scale: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return bool(context.window and context.scene and context.scene.camera)

    def invoke(self, context, event):
        if self.action == 'STOP' or not self.ask_scale or bpy.app.background:
            return self.execute(context)
        cur = int(getattr(context.scene, 'openxsi_preview_percent', 50) or 50)
        self.scale_percent = max(5, min(100, cur))
        try:
            import softimage_submenus
            if softimage_submenus.open_preview_scale_ppg(context, self.action) == {'FINISHED'}:
                return {'FINISHED'}
        except Exception:
            pass
        return context.window_manager.invoke_props_dialog(self, width=320)

    def draw(self, context):
        layout = self.layout
        pw, ph, full_w, full_h, pct = preview_dimensions(context.scene, self.scale_percent)
        layout.prop(self, 'scale_percent', text='Preview Size (%)', slider=True)
        box = layout.box()
        box.label(text=f'Preview Resolution: {pw} x {ph}  ({pct}% of {full_w} x {full_h})')

    def execute(self, context):
        try:
            if self.action == 'STOP':
                apply(context, self.action)
                return {'FINISHED'}
            if hasattr(context.scene, 'openxsi_preview_percent'):
                context.scene.openxsi_preview_percent = max(5, min(100, int(self.scale_percent)))
            engine = self.action if self.action in ENGINES else None
            return render_window(context, engine, preview=True, scale_percent=int(self.scale_percent))
        except (ValueError, RuntimeError, TypeError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}
