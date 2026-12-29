"""Shared identification of the dedicated left workflow editor."""
import bpy
TOOLBAR_SPACES=set()
REGION_TOGGLE_BACKUP=None

def is_toolbar(area):
    if not area or area.type != 'VIEW_3D':
        return False
    if area.spaces.active.as_pointer() in TOOLBAR_SPACES:
        return True

    # Loaded screens have new space pointers. Recover the toolbar by the shared
    # vertical edge, even when neighboring panes are no longer 3D editors.
    screen = next((screen for screen in bpy.data.screens if area in screen.areas[:]), None)
    if not screen or not screen.get('openxsi_left_toolbar') or area.width >= 260:
        return False
    if not screen.get('openxsi_optional_module', True):
        return False
    edge = area.x + area.width
    top = area.y + area.height
    neighbors = [pane for pane in screen.areas
                 if abs(pane.x - edge) <= 4 and pane.y < top and pane.y + pane.height > area.y]
    return bool(neighbors and area.x == min(pane.x for pane in screen.areas)
                and abs(min(pane.y for pane in neighbors) - area.y) <= 4
                and abs(max(pane.y + pane.height for pane in neighbors) - top) <= 4)


def views(screen):return [a for a in screen.areas if a.type=='VIEW_3D' and not is_toolbar(a)]


def view_camera(context):
    space=context.space_data
    camera=space.camera if space.use_local_camera else context.scene.camera
    return camera if camera and camera.type=='CAMERA' else None

def camera_orbit_pivot(context,camera):
    """Use the actual interest, rather than a fixed-distance point behind it."""
    dg=context.evaluated_depsgraph_get()
    for con in camera.constraints:
        if con.type in {'TRACK_TO','DAMPED_TRACK','LOCKED_TRACK'} and not con.mute and con.influence>0 and con.target:
            return con.target.evaluated_get(dg).matrix_world.translation.copy()
    if camera.get('openxsi_primitive_kind')=='Camera' and not camera.get('openxsi_primitive',{}).get('autoupdatecoidist',True):
        from mathutils import Vector
        matrix=camera.evaluated_get(dg).matrix_world
        return matrix.translation-matrix.to_quaternion()@Vector((0,0,camera['openxsi_primitive']['interestdist']))
    from mathutils import Vector
    selected=[o for o in context.selected_objects if o!=camera and o.type not in {'CAMERA','LIGHT'} and not o.get('openxsi_camera_role')]
    points=[]
    for obj in selected:
        evaluated=obj.evaluated_get(dg)
        if obj.type=='EMPTY':points.append(evaluated.matrix_world.translation.copy())
        else:points.extend(evaluated.matrix_world@Vector(p) for p in evaluated.bound_box)
    if points:return sum(points,Vector())/len(points)
    return context.space_data.region_3d.view_location.copy()


def sync_camera_view(context):
    camera=view_camera(context)
    if camera is None:return
    rv=context.space_data.region_3d
    from mathutils import Vector
    rv.view_rotation=camera.matrix_world.to_quaternion()
    rv.view_location=camera.matrix_world.translation-rv.view_rotation @ Vector((0,0,rv.view_distance))


def apply_camera_view(context,camera):
    from mathutils import Matrix,Vector
    rv=context.space_data.region_3d
    position=rv.view_location+rv.view_rotation @ Vector((0,0,rv.view_distance))
    camera.matrix_world=Matrix.LocRotScale(position,rv.view_rotation,camera.matrix_world.to_scale())
    context.view_layer.update()
    rv.view_perspective='CAMERA'
    if camera.get('openxsi_primitive_kind')=='Camera' and camera.get('openxsi_primitive',{}).get('autokey'):__import__('camera_parameters').save_keys(camera)


def camera_view(context,camera=None):
    """A viewport camera can differ from the scene's render camera."""
    camera=camera or view_camera(context)
    if camera is None or camera.type!='CAMERA':return False
    space=context.space_data
    space.use_local_camera=True
    space.camera=camera
    space.lock_camera=True
    camera.data.show_passepartout=True
    camera.data.passepartout_alpha=.45
    sync_camera_view(context)
    space.region_3d.view_perspective='CAMERA'
    space.region_3d.view_camera_zoom=0
    space.region_3d.view_camera_offset=(0,0)
    FRAME_SIZES.pop(space.as_pointer(),None)
    return True


FRAME_SIZES={}
def fit_camera_frames():
    # Refit on resize/maximize and aspect changes, never move or relens the camera.
    live=set()
    for window in bpy.context.window_manager.windows:
        for area in views(window.screen):
            space=area.spaces.active;rv=space.region_3d
            if rv.view_perspective!='CAMERA':continue
            region=next((r for r in area.regions if r.type=='WINDOW'),None)
            if not region or region.width<2 or region.height<2:continue
            camera=space.camera if space.use_local_camera else window.scene.camera
            if not camera or camera.type!='CAMERA':continue
            render=window.scene.render;key=space.as_pointer();live.add(key)
            signature=(region.width,region.height,camera.as_pointer(),render.resolution_x,render.resolution_y,render.pixel_aspect_x,render.pixel_aspect_y)
            if FRAME_SIZES.get(key)!=signature:
                from bpy_extras.view3d_utils import location_3d_to_region_2d
                from math import sqrt
                points=[location_3d_to_region_2d(region,rv,camera.matrix_world @ v) for v in camera.data.view_frame(scene=window.scene)]
                if any(p is None for p in points):continue
                width=max(p.x for p in points)-min(p.x for p in points)
                height=max(p.y for p in points)-min(p.y for p in points)
                if width<1 or height<1:continue
                header=next((r for r in area.regions if r.type=='HEADER'),None)
                inset=header.height if (header and region.y<=header.y<region.y+region.height) else 0
                available_width = region.width - 4
                available_height = region.height - inset - 4
                if available_width <= 0 or available_height <= 0:
                    continue
                factor=min(available_width/width,available_height/height)
                rv.view_camera_zoom=max(-30,min(600,50*(sqrt(factor)*(sqrt(2)+rv.view_camera_zoom/50)-sqrt(2))))
                rv.view_camera_offset=(0,0)
                FRAME_SIZES[key]=signature;area.tag_redraw()
    for key in list(FRAME_SIZES):
        if key not in live:FRAME_SIZES.pop(key,None)
    return .2


def hide_native_viewport_panels(window):
    """Keep edge-drag/N-key sidebars out of the dedicated OpenXSI viewports."""
    screen=window.screen
    if not (screen.get('openxsi_left_toolbar',False) or window.workspace.name.startswith('OpenXSI')):return
    for area in screen.areas:
        if area.type!='VIEW_3D':continue
        space=area.spaces.active;changed=False
        for prop in ['show_region_ui','show_region_toolbar','show_region_tool_header']:
            if getattr(space,prop):setattr(space,prop,False);changed=True
        if changed:area.tag_redraw()


REGION_BINDINGS=[]

def disable_native_region_drags():
    """Disable the command that opens/resizes hidden regions in this isolated app.

    This blocks ACTIONZONE_REGION before it can reveal a panel; auto-close is
    only a fallback for loaded files with panels already open.
    """
    for kc in bpy.context.window_manager.keyconfigs:
        for km in kc.keymaps:
            for item in km.keymap_items:
                sidebar_toggle=(item.idname=='wm.context_toggle' and km.name.startswith('3D View') and getattr(item.properties,'data_path','') in {'space_data.show_region_ui','space_data.show_region_toolbar'})
                if item.active and (item.idname=='screen.region_scale' or sidebar_toggle):
                    REGION_BINDINGS.append(item);item.active=False

def restore_native_region_drags():
    for item in REGION_BINDINGS:
        try:item.active=True
        except (ReferenceError,RuntimeError):pass
    REGION_BINDINGS.clear()


EDGE_KEYMAPS=[]

def is_viewport_sidebar_edge(c,event):
    if not c.area or c.area.type!='VIEW_3D' or is_toolbar(c.area):return False
    region=next((r for r in c.area.regions if r.type=='WINDOW'),None)
    if not region:return False
    if any(r.type in {'HEADER','TOOL_HEADER'} and r.x<=event.mouse_x<r.x+r.width and r.y<=event.mouse_y<r.y+r.height for r in c.area.regions):return False
    x=event.mouse_x-region.x;y=event.mouse_y-region.y
    return region.width-14<=x<=region.width-2 and 0<=y<region.height


class OPENXSI_OT_block_region_edge(bpy.types.Operator):
    bl_idname='openxsi.block_region_edge';bl_label='OpenXSI Viewport Edge'
    @classmethod
    def poll(cls,c):
        return bool(c.area and c.area.type=='VIEW_3D' and not is_toolbar(c.area) and (c.screen.get('openxsi_left_toolbar',False) or c.workspace.name.startswith('OpenXSI')))
    def invoke(self,c,event):
        return {'FINISHED'} if is_viewport_sidebar_edge(c,event) else {'PASS_THROUGH'}

def register_region_input():
    global REGION_TOGGLE_BACKUP
    apps=bpy.context.preferences.apps
    if REGION_TOGGLE_BACKUP is None:REGION_TOGGLE_BACKUP=apps.show_regions_visibility_toggle
    if apps.show_regions_visibility_toggle:apps.show_regions_visibility_toggle=False
    bpy.utils.register_class(OPENXSI_OT_block_region_edge)
    kc=bpy.context.window_manager.keyconfigs.user
    km=kc.keymaps.get('User Interface') or kc.keymaps.new(name='User Interface',space_type='EMPTY',region_type='WINDOW')
    item=km.keymap_items.new('openxsi.block_region_edge','LEFTMOUSE','PRESS',head=True)
    EDGE_KEYMAPS.append((km,item))
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name,space in [('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY')]:
            km=kc.keymaps.new(name=name,space_type=space,region_type='WINDOW')
            item=km.keymap_items.new('openxsi.block_region_edge','LEFTMOUSE','PRESS',head=True)
            EDGE_KEYMAPS.append((km,item))

def unregister_region_input():
    global REGION_TOGGLE_BACKUP
    if REGION_TOGGLE_BACKUP is not None:
        bpy.context.preferences.apps.show_regions_visibility_toggle=REGION_TOGGLE_BACKUP
        REGION_TOGGLE_BACKUP=None
    for km,item in EDGE_KEYMAPS:
        try:km.keymap_items.remove(item)
        except (ReferenceError,RuntimeError):pass
    EDGE_KEYMAPS.clear()
    bpy.utils.unregister_class(OPENXSI_OT_block_region_edge)
