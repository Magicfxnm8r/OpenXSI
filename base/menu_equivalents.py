"""Explicit, bounded Blender equivalents. See each recipe's comparison note."""
import json, math
from pathlib import Path
import bpy, bmesh
from mathutils import Vector
import layout_state

RECIPES = {r['path']: r for r in json.loads(Path(__file__).with_name('menu-equivalents.json').read_text())}

def menu_parent(path):
    # Slashes can be part of a native label (e.g. Ambient/Diffuse).
    import menu_system
    parent=path.rsplit('/',1)[0]
    while parent not in menu_system.CATALOG and '/' in parent:parent=parent.rsplit('/',1)[0]
    return parent

def checked(r,c):
    """State for menu checkmarks, separate from whether an action is available."""
    if r['kind']=='OVERLAY':return bool(getattr(c.space_data.overlay,r['prop']))
    if r['kind']=='SHADING':return bool(getattr(c.space_data.shading,r['prop']))
    if r['kind']=='OBJECT_BOOL':return bool(c.selected_objects) and all(getattr(x,r['prop']) for x in c.selected_objects)
    if r['kind']=='PROPORTIONAL':return c.scene.tool_settings.use_proportional_edit
    return False

def views(c):
    return list(layout_state.views(c.screen)) if c.screen else []

def editable(o):
    return bool(o and o.library is None and not o.is_library_indirect and (o.data is None or o.data.library is None))

def selected_vertices(c):
    o=c.object
    if c.mode=='EDIT_MESH':
        bm=bmesh.from_edit_mesh(o.data)
        return [v.index for v in bm.verts if v.select]
    return list(range(len(o.data.vertices)))

def group_candidates(c):
    return [g for g in bpy.data.collections if g.library is None and g.get('openxsi_group') and g in list(c.scene.collection.children_recursive)]

def available(r,c):
    k=r['kind'];o=c.object;obj=c.mode=='OBJECT'
    if k in {'OVERLAY','SHADING'}:return c.area is not None and c.area.type=='VIEW_3D'
    if k=='INSPECT':return bool(c.scene)
    if k=='UNGHOST':return bool(views(c))
    if k=='RESET_VIEWS':
        import navigation_widget as nav
        areas=views(c)
        return bool(areas) and all(a.spaces.active.as_pointer() in nav.HOMES for a in areas)
    if k in {'OBJECT_BOOL','HIDE_TOGGLE','GROUP_NEW','PARENT_NEW'}:return obj and bool(c.selected_objects) and all(editable(x) for x in c.selected_objects)
    if k in {'GROUP_ADD','GROUP_REMOVE','GROUP_DELETE'}:return obj and bool(c.selected_objects) and bool(group_candidates(c))
    if k=='PARENT_REMOVE':return obj and any(x.get('openxsi_transform_group') or (x.parent and x.parent.get('openxsi_transform_group')) for x in c.selected_objects)
    if k=='LOCAL':return obj and bool(c.selected_objects)
    if k in {'CURVE_NEW','CAMERA','LIGHT','ANNOTATION','PASS'}:return obj
    if k in {'PROPORTIONAL','VIEW_PROPORTIONAL'}:return c.mode in {'OBJECT','EDIT_MESH','EDIT_CURVE'} and c.area and c.area.type=='VIEW_3D'
    if k in {'CURVE_EXTRUDE','HANDLES','CURVE_CLEAN','CURVE_DEGREE','CURVE_STITCH','CURVE_SEPARATE'}:
        return bool(o and o.type=='CURVE' and editable(o) and c.mode=='EDIT_CURVE' and (k!='HANDLES' or any(s.type=='BEZIER' for s in o.data.splines)))
    if k in {'SHARP','CREASE','CURVE_EDGES'}:return bool(o and o.type=='MESH' and editable(o) and c.mode=='EDIT_MESH')
    if k=='MODIFIER':
        if not (obj and o and o.type=='MESH' and editable(o)):return False
        target={'CURVE':'CURVE','LATTICE':'LATTICE','SHRINKWRAP':'MESH'}.get(r['modifier'])
        return not target or any(x!=o and x.type==target for x in c.selected_objects)
    if k=='FREEZE':return bool(obj and o and o.type=='MESH' and editable(o))
    if k in {'CLUSTER_NEW','CLUSTER_ADD','CLUSTER_DELETE','CLUSTER_REMOVE'}:
        import selection_sets as sets
        return sets.Cluster.poll(c) and (c.mode=='EDIT_MESH' if k=='CLUSTER_NEW' else bool(sets.clusters(c.object)))
    if k in {'CLUSTER_NEW','CLUSTER_ADD','CLUSTER_DELETE','CLUSTER_REMOVE','WEIGHT_MAP','COLOR_ATTRIBUTE','NORMALS'}:
        return bool(o and o.type=='MESH' and editable(o) and c.mode in {'OBJECT','EDIT_MESH'} and (k not in {'CLUSTER_ADD','CLUSTER_DELETE','CLUSTER_REMOVE'} or o.vertex_groups.active is not None))
    return False

def create_curve(c,shape):
    data=bpy.data.curves.new('Open XSI '+shape,'CURVE');data.dimensions='3D'
    coords=[(-1,0,0),(0,1,0),(1,0,0),(2,1,0)]
    if shape=='ARC':coords=[(math.cos(i*math.pi/8),math.sin(i*math.pi/8),0) for i in range(9)]
    if shape=='SPIRAL':coords=[((1+i/32)*math.cos(i*math.pi/8),(1+i/32)*math.sin(i*math.pi/8),i/32) for i in range(33)]
    if shape=='SQUARE':coords=[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)]
    spline=data.splines.new('BEZIER' if shape=='BEZIER' else 'POLY' if shape in {'LINE','SQUARE','SPIRAL'} else 'NURBS')
    points=spline.bezier_points if spline.type=='BEZIER' else spline.points;points.add(len(coords)-1)
    for p,co in zip(points,coords):
        p.co=co if spline.type=='BEZIER' else (*co,1)
        if spline.type=='BEZIER':p.handle_left_type=p.handle_right_type='AUTO'
    if spline.type=='NURBS':spline.order_u=min(4,len(points));spline.use_endpoint_u=True
    spline.use_cyclic_u=shape=='SQUARE'
    o=bpy.data.objects.new('Open XSI '+shape,data);c.collection.objects.link(o)
    for x in c.selected_objects:x.select_set(False)
    o.select_set(True);c.view_layer.objects.active=o
    return o

def apply(r,c,value=1.0,name='XSI Group',vector=(0,0,1),group=''):
    """Return FINISHED only after applying the requested bounded operation."""
    if not available(r,c):return {'CANCELLED'}
    k=r['kind'];o=c.object
    if k in {'OVERLAY','SHADING'}:
        owner=c.space_data.overlay if k=='OVERLAY' else c.space_data.shading
        setattr(owner,r['prop'],not getattr(owner,r['prop']))
    elif k=='OBJECT_BOOL':
        state=not all(getattr(x,r['prop']) for x in c.selected_objects)
        for x in c.selected_objects:setattr(x,r['prop'],state)
    elif k=='UNGHOST':
        for x in c.scene.objects:
            if editable(x):x.show_in_front=False
    elif k=='HIDE_TOGGLE':
        return bpy.ops.openxsi.toggle_visibility()
    elif k.startswith('GROUP_'):
        if k=='GROUP_NEW':
            g=bpy.data.collections.new(name);g['openxsi_group']=True;c.scene.collection.children.link(g)
        else:
            candidates=group_candidates(c);g=next((x for x in candidates if x.name==group),None)
            if g is None:return {'CANCELLED'}
        for x in list(c.selected_objects):
            if k in {'GROUP_NEW','GROUP_ADD'} and x.name not in g.objects:g.objects.link(x)
            if k=='GROUP_REMOVE' and x.name in g.objects:
                if len(x.users_collection)==1:c.scene.collection.objects.link(x)
                g.objects.unlink(x)
        if k=='GROUP_DELETE':
            for x in list(g.objects):
                if len(x.users_collection)==1:c.scene.collection.objects.link(x)
            for child in list(g.children):
                if child.name not in c.scene.collection.children:c.scene.collection.children.link(child)
            bpy.data.collections.remove(g)
    elif k=='PARENT_NEW':
        selected=list(c.selected_objects);p=bpy.data.objects.new(name,None);p['openxsi_transform_group']=True;c.collection.objects.link(p)
        bounds=[x.matrix_world @ Vector(corner) for x in selected for corner in x.bound_box]
        if bounds:p.location=Vector([(min(v[i] for v in bounds)+max(v[i] for v in bounds))/2 for i in range(3)])
        c.view_layer.update()
        for x in selected:
            matrix=x.matrix_world.copy();x.parent=p;x.matrix_world=matrix
    elif k=='PARENT_REMOVE':
        parents={x for x in c.selected_objects if x.get('openxsi_transform_group')}
        parents.update(x.parent for x in c.selected_objects if x.parent and x.parent.get('openxsi_transform_group'))
        for p in parents:
            for x in list(p.children):
                matrix=x.matrix_world.copy();x.parent=p.parent;x.matrix_world=matrix
        for p in parents:
            if not p.children:bpy.data.objects.remove(p,do_unlink=True)
    elif k in {'CLUSTER_NEW','CLUSTER_ADD','CLUSTER_DELETE','CLUSTER_REMOVE'}:
        import selection_sets as sets
        if k=='CLUSTER_NEW':return bpy.ops.openxsi.component_cluster(action='CREATE',name=name)
        entry=sets.active_cluster(o)
        if not entry:raise ValueError('Choose a component cluster first')
        return bpy.ops.openxsi.component_cluster(action={'CLUSTER_ADD':'ADD','CLUSTER_REMOVE':'REMOVE','CLUSTER_DELETE':'DELETE'}[k],cluster=entry['attribute'])
    elif k=='WEIGHT_MAP':
        ids=selected_vertices(c);editing=c.mode=='EDIT_MESH'
        if editing:bpy.ops.object.mode_set(mode='OBJECT')
        try:
            g=o.vertex_groups.new(name=name) if k in {'CLUSTER_NEW','WEIGHT_MAP'} else o.vertex_groups.active
            if k=='CLUSTER_DELETE':o.vertex_groups.remove(g)
            elif k=='CLUSTER_REMOVE':g.remove(ids)
            elif ids:g.add(ids,max(0,min(1,value)),'REPLACE')
        finally:
            if editing:bpy.ops.object.mode_set(mode='EDIT')
    elif k=='LOCAL':
        return bpy.ops.object.make_local(type='SELECT_OBDATA_MATERIAL')
    elif k=='FREEZE':return bpy.ops.object.convert(target='MESH',keep_original=False)
    elif k=='CURVE_NEW':create_curve(c,r['shape'])
    elif k=='CURVE_EXTRUDE':return bpy.ops.curve.extrude()
    elif k=='CURVE_STITCH':return bpy.ops.curve.make_segment()
    elif k=='CURVE_SEPARATE':return bpy.ops.curve.separate()
    elif k=='CURVE_CLEAN':return bpy.ops.curve.decimate(ratio=.5)
    elif k=='CURVE_DEGREE':
        splines=[s for s in o.data.splines if s.type=='NURBS' and s.order_u<min(6,len(s.points)) and any(p.select for p in s.points)]
        if not splines:return {'CANCELLED'}
        for s in splines:s.order_u+=1
    elif k=='HANDLES':
        changed=False
        for s in o.data.splines:
            for p in s.bezier_points:
                if not p.select_control_point:continue
                if r['direction']=='BACK_TO_FORWARD':
                    direction=p.co-p.handle_left;length=(p.handle_right-p.co).length;p.handle_right_type='FREE';p.handle_right=p.co+direction.normalized()*length
                else:
                    direction=p.co-p.handle_right;length=(p.handle_left-p.co).length;p.handle_left_type='FREE';p.handle_left=p.co+direction.normalized()*length
                changed=True
        if not changed:return {'CANCELLED'}
    elif k=='CURVE_EDGES':
        bm=bmesh.from_edit_mesh(o.data);edges=[e for e in bm.edges if e.select]
        if not edges:return {'CANCELLED'}
        data=bpy.data.curves.new('Extracted Edges','CURVE');data.dimensions='3D'
        for e in edges:
            s=data.splines.new('POLY');s.points.add(1)
            for p,v in zip(s.points,e.verts):p.co=(*v.co,1)
        new=bpy.data.objects.new('Extracted Edges',data);c.collection.objects.link(new);new.matrix_world=o.matrix_world.copy()
    elif k=='MODIFIER':
        m=o.modifiers.new('Open XSI '+r['path'].split('/')[-1],r['modifier'])
        if m.type=='SIMPLE_DEFORM':m.deform_method='STRETCH';m.factor=.5
        if m.type in {'CURVE','LATTICE','SHRINKWRAP'}:
            typ={'CURVE':'CURVE','LATTICE':'LATTICE','SHRINKWRAP':'MESH'}[m.type]
            target=next(x for x in c.selected_objects if x!=o and x.type==typ)
            setattr(m,'target' if m.type=='SHRINKWRAP' else 'object',target)
    elif k=='CAMERA':
        data=bpy.data.cameras.new('Open XSI Camera');data.type=r['projection'];data.lens=r['lens']
        new=bpy.data.objects.new('Open XSI Camera',data);c.collection.objects.link(new);new.location=c.scene.cursor.location
        for x in c.selected_objects:x.select_set(False)
        new.select_set(True);c.view_layer.objects.active=new
    elif k=='LIGHT':
        data=bpy.data.lights.new('Open XSI Neon Equivalent','AREA');data.shape='RECTANGLE';data.size=4;data.size_y=.25;data.energy=100
        new=bpy.data.objects.new(data.name,data);c.collection.objects.link(new);new.location=c.scene.cursor.location
        for x in c.selected_objects:x.select_set(False)
        new.select_set(True);c.view_layer.objects.active=new
    elif k=='COLOR_ATTRIBUTE':
        editing=c.mode=='EDIT_MESH'
        if editing:bpy.ops.object.mode_set(mode='OBJECT')
        try:
            a=o.data.color_attributes.new(name=name,type='FLOAT_COLOR',domain='CORNER')
            for d in a.data:d.color=(1,1,1,1)
        finally:
            if editing:bpy.ops.object.mode_set(mode='EDIT')
    elif k=='ANNOTATION':
        data=bpy.data.curves.new('Scene Label','FONT');data.body=name
        new=bpy.data.objects.new('Scene Label',data);c.collection.objects.link(new);new.location=c.scene.cursor.location
    elif k=='NORMALS':
        ids=set(selected_vertices(c));editing=c.mode=='EDIT_MESH'
        if not ids:return {'CANCELLED'}
        if r['action']=='SET' and Vector(vector).length<1e-8:return {'CANCELLED'}
        if editing:bpy.ops.object.mode_set(mode='OBJECT')
        try:
            mesh=o.data;normals=[n.vector.copy() for n in mesh.corner_normals]
            face_by_loop={i:p.normal.copy() for p in mesh.polygons for i in p.loop_indices}
            averages={i:Vector() for i in ids}
            for loop,normal in zip(mesh.loops,normals):
                if loop.vertex_index in averages:averages[loop.vertex_index]+=normal
            for i,loop in enumerate(mesh.loops):
                if loop.vertex_index not in ids:continue
                action=r['action']
                if action=='RESET':normals[i]=Vector()
                elif action=='VERTEX':normals[i]=mesh.vertices[loop.vertex_index].normal
                elif action=='POLYGON':normals[i]=face_by_loop[i]
                elif action=='AVERAGE':normals[i]=averages[loop.vertex_index].normalized()
                elif action=='INVERT':normals[i]=-normals[i]
                elif action=='NORMALIZE':normals[i]=normals[i].normalized()
                else:normals[i]=Vector(vector).normalized()
            mesh.normals_split_custom_set(normals);mesh.update()
        finally:
            if editing:bpy.ops.object.mode_set(mode='EDIT')
    elif k in {'SHARP','CREASE'}:
        bm=bmesh.from_edit_mesh(o.data)
        if k=='SHARP':
            for e in bm.edges:
                if e.select:e.smooth=False
        else:
            for domain,attr in [(bm.edges,'crease_edge'),(bm.verts,'crease_vert')]:
                layer=domain.layers.float.get(attr) or domain.layers.float.new(attr)
                for element in domain:
                    if element.select:element[layer]=max(0,min(1,value))
        bmesh.update_edit_mesh(o.data)
    elif k in {'PROPORTIONAL','VIEW_PROPORTIONAL'}:
        ts=c.scene.tool_settings
        if k=='PROPORTIONAL':ts.use_proportional_edit=not ts.use_proportional_edit
        else:
            ts.use_proportional_edit=True;c.scene.transform_orientation_slots[0].type='VIEW'
            return bpy.ops.wm.tool_set_by_id(name='builtin.move')
    elif k=='PASS':
        layer=c.scene.view_layers[__import__('pass_manager').duplicate(c,'XSI '+r['path'].split('/')[-1]).name]
        for prop in r['properties']:setattr(layer,prop,True)
        c.window.view_layer=layer
    elif k=='RESET_VIEWS':
        for area in views(c):
            region=next(x for x in area.regions if x.type=='WINDOW')
            with c.temp_override(area=area,region=region):bpy.ops.openxsi.camera_menu_action(action='RESET')
    elif k=='INSPECT':return {'CANCELLED'} # Must be invoked as a dialog, never pretend an execute opened one.
    return {'FINISHED'}

class OPENXSI_OT_menu_equivalent(bpy.types.Operator):
    bl_idname='openxsi.menu_equivalent'
    bl_label='Open XSI Blender Equivalent'
    bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    name:bpy.props.StringProperty(name='Name',default='XSI Group')
    group:bpy.props.StringProperty(name='Group')
    value:bpy.props.FloatProperty(name='Value',default=1,min=0,max=1)
    vector:bpy.props.FloatVectorProperty(name='Normal',default=(0,0,1))
    @classmethod
    def description(cls,context,properties):
        r=RECIPES.get(properties.command)
        return r['note'] if r else 'Run a bounded Blender equivalent'
    def invoke(self,c,event):
        r=RECIPES.get(self.command)
        if r is None or not available(r,c):return {'CANCELLED'}
        if r['kind']=='CLUSTER_NEW':return bpy.ops.openxsi.component_cluster('INVOKE_DEFAULT',action='CREATE')
        if r['kind'] in {'CLUSTER_ADD','CLUSTER_REMOVE','CLUSTER_DELETE'}:return bpy.ops.openxsi.cluster_edit('INVOKE_DEFAULT',action={'CLUSTER_ADD':'ADD','CLUSTER_REMOVE':'REMOVE','CLUSTER_DELETE':'DELETE'}[r['kind']])
        candidates=group_candidates(c)
        if candidates and not self.group:self.group=candidates[0].name
        if r['kind'] in {'INSPECT','GROUP_NEW','GROUP_ADD','GROUP_DELETE','GROUP_REMOVE','PARENT_NEW','CLUSTER_NEW','WEIGHT_MAP','COLOR_ATTRIBUTE','ANNOTATION','CREASE'} or (r['kind']=='NORMALS' and r['action']=='SET'):
            title=r['path'][len(menu_parent(r['path']))+1:]
            return c.window_manager.invoke_props_dialog(self,width=420,title=title,confirm_text='Close' if r['kind']=='INSPECT' else 'Apply')
        return self.execute(c)
    def draw(self,c):
        r=RECIPES[self.command];lay=self.layout
        # The distinction belongs in the command's dialog as well as its tooltip.
        for line in __import__('textwrap').wrap(r['note'],65):lay.label(text=line)
        k=r['kind']
        if k=='INSPECT':draw_inspector(lay,c,r['section']);return
        if k in {'GROUP_NEW','PARENT_NEW','CLUSTER_NEW','WEIGHT_MAP','COLOR_ATTRIBUTE','ANNOTATION'}:lay.prop(self,'name')
        if k in {'GROUP_ADD','GROUP_REMOVE','GROUP_DELETE'}:lay.prop_search(self,'group',bpy.data,'collections')
        if k in {'CREASE','WEIGHT_MAP'}:lay.prop(self,'value')
        if k=='NORMALS':lay.prop(self,'vector')
    def execute(self,c):
        r=RECIPES.get(self.command)
        if not r:return {'CANCELLED'}
        if r['kind']=='INSPECT':return {'FINISHED'}
        try:return apply(r,c,self.value,self.name,self.vector,self.group)
        except (RuntimeError,ValueError,TypeError) as error:
            self.report({'WARNING'},str(error));return {'CANCELLED'}

def draw_inspector(lay,c,section):
    """Native Blender property controls, grouped by the bounded inspection purpose."""
    o=c.object;scene=c.scene;space=c.space_data if c.area and c.area.type=='VIEW_3D' else None
    def props(owner,names):
        if owner:
            for prop in names:
                if hasattr(owner,prop):lay.prop(owner,prop)
    if section in {'DISPLAY','VISIBILITY','PERFORMANCE'}:
        lay.label(text='Controls apply to the current viewport')
        if space:
            if section=='DISPLAY':props(space.overlay,['show_floor','show_axis_x','show_axis_y','show_wireframes','show_extras'])
            elif section=='VISIBILITY':props(space,['show_object_viewport_mesh','show_object_viewport_curve','show_object_viewport_camera','show_object_viewport_light'])
            else:props(space.overlay,['show_stats','show_text','show_frames'])
        return
    if section.startswith('INFO_'):
        lay.label(text=f'Scene: {scene.name} | Objects: {len(scene.objects)}')
        lay.label(text=f'Selected objects: {len(c.selected_objects)}')
        if o:
            lay.label(text=f'Active: {o.name} ({o.type})')
            if o.type=='MESH':lay.label(text=f'Vertices {len(o.data.vertices)} | Edges {len(o.data.edges)} | Faces {len(o.data.polygons)}')
        return
    if section=='TRANSFORM':props(o,['location','rotation_euler','scale','lock_location','lock_rotation','lock_scale'])
    elif section in {'OBJECT_DISPLAY','COLOR'}:props(o,['color','display_type','show_name','show_in_front','hide_render'])
    elif section in {'CAMERA','LIGHT'}:
        if o and o.type==section:props(o.data,['type','lens','ortho_scale','clip_start','clip_end'] if section=='CAMERA' else ['type','color','energy','use_shadow'])
        else:lay.label(text='Select a '+section.lower()+' to edit its settings')
    elif section=='PROPORTIONAL':props(scene.tool_settings,['use_proportional_edit','proportional_edit_falloff','proportional_size','use_proportional_connected'])
    elif section=='WEIGHTS':
        if o and o.type=='MESH':
            lay.template_list('UI_UL_list','openxsi_weights',o,'vertex_groups',o.vertex_groups,'active_index')
        else:lay.label(text='Select a mesh to inspect vertex groups')
    elif section=='SHAPES':
        if o and o.type=='MESH' and o.data.shape_keys:
            for key in o.data.shape_keys.key_blocks:props(key,['value','mute'])
        else:lay.label(text='No shape keys on the active object')
    elif section in {'KEYING','KEYABLE'}:
        props(scene,['frame_current','frame_start','frame_end']);props(scene.tool_settings,['use_keyframe_insert_auto'])
        if o:props(o,['location','rotation_euler','scale'])
    elif section in {'SEARCH','COLLECTIONS'}:
        lay.prop_search(c.view_layer.objects,'active',scene,'objects',text='Active object')
        for collection in list(scene.collection.children)[:20]:props(collection,['hide_viewport','hide_render'])
    elif section=='FILES':
        for image in list(bpy.data.images)[:20]:
            if image.source=='FILE':props(image,['filepath'])
        for library in list(bpy.data.libraries)[:20]:props(library,['filepath'])
        lay.label(text='Paths only; reload and dependency remapping remain in Blender')
    elif section in {'MATERIALS','MATERIAL'}:
        if o:
            lay.prop_search(o,'active_material',bpy.data,'materials')
            if o.active_material:props(o.active_material,['diffuse_color','metallic','roughness'])
        else:lay.label(text='Select an object to inspect material assignment')
    elif section=='RENDER':props(scene.render,['engine','resolution_x','resolution_y','resolution_percentage','filepath'])
    elif section=='CACHE':
        if o:
            caches=[getattr(m,'point_cache',None) for m in o.modifiers]
            if o.rigid_body:caches.append(scene.rigidbody_world.point_cache if scene.rigidbody_world else None)
            for cache in caches:
                props(cache,['frame_start','frame_end','use_disk_cache'])
                if cache:lay.label(text='Baked' if cache.is_baked else 'Not baked')
            if not any(caches):lay.label(text='No supported point caches on active object')
        else:lay.label(text='Select an object to inspect caches')

def register():
    bpy.utils.register_class(OPENXSI_OT_menu_equivalent)
    __import__('interface_batch30').register()
    __import__('modeling_completion').register()
    __import__('model_reference').register()
    __import__('modeling_workbench').register()
    __import__('construction_refine').register()
    __import__('animate_expansion').register()
def unregister():
    __import__('animate_expansion').unregister()
    __import__('construction_refine').unregister()
    __import__('modeling_workbench').unregister()
    __import__('model_reference').unregister()
    __import__('modeling_completion').unregister()
    __import__('interface_batch30').unregister()
    bpy.utils.unregister_class(OPENXSI_OT_menu_equivalent)

