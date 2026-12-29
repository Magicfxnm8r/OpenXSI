"""Space is a temporary object-selection modifier, never a playback shortcut."""
import bpy
KEYMAPS=[]
BACKUP=[]
ACTIVE=set()

def view_at(screen,x,y):
    import layout_state
    for area in layout_state.views(screen):
        region=next((r for r in area.regions if r.type=='WINDOW'),None)
        if region and region.x<=x<region.x+region.width and region.y<=y<region.y+region.height:return area,region
    return None

class OPENXSI_OT_space_select(bpy.types.Operator):
    bl_idname='openxsi.space_select';bl_label='Hold Space to Select Objects'
    bl_description='Hold Space and click to select objects; release Space to return to the current tool'
    @classmethod
    def poll(cls,c):
        import layout_state
        return bool(c.window and c.area and c.area.type=='VIEW_3D' and c.region.type=='WINDOW' and not layout_state.is_toolbar(c.area) and (c.workspace.name.startswith('OpenXSI') or c.screen.get('openxsi_left_toolbar')))
    def invoke(self,c,event):
        self.window=c.window;self.pointer=c.window.as_pointer()
        if self.pointer in ACTIVE:return {'CANCELLED'}
        ACTIVE.add(self.pointer)
        self.scene=c.scene;self.previous_tool=c.scene.openxsi_transform_tool
        self.scene.openxsi_transform_tool='NONE'
        c.window_manager.modal_handler_add(self)
        for area in c.screen.areas:area.tag_redraw()
        return {'RUNNING_MODAL'}
    def finish(self,c):
        ACTIVE.discard(self.pointer)
        self.scene.openxsi_transform_tool=self.previous_tool
        for area in self.window.screen.areas:area.tag_redraw()
    def modal(self,c,event):
        if (event.type=='SPACE' and event.value=='RELEASE') or (event.type=='ESC' and event.value=='PRESS') or event.type=='WINDOW_DEACTIVATE':
            self.finish(c);return {'FINISHED'}
        if event.type=='SPACE':return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE':
            hit=view_at(self.window.screen,event.mouse_x,event.mouse_y)
            if not hit:return {'PASS_THROUGH'}
            if event.value=='PRESS':
                area,region=hit
                with c.temp_override(window=self.window,area=area,region=region):
                    import right_panel
                    right_panel.restore_sample_filter()
                    if c.active_object and c.active_object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
                    bpy.ops.view3d.select('EXEC_DEFAULT',location=(event.mouse_x-region.x,event.mouse_y-region.y),object=True,
                        extend=event.shift,toggle=event.ctrl,deselect_all=not(event.shift or event.ctrl))
                    self.scene.openxsi_selection_intent='OBJECT';self.scene.openxsi_selection_pending=False;self.scene.openxsi_active_filter='OBJECT'
                    for view in self.window.screen.areas:view.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}
    def cancel(self,c):self.finish(c)

def disable_conflicts():
    for config in [bpy.context.window_manager.keyconfigs.default,bpy.context.window_manager.keyconfigs.user]:
        if not config:continue
        for keymap in config.keymaps:
            for item in keymap.keymap_items:
                if item.type=='SPACE' and not item.ctrl and not item.alt and not item.oskey and item.idname in {'screen.animation_play','wm.search_menu','wm.toolbar'}:
                    if not any(saved.as_pointer()==item.as_pointer() for saved,active in BACKUP):BACKUP.append((item,item.active))
                    item.active=False

def register():
    bpy.utils.register_class(OPENXSI_OT_space_select)
    disable_conflicts()
    if not bpy.app.background:bpy.app.timers.register(disable_conflicts,first_interval=1)
    config=bpy.context.window_manager.keyconfigs.addon
    if config:
        keymap=config.keymaps.new(name='3D View',space_type='VIEW_3D',region_type='WINDOW')
        for shift in [False,True]:
            item=keymap.keymap_items.new('openxsi.space_select','SPACE','PRESS',shift=shift,head=True)
            KEYMAPS.append((keymap,item))

def unregister():
    if bpy.app.timers.is_registered(disable_conflicts):bpy.app.timers.unregister(disable_conflicts)
    for keymap,item in KEYMAPS:keymap.keymap_items.remove(item)
    KEYMAPS.clear()
    for item,active in BACKUP:
        try:item.active=active
        except ReferenceError:pass
    BACKUP.clear();ACTIVE.clear()
    bpy.utils.unregister_class(OPENXSI_OT_space_select)
