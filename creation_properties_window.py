import bpy

FLAG = 'openxsi_dedicated_properties'


def prepare_area(context, window):
    screen = window.screen
    screen[FLAG] = True
    area = screen.areas[0]
    area.type = 'PROPERTIES'
    area.spaces.active.show_properties_scene = True
    area.spaces.active.show_region_header = False
    attempts = 0

    def finish():
        nonlocal attempts
        ctx = bpy.context
        if window not in list(ctx.window_manager.windows) or area.type != 'PROPERTIES':
            return None
        with ctx.temp_override(window=window, area=area, region=None):
            try:
                area.spaces.active.context = 'SCENE'
            except TypeError:
                # Blender only exposes the Tool tab before certain duplicated areas draw.
                attempts += 1
                return .05 if attempts < 20 else None
            if any(region.type == 'NAVIGATION_BAR' and region.width > 1 for region in area.regions):
                bpy.ops.screen.region_toggle(region_type='NAVIGATION_BAR')
        area.tag_redraw()
        return None

    if finish() is not None:
        bpy.app.timers.register(finish, first_interval=.05)


def _all_panel_subclasses(cls):
    out = []
    for sub in cls.__subclasses__():
        out.append(sub)
        out.extend(_all_panel_subclasses(sub))
    return out


def _suppress_stock_scene_panels():
    from bl_ui import properties_scene, space_properties

    def dedicated_panel_poll(original):
        def poll(cls, context):
            if context.screen and context.screen.get(FLAG):
                return False
            return original(context) if original is not None else True
        return classmethod(poll)

    candidates = set(properties_scene.classes) | {space_properties.PROPERTIES_PT_options}
    for panel in _all_panel_subclasses(bpy.types.Panel):
        if getattr(panel, 'bl_space_type', '') == 'PROPERTIES':
            ctx = getattr(panel, 'bl_context', '')
            name = getattr(panel, 'bl_idname', '') or panel.__name__
            if ctx in {'scene', ''} and not name.startswith('OPENXSI_'):
                candidates.add(panel)
    for panel in candidates:
        if issubclass(panel, bpy.types.Panel) and not getattr(panel, '_openxsi_poll_wrapped', False):
            panel.poll = dedicated_panel_poll(getattr(panel, 'poll', None))
            panel._openxsi_poll_wrapped = True


def register():
    _suppress_stock_scene_panels()
    if not bpy.app.background:
        bpy.app.timers.register(lambda: (_suppress_stock_scene_panels(), None)[1], first_interval=0.6)


def set_caption(handle, title):
    if handle:
        import window_chrome
        _, types, user, _, _ = window_chrome._api()
        user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
        user.SetWindowTextW(handle, title)


def open_properties(context, flag, title, width, height, *, remember_handle=False):
    from sphere_window import native_windows

    from object_settings import PROPERTY_FLAGS, remember_selection, reuse_window, set_settings_window

    managed = flag in PROPERTY_FLAGS
    if managed:
        previous = reuse_window(context)
        if previous is not None:
            screen = previous.screen
            screen[flag] = True
            screen['openxsi_ppg_title'] = title
            prepare_area(context, previous)
            handle = screen.get('openxsi_settings_hwnd')
            if handle:
                import window_chrome
                _, types, user, _, _ = window_chrome._api()
                user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
                user.SetWindowTextW(handle, title)
                window_chrome.invalidate()
            remember_selection(context, screen)
            return screen
    existing = {window.as_pointer() for window in context.window_manager.windows}
    handles = native_windows()
    source = max((area for area in context.screen.areas if area.type == 'VIEW_3D'),
                 key=lambda area: area.width * area.height, default=context.area)
    with context.temp_override(area=source, region=next(r for r in source.regions if r.type == 'WINDOW')):
        result = bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
    windows = [window for window in context.window_manager.windows if window.as_pointer() not in existing]
    if result != {'FINISHED'} or len(windows) != 1:
        return None
    window = windows[0]
    screen = window.screen
    screen[flag] = True
    screen['openxsi_ppg_title'] = title
    for key in ('openxsi_left_toolbar', 'openxsi_right_panel', 'openxsi_layout_building'):
        screen.pop(key, None)
    prepare_area(context, window)
    new_handles = native_windows() - handles
    handle = next(iter(new_handles)) if len(new_handles) == 1 else None
    if handle is not None:
        import window_chrome
        api, types, user, _, _ = window_chrome._api()
        user.SetWindowTextW.argtypes = [types.HWND, types.LPCWSTR]
        user.SetWindowPos.argtypes = [types.HWND, types.HWND, api.c_int, api.c_int, api.c_int, api.c_int, types.UINT]
        user.SetWindowTextW(handle, title)
        import quit_guard
        quit_guard.watch_editor(handle)
        screen['openxsi_settings_hwnd'] = handle
        window_chrome.invalidate()
        scale = context.preferences.system.ui_scale
        try:
            import window_geometry as wg
            wg.apply_and_track(f'CreationProps:{flag}', handle, default_w=round(width*scale), default_h=round(height*scale))
        except Exception:
            user.SetWindowPos(handle, None, 0, 0, round(width*scale), round(height*scale), 0x16)
    if managed:
        set_settings_window(screen, handle, None)
        remember_selection(context, screen)
    return screen




