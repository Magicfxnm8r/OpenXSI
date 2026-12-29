"""Model menu commands using editable Blender modeling operators."""
import math
import bpy

def active_mesh(context):
    return context.mode=='OBJECT' and context.object is not None and context.object.type=='MESH'

class OPENXSI_OT_deform(bpy.types.Operator):
    bl_idname='openxsi.deform'
    bl_label='Add Blender Simple Deform'
    bl_description='Add an editable modifier to the active mesh, using its local axes and origin'
    bl_options={'REGISTER','UNDO'}
    method: bpy.props.EnumProperty(items=[(x,x.title(),'') for x in ['BEND','TWIST','TAPER']])
    axis: bpy.props.EnumProperty(name='Local Axis',items=[(x,x,'') for x in 'XYZ'],default='Z')
    angle: bpy.props.FloatProperty(name='Angle',subtype='ANGLE',default=math.pi/4)
    factor: bpy.props.FloatProperty(name='Factor',default=.25,soft_min=-1,soft_max=1)
    @classmethod
    def poll(cls,context):return active_mesh(context)
    def draw(self,context):
        self.layout.label(text=self.method.title()+' — active mesh')
        self.layout.prop(self,'axis',expand=True)
        self.layout.prop(self,'factor' if self.method=='TAPER' else 'angle')
        self.layout.label(text='Uses Blender local-axis deformation')
        self.layout.label(text='More mesh divisions give smoother bends')
    def invoke(self,context,event):return context.window_manager.invoke_props_dialog(self,width=320)
    def execute(self,context):
        obj=context.object
        modifier=obj.modifiers.new('OpenXSI '+self.method.title(),'SIMPLE_DEFORM')
        modifier.deform_method=self.method;modifier.deform_axis=self.axis
        if self.method=='TAPER':modifier.factor=self.factor
        else:modifier.angle=self.angle
        self.report({'INFO'},self.method.title()+' added; edit it in Modeling Operators')
        return {'FINISHED'}

class OPENXSI_OT_subdivision(bpy.types.Operator):
    bl_idname='openxsi.subdivision'
    bl_label='Subdivision'
    bl_description='Generate a retained native-indexed polygon subdivision output'
    bl_options={'REGISTER','UNDO'}
    levels:bpy.props.IntProperty(name='Subdivision Level',default=1,min=1,max=4)
    rule:bpy.props.EnumProperty(name='Subdivision Rule',items=[('CATMULL_CLARK','Catmull-Clark',''),('DOO_SABIN','XSI-Doo-Sabin','Verified level 1'),('SIMPLE','Linear','')],default='CATMULL_CLARK')
    loop:bpy.props.BoolProperty(name='Use Loop Subdivision for Triangles',default=False)
    edit:bpy.props.BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    object_name:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
    @classmethod
    def poll(cls,context):return context.mode=='OBJECT'
    def invoke(self,context,event):
        import subdivision_generator as generator
        if self.edit:
            target=context.scene.objects.get(self.object_name) if self.object_name else context.object
            if not generator.generated(target):return {'CANCELLED'}
            self.object_name=target.name
            p=target['openxsi_mesh_subdivision'];self.levels=p['levels'];self.rule=p['rule'];self.loop=p['loop']
        return context.window_manager.invoke_props_dialog(self,width=350)
    def draw(self,context):
        group=self.layout.box();group.label(text='Subdivision');group.prop(self,'levels');group.label(text='Subdivision Rule');group.prop(self,'rule',text='');row=group.row();row.enabled=self.rule!='DOO_SABIN';row.prop(self,'loop')
        self.layout.label(text='Verified levels: 1-4; Loop: level 1')
        self.layout.label(text='XSI-Doo-Sabin: level 1')
        self.layout.label(text='Mixed-face Loop smoothing unavailable')
    def execute(self,context):
        import subdivision_generator as generator
        try:
            if self.edit:generator.rebuild(context.scene.objects.get(self.object_name) if self.object_name else context.object,self.levels,self.rule,self.loop)
            else:generator.create(context,context.object,self.levels,self.rule,self.loop)
        except (ValueError,RuntimeError) as error:self.report({'ERROR'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_OT_extract_copy(bpy.types.Operator):
    bl_idname='openxsi.extract_copy'
    bl_label='Extract Polygons — Keep Original'
    bl_description='Duplicate selected faces, then separate the copy into a new mesh object'
    bl_options={'REGISTER','UNDO'}
    @classmethod
    def poll(cls,context):
        if context.mode!='EDIT_MESH':return False
        if len(context.objects_in_mode_unique_data)!=1:return False
        import bmesh
        return any(f.select for f in bmesh.from_edit_mesh(context.object.data).faces)
    def execute(self,context):
        # Restrict this operation to faces; loose edge/point selections are ignored.
        import bmesh
        mesh=bmesh.from_edit_mesh(context.object.data)
        faces=[f for f in mesh.faces if f.select]
        for element in list(mesh.verts)+list(mesh.edges)+list(mesh.faces):element.select_set(False)
        for face in faces:face.select_set(True)
        context.tool_settings.mesh_select_mode=(False,False,True)
        bmesh.update_edit_mesh(context.object.data)
        bpy.ops.mesh.duplicate()
        return bpy.ops.mesh.separate(type='SELECTED')

class OPENXSI_OT_convert_mesh(bpy.types.Operator):
    bl_idname='openxsi.convert_mesh'
    bl_label='Convert Active Curve/Surface to Mesh'
    bl_description='Replace only the active curve or surface with its Blender mesh conversion'
    bl_options={'REGISTER','UNDO'}
    @classmethod
    def poll(cls,context):
        return context.mode=='OBJECT' and context.object is not None and context.object.type in {'CURVE','SURFACE'}
    def execute(self,context):
        active=context.object
        others=[o for o in context.selected_objects if o!=active]
        try:
            for obj in others:obj.select_set(False)
            active.select_set(True)
            return bpy.ops.object.convert(target='MESH')
        finally:
            for obj in others:obj.select_set(True)

class OPENXSI_PT_modeling_operators(bpy.types.Panel):
    bl_label='Modeling Operators'
    bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
    bl_order=6
    bl_options={'DEFAULT_CLOSED'}
    @classmethod
    def poll(cls,context):return active_mesh(context)
    def draw(self,context):
        import subdivision_generator as generator
        if generator.generated(context.object):
            box=self.layout.box();box.label(text='Subdivision');box.operator('openxsi.subdivision',text='Inspect Subdivision').edit=True
            source=context.object.get('openxsi_subdivision_input');box.label(text='Input: '+(source.name if source else 'Missing'))
            error=context.object.get('openxsi_subdivision_error')
            if error:
                import textwrap
                for line in textwrap.wrap(error,42):box.label(text=line,icon='ERROR' if line==textwrap.wrap(error,42)[0] else 'NONE')
        modifiers=[m for m in context.object.modifiers if m.type in {'SIMPLE_DEFORM','SUBSURF'}]
        if not modifiers and not generator.generated(context.object):self.layout.label(text='No deformation/subdivision modifiers')
        for modifier in modifiers:
            box=self.layout.box()
            row=box.row(align=True);row.label(text=modifier.name)
            row.prop(modifier,'show_viewport',text='',icon='RESTRICT_VIEW_OFF')
            if modifier.type=='SIMPLE_DEFORM':
                box.prop(modifier,'deform_method',text='Method')
                box.prop(modifier,'deform_axis',text='Local Axis',expand=True)
                box.prop(modifier,'factor' if modifier.deform_method in {'TAPER','STRETCH'} else 'angle')
            else:box.prop(modifier,'levels',text='Viewport Levels')
            box.label(text='Blender modifier; base mesh retained')

CLASSES=(OPENXSI_OT_deform,OPENXSI_OT_subdivision,OPENXSI_OT_extract_copy,OPENXSI_OT_convert_mesh,OPENXSI_PT_modeling_operators)
def register():
    __import__('subdivision_generator').register()
    for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
    __import__('subdivision_generator').unregister()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
