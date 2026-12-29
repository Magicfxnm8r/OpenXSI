"""Render, ICE and Simulate tools backed by explicit Blender operations."""
import bpy
from mathutils import Vector
import render_preview

def mesh_object(c):return bool(c.object and c.object.type=='MESH' and not c.object.library and c.mode=='OBJECT')
def geometry_object(c):return bool(c.object and c.object.type in {'MESH','CURVE','SURFACE','FONT'} and not c.object.library and c.mode=='OBJECT')

class OPENXSI_OT_render_settings(bpy.types.Operator):
    bl_idname='openxsi.render_settings';bl_label='Render Options'
    section:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['SCENE','ENGINE','PASS','MATERIAL','WORLD']])
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):return c.window_manager.invoke_popup(self,width=420)
    def execute(self,c):return {'FINISHED'}
    def draw(self,c):
        l=self.layout;s=c.scene;r=s.render
        if self.section=='SCENE':
            l.label(text='Scene Render Options');l.prop(r,'resolution_x');l.prop(r,'resolution_y');l.prop(r,'resolution_percentage');l.prop(r,'pixel_aspect_x');l.prop(r,'pixel_aspect_y');l.prop(s,'frame_start');l.prop(s,'frame_end');l.prop(s,'frame_step');l.prop(r,'filepath');l.prop(r.image_settings,'file_format');l.prop(r.image_settings,'color_mode');l.prop(r,'film_transparent')
        elif self.section=='ENGINE':
            l.label(text='Blender Renderer');l.prop(r,'engine')
            if r.engine=='CYCLES':l.prop(s.cycles,'samples');l.prop(s.cycles,'use_denoising');l.prop(s.cycles,'device')
            l.prop(s.view_settings,'view_transform');l.prop(s.view_settings,'look');l.prop(s.view_settings,'exposure')
        elif self.section=='PASS':
            v=c.view_layer;l.label(text='Render Pass — Blender View Layer');l.prop_search(s,'openxsi_render_layer',s,'view_layers',text='Switch Layer')
            l.prop(v,'name');l.prop(v,'use',text='Include in render')
            for p in ['use_pass_z','use_pass_normal','use_pass_diffuse_color','use_pass_glossy_color','use_pass_emit','use_pass_shadow','use_pass_ambient_occlusion']:
                if hasattr(v,p):l.prop(v,p)
        elif self.section=='WORLD':
            l.label(text='World / Ambience')
            if s.world:
                l.prop(s.world,'color')
                if s.world.use_nodes:
                    node=next((n for n in s.world.node_tree.nodes if n.type=='BACKGROUND'),None)
                    if node:l.prop(node.inputs['Color'],'default_value',text='Background');l.prop(node.inputs['Strength'],'default_value',text='Strength')
            else:l.operator('openxsi.render_tool',text='Create World').command='WORLD'
        else:
            obj=c.object
            l.label(text='Material')
            if obj and hasattr(obj.data,'materials'):
                l.template_ID(obj,'active_material',new='material.new')
                mat=obj.active_material
                if mat and mat.use_nodes:
                    node=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
                    if node:
                        for key in ['Base Color','Metallic','Roughness','Alpha']:l.prop(node.inputs[key],'default_value',text=key)
            else:l.label(text='Select an object with material slots')

class OPENXSI_OT_render_tool(bpy.types.Operator):
    bl_idname='openxsi.render_tool';bl_label='Render';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    name:bpy.props.StringProperty(name='Name',default='Pass')
    material:bpy.props.StringProperty(name='Material')
    preset:bpy.props.StringProperty(default='PRINCIPLED')
    color:bpy.props.FloatVectorProperty(name='Color',subtype='COLOR',size=4,min=0,max=1,default=(.65,.65,.65,1))
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):
        if self.command in {'NEW_LAYER','DUP_LAYER','COLLECTION_NEW','COLLECTION_ADD','COLLECTION_REMOVE','ASSIGN','MATERIAL'}:return c.window_manager.invoke_props_dialog(self,width=360)
        if self.command=='DELETE_LAYER':return c.window_manager.invoke_confirm(self,event)
        return self.execute(c)
    def draw(self,c):
        if self.command=='ASSIGN':self.layout.prop_search(self,'material',bpy.data,'materials')
        else:self.layout.prop(self,'name')
        if self.command=='MATERIAL':self.layout.prop(self,'color');self.layout.label(text='Blender shader equivalent: '+self.preset.title())
        if self.command.startswith('COLLECTION_'):self.layout.label(text='Blender collection; objects may belong to other collections')
    def execute(self,c):
        cmd=self.command;obj=c.object
        try:
            if cmd in {'MATERIAL','ASSIGN','UNASSIGN','LOCAL'}:
                if not geometry_object(c):raise ValueError('Select a mesh or curve object in Object mode')
                if cmd=='UNASSIGN':obj.data.materials.clear()
                elif cmd=='LOCAL':
                    if not obj.active_material:raise ValueError('No active material to copy')
                    obj.active_material=obj.active_material.copy()
                elif cmd=='ASSIGN':
                    mat=bpy.data.materials.get(self.material)
                    if not mat:raise ValueError('Choose an existing material')
                    if obj.data.materials:obj.active_material=mat
                    else:obj.data.materials.append(mat)
                else:
                    mat=bpy.data.materials.new(self.name or 'Material');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial')
                    if self.preset=='DIFFUSE':node=nodes.new('ShaderNodeBsdfDiffuse');node.inputs['Color'].default_value=self.color;socket='BSDF'
                    elif self.preset=='EMISSION':node=nodes.new('ShaderNodeEmission');node.inputs['Color'].default_value=self.color;socket='Emission'
                    elif self.preset=='VOLUME':node=nodes.new('ShaderNodeVolumePrincipled');node.inputs['Color'].default_value=self.color;socket='Volume'
                    else:
                        node=nodes.new('ShaderNodeBsdfPrincipled');node.inputs['Base Color'].default_value=self.color;socket='BSDF'
                        if self.preset=='ANISOTROPIC':node.inputs['Anisotropic'].default_value=.7
                        if self.preset=='GLASS':node.inputs['Transmission Weight'].default_value=1;node.inputs['Roughness'].default_value=.1
                        if self.preset=='METAL':node.inputs['Metallic'].default_value=1;node.inputs['Roughness'].default_value=.25
                    mat.node_tree.links.new(node.outputs[socket],out.inputs['Volume' if self.preset=='VOLUME' else 'Surface'])
                    if obj.data.materials:obj.active_material=mat
                    else:obj.data.materials.append(mat)
                    node.location=(-240,0)
                    __import__('viewport_behavior').manage(mat)
                if obj.active_material:__import__('viewport_behavior').manage(obj.active_material)
            elif cmd=='WORLD':
                if not c.scene.world:c.scene.world=bpy.data.worlds.new('World')
                c.scene.world.use_nodes=True
            elif cmd in {'NEW_LAYER','DUP_LAYER'}:
                result=bpy.ops.scene.view_layer_add(type='COPY' if cmd=='DUP_LAYER' else 'EMPTY')
                if result!={'FINISHED'}:return result
                c.view_layer.name=self.name
                if self.preset=='DEPTH':c.view_layer.use_pass_z=True
            elif cmd=='DELETE_LAYER':
                if len(c.scene.view_layers)<2:raise ValueError('Keep at least one render view layer')
                c.scene.view_layers.remove(c.view_layer)
            elif cmd.startswith('COLLECTION_'):
                collection=c.scene.collection.children.get(self.name)
                if cmd=='COLLECTION_NEW':
                    collection=bpy.data.collections.new(self.name);c.scene.collection.children.link(collection)
                elif not collection:raise ValueError('Choose a top-level scene collection by name')
                for o in list(c.selected_objects):
                    if cmd=='COLLECTION_REMOVE':
                        if o.name in collection.objects:
                            if len(o.users_collection)==1:c.scene.collection.objects.link(o)
                            collection.objects.unlink(o)
                    elif o.name not in collection.objects:collection.objects.link(o)
            elif cmd=='PREVIEW':
                render_preview.apply(c)
            else:raise ValueError('Unknown render command')
        except (ValueError,RuntimeError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_OT_image_file(bpy.types.Operator):
    bl_idname='openxsi.image_file';bl_label='Image File';bl_options={'REGISTER','UNDO'}
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    command:bpy.props.EnumProperty(items=[('LOAD','Load Image',''),('TEXTURE','Load Texture',''),('SAVE','Save Render Result','')])
    filter_glob:bpy.props.StringProperty(default='*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.exr;*.hdr;*.bmp',options={'HIDDEN'})
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):
        if self.command=='SAVE':self.filepath='render.png'
        c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
    def execute(self,c):
        try:
            if self.command=='SAVE':
                image=bpy.data.images.get('Render Result')
                if not image:raise ValueError('Render an image first')
                image.save_render(self.filepath,scene=c.scene)
            else:
                if self.command=='TEXTURE' and not geometry_object(c):raise ValueError('Select a mesh or curve in Object mode')
                image=bpy.data.images.load(self.filepath,check_existing=True)
                if self.command=='TEXTURE':
                    if not c.object.active_material:
                        bpy.ops.openxsi.render_tool(command='MATERIAL',name='Image Material')
                    mat=c.object.active_material;mat.use_nodes=True;node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=image;mat.node_tree.nodes.active=node
                    self.report({'INFO'},'Image Texture node added; connect it in the Shader Editor')
            return {'FINISHED'}
        except (ValueError,RuntimeError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

class OPENXSI_OT_simulation(bpy.types.Operator):
    bl_idname='openxsi.simulation';bl_label='Simulation';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    kind:bpy.props.StringProperty(default='ACTIVE')
    target:bpy.props.StringProperty(name='Target Object')
    strength:bpy.props.FloatProperty(name='Strength',default=1)
    mass:bpy.props.FloatProperty(name='Mass',default=1,min=.001)
    friction:bpy.props.FloatProperty(name='Friction',default=.5,min=0,max=1)
    bounce:bpy.props.FloatProperty(name='Restitution',default=0,min=0,max=1)
    start:bpy.props.IntProperty(name='Start Frame',default=1)
    end:bpy.props.IntProperty(name='End Frame',default=250)
    substeps:bpy.props.IntProperty(name='Substeps',default=10,min=1,max=1000)
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):
        self.start=c.scene.frame_start;self.end=c.scene.frame_end
        if self.command=='RB_EDIT' and c.object and c.object.rigid_body:
            body=c.object.rigid_body;self.mass=body.mass;self.friction=body.friction;self.bounce=body.restitution
        if self.command=='WORLD_EDIT' and c.scene.rigidbody_world:
            world=c.scene.rigidbody_world;self.start=world.point_cache.frame_start;self.end=world.point_cache.frame_end;self.substeps=world.substeps_per_frame
        if self.command in {'FORCE','RB_ADD','RB_EDIT','WORLD_EDIT','CONSTRAINT'}:return c.window_manager.invoke_props_dialog(self,width=360)
        return self.execute(c)
    def draw(self,c):
        l=self.layout
        if self.command=='FORCE':l.label(text='Blender '+self.kind.title()+' force field');l.prop(self,'strength')
        elif self.command in {'RB_ADD','RB_EDIT'}:l.prop(self,'mass');l.prop(self,'friction');l.prop(self,'bounce')
        elif self.command=='WORLD_EDIT':l.prop(self,'start');l.prop(self,'end');l.prop(self,'substeps')
        elif self.command=='CONSTRAINT':l.label(text='Select exactly two mesh rigid bodies');l.label(text='Constraint pivot: scene 3D cursor')
    def execute(self,c):
        cmd=self.command;obj=c.object
        try:
            if cmd=='FORCE':
                if c.mode!='OBJECT':raise ValueError('Use Object mode')
                bpy.ops.object.effector_add(type=self.kind,location=c.scene.cursor.location);c.object.field.strength=self.strength
            elif cmd in {'RB_ADD','RB_REMOVE','CLOTH','SOFT_BODY','COLLISION','COLLISION_REMOVE','RB_EDIT'}:
                if not mesh_object(c):raise ValueError('Select an editable mesh in Object mode')
                if cmd=='RB_ADD':
                    if not obj.rigid_body:bpy.ops.rigidbody.object_add()
                    body=obj.rigid_body;body.type=self.kind;body.mass=self.mass;body.friction=self.friction;body.restitution=self.bounce
                elif cmd=='RB_REMOVE':
                    if not obj.rigid_body:raise ValueError('No rigid body on active mesh')
                    bpy.ops.rigidbody.object_remove()
                elif cmd=='RB_EDIT':
                    if not obj.rigid_body:raise ValueError('No rigid body on active mesh')
                    body=obj.rigid_body;body.mass=self.mass;body.friction=self.friction;body.restitution=self.bounce
                elif cmd=='COLLISION_REMOVE':
                    for modifier in list(obj.modifiers):
                        if modifier.type=='COLLISION':obj.modifiers.remove(modifier)
                else:
                    if any(mod.type==cmd for mod in obj.modifiers):raise ValueError('Active mesh already has this modifier')
                    obj.modifiers.new('OpenXSI '+cmd.replace('_',' ').title(),cmd)
            elif cmd=='WORLD_EDIT':
                if self.start>self.end:raise ValueError('Start frame must be before end frame')
                if not c.scene.rigidbody_world:bpy.ops.rigidbody.world_add()
                world=c.scene.rigidbody_world;world.point_cache.frame_start=self.start;world.point_cache.frame_end=self.end;world.substeps_per_frame=self.substeps
            elif cmd=='CONSTRAINT':
                bodies=[o for o in c.selected_objects if o.type=='MESH' and o.rigid_body]
                if c.mode!='OBJECT' or len(bodies)!=2:raise ValueError('Select exactly two mesh objects with rigid bodies')
                first=obj if obj in bodies else bodies[0];second=next(o for o in bodies if o!=first)
                bpy.ops.object.empty_add(type='PLAIN_AXES',location=c.scene.cursor.location);pivot=c.object
                bpy.ops.rigidbody.constraint_add();con=pivot.rigid_body_constraint;con.type=self.kind;con.object1=first;con.object2=second
            else:raise ValueError('Unknown simulation command')
        except (ValueError,RuntimeError,TypeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_OT_physics_options(bpy.types.Operator):
    bl_idname='openxsi.physics_options';bl_label='Physics Options'
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):return c.window_manager.invoke_popup(self,width=400)
    def execute(self,c):return {'FINISHED'}
    def draw(self,c):
        l=self.layout;obj=c.object
        if not obj:l.label(text='Select a simulation object');return
        for mod in obj.modifiers:
            if mod.type not in {'CLOTH','SOFT_BODY','COLLISION'}:continue
            l.label(text=mod.name)
            if mod.type=='CLOTH':
                for p in ['quality','mass','tension_stiffness','compression_stiffness','shear_stiffness','bending_stiffness','air_damping']:l.prop(mod.settings,p)
                l.prop(mod.collision_settings,'use_collision');l.prop(mod.collision_settings,'use_self_collision')
            elif mod.type=='SOFT_BODY':
                for p in ['mass','friction','use_goal','use_edges','pull','push','bend']:l.prop(mod.settings,p)
            else:
                if obj.collision:l.prop(obj.collision,'thickness_outer');l.prop(obj.collision,'damping');l.prop(obj.collision,'cloth_friction')
        l.label(text='Cache controls remain in Blender Physics Properties')

class OPENXSI_OT_geometry(bpy.types.Operator):
    bl_idname='openxsi.geometry';bl_label='ICE — Geometry Nodes';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty(default='TREE')
    density:bpy.props.FloatProperty(name='Points per square unit',default=5,min=0,max=10000)
    distance:bpy.props.FloatProperty(name='Distance',default=.2)
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):
        if self.command in {'POINTS','PUSH'}:return c.window_manager.invoke_props_dialog(self,width=380)
        return self.execute(c)
    def draw(self,c):
        self.layout.label(text='Blender Geometry Nodes; no ICE compound compatibility')
        self.layout.prop(self,'density' if self.command=='POINTS' else 'distance')
        if self.command=='POINTS':self.layout.label(text='Static scatter; not time-based particle emission')
    def execute(self,c):
        if not mesh_object(c):self.report({'WARNING'},'Select an editable mesh in Object mode');return {'CANCELLED'}
        obj=c.object
        group=bpy.data.node_groups.new('OpenXSI '+self.command.title(),'GeometryNodeTree')
        try:
            group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
            nodes=group.nodes;links=group.links;inp=nodes.new('NodeGroupInput');out=nodes.new('NodeGroupOutput');inp.location=(-450,0);out.location=(400,0)
            if self.command=='POINTS':
                scatter=nodes.new('GeometryNodeDistributePointsOnFaces');scatter.inputs['Density'].default_value=self.density;links.new(inp.outputs['Geometry'],scatter.inputs['Mesh'])
                sphere=nodes.new('GeometryNodeMeshIcoSphere');sphere.inputs['Radius'].default_value=.05;sphere.inputs['Subdivision' if 'Subdivision' in sphere.inputs else 'Subdivisions'].default_value=1
                instance=nodes.new('GeometryNodeInstanceOnPoints');links.new(scatter.outputs['Points'],instance.inputs['Points']);links.new(sphere.outputs['Mesh'],instance.inputs['Instance']);links.new(instance.outputs['Instances'],out.inputs['Geometry'])
                scatter.location=(-200,100);sphere.location=(-200,-150);instance.location=(150,0)
            elif self.command=='TURBULENCE':
                position=nodes.new('GeometryNodeInputPosition');noise=nodes.new('ShaderNodeTexNoise');center=nodes.new('ShaderNodeVectorMath');center.operation='SUBTRACT';center.inputs[1].default_value=(.5,.5,.5)
                scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs['Scale'].default_value=.2
                deform=nodes.new('GeometryNodeSetPosition')
                links.new(position.outputs['Position'],noise.inputs['Vector']);links.new(noise.outputs['Color'],center.inputs[0]);links.new(center.outputs['Vector'],scale.inputs[0]);links.new(scale.outputs['Vector'],deform.inputs['Offset']);links.new(inp.outputs['Geometry'],deform.inputs['Geometry']);links.new(deform.outputs['Geometry'],out.inputs['Geometry'])
                position.location=(-600,-200);noise.location=(-400,-200);center.location=(-200,-200);scale.location=(0,-200);deform.location=(200,0)
            elif self.command=='TRANSFORM':
                node=nodes.new('GeometryNodeTransform');links.new(inp.outputs['Geometry'],node.inputs['Geometry']);links.new(node.outputs['Geometry'],out.inputs['Geometry']);node.location=(-50,0)
            elif self.command=='SIMULATION':
                start=nodes.new('GeometryNodeSimulationInput');end=nodes.new('GeometryNodeSimulationOutput');start.pair_with_output(end)
                links.new(inp.outputs['Geometry'],start.inputs['Geometry']);links.new(start.outputs['Geometry'],end.inputs['Geometry']);links.new(end.outputs['Geometry'],out.inputs['Geometry']);start.location=(-200,0);end.location=(150,0)
            else:links.new(inp.outputs['Geometry'],out.inputs['Geometry'])
            modifier=obj.modifiers.new('OpenXSI Geometry Nodes','NODES');modifier.node_group=group
        except Exception:
            bpy.data.node_groups.remove(group);raise
        self.report({'INFO'},'Geometry Nodes tree added. Open ICE Tree / Geometry Nodes to edit it')
        return {'FINISHED'}

MAPPINGS={}
def add(path,op,props,note):MAPPINGS[path]=(op,props,note)
def render(path,cmd,note,**props):add(path,'openxsi.render_tool',dict(command=cmd,**props),note)
def sim(path,cmd,note,**props):add(path,'openxsi.simulation',dict(command=cmd,**props),note)
for label,preset in [('Phong','PRINCIPLED'),('Lambert','DIFFUSE'),('Blinn','PRINCIPLED'),('Cook-Torrance','PRINCIPLED'),('Strauss','PRINCIPLED'),('Anisotropic','ANISOTROPIC'),('Constant','EMISSION'),('Architectural','GLASS'),('Car Paint','METAL'),('ICE Particle Volume','VOLUME')]:
 render('Material/'+label,'MATERIAL','Blender shader approximation; not the original XSI shader',preset=preset,name=label)
for label,cmd in [('Assign Material','ASSIGN'),('UnAssign Material','UNASSIGN'),('Make Material Local','LOCAL')]:render('Material/'+label,cmd,'Active object material slots; unassign clears all slots')
for label,preset in [('Phong','PRINCIPLED'),('Lambert','DIFFUSE'),('Blinn','PRINCIPLED'),('Cook Torrance','PRINCIPLED'),('Strauss','PRINCIPLED'),('Anisotropic','ANISOTROPIC'),('Constant','EMISSION'),('Material (mia)','PRINCIPLED'),('Architectural (multi-output)','GLASS')]:render('Render/Get/Shader/Surface (=)/'+label,'MATERIAL','New Blender material approximation replaces active material',preset=preset,name=label)
for path,section in [('Render/Modify/Shader','MATERIAL'),('Render/Modify/Ambience','WORLD'),('Render/Render/Render/Scene Options...','SCENE'),('Render/Render/Render/Pass Options...','PASS'),('Render/Render/Render/Renderer Options...','ENGINE'),('Render/Render/Render/Render Manager...','SCENE'),('Render/Pass/Edit/Edit Current Pass','PASS'),('Render/Render/Regions/All Options...','SCENE'),('Render/Render/Regions/Active Viewport Options...','ENGINE')]:add(path,'openxsi.render_settings',{'section':section},'Blender settings popup; not an XSI property editor')
add('Render/Render/Preview','openxsi.render_preview',{},'Live scene preview in Cycles or EEVEE')
render('Render/Pass/Edit/New Pass/Empty','NEW_LAYER','Blender empty View Layer, not an XSI render pass',name='Pass')
render('Render/Pass/Edit/New Pass/Depth','DUP_LAYER','Copy View Layer and enable Z output',name='Depth',preset='DEPTH')
render('Render/Pass/Edit/Duplicate Current Pass','DUP_LAYER','Copy current Blender View Layer',name='Pass Copy')
render('Render/Pass/Edit/Delete Current Pass','DELETE_LAYER','Delete current View Layer; keep at least one')
render('Render/Pass/Edit/Initialize Sky Shader','WORLD','Enable Blender World nodes; no XSI sky shader')
for label,cmd in [('New Partition','COLLECTION_NEW'),('Add to Partition','COLLECTION_ADD'),('Remove from Partition','COLLECTION_REMOVE')]:render('Render/Pass/Partition/'+label,cmd,'Blender collections; not exclusive per-pass partitions',name='Partition')
for label,animation,all_layers in [('Current Pass',True,False),('All Passes',True,True),('Current Frame',False,False),('Current Frame (All Passes)',False,True)]:add('Render/Render/Render/'+label,'openxsi.render_dispatch',dict(animation=animation,all_layers=all_layers),'Render Blender camera using current/all enabled View Layers')
for path,cmd in [('Render/Get/Clip/Create Source from File...','LOAD'),('Render/Get/Clip/Create Clip from File...','LOAD'),('Render/Render/Regions/Save Region Image As...','SAVE')]:add(path,'openxsi.image_file',{'command':cmd},'Blender image datablock / Render Result; no XSI clip objects')
add('Render/Render/Regions/Region Tool','view3d.render_border',{},'Blender camera render border')
add('Render/Render/Regions/Refresh','openxsi.render_dispatch',{'animation':False,'all_layers':False},'Render current View Layer and frame')
for label,kind in [('Attractor','FORCE'),('Drag','DRAG'),('Eddy','VORTEX'),('Fan','WIND'),('Turbulence','TURBULENCE'),('Vortex','VORTEX'),('Wind','WIND')]:sim('Simulate/Get/Force/'+label,'FORCE','Blender field equivalent; not an identical XSI force',kind=kind,**({'strength':-1} if label=='Attractor' else {}))
for label,kind in [('Active Rigid Body','ACTIVE'),('Passive Rigid Body','PASSIVE')]:sim('Simulate/Create/Rigid Body/'+label,'RB_ADD','Add/configure active mesh rigid body',kind=kind)
for label,kind in [('Hinge','HINGE'),('Ball and Socket','POINT'),('Spring','GENERIC_SPRING'),('Slider','SLIDER'),('Fixed','FIXED')]:sim('Simulate/Create/Rigid Body/Rigid Constraint/'+label,'CONSTRAINT','Two selected mesh rigid bodies; pivot at 3D cursor',kind=kind)
for path,cmd in [('Simulate/Create/Rigid Body/Environment','WORLD_EDIT'),('Simulate/Modify/Rigid Body/Edit Simulation Properties...','WORLD_EDIT'),('Simulate/Modify/Rigid Body/Edit Rigid Body...','RB_EDIT'),('Simulate/Modify/Rigid Body/Remove Rigid Body','RB_REMOVE'),('Simulate/Create/Soft Body/From Selection','SOFT_BODY'),('Simulate/Create/Cloth/From Selection','CLOTH'),('Simulate/Modify/Soft Body/Set Obstacle','COLLISION'),('Simulate/Modify/Cloth/Set Obstacle','COLLISION')]:sim(path,cmd,'Blender rigid-body world or physics modifier on active mesh')
for path,cmd in [('ICE/Deform/Create/Deformer Template','TREE'),('ICE/Deform/Create/Transform Mesh','TRANSFORM'),('ICE/Deform/Create/Turbulize Mesh','TURBULENCE')]:add(path,'openxsi.geometry',{'command':cmd},'New Geometry Nodes modifier; no ICE compound compatibility')
for label,kind in [('Orientation','COPY_ROTATION'),('Pose','COPY_TRANSFORMS'),('Position','COPY_LOCATION'),('to Closest Surface','SHRINKWRAP'),('Look At','TRACK_TO')]:add('ICE/Kinematics/Constrain/'+label,'openxsi.ice_constraint',{'kind':kind},'Blender object constraint; named target required')

class OPENXSI_OT_render_dispatch(bpy.types.Operator):
    bl_idname='openxsi.render_dispatch';bl_label='Render'
    animation:bpy.props.BoolProperty(default=False)
    all_layers:bpy.props.BoolProperty(default=False)
    @classmethod
    def poll(cls,c):return c.scene.camera is not None
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):
        return bpy.ops.render.render('INVOKE_DEFAULT',animation=self.animation,**({} if self.all_layers else {'layer':c.view_layer.name}))
    def execute(self,c):return bpy.ops.render.render(animation=self.animation,**({} if self.all_layers else {'layer':c.view_layer.name}))

class OPENXSI_OT_ice_constraint(bpy.types.Operator):
    bl_idname='openxsi.ice_constraint';bl_label='ICE Constraint — Blender Equivalent';bl_options={'REGISTER','UNDO'}
    kind:bpy.props.StringProperty(default='COPY_LOCATION')
    target:bpy.props.StringProperty(name='Target Object')
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=360)
    def draw(self,c):self.layout.prop_search(self,'target',c.scene,'objects')
    def execute(self,c):
        obj=c.object;target=c.scene.objects.get(self.target)
        if c.mode!='OBJECT' or not obj or not target or target==obj or (self.kind=='SHRINKWRAP' and target.type!='MESH'):
            self.report({'WARNING'},'Select an object and choose another valid target');return {'CANCELLED'}
        con=obj.constraints.new(self.kind);con.target=target
        if self.kind=='TRACK_TO':con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
        return {'FINISHED'}



class OPENXSI_OT_shader_node(bpy.types.Operator):
    bl_idname='openxsi.shader_node';bl_label='Add Shader Node';bl_options={'REGISTER','UNDO'}
    node_type:bpy.props.EnumProperty(items=[(s,label,'') for s,label in [('ShaderNodeBump','Bump'),('ShaderNodeDisplacement','Displacement'),('ShaderNodeLightPath','Light Path')]])
    def execute(self,c):
        if not geometry_object(c):self.report({'WARNING'},'Select a mesh or curve in Object mode');return {'CANCELLED'}
        if not c.object.active_material:bpy.ops.openxsi.render_tool(command='MATERIAL',name='Material')
        mat=c.object.active_material;mat.use_nodes=True;node=mat.node_tree.nodes.new(self.node_type);mat.node_tree.nodes.active=node
        self.report({'INFO'},'Node added; connect it in the Shader Editor')
        return {'FINISHED'}

class OPENXSI_OT_gravity_options(bpy.types.Operator):
    bl_idname='openxsi.gravity_options';bl_label='Gravity'
    @classmethod
    def description(cls,context,properties):
        return next((note for op,props,note in MAPPINGS.values() if op==cls.bl_idname and all(getattr(properties,k,None)==v for k,v in props.items())),cls.bl_label)
    def invoke(self,c,event):return c.window_manager.invoke_popup(self,width=340)
    def execute(self,c):return {'FINISHED'}
    def draw(self,c):self.layout.prop(c.scene,'use_gravity');self.layout.prop(c.scene,'gravity')

def allowed(op,props,c):
    if op=='openxsi.shader_node':return geometry_object(c)
    if op=='openxsi.geometry':return mesh_object(c)
    if op=='openxsi.ice_constraint':return bool(c.object and not c.object.library and c.mode=='OBJECT')
    if op=='openxsi.simulation':
        cmd=props.get('command')
        if cmd in {'RB_ADD','RB_REMOVE','RB_EDIT','CLOTH','SOFT_BODY','COLLISION','COLLISION_REMOVE'}:
            return mesh_object(c) and (cmd not in {'RB_REMOVE','RB_EDIT'} or bool(c.object.rigid_body))
        if cmd=='CONSTRAINT':return c.mode=='OBJECT' and len([o for o in c.selected_objects if o.type=='MESH' and o.rigid_body])==2
        return c.mode=='OBJECT'
    if op=='openxsi.render_dispatch':return c.scene.camera is not None
    if op=='openxsi.render_tool':
        cmd=props.get('command')
        if cmd in {'MATERIAL','ASSIGN','UNASSIGN','LOCAL'}:return geometry_object(c)
        if cmd=='PREVIEW':return bool(render_preview.target(c))
        return c.mode=='OBJECT'
    if op=='openxsi.image_file' and props.get('command')=='TEXTURE':return geometry_object(c)
    return True

add('Render/Modify/Materials','openxsi.material_manager',{},'Material Manager: shelf and real Blender shader editor')

CLASSES=[render_preview.RenderPreview,OPENXSI_OT_shader_node,OPENXSI_OT_gravity_options,OPENXSI_OT_render_settings,OPENXSI_OT_render_tool,OPENXSI_OT_image_file,OPENXSI_OT_simulation,OPENXSI_OT_physics_options,OPENXSI_OT_geometry,OPENXSI_OT_render_dispatch,OPENXSI_OT_ice_constraint]
OPERATORS={cls.bl_idname for cls in CLASSES}
def layer_changed(scene,c):
    if c.window and scene.openxsi_render_layer in scene.view_layers:c.window.view_layer=scene.view_layers[scene.openxsi_render_layer]
def register():
    bpy.app.handlers.render_pre.append(__import__('scn_materials').configure_lights)
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.Scene.openxsi_render_layer=bpy.props.StringProperty(update=layer_changed)
def unregister():
    if __import__('scn_materials').configure_lights in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.remove(__import__('scn_materials').configure_lights)
    del bpy.types.Scene.openxsi_render_layer
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

# Both Get Material and Get Shader Phong open the same compact inspector.
for _path,(_op,_props,_note) in list(MAPPINGS.items()):
    if _op=='openxsi.render_tool' and _props.get('command')=='MATERIAL' and _props.get('name')=='Phong':
        MAPPINGS[_path]=('openxsi.phong_material',{},'Compact Phong inspector; editable Blender shader counterpart')
