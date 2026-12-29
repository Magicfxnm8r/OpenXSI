"""Switch between the native Blender workspace and a dedicated OpenXSI workspace."""
import sys

import bpy
from bl_ui.space_topbar import TOPBAR_HT_upper_bar, TOPBAR_MT_file_import
from bl_ui.space_view3d import VIEW3D_HT_header

before = {}
changes = {}
building = False
blender_workspace = None
active_mode = None
framed_scene_screen = None
transform_tools_visible = True
FOOTER_OPERATORS = {'openxsi.bottom_mouse', 'openxsi.bottom_keyboard', 'openxsi.footer_pointer'}


def frame_imported_camera(scene, screen):
    if not (scene.get('openxsi_fabric_shaver_review') or scene.get('openxsi_imported_camera')) or scene.camera is None:
        return
    views = [area for area in screen.areas if area.type == 'VIEW_3D' and area.spaces.active.region_3d]
    if not views:
        return
    selected = [area for area in views if area.spaces.active.region_3d.view_perspective == 'CAMERA']
    if not selected:
        selected = [max(views, key=lambda area: (area.y, area.x) if screen.get('openxsi_left_toolbar') else (area.width * area.height, 0))]
    for area in selected:
        space = area.spaces.active
        space.use_local_camera = False
        space.camera = scene.camera
        space.lock_camera = True
        space.overlay.show_overlays = True
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_camera_offset = (0, 0)
        import layout_state
        layout_state.FRAME_SIZES.pop(space.as_pointer(), None)
        area.tag_redraw()

def items():
    wm = bpy.context.window_manager
    for config in (wm.keyconfigs.default, wm.keyconfigs.user, wm.keyconfigs.addon):
        if config:
            for keymap in config.keymaps:
                for item in keymap.keymap_items:
                    if item.idname in FOOTER_OPERATORS:
                        continue
                    yield (config.name, keymap.name, keymap.space_type, keymap.region_type, item.id, item.idname), item

def before_registration():
    before.update((key, item.active) for key, item in items())

def remember_xsi_keys():
    changes.clear()
    for key, item in items():
        original = before.get(key, False)
        if item.active != original:
            changes[key] = original, item.active

def set_keys(enabled):
    for key, item in items():
        if key in changes:
            item.active = changes[key][int(enabled)]
    # The OpenXSI footer uses a Console area. Its saved native click bindings
    # can precede the footer bindings, consuming clicks as text selection.
    from bottom_strip import sync_console_clicks
    sync_console_clicks(enabled)
    set_transform_tools(enabled)

def set_transform_tools(enabled):
    global transform_tools_visible
    if enabled == transform_tools_visible:
        return
    import transform_panel

    if enabled:
        for tool in transform_panel.TOOLS:
            bpy.utils.register_tool(tool, after={'builtin.move'}, separator=False, group=False)
    else:
        for tool in reversed(transform_panel.TOOLS):
            bpy.utils.unregister_tool(tool)
    transform_tools_visible = enabled

def is_xsi(context):
    return bool(context.screen and (context.screen.get('openxsi_left_toolbar') or
                                   context.screen.get('openxsi_layout_building') or context.screen.get('openxsi_floating_anim_editor')))

def is_openxsi_workspace(workspace):
    return bool(workspace.get('openxsi_switch_workspace') or any(
        screen.get('openxsi_left_toolbar') for screen in workspace.screens
    ))

def find_workspace(workspaces, *, openxsi, preferred=None):
    matches = [workspace for workspace in workspaces
               if is_openxsi_workspace(workspace) == openxsi]
    return next((workspace for workspace in matches if workspace.name == preferred),
                matches[0] if matches else None)

def sync_workspace():
    global active_mode, framed_scene_screen
    context = bpy.context
    if building or not context.window or len(context.window_manager.windows) != 1:
        return .25
    identity = (context.scene.as_pointer(), context.screen.as_pointer())
    if identity != framed_scene_screen:
        frame_imported_camera(context.scene, context.screen)
        framed_scene_screen = identity
    enabled = is_xsi(context)
    if enabled != active_mode:
        import workspace_theme
        if not enabled and active_mode:
            remember_xsi_keys()
        set_keys(enabled)
        if enabled:
            workspace_theme.apply_openxsi(reversible=True)
        else:
            workspace_theme.restore_blender()
        active_mode = enabled
    return .25

def import_entry(self, context):
    self.layout.operator('openxsi.open_softimage_scene', text='Softimage Scene (.scn)')

class Toggle(bpy.types.Operator):
    bl_idname = 'openxsi.toggle_workspace'
    bl_label = 'Switch Blender / OpenXSI'
    bl_description = 'Switch interface workspaces while keeping the same scene'

    @classmethod
    def poll(cls, context):
        return not building and context.window is not None

    def execute(self, context):
        global building, blender_workspace, active_mode
        import workspace_theme
        window = context.window
        if len(context.window_manager.windows) != 1:
            self.report({'WARNING'}, 'Close auxiliary windows before switching workspaces')
            return {'CANCELLED'}
        if is_xsi(context):
            context.workspace['openxsi_switch_workspace'] = True
            target = find_workspace(bpy.data.workspaces, openxsi=False,
                                    preferred=blender_workspace or 'Layout')
            if target is None:
                self.report({'WARNING'}, 'A Blender workspace is needed to switch back')
                return {'CANCELLED'}
            remember_xsi_keys()
            set_keys(False)
            workspace_theme.restore_blender()
            window.workspace = target
            active_mode = False
            return {'FINISHED'}

        blender_workspace = context.workspace.name
        target = find_workspace(bpy.data.workspaces, openxsi=True)
        if target is not None:
            set_keys(True)
            workspace_theme.apply_openxsi(reversible=True)
            window.workspace = target
            active_mode = True
            return {'FINISHED'}

        if sum(area.type == 'VIEW_3D' for area in context.screen.areas) != 1:
            self.report({'WARNING'}, 'Start OpenXSI from a workspace with one 3D View')
            return {'CANCELLED'}
        existing = {ws.as_pointer() for ws in bpy.data.workspaces}
        if bpy.ops.workspace.duplicate() != {'FINISHED'}:
            return {'CANCELLED'}
        building = True

        def prepare(attempt=0):
            global building
            if window not in list(bpy.context.window_manager.windows):
                building = False
                return None
            if window.workspace.as_pointer() in existing:
                target = next((ws for ws in bpy.data.workspaces if ws.as_pointer() not in existing), None)
                if target is not None:
                    window.workspace = target
                if attempt<20:
                    bpy.app.timers.register(lambda: prepare(attempt+1), first_interval=.1)
                else:
                    building = False
                return None
            window.workspace['openxsi_switch_workspace'] = True
            with bpy.context.temp_override(window=window):
                set_keys(True)
                workspace_theme.apply_openxsi(reversible=True)
                try:
                    __import__('openxsi_blender').prepare_layout()
                except Exception:
                    building = False
                    raise
            bpy.app.timers.register(finish, first_interval=.2)
            return None

        attempts = 0

        def finish():
            nonlocal attempts
            attempts += 1
            global building
            if attempts < 75 and window in list(bpy.context.window_manager.windows) and window.screen.get('openxsi_layout_building'):
                return .2
            building = False
            return None

        bpy.app.timers.register(prepare, first_interval=.1)
        return {'FINISHED'}

def register():
    global active_mode
    import xsi_layout
    import menu_system
    bpy.utils.register_class(Toggle)
    TOPBAR_MT_file_import.append(import_entry)
    menu_system.CATALOG['File/Import'].insert(0,'Softimage Scene (.scn)')
    menu_system.COMMANDS['File/Import/Softimage Scene (.scn)'] = ('openxsi.open_softimage_scene', {})

    def left(self, context):
        if is_xsi(context):
            xsi_layout.top_left(self, context)
        else:
            xsi_layout.ORIGINALS[TOPBAR_HT_upper_bar,'draw_left'](self, context)

    def right(self, context):
        if is_xsi(context):
            xsi_layout.top_right(self, context)
        else:
            xsi_layout.ORIGINALS[TOPBAR_HT_upper_bar,'draw_right'](self, context)
        row = self.layout.row(align=True)
        row.ui_units_x = 5
        row.operator(Toggle.bl_idname, text='Blender' if is_xsi(context) else 'OpenXSI',
                             depress=is_xsi(context))

    def header(self, context):
        if is_xsi(context):
            xsi_layout.header(self, context)
        else:
            xsi_layout.ORIGINALS[VIEW3D_HT_header,'draw'](self, context)

    TOPBAR_HT_upper_bar.draw_left = left
    TOPBAR_HT_upper_bar.draw_right = right
    VIEW3D_HT_header.draw = header

    remember_xsi_keys()
    if '--blender-first' in sys.argv:
        set_keys(False)
        active_mode = False
        if not bpy.app.background:
            bpy.app.timers.register(sync_workspace, first_interval=.25, persistent=True)




