"""Open XSI - Blender 0.605. Uses Blender tools; does not emulate XSI file formats."""
import math
import bpy
import menu_system
import orbit_cursor
import rotoscope
import layout_state
import xsi_layout
import navigation_widget
import right_panel
import playback_ui
import proportional_preview
from mathutils import Quaternion, Vector

bl_info = {"name": "Open XSI - Blender", "author": "OpenXSI prototype",
           "version": (0, 528, 0), "blender": (5, 3, 0), "category": "3D View"}
KEYMAPS = []
LABELS = {}
NAVIGATION = {}

def wrap_coordinates(region,x,y,padding=12):
    left=region.x+padding;right=region.x+region.width-padding
    bottom=region.y+padding;top=region.y+region.height-padding
    if right<=left or top<=bottom:return None
    nx=right-1 if x<=left else left+1 if x>=right else x
    ny=top-1 if y<=bottom else bottom+1 if y>=top else y
    return (int(nx),int(ny)) if (nx,ny)!=(x,y) else None

def orbit(rotation, dx, dy):
    yaw = Quaternion((0, 0, 1), -dx * 0.006)
    pitch = Quaternion(rotation @ Vector((1, 0, 0)), dy * 0.006)
    return (yaw @ pitch @ rotation).normalized()

def pan(rotation, distance, height, dx, dy):
    return rotation @ Vector((-dx, -dy, 0)) * (2 * distance / max(height, 1))

class OPENXSI_OT_navigate(bpy.types.Operator):
    bl_idname = "openxsi.navigate"
    bl_label = "OpenXSI hold-key navigation"
    bl_description = "Hold O and drag to orbit; hold Z and drag to pan. Release the key to finish"
    mode: bpy.props.EnumProperty(items=[('ORBIT', 'Orbit', ''), ('PAN', 'Pan', '')])

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == 'VIEW_3D' and not layout_state.is_toolbar(context.area) and context.region_data is not None

    def invoke(self, context, event):
        if event.is_repeat:
            return {'CANCELLED'}
        self.rv = context.region_data
        self.view_before=(self.rv.view_rotation.copy(),self.rv.view_location.copy(),self.rv.view_distance,self.rv.view_perspective)
        self.region = context.region
        self.area = context.area
        self.window = context.window
        self.camera=layout_state.view_camera(context) if self.rv.view_perspective=='CAMERA' else None
        self.camera_before=self.camera.matrix_world.copy() if self.camera else None
        self.camera_changed=False
        navigation_widget.HOMES.setdefault(context.space_data.as_pointer(),self.view_before)
        if self.camera:
            navigation_widget.CAMERA_HOMES.setdefault((context.space_data.as_pointer(),self.camera.as_pointer()),self.camera_before.copy())
            layout_state.sync_camera_view(context)
        if self.camera and self.mode=='ORBIT':
            pivot=layout_state.camera_orbit_pivot(context,self.camera)
            distance=(self.camera.matrix_world.translation-pivot).length
            if distance>1e-6:
                self.rv.view_location=pivot;self.rv.view_distance=distance
                # The constrained camera already aims at its interest. For a free
                # camera, explicitly aim at the chosen selection pivot.
                self.rv.view_rotation=(self.camera.matrix_world.translation-pivot).to_track_quat('Z','Y')
        self.rotation = self.rv.view_rotation.copy()
        self.location = self.rv.view_location.copy()
        self.perspective = self.rv.view_perspective
        self.distance = self.rv.view_distance
        self.orbit_rotation=self.rotation.copy()
        self.orbit_center=self.location.copy()
        self.viewer_pivot=None
        import xsi_explorer
        viewer=xsi_explorer.state(context.area)
        focus=context.scene.objects.get(viewer.focus) if viewer and viewer.focus else None
        if focus:
            points=[focus.matrix_world @ Vector(p) for p in focus.bound_box]
            self.viewer_pivot=sum(points,Vector())/len(points)
            self.viewer_offset=self.rotation.inverted() @ (self.location-self.viewer_pivot)
        self.orbit_distance=self.distance
        self.last = (event.mouse_x, event.mouse_y)
        self.dragging = False; self.zoom_drag = None; self._zoom_timer = None
        self.wraps=0;self.start_mouse=(event.mouse_x,event.mouse_y)
        self.key = 'O' if self.mode == 'ORBIT' else 'Z'
        self.cursor_position = (event.mouse_x-self.region.x, event.mouse_y-self.region.y)
        self.cursor_handle = None
        self.cursor_scale = context.preferences.system.ui_scale
        context.window.cursor_modal_set('SCROLL_XY' if self.mode == 'PAN' else 'NONE')
        if self.mode == 'ORBIT':
            self.cursor_handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_cursor, (), 'WINDOW', 'POST_PIXEL')
        self.area.tag_redraw()
        if self.mode == 'PAN':
            context.workspace.status_text_set("OpenXSI: Pan & Zoom | LMB drag pan | MMB zoom in | RMB zoom out | release Z to finish | Esc cancels")
        else:
            context.workspace.status_text_set(f"OpenXSI: {self.mode.title()} | drag with left mouse | release {self.key} to finish | Esc cancels")
        context.window_manager.modal_handler_add(self)
        NAVIGATION[self.window.as_pointer()]=self
        return {'RUNNING_MODAL'}

    def draw_cursor(self):
        if bpy.context.area != self.area or bpy.context.region != self.region: return
        x,y = self.cursor_position
        if 0 <= x < self.region.width and 0 <= y < self.region.height:
            orbit_cursor.draw(x,y,self.cursor_scale)

    def finish(self, context, cancel=False):
        if cancel:
            self.rv.view_rotation,self.rv.view_location,self.rv.view_distance,self.rv.view_perspective=self.view_before
        if self.camera:
            if cancel:self.camera.matrix_world=self.camera_before;context.view_layer.update()
            elif self.camera_changed and bpy.ops.ed.undo_push.poll():bpy.ops.ed.undo_push(message='Navigate Camera')
        if getattr(self, '_zoom_timer', None) is not None:
            try: context.window_manager.event_timer_remove(self._zoom_timer)
            except Exception: pass
            self._zoom_timer = None
        if self.cursor_handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self.cursor_handle,'WINDOW')
            self.cursor_handle = None
        self.window.cursor_modal_restore()
        if self.wraps:self.window.cursor_warp(*self.start_mouse)
        NAVIGATION.pop(self.window.as_pointer(),None)
        context.workspace.status_text_set(None)
        self.area.tag_redraw()
        return {'CANCELLED'} if cancel else {'FINISHED'}

    def _set_zoom_hold(self, context, direction):
        self.zoom_drag = direction
        if direction and getattr(self, '_zoom_timer', None) is None:
            self._zoom_timer = context.window_manager.event_timer_add(0.03, window=self.window)
        elif not direction and getattr(self, '_zoom_timer', None) is not None:
            try: context.window_manager.event_timer_remove(self._zoom_timer)
            except Exception: pass
            self._zoom_timer = None

    def _apply_zoom(self, context, factor):
        self.rv.view_distance = min(100000., max(.01, self.rv.view_distance * factor))
        self.orbit_distance = self.rv.view_distance
        if self.camera:
            layout_state.apply_camera_view(context, self.camera); self.camera_changed = True
        self.area.tag_redraw()

    def modal(self, context, event):
        if event.type in {'ESC', 'WINDOW_DEACTIVATE'} or (event.type == 'RIGHTMOUSE' and self.mode != 'PAN'):
            return self.finish(context, True)
        if event.type == self.key and event.value == 'RELEASE':
            return self.finish(context)
        if self.mode == 'PAN' and event.type == 'RIGHTMOUSE':
            if event.value == 'PRESS':
                self._apply_zoom(context, 1.22); self._set_zoom_hold(context, 'OUT')
            elif event.value == 'RELEASE' and getattr(self, 'zoom_drag', None) == 'OUT':
                self._set_zoom_hold(context, None)
            return {'RUNNING_MODAL'}
        if self.mode == 'PAN' and event.type == 'MIDDLEMOUSE':
            if event.value == 'PRESS':
                self._apply_zoom(context, 1.0 / 1.22); self._set_zoom_hold(context, 'IN')
            elif event.value == 'RELEASE' and getattr(self, 'zoom_drag', None) == 'IN':
                self._set_zoom_hold(context, None)
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER' and self.mode == 'PAN' and getattr(self, 'zoom_drag', None):
            self._apply_zoom(context, 1.035 if self.zoom_drag == 'OUT' else (1.0 / 1.035))
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE':
            self.dragging = event.value == 'PRESS'
            self.last = (event.mouse_x, event.mouse_y)
            return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE':
            if self.mode == 'ORBIT':
                x,y = event.mouse_x-self.region.x, event.mouse_y-self.region.y
                self.cursor_position = (x,y)
                inside = 0 <= x < self.region.width and 0 <= y < self.region.height
                self.window.cursor_modal_set('NONE' if inside else 'DEFAULT')
                self.area.tag_redraw()
            dx, dy = event.mouse_x-self.last[0], event.mouse_y-self.last[1]
            self.last = (event.mouse_x, event.mouse_y)
            if self.dragging:
                if self.mode == 'ORBIT':
                    if not self.camera:self.rv.view_perspective = 'PERSP'
                    # Camera drawing evaluates the interest constraint and can
                    # rewrite RegionView3D rotation at a pole. Keep drag state
                    # independent so successive pitch steps do not reverse.
                    self.orbit_rotation=orbit(self.orbit_rotation,dx,dy)
                    self.rv.view_rotation=self.orbit_rotation
                    self.rv.view_location=(self.viewer_pivot+self.orbit_rotation @ self.viewer_offset) if self.viewer_pivot is not None else self.orbit_center
                    self.rv.view_distance=self.orbit_distance
                else:
                    self.rv.view_location += pan(self.rv.view_rotation, self.rv.view_distance, self.region.height, dx, dy)
                if self.camera:
                    layout_state.apply_camera_view(context,self.camera);self.camera_changed=True
                target=wrap_coordinates(self.region,event.mouse_x,event.mouse_y)
                if target:
                    self.last=target;self.cursor_position=(target[0]-self.region.x,target[1]-self.region.y)
                    self.window.cursor_warp(*target);self.wraps+=1
                self.area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            self.rv.view_distance = min(100000., max(.01, self.rv.view_distance * (.9 if event.type == 'WHEELUPMOUSE' else 1.1)))
            self.orbit_distance=self.rv.view_distance
            if self.camera:
                layout_state.apply_camera_view(context,self.camera);self.camera_changed=True
            self.area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}

def selection_available(context,mode):
    obj=context.active_object
    return obj is not None and (mode=='OBJECT' or obj.type=='MESH' or (mode=='VERT' and obj.type in {'CURVE','SURFACE','LATTICE'}))

class OPENXSI_OT_selection(bpy.types.Operator):
    bl_idname = "openxsi.selection"
    bl_label = "Selection mode"
    bl_options = {'REGISTER', 'UNDO'}
    mode: bpy.props.EnumProperty(items=[('OBJECT','Object',''),('VERT','Point',''),('EDGE','Edge',''),('FACE','Polygon','')])
    @classmethod
    def poll(cls, context):
        return context.active_object is not None
    def execute(self, context):
        if self.mode == 'OBJECT':
            if context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
            try:__import__('construction_modes').commit(context.object,context)
            except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        else:
            kind=context.object.type
            if kind != 'MESH' and not (self.mode=='VERT' and kind in {'CURVE','SURFACE','LATTICE'}):
                self.report({'WARNING'}, 'This component selection mode is not available for this object')
                return {'CANCELLED'}
            if kind=='MESH' and context.scene.openxsi_construction_mode!='MODELING':
                try:__import__('construction_modes').begin(context.object,context)
                except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
            if context.object.mode != 'EDIT': bpy.ops.object.mode_set(mode='EDIT')
            if kind=='MESH':
                bpy.ops.mesh.select_mode(type=self.mode,action='ENABLE',use_extend=False,use_expand=False)
                context.scene.tool_settings.mesh_select_mode=tuple(key==self.mode for key in ('VERT','EDGE','FACE'))
                if self.mode=='FACE':__import__('front_selection').activate(context)
        context.scene.openxsi_selection_intent=self.mode;context.scene.openxsi_selection_pending=False
        for area in context.screen.areas:area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_frame(bpy.types.Operator):
    bl_idname = "openxsi.frame"
    bl_label = "Frame selection"
    def execute(self, context):
        view = context.region_data
        if view and view.view_perspective != 'CAMERA' and context.mode == 'OBJECT':
            from material_manager import CLUSTER_SELECTION, CLUSTER_VIEW_LAYER
            if (CLUSTER_SELECTION and CLUSTER_SELECTION[:2] == (context.scene, context.active_object)
                    and CLUSTER_VIEW_LAYER == context.view_layer):
                obj = context.active_object
                if obj and obj.select_get(view_layer=context.view_layer) and obj.visible_get(viewport=context.space_data):
                    import xsi_explorer
                    points = xsi_explorer.cluster_frame_points(context, None, obj)
                    if points:
                        # Fit the cluster in the current view plane and retain the view orientation.
                        from bpy_extras.view3d_utils import region_2d_to_location_3d
                        rotation = view.view_rotation
                        inverse = rotation.inverted()
                        local = [inverse @ point for point in points]
                        low = Vector(tuple(min(p[i] for p in local) for i in range(3)))
                        high = Vector(tuple(max(p[i] for p in local) for i in range(3)))
                        center = rotation @ ((low + high) / 2)
                        view.view_location = center
                        view.update()
                        region = context.region
                        middle = Vector((region.width / 2, region.height / 2))
                        edge = region_2d_to_location_3d(region, view, middle + Vector((region.width / 2, 0)), center)
                        width = 2 * (edge - center).length
                        if width > 0 and region.height > 0:
                            height = width * region.height / region.width
                            scale = max((high.x - low.x) / width, (high.y - low.y) / height)
                            depth = (high.z - low.z) / 2 if view.view_perspective == 'PERSP' else 0
                            view.view_distance = max(.01, view.view_distance * scale * 1.2 + depth)
                        view.update()
                        context.area.tag_redraw()
                        return {'FINISHED'}
        return bpy.ops.view3d.view_selected('EXEC_DEFAULT', use_all_regions=False)

class OPENXSI_OT_reset(bpy.types.Operator):
    bl_idname = "openxsi.reset_transform"
    bl_label = "Reset object transforms"
    bl_options = {'REGISTER','UNDO'}
    @classmethod
    def poll(cls, context): return context.mode == 'OBJECT' and bool(context.selected_objects)
    def execute(self, context):
        for obj in context.selected_objects:
            obj.location = (0,0,0)
            obj.rotation_euler = (0,0,0)
            obj.rotation_quaternion = (1,0,0,0)
            obj.rotation_axis_angle = (0,0,1,0)
            obj.scale = (1,1,1)
        return {'FINISHED'}

class OPENXSI_MT_primitive(bpy.types.Menu):
    bl_label = "Get Primitive"
    def draw(self, context):
        menu_system.draw_reference(self.layout,context,'Model/Get/Primitive')

class OPENXSI_MT_modify(bpy.types.Menu):
    bl_label = "Modify Polygon Mesh"
    def draw(self, context):
        col=self.layout.column();col.enabled=context.mode=='EDIT_MESH'
        for op,name in [('extrude_region_move','Extrude'),('inset','Inset Polygons'),('bevel','Bevel Components'),('subdivide','Subdivide'),('quads_convert_to_tris','Triangulate'),('tris_convert_to_quads','Quadrangulate'),('normals_make_consistent','Recalculate Normals')]:
            col.operator('mesh.'+op,text=name)
        col.operator('mesh.remove_doubles',text='Merge by Distance')

class OPENXSI_MT_model(bpy.types.Menu):
    bl_label="Model"
    def draw(self,context):
        self.layout.menu('OPENXSI_MT_primitive',text='Get Primitive')
        self.layout.menu('OPENXSI_MT_modify',text='Modify Polygon Mesh')
        self.layout.separator()
        for mode,name in [('OBJECT','Object'),('VERT','Point'),('EDGE','Edge'),('FACE','Polygon')]:
            sub=self.layout.row();sub.enabled=selection_available(context,mode)
            sub.operator('openxsi.selection',text=name).mode=mode
        self.layout.separator()
        for op,label in [('transform.translate','Translate    V'),('transform.rotate','Rotate    C'),('transform.resize','Scale    X')]:__import__('coordinates').button(self.layout,context,op,label)

class OPENXSI_MT_root(bpy.types.Menu):
    bl_label="OpenXSI"
    def draw(self,context):
        self.layout.label(text='XSI reference menus / Blender tools')
        self.layout.label(text='Unavailable commands are labeled')
        for name in menu_system.ROOTS:
            self.layout.menu(menu_system.MENU_IDS[name],text=name)
        self.layout.separator()
        self.layout.menu('OPENXSI_MT_model',text='Quick Modeling Tools')
        if context.screen.show_fullscreen:
            self.layout.operator('screen.screen_full_area',text='Restore View')
        else:
            self.layout.operator('openxsi.footer_action',text='Maximize / Restore View').action='maximize'

class OPENXSI_PT_controls(bpy.types.Panel):
    bl_label='Selection and Transform'
    bl_order=10
    bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
    def draw(self,context):
        layout=self.layout
        row=layout.row(align=True)
        for mode,name in [('OBJECT','Object'),('VERT','Point'),('EDGE','Edge'),('FACE','Polygon')]:
            sub=row.row(align=True);sub.enabled=selection_available(context,mode)
            sub.operator('openxsi.selection',text=name).mode=mode
        obj=context.active_object
        if obj:
            layout.separator();layout.label(text=obj.name,icon='OBJECT_DATA')
            layout.label(text='Transform (object local channels)')
            row=layout.row(align=True)
            for i,axis in enumerate('XYZ'):row.prop(obj,'scale',index=__import__('coordinates').INDEX[i],text=axis)
            if obj.rotation_mode in {'QUATERNION','AXIS_ANGLE'}:
                layout.label(text='Use Blender Item panel for this rotation mode')
            else: layout.prop(obj,'openxsi_rotation',text='Rotate')
            layout.prop(obj,'openxsi_position',text='Translate')
            row=layout.row(align=True)
            for op,label in [('transform.resize','X Scale'),('transform.rotate','C Rotate'),('transform.translate','V Move')]:__import__('coordinates').button(row,context,op,label)
            layout.operator('openxsi.reset_transform')
        else:layout.label(text='No object selected')


def header(self,context):
    self.layout.menu('OPENXSI_MT_root',text='OpenXSI')
    self.layout.menu(menu_system.MENU_IDS['Model'],text='Model')
    self.layout.operator('openxsi.rotoscopy_options_dialog',text='Rotoscope')
CLASSES=(OPENXSI_OT_navigate,OPENXSI_OT_selection,OPENXSI_OT_frame,OPENXSI_OT_reset,OPENXSI_MT_primitive,OPENXSI_MT_modify,OPENXSI_MT_model,OPENXSI_MT_root,OPENXSI_PT_controls)
def register():
    __import__('front_selection').register()
    for cls in CLASSES:bpy.utils.register_class(cls)
    menu_system.register()
    __import__("blender_trial").register()
    rotoscope.register()
    kc=bpy.context.window_manager.keyconfigs.addon
    if kc:
        km=kc.keymaps.new(name='Window',space_type='EMPTY')
        item=km.keymap_items.new('openxsi.open_scene','O','PRESS',ctrl=True,head=True)
        KEYMAPS.append((km,item))
        # Mode-specific maps precede the general 3D View map in Blender.
        for name, space in [('3D View','VIEW_3D'),('Object Mode','EMPTY'),('Mesh','EMPTY'),('Lattice','EMPTY')]:
            km=kc.keymaps.new(name=name,space_type=space,region_type='WINDOW')
            for key,mode in [('O','ORBIT'),('Z','PAN')]:
                item=km.keymap_items.new('openxsi.navigate',key,'PRESS',head=True)
                item.properties.mode=mode;KEYMAPS.append((km,item))
            for key,op in [('V','transform.translate'),('C','transform.rotate'),('X','transform.resize'),('F','openxsi.frame')]:
                item=km.keymap_items.new(op,key,'PRESS',head=True);KEYMAPS.append((km,item))
            item=km.keymap_items.new('openxsi.selection','T','PRESS',head=True)
            item.properties.mode='VERT';KEYMAPS.append((km,item))
    xsi_layout.register()
    __import__('view_tools_452').register()
    __import__("main_menu_bar").register()
    navigation_widget.register()
    right_panel.register()
    __import__('freeze_modeling').register()
    __import__('viewport_regions').register()
    __import__('modeling_preferences').register()
    __import__('history_tools').register()
    __import__('model_history_finish').register()
    __import__('immediate_mode').register()
    __import__('model_remaining').register()
    __import__('surface_finish').register()
    __import__('model_asset_finish').register()
    __import__('model_context_guard').register()
    __import__('edit_context_menu').register()
    __import__("viewport_behavior").register()
    __import__("camera_rig").register()
    __import__("material_manager").register()
    __import__("render_tree").register()
    __import__("redshift_matte_ppg").register()
    __import__("redshift_mesh_ppg").register()
    __import__("redshift_light_ppg").register()
    __import__("redshift_environment_ppg").register()
    __import__("image_clip_ppg").register()
    __import__("shader_node_ppg").register()
    __import__("redshift_options_ppg").register()
    __import__("redshift_shaders").register()
    __import__("redshift_volumes").register()
    __import__("pass_presets").register()
    __import__("surface_presets").register()
    __import__("render_export").register()
    __import__("pass_options_ppg").register()
    __import__("simulate_ice_parity").register()
    __import__("ice_force_collision_deform").register()
    __import__("animate_motor_facerobot").register()
    __import__("ice_particles_lagoa_presets").register()
    __import__("hair_ops_pro").register()
    __import__("model_ppg").register()
    __import__("render_preview_ui").register()
    playback_ui.register()
    proportional_preview.register()
    __import__("keyboard_mapping").register()
    layout_state.register_region_input()
    if not bpy.app.background:bpy.app.timers.register(layout_state.fit_camera_frames,first_interval=.2,persistent=True)

def unregister():
    __import__('front_selection').unregister()
    __import__('edit_context_menu').unregister()
    __import__("keyboard_mapping").unregister()
    __import__("render_preview_ui").unregister()
    __import__("model_ppg").unregister()
    __import__("hair_ops_pro").unregister()
    __import__("ice_particles_lagoa_presets").unregister()
    __import__("animate_motor_facerobot").unregister()
    __import__("ice_force_collision_deform").unregister()
    __import__("simulate_ice_parity").unregister()
    __import__("pass_options_ppg").unregister()
    __import__("render_export").unregister()
    __import__("surface_presets").unregister()
    __import__("pass_presets").unregister()
    __import__("redshift_volumes").unregister()
    __import__("redshift_shaders").unregister()
    __import__("redshift_options_ppg").unregister()
    __import__("shader_node_ppg").unregister()
    __import__("image_clip_ppg").unregister()
    __import__("redshift_environment_ppg").unregister()
    __import__("redshift_light_ppg").unregister()
    __import__("redshift_mesh_ppg").unregister()
    __import__("redshift_matte_ppg").unregister()
    __import__("render_tree").unregister()
    __import__("material_manager").unregister()
    __import__("camera_rig").unregister()
    __import__("viewport_behavior").unregister()
    layout_state.unregister_region_input()
    layout_state.restore_native_region_drags()
    for km,item in KEYMAPS:km.keymap_items.remove(item)
    KEYMAPS.clear()
    if bpy.app.timers.is_registered(layout_state.fit_camera_frames):bpy.app.timers.unregister(layout_state.fit_camera_frames)
    layout_state.FRAME_SIZES.clear()
    proportional_preview.unregister()
    playback_ui.unregister()
    right_panel.unregister()
    __import__('freeze_modeling').unregister()
    __import__('viewport_regions').unregister()
    __import__('modeling_preferences').unregister()
    __import__('history_tools').unregister()
    __import__('model_history_finish').unregister()
    __import__('immediate_mode').unregister()
    __import__('model_remaining').unregister()
    __import__('surface_finish').unregister()
    __import__('model_asset_finish').unregister()
    __import__('model_context_guard').unregister()
    navigation_widget.unregister()
    __import__("main_menu_bar").unregister()
    __import__('view_tools_452').unregister()
    xsi_layout.unregister()
    rotoscope.unregister()
    __import__("blender_trial").unregister()
    menu_system.unregister()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

def prepare_layout():
    """Only called in the isolated factory-startup process."""
    screen=bpy.context.screen
    screen['openxsi_layout_building']=True
    main=max(layout_state.views(screen),key=lambda a:a.width*a.height)
    timeline=next((a for a in screen.areas if a.type=='DOPESHEET_EDITOR' and a.spaces.active.mode=='TIMELINE' and abs(a.x-main.x)<3 and abs(a.width-main.width)<4),None)
    if timeline:
        import bottom_strip
        bottom_strip.STATUSBAR_BACKUP.setdefault(screen.as_pointer(),screen.show_statusbar)
        screen.show_statusbar=False
        with bpy.context.temp_override(area=main):
            bpy.ops.screen.area_join(source_xy=(main.x+main.width//2,main.y+main.height//2),target_xy=(timeline.x+timeline.width//2,timeline.y+timeline.height//2))
        bpy.app.timers.register(split_factory_footer,first_interval=.2)
    else:bpy.app.timers.register(split_factory_toolbar,first_interval=.2)
    return None


def split_factory_footer():
    main=max(layout_state.views(bpy.context.screen),key=lambda a:a.width*a.height)
    with bpy.context.temp_override(area=main):
        bpy.ops.screen.area_split(direction='HORIZONTAL',factor=min(.4,110*(bpy.context.preferences.system.ui_scale or 1)/main.height))
    bpy.app.timers.register(finish_factory_footer,first_interval=.2)
    return None


def finish_factory_footer():
    areas=sorted(layout_state.views(bpy.context.screen),key=lambda a:a.y)
    footer=areas[0];footer.type='DOPESHEET_EDITOR';footer.spaces.active.mode='TIMELINE'
    bpy.app.timers.register(split_factory_toolbar,first_interval=.2)
    return None


def split_factory_toolbar():
    main=max(layout_state.views(bpy.context.screen),key=lambda a:a.width*a.height)
    with bpy.context.temp_override(area=main):
        bpy.ops.screen.area_split(direction='VERTICAL',factor=max(.025,min(.2,106*bpy.context.preferences.system.ui_scale/main.width)))
    bpy.app.timers.register(split_columns,first_interval=.3)
    return None


def split_columns():
    screen=bpy.context.screen
    areas=sorted((a for a in screen.areas if a.type=='VIEW_3D'),key=lambda a:a.x)
    toolbar=areas[0];space=toolbar.spaces.active
    layout_state.TOOLBAR_SPACES.add(space.as_pointer())
    screen['openxsi_left_toolbar']=True
    space.show_region_header=True;space.show_region_tool_header=False
    space.show_region_toolbar=False;space.show_region_ui=False
    space.show_gizmo=False;space.overlay.show_overlays=False
    main=areas[1]
    with bpy.context.temp_override(area=main):bpy.ops.screen.area_split(direction='VERTICAL',factor=.5)
    bpy.app.timers.register(split_rows,first_interval=.6)
    return None

def split_rows():
    screen=bpy.context.screen
    for area in list(screen.areas):
        if area in layout_state.views(screen):
            with bpy.context.temp_override(area=area):bpy.ops.screen.area_split(direction='HORIZONTAL',factor=.5)
    bpy.app.timers.register(configure_views,first_interval=.6)
    return None

def configure_views():
    screen=bpy.context.screen
    views=sorted(layout_state.views(screen),key=lambda a:(-a.y,a.x))
    if len(views)!=4:raise RuntimeError(f'Expected four views, got {len(views)}')
    for area,label,axis in zip(views,['A  Top','B  Camera','C  Front','D  Right'],['TOP',None,'FRONT','RIGHT']):
        space=area.spaces.active
        space.show_region_toolbar=False;space.show_region_ui=False
        space.show_region_tool_header=False
        space.overlay.show_text=False
        space.show_gizmo_navigate=False
        __import__('wire_display').configure(space,'WIREFRAME');space.overlay.show_floor=True
        space.region_3d.view_distance=12;space.region_3d.view_location=(0,0,0)
        region=next(r for r in area.regions if r.type=='WINDOW')
        if axis:
            with bpy.context.temp_override(area=area,region=region):bpy.ops.view3d.view_axis(type=axis,align_active=False)
            space.region_3d.view_perspective='ORTHO'
        else:
            with bpy.context.temp_override(area=area,region=region):
                if not layout_state.camera_view(bpy.context):
                    space.region_3d.view_perspective='PERSP'
            space.show_region_ui=False
        navigation_widget.remember_home(area)
        LABELS[area.as_pointer()]=label
        area.tag_redraw()
    screen['openxsi_layout_building']=False
    right_panel.setup()
    bpy.app.timers.register(activate_sidebar,first_interval=.5)
    bpy.app.timers.register(xsi_layout.start_strip,first_interval=.6)
    bpy.context.workspace.name='OpenXSI Modeling'
    rotoscope.SPACE_KEYS.clear()
    # Record the configured factory scene so the first undo keeps its visibility.
    if bpy.ops.ed.undo_push.poll(): bpy.ops.ed.undo_push(message='OpenXSI startup')
    print('OpenXSI: configured four views: '+', '.join(LABELS.values()),flush=True)
    return None


def activate_sidebar():
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D' and area.spaces.active.show_region_ui:
            for region in area.regions:
                if region.type=='UI':region.active_panel_category='OpenXSI'
    return None








