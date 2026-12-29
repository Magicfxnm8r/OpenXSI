"""Transient, interactive scene hierarchy without replacing any viewport."""
import bpy
import material_properties

class OPENXSI_PG_scene_tree(bpy.types.PropertyGroup):
    expanded:bpy.props.BoolProperty(default=False)

def node_key(obj,section=''):return str(obj.as_pointer())+':'+section

def prepare(c):
    states=c.window_manager.openxsi_scene_tree
    keys={'ROOT':True}
    for obj in c.scene.objects:
        keys[node_key(obj)]=False
        for section in ['Data','Geometry','Clusters','Kinematics','Visibility','Display','Modifiers','Constraints','Materials']:keys[node_key(obj,section)]=False
    for key,expanded in keys.items():
        if states.get(key) is None:
            state=states.add();state.name=key;state.expanded=expanded

def select_object(c,obj,shift=False,ctrl=False):
    active=c.active_object
    if active and active.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
    import right_panel
    right_panel.restore_sample_filter()
    selected=obj.select_get()
    if not shift and not ctrl:
        for other in c.view_layer.objects:other.select_set(False)
    obj.hide_set(False);obj.select_set(not selected if ctrl else True)
    c.view_layer.objects.active=obj if obj.select_get() else next(iter(c.selected_objects),None)
    c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False
    c.scene.openxsi_active_filter='OBJECT'
    for area in c.screen.areas:area.tag_redraw()

class OPENXSI_OT_scene_tree_select(bpy.types.Operator):
    bl_idname='openxsi.scene_tree_select';bl_label='Select Scene Object'
    bl_description='Select object; Shift adds, Ctrl toggles. The hierarchy stays open'
    object_name:bpy.props.StringProperty()
    def execute(self,c):return self.select(c)
    def invoke(self,c,event):return self.select(c,event.shift,event.ctrl)
    def select(self,c,shift=False,ctrl=False):
        obj=c.scene.objects.get(self.object_name)
        if obj is None or obj.name not in c.view_layer.objects:return {'CANCELLED'}
        select_object(c,obj,shift,ctrl);return {'FINISHED'}

class OPENXSI_OT_scene_tree_properties(bpy.types.Operator):
    bl_idname='openxsi.scene_tree_properties';bl_label='Scene Properties'
    object_name:bpy.props.StringProperty()
    section:bpy.props.StringProperty(default='Kinematics')
    material_name:bpy.props.StringProperty()
    node_name:bpy.props.StringProperty()
    show_sheen:bpy.props.BoolProperty(default=False)
    show_geometry:bpy.props.BoolProperty(default=False)
    show_additional:bpy.props.BoolProperty(default=False)
    material_page:bpy.props.EnumProperty(items=material_properties.PAGES,default='ILLUMINATION')
    material_pointer:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    node_pointer:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    def invoke(self,c,event):
        obj=c.scene.objects.get(self.object_name)
        if self.section in {'Material','Shader'}:
            error=material_properties.initialize(c,self)
            if error:self.report({'WARNING'},error);return {'CANCELLED'}
            _obj,_mat,_node,_error=material_properties.targets(c,self)
            if _mat.use_nodes and __import__('phong_material').compatible(_node):
                __import__('material_canvas').open_editor(c,_obj,_mat,_node);return {'FINISHED'}
        if self.section=='Data' and obj and obj.get('openxsi_lattice'):
            bpy.ops.openxsi.lattice('INVOKE_DEFAULT',object_name=obj.name);return {'FINISHED'}
        if self.section=='Data' and obj and obj.get('openxsi_control'):
            bpy.ops.openxsi.control_properties('INVOKE_DEFAULT',object_name=obj.name);return {'FINISHED'}
        if self.section=='Data' and obj and obj.get('openxsi_implicit_bone'):
            bpy.ops.openxsi.bone_properties('INVOKE_DEFAULT',object_name=obj.name);return {'FINISHED'}
        if self.section=='Data' and __import__('subdivision_generator').generated(obj):
            bpy.ops.openxsi.subdivision('INVOKE_DEFAULT',edit=True,object_name=obj.name);return {'FINISHED'}
        if self.section=='Data' and obj and obj.get('openxsi_sphere'):
            bpy.ops.openxsi.sphere_parameters('INVOKE_DEFAULT',object_name=obj.name)
            return {'FINISHED'}
        if self.section in {'Camera Display','Camera Rotoscopy'} and obj and obj.type=='CAMERA':
            op_name='display_options_dialog' if self.section=='Camera Display' else 'rotoscopy_options_dialog'
            window=c.window;src_area=c.area;cam_name=obj.name
            def _open_cam_ppg():
                try:
                    views=[a for a in window.screen.areas if a.type=='VIEW_3D' and not __import__('layout_state').is_toolbar(a)]
                    target=next((a for a in views if a.spaces.active.region_3d and a.spaces.active.region_3d.view_perspective=='CAMERA' and ((a.spaces.active.camera if a.spaces.active.use_local_camera else window.scene.camera) and (a.spaces.active.camera if a.spaces.active.use_local_camera else window.scene.camera).name==cam_name)),None) or next((a for a in views if a.spaces.active.region_3d and a.spaces.active.region_3d.view_perspective=='CAMERA'),src_area)
                    reg=next((r for r in target.regions if r.type=='WINDOW'),None)
                    if reg:
                        with bpy.context.temp_override(window=window,area=target,region=reg,space_data=target.spaces.active):
                            getattr(bpy.ops.openxsi,op_name)('INVOKE_DEFAULT')
                except (ReferenceError,RuntimeError):pass
                return None
            bpy.app.timers.register(_open_cam_ppg,first_interval=.01)
            return {'FINISHED'}
        return c.window_manager.invoke_popup(self,width=334)
    def execute(self,c):return {'FINISHED'}
    def draw(self,c):
        obj=c.scene.objects.get(self.object_name);layout=self.layout
        if not obj:layout.label(text='Object no longer exists');return
        layout.label(text=obj.name+' — '+self.section)
        if self.section=='Construction Regions':
            cm=__import__('construction_modes')
            for region in reversed(cm.ORDER):
                layout.label(text=cm.LABELS[region])
                for m in obj.modifiers:
                    if cm.region(obj,m)==region:layout.label(text=m.name)
            cm.draw_shapes(layout,c,obj)
        elif self.section in {'Light Shader','Associated Models'}:
            __import__('light_properties').draw(c,self,layout,obj)
        elif self.section in {'Kinematics','Local Transform'}:
            for prop,label in [('openxsi_position','Translation'),('openxsi_rotation','Rotation')]:layout.prop(obj,prop,text=label)
            row=layout.row(align=True)
            for i,axis in enumerate('XYZ'):row.prop(obj,'scale',index=__import__('coordinates').scale_index(obj,i),text=axis)
        elif self.section=='Global Transform':
            location,rotation,scale=obj.matrix_world.decompose()
            import coordinates as coords
            location=coords.to_xsi(location);rotation=coords.matrix_rotation_xsi(obj,rotation.to_matrix()).to_quaternion();scale=coords.scale_xsi(scale,obj)
            layout.label(text='World-space values (read only)')
            for label,values in [('Translation',location),('Rotation',rotation.to_euler()),('Scale',scale)]:
                layout.label(text=label+': '+', '.join(f'{value:.4f}' for value in values))
        elif self.section=='Clusters':
            if not obj.vertex_groups:layout.label(text='No vertex groups')
            for group in obj.vertex_groups:layout.prop(group,'name',text='Vertex Group')
        elif self.section=='Visibility':
            layout.prop(obj,'hide_viewport',text='Hide in Viewports');layout.prop(obj,'hide_render',text='Hide in Render');layout.prop(obj,'hide_select',text='Disable Selection')
        elif self.section=='Display':
            for prop in ['display_type','show_name','show_wire','show_in_front']:layout.prop(obj,prop)
        elif self.section=='Camera Display':
            for prop in ['display_size','show_limits','show_mist','show_sensor','show_name','show_passepartout','passepartout_alpha']:layout.prop(obj.data,prop)
        elif self.section=='Camera Rotoscopy':
            layout.prop(obj.data,'show_background_images',text='Show Background Images')
            for image in obj.data.background_images:
                box=layout.box();box.prop(image,'image');box.prop(image,'alpha');box.prop(image,'display_depth')
            layout.operator('openxsi.camera_background',text='Add Background Image').object_name=obj.name
        elif self.section=='Camera Visibility':
            layout.prop(obj,'hide_viewport');layout.prop(obj,'hide_render');layout.prop(obj,'hide_select')
        elif self.section=='Data':
            data=obj.data
            if data:layout.prop(data,'name',text='Data')
            elif obj.get('openxsi_camera_role') in {'ROOT','INTEREST'}:
                layout.prop(obj,'empty_display_type',text='Icon');layout.prop(obj,'empty_display_size',text='Size')
            if obj.type=='CAMERA':
                for prop in ['type','lens','clip_start','clip_end']:layout.prop(data,prop)
            elif obj.type=='LIGHT':
                for prop in ['type','color','energy']:layout.prop(data,prop)
            elif obj.type=='MESH':layout.label(text=f'{len(data.vertices)} points, {len(data.edges)} edges, {len(data.polygons)} polygons')
        elif self.section=='Modifiers':
            for modifier in obj.modifiers:
                box=layout.box();box.prop(modifier,'name',text='');box.prop(modifier,'show_viewport',text='Viewport');box.prop(modifier,'show_render',text='Render')
        elif self.section=='Constraints':
            for constraint in obj.constraints:
                box=layout.box();box.prop(constraint,'name',text='');box.prop(constraint,'influence');box.prop(constraint,'mute')
                if hasattr(constraint,'target'):box.prop(constraint,'target')
        elif self.section in {'Material','Shader'}:
            material_properties.draw(c,self,layout)
        elif self.section=='World':
            if c.scene.world:layout.prop(c.scene.world,'color',text='World Color')
        elif self.section=='Materials':
            for slot in obj.material_slots:
                if slot.material:
                    layout.prop(slot.material,'name',text='Material');layout.prop(slot.material,'diffuse_color',text='Color')

ICONS={'MESH':'OUTLINER_OB_MESH','CAMERA':'OUTLINER_OB_CAMERA','LIGHT':'OUTLINER_OB_LIGHT','EMPTY':'OUTLINER_OB_EMPTY','ARMATURE':'OUTLINER_OB_ARMATURE','CURVE':'OUTLINER_OB_CURVE'}

class OPENXSI_PT_scene_explorer(bpy.types.Panel):
    bl_space_type='VIEW_3D';bl_region_type='WINDOW';bl_label='Scene'
    def draw(self,c):
        layout=self.layout;layout.ui_units_x=14;layout.operator_context='INVOKE_DEFAULT'
        column=layout.column(align=True);column.scale_y=.85;states=c.window_manager.openxsi_scene_tree
        def row_for(depth):
            row=column.row(align=True);row.alignment='LEFT'
            if depth:
                # Fixed-width indentation: scaled separators also inflate row height.
                split=row.split(factor=min(depth*.045,.45),align=True)
                split.column().label(text='')
                row=split.row(align=True);row.alignment='LEFT'
            return row
        def toggle(row,key):
            state=states.get(key)
            if state:row.prop(state,'expanded',text='',icon='TRIA_DOWN' if state.expanded else 'TRIA_RIGHT',emboss=False)
            else:row.label(text='',icon='BLANK1')
            return bool(state and state.expanded)
        def leaf(obj,section,depth,label=None,icon='PROPERTIES'):
            row=row_for(depth)
            op=row.operator('openxsi.scene_tree_properties',text=label or section,icon=icon,emboss=False)
            op.object_name=obj.name;op.section=section
        def property_row(obj,section,depth,label=None,icon='PROPERTIES'):
            row=row_for(depth);opened=toggle(row,node_key(obj,section))
            op=row.operator('openxsi.scene_tree_properties',text=label or section,icon=icon,emboss=False)
            op.object_name=obj.name;op.section=section
            if not opened:return
            if section=='Kinematics':
                leaf(obj,'Global Transform',depth+1)
                leaf(obj,'Local Transform',depth+1)
            elif section=='Data':
                geometry=row_for(depth+1);expanded=toggle(geometry,node_key(obj,'Geometry'))
                geometry.label(text='Geometry',icon='MODIFIER')
                if expanded:leaf(obj,'Data',depth+2,obj.data.name,icon='MESH_DATA')
                leaf(obj,'Clusters',depth+1,icon='GROUP_VERTEX')
            elif section in {'Modifiers','Constraints','Materials'}:
                items=obj.modifiers if section=='Modifiers' else (obj.constraints if section=='Constraints' else [slot.material for slot in obj.material_slots if slot.material])
                for item in items:leaf(obj,section,depth+1,item.name)
            else:leaf(obj,section,depth+1,section+' Settings')
        def object_row(obj,depth,visited):
            if obj.as_pointer() in visited:return
            visited.add(obj.as_pointer());row=row_for(depth);opened=toggle(row,node_key(obj))
            op=row.operator('openxsi.scene_tree_select',text=obj.name,icon=ICONS.get(obj.type,'OBJECT_DATA'),emboss=False,depress=obj.select_get());op.object_name=obj.name
            if not opened:return
            data_label={'MESH':'Polygon Mesh','CAMERA':'Camera','LIGHT':'Light','EMPTY':'Null'}.get(obj.type,obj.type.title())
            if obj.type=='MESH':property_row(obj,'Data',depth+1,data_label,icon='MESH_DATA')
            elif obj.data:leaf(obj,'Data',depth+1,data_label,icon='OBJECT_DATA')
            for section in ['Kinematics','Visibility','Display']:property_row(obj,section,depth+1)
            if obj.modifiers:property_row(obj,'Modifiers',depth+1)
            if obj.constraints:property_row(obj,'Constraints',depth+1)
            if obj.material_slots:property_row(obj,'Materials',depth+1)
            for child in sorted(obj.children,key=lambda o:o.name.casefold()):
                if child.name in c.scene.objects:object_row(child,depth+1,visited)
        row=row_for(0);opened=toggle(row,'ROOT');row.label(text='Scene_Root',icon='SCENE_DATA')
        if opened:
            visited=set()
            for obj in sorted(c.scene.objects,key=lambda o:o.name.casefold()):
                if obj.parent is None or obj.parent.name not in c.scene.objects:object_row(obj,1,visited)
            if not c.scene.objects:column.label(text='Empty scene')
        layout.separator(factor=45)

class OPENXSI_OT_scene_explorer(bpy.types.Operator):
    bl_idname='openxsi.scene_explorer';bl_label='Scene Hierarchy'
    bl_description='Explore the scene hierarchy in a persistent popup; no viewport is replaced'
    def invoke(self,c,event):
        prepare(c)
        for name in ['wcol_menu_back','wcol_menu_item']:
            getattr(c.preferences.themes[0].user_interface,name).inner=(.663,.659,.655,1)
        bpy.ops.wm.call_panel('INVOKE_DEFAULT',name='OPENXSI_PT_scene_explorer',keep_open=True)
        return {'FINISHED'}
    def execute(self,c):return self.invoke(c,None)

CLASSES=[OPENXSI_PG_scene_tree,OPENXSI_OT_scene_tree_select,OPENXSI_OT_scene_tree_properties,OPENXSI_PT_scene_explorer,OPENXSI_OT_scene_explorer]
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.WindowManager.openxsi_scene_tree=bpy.props.CollectionProperty(type=OPENXSI_PG_scene_tree,options={'SKIP_SAVE'})
    __import__('xsi_explorer').register()
def unregister():
    __import__('xsi_explorer').unregister()
    del bpy.types.WindowManager.openxsi_scene_tree
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
