"""Editable parametric polygon spheres with Softimage-style creation defaults."""
import bpy,math,hashlib,json
from bpy.app.handlers import persistent
ACTIVE_DIALOG=None
PREVIEWS=None
DIALOG_THEME={}
ANIMATABLE=('radius','u','v','start_u','end_u','start_v','end_v')
PARAMETERS=('radius','u','v','start_u','end_u','start_v','end_v','smooth')

def geometry(radius,u,v,start_u=0,end_u=360,start_v=0,end_v=180,native_orientation=True,native_indexing=False):
    if native_indexing:return __import__('sphere_native').geometry(radius,u,v,start_u,end_u,start_v,end_v)
    if end_u<=start_u or end_v<=start_v:raise ValueError('End angles must be greater than start angles')
    u=max(3,int(u));v=max(2,int(v))
    if u*v>262144:raise ValueError('This build supports at most 262,144 sphere cells')
    direction=-1 if native_orientation else 1
    full=abs(end_u-start_u-360)<1e-6;count=u if full else u+1
    vertices=[];rings=[];faces=[]
    for j in range(v+1):
        latitude=math.radians(start_v+(end_v-start_v)*j/v)
        if abs(math.sin(latitude))<1e-8:
            rings.append([len(vertices)]);vertices.append((0,0,direction*radius*math.cos(latitude)))
        else:
            ring=[]
            for i in range(count):
                longitude=math.radians(start_u+(end_u-start_u)*i/u)
                ring.append(len(vertices));vertices.append((direction*radius*math.sin(latitude)*math.cos(longitude),direction*radius*math.sin(latitude)*math.sin(longitude),direction*radius*math.cos(latitude)))
            rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for i in range(u):
            nxt=(i+1)%count
            if len(a)==1:face=(a[0],b[i],b[nxt])
            elif len(b)==1:face=(a[i],b[0],a[nxt])
            else:face=(a[i],b[i],b[nxt],a[nxt])
            faces.append(tuple(reversed(face)) if native_orientation else face)
    return vertices,faces

def fingerprint(mesh):
    digest=hashlib.sha256()
    for vertex in mesh.vertices:digest.update((','.join(f'{value:.6f}' for value in vertex.co)+';').encode())
    for face in mesh.polygons:digest.update((',' .join(str(index) for index in face.vertices)+';').encode())
    return digest.hexdigest()

def can_edit(obj):return bool(obj and obj.type=='MESH' and obj.get('openxsi_sphere') and not obj.data.shape_keys and not obj.vertex_groups and obj.get('openxsi_sphere_signature')==fingerprint(obj.data) and not __import__('texture_projection').has_projection(obj) and not (obj.get('openxsi_sphere_schema',1)>=3 and obj.data.uv_layers))

def build_mesh(name,params,native_orientation=True,native_indexing=False):
    vertices,faces=geometry(*(params[key] for key in PARAMETERS[:-1]),native_orientation=native_orientation,native_indexing=native_indexing)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,__import__('sphere_native').edges(faces) if native_indexing else [],faces);mesh.update()
    for face in mesh.polygons:face.use_smooth=params['smooth']
    if native_indexing:return mesh
    uv=mesh.uv_layers.new(name='UVMap')
    # Store a usable spherical UV map, correcting faces that straddle the seam.
    for face in mesh.polygons:
        coords=[]
        for index in face.vertices:
            x,y,z=mesh.vertices[index].co
            coords.append(((math.atan2(y,x)/(2*math.pi))%1,math.acos(max(-1,min(1,z/params['radius'])))/math.pi))
        us=[co[0] for co in coords]
        for loop,co in zip(face.loop_indices,coords):
            uu,vv=co
            if max(us)-min(us)>.5 and uu<.5:uu+=1
            uv.data[loop].uv=(uu,1-vv)
    return mesh

def parameter_signature(params):return json.dumps(params,sort_keys=True)

def replace_geometry(obj,params):
    # Fresh independent native cases retain the entire last successful mesh.
    radius=float(params['radius'])
    if not math.isfinite(radius):raise ValueError('Radius must be finite')
    if radius>__import__('sphere_radius_limits').FLOAT_MAX:
        obj['openxsi_sphere_applied']=parameter_signature(params)
        return
    mesh=build_mesh(obj.data.name,params,native_orientation=obj.get('openxsi_sphere_schema',1)>=2,native_indexing=obj.get('openxsi_sphere_schema',1)>=3);old=obj.data
    __import__('selection_sets').transfer(old,mesh)
    for material in old.materials:mesh.materials.append(material)
    obj.data=mesh
    if old.users==0:bpy.data.meshes.remove(old)
    obj['openxsi_sphere_signature']=fingerprint(mesh)
    obj['openxsi_sphere_applied']=parameter_signature(params)

@persistent
def animate_spheres(scene,depsgraph=None):
    for obj in scene.objects:
        if not obj.get('openxsi_sphere') or not obj.animation_data:continue
        source=obj.evaluated_get(depsgraph) if depsgraph else obj
        params=dict(source.get('openxsi_sphere',{}))
        if not all(key in params for key in PARAMETERS):continue
        params['u']=max(1,min(16384,round(params['u'])))
        params['v']=max(1,min(16384,round(params['v'])))
        params['radius']=max(.01 if obj.get('openxsi_sphere_schema',1)>=2 else .0001,params['radius'])
        if obj.get('openxsi_sphere_applied')==parameter_signature(params):continue
        if not can_edit(obj):continue
        try:replace_geometry(obj,params)
        except ValueError:continue
    __import__('sphere_window').sync_editors(scene)

def key_icon(state='available'):
    global PREVIEWS
    if PREVIEWS is None:
        import bpy.utils.previews
        PREVIEWS=bpy.utils.previews.new()
        colors={'available':(.59,.73,.53,1),'keyed':(.76,.52,.48,1),'dirty':(.95,.76,.2,1),'animated':(.59,.73,.53,1)}
        for name,color in colors.items():
            icon=PREVIEWS.new(name);icon.image_size=(16,16);pixels=[]
            low,high=(1,14) if name in {'animated','keyed'} else (4,11)
            for y in range(16):
                for x in range(16):
                    inside=low<=x<=high and low<=y<=high
                    border=inside and (x in {low,high} or y in {low,high})
                    curve=name in {'animated','keyed'} and 3<=x<=12 and abs(y-(4+7*math.sin((x-3)/9*math.pi)))<1
                    pixel=(.15,.21,.14,1) if border or curve else (color if inside else (0,0,0,0))
                    pixels.extend(pixel)
            icon.image_pixels_float=pixels
    return PREVIEWS[state].icon_id

def toolbar_key_icon(state='available'):
    key_icon(state)
    name='toolbar_'+state
    if name not in PREVIEWS:
        color={'available':(.66,.66,.66,1),'keyed':(.76,.52,.48,1),'dirty':(.95,.76,.2,1),'animated':(.59,.73,.53,1)}[state]
        icon=PREVIEWS.new(name);icon.image_size=(16,16);pixels=[]
        for y in range(16):
            for x in range(16):
                border=x in {0,15} or y in {0,15}
                ring=2.2<=math.hypot(x-5,y-10)<=3.5
                shaft=7<=x<=12 and abs(y-(15-x))<1.1
                tooth=(x in {10,11} and y in {2,3}) or (x in {12,13} and y in {3,4})
                pixels.extend((.13,.13,.13,1) if border or ring or shaft or tooth else color)
        icon.image_pixels_float=pixels
    return PREVIEWS[name].icon_id


def dialog_theme(c,restore=False):
    interface=c.preferences.themes[0].user_interface
    if restore:
        for (name,prop),value in DIALOG_THEME.items():setattr(getattr(interface,name),prop,value)
        DIALOG_THEME.clear();return
    for name in ['wcol_num','wcol_numslider','wcol_box']:
        widget=getattr(interface,name)
        if name=='wcol_box':
            for prop,value in {'inner':(.663,.659,.655,1),'show_shaded':False}.items():
                old=getattr(widget,prop);DIALOG_THEME.setdefault((name,prop),tuple(old) if hasattr(old,'__len__') else old);setattr(widget,prop,value)
            continue
        for prop,value in {'inner':(.64,.64,.64,1),'inner_sel':(.78,.78,.78,1),'text':(0,0,0),'text_sel':(0,0,0),'show_shaded':False}.items():
            old=getattr(widget,prop);DIALOG_THEME.setdefault((name,prop),tuple(old) if hasattr(old,'__len__') else old)
            setattr(widget,prop,value[:len(old)] if hasattr(old,'__len__') else value)

class OPENXSI_OT_sphere_key(bpy.types.Operator):
    bl_idname='openxsi.sphere_key';bl_label='Key Sphere Parameter'
    bl_options={'REGISTER','UNDO'}
    bl_description='Set a keyframe for this parameter now at the current frame; red marks a key here; green with a curve marks animation between keys; yellow marks an unkeyed edit'
    index:bpy.props.IntProperty()
    def execute(self,c):
        editor=c.screen.openxsi_sphere_editor if c.screen.get('openxsi_sphere_window') else ACTIVE_DIALOG
        if editor is None:return {'CANCELLED'}
        if c.screen.get('openxsi_sphere_window'):
            if not __import__('sphere_window').key_parameter(c,editor,ANIMATABLE[self.index]):return {'CANCELLED'}
        else:return {'CANCELLED'}
        for area in c.screen.areas:area.tag_redraw()
        return {'FINISHED'}

def focus_section(self,c):
    setattr(self,{'SPHERE':'sphere_open','MESH':'mesh_open','GEOMETRY':'geometry_open'}[self.tab],True)

class OPENXSI_OT_sphere_parameters(bpy.types.Operator):
    bl_idname='openxsi.sphere_parameters';bl_label='Sphere — Polygon Mesh Geometry'
    bl_description='Create a default sphere immediately and edit its geometry live in a floating window'
    bl_options={'REGISTER','UNDO'}
    object_name:bpy.props.StringProperty(options={'SKIP_SAVE'})
    sphere_name:bpy.props.StringProperty(name='Name',default='sphere')
    radius:bpy.props.FloatProperty(name='Radius',default=4,min=.01,soft_max=50)
    u:bpy.props.IntProperty(name='U',default=8,min=1,max=16384,soft_min=1,soft_max=24)
    v:bpy.props.IntProperty(name='V',default=8,min=1,max=16384,soft_min=1,soft_max=24)
    start_u:bpy.props.FloatProperty(name='Start U',default=0,min=0,max=360)
    end_u:bpy.props.FloatProperty(name='End U',default=360,min=0,max=360)
    start_v:bpy.props.FloatProperty(name='Start V',default=0,min=0,max=180)
    end_v:bpy.props.FloatProperty(name='End V',default=180,min=0,max=180)
    use_loop_triangles:bpy.props.BoolProperty(name='Use Loop for Triangles',description='Softimage triangle subdivision is not available in Blender subdivision modifiers',default=False)
    smooth:bpy.props.BoolProperty(name='Smooth Shading',default=False)
    tab:bpy.props.EnumProperty(items=[('SPHERE','Sphere','Sphere parameters'),('MESH','Polygon Mesh','Polygon mesh options'),('GEOMETRY','Geometry','Geometry parameters')],default='SPHERE',update=focus_section,options={'SKIP_SAVE'})
    sphere_open:bpy.props.BoolProperty(default=True,options={'SKIP_SAVE'})
    mesh_open:bpy.props.BoolProperty(default=True,options={'SKIP_SAVE'})
    geometry_open:bpy.props.BoolProperty(default=True,options={'SKIP_SAVE'})
    key_flags:bpy.props.BoolVectorProperty(size=7,default=(False,)*7,options={'SKIP_SAVE'})
    subdivision_rule:bpy.props.EnumProperty(name='Subdivision Rule',items=[('CATMULL_CLARK','Catmull-Clark','Rule for existing Subdivision Surface modifiers'),('SIMPLE','Linear','Simple rule for existing Subdivision Surface modifiers')],default='CATMULL_CLARK')
    def invoke(self,c,event):
        global ACTIVE_DIALOG
        self.key_flags=(False,)*7
        if self.object_name:
            obj=c.scene.objects.get(self.object_name)
            if not can_edit(obj):
                self.report({'WARNING'},'This mesh has been edited outside its sphere parameters; its geometry is preserved')
                return {'CANCELLED'}
            self.sphere_name=obj.name
            for key in PARAMETERS:setattr(self,key,obj['openxsi_sphere'][key])
            self.subdivision_rule=obj.get('openxsi_subdivision_rule','CATMULL_CLARK')
        else:
            for key,value in dict(radius=4,u=8,v=8,start_u=0,end_u=360,start_v=0,end_v=180,smooth=False).items():setattr(self,key,value)
            self.sphere_name='sphere'
            if self.execute(c)!={'FINISHED'}:return {'CANCELLED'}
            self.object_name=c.active_object.name;self.sphere_name=c.active_object.name
        ACTIVE_DIALOG=self
        # The compact canvas owns its colors; opening it must not retheme other editors.
        try:__import__('sphere_window').open_editor(c,self)
        except RuntimeError as error:
            dialog_theme(c,restore=True);ACTIVE_DIALOG=None
            self.report({'ERROR'},str(error));return {'CANCELLED'}
        return {'FINISHED'}
    def draw(self,c):draw_controls(self.layout,self,c)
    def cancel(self,c):
        global ACTIVE_DIALOG
        ACTIVE_DIALOG=None
        dialog_theme(c,restore=True)
    def execute(self,c):
        global ACTIVE_DIALOG
        ACTIVE_DIALOG=None
        dialog_theme(c,restore=True)
        obj=c.scene.objects.get(self.object_name) if self.object_name else None
        if self.object_name and not can_edit(obj):
            self.report({'WARNING'},'Sphere geometry was changed or removed; existing geometry is preserved');return {'CANCELLED'}
        if c.mode!='OBJECT':
            self.report({'WARNING'},'Switch to Object selection to create or rebuild a sphere');return {'CANCELLED'}
        params={key:getattr(self,key) for key in PARAMETERS}
        orientation_schema=obj.get('openxsi_sphere_schema',1) if obj else 3
        try:mesh=build_mesh(self.sphere_name,params,native_orientation=orientation_schema>=2,native_indexing=orientation_schema>=3)
        except ValueError as error:self.report({'ERROR'},str(error));return {'CANCELLED'}
        if obj:
            old=obj.data
            for material in old.materials:mesh.materials.append(material)
            obj.data=mesh;obj.name=self.sphere_name
            if old.users==0:bpy.data.meshes.remove(old)
        else:
            obj=bpy.data.objects.new(self.sphere_name,mesh);c.collection.objects.link(obj)
            obj.location=c.scene.cursor.location
            for other in c.selected_objects:other.select_set(False)
            obj.select_set(True);c.view_layer.objects.active=obj
        obj['openxsi_sphere_schema']=orientation_schema
        obj['openxsi_sphere']=params;obj['openxsi_sphere_signature']=fingerprint(mesh)
        obj['openxsi_sphere_applied']=parameter_signature(params)
        obj['openxsi_subdivision_rule']=self.subdivision_rule
        for modifier in obj.modifiers:
            if modifier.type=='SUBSURF':modifier.subdivision_type=self.subdivision_rule
        for index,key in enumerate(ANIMATABLE):
            if self.key_flags[index]:obj.keyframe_insert(data_path='["openxsi_sphere"]["'+key+'"]',frame=c.scene.frame_current,group='Sphere Geometry')
        ACTIVE_DIALOG=None
        return {'FINISHED'}

def draw_controls(layout,self,c):
    layout.use_property_split=False;layout.scale_y=.9
    tabs=layout.row(align=True);tabs.prop(self,'tab',expand=True)
    layout.prop(self,'sphere_name')
    def section(prop,title):
        box=layout.box();head=box.row(align=True);head.alignment='LEFT'
        head.prop(self,prop,text=title,icon='TRIA_DOWN' if getattr(self,prop) else 'TRIA_RIGHT',emboss=False)
        return box.column(align=False) if getattr(self,prop) else None
    def field(parent,key,label):
        row=parent.row(align=True);split=row.split(factor=.075,align=True)
        button=split.row(align=True)
        button.operator('openxsi.sphere_key',text='',icon_value=key_icon(__import__('sphere_window').indicator_state(c.scene.objects.get(self.object_name),key,c.scene.frame_current,self.key_flags[ANIMATABLE.index(key)])),emboss=False).index=ANIMATABLE.index(key)
        fields=split.split(factor=.30,align=True);fields.enabled=not getattr(self,'locked',(False,)*7)[ANIMATABLE.index(key)];fields.label(text=label)
        controls=fields.split(factor=.28,align=True)
        controls.prop(self,key,text='')
        controls.prop(self,key,text='',slider=True)
    col=section('sphere_open','Sphere')
    if col:field(col,'radius','Radius')
    col=section('mesh_open','Polygon Mesh')
    if col:
        col.label(text='Subdivision Rule')
        rule=col.row(align=True);rule.prop(self,'subdivision_rule',text='')
        loop=rule.row();loop.enabled=False;loop.prop(self,'use_loop_triangles',text='Use Loop for Triangles')
    col=section('geometry_open','Geometry')
    if col:
        subdivisions=col.box().column(align=True);subdivisions.label(text='Subdivisions')
        field(subdivisions,'u','U');field(subdivisions,'v','V')
        extent=col.box().column(align=True);extent.label(text='Extent (Angles)')
        for key,label in [('start_u','Start U'),('end_u','End U'),('start_v','Start V'),('end_v','End V')]:field(extent,key,label)
    if any(self.key_flags):layout.label(text='Yellow: changed value needs a key',icon='KEY_HLT')

def register():
    bpy.utils.register_class(OPENXSI_OT_sphere_key)
    bpy.utils.register_class(OPENXSI_OT_sphere_parameters)
    __import__('sphere_window').register()
    if animate_spheres not in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.append(animate_spheres)

def unregister():
    global ACTIVE_DIALOG,PREVIEWS
    ACTIVE_DIALOG=None
    __import__('sphere_window').unregister()
    dialog_theme(bpy.context,restore=True)
    if animate_spheres in bpy.app.handlers.frame_change_post:bpy.app.handlers.frame_change_post.remove(animate_spheres)
    if PREVIEWS is not None:
        from bpy.utils import previews
        previews.remove(PREVIEWS);PREVIEWS=None
    bpy.utils.unregister_class(OPENXSI_OT_sphere_parameters)
    bpy.utils.unregister_class(OPENXSI_OT_sphere_key)
