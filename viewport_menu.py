"""Softimage-style camera-icon menu, using explicit Blender equivalents."""
import bpy
import layout_state


class OPENXSI_OT_camera_menu_action(bpy.types.Operator):
    bl_idname='openxsi.camera_menu_action'
    bl_label='Viewport Camera Action'
    bl_description='Run the Blender equivalent in this viewport'
    action:bpy.props.StringProperty()

    def execute(self,c):
        s=c.space_data;rv=s.region_3d;camera=layout_state.view_camera(c)
        region=next(r for r in c.area.regions if r.type=='WINDOW')
        with c.temp_override(region=region):
            if self.action in {'SELECT_CAMERA','SELECT_INTEREST'}:
                target=camera
                if self.action=='SELECT_INTEREST':
                    target=next((k.target for k in camera.constraints if k.type in {'TRACK_TO','DAMPED_TRACK','LOCKED_TRACK'} and k.target),None) if camera else None
                    if target is None and camera:
                        # Also detect imported Softimage Camera_Interest empties.
                        candidates = [o for o in c.scene.objects if o.type == 'EMPTY' and 'interest' in o.name.lower()]
                        target = next((o for o in candidates if o.name.lower().startswith(camera.name.lower())), None) or next(iter(candidates), None)
                if not target or target.name not in c.view_layer.objects:
                    self.report({'INFO'},'No camera interest target in this view');return {'CANCELLED'}
                if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
                for obj in c.selected_objects:obj.select_set(False)
                target.hide_set(False);target.select_set(True);c.view_layer.objects.active=target
            elif self.action in {'ISOLATE','UPDATE','ADD','REMOVE'}:
                if self.action=='ISOLATE':return bpy.ops.view3d.localview(frame_selected=False)
                if not s.local_view:return {'CANCELLED'}
                selected={obj for obj in c.view_layer.objects if obj.select_get()}
                for obj in c.view_layer.objects:
                    if self.action=='UPDATE':obj.local_view_set(s,obj in selected)
                    elif obj in selected:obj.local_view_set(s,self.action=='ADD')
            elif self.action=='RESET':
                import navigation_widget as nav
                home=nav.HOMES.get(s.as_pointer())
                if home:
                    rv.view_rotation,rv.view_location,rv.view_distance,rv.view_perspective=(
                        home[0].copy(),home[1].copy(),home[2],home[3]
                    )
                else:
                    rv.view_location=(0.0,0.0,0.0)
                    rv.view_distance=12.0
                if rv.view_perspective=='CAMERA' and camera:
                    matrix=nav.CAMERA_HOMES.get((s.as_pointer(),camera.as_pointer()))
                    if matrix:
                        camera.matrix_world=matrix.copy()
                        c.view_layer.update()
                        layout_state.sync_camera_view(c)
                    rv.view_camera_offset=(0.0,0.0)
                    rv.view_camera_zoom=0.0
                    layout_state.FRAME_SIZES.pop(s.as_pointer(),None)
            elif self.action in {'BLACK','GREY'}:
                s.shading.background_type='VIEWPORT'
                s.shading.background_color=(0,0,0) if self.action=='BLACK' else (.22,.22,.22)
            elif self.action=='FRAME':return bpy.ops.openxsi.frame()
            elif self.action=='ALL':return bpy.ops.view3d.view_all(center=False)
            elif self.action=='CENTER':
                from mathutils import Vector
                points=[obj.matrix_world@Vector(corner) for obj in c.selected_objects for corner in obj.bound_box]
                if points:
                    rv.view_location=sum(points,Vector())/len(points)
                    if rv.view_perspective=='CAMERA' and camera:layout_state.apply_camera_view(c,camera)
        c.area.tag_redraw();return {'FINISHED'}


class OPENXSI_OT_new_view_camera(bpy.types.Operator):
    bl_idname='openxsi.new_view_camera';bl_label='New Camera from View'
    bl_description='Create a Blender camera at the current view and look through it'
    bl_options={'REGISTER','UNDO'}
    projection:bpy.props.EnumProperty(items=[('PERSP','Perspective',''),('ORTHO','Orthographic','')])
    def execute(self,c):
        from mathutils import Vector
        s=c.space_data;rv=s.region_3d;source=layout_state.view_camera(c)
        data=bpy.data.cameras.new('Camera');data.type=self.projection
        data.lens=source.data.lens if source and rv.view_perspective=='CAMERA' else s.lens
        data.ortho_scale=max(.01,rv.view_distance)
        obj=bpy.data.objects.new('Camera',data);c.scene.collection.objects.link(obj)
        if source and rv.view_perspective=='CAMERA':obj.matrix_world=source.matrix_world.copy()
        else:
            obj.rotation_euler=rv.view_rotation.to_euler()
            obj.location=rv.view_location+rv.view_rotation@Vector((0,0,rv.view_distance))
        s.use_local_camera=True;s.camera=obj
        if c.scene.camera is None:c.scene.camera=obj
        layout_state.camera_view(c,obj)
        import navigation_widget
        navigation_widget.remember_home(c.area)
        c.area.tag_redraw();return {'FINISHED'}


class OPENXSI_OT_menu_navigation(bpy.types.Operator):
    bl_idname='openxsi.menu_navigation';bl_label='Viewport Navigation Tool'
    bl_description='Activate Blender navigation in this viewport; mouse to navigate, confirm or Esc to cancel'
    tool:bpy.props.StringProperty()
    def invoke(self,c,event):
        # Defer until the menu is closed so native modal tools own the next input.
        window=c.window;area=c.area;tool=self.tool
        def run():
            if area not in list(window.screen.areas):return None
            with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
                if bpy.context.space_data.region_3d.view_perspective=='CAMERA':bpy.context.space_data.lock_camera=True
                op=getattr(bpy.ops.view3d,tool)
                if op.poll():op('INVOKE_DEFAULT')
            return None
        bpy.app.timers.register(run,first_interval=.05);return {'FINISHED'}


class OPENXSI_MT_new_camera(bpy.types.Menu):
    bl_label='New Camera'
    def draw(self,c):
        for value,label in [('PERSP','Perspective Camera'),('ORTHO','Orthographic Camera')]:
            self.layout.operator('openxsi.new_view_camera',text=label).projection=value


class OPENXSI_PT_view_properties(bpy.types.Panel):
    bl_label='View Properties';bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,c):
        s=c.space_data
        if s.region_3d.view_perspective=='CAMERA':
            from xsi_layout import OPENXSI_PT_camera_popup
            OPENXSI_PT_camera_popup.draw(self,c)
        else:
            for prop,label in [('lens','View Lens (mm)'),('clip_start','Clip Start'),('clip_end','Clip End')]:self.layout.prop(s,prop,text=label)
            self.layout.prop(s.region_3d,'view_distance',text='View Distance')


class OPENXSI_PT_scene_colors(bpy.types.Panel):
    bl_label='Scene Colors';bl_space_type='VIEW_3D';bl_region_type='HEADER'
    def draw(self,c):
        self.layout.label(text='Blender viewport colors (this view)')
        self.layout.prop(c.space_data.shading,'background_type',text='Background')
        if c.space_data.shading.background_type=='VIEWPORT':self.layout.prop(c.space_data.shading,'background_color',text='Color')


def draw_camera_menu(layout,c):
    import xsi_layout
    def action(label,key,enabled=True):
        row=layout.row();row.enabled=enabled
        row.operator('openxsi.camera_menu_action',text=label).action=key
    def unavailable(label):
        row=layout.row();row.enabled=False;row.operator('openxsi.camera_menu_action',text=label).action='UNAVAILABLE'
    layout.label(text=xsi_layout.orientation(c)+' View')
    layout.operator('ed.undo',text='Undo')
    layout.operator('ed.redo',text='Redo')
    layout.separator()
    cam=layout_state.view_camera(c)
    action('Select Camera','SELECT_CAMERA',bool(cam))
    interest=bool(cam and (any(k.type in {'TRACK_TO','DAMPED_TRACK','LOCKED_TRACK'} and k.target for k in cam.constraints)
                           or any(o.type == 'EMPTY' and 'interest' in o.name.lower() for o in c.scene.objects)))
    action('Select Interest','SELECT_INTEREST',interest)
    layout.popover(panel='OPENXSI_PT_view_properties',text='Properties...')
    layout.separator();layout.menu('OPENXSI_MT_new_camera',text='New Camera')
    layout.separator();layout.operator('openxsi.viewport_start_capture', text='Start Capture')
    layout.separator()
    action('Isolate Selection','ISOLATE',bool(c.selected_objects) or bool(c.space_data.local_view))
    isolated=bool(c.space_data.local_view)
    selected=any(obj.select_get() for obj in c.view_layer.objects)
    action('Update Isolated','UPDATE',isolated and selected)
    action('Add Selected','ADD',isolated and selected)
    action('Remove Selected','REMOVE',isolated and selected)
    layout.separator()
    action('Frame Selection','FRAME',bool(c.selected_objects))
    action('Center Selection','CENTER',bool(c.selected_objects))
    action('Frame All','ALL');action('Reset','RESET')
    layout.separator()
    action('Set Background to Black','BLACK');action('Set Background to Grey','GREY')
    layout.popover(panel='OPENXSI_PT_scene_colors',text='Scene Colors...')
    layout.separator()
    unavailable('Navigation Tool')
    for label,tool in [('Pan & Zoom Tool','move'),('Rectangular Zoom Tool','zoom_border'),('Orbit Tool','rotate'),('Dolly Tool','dolly'),('Track Tool','move'),('Roll Tool','view_roll'),('Zoom Tool','zoom')]:
        layout.operator('openxsi.menu_navigation',text=label).tool=tool
    unavailable('Pivot Tool')
    for label,tool in [('Fly Tool','fly'),('Walk Tool','walk')]:layout.operator('openxsi.menu_navigation',text=label).tool=tool
    unavailable('Drive Tool')
    layout.separator();unavailable('Mute');unavailable('Solo')


CLASSES=[OPENXSI_OT_camera_menu_action,OPENXSI_OT_new_view_camera,OPENXSI_OT_menu_navigation,OPENXSI_MT_new_camera,OPENXSI_PT_view_properties,OPENXSI_PT_scene_colors]
