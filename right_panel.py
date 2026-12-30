"""Native editable XSI-style right panel; isolated from normal Blender layouts."""
import bpy
import layout_state

AREAS=set()
DISPLAYS=set()
ORIGINALS=[]
PANEL_POLLS=[]
TOOL_POLLS=[]
TOOL_REREGISTERED=[]
BUTTON_MENU_ORIGINAL=None
SELECT_ICON_HANDLE=None
SELECT_ICON_ANCHORS={}

def draw_select_icon():
    # Decorative emblem over the real native selection button; input still goes
    # to that button. Anchor in View2D space so it follows scrolling/zooming.
    c=bpy.context
    if not is_right(c) or not c.screen.get('openxsi_optional_mcp',True) or c.region.type!='WINDOW':return
    import math,xsi_layout
    r=c.region;scale=c.preferences.system.ui_scale or 1;key=c.area.as_pointer()
    if key not in SELECT_ICON_ANCHORS:
        SELECT_ICON_ANCHORS[key]=r.view2d.region_to_view(0,r.height-64*scale)[1]
    _,cy=r.view2d.view_to_region(0,SELECT_ICON_ANCHORS[key],clip=False)
    cx=8*scale+(r.width-16*scale)/4
    rect,rounded,polygon=xsi_layout.gpu_shapes()
    def disk(radius,color,dx=0,dy=0):
        polygon([(cx+dx+radius*scale*math.cos(i*math.tau/48),cy+dy+radius*scale*math.sin(i*math.tau/48)) for i in range(48)],color)
    disk(25,(.85,.85,.85,1));disk(23,(.43,.43,.43,1),scale,-scale)
    disk(20,(.56,.56,.56,1))
    polygon([(cx+x*scale*1.2,cy+y*scale*1.2) for x,y in [(-8,12),(-5,-10),(0,-4),(6,-12),(11,-7),(4,1),(11,4)]],(.94,.94,.94,1))


def proportional_property(context):
    obj=context.view_layer.objects.active
    return 'use_proportional_edit' if obj and obj.mode.startswith('EDIT') else 'use_proportional_edit_objects'

def draw_proportional(layout,context):
    ts=context.scene.tool_settings
    layout.label(text='MoveProportional')
    layout.label(text='General')
    layout.prop(ts,proportional_property(context),text='Proportional')
    box=layout.box();box.label(text='Proportional Options')
    box.prop(ts,'proportional_size',text='Distance Limit')
    box.prop(ts,'proportional_edit_falloff',text='Falloff Profile')
    row=box.row();row.enabled=context.mode.startswith('EDIT')
    row.prop(ts,'use_proportional_connected',text='Consider Neighborhood (edge distance)')
    row=layout.row();row.enabled=context.mode.startswith('EDIT')
    row.prop(ts,'use_proportional_projected',text='Projected from View')
    layout.separator()
    layout.label(text='Influence: blue ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬â„¢ purple ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬â„¢ red')
    layout.label(text='Selected points are red')
    if ts.proportional_edit_falloff=='RANDOM':layout.label(text='Random: preview shows the influence envelope')
    layout.label(text='Native curve editing / Bias not yet supported')

class OPENXSI_OT_proportional_options(bpy.types.Operator):
    bl_idname='openxsi.proportional_options';bl_label='MoveProportional'
    def invoke(self,context,event):__import__('proportional_canvas').open_editor(context);return {'FINISHED'}
    def execute(self,context):__import__('proportional_canvas').open_editor(context);return {'FINISHED'}
    def draw(self,context):draw_proportional(self.layout,context)

def button_context_menu(self,context):
    prop=getattr(context,'button_prop',None)
    button=getattr(context,'button_operator',None)
    if is_right(context) and button and (button.bl_rna.identifier in {'Toggle','OPENXSI_OT_prop_toggle'} or getattr(button,'bl_idname','') in {'openxsi.prop_toggle','OPENXSI_OT_prop_toggle'}):
        __import__('proportional_canvas').request(context);return
    if (context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))) and button and button.bl_rna.identifier=='OPENXSI_OT_sphere_animation' and button.action=='SET_ALL':
        __import__('sphere_window').draw_toolbar_menu(self.layout,context);return
    if (context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))) and button and button.bl_rna.identifier=='OPENXSI_OT_sphere_key':
        __import__('sphere_window').draw_context_menu(self.layout,context,button.index);return
    if prop and prop.identifier in __import__('coordinates').PROPERTIES:
        __import__('coordinates').draw_key_menu(self.layout,context,prop.identifier);return
    if is_right(context) and prop and prop.identifier in {'use_proportional_edit','use_proportional_edit_objects'}:
        __import__('proportional_canvas').request(context)
    else:BUTTON_MENU_ORIGINAL(self,context)

def selected_mesh():
    import bmesh
    obj=bpy.context.active_object
    if not obj or obj.type!='MESH' or obj.mode!='EDIT':return None,None,[]
    bm=bmesh.from_edit_mesh(obj.data)
    return obj,bm,[v for v in bm.verts if v.select]

def component_position_get(scene):
    from mathutils import Vector
    if scene.get('openxsi_relative_component_mode',False):return (0,0,0)
    obj,bm,vertices=selected_mesh()
    return tuple(__import__('coordinates').to_xsi(sum((v.co for v in vertices),Vector())/len(vertices))) if vertices else (0,0,0)

def component_position_set(scene,value):
    import bmesh
    from mathutils import Vector
    obj,bm,vertices=selected_mesh()
    if not vertices:return
    center=sum((v.co for v in vertices),Vector())/len(vertices)
    native=__import__('coordinates').to_blender(value)
    delta=native if scene.get('openxsi_relative_component_mode',False) else native-center
    ts=scene.tool_settings
    if ts.use_proportional_edit and delta.length_squared>1e-16:
        import xsi_layout
        area=xsi_layout.target_view(bpy.context)
        if area:
            with bpy.context.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
                if __import__('proportional_profile').needed(bpy.context):
                    __import__('proportional_transform').translate(bpy.context,obj.matrix_world.to_3x3() @ delta)
                    return
                bpy.ops.transform.translate(value=obj.matrix_world.to_3x3() @ delta,orient_type='GLOBAL',
                    use_proportional_edit=True,proportional_edit_falloff=ts.proportional_edit_falloff,
                    proportional_size=ts.proportional_size,use_proportional_connected=ts.use_proportional_connected,
                    use_proportional_projected=ts.use_proportional_projected)
            return
    for vertex in vertices:vertex.co+=delta
    bmesh.update_edit_mesh(obj.data,loop_triangles=True,destructive=False)
    for area in bpy.context.screen.areas:area.tag_redraw()
DISPLAY_TYPES=[('VIEW_3D','3D View'),('XSI_EXPLORER','XSI Explorer'),('OUTLINER','Blender Outliner'),('PROPERTIES','Property Editor'),
               ('ShaderNodeTree','Render Tree'),('GeometryNodeTree','ICE Tree'),
               ('FCURVES','Animation Editor'),('DOPESHEET','DopeSheet'),
               ('IMAGE_EDITOR','Image / Texture Viewer'),('UV','Texture Editor (UV)'),
               ('SPREADSHEET','Spreadsheet'),('INFO','Command History'),('TEXT_EDITOR','Script Editor'),
               ('NLA_EDITOR','Animation Mixer (NLA)'),('CompositorNodeTree','Fx Tree (Compositor)'),
               ('SEQUENCE_EDITOR','Camera Sequencer Editor (Video Sequencer)'),('FILES','Browser')]

def is_right(context):
    area=context.area
    return bool(area and area.type=='PROPERTIES' and (area.as_pointer() in AREAS or
        (context.screen.get('openxsi_right_panel',False) and area.x==max(a.x for a in context.screen.areas)
         and area.height>context.window.height*.6)))

def setup(host=None,*,resize=True):
    context=bpy.context;screen=context.screen
    props=next((a for a in screen.areas if a.type=='PROPERTIES'),None)
    outline=next((a for a in screen.areas if a.type=='OUTLINER'),None)
    if host is None and props and outline and abs(props.x-outline.x)<3 and abs(props.width-outline.width)<3:
        with context.temp_override(area=props):
            bpy.ops.screen.area_join(source_xy=(outline.x+outline.width//2,outline.y+outline.height//2),
                                     target_xy=(props.x+props.width//2,props.y+props.height//2))
    area=host or max((a for a in screen.areas if a.type in {'PROPERTIES','OUTLINER'}),key=lambda a:a.height,default=None)
    if not area:return
    area.type='PROPERTIES';space=area.spaces.active
    AREAS.add(area.as_pointer());screen['openxsi_right_panel']=True
    space.context='TOOL';space.show_region_header=False
    # Remove Blender's Properties tabs from this dedicated XSI panel.
    nav=next((r for r in area.regions if r.type=='NAVIGATION_BAR'),None)
    if nav and nav.width>1:
        with context.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
            bpy.ops.screen.region_toggle(region_type='NAVIGATION_BAR')
    for prop in space.bl_rna.properties:
        if prop.identifier.startswith('show_properties_'):
            setattr(space,prop.identifier,False)
    space.show_properties_tool=True;space.context='TOOL'
    if resize and area.width>166:
        with context.temp_override(area=None,region=None):
            if bpy.ops.screen.area_move.poll():bpy.ops.screen.area_move(x=area.x,y=area.y+area.height//2,delta=area.width-166)
    area.tag_redraw()

class OPENXSI_OT_display(bpy.types.Operator):
    bl_idname='openxsi.display';bl_label='Viewport Display'
    display:bpy.props.EnumProperty(items=[(key,label,'') for key,label in DISPLAY_TYPES])
    keep_layout:bpy.props.BoolProperty(options={'HIDDEN','SKIP_SAVE'})
    def execute(self,context):
        area=context.area
        if not self.keep_layout:
            import footer_controls
            if footer_controls.display_row_change(context,area,self.display):
                footer_controls.request_center_layout(context,3,area,'editor',row_display=self.display)
                return {'FINISHED'}
        import xsi_explorer
        if self.display=='XSI_EXPLORER':
            result=bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT')
            return {'CANCELLED'} if result=={'CANCELLED'} else {'FINISHED'}
        explorer=xsi_explorer.state(area)
        if explorer:
            with context.temp_override(region=next(r for r in area.regions if r.type=='WINDOW')):xsi_explorer.restore(context,explorer)
        DISPLAYS.add(area.as_pointer())
        area.ui_type=self.display
        if self.display in {'FCURVES','DOPESHEET'}:
            area.spaces.active.show_region_header=True
        if self.display=='GeometryNodeTree':
            __import__('ice_tree').prepare(context)
        if self.display=='ShaderNodeTree':
            import render_tree
            render_tree.prepare_pane(context, area, fallback_material=False)
        if self.display=='VIEW_3D':
            space=area.spaces.active
            space.show_region_ui=False;space.show_region_toolbar=False
            space.show_region_tool_header=False;space.show_gizmo_navigate=False
            space.overlay.show_text=False
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_displays(bpy.types.Menu):
    bl_label='Displays'
    def draw(self,context):
        for key,label in DISPLAY_TYPES:
            self.layout.operator('openxsi.display',text=label).display=key

def current_selection_mode(c):
    obj=c.view_layer.objects.active
    if not c.scene.openxsi_selection_pending and obj:
        if obj.mode=='EDIT':
            if obj.type=='MESH':
                flags=c.scene.tool_settings.mesh_select_mode
                return next((key for key,enabled in zip(('VERT','EDGE','FACE'),flags) if enabled),'VERT')
            if obj.type in {'CURVE','SURFACE','LATTICE'}:return 'VERT'
        return 'OBJECT'
    return c.scene.openxsi_selection_intent



def selection_ui_state(c):
    mode=current_selection_mode(c);sc=c.scene
    center=mode=='OBJECT' and sc.tool_settings.use_transform_data_origin
    kind=sc.openxsi_sample_kind
    domains={'POINT':'VERT','BORDER_POINT':'VERT','CREASE_POINT':'VERT','BORDER_EDGE':'EDGE','CREASE_EDGE':'EDGE','ISLAND':'FACE','TRI':'FACE','QUAD':'FACE','NGON':'FACE','BONE':'VERT'}
    domain=domains.get(kind,'OBJECT')
    normal=(kind=='POINT' and mode=='VERT')
    sample_active=not center and domain==mode and (normal or sc.openxsi_active_filter==kind)
    return {'mode':mode,'center':center,'group_label':'Group' if mode=='OBJECT' else 'Cluster',
            'center_enabled':mode=='OBJECT','group_active':sc.openxsi_group_select,
            'sample_label':sc.openxsi_sample_label,'sample_active':sample_active,
            'highlight':None if center else mode}


def selection_indices(c):
    obj=c.active_object
    if not obj or obj.mode!='EDIT':return []
    if obj.type=='MESH':
        import bmesh
        bm=bmesh.from_edit_mesh(obj.data);mode=current_selection_mode(c)
        elements={'VERT':bm.verts,'EDGE':bm.edges,'FACE':bm.faces}[mode]
        elements.index_update()
        return [e.index for e in elements if e.select]
    if obj.type=='LATTICE':return [i for i,p in enumerate(obj.data.points) if p.select]
    if obj.type in {'CURVE','SURFACE'}:
        return [i for i,p in enumerate(p for spline in obj.data.splines for p in (spline.bezier_points if spline.type=='BEZIER' else spline.points)) if getattr(p,'select_control_point',getattr(p,'select',False))]
    return []


def selection_display(c):
    obj=c.active_object;mode=current_selection_mode(c)
    if mode!='OBJECT':
        ids=selection_indices(c)
        return (obj.name if obj and ids else '',','.join(map(str,ids[:80]))+('ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¦' if len(ids)>80 else ''))
    objects=__import__('viewport_behavior').selected(c)
    return (objects[0].name if len(objects)==1 else ('Multi (%d)'%len(objects) if objects else ''),'')


GROUP_SIGNATURES={}
def expand_group_selection(window):
    with bpy.context.temp_override(window=window):
        c=bpy.context;sc=c.scene;key=window.as_pointer()
        if not sc.openxsi_group_select:GROUP_SIGNATURES.pop(key,None);return
        obj=c.active_object;mode=current_selection_mode(c)
        if not obj:return
        signature=(mode,tuple(sorted(o.as_pointer() for o in c.selected_objects)),tuple(selection_indices(c)))
        if GROUP_SIGNATURES.get(key)==signature:return
        if mode=='OBJECT':
            for item in list(c.selected_objects):
                for collection in item.users_collection:
                    if not collection.get('openxsi_group'):continue
                    for member in collection.all_objects:
                        if member.visible_get() and not member.hide_select:member.select_set(True)
        elif obj.type=='MESH' and obj.mode=='EDIT':
            import bmesh
            bm=bmesh.from_edit_mesh(obj.data);layer=bm.verts.layers.deform.active
            import selection_sets as sets
            d={'VERT':'POINT','EDGE':'EDGE','FACE':'FACE'}.get(mode,'POINT');seq=sets.elements(bm,d)
            for cluster in sets.clusters(obj):
                if cluster['domain']!=d:continue
                membership=seq.layers.int.get(cluster['attribute'])
                if membership and any(e.select and e[membership] for e in seq):
                    for e in seq:
                        if e[membership] and not e.hide:e.select_set(True)
            bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
            if layer:
                groups={g for v in bm.verts if v.select for g,w in v[layer].items() if w>0}
                for v in bm.verts:
                    if any(v[layer].get(g,0)>0 for g in groups):v.select_set(True)
                if mode!='VERT':
                    elements=bm.edges if mode=='EDGE' else bm.faces
                    for element in elements:
                        if all(v.select for v in element.verts):element.select_set(True)
                bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
        GROUP_SIGNATURES[key]=(mode,tuple(sorted(o.as_pointer() for o in c.selected_objects)),tuple(selection_indices(c)))
        for area in c.screen.areas:area.tag_redraw()

def apply_pending_selection(window):
    with bpy.context.temp_override(window=window):
        c=bpy.context;sc=c.scene
        if not sc.openxsi_selection_pending:return
        mode=sc.openxsi_selection_intent;obj=c.view_layer.objects.active
        if not obj or (mode!='OBJECT' and obj.type!='MESH' and not (mode=='VERT' and obj.type in {'CURVE','SURFACE','LATTICE'})):return
        import xsi_layout
        target=xsi_layout.target_view(c)
        if not target:return
        with c.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):
            if bpy.ops.openxsi.selection.poll():
                bpy.ops.openxsi.selection(mode=mode);sc.openxsi_selection_pending=False
        for area in c.screen.areas:area.tag_redraw()


def choose_selection_mode(c,mode):
    restore_sample_filter()
    c.scene.tool_settings.use_transform_data_origin=False
    c.scene.openxsi_transform_tool='NONE'
    c.scene.openxsi_active_filter=mode
    c.scene.openxsi_selection_intent=mode
    c.scene.openxsi_selection_pending=True
    apply_pending_selection(c.window)
    if mode=='OBJECT':c.scene.openxsi_selection_pending=False
    for area in c.screen.areas:area.tag_redraw()


class OPENXSI_OT_right_action(bpy.types.Operator):
    bl_idname='openxsi.right_action';bl_label='OpenXSI Panel Action'
    bl_description='Switch selection mode or activate the chosen editing tool in the last modeling viewport'
    action:bpy.props.StringProperty()
    def execute(self,context):return self.invoke(context,None)
    def invoke(self,context,event):
        import xsi_layout
        if self.action=='GROUP_FILTER':
            context.scene.openxsi_group_select=not context.scene.openxsi_group_select
            expand_group_selection(context.window);return {'FINISHED'}
        if self.action=='CENTER':
            old=context.scene.tool_settings.use_transform_data_origin
            choose_selection_mode(context,'OBJECT')
            context.scene.tool_settings.use_transform_data_origin=not old
            return {'FINISHED'}
        if self.action in {'SCALE','ROTATE','TRANSLATE'}:
            __import__('transform_panel').activate(context,self.action)
            try:__import__('component_manip').restore_for_tool(context,self.action)
            except Exception:pass
            return {'FINISHED'}
        if self.action=='SELECT_TOOL':
            context.scene.openxsi_transform_tool='NONE'
            target=xsi_layout.target_view(context)
            if target:
                with context.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):
                    bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
            return {'FINISHED'}
        if self.action in {'OBJECT','VERT','EDGE','FACE'}:
            choose_selection_mode(context,self.action);return {'FINISHED'}
        if self.action.startswith('ORIENT_'):
            __import__('component_manip').set_orient(context,self.action[7:])
            return {'FINISHED'}
        if self.action=='COG':
            ts=context.scene.tool_settings
            __import__('component_manip').set_cog(context,ts.transform_pivot_point!='MEDIAN_POINT')
            return {'FINISHED'}
        if self.action=='CNSCOMP':
            cur=bool(getattr(context.scene,'openxsi_cns_comp',False))
            context.scene.openxsi_cns_comp=not cur
            try:__import__('footer_controls').notice(context,'Constraint Compensation (CnsComp): '+('ON' if not cur else 'OFF'))
            except Exception:pass
            for a in context.screen.areas:a.tag_redraw()
            return {'FINISHED'}
        if self.action=='CHLDCOMP':
            ts=context.scene.tool_settings
            ts.use_transform_skip_children=not ts.use_transform_skip_children
            try:__import__('footer_controls').notice(context,'Child Compensation (ChldComp): '+('ON' if ts.use_transform_skip_children else 'OFF'))
            except Exception:pass
            for a in context.screen.areas:a.tag_redraw()
            return {'FINISHED'}
        if self.action=='SNAP':
            ts=context.scene.tool_settings;ts.use_snap=not ts.use_snap;return {'FINISHED'}
        target=xsi_layout.target_view(context)
        if not target:
            self.report({'WARNING'},'Return one viewport to 3D View first');return {'CANCELLED'}
        action=self.action;window=context.window;pointer=target.as_pointer()
        def run():
            area=next((a for a in window.screen.areas if a.as_pointer()==pointer),None)
            if not area:return None
            with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
                if action in {'OBJECT','VERT','EDGE','FACE'}:
                    if bpy.ops.openxsi.selection.poll():bpy.ops.openxsi.selection(mode=action)
                    for view in layout_state.views(window.screen):view.tag_redraw()
                elif action in {'SCALE','ROTATE','TRANSLATE'}:
                    bpy.ops.wm.tool_set_by_id(name={'SCALE':'builtin.scale','ROTATE':'builtin.rotate','TRANSLATE':'builtin.move'}[action])
                elif action=='FREEZE' and bpy.ops.object.transform_apply.poll():
                    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
                elif action=='FREEZEM' and bpy.ops.object.convert.poll():bpy.ops.object.convert(target='MESH')
                elif action=='PARENT' and bpy.ops.object.parent_set.poll():bpy.ops.object.parent_set('INVOKE_DEFAULT')
                elif action=='CUT' and bpy.ops.object.parent_clear.poll():bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
                elif action=='GROUP':bpy.ops.openxsi.object_group('INVOKE_DEFAULT',action='CREATE')
                elif action=='FRAME' and bpy.ops.openxsi.frame.poll():bpy.ops.openxsi.frame()
                elif action=='REFERENCE' and bpy.ops.transform.create_orientation.poll():
                    bpy.ops.transform.create_orientation(name='OpenXSI Reference',use=True,overwrite=True)
                    try:__import__('component_manip').set_orient(bpy.context,'REF')
                    except Exception:pass
            return None
        bpy.app.timers.register(run,first_interval=.01)
        return {'FINISHED'}

def action(layout,label,name,enabled=True):
    row=layout.row();row.enabled=enabled
    row.operator_context='INVOKE_DEFAULT'
    active=(name in {'OBJECT','VERT','EDGE','FACE'} and selection_ui_state(bpy.context)['highlight']==name) or (name in {'SCALE','ROTATE','TRANSLATE'} and bpy.context.scene.openxsi_transform_tool==name)
    row.operator('openxsi.right_action',text=label,depress=active).action=name

class RightPanel:
    bl_space_type='PROPERTIES';bl_region_type='WINDOW';bl_context='scene'
    @classmethod
    def poll(cls,context):return is_right(context) and context.screen.get('openxsi_optional_mcp',True) and cls.__name__=='OPENXSI_PT_right_select'

class OPENXSI_OT_selection_set(bpy.types.Operator):
    bl_idname='openxsi.selection_set';bl_label='Select Objects'
    kind:bpy.props.StringProperty(default='ALL')
    collection:bpy.props.StringProperty()
    @classmethod
    def poll(cls,context):return context.mode=='OBJECT'
    def execute(self,context):
        available=list(context.view_layer.objects);active=context.active_object
        selected={o for o in available if o.select_get()}
        if self.kind=='ALL':objects=set(available)
        elif self.kind=='NONE':objects=set()
        elif self.kind=='INVERT':objects=set(available)-selected
        elif self.kind=='COLLECTION':
            collection=bpy.data.collections.get(self.collection)
            objects=set(collection.all_objects) if collection else set()
        elif not active:return {'CANCELLED'}
        elif self.kind=='BRANCH':objects={active,*active.children_recursive}
        elif self.kind=='CHILDREN':objects=set(active.children)
        elif self.kind=='PARENT':objects={active.parent} if active.parent else set()
        elif self.kind=='SIBLINGS':objects={o for o in available if o.parent==active.parent}
        else:return {'CANCELLED'}
        objects.intersection_update(available)
        reveal=set(__import__('pass_manager').editable_visibility(context,[obj for obj in objects if obj.hide_get()]))
        for obj in available:
            if obj in reveal:obj.hide_set(False)
            obj.select_set(obj in objects)
        context.view_layer.objects.active=active if active in objects else next(iter(sorted(objects,key=lambda o:o.name)),None)
        for area in context.screen.areas:area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_selection(bpy.types.Menu):
    bl_label='Selection'
    def draw(self,context):
        col=self.layout.column();col.enabled=context.mode=='OBJECT'
        for key,label in [('ALL','Select All'),('NONE','Deselect All'),('INVERT','Invert Selection'),('BRANCH','Branch (object and descendants)'),('PARENT','Parent'),('CHILDREN','Children'),('SIBLINGS','Siblings')]:
            col.operator('openxsi.selection_set',text=label).kind=key
        if context.mode!='OBJECT':self.layout.label(text='Object mode required')
        self.layout.menu('OPENXSI_MT_groups',text='Groups')

class OPENXSI_MT_groups(bpy.types.Menu):
    bl_label='Groups'
    def draw(self,context):
        __import__('selection_sets').group_menu(self.layout,context)

class OPENXSI_OT_cluster_select(bpy.types.Operator):
    bl_idname='openxsi.cluster_select';bl_label='Select Vertex Group'
    bl_description='Select the Blender vertex group as a point cluster; enters mesh edit mode'
    bl_options={'UNDO'}
    group:bpy.props.StringProperty()
    @classmethod
    def poll(cls,context):return bool(context.active_object and context.active_object.type=='MESH')
    def execute(self,context):
        import xsi_layout
        area=xsi_layout.target_view(context)
        if not area:return {'CANCELLED'}
        obj=context.active_object;group=obj.vertex_groups.get(self.group)
        if not group:return {'CANCELLED'}
        with context.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
            if obj.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='VERT');bpy.ops.mesh.select_all(action='DESELECT')
            obj.vertex_groups.active_index=group.index
            bpy.ops.object.vertex_group_select()
        return {'FINISHED'}

class OPENXSI_MT_clusters(bpy.types.Menu):
    bl_label='Clusters'
    def draw(self,context):
        __import__('selection_sets').cluster_menu(self.layout,context)
        obj=context.active_object
        if obj and obj.type=='MESH' and obj.vertex_groups:
            self.layout.separator();self.layout.label(text='Blender Weight Groups')
            for group in obj.vertex_groups:self.layout.operator('openxsi.cluster_select',text=group.name).group=group.name


class OPENXSI_OT_mcp_collapse(bpy.types.Operator):
    bl_idname='openxsi.mcp_collapse';bl_label='Collapse / Expand MCP Section'
    section_name:bpy.props.StringProperty()
    def execute(self,context):
        key='openxsi_mcp_col_'+self.section_name
        context.screen[key]=not bool(context.screen.get(key,False))
        for a in context.screen.areas:a.tag_redraw()
        return {'FINISHED'}

def is_section_collapsed(context,label):
    return bool(context and context.screen and context.screen.get('openxsi_mcp_col_'+label,False))

def section(layout,label,menu=None,context=None):
    ctx=context or bpy.context
    col=is_section_collapsed(ctx,label)
    bar=layout.box();bar.scale_y=.75
    split=bar.split(factor=.18,align=True)
    triangle=split.row(align=True);triangle.emboss='NONE'
    op=triangle.operator('openxsi.mcp_collapse',text='',icon='TRIA_RIGHT' if col else 'TRIA_DOWN')
    op.section_name=label
    row=split.row(align=True);row.alignment='RIGHT';row.emboss='NONE'
    if menu:row.menu(menu,text=label)
    else:
        op2=row.operator('openxsi.mcp_collapse',text=label)
        op2.section_name=label
    return not col


SAMPLE_SELECTION_BACKUP={}


def restore_sample_filter():
    for obj,previous in list(SAMPLE_SELECTION_BACKUP.values()):
        try:obj.hide_select=previous
        except ReferenceError:pass
    SAMPLE_SELECTION_BACKUP.clear()


class OPENXSI_OT_sample_filter(bpy.types.Operator):
    bl_idname='openxsi.sample_filter';bl_label='Choose Selection Filter'
    bl_description='Choose a component selection or restrict mouse selection to matching scene objects'
    kind:bpy.props.StringProperty()
    label:bpy.props.StringProperty()
    def execute(self,c):
        import xsi_layout
        area=xsi_layout.target_view(c)
        if not area:return {'CANCELLED'}
        obj=c.active_object
        object_types={'Null':{'EMPTY'},'Curve':{'CURVE'},'Polygon Mesh':{'MESH'},'Surface Mesh':{'SURFACE'},'Point Cloud':{'POINTCLOUD'},'Implicit Primitive':{'META'},'Geometry':{'MESH','CURVE','SURFACE','META','FONT','POINTCLOUD','VOLUME'},'SceneObject':None,'Light':{'LIGHT'},'Camera':{'CAMERA'},'Lattice':{'LATTICE'}}
        if self.kind not in set(object_types)|{'POINT','BONE','BORDER_EDGE','CREASE_EDGE','BORDER_POINT','CREASE_POINT','ISLAND','TRI','QUAD','NGON'}:
            return {'CANCELLED'}
        with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
            c.scene.tool_settings.use_transform_data_origin=False
            if self.kind in object_types:
                if obj and obj.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
                restore_sample_filter();types=object_types[self.kind]
                for item in c.scene.objects:
                    if types is not None and item.type not in types:
                        SAMPLE_SELECTION_BACKUP[item.as_pointer()]=(item,item.hide_select);item.hide_select=True
                        item.select_set(False)
                c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False
            elif self.kind=='POINT':
                restore_sample_filter();choose_selection_mode(c,'VERT')
            elif self.kind=='BONE':
                if not obj or obj.type!='ARMATURE':return {'CANCELLED'}
                restore_sample_filter()
                if obj.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')
            else:
                if not obj or obj.type!='MESH':return {'CANCELLED'}
                restore_sample_filter()
                mode='EDGE' if self.kind in {'BORDER_EDGE','CREASE_EDGE'} else ('VERT' if self.kind in {'BORDER_POINT','CREASE_POINT'} else 'FACE')
                choose_selection_mode(c,mode)
                if self.kind=='ISLAND':bpy.ops.mesh.select_linked()
                else:
                    import bmesh
                    bm=bmesh.from_edit_mesh(obj.data)
                    for face in bm.faces:face.select_set(False)
                    for edge in bm.edges:edge.select_set(False)
                    for vertex in bm.verts:vertex.select_set(False)
                    crease=bm.edges.layers.float.get('crease_edge')
                    edges=[edge for edge in bm.edges if edge.is_boundary] if self.kind.startswith('BORDER') else [edge for edge in bm.edges if crease and edge[crease]>0]
                    if self.kind in {'BORDER_EDGE','CREASE_EDGE'}:
                        for edge in edges:edge.select_set(True)
                    elif self.kind in {'BORDER_POINT','CREASE_POINT'}:
                        for edge in edges:
                            for vertex in edge.verts:vertex.select_set(True)
                    else:
                        for face in bm.faces:
                            if len(face.verts)=={'TRI':3,'QUAD':4}.get(self.kind,-1) or (self.kind=='NGON' and len(face.verts)>4):face.select_set(True)
                    bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
        c.scene.openxsi_sample_label='Point' if self.kind=='POINT' else self.label
        c.scene.openxsi_sample_kind=self.kind
        c.scene.openxsi_active_filter=self.kind
        for view in c.screen.areas:view.tag_redraw()
        return {'FINISHED'}


class OPENXSI_MT_sample(bpy.types.Menu):
    bl_label='Sample'
    def draw(self,c):
        layout=self.layout.column(align=True);layout.emboss='NONE';obj=c.active_object;mesh=bool(obj and obj.type=='MESH')
        def item(label,kind=None,enabled=True):
            row=layout.row();row.enabled=enabled and kind is not None
            if kind is None:
                op=row.operator('openxsi.sample_filter',text=label);op.kind='UNAVAILABLE';op.label=label
            else:
                op=row.operator('openxsi.sample_filter',text=label);op.kind=kind;op.label=label
        def group(label):layout.separator();layout.label(text=label)
        item('Sample','POINT')
        group('Custom Subcomponent')
        for label,kind in [('Border Edge','BORDER_EDGE'),('Crease Edge','CREASE_EDGE'),('Border Point','BORDER_POINT'),('Crease Point','CREASE_POINT'),('Polygon Island','ISLAND'),('Triangle','TRI'),('Quad','QUAD'),('N-gon','NGON')]:item(label,kind,mesh)
        item('Curve Bezier Knot');item('Curve NonBezier Knot')
        group('Objects')
        for label in ['Null','Curve','Polygon Mesh','Surface Mesh','Point Cloud','Implicit Primitive','Geometry','SceneObject']:item(label,label)
        item('Annotation Object')
        group('Scene Elements')
        for label in ['Model','Group','Transform Group']:item(label)
        group('Lights and Cameras');item('Light','Light');item('Camera','Camera')
        group('Control Objects');item('Texture Control Object');item('Control Object');item('Lattice','Lattice')
        group('Rigging');item('Chain Element');item('Bone','BONE',bool(obj and obj.type=='ARMATURE'));item('Effector');item('Chain Root')
        group('Custom Object')
        for label in ['Obj w Annotation','Obj w Custom PSet','Obj w Marking Set','Obj w Synoptic','Obj w Fcv Anim','Obj w Expression','Obj w Constraint','Obj w Mixer Anim','Obj w Shapes','Obj w Custom Op','Obj w Dynamics','Dynamic Cns']:item(label)
        group('Properties');item('Joint','BONE',bool(obj and obj.type=='ARMATURE'))
        for label in ['Constraint','Operator','Material']:item(label)
        group('Custom Property');item('Local Material')


class OPENXSI_PT_right_select(RightPanel,bpy.types.Panel):
    bl_label='Select';bl_order=0;bl_options={'HIDE_HEADER'}
    def draw(self,context):
        layout=self.layout;layout.use_property_split=False;layout.use_property_decorate=False
        layout.scale_y=1.05;obj=context.active_object
        if section(layout,'Select','OPENXSI_MT_sample',context):
            row=layout.row(align=True);split=row.split(factor=.5,align=True)
            arrow=split.column(align=True);arrow.scale_y=2.8
            arrow.operator('openxsi.right_action',text='',icon='NONE',emboss=False).action='SELECT_TOOL'
            state=selection_ui_state(context)
            col=split.column(align=True);col.scale_y=1.4
            col.operator('openxsi.right_action',text=state['group_label'],depress=state['group_active']).action='GROUP_FILTER'
            center=col.row(align=True);center.enabled=state['center_enabled']
            center.operator('openxsi.right_action',text='Center',depress=state['center']).action='CENTER'
            for pair in [[('Object','OBJECT'),('Point','VERT')],[('Edge','EDGE'),('Polygon','FACE')]]:
                row=layout.row(align=True)
                for label,key in pair:action(row,label,key)
            filter_row=layout.row(align=True);split=filter_row.split(factor=.87,align=True)
            label_button=split.operator('openxsi.sample_filter',text=state['sample_label'],depress=state['sample_active'])
            label_button.kind=context.scene.openxsi_sample_kind;label_button.label=context.scene.openxsi_sample_label
            split.menu('OPENXSI_MT_sample',text='')
            names=selection_display(context)
            if obj and obj.mode=='OBJECT' and len(context.selected_objects)==1:layout.prop(obj,'name',text='')
            else:layout.prop(context.scene,'openxsi_selection_name_display',text='')
            layout.prop(context.scene,'openxsi_subselection_display',text='')
            row=layout.row(align=True);row.operator_context='INVOKE_DEFAULT';row.operator('openxsi.open_explorer',text='Explore',icon='TRIA_LEFT');row.operator('openxsi.xsi_explorer',text='Scene')
            row=layout.row(align=True);row.menu('OPENXSI_MT_selection',text='Selection');row.menu('OPENXSI_MT_clusters',text='Clusters')
        OPENXSI_PT_right_transform.draw(self,context)
        OPENXSI_PT_right_snap.draw(self,context)
        OPENXSI_PT_right_constrain.draw(self,context)
        OPENXSI_PT_right_edit.draw(self,context)


class OPENXSI_OT_open_explorer(bpy.types.Operator):
    bl_idname='openxsi.open_explorer';bl_label='XSI Explorer'
    def execute(self,context):
        popup=context.preferences.themes[0].user_interface
        for name in ['wcol_menu_back','wcol_menu_item']:
            getattr(popup,name).inner=(.875,.875,.875,1)
        return bpy.ops.wm.call_panel('INVOKE_DEFAULT',name='OPENXSI_PT_explore_popup',keep_open=False)
    def invoke(self,context,event):return self.execute(context)

class OPENXSI_OT_explore_select(bpy.types.Operator):
    bl_idname='openxsi.explore_select';bl_label='Select Scene Object'
    object_name:bpy.props.StringProperty()
    def execute(self,context):
        obj=context.scene.objects.get(self.object_name)
        if obj is None:return {'CANCELLED'}
        for other in context.view_layer.objects:other.select_set(False)
        if obj.hide_get() and __import__('pass_manager').editable_visibility(context,[obj]):obj.hide_set(False)
        obj.select_set(True);context.view_layer.objects.active=obj
        for area in context.screen.areas:area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_explore_category(bpy.types.Operator):
    bl_idname='openxsi.explore_category';bl_label='Explore'
    category:bpy.props.StringProperty(default='Scene')
    def invoke(self,context,event):return context.window_manager.invoke_popup(self,width=420)
    def execute(self,context):return context.window_manager.invoke_popup(self,width=420)
    def draw(self,context):
        layout=self.layout;category=self.category;layout.label(text=category)
        layout.separator();obj=context.active_object
        found=False
        if category=='Application':
            layout.label(text='Open XSI - Blender '+bpy.app.version_string)
            layout.operator('openxsi.preferences_ppg',text='Preferences')
        elif category in {'Scene','Lights','Cameras'}:
            objects=sorted((o for o in context.scene.objects if category=='Scene' or o.type=={'Lights':'LIGHT','Cameras':'CAMERA'}.get(category)),key=lambda o:o.name)
            col=layout.column(align=True)
            for item in objects:col.operator('openxsi.explore_select',text=item.name,icon='CAMERA_DATA' if item.type=='CAMERA' else 'OBJECT_DATA').object_name=item.name
            if not objects:layout.label(text='No objects')
        elif category in {'Layers','Passes','Current Layer','Current Pass'}:
            layers=[context.view_layer] if category.startswith('Current ') else context.scene.view_layers
            for layer in layers:
                layout.label(text=layer.name,icon='RENDERLAYERS')
                layout.prop(layer,'use',text='Include in Render')
        elif category in {'Groups','Current Group'}:
            for collection in bpy.data.collections:layout.label(text=collection.name,icon='OUTLINER_COLLECTION')
        elif category in {'Environments','Current Environment'}:
            worlds=[context.scene.world] if category=='Current Environment' else bpy.data.worlds
            for world in worlds:
                if world:
                    layout.label(text=world.name,icon='WORLD');layout.prop(world,'color',text='Color')
        elif category in {'Materials','Shaders'}:
            for material in bpy.data.materials:layout.label(text=material.name,icon='MATERIAL')
        elif category=='Images':
            for image in bpy.data.images:layout.label(text=image.name,icon='IMAGE_DATA')
        elif category=='Sources/Clips':
            for clip in bpy.data.movieclips:layout.label(text=clip.name,icon='TRACKER')
            for sound in bpy.data.sounds:layout.label(text=sound.name,icon='SOUND')
            if not bpy.data.movieclips and not bpy.data.sounds:layout.label(text='No movie or audio sources')
        elif category in {'Animation','Mixers'}:
            if category=='Animation':
                for action in bpy.data.actions:layout.label(text=action.name,icon='ACTION')
                if not bpy.data.actions:layout.label(text='No animation actions')
            elif obj and obj.animation_data:
                for track in obj.animation_data.nla_tracks:
                    layout.label(text=track.name,icon='NLA');layout.prop(track,'mute')
                if not obj.animation_data.nla_tracks:layout.label(text='No animation tracks')
            else:layout.label(text='No animation tracks on the active object')
        elif category=='Audio':
            for sound in bpy.data.sounds:
                layout.label(text=sound.name,icon='SOUND');layout.prop(sound,'filepath',text='Source')
            if not bpy.data.sounds:layout.label(text='No audio sources')
        elif category in {'Property Maps','Texture Projections'}:
            data=getattr(obj,'data',None)
            items=(getattr(data,'attributes',[]) if category=='Property Maps' else getattr(data,'uv_layers',[]))
            for item in items:layout.label(text=item.name,icon='GROUP_UVS' if category=='Texture Projections' else 'SPREADSHEET')
            if not len(items):layout.label(text='No attributes' if category=='Property Maps' else 'No UV maps')
        elif category=='Custom/Proxy Parameter Sets':
            if obj:
                for key in obj.keys():
                    if key!='_RNA_UI':layout.prop(obj,'["'+key.replace('"','\\"')+'"]',text=key);found=True
            if not found:layout.label(text='No custom properties on the active object')
        elif category=='Operators':
            layout.label(text='Blender modifiers on the active object')
            if obj:
                for modifier in obj.modifiers:layout.label(text=modifier.name)
        elif category=='Constraints':
            if obj:
                for constraint in obj.constraints:layout.label(text=constraint.name,icon='CONSTRAINT')
        else:layout.label(text='XSI equivalent pending',icon='INFO')

def explore_item(layout,label):
    layout.operator_context='INVOKE_DEFAULT'
    row=layout.row(align=True);row.alignment='LEFT'
    row.operator('openxsi.explore_category',text=label,emboss=False).category=label

class OPENXSI_MT_explore_scene(bpy.types.Menu):
    bl_label='Scene'
    def draw(self,context):
        for label in ['Scene','Layers','Passes','Environments','Lights','Cameras','Groups','Operators','Constraints']:
            explore_item(self.layout,label)

def explore_heading(layout,text):
    band=layout.box();band.scale_y=.78
    band.label(text=text)

class OPENXSI_PT_explore_popup(bpy.types.Panel):
    bl_space_type='VIEW_3D';bl_region_type='WINDOW';bl_label='Explore'
    def draw(self,context):
        self.layout.ui_units_x=10
        draw_explore_contents(self.layout,context,True)

class OPENXSI_MT_explore(bpy.types.Menu):
    bl_label='Explore'
    def draw(self,context):
        draw_explore_contents(self.layout,context,False)

def draw_explore_contents(parent,context,bands=False):
    heading=explore_heading if bands else lambda layout,text:layout.label(text=text)
    layout=parent.column(align=True)
    layout.scale_y=.85
    layout.emboss='NORMAL'
    heading(layout,'Application')
    explore_item(layout,'Application')
    row=layout.row(align=True);row.alignment='LEFT';row.operator('openxsi.preferences_ppg',text='Preferences',emboss=False,icon='PREFERENCES')
    heading(layout,'Scene')
    for label in ['Layers','Passes','Environments']:explore_item(layout,label)
    layout.separator()
    for label in ['Lights','Cameras','Groups']:explore_item(layout,label)
    layout.separator()
    for label in ['Operators','Property Maps','Constraints','Shaders','Mixers','Texture Projections','Custom/Proxy Parameter Sets']:explore_item(layout,label)
    heading(layout,'Current')
    for label in ['Current Layer','Current Pass','Current Environment']:explore_item(layout,label)
    heading(layout,'Sources/Clips')
    for label in ['Sources/Clips','Animation','Audio','Images','Materials']:explore_item(layout,label)

class OPENXSI_PT_right_transform(RightPanel,bpy.types.Panel):
    bl_label='Transform';bl_order=1
    def draw(self,context):
        import transform_panel
        layout=self.layout;obj=context.active_object;ts=context.scene.tool_settings
        if not section(layout,'Transform','OPENXSI_MT_transform_options',context):return
        for prop,label,tool in [('scale','s','SCALE'),('rotation_euler','r','ROTATE'),('location','t','TRANSLATE')]:
            group=layout.split(factor=.82,align=True);values=group.column(align=False)
            component=bool(obj and obj.mode=='EDIT' and obj.type=='MESH' and prop=='location')
            values.enabled=not obj or obj.mode=='OBJECT' or component
            special='rotation_quaternion' if obj and prop=='rotation_euler' and obj.rotation_mode=='QUATERNION' else ('rotation_axis_angle' if obj and prop=='rotation_euler' and obj.rotation_mode=='AXIS_ANGLE' else None)
            for i,axis in enumerate('wxyz' if special else 'xyz'):
                row=values.row(align=True);fields=row.split(factor=.68,align=True)
                if special:fields.prop(obj,'openxsi_quaternion' if special=='rotation_quaternion' else 'openxsi_axis_angle',index=i,text='')
                elif component:fields.prop(context.scene,'openxsi_component_position',index=i,text='')
                elif obj and not (prop=='rotation_euler' and obj.rotation_mode in {'QUATERNION','AXIS_ANGLE'}):fields.prop(obj,{'location':'openxsi_position','rotation_euler':'openxsi_rotation'}.get(prop,prop),index=(__import__('coordinates').scale_index(obj,i) if prop=='scale' else i),text='')
                else:fields.prop(context.scene,'openxsi_idle_'+prop,index=i,text='')
                if axis in 'xyz':
                    j='xyz'.index(axis);on=context.scene.openxsi_transform_tool==tool and transform_panel.axes(context.scene,tool)[j]
                    op=fields.operator('openxsi.transform_axis',text=axis.upper(),icon_value=transform_panel.icon(j,on),depress=on);op.tool=tool;op.axis=j
                else:fields.label(text=axis)
            tools=group.column(align=False);action(tools,label,tool,True)
            tools.separator(factor=.2)
            op=tools.operator('openxsi.transform_axis',text='',icon='ALIGN_JUSTIFY');op.tool=tool;op.axis=-1
            layout.separator(factor=.15)
        cur_orient=__import__('coordinates').orientation_kind(context)
        comp_mode=bool(obj and obj.mode=='EDIT')
        scale_mode=(context.scene.openxsi_transform_tool=='SCALE')
        row=layout.row(align=True)
        for key,label in [('GLOBAL','Global'),('LOCAL','Local')]:
            row.operator('openxsi.right_action',text=label,depress=cur_orient==key).action='ORIENT_'+key
        if scale_mode:
            op_u=row.operator('openxsi.comp_manip_toggle',text='Uni',depress=bool(getattr(context.scene,'openxsi_scale_uni',False)))
            op_u.action='UNI'
        else:
            row.operator('openxsi.right_action',text='View',depress=cur_orient=='VIEW').action='ORIENT_VIEW'
        row=layout.row(align=True)
        if comp_mode:
            row.operator('openxsi.right_action',text='Obj',depress=cur_orient=='OBJECT').action='ORIENT_OBJECT'
        else:
            par_sub=row.row(align=True);par_sub.enabled=bool(obj and obj.parent)
            par_sub.operator('openxsi.right_action',text='Par',depress=cur_orient=='PARENT').action='ORIENT_PARENT'
        ref_sub=row.row(align=True);ref_sub.enabled=bool(obj)
        ref_sub.operator('openxsi.right_action',text='Ref',depress=cur_orient=='REF').action='REFERENCE'
        if scale_mode:
            op_v=row.operator('openxsi.comp_manip_toggle',text='Vol',depress=bool(getattr(context.scene,'openxsi_scale_vol',False)))
            op_v.action='VOL'
        else:
            row.operator('openxsi.right_action',text='Plane',depress=cur_orient=='PLANE').action='ORIENT_PLANE'
        row=layout.row(align=True);row.operator('openxsi.right_action',text='COG',depress=ts.transform_pivot_point=='MEDIAN_POINT').action='COG'
        row.operator('openxsi.prop_toggle',text='Prop',depress=bool(getattr(ts,proportional_property(context))))
        if obj and obj.type=='MESH':row.prop(obj.data,'use_mirror_x',text='Sym',toggle=True)
        else:
            pending=row.row();pending.enabled=False;pending.operator('openxsi.right_action',text='Sym').action='SYMMETRY'


class OPENXSI_OT_channel_lock(bpy.types.Operator):
    bl_idname='openxsi.channel_lock';bl_label='Lock Transform Channels';bl_options={'UNDO'}
    channel:bpy.props.EnumProperty(items=[(p,p,'') for p in ['lock_scale','lock_rotation','lock_location']])
    def execute(self,c):
        obj=c.active_object
        if not obj:return {'CANCELLED'}
        lock=not all(getattr(obj,self.channel));setattr(obj,self.channel,(lock,)*3)
        return {'FINISHED'}


class OPENXSI_OT_constraint(bpy.types.Operator):
    bl_idname='openxsi.constraint';bl_label='Add Constraint'
    bl_options={'UNDO'}
    kind:bpy.props.EnumProperty(items=[
        ('COPY_LOCATION','Position',''),('COPY_ROTATION','Orientation',''),('COPY_SCALE','Scaling',''),
        ('POSE','Pose',''),('COPY_TRANSFORMS','Pose (Direct)',''),('TRACK_TO','Direction',''),
        ('UP_VECTOR','Up Vector',''),('LIMIT_DISTANCE','Distance',''),('SHRINKWRAP','Surface',''),
        ('FOLLOW_PATH','Curve (Path)',''),('OBJ_TO_CLUSTER','Object to Cluster',''),('TWO_POINTS','Two Points',''),
    ],default='COPY_LOCATION')
    tab:bpy.props.StringProperty(default='ADD')
    target_name:bpy.props.StringProperty(name='Target')
    @classmethod
    def poll(cls,context):return bool(context.active_object and context.mode in {'OBJECT','POSE'})
    def invoke(self,context,event):
        if not bpy.app.background:
            import rigging_ppg
            return rigging_ppg.open_constraint_ppg(context,self.kind,tab=self.tab or 'ADD')
        return self.execute(context)
    def execute(self,context):
        import rigging_ppg
        obj=context.active_object
        holder=context.active_pose_bone if (obj and obj.type=='ARMATURE' and context.mode=='POSE' and context.active_pose_bone) else obj
        tname=self.target_name or next((o.name for o in context.selected_objects if o!=obj),'')
        try:
            rigging_ppg.apply_softimage_constraint(
                context,holder,obj,self.kind,tname,
                maintain_offset=bool(getattr(context.scene,'openxsi_cns_comp',False)),
            )
            return {'FINISHED'}
        except ValueError as err:
            self.report({'WARNING'},str(err));return {'CANCELLED'}

class OPENXSI_MT_constraints(bpy.types.Menu):
    bl_label='Constrain'
    def draw(self,context):
        self.layout.operator_context='INVOKE_DEFAULT'
        for key,label in [
            ('COPY_LOCATION','Position'),('COPY_ROTATION','Orientation'),('COPY_SCALE','Scaling'),
            ('POSE','Pose'),('TRACK_TO','Direction'),('UP_VECTOR','Up Vector'),
            ('LIMIT_DISTANCE','Distance'),('SHRINKWRAP','Surface'),('FOLLOW_PATH','Curve (Path)'),
            ('OBJ_TO_CLUSTER','Object to Cluster'),('TWO_POINTS','Two Points'),
        ]:
            op=self.layout.operator('openxsi.constraint',text=label);op.kind=key;op.tab='ADD'
        self.layout.separator()
        cns_on=bool(getattr(context.scene,'openxsi_cns_comp',False))
        self.layout.operator('openxsi.right_action',text='Constraint Compensation',icon='CHECKBOX_HLT' if cns_on else 'CHECKBOX_DEHLT').action='CNSCOMP'
        self.layout.separator()
        op_i=self.layout.operator('openxsi.constraint',text='Inspect Constraints...',icon='CONSTRAINT');op_i.tab='ACTIVE'
        self.layout.operator('openxsi.relax_constraints',text='Remove All Constraints (Relax)',icon='X')

class OPENXSI_PT_right_snap(RightPanel,bpy.types.Panel):
    bl_label='Snap';bl_order=2
    def draw(self,context):
        if not section(self.layout,'Snap','OPENXSI_MT_snap_options',context):return
        ts=context.scene.tool_settings;row=self.layout.row(align=True)
        row.operator('openxsi.right_action',text='ON',depress=ts.use_snap).action='SNAP'
        for key,icon in [('VERTEX','SNAP_VERTEX'),('EDGE','SNAP_EDGE'),('FACE','SNAP_FACE'),('INCREMENT','SNAP_INCREMENT')]:row.prop_enum(ts,'snap_elements',key,text='',icon=icon)


class OPENXSI_MT_snap_options(bpy.types.Menu):
    bl_label='Snap Options'
    def draw(self,context):
        ts=context.scene.tool_settings
        for prop,label in [('use_snap_translate','Translation'),('use_snap_rotate','Rotation'),('use_snap_scale','Scaling'),('use_snap_align_rotation','Align Rotation to Target'),('use_snap_backface_culling','Ignore Backfaces')]:
            self.layout.prop(ts,prop,text=label)

class OPENXSI_PT_right_constrain(RightPanel,bpy.types.Panel):
    bl_label='Constrain';bl_order=3
    def draw(self,context):
        if not section(self.layout,'Constrain','OPENXSI_MT_constraints',context):return
        row=self.layout.row(align=True);obj=context.active_object
        enabled=context.mode=='OBJECT' and bool(obj)
        action(row,'Parent','PARENT',enabled and len(context.selected_objects)>1)
        action(row,'Cut','CUT',enabled and obj.parent is not None)
        row=self.layout.row(align=True)
        cns_on=bool(getattr(context.scene,'openxsi_cns_comp',False))
        chld_on=bool(context.scene.tool_settings.use_transform_skip_children)
        cns_col=row.row(align=True);cns_col.alert=cns_on
        cns_col.operator('openxsi.right_action',text='CnsComp',depress=cns_on).action='CNSCOMP'
        chld_col=row.row(align=True);chld_col.alert=chld_on
        chld_col.operator('openxsi.right_action',text='ChldComp',depress=chld_on).action='CHLDCOMP'


class OPENXSI_PT_right_edit(RightPanel,bpy.types.Panel):
    bl_label='Edit';bl_order=4
    def draw(self,context):
        import menu_system
        if not section(self.layout,'Edit','OPENXSI_MT_edit_context',context):return
        enabled=context.mode=='OBJECT' and bool(context.active_object)
        row=self.layout.row(align=True);action(row,'Freeze','FREEZE',enabled)
        membership=row.row(align=True);membership.enabled=context.mode=='OBJECT' or __import__('edit_context_menu').component(context)
        membership.menu('OPENXSI_MT_edit_context',text=__import__('edit_context_menu').button_label(context))
        row=self.layout.row(align=True);action(row,'Freeze M','FREEZEM',enabled)
        pending=row.row();pending.enabled=False;pending.operator('openxsi.right_action',text='Immed').action='IMMED'


class OPENXSI_PT_right_tool_host(bpy.types.Panel):
    # The Properties Tool context draws Tool-category viewport panels and has
    # no built-in C breadcrumb. It retains native editable RNA widgets.
    bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='Tool'
    bl_label='OpenXSI Command Panel';bl_options={'HIDE_HEADER'}
    @classmethod
    def poll(cls,c):return is_right(c)
    def draw(self,c):OPENXSI_PT_right_select.draw(self,c)


CLASSES=[OPENXSI_OT_mcp_collapse,OPENXSI_OT_sample_filter,OPENXSI_PT_right_tool_host,OPENXSI_MT_sample,OPENXSI_OT_channel_lock,OPENXSI_OT_display,OPENXSI_MT_displays,OPENXSI_OT_right_action,OPENXSI_OT_open_explorer,
         OPENXSI_MT_snap_options,
         OPENXSI_OT_proportional_options,
         OPENXSI_OT_constraint,OPENXSI_MT_constraints,
         OPENXSI_OT_selection_set,OPENXSI_MT_selection,OPENXSI_MT_groups,OPENXSI_OT_cluster_select,OPENXSI_MT_clusters,
         OPENXSI_OT_explore_select,OPENXSI_OT_explore_category,OPENXSI_MT_explore_scene,OPENXSI_MT_explore,OPENXSI_PT_explore_popup,
         OPENXSI_PT_right_select,OPENXSI_PT_right_transform,OPENXSI_PT_right_snap,OPENXSI_PT_right_constrain,OPENXSI_PT_right_edit]

def subclasses(cls):
    for child in cls.__subclasses__():
        yield child
        yield from subclasses(child)

def register():
    global BUTTON_MENU_ORIGINAL,SELECT_ICON_HANDLE
    __import__('proportional_canvas').register()
    __import__('coordinates').register()
    __import__('transform_panel').register()
    __import__('scene_explorer').register()
    if not bpy.app.background:SELECT_ICON_HANDLE=bpy.types.SpaceProperties.draw_handler_add(draw_select_icon,(),'WINDOW','POST_PIXEL')
    BUTTON_MENU_ORIGINAL=bpy.types.UI_MT_button_context_menu.draw
    bpy.types.UI_MT_button_context_menu.draw=button_context_menu
    bpy.types.Scene.openxsi_component_position=bpy.props.FloatVectorProperty(
        name='Selection Position',description='Y-up Softimage local-space median of selected points, edges or polygons',
        subtype='TRANSLATION',size=3,get=component_position_get,set=component_position_set,options={'SKIP_SAVE'})
    bpy.types.Scene.openxsi_selection_intent=bpy.props.EnumProperty(name='Selection Mode',items=[('OBJECT','Object',''),('VERT','Point',''),('EDGE','Edge',''),('FACE','Polygon','')],default='OBJECT')
    bpy.types.Scene.openxsi_selection_pending=bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})
    bpy.types.Scene.openxsi_group_select=bpy.props.BoolProperty(default=False)
    bpy.types.Scene.openxsi_cns_comp=bpy.props.BoolProperty(name='Constraint Compensation',description='Maintain world-space offset when applying Softimage constraints',default=False)
    bpy.types.Scene.openxsi_active_filter=bpy.props.StringProperty(default='OBJECT')
    bpy.types.Scene.openxsi_selection_name_display=bpy.props.StringProperty(get=lambda sc:selection_display(bpy.context)[0])
    bpy.types.Scene.openxsi_subselection_display=bpy.props.StringProperty(get=lambda sc:selection_display(bpy.context)[1])
    bpy.types.Scene.openxsi_sample_label=bpy.props.StringProperty(default='Point')
    bpy.types.Scene.openxsi_sample_kind=bpy.props.StringProperty(default='POINT')
    bpy.types.Scene.openxsi_empty_selection_name=bpy.props.StringProperty(name='Selection',default='')
    bpy.types.Scene.openxsi_selection_count=bpy.props.IntProperty(name='Selected',get=lambda scene:len(selection_indices(bpy.context)) if current_selection_mode(bpy.context)!='OBJECT' else len(bpy.context.selected_objects))
    for prop,default in [('scale',(1,1,1)),('rotation_euler',(0,0,0)),('location',(0,0,0))]:
        setattr(bpy.types.Scene,'openxsi_idle_'+prop,bpy.props.FloatVectorProperty(size=3,default=default))
    for cls in CLASSES:bpy.utils.register_class(cls)
    from bl_ui import properties_scene
    stock=[cls for cls in properties_scene.classes if issubclass(cls,bpy.types.Panel) and getattr(cls,'is_registered',False)]
    for cls in reversed(stock):bpy.utils.unregister_class(cls)
    for cls in stock:
        previous=getattr(cls,'poll',None);own=cls.__dict__.get('poll')
        def make_poll(previous):
            def poll(c,context):
                if is_right(context) or (context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))) or (context.screen.get('openxsi_animation_editor') or context.screen.get('openxsi_proportional_window')) or context.screen.get('openxsi_camera_display_window') or context.screen.get('openxsi_camera_roto_window'):return False
                return previous(context) if previous else True
            return classmethod(poll)
        cls.poll=make_poll(previous);PANEL_POLLS.append((cls,own))
        bpy.utils.register_class(cls)
    for cls in list(subclasses(bpy.types.Panel)):
        if not (getattr(cls,'is_registered',False) and getattr(cls,'bl_space_type','')=='VIEW_3D' and getattr(cls,'bl_region_type','')=='UI' and getattr(cls,'bl_category','')=='Tool' and cls is not OPENXSI_PT_right_tool_host and cls.__name__ not in {'OPENXSI_PT_sphere_window','OPENXSI_PT_animation_toolbar'}):continue
        previous=getattr(cls,'poll',None);own=cls.__dict__.get('poll')
        def make_tool_poll(previous):
            def poll(c,context):
                if is_right(context) or (context.screen.get('openxsi_sphere_window') or context.screen.get('openxsi_primitive_window') or context.screen.get('openxsi_lattice_window') or context.screen.get('openxsi_material_window') or (context.screen.get('openxsi_userdata_window') or context.screen.get('openxsi_texture_window'))) or (context.screen.get('openxsi_animation_editor') or context.screen.get('openxsi_proportional_window')) or context.screen.get('openxsi_camera_display_window') or context.screen.get('openxsi_camera_roto_window'):return False
                return previous(context) if previous else True
            return classmethod(poll)
        TOOL_POLLS.append((cls,own));cls.poll=make_tool_poll(previous)
    # These stock panels originally have no C poll callback, so adding a
    # Python poll requires re-registering this small, complete parent group.
    names=['WORKSPACE_PT_main','WORKSPACE_PT_addons','WORKSPACE_PT_custom_props','VIEW3D_PT_tools_object_options','VIEW3D_PT_tools_object_options_transform','VIEW3D_PT_tools_posemode_options','VIEW3D_PT_tools_posemode_options_transform','VIEW3D_PT_tools_armatureedit_options']
    extra=[cls for cls,own in TOOL_POLLS if own is None and cls.__name__ not in names and cls.__name__.startswith('VIEW3D_PT_tools_')]
    targets=[getattr(bpy.types,n) for n in names if hasattr(bpy.types,n)]+extra
    targets.sort(key=lambda cls:bool(getattr(cls,'bl_parent_id','')))
    for cls in reversed(targets):bpy.utils.unregister_class(cls)
    for cls in targets:bpy.utils.register_class(cls)
    TOOL_REREGISTERED.extend(targets)
    for name in ['PROPERTIES_HT_header','OUTLINER_HT_header','NODE_HT_header','GRAPH_HT_header','DOPESHEET_HT_header','IMAGE_HT_header','SPREADSHEET_HT_header','INFO_HT_header','TEXT_HT_header','NLA_HT_header','SEQUENCER_HT_header','FILEBROWSER_HT_header']:
        cls=getattr(bpy.types,name,None)
        if not cls:continue
        original=cls.draw
        def make_draw(previous):
            def draw(self,context):
                if is_right(context):self.layout.label(text='OpenXSI');return
                if context.area.ui_type in {'FCURVES','DOPESHEET'} or (context.area.ui_type=='IMAGE_EDITOR' and context.screen and context.screen.get('openxsi_floating_anim_editor')):
                    import animation_viewport, workspace_switch
                    if workspace_switch.is_xsi(context):
                        animation_viewport.draw_header(self,context)
                        return
                if context.area.ui_type=='GeometryNodeTree':
                    import ice_tree
                    if ice_tree.active(context):
                        ice_tree.draw_header(self,context)
                        return
                if context.area.ui_type=='ShaderNodeTree':
                    import render_tree
                    if render_tree.in_render_tree(context):
                        render_tree.draw_header(self,context)
                        return
                if context.area.as_pointer() in DISPLAYS:
                    title = dict(DISPLAY_TYPES).get(context.area.ui_type, 'Display')
                    __import__('xsi_layout').viewport_selector(self.layout, title)
                    self.layout.separator_spacer()
                    self.layout.operator('screen.screen_full_area',text='',icon='FULLSCREEN_EXIT' if context.screen.show_fullscreen else 'FULLSCREEN_ENTER')
                    return
                previous(self,context)
            return draw
        draw=make_draw(original)
        ORIGINALS.append((cls,original));cls.draw=draw

def unregister():
    __import__('proportional_canvas').unregister()
    __import__('scene_explorer').unregister()
    __import__('transform_panel').unregister()
    __import__('coordinates').unregister()
    restore_sample_filter()
    GROUP_SIGNATURES.clear()
    for prop in ['openxsi_group_select','openxsi_cns_comp','openxsi_active_filter','openxsi_selection_name_display','openxsi_subselection_display']:delattr(bpy.types.Scene,prop)
    del bpy.types.Scene.openxsi_sample_label
    del bpy.types.Scene.openxsi_sample_kind
    global BUTTON_MENU_ORIGINAL,SELECT_ICON_HANDLE
    if SELECT_ICON_HANDLE is not None:bpy.types.SpaceProperties.draw_handler_remove(SELECT_ICON_HANDLE,'WINDOW');SELECT_ICON_HANDLE=None
    SELECT_ICON_ANCHORS.clear()
    if BUTTON_MENU_ORIGINAL:bpy.types.UI_MT_button_context_menu.draw=BUTTON_MENU_ORIGINAL;BUTTON_MENU_ORIGINAL=None
    del bpy.types.Scene.openxsi_component_position
    del bpy.types.Scene.openxsi_selection_intent
    del bpy.types.Scene.openxsi_selection_pending
    del bpy.types.Scene.openxsi_empty_selection_name
    del bpy.types.Scene.openxsi_selection_count
    for prop in ['scale','rotation_euler','location']:delattr(bpy.types.Scene,'openxsi_idle_'+prop)
    for cls,draw in ORIGINALS:cls.draw=draw
    ORIGINALS.clear()
    for cls,poll in reversed(PANEL_POLLS):bpy.utils.unregister_class(cls)
    for cls,poll in PANEL_POLLS:
        if poll is None:delattr(cls,'poll')
        else:cls.poll=poll
        bpy.utils.register_class(cls)
    for cls in reversed(TOOL_REREGISTERED):bpy.utils.unregister_class(cls)
    for cls,own in TOOL_POLLS:
        if own is None:
            if 'poll' in cls.__dict__:delattr(cls,'poll')
        else:cls.poll=own
    for cls in TOOL_REREGISTERED:bpy.utils.register_class(cls)
    TOOL_REREGISTERED.clear()
    TOOL_POLLS.clear()
    PANEL_POLLS.clear();AREAS.clear();DISPLAYS.clear()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)


def enforce_clean_host(window):
    if not window.screen.get('openxsi_right_panel',False):return
    for area in window.screen.areas:
        if area.type!='PROPERTIES':continue
        if not (area.as_pointer() in AREAS or (area.x==max(a.x for a in window.screen.areas) and area.height>window.height*.6)):continue
        space=area.spaces.active
        if space.context!='TOOL' or not space.show_properties_tool:
            space.show_properties_tool=True;space.show_properties_scene=False;space.context='TOOL'
            SELECT_ICON_ANCHORS.pop(area.as_pointer(),None);area.tag_redraw()
        if space.show_region_header:space.show_region_header=False
