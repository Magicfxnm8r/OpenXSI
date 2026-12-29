"""Thirty explicit XSI menu counterparts. Blender semantics are documented per entry."""
import bpy

RECIPES = {}
def add(path, kind, note, **options):
    RECIPES[path] = dict(path=path, kind=kind, note=note, **options)

for label, prop, note in [
    ('Attachments (Annotation and Synoptic)', 'show_annotation', 'Toggle Blender annotations; Synoptic attachments are not implemented.'),
    ('Invisible Components', 'show_retopology', 'Toggle Blender retopology overlay for occluded edit geometry; not XSI hidden-component display.'),
    ('NURBS Hulls', 'show_wireframes', 'Toggle Blender viewport wire overlay; does not independently filter NURBS hulls.'),
    ('Sampled Points', 'show_extra_indices', 'Toggle Blender edit-mode element indices; not XSI sampled-point markers.')]:
    add('Display/Attributes/'+label, 'OVERLAY', note, prop=prop)
add('Display/Attributes/Cones','LIGHT_BOOL','Toggle selected Blender spot light cones; not the complete XSI cone attribute filter.',prop='show_cone')
add('Display/Attributes/Distance to Output Camera','CAMERA_BOOL','Toggle selected Blender camera distance limits; not distance labels on all scene objects.',prop='show_limits')
add('Display/Attributes/Subdivision Surfaces','SUBDIV_DISPLAY','Toggle viewport evaluation of selected objects\' subdivision modifiers; differs from XSI surface display attributes.')
add('Display/Objects/Control Objects','SPACE_BOOL','Toggle Blender Empty viewport filter; XSI control objects have additional types.',prop='show_object_viewport_empty')
add('Display/Objects/Implicit Geometry','SPACE_BOOL','Toggle Blender metaball viewport filter; not XSI implicit geometry.',prop='show_object_viewport_meta')
add('Display/Objects/Instances','OBJECT_FILTER','Hide/reveal collection-instance objects in the current view layer.',tag='INSTANCE')
add('Display/Objects/Transform Groups','OBJECT_FILTER','Hide/reveal OpenXSI transform-group nulls in the current view layer.',tag='GROUP')
for label, action in [('Copy','COPY'),('Cut','CUT'),('Paste','PASTE')]:
    add('Edit/'+label,'CLIPBOARD','Blender object clipboard; component and XSI scene clipboard formats are not supported.',action=action)
add('Edit/Model/New Model','MODEL','Create a Blender collection containing selected objects; not an XSI model namespace.')
for label, linked in [('Duplicate Multiple',False),('Clone Multiple',True),('Instance Multiple',True)]:
    add('Edit/Duplicate/Instantiate/'+label,'DUPLICATE','Create offset Blender object copies; linked data for Clone/Instance. XSI operator propagation is not implemented.',linked=linked)
add('Edit/Duplicate/Instantiate/Duplicate Symmetry','SYMMETRY','Duplicate selected objects and reflect world transforms about the global X plane; not XSI symmetry operators.')
add('Render/Get/Shader/Surface (=)/Edit','INSPECT','Inspect active Blender material surface parameters; not the XSI shader PPG.',section='MATERIAL')
add('Render/Get/Shader/Surface (=)/Disconnect','DISCONNECT','Disconnect active Blender material Surface output links, retaining shader nodes; shared materials affect every user.')
for label,section,note in [
    ('Attribute Display','ATTRIBUTES','Inspect active Blender viewport overlays; not XSI attribute display properties.'),
    ('Render Map','BAKE','Edit Blender bake settings; does not run a bake or reproduce XSI render maps.'),
    ('Static KineState','STATIC','Inspect delta transforms and transform locks; not XSI Static KineState evaluation.')]:
    add('Property/'+label,'INSPECT',note,section=section)
for label,channel in [('Alpha','ALPHA'),('Alpha-Blended RGB','COLOR_ALPHA'),('Blue','BLUE'),('Green','GREEN'),('RGB Only','COLOR'),('Red','RED')]:
    add('Render/Render/Regions/Display/'+label,'CHANNEL','Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.',channel=channel)
assert len(RECIPES)==30

def targets(r,c):
    if r['kind']=='LIGHT_BOOL':return [o.data for o in c.selected_objects if o.type=='LIGHT' and o.data.type=='SPOT' and o.data.library is None]
    if r['kind']=='CAMERA_BOOL':return [o.data for o in c.selected_objects if o.type=='CAMERA' and o.data.library is None]
    if r['kind']=='SUBDIV_DISPLAY':return [m for o in c.selected_objects if o.library is None for m in o.modifiers if m.type=='SUBSURF']
    if r['kind']=='OBJECT_FILTER':return [o for o in c.scene.objects if (o.instance_type=='COLLECTION' if r['tag']=='INSTANCE' else o.get('openxsi_transform_group'))]
    if r['kind']=='CHANNEL':return [a.spaces.active for a in c.screen.areas if a.type=='IMAGE_EDITOR' and a.spaces.active.image and a.spaces.active.image.type=='RENDER_RESULT'] if c.screen else []
    return []

def available(r,c):
    k=r['kind']
    if k in {'OVERLAY','SPACE_BOOL'}:return bool(c.area and c.area.type=='VIEW_3D')
    if k in {'LIGHT_BOOL','CAMERA_BOOL','SUBDIV_DISPLAY','OBJECT_FILTER','CHANNEL'}:return bool(targets(r,c))
    if k=='INSPECT':return bool(c.scene) and (r['section'] not in {'STATIC','MATERIAL'} or c.object is not None)
    if k=='DISCONNECT':return bool(c.object and c.object.active_material and c.object.active_material.use_nodes and c.object.active_material.library is None)
    if k=='CLIPBOARD' and r['action']=='PASTE':return c.mode=='OBJECT' and bpy.ops.view3d.pastebuffer.poll()
    if k=='MODEL':return c.mode=='OBJECT' and c.collection.library is None
    return c.mode=='OBJECT' and bool(c.selected_objects) and all(o.library is None for o in c.selected_objects)

def checked(r,c):
    k=r['kind']
    if k=='OVERLAY':return bool(getattr(c.space_data.overlay,r['prop']))
    if k=='SPACE_BOOL':return bool(getattr(c.space_data,r['prop']))
    ts=targets(r,c)
    if k in {'LIGHT_BOOL','CAMERA_BOOL'}:return bool(ts) and all(getattr(t,r['prop']) for t in ts)
    if k=='SUBDIV_DISPLAY':return bool(ts) and all(t.show_viewport for t in ts)
    if k=='OBJECT_FILTER':return bool(ts) and all(not t.hide_get() for t in ts)
    if k=='CHANNEL':return bool(ts) and all(t.display_channels==r['channel'] for t in ts)
    return False

def apply(r,c,count=2,offset=(2,0,0),name='Model'):
    if not available(r,c):return {'CANCELLED'}
    k=r['kind'];state=checked(r,c)
    if k=='OVERLAY':setattr(c.space_data.overlay,r['prop'],not state)
    elif k=='SPACE_BOOL':setattr(c.space_data,r['prop'],not state)
    elif k in {'LIGHT_BOOL','CAMERA_BOOL'}:
        for t in targets(r,c):setattr(t,r['prop'],not state)
    elif k=='SUBDIV_DISPLAY':
        for t in targets(r,c):t.show_viewport=not state
    elif k=='OBJECT_FILTER':
        for t in targets(r,c):t.hide_set(state)
    elif k=='CHANNEL':
        for t in targets(r,c):t.display_channels=r['channel']
    elif k=='CLIPBOARD':
        if r['action']=='PASTE':return bpy.ops.view3d.pastebuffer()
        result=bpy.ops.view3d.copybuffer()
        if result=={'FINISHED'} and r['action']=='CUT':return bpy.ops.object.delete()
        return result
    elif k=='MODEL':
        collection=bpy.data.collections.new(name);c.scene.collection.children.link(collection)
        for o in c.selected_objects:collection.objects.link(o)
    elif k in {'DUPLICATE','SYMMETRY'}:
        from mathutils import Matrix,Vector
        originals=list(c.selected_objects);copies=[]
        for step in range(1,(count if k=='DUPLICATE' else 1)+1):
            mapping={}
            for o in originals:
                duplicate=o.copy()
                if o.data and (k=='SYMMETRY' or not r['linked']):duplicate.data=o.data.copy()
                c.collection.objects.link(duplicate);mapping[o]=duplicate;copies.append(duplicate)
            for o,duplicate in mapping.items():
                if o.parent in mapping:duplicate.parent=mapping[o.parent]
                world=o.matrix_world.copy()
                if k=='SYMMETRY':world=Matrix.Diagonal((-1,1,1,1)) @ world
                else:world.translation+=Vector(offset)*step
                duplicate.matrix_world=world
        for o in originals:o.select_set(False)
        for o in copies:o.select_set(True)
        c.view_layer.objects.active=copies[-1]
    elif k=='DISCONNECT':
        tree=c.object.active_material.node_tree
        for node in tree.nodes:
            if node.type=='OUTPUT_MATERIAL' and node.is_active_output:
                for link in list(node.inputs['Surface'].links):tree.links.remove(link)
    else:return {'CANCELLED'}
    return {'FINISHED'}

def draw_inspector(lay,c,section):
    o=c.object
    if section=='MATERIAL':
        if o and o.active_material:
            for p in ['diffuse_color','metallic','roughness']:lay.prop(o.active_material,p)
        else:lay.label(text='Select an object with a material')
    elif section=='ATTRIBUTES':
        if c.area and c.area.type=='VIEW_3D':
            for p in ['show_overlays','show_extras','show_relationship_lines','show_vertex_normals','show_face_normals']:lay.prop(c.space_data.overlay,p)
    elif section=='BAKE':
        for p in ['margin','use_clear','use_selected_to_active','cage_extrusion','max_ray_distance']:lay.prop(c.scene.render.bake,p)
    elif section=='STATIC' and o:
        for p in ['delta_location','delta_rotation_euler','delta_scale','lock_location','lock_rotation','lock_scale']:lay.prop(o,p)

class OPENXSI_OT_interface_batch30(bpy.types.Operator):
    bl_idname='openxsi.interface_batch30'
    bl_label='OpenXSI Menu Action'
    bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    count:bpy.props.IntProperty(name='Copies',default=2,min=1,max=100)
    offset:bpy.props.FloatVectorProperty(name='Offset per copy',default=(2,0,0))
    name:bpy.props.StringProperty(name='Model collection',default='Model')
    @classmethod
    def description(cls,c,p):return RECIPES.get(p.command,{}).get('note','OpenXSI menu counterpart')
    def invoke(self,c,event):
        r=RECIPES.get(self.command)
        if not r or not available(r,c):return {'CANCELLED'}
        if r['kind'] in {'DUPLICATE','MODEL','INSPECT'}:
            return c.window_manager.invoke_props_dialog(self,width=440,title=self.command.rsplit('/',1)[-1],confirm_text='Close' if r['kind']=='INSPECT' else 'Apply')
        return self.execute(c)
    def draw(self,c):
        r=RECIPES[self.command]
        import textwrap
        for line in textwrap.wrap(r['note'],66):self.layout.label(text=line)
        if r['kind']=='DUPLICATE':self.layout.prop(self,'count');self.layout.prop(self,'offset')
        elif r['kind']=='MODEL':self.layout.prop(self,'name')
        elif r['kind']=='INSPECT':draw_inspector(self.layout,c,r['section'])
    def execute(self,c):
        r=RECIPES.get(self.command)
        if not r or not available(r,c):return {'CANCELLED'}
        if r['kind']=='INSPECT':return {'FINISHED'}
        try:return apply(r,c,self.count,self.offset,self.name)
        except (RuntimeError,ValueError,TypeError) as error:
            self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():bpy.utils.register_class(OPENXSI_OT_interface_batch30)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_interface_batch30)
