"""Viewport arrangements and navigation for the existing four-view workbench."""
import bpy
import layout_state

PRESETS = {
    'STANDARD': ('TOP', 'CAMERA', 'FRONT', 'RIGHT'),
    'ORTHOGRAPHIC': ('TOP', 'BOTTOM', 'FRONT', 'RIGHT'),
    'OPPOSITE': ('BOTTOM', 'PERSP', 'BACK', 'LEFT'),
    'PERSPECTIVES': ('FREE_TOP', 'FREE_FRONT', 'FREE_RIGHT', 'FREE_BACK'),
}
ACTIONS = {
    'STANDARD': 'Top / Camera / Front / Right',
    'ORTHOGRAPHIC': 'Top / Bottom / Front / Right',
    'OPPOSITE': 'Bottom / Perspective / Back / Left',
    'PERSPECTIVES': 'Four Free Perspectives',
    'PAN': 'Match View Center',
    'ZOOM': 'Match View Distance',
    'POSE': 'Match View Orientation',
    'DISPLAY': 'Match Display Mode',
    'FRAME_ALL': 'Frame All in Every View',
    'FRAME_SELECTED': 'Frame Selection in Every View',
    **{letter: f'Maximize / Restore View {letter}' for letter in 'ABCD'},
    'PROJECTION': 'Toggle Perspective / Orthographic',
    'CAMERA_BORDER': 'Refit Camera Border',
}

def views(screen):
    return sorted(layout_state.views(screen), key=lambda area: (-area.y, area.x))

def run(context, action):
    screen = context.screen
    areas = views(screen)
    source = context.area
    if source not in areas:
        return False
    space = source.spaces.active
    view = space.region_3d
    if action in PRESETS:
        if len(areas) != 4:
            return False
        axes = PRESETS[action]
        if 'CAMERA' in axes:
            camera_space = areas[axes.index('CAMERA')].spaces.active
            camera = (camera_space.camera if camera_space.use_local_camera else None) or context.scene.camera
            if camera is None or camera.type != 'CAMERA':
                return False
        for area, axis in zip(areas, axes):
            region = next(region for region in area.regions if region.type == 'WINDOW')
            with context.temp_override(area=area, region=region):
                if axis.startswith('FREE_'):
                    bpy.ops.openxsi.view(axis=axis[5:])
                    area.spaces.active.region_3d.view_perspective = 'PERSP'
                else:
                    bpy.ops.openxsi.view(axis=axis)
    elif action in 'ABCD' and len(action) == 1:
        if screen.show_fullscreen:
            return 'FINISHED' in bpy.ops.screen.screen_full_area()
        if len(areas) != 4:
            return False
        with context.temp_override(area=areas['ABCD'.index(action)]):
            return 'FINISHED' in bpy.ops.screen.screen_full_area()
    elif action == 'PROJECTION':
        if view.view_perspective == 'CAMERA':
            return False
        view.view_perspective = 'ORTHO' if view.view_perspective == 'PERSP' else 'PERSP'
    elif action == 'CAMERA_BORDER':
        if view.view_perspective != 'CAMERA':
            return False
        view.view_camera_offset = (0, 0)
        layout_state.FRAME_SIZES.pop(space.as_pointer(), None)
    else:
        if action == 'FRAME_SELECTED' and not context.selected_objects:
            return False
        if action in {'PAN', 'ZOOM', 'POSE'} and view.view_perspective == 'CAMERA':
            return False
        changed = False
        for area in areas:
            peer = area.spaces.active
            target = peer.region_3d
            if action == 'DISPLAY':
                __import__('wire_display').configure(peer, space.shading.type)
            elif target.view_perspective == 'CAMERA':
                continue
            elif action in {'FRAME_ALL', 'FRAME_SELECTED'}:
                region = next(region for region in area.regions if region.type == 'WINDOW')
                with context.temp_override(area=area, region=region):
                    operator = bpy.ops.view3d.view_all if action == 'FRAME_ALL' else bpy.ops.view3d.view_selected
                    if not operator.poll() or 'FINISHED' not in operator():
                        continue
            elif area == source:
                continue
            elif action == 'PAN':
                target.view_location = view.view_location
            elif action == 'ZOOM':
                target.view_distance = view.view_distance
            elif action == 'POSE':
                target.view_rotation = view.view_rotation
                target.view_perspective = view.view_perspective
            changed = True
        if not changed:
            return False
    for area in views(context.screen):
        area.tag_redraw()
    return True

class ViewTools(bpy.types.Operator):
    bl_idname = 'openxsi.view_tools_452'
    bl_label = 'Viewport Layout and Navigation'
    action: bpy.props.EnumProperty(items=[(key, label, '') for key, label in ACTIONS.items()])

    @classmethod
    def poll(cls, context):
        return bool(context.screen and context.area in views(context.screen))

    def execute(self, context):
        if run(context, self.action):
            return {'FINISHED'}
        self.report({'INFO'}, 'This command requires a compatible viewport, layout or selection')
        return {'CANCELLED'}

class ViewToolsMenu(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_view_tools_452'
    bl_label = 'Layout and Navigation'

    def draw(self, context):
        self.layout.operator_context = 'EXEC_DEFAULT'
        for action, label in ACTIONS.items():
            if action in {'PAN', 'A', 'PROJECTION'}:
                self.layout.separator()
            self.layout.operator(ViewTools.bl_idname, text=label).action = action

CLASSES = (ViewTools, ViewToolsMenu)
KEYS = []

def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    addon = bpy.context.window_manager.keyconfigs.addon
    if addon:
        keymap = addon.keymaps.new(name='3D View', space_type='VIEW_3D', region_type='WINDOW')
        for index, action in enumerate('ABCD', 1):
            item = keymap.keymap_items.new(ViewTools.bl_idname, ('ONE', 'TWO', 'THREE', 'FOUR')[index-1], 'PRESS', ctrl=True, alt=True)
            item.properties.action = action
            KEYS.append((keymap, item))

def unregister():
    for keymap, item in KEYS:
        keymap.keymap_items.remove(item)
    KEYS.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

