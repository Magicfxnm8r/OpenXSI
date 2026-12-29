"""Explicit Blender polygon tool equivalents and dependency-free polyhedra."""
import math
import bpy,bmesh
from mathutils import Vector

TOOLS=['Add/Edit Polygon Tool','Add Edge Tool','Add Smooth Edge Loop Tool','Add Vertex Tool','Knife Tool','Split Edge Tool','Split Polygon Tool','Weld Point Tool',
 'Bevel Components','Collapse Components','Delete Components','Disconnect Components','Dissolve Components','Dissolve and Clean Adjacent Vertices',
 'Duplicate Polygons','Duplicate Polygons Along Curve','Extrude Along Normal','Extrude Along Axis','Extrude Along Curve','Inset Polygons','Offset Polygons Contour','Apply Thickness','Apply Slice Between Two Vertices','Cap Hole',
 'Split Edges (with split control)','Subdivide Polygons/Edges','Local Subdivision Refinement','Bridge Polygons','Dice Polygons','Invert Polygons','Slice Polygons','Symmetrize Polygons','Spin Edges','Turn Polygon Internal Edges',
 'Filter Edges','Filter Points','Filter Polygons','Polygon Reduction','Quadrangulate','Triangulate','Weld Points To Target','Weld Boundary Points/Edges','Bridge Boundary Points/Edges']
IDS={label:'P%02d'%i for i,label in enumerate(TOOLS)}
NOTES={
 'Add/Edit Polygon Tool':'Blender Poly Build tool', 'Add Vertex Tool':'Add a point at the scene 3D cursor', 'Add Edge Tool':'Connect selected vertices',
 'Split Polygon Tool':'Blender Knife tool','Apply Slice Between Two Vertices':'Connect selected vertices through faces',
 'Turn Polygon Internal Edges':'Alternate triangulation; creates triangle faces',
 'Local Subdivision Refinement':'Subdivide selected components', 'Dice Polygons':'Grid subdivision of selected components',
 'Filter Edges':'Select edges by boundary, length or adjacent-face count', 'Filter Points':'Select points by boundary, position length or valence',
 'Filter Polygons':'Select polygons by boundary, area or side count',
 'Extrude Along Curve':'Translate extrusion steps along one curve; no banking',
 'Duplicate Polygons Along Curve':'Face-patch copies along one curve; no banking',
}

def curve_samples(context,name,count):
    curve=context.scene.objects.get(name)
    if not curve or curve.type!='CURVE' or len(curve.data.splines)!=1:raise ValueError('Choose one curve object containing one spline')
    data=curve.data.copy();data.bevel_depth=0;data.extrude=0;data.bevel_object=None;data.taper_object=None;data.dimensions='3D'
    temporary=bpy.data.objects.new('_OpenXSI_PathSample',data);context.scene.collection.objects.link(temporary)
    temporary.matrix_world=curve.matrix_world.copy();context.view_layer.update();evaluated=None
    try:
        evaluated=temporary.evaluated_get(context.evaluated_depsgraph_get());mesh=evaluated.to_mesh()
        points=[context.object.matrix_world.inverted() @ curve.matrix_world @ v.co for v in mesh.vertices]
        graph=[[] for _ in points]
        for edge in mesh.edges:
            a,b=edge.vertices;graph[a].append(b);graph[b].append(a)
        if len(points)<2 or any(len(n)>2 for n in graph):raise ValueError('Curve must evaluate to a single unbranched path')
        start=next((i for i,n in enumerate(graph) if len(n)==1),0);order=[start];previous=-1
        while True:
            choices=[i for i in graph[order[-1]] if i!=previous and i not in order]
            if not choices:break
            previous=order[-1];order.append(choices[0])
        if len(order)!=len(points):raise ValueError('Curve contains disconnected paths')
        path=[points[i] for i in order]
        if len(graph[start])==2:path.append(path[0])
        lengths=[0.]
        for a,b in zip(path,path[1:]):lengths.append(lengths[-1]+(b-a).length)
        if lengths[-1]<1e-8:raise ValueError('Curve has zero length')
        result=[];segment=0
        for i in range(count+1):
            distance=lengths[-1]*i/count
            while segment<len(path)-2 and lengths[segment+1]<distance:segment+=1
            span=lengths[segment+1]-lengths[segment]
            result.append(path[segment].lerp(path[segment+1],(distance-lengths[segment])/span if span else 0))
        return result
    finally:
        if evaluated:evaluated.to_mesh_clear()
        bpy.data.objects.remove(temporary,do_unlink=True);bpy.data.curves.remove(data)

class OPENXSI_OT_polygon_command(bpy.types.Operator):
    bl_idname='openxsi.polygon_command';bl_label='Polygon Mesh Tool'
    bl_options={'REGISTER','UNDO'}
    command:bpy.props.EnumProperty(items=[(IDS[label],label,NOTES.get(label,'Blender polygon modeling equivalent')) for label in TOOLS])
    amount:bpy.props.FloatProperty(name='Distance / Thickness',default=.1)
    cuts:bpy.props.IntProperty(name='Cuts / Steps',default=1,min=1,max=256)
    axis:bpy.props.EnumProperty(name='Axis',items=[(x,x,'') for x in 'XYZ'],default='Z')
    ratio:bpy.props.FloatProperty(name='Remaining Ratio',default=.5,min=.01,max=1)
    threshold:bpy.props.FloatProperty(name='Merge Distance',default=.001,min=0)
    direction:bpy.props.EnumProperty(name='Symmetry Direction',items=[(s,s.replace('_',' ').title(),'') for s in ['NEGATIVE_X','POSITIVE_X','NEGATIVE_Y','POSITIVE_Y','NEGATIVE_Z','POSITIVE_Z']],default='NEGATIVE_X')
    curve_name:bpy.props.StringProperty(name='Curve')
    criterion:bpy.props.EnumProperty(name='Match',items=[('BOUNDARY','Boundary',''),('COUNT','Count / Valence',''),('SIZE','Size at most','')])
    number:bpy.props.IntProperty(name='Count',default=4,min=0)
    @classmethod
    def poll(cls,context):return bool(context.active_object and context.active_object.type=='MESH' and context.mode in {'OBJECT','EDIT_MESH'})
    def invoke(self,context,event):
        label=TOOLS[int(self.command[1:])]
        if label in {'Add/Edit Polygon Tool','Knife Tool','Split Polygon Tool','Add Smooth Edge Loop Tool','Delete Components','Weld Point Tool','Collapse Components','Disconnect Components','Duplicate Polygons','Invert Polygons','Spin Edges','Quadrangulate','Triangulate','Dissolve Components','Dissolve and Clean Adjacent Vertices','Add Edge Tool','Apply Slice Between Two Vertices','Split Edges (with split control)','Bridge Polygons','Bridge Boundary Points/Edges','Weld Points To Target','Turn Polygon Internal Edges'}:
            return self.execute(context)
        if label=='Cap Hole':self.number=0
        return context.window_manager.invoke_props_dialog(self,width=400)
    def draw(self,context):
        label=TOOLS[int(self.command[1:])];layout=self.layout;layout.label(text=label)
        if 'Along Curve' in label:
            layout.prop_search(self,'curve_name',context.scene,'objects',text='Curve');layout.prop(self,'cuts',text='Segments / Copies')
            layout.label(text='Selected face patch; translated along path, no banking')
        elif label.startswith('Filter '):
            layout.prop(self,'criterion');layout.prop(self,'number');layout.prop(self,'amount',text='Maximum Size')
        elif label=='Polygon Reduction':layout.prop(self,'ratio')
        elif label=='Symmetrize Polygons':layout.prop(self,'direction');layout.prop(self,'threshold')
        elif label in {'Split Edge Tool','Subdivide Polygons/Edges','Local Subdivision Refinement','Dice Polygons'}:layout.prop(self,'cuts')
        elif label=='Weld Boundary Points/Edges':layout.prop(self,'threshold')
        elif label=='Add Vertex Tool':layout.label(text='Adds one point at the scene 3D cursor')
        elif label=='Cap Hole':layout.prop(self,'number',text='Maximum Sides (0 = unlimited)')
        elif label=='Bevel Components':layout.prop(self,'amount');layout.prop(self,'cuts',text='Segments')
        else:
            layout.prop(self,'amount')
            if label in {'Extrude Along Axis','Slice Polygons'}:layout.prop(self,'axis')
        if label in NOTES:layout.label(text=NOTES[label])
    def execute(self,context):
        label=TOOLS[int(self.command[1:])]
        if __import__('construction_modes').draft(context.object) and not label.startswith('Filter '):
            context.scene.openxsi_construction_mode='MODELING'
            if __import__('construction_modes').draft(context.object):
                self.report({'WARNING'},context.scene.openxsi_construction_notice);return {'CANCELLED'}
        if 'Along Curve' in label:
            try:path=curve_samples(context,self.curve_name,max(1,self.cuts))
            except ValueError as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        if context.object.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')
        bm=bmesh.from_edit_mesh(context.object.data)
        try:
            if label in {'Add/Edit Polygon Tool','Knife Tool','Split Polygon Tool','Add Smooth Edge Loop Tool'}:
                tool={'Add/Edit Polygon Tool':'builtin.poly_build','Add Smooth Edge Loop Tool':'builtin.loop_cut'}.get(label,'builtin.knife')
                result=bpy.ops.wm.tool_set_by_id(name=tool)
                active=context.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
                if 'CANCELLED' in result or not active or active.idname!=tool:raise ValueError('Tool could not be activated in this viewport')
                self.report({'INFO'},'Tool active: click in the viewport');return {'FINISHED'}
            if label=='Add Vertex Tool':
                for v in bm.verts:v.select_set(False)
                vertex=bm.verts.new(context.object.matrix_world.inverted() @ context.scene.cursor.location);vertex.select_set(True)
            elif 'Along Curve' in label:
                faces=[f for f in bm.faces if f.select]
                if not faces:raise ValueError('Select a face patch before using a curve tool')
                original=set(faces)|{e for f in faces for e in f.edges}|{v for f in faces for v in f.verts}
                for i in range(1,len(path)):
                    if label.startswith('Duplicate'):
                        result=bmesh.ops.duplicate(bm,geom=list(original))['geom'];verts=[v for v in result if isinstance(v,bmesh.types.BMVert)]
                        bmesh.ops.translate(bm,verts=verts,vec=path[i]-path[0])
                    else:
                        old_faces=list(faces);old_edges={e for f in old_faces for e in f.edges};old_verts={v for f in old_faces for v in f.verts}
                        result=bmesh.ops.extrude_face_region(bm,geom=old_faces)['geom'];verts=[v for v in result if isinstance(v,bmesh.types.BMVert)]
                        bmesh.ops.translate(bm,verts=verts,vec=path[i]-path[i-1]);faces=[f for f in result if isinstance(f,bmesh.types.BMFace)]
                        bmesh.ops.delete(bm,geom=[f for f in old_faces if f.is_valid],context='FACES_ONLY')
                        for edge in old_edges:
                            if edge.is_valid and not edge.link_faces:bm.edges.remove(edge)
                        for vertex in old_verts:
                            if vertex.is_valid and not vertex.link_edges:bm.verts.remove(vertex)
                        for face in faces:face.select_set(True)
                bm.normal_update()
            elif label.startswith('Filter '):
                kind={'Filter Points':'VERT','Filter Edges':'EDGE','Filter Polygons':'FACE'}[label]
                bpy.ops.mesh.select_mode(type=kind,action='ENABLE',use_extend=False);bpy.ops.mesh.select_all(action='DESELECT')
                elements={'VERT':bm.verts,'EDGE':bm.edges,'FACE':bm.faces}[kind]
                for element in elements:
                    boundary=element.is_boundary if kind!='FACE' else any(e.is_boundary for e in element.edges)
                    count=len(element.link_edges) if kind=='VERT' else (len(element.link_faces) if kind=='EDGE' else len(element.verts))
                    size=element.co.length if kind=='VERT' else (element.calc_length() if kind=='EDGE' else element.calc_area())
                    element.select_set(boundary if self.criterion=='BOUNDARY' else (count==self.number if self.criterion=='COUNT' else size<=self.amount))
                bm.select_flush_mode()
            elif label=='Weld Points To Target':
                vertices=[v for v in bm.verts if v.select];target=bm.select_history.active
                if len(vertices)<2 or not isinstance(target,bmesh.types.BMVert):raise ValueError('Select at least two points, with the target point active last')
                bmesh.ops.pointmerge(bm,verts=vertices,merge_co=target.co.copy())
            else:
                axis=Vector(tuple(1 if a==self.axis else 0 for a in 'XYZ'))
                operations={
                 'Add Edge Tool':('vert_connect_path',{}),'Apply Slice Between Two Vertices':('vert_connect_path',{}),
                 'Split Edge Tool':('subdivide',{'number_cuts':self.cuts}),'Weld Point Tool':('merge',{'type':'CENTER'}),
                 'Bevel Components':('bevel',{'offset':abs(self.amount),'segments':self.cuts}),
                 'Collapse Components':('edge_collapse',{}),'Delete Components':('delete',{'type':'VERT' if context.tool_settings.mesh_select_mode[0] else ('EDGE' if context.tool_settings.mesh_select_mode[1] else 'FACE')}),
                 'Disconnect Components':('split',{}),'Dissolve Components':('dissolve_mode',{}),'Dissolve and Clean Adjacent Vertices':('dissolve_mode',{'use_verts':True}),
                 'Duplicate Polygons':('duplicate',{}),'Extrude Along Normal':('extrude_region_shrink_fatten',{'TRANSFORM_OT_shrink_fatten':{'value':self.amount}}),
                 'Extrude Along Axis':('extrude_region_move',{'TRANSFORM_OT_translate':{'value':tuple(axis*self.amount),'orient_type':'LOCAL'}}),
                 'Inset Polygons':('inset',{'thickness':abs(self.amount)}),'Offset Polygons Contour':('inset',{'thickness':abs(self.amount),'use_outset':True}),
                 'Apply Thickness':('solidify',{'thickness':self.amount}),'Cap Hole':('fill_holes',{'sides':self.number}),
                 'Split Edges (with split control)':('edge_split',{}),
                 'Subdivide Polygons/Edges':('subdivide',{'number_cuts':self.cuts}), 'Local Subdivision Refinement':('subdivide',{'number_cuts':self.cuts}),
                 'Dice Polygons':('subdivide',{'number_cuts':self.cuts}),'Bridge Polygons':('bridge_edge_loops',{}),'Bridge Boundary Points/Edges':('bridge_edge_loops',{}),
                 'Invert Polygons':('flip_normals',{}),'Slice Polygons':('bisect',{'plane_co':tuple(axis*self.amount),'plane_no':tuple(axis)}),
                 'Symmetrize Polygons':('symmetrize',{'direction':self.direction,'threshold':self.threshold}),
                 'Spin Edges':('edge_rotate',{}),'Turn Polygon Internal Edges':('quads_convert_to_tris',{'quad_method':'FIXED_ALTERNATE'}),
                 'Polygon Reduction':('decimate',{'ratio':self.ratio}),'Quadrangulate':('tris_convert_to_quads',{}),'Triangulate':('quads_convert_to_tris',{}),
                 'Weld Boundary Points/Edges':('remove_doubles',{'threshold':self.threshold})}
                if label=='Polygon Reduction':bpy.ops.mesh.quads_convert_to_tris()
                if label=='Bridge Polygons':
                    selected_faces=[f for f in bm.faces if f.select]
                    if len(selected_faces)==2 and not set(selected_faces[0].verts)&set(selected_faces[1].verts):
                        edges={e for f in selected_faces for e in f.edges}
                        bmesh.ops.delete(bm,geom=selected_faces,context='FACES_ONLY')
                        for e in bm.edges:e.select_set(e in edges)
                        bmesh.update_edit_mesh(context.object.data)
                op,props=operations[label];result=getattr(bpy.ops.mesh,op)(**props)
                if 'CANCELLED' in result:return {'CANCELLED'}
                return {'FINISHED'}
            bmesh.update_edit_mesh(context.object.data,loop_triangles=True,destructive=True)
            return {'FINISHED'}
        except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

class OPENXSI_OT_polygon_boolean(bpy.types.Operator):
    bl_idname='openxsi.polygon_boolean';bl_label='Polygon Boolean';bl_options={'REGISTER','UNDO'}
    operation:bpy.props.EnumProperty(items=[(x,x.title(),'') for x in ['UNION','INTERSECT','DIFFERENCE']])
    @classmethod
    def poll(cls,context):return bool(context.active_object and context.active_object.type=='MESH' and context.mode in {'OBJECT','EDIT_MESH'})
    def execute(self,context):
        obj=context.active_object
        others=[o for o in context.selected_objects if o!=obj and o.type=='MESH']
        if context.mode!='OBJECT' or not others:
            self.report({'WARNING'},'In Object mode select at least two meshes; the active mesh is modified')
            return {'CANCELLED'}
        created=[]
        try:
            for other in others:
                modifier=obj.modifiers.new('OpenXSI '+self.operation.title(),'BOOLEAN');created.append(modifier)
                modifier.operation=self.operation;modifier.object=other;modifier.solver='EXACT'
        except Exception as error:
            for modifier in created:obj.modifiers.remove(modifier)
            self.report({'WARNING'},str(error));return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_OT_create_boolean(bpy.types.Operator):
    bl_idname='openxsi.create_boolean';bl_label='Create Boolean';bl_options={'REGISTER','UNDO'}
    operation:bpy.props.EnumProperty(name='Operation',items=[('UNION','Union',''),('INTERSECT','Intersection',''),('DIFFERENCE','Difference','First minus second')])
    first:bpy.props.StringProperty(name='First Mesh')
    second:bpy.props.StringProperty(name='Second Mesh')
    hide_inputs:bpy.props.BoolProperty(name='Hide Inputs in Viewports',default=True)
    @classmethod
    def poll(cls,context):return context.mode=='OBJECT'
    def invoke(self,context,event):
        selected=[o for o in context.selected_objects if o.type=='MESH']
        if len(selected)==2:
            # Blender does not expose historical selection order. Always show operands.
            self.first=context.active_object.name if context.active_object in selected else selected[0].name
            self.second=next(o.name for o in selected if o.name!=self.first)
        return context.window_manager.invoke_props_dialog(self,width=360)
    def draw(self,context):
        self.layout.prop(self,'operation')
        self.layout.prop_search(self,'first',context.scene,'objects')
        self.layout.prop_search(self,'second',context.scene,'objects')
        self.layout.label(text='Difference subtracts Second Mesh from First Mesh')
        self.layout.prop(self,'hide_inputs')
        self.layout.label(text='New result; first mesh captured at creation')
        self.layout.label(text='Inputs remain available in Explorer')
    def execute(self,context):
        a=context.scene.objects.get(self.first);b=context.scene.objects.get(self.second)
        if context.mode!='OBJECT' or not a or not b or a==b or any(o.type!='MESH' for o in (a,b)):
            self.report({'WARNING'},'Choose two different polygon meshes in Object mode');return {'CANCELLED'}
        if any(not o.data.polygons for o in (a,b)) or any(abs(o.matrix_world.determinant())<1e-10 for o in (a,b)):
            self.report({'WARNING'},'Operands need polygons and nonzero scale');return {'CANCELLED'}
        mesh=None;result=None
        try:
            evaluated=a.evaluated_get(context.evaluated_depsgraph_get())
            mesh=bpy.data.meshes.new_from_object(evaluated,depsgraph=context.evaluated_depsgraph_get())
            mesh.materials.clear()
            for polygon in mesh.polygons:polygon.material_index=0
            result=bpy.data.objects.new('Boolean_'+self.operation.title(),mesh)
            context.collection.objects.link(result);result.matrix_world=a.matrix_world.copy()
            mod=result.modifiers.new('Boolean '+self.operation.title(),'BOOLEAN')
            mod.operation=self.operation;mod.solver='EXACT';mod.object=b
            result['openxsi_boolean_first']=a.name;result['openxsi_boolean_second']=b.name
            result['openxsi_boolean_base_snapshot']=True
        except Exception as error:
            if result:bpy.data.objects.remove(result,do_unlink=True)
            if mesh and not mesh.users:bpy.data.meshes.remove(mesh)
            self.report({'WARNING'},str(error));return {'CANCELLED'}
        for o in list(context.selected_objects):o.select_set(False)
        if self.hide_inputs:
            a.hide_set(True);b.hide_set(True)
        result.select_set(True);context.view_layer.objects.active=result
        return {'FINISHED'}


def hull(points):
    bm=bmesh.new()
    try:
        for p in points:bm.verts.new(p)
        bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
        bm.normal_update()
        bmesh.ops.dissolve_limit(bm,angle_limit=1e-3,verts=list(bm.verts),edges=list(bm.edges),use_dissolve_boundaries=False)
        bm.verts.ensure_lookup_table();bm.verts.index_update()
        return [v.co.copy() for v in bm.verts],[[v.index for v in f.verts] for f in bm.faces]
    finally:bm.free()

def solid_geometry(kind):
    phi=(1+math.sqrt(5))/2
    ico=[Vector(p) for a in (-1,1) for b in (-phi,phi) for p in [(0,a,b),(a,b,0),(b,0,a)]]
    vertices,faces=hull(ico)
    if kind=='ICOSAHEDRON':return vertices,faces
    if kind=='TETRAHEDRON':return hull([(1,1,1),(1,-1,-1),(-1,1,-1),(-1,-1,1)])
    if kind=='OCTAHEDRON':return hull([(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)])
    centers=[sum((vertices[i] for i in f),Vector())/len(f) for f in faces]
    if kind=='DODECAHEDRON':return hull(centers)
    edges={tuple(sorted((f[i],f[(i+1)%len(f)]))) for f in faces for i in range(len(f))}
    if kind=='SOCCER':return hull([(2*vertices[a]+vertices[b])/3 for a,b in edges for a,b in [(a,b),(b,a)]])
    a,b=next(iter(edges));adjacent=[i for i,f in enumerate(faces) if a in f and b in f]
    factor=(vertices[a]-vertices[b]).length/(centers[adjacent[0]]-centers[adjacent[1]]).length
    return hull([vertices[i]+factor*center for f,center in zip(faces,centers) for i in f])

class OPENXSI_OT_polyhedron(bpy.types.Operator):
    bl_idname='openxsi.polyhedron';bl_label='Create Polyhedron';bl_options={'REGISTER','UNDO'}
    kind:bpy.props.EnumProperty(items=[(x,x.title(),'') for x in ['TETRAHEDRON','OCTAHEDRON','ICOSAHEDRON','DODECAHEDRON','RHOMBICOSIDODECAHEDRON','SOCCER']])
    radius:bpy.props.FloatProperty(name='Radius',default=1,min=.0001)
    def invoke(self,context,event):return context.window_manager.invoke_props_dialog(self,width=320)
    def execute(self,context):
        if context.object and context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        points,faces=solid_geometry(self.kind);radius=max(p.length for p in points)
        mesh=bpy.data.meshes.new(self.kind.title());mesh.from_pydata([tuple(p*self.radius/radius) for p in points],[],faces);mesh.update()
        obj=bpy.data.objects.new(self.kind.title(),mesh);context.collection.objects.link(obj);obj.location=context.scene.cursor.location
        for other in context.selected_objects:other.select_set(False)
        obj.select_set(True);context.view_layer.objects.active=obj;return {'FINISHED'}

CLASSES=[OPENXSI_OT_polygon_command,OPENXSI_OT_polygon_boolean,OPENXSI_OT_create_boolean,OPENXSI_OT_polyhedron]
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
