"""Explicit modeling counterparts, with context checks and comparison notes.

NURBS compatibility and third-party formats are never claimed by these mappings.
"""
import bpy,bmesh,math,json
from mathutils import Vector,Matrix
from pathlib import Path

ROOT=Path(__file__).resolve().parent
RECIPES={}
def add(path,kind,note,**kw):RECIPES[path]=dict(path=path,kind=kind,note=note,**kw)

for label,preset in [('Ambient Occlusion','AO'),('Toon Host','TOON'),('Toon Paint','TOON'),('Toon Paint Ambient','AMBIENT'),('Toon Paint and Host','TOON'),('Toon Paint Highlight','HIGHLIGHT'),('Toon Paint Rimlight','RIM'),('Toon Paint Rounded','TOON')]:
    add('Material/'+label,'MATERIAL','Blender node material; illumination and compositing differ from the native mental ray shader.',preset=preset)
add('Material/More...','SHADER_EDITOR','Open Blender Shader Editor; not the XSI shader browser.')
for label,style in [('Curves','CURVE'),('Planar Mesh','PLANAR'),('Solid Mesh','SOLID')]:add('Model/Create/Text/'+label,'TEXT_MESH','Create Blender font text and convert to polygon mesh; native text tessellation differs.',style=style)
RECIPES['Model/Create/Text/Curves']['note']='Create editable Blender curve outlines from font text; native text fonts, tessellation and history differ.'
add('Model/Get/Primitive/Annotation','ANNOTATION','Editable Blender text object at the cursor; not the native XSI annotation property.')
add('Model/Get/Primitive/Camera/Stereo','STEREO','Create a Blender camera configured for stereo multiview; native stereo rig controls differ.')
add('Model/Get/Primitive/Light/Light Box','LIGHT_BOX','Create six inward-facing Blender area lights around the cursor; not the native light-box rig.')
add('Model/Get/Primitive/Light/Associate Light','LIGHT_LINK','Set a Blender light-link receiver collection from selected geometry; differs from XSI light association.')
for label,action in [('2D Chain','CHAIN'),('3D Chain','CHAIN'),('Draw Bones','DRAW'),('SI|3D Skeleton Drawing','DRAW'),('Add Bone to Chain','ADD'),('Align Root to First Bone','ALIGN'),('Align Root to First Bone When Drawing','ALIGN_SETTING'),('Apply Skeleton Pose','POSE_APPLY'),('Break Chain at Bone','BREAK'),('Chain Preferred Axis','AXIS'),('Chain Up-Vector','UP'),('Create Chain from Curve','FROM_CURVE'),('Create Control Splines','CONTROLS'),('Create Spine','CHAIN'),('Create Tail','CHAIN'),('Duplicate Symmetry','SYMMETRY'),('Inspect Chain Properties...','INSPECT'),('Key All Bone Rotations','KEY'),('Move Joint/Branch','MOVE'),('Remove Neutral Pose','NEUTRAL_REMOVE'),('Reset Bone to Preferred Rotation','RESET'),('Set Maximum Rotation Limit','LIMIT_MAX'),('Set Minimum Rotation Limit','LIMIT_MIN'),('Set Neutral Pose','NEUTRAL_SET'),('Store Skeleton Pose','POSE_STORE')]:
    add('Model/Create/Skeleton/'+label,'SKELETON','Blender armature workflow; XSI chain solver, effectors and SI|3D drawing semantics differ.',action=action)
for label,action in [('Blend','BRIDGE'),('Extract Segment','EXTRACT'),('Fit on Curve','FIT'),('Merge','MERGE'),('Sketch','DRAW')]:
    add('Model/Create/Curve/'+label,'CURVE','Blender spline workflow; native knot and continuity semantics differ.',action=action)
for label,action in [('Reparameterize','UNIFORM'),('Set Knots Multiplicity','MULTIPLICITY'),('Shift U','SHIFT')]:
    add('Model/Modify/Curve/'+label,'CURVE','Blender NURBS/spline edit; no native XSI knot-vector equivalence is claimed.',action=action)
for root in ['Model/Create/Poly. Mesh','Model/Create/Surf. Mesh']:
    for label,action in [('Extrusion Along Axis','EXTRUDE'),('Extrusion Along Curve','SWEEP'),('Revolution Around Axis','REVOLVE'),('Loft','LOFT'),('Extrusion - 2 Profiles','LOFT'),('Merge','MERGE')]:
        add(root+'/'+label,'CONSTRUCTION','Polygon construction from sampled Blender curves; source curves are retained. This produces polygon geometry, not an XSI NURBS surface.',action=action)
for label,modifier in [('by Cage','MESH_DEFORM'),('by Surface','SURFACE_DEFORM'),('by Spine','CURVE')]:
    add('Model/Modify/Deform/'+label,'DEFORM','Blender deform modifier with selected target; Mesh/Surface Deform are bound in the current rest pose.',modifier=modifier)
add('Model/Modify/Deform/Fold','DEFORM','Blender Simple Deform bend; not the XSI fold operator.',modifier='SIMPLE_DEFORM')
add('Model/Modify/Deform/Shape Jitter','JITTER','Seeded displacement of selected Blender mesh vertices; not the native ICE compound.')
for label,action in [('Auto','AUTO'),('User','USER'),('Copy','COPY'),('Paste','PASTE'),('Settings...','INSPECT')]:
    add('Model/Modify/Component/Set User Normals/'+label,'NORMALS','Blender custom corner normals; copied normals require identical corner topology.',action=action)
add('Model/Modify/Component/Tweak User Normals Tool','NORMALS','Use Blender custom-normal rotation on selected edit-mesh normals.',action='ROTATE')
add('Model/Modify/Component/View Plane Pivot Transform Tool','VIEW_PIVOT','Activate Blender move with View orientation and 3D Cursor pivot; native pivot interaction differs.')
add('Model/Modify/Component/Relative Mode','RELATIVE','Toggle zero-based translation offsets in the OpenXSI component-position fields. Native rotate/scale relative modes are not reproduced.')
for label in ['Attach/Detach Volume Deform','Inspect Volume Deform...','Volume Deform Setup...']:
    add('Model/Modify/Component/'+label,'VOLUME','Blender lattice deformation of the active object, not an XSI component-volume operator.',action='INSPECT' if label.startswith('Inspect') or label.startswith('Volume') else 'TOGGLE')
add('Model/Modify/Deform/Cluster Center','HOOK','Create a Blender Hook and control null for selected vertices; not an XSI cluster-center property.')
for label in ['Cone','Cube','Disc']:
    add('Model/Get/Primitive/Surface/'+label,'SURFACE_PRIMITIVE','Editable Blender NURBS surface patches; axes, topology and seams differ from native XSI primitives.',shape=label.upper())
for label,action in [('Open/Close','CYCLIC'),('Insert Knot Curve','SUBDIVIDE'),('Remove Knot','DELETE'),('Reparameterize','UNIFORM'),('Swap UV','SWAP'),('Shift UV','SHIFT')]:
    add('Model/Modify/Surf. Mesh/'+label,'SURFACE_EDIT','Blender NURBS control-grid operation; knot placement, shape preservation and trimming semantics differ from XSI.',action=action)
add('Model/Create/Surf. Mesh/Assemble','SURFACE_ASSEMBLE','Join Blender surface objects as separate editable NURBS patches; no edge welding or continuity solving.')
# The Surface Merge path should retain editable surface data rather than return a polygon conversion.
RECIPES['Model/Create/Surf. Mesh/Merge']=dict(path='Model/Create/Surf. Mesh/Merge',kind='SURFACE_ASSEMBLE',note='Join Blender surface patches into one editable surface object; native boundary merging is not reproduced.')
add('Model/Modify/Deform/by Volume','VOLUME','Create/toggle a Blender lattice deformer for the active object; native volume-deform evaluation differs.',action='TOGGLE')
for label,action in [('Symmetry Map','SYMMETRY'),('Tangent','TANGENT'),('Binormal','BINORMAL'),('TextProp','TEXT'),('Polygon Cluster Visibility','FACE_HIDE'),('Override','OVERRIDE'),('Delete Override','OVERRIDE_DELETE'),('GATOR','TRANSFER'),('Ultimapper','BAKE')]:
    add('Property/'+label,'PROPERTY','Explicit Blender data operation; native XSI property schema and operator history are not reproduced.',action=action)
for label in ['New Model']:
    add('Model/Create/Model/'+label,'MODEL','Create a Blender collection containing selected objects; not an XSI model namespace.')

NATIVE_MODELS={'Body - Man':'Man.emdl','Body - Woman':'Woman.emdl','Character - Man':'Man_Character.emdl','Face - Man':'Man_Face.emdl','Face - Woman':'Woman_Face.emdl',
 'Mesh - Bull':'Bull.emdl','Mesh - Car':'Car.emdl','Mesh - Fish':'Fish.emdl','Mesh - Horse':'Horse.emdl','Mesh - Lizard':'Lizard.emdl','Mesh - Male':'Male.emdl','Mesh - T_rex':'Trex.emdl',
 'Biped - Box':'Biped_Box.emdl','Biped - Rig':'Biped_Rig.emdl','Biped - SI|3D Skeleton':'Biped_XSISkeleton.emdl','Biped - Skeleton':'Biped_Skeleton.emdl','Quadruped - Rig':'Quadruped_Rig.emdl',
 'Skeleton - Man - Basic':'ManSkeleton_Basic.emdl','Skeleton - Man - Complete':'ManSkeleton_Complete.emdl','Skeleton - Woman - Basic':'WomanSkeleton_Basic.emdl','Skeleton - Woman - Complete':'WomanSkeleton_Complete.emdl'}
# Geometry-bearing presets only. Rig-only sample models remain native-only.
for label in ['Body - Man','Body - Woman','Character - Man','Face - Man','Face - Woman','Mesh - Bull','Mesh - Car','Mesh - Fish','Mesh - Horse','Mesh - Lizard','Mesh - Male','Mesh - T_rex','Biped - Box']:
    add('Model/Get/Primitive/Model/'+label,'NATIVE_ASSET','Import polygon geometry evaluated by installed Softimage, with Y-up converted to Blender Z-up. Rigging, UVs, shaders, animation and native operator history are not converted.',asset=NATIVE_MODELS[label])

# Keep limited counterparts explicit in tooltips and the release's operation table.
for _label in ['2D Chain','3D Chain','Create Spine','Create Tail']:
    RECIPES['Model/Create/Skeleton/'+_label]['note']='Create a straight editable Blender bone chain. Native planar drawing, spine/tail rigs, effectors and XSI solvers are not reconstructed.'
for _label,_note in {
 'Chain Preferred Axis':'Reset selected Blender edit-bone rolls to zero; this is not the native IK preferred-axis setting.',
 'Align Root to First Bone':'Align root-bone roll toward its first child in Blender; independent XSI chain-root transforms differ.',
 'Align Root to First Bone When Drawing':'Toggle aligned root-null creation for new OpenXSI chains; Blender interactive Extrude drawing does not use this setting.',
 'Set Neutral Pose':'Write a Blender rest pose for selected bones, retaining the original rest coordinates for restoration; not XSI neutral transforms.',
 'Remove Neutral Pose':'Restore original rest coordinates saved by OpenXSI Set Neutral Pose; does not decode an XSI neutral pose.',
 'Reset Bone to Preferred Rotation':'Zero selected Blender pose-bone rotations; native preferred rotations are not imported.'}.items():RECIPES['Model/Create/Skeleton/'+_label]['note']=_note
for _label,_note in {
 'GATOR':'Add a Blender Data Transfer modifier for custom normals only; UVs, weights, shapes and XSI GATOR matching are not transferred.',
 'Ultimapper':'Open Blender bake settings. Does not launch a bake or reconstruct XSI Ultimapper.',
 'Polygon Cluster Visibility':'Hide selected edit-mesh faces in Blender; native polygon-cluster visibility properties differ.',
 'Override':'Store and temporarily override Blender object color, display type and render visibility; not an XSI parameter override set.',
 'Delete Override':'Restore the display properties stored by OpenXSI Override; not native XSI override removal.'}.items():RECIPES['Property/'+_label]['note']=_note

NORMAL_CLIPBOARD=None
ACTIVE_NATIVE_JOB=None
NATIVE_BIN=Path('C:/Program Files/Autodesk/Softimage 2015 SP2/Application/bin/XSIBATCH.exe')
NATIVE_ASSET_ROOT=Path('C:/Program Files/Autodesk/Softimage 2015 SP2/Data/XSI_SAMPLES/Models')

for _family in ['Poly. Mesh','Surf. Mesh']:
    add('Model/Create/'+_family+'/Four-Sided','ADVANCED','Create a sampled polygon Coons patch from four connected open curves. Active curve is the first boundary; remaining boundaries are matched by endpoints. Sources retained. Surface route also outputs a mesh, without native NURBS history.',action='FOUR')
add('Model/Create/Poly. Mesh/Blend','ADVANCED','Bridge two mesh objects, each with one closed boundary loop and matching vertex counts (up to 512), within the chosen maximum gap. Sources retained; no native attribute transfer or history.',action='BLEND')
add('Model/Create/Poly. Mesh/Polygonizer','ADVANCED','Voxel-remesh selected closed manifold meshes into a new polygon object. Distance is voxel size; no point-cloud/null/curve isofields, animation cache or native field controls.',action='VOXEL')

def editable(o):return bool(o and o.library is None and (not o.data or o.data.library is None))
def checked(r,c):
    if r['kind']=='RELATIVE':return bool(c.scene.get('openxsi_relative_component_mode',False))
    if r['kind']=='VOLUME' and r['action']=='TOGGLE':return bool(c.object and any(m.type=='LATTICE' and m.name=='OpenXSI Volume Deform' for m in c.object.modifiers))
    if r['kind']=='SKELETON' and r['action']=='ALIGN_SETTING':return bool(c.scene.get('openxsi_align_chain_root',False))
    return False
def meshes(c):return [o for o in c.selected_objects if o.type=='MESH' and editable(o)]
def curves(c):return [o for o in c.selected_objects if o.type in {'CURVE','SURFACE'} and editable(o)]
def profiles(c):return [o for o in curves(c) if o.type=='CURVE' and len(o.data.splines)==1 and o.data.dimensions=='3D' and o.data.bevel_depth==0 and o.data.extrude==0]
def arm(c):return c.object if c.object and c.object.type=='ARMATURE' and editable(c.object) else None

def available(r,c):
    k=r['kind'];o=c.object;obj=c.mode=='OBJECT'
    if k=='ADVANCED':
        import modeling_surfaces
        return modeling_surfaces.available(r,c)
    if k=='NATIVE_ASSET':return obj and ACTIVE_NATIVE_JOB is None and NATIVE_BIN.exists() and (NATIVE_ASSET_ROOT/r['asset']).exists()
    if k in {'ANNOTATION','TEXT_MESH','STEREO','LIGHT_BOX','MODEL','SURFACE_PRIMITIVE'}:return obj
    if k=='VOLUME':return bool(obj and o and o.type=='MESH' and editable(o))
    if k=='HOOK':return bool(o and o.type=='MESH' and editable(o) and c.mode in {'OBJECT','EDIT_MESH'})
    if k=='SURFACE_ASSEMBLE':return obj and bool(o and o.type=='SURFACE' and len([x for x in c.selected_objects if x.type=='SURFACE' and editable(x)])>=2)
    if k=='SURFACE_EDIT':
        if not (o and o.type=='SURFACE' and editable(o)):return False
        if r['action'] in {'CYCLIC','SUBDIVIDE','DELETE'}:return c.mode=='EDIT_SURFACE'
        if r['action']=='SWAP':return obj and all(s.point_count_u==s.point_count_v for s in o.data.splines)
        if r['action']=='SHIFT':return obj and all(s.use_cyclic_u for s in o.data.splines)
        return obj
    if k=='MATERIAL':return obj and bool(meshes(c) or curves(c))
    if k=='SHADER_EDITOR':return bool(c.area and c.area.type=='VIEW_3D')
    if k=='LIGHT_LINK':return obj and bool(o and o.type=='LIGHT' and any(x.type=='MESH' for x in c.selected_objects))
    if k=='SKELETON':
        a=r['action']
        if a in {'CHAIN','DRAW','ALIGN_SETTING'}:return obj or (a=='DRAW' and c.mode=='EDIT_ARMATURE')
        if a=='FROM_CURVE':return obj and bool(o and o.type=='CURVE')
        return bool(arm(c) and (c.mode=='EDIT_ARMATURE' if a in {'ADD','BREAK','MOVE','ALIGN','AXIS'} else c.mode in {'OBJECT','POSE'}) and
                    (a in {'INSPECT','KEY'} or selected_bones(c)) and (a!='NEUTRAL_REMOVE' or 'openxsi_original_rest_pose' in c.object) and (a!='POSE_APPLY' or 'openxsi_stored_pose' in c.object))
    if k=='CURVE':
        a=r['action']
        if a=='DRAW':return bool(o and o.type=='CURVE' and c.mode=='EDIT_CURVE')
        if a in {'UNIFORM','MULTIPLICITY'} and not (o and o.type in {'CURVE','SURFACE'} and any(s.type=='NURBS' for s in o.data.splines)):return False
        if a=='SHIFT' and not (o and o.type=='CURVE' and all(s.type=='POLY' and s.use_cyclic_u for s in o.data.splines)):return False
        return bool(o and o.type in {'CURVE','SURFACE'} and editable(o) and (c.mode=='OBJECT' if a in {'MERGE','FIT'} else c.mode=='EDIT_CURVE') and (a!='MERGE' or len(curves(c))>=2))
    if k=='CONSTRUCTION':
        if not obj:return False
        if r['action']=='MERGE':return len(meshes(c)+[o for o in curves(c) if o.type=='SURFACE'])>=2
        return bool(profiles(c)) and c.object in profiles(c) and (len(profiles(c))>=2 if r['action'] in {'LOFT','SWEEP'} else True)
    if k=='DEFORM':
        target_type={'MESH_DEFORM':'MESH','SURFACE_DEFORM':'MESH','CURVE':'CURVE'}.get(r['modifier'])
        return obj and bool(o and o.type=='MESH' and editable(o)) and (not target_type or any(x!=o and x.type==target_type for x in c.selected_objects))
    if k=='JITTER':return bool(o and o.type=='MESH' and editable(o) and c.mode in {'OBJECT','EDIT_MESH'})
    if k=='NORMALS':
        return bool(o and o.type=='MESH' and editable(o) and (c.mode=='EDIT_MESH' if r['action']=='ROTATE' else c.mode in {'OBJECT','EDIT_MESH'} if r['action']=='INSPECT' else obj) and (r['action']!='PASTE' or NORMAL_CLIPBOARD is not None))
    if k=='VIEW_PIVOT':return bool(c.area and c.area.type=='VIEW_3D')
    if k=='RELATIVE':return bool(c.area and c.area.type=='VIEW_3D' and c.mode=='EDIT_MESH')
    if k=='PROPERTY':
        a=r['action']
        if a=='BAKE':return obj and bool(meshes(c))
        if a=='FACE_HIDE':return bool(o and o.type=='MESH' and c.mode=='EDIT_MESH')
        if a=='TRANSFER':return obj and bool(o and o.type=='MESH' and len(meshes(c))>=2)
        return bool(o and editable(o) and obj and (a in {'TEXT','OVERRIDE','OVERRIDE_DELETE'} or o.type=='MESH'))
    return False

def selected_bones(c):
    o=arm(c)
    if c.mode=='EDIT_ARMATURE':return [b for b in o.data.edit_bones if b.select]
    return [b for b in o.pose.bones if b.select]

def sample_curve(o,count=24):
    """Evaluate Bezier and polyline segments; NURBS uses evaluated mesh wire positions."""
    spline=o.data.splines[0]
    if spline.type=='BEZIER':
        from mathutils.geometry import interpolate_bezier
        points=[];controls=spline.bezier_points
        pairs=list(zip(controls,controls[1:]))
        if spline.use_cyclic_u:pairs.append((controls[-1],controls[0]))
        for a,b in pairs:points.extend(interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,max(2,count//max(1,len(pairs))))[:-1])
        points.append(controls[0].co.copy() if spline.use_cyclic_u else controls[-1].co.copy())
    elif spline.type=='POLY':points=[p.co.xyz for p in spline.points]
    else:
        evaluated=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.to_mesh()
        points=[v.co.copy() for v in mesh.vertices];evaluated.to_mesh_clear()
    if len(points)<2:raise ValueError('Select a curve with at least two evaluated points')
    if spline.use_cyclic_u and (points[0]-points[-1]).length>1e-8:points.append(points[0].copy())
    points=[o.matrix_world@p for p in points]
    distances=[0.0]
    for a,b in zip(points,points[1:]):distances.append(distances[-1]+(b-a).length)
    if distances[-1]<1e-8:raise ValueError('Curve has zero length')
    result=[];segment=0
    for i in range(count):
        d=distances[-1]*i/(count-1)
        while segment<len(points)-2 and distances[segment+1]<d:segment+=1
        factor=(d-distances[segment])/max(1e-12,distances[segment+1]-distances[segment])
        result.append(points[segment].lerp(points[segment+1],factor))
    return result

def new_mesh(c,name,vertices,faces):
    data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
    o=bpy.data.objects.new(name,data);c.collection.objects.link(o)
    for other in c.selected_objects:other.select_set(False)
    o.select_set(True);c.view_layer.objects.active=o
    return o

def construction(r,c,steps=24,distance=2,axis='Z'):
    action=r['action'];sources=profiles(c)
    if action=='MERGE':
        sources=meshes(c)+[o for o in curves(c) if o.type=='SURFACE']
        vertices=[];faces=[]
        for source in sources:
            evaluated=source.evaluated_get(c.evaluated_depsgraph_get());mesh=evaluated.to_mesh();offset=len(vertices)
            vertices.extend([source.matrix_world@v.co for v in mesh.vertices]);faces.extend([[offset+i for i in p.vertices] for p in mesh.polygons]);evaluated.to_mesh_clear()
        return __import__('modeling_workbench').record_sources(new_mesh(c,'Merged Mesh',vertices,faces),sources)
    sources.sort(key=lambda o:o.name);profile=sample_curve(c.object if c.object in sources else sources[0],steps)
    rows=[]
    if action=='EXTRUDE':
        if abs(distance)<1e-8:raise ValueError('Extrusion distance must be nonzero')
        offset=Vector((0,0,0));offset['XYZ'.index(axis)]=distance;rows=[profile,[p+offset for p in profile]]
    elif action=='REVOLVE':
        origin=c.scene.cursor.location
        for i in range(steps+1):rows.append([origin+Matrix.Rotation(i*math.tau/steps,4,axis)@(p-origin) for p in profile])
    elif action=='LOFT':rows=[sample_curve(o,steps) for o in sources]
    elif action=='SWEEP':
        path=next(o for o in sources if o!=c.object);pathpoints=sample_curve(path,steps);origin=sum(profile,Vector())/len(profile)
        for i,p in enumerate(pathpoints):
            tangent=(pathpoints[min(i+1,len(pathpoints)-1)]-pathpoints[max(0,i-1)]).normalized()
            rotation=Vector((0,0,1)).rotation_difference(tangent)
            rows.append([p+rotation@(q-origin) for q in profile])
    closed=all(o.data.splines[0].use_cyclic_u for o in sources) if action=='LOFT' else c.object.data.splines[0].use_cyclic_u
    if closed:rows=[row[:-1] for row in rows]
    if action=='REVOLVE':rows=rows[:-1]
    width=len(rows[0]);vertices=[p for row in rows for p in row];faces=[]
    for j in range(len(rows) if action=='REVOLVE' else len(rows)-1):
        nxt=(j+1)%len(rows)
        for i in range(width if closed else width-1):
            ii=(i+1)%width;faces.append((j*width+i,j*width+ii,nxt*width+ii,nxt*width+i))
    return __import__('modeling_workbench').record_sources(new_mesh(c,'OpenXSI '+action,vertices,faces),sources)

def material(c,preset):
    m=bpy.data.materials.new('OpenXSI '+preset);tree=m.node_tree
    if tree is None:m.use_nodes=True;tree=m.node_tree
    tree.nodes.clear();output=tree.nodes.new('ShaderNodeOutputMaterial')
    if preset=='AO':
        ao=tree.nodes.new('ShaderNodeAmbientOcclusion');shader=tree.nodes.new('ShaderNodeBsdfDiffuse');tree.links.new(ao.outputs['Color'],shader.inputs['Color'])
    elif preset=='RIM':
        weight=tree.nodes.new('ShaderNodeLayerWeight');ramp=tree.nodes.new('ShaderNodeValToRGB');shader=tree.nodes.new('ShaderNodeEmission');tree.links.new(weight.outputs['Facing'],ramp.inputs['Fac']);tree.links.new(ramp.outputs['Color'],shader.inputs['Color'])
    elif preset=='AMBIENT':shader=tree.nodes.new('ShaderNodeEmission')
    elif preset=='HIGHLIGHT':shader=tree.nodes.new('ShaderNodeBsdfGlossy')
    elif c.scene.render.engine=='BLENDER_EEVEE':
        diffuse=tree.nodes.new('ShaderNodeBsdfDiffuse');rgb=tree.nodes.new('ShaderNodeShaderToRGB');ramp=tree.nodes.new('ShaderNodeValToRGB');ramp.color_ramp.interpolation='CONSTANT'
        ramp.color_ramp.elements[0].position=.35;ramp.color_ramp.elements[0].color=(.05,.05,.05,1)
        ramp.color_ramp.elements[1].position=.65;shader=tree.nodes.new('ShaderNodeEmission')
        tree.links.new(diffuse.outputs[0],rgb.inputs[0]);tree.links.new(rgb.outputs['Color'],ramp.inputs['Fac']);tree.links.new(ramp.outputs['Color'],shader.inputs['Color'])
    else:shader=tree.nodes.new('ShaderNodeBsdfToon')
    tree.links.new(shader.outputs[0],output.inputs['Surface'])
    for o in meshes(c)+curves(c):o.data.materials.append(m);o.active_material_index=len(o.data.materials)-1
    return m

def native_job(r,c):
    """A native process evaluates geometry; never attach to the user's open XSI scene."""
    global ACTIVE_NATIVE_JOB
    import subprocess,uuid,os
    folder=ROOT/'profile'/'native-model-cache';folder.mkdir(parents=True,exist_ok=True)
    stem=uuid.uuid4().hex;jobfile=folder/(stem+'.job.json');output=folder/(stem+'.result.json');log=folder/(stem+'.log')
    jobfile.write_text(json.dumps({'source':str(NATIVE_ASSET_ROOT/r['asset']),'output':str(output)}))
    env=os.environ.copy();env['OPENXSI_NATIVE_JOB']=str(jobfile)
    stream=log.open('w');process=subprocess.Popen([str(NATIVE_BIN),'-processing','-script',str(ROOT/'native_model_export.py'),'-lang','Python','-continue'],stdout=stream,stderr=subprocess.STDOUT,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    ACTIVE_NATIVE_JOB=dict(process=process,stream=stream,output=output,log=log,scene=c.scene,started=__import__('time').monotonic())
    return ACTIVE_NATIVE_JOB

def import_native_result(c,result):
    if not result.get('passed') or not result.get('objects'):raise ValueError(result.get('error','Native export returned no polygon objects'))
    objects=[]
    try:
        for item in result['objects']:
            if not item.get('vertices') or not item.get('faces'):continue
            vertices=[(point[0],-point[2],point[1]) for point in item['vertices']]
            obj=new_mesh(c,item['name'],vertices,item['faces']);objects.append(obj)
            source_positions=obj.data.attributes.new('openxsi_native_position','FLOAT_VECTOR','POINT')
            for entry,point in zip(source_positions.data,item['vertices']):entry.vector=point
            obj['openxsi_native_version']=result.get('native_version','')
        if not objects:raise ValueError('Native export contained no polygon geometry')
        for obj in objects:obj.select_set(True)
    except Exception:
        for obj in objects:bpy.data.objects.remove(obj,do_unlink=True)
        raise
    return objects

def skeleton(r,c,count=3,distance=3,limit_angle=math.pi/4):
    action=r['action'];o=arm(c)
    if action=='ALIGN_SETTING':c.scene['openxsi_align_chain_root']=not c.scene.get('openxsi_align_chain_root',False);return {'FINISHED'}
    if action=='DRAW':
        if c.mode=='OBJECT':bpy.ops.object.armature_add(enter_editmode=True)
        return bpy.ops.wm.tool_set_by_id(name='builtin.extrude')
    if action in {'CHAIN','FROM_CURVE'}:
        if action=='CHAIN' and abs(distance)<1e-8:raise ValueError('Chain length must be nonzero')
        points=sample_curve(c.object,count+1) if action=='FROM_CURVE' else [c.scene.cursor.location+Vector((0,0,i*distance/count)) for i in range(count+1)]
        bpy.ops.object.armature_add(enter_editmode=True);o=c.object;o.data.edit_bones.remove(o.data.edit_bones[0]);parent=None
        for a,b in zip(points,points[1:]):
            bone=o.data.edit_bones.new('Bone');bone.head=a;bone.tail=b;bone.parent=parent;bone.use_connect=parent is not None;parent=bone
        bpy.ops.object.mode_set(mode='OBJECT');o.show_in_front=True
        __import__('xsi_bone_widgets').apply_xsi_chain_widgets(o,add_effector=(action=='CHAIN'),axis_mode='Y')
        if c.scene.get('openxsi_align_chain_root'):
            root=bpy.data.objects.new('Skeleton Root',None);c.collection.objects.link(root);root.location=points[0];root.rotation_mode='QUATERNION';root.rotation_quaternion=(points[1]-points[0]).to_track_quat('X','Z');root['openxsi_chain_root']=True;c.view_layer.update()
            world=o.matrix_world.copy();o.parent=root;o.matrix_parent_inverse=root.matrix_world.inverted();o.matrix_world=world
        return {'FINISHED'}
    bones=list(o.pose.bones) if action=='KEY' else selected_bones(c)
    if not bones:raise ValueError('Select bones first')
    if action=='ADD':return bpy.ops.armature.extrude_move('INVOKE_DEFAULT')
    if action=='BREAK':
        for b in bones:b.use_connect=False;b.parent=None
    elif action=='MOVE':return bpy.ops.transform.translate('INVOKE_DEFAULT')
    elif action=='ALIGN':
        for b in bones:
            if b.parent is None and b.children:b.align_roll(b.children[0].tail-b.children[0].head)
    elif action=='AXIS':
        for b in bones:b.roll=0
    elif action=='SYMMETRY':
        old=c.mode
        if old!='EDIT_ARMATURE':bpy.ops.object.mode_set(mode='EDIT')
        result=bpy.ops.armature.symmetrize(direction='NEGATIVE_X')
        bpy.ops.object.mode_set(mode='POSE' if old=='POSE' else 'OBJECT');return result
    elif action=='CONTROLS':
        for b in bones:
            bpy.ops.curve.primitive_bezier_circle_add(radius=.4,location=o.matrix_world@b.head)
            control=c.object;b.custom_shape=control
        c.view_layer.objects.active=o
    elif action=='POSE_STORE':o['openxsi_stored_pose']=json.dumps({b.name:list(sum((list(row) for row in b.matrix_basis),[])) for b in bones})
    elif action=='POSE_APPLY':
        stored=json.loads(o.get('openxsi_stored_pose','{}'))
        if not stored:raise ValueError('Store a skeleton pose first')
        for b in bones:
            if b.name in stored:
                a=stored[b.name];b.matrix_basis=Matrix([a[i:i+4] for i in range(0,16,4)])
    elif action=='NEUTRAL_SET':
        if 'openxsi_original_rest_pose' not in o:
            oldmode=c.mode
            if oldmode!='EDIT_ARMATURE':bpy.ops.object.mode_set(mode='EDIT')
            o['openxsi_original_rest_pose']=json.dumps({b.name:dict(head=list(b.head),tail=list(b.tail),roll=b.roll) for b in o.data.edit_bones})
            bpy.ops.object.mode_set(mode='POSE' if oldmode=='POSE' else 'OBJECT')
        old=c.mode
        if old!='POSE':bpy.ops.object.mode_set(mode='POSE')
        result=bpy.ops.pose.armature_apply(selected=True)
        if old!='POSE':bpy.ops.object.mode_set(mode='OBJECT')
        return result
    elif action=='NEUTRAL_REMOVE':
        saved=json.loads(o.get('openxsi_original_rest_pose','{}'))
        if not saved:raise ValueError('No stored original rest pose; use Set Neutral Pose first')
        old=c.mode;bpy.ops.object.mode_set(mode='EDIT')
        for b in o.data.edit_bones:
            if b.name in saved:b.head=saved[b.name]['head'];b.tail=saved[b.name]['tail'];b.roll=saved[b.name]['roll']
        bpy.ops.object.mode_set(mode='POSE' if old=='POSE' else 'OBJECT');del o['openxsi_original_rest_pose']
    elif action=='RESET':
        for b in bones:b.rotation_quaternion=(1,0,0,0);b.rotation_euler=(0,0,0);b.rotation_axis_angle=(0,0,1,0)
    elif action=='KEY':
        for b in bones:b.keyframe_insert(data_path='rotation_quaternion' if b.rotation_mode=='QUATERNION' else 'rotation_axis_angle' if b.rotation_mode=='AXIS_ANGLE' else 'rotation_euler',frame=c.scene.frame_current)
    elif action in {'LIMIT_MIN','LIMIT_MAX'}:
        for b in bones:
            constraint=next((x for x in b.constraints if x.type=='LIMIT_ROTATION' and x.name=='OpenXSI Rotation Limits'),None) or b.constraints.new('LIMIT_ROTATION')
            constraint.name='OpenXSI Rotation Limits';constraint.owner_space='LOCAL'
            for axis in 'xyz':setattr(constraint,'use_limit_'+axis,True);setattr(constraint,('min_' if action=='LIMIT_MIN' else 'max_')+axis,-abs(limit_angle) if action=='LIMIT_MIN' else abs(limit_angle))
    elif action=='UP':
        for b in bones:
            constraint=b.constraints.new('LOCKED_TRACK');constraint.track_axis='TRACK_Y';constraint.lock_axis='LOCK_Z'
            target=bpy.data.objects.new('Up Vector',None);c.collection.objects.link(target);target.location=o.matrix_world@b.head+Vector((0,0,distance));constraint.target=target
    elif action=='INSPECT':return {'CANCELLED'}
    return {'FINISHED'}

def apply(r,c,count=3,distance=2,seed=0,text='Text',name='Model',axis='Z',limit_angle=math.pi/4):
    global NORMAL_CLIPBOARD
    if not available(r,c):return {'CANCELLED'}
    k=r['kind'];o=c.object
    if k=='NATIVE_ASSET':return native_job(r,c)
    if k=='ADVANCED':
        import modeling_surfaces
        modeling_surfaces.build(r,c,count,distance)
    elif k=='CONSTRUCTION':construction(r,c,max(4,count),distance,axis)
    elif k=='SURFACE_ASSEMBLE':return bpy.ops.object.join()
    elif k=='SURFACE_EDIT':
        action=r['action']
        if action=='CYCLIC':return bpy.ops.curve.cyclic_toggle(direction='CYCLIC_U')
        if action=='SUBDIVIDE':
            if count>16:raise ValueError('This surface subdivision counterpart supports at most 16 cuts per step')
            return bpy.ops.curve.subdivide(number_cuts=count)
        if action=='DELETE':return bpy.ops.curve.delete(type='VERT')
        if c.mode=='EDIT_SURFACE':raise ValueError('Use Object mode for control-grid parameter changes')
        for spline in o.data.splines:
            if action=='UNIFORM':spline.use_endpoint_u=spline.use_endpoint_v=True
            elif action=='SWAP':
                n=spline.point_count_u;points=[(tuple(p.co),p.select) for p in spline.points]
                for v in range(n):
                    for u in range(n):p=spline.points[v*n+u];p.co,p.select=points[u*n+v]
                for a,b in [('order_u','order_v'),('use_cyclic_u','use_cyclic_v'),('use_endpoint_u','use_endpoint_v'),('resolution_u','resolution_v')]:
                    x,y=getattr(spline,a),getattr(spline,b);setattr(spline,a,y);setattr(spline,b,x)
            elif action=='SHIFT':
                n=spline.point_count_u;points=[tuple(p.co) for p in spline.points]
                for v in range(spline.point_count_v):
                    for u in range(n):spline.points[v*n+u].co=points[v*n+(u+count)%n]
    elif k=='SURFACE_PRIMITIVE':
        shape=r['shape']
        if shape=='CUBE':
            parts=[]
            for axis in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]:
                bpy.ops.surface.primitive_nurbs_surface_surface_add();part=c.object;parts.append(part)
                spline=part.data.splines[0];spline.use_endpoint_u=True;spline.use_endpoint_v=True
                for i,p in enumerate(spline.points):p.co=(-1+2*(i%4)/3,-1+2*(i//4)/3,0,1)
                normal=Vector(axis);part.location=c.scene.cursor.location+normal;part.rotation_euler=normal.to_track_quat('Z','Y').to_euler()
            for part in parts:part.select_set(True)
            c.view_layer.objects.active=parts[0];bpy.ops.object.join();c.object.name='NURBS Cube'
        else:
            bpy.ops.surface.primitive_nurbs_surface_circle_add(location=c.scene.cursor.location)
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.curve.select_all(action='SELECT');bpy.ops.curve.extrude()
            for p in c.object.data.splines[0].points:
                if p.select:p.co.x=0;p.co.y=0;p.co.z=2 if shape=='CONE' else 0
            bpy.ops.object.mode_set(mode='OBJECT');c.object.name='NURBS '+shape.title()
    elif k=='VOLUME':
        existing=next((mod for mod in o.modifiers if mod.type=='LATTICE' and mod.name=='OpenXSI Volume Deform'),None)
        if existing:
            cage=existing.object;o.modifiers.remove(existing)
            if cage and cage.get('openxsi_owned_cage') and not any(mod.type=='LATTICE' and mod.object==cage for obj in c.scene.objects for mod in obj.modifiers):bpy.data.objects.remove(cage,do_unlink=True)
        else:
            points=[o.matrix_world@Vector(corner) for corner in o.bound_box];low=Vector([min(p[i] for p in points) for i in range(3)]);high=Vector([max(p[i] for p in points) for i in range(3)])
            data=bpy.data.lattices.new('Volume Cage');data.points_u=data.points_v=data.points_w=3
            cage=bpy.data.objects.new('Volume Cage',data);c.collection.objects.link(cage);cage.location=(low+high)/2;cage.scale=[max(.001,high[i]-low[i]) for i in range(3)];cage['openxsi_owned_cage']=True;cage.display_type='WIRE';cage.show_in_front=True
            mod=o.modifiers.new('OpenXSI Volume Deform','LATTICE');mod.object=cage
    elif k=='HOOK':
        indices=__import__('menu_equivalents').selected_vertices(c)
        if not indices:raise ValueError('Select vertices first')
        old_mode=c.mode
        if c.mode=='EDIT_MESH':bpy.ops.object.mode_set(mode='OBJECT')
        center=sum((o.data.vertices[i].co for i in indices),Vector())/len(indices)
        null=bpy.data.objects.new('Cluster Center',None);c.collection.objects.link(null);null.location=o.matrix_world@center;c.view_layer.update()
        mod=o.modifiers.new('Cluster Center','HOOK');mod.object=null;mod.vertex_indices_set(indices);mod.center=center;mod.matrix_inverse=null.matrix_world.inverted()@o.matrix_world
        if old_mode=='EDIT_MESH':bpy.ops.object.mode_set(mode='EDIT')
    elif k=='MATERIAL':material(c,r['preset'])
    elif k=='SHADER_EDITOR':return bpy.ops.openxsi.display(display='ShaderNodeTree')
    elif k=='TEXT_MESH':
        __import__('text_geometry').create(c,r['style'],text)
    elif k=='ANNOTATION':
        bpy.ops.object.text_add(location=c.scene.cursor.location);c.object.data.body=text
    elif k=='STEREO':
        bpy.ops.object.camera_add(location=c.scene.cursor.location);c.object.data.stereo.interocular_distance=.065;c.scene.render.use_multiview=True
    elif k=='LIGHT_BOX':
        if distance<=0:raise ValueError('Light box radius must be positive')
        origin=c.scene.cursor.location.copy()
        for axis in [Vector(a) for a in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]]:
            bpy.ops.object.light_add(type='AREA',location=origin+axis*distance);c.object.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler();c.object.data.energy=100
    elif k=='LIGHT_LINK':
        collection=bpy.data.collections.new('Light Receivers')
        for obj in meshes(c):collection.objects.link(obj)
        o.light_linking.receiver_collection=collection
    elif k=='MODEL':
        collection=bpy.data.collections.new(name);c.scene.collection.children.link(collection)
        for obj in c.selected_objects:collection.objects.link(obj)
    elif k=='SKELETON':return skeleton(r,c,count,distance,limit_angle)
    elif k=='DEFORM':
        m=o.modifiers.new('OpenXSI '+r['path'].rsplit('/',1)[-1],r['modifier'])
        if m.type=='SIMPLE_DEFORM':m.deform_method='BEND';m.angle=math.pi/4
        else:
            target_type='CURVE' if m.type=='CURVE' else 'MESH';target=next(x for x in c.selected_objects if x!=o and x.type==target_type)
            if m.type=='CURVE':m.object=target
            else:
                if m.type=='SURFACE_DEFORM':m.target=target;return bpy.ops.object.surfacedeform_bind(modifier=m.name)
                m.object=target
                return bpy.ops.object.meshdeform_bind(modifier=m.name)
    elif k=='JITTER':
        import random
        rng=random.Random(seed)
        if c.mode=='EDIT_MESH':
            bm=bmesh.from_edit_mesh(o.data)
            for v in bm.verts:
                if v.select:v.co+=Vector([rng.uniform(-distance,distance) for i in range(3)])
            bmesh.update_edit_mesh(o.data)
        else:
            for v in o.data.vertices:v.co+=Vector([rng.uniform(-distance,distance) for i in range(3)])
            o.data.update()
    elif k=='CURVE':
        action=r['action']
        if action=='MERGE':return bpy.ops.object.join()
        if action=='DRAW':return bpy.ops.wm.tool_set_by_id(name='builtin.draw')
        if action=='EXTRACT':return bpy.ops.curve.separate()
        if action=='BRIDGE':return bpy.ops.curve.make_segment()
        if action=='FIT':
            points=sample_curve(o,max(4,count));data=bpy.data.curves.new('Fit Curve','CURVE');data.dimensions='3D';spline=data.splines.new('NURBS');spline.points.add(len(points)-1)
            for point,co in zip(spline.points,points):point.co=(*co,1)
            spline.order_u=min(4,len(points));spline.use_endpoint_u=True
            fit=bpy.data.objects.new('Fit Curve',data);c.collection.objects.link(fit);o.select_set(False);fit.select_set(True);c.view_layer.objects.active=fit
            return {'FINISHED'}
        for spline in o.data.splines:
            if action=='UNIFORM' and spline.type=='NURBS':spline.use_endpoint_u=False;spline.use_bezier_u=False
            elif action=='MULTIPLICITY' and spline.type=='NURBS':spline.use_endpoint_u=True;spline.order_u=min(max(2,count),len(spline.points),6)
            elif action=='FIT':spline.resolution_u=max(1,count)
            elif action=='SHIFT':
                if spline.type!='POLY':raise ValueError('Shift U currently supports polygon splines only')
                coordinates=[tuple(p.co) for p in spline.points];n=len(coordinates)
                for i,p in enumerate(spline.points):p.co=coordinates[(i+count)%n]
    elif k=='NORMALS':
        action=r['action']
        if action=='COPY':NORMAL_CLIPBOARD=(len(o.data.vertices),[tuple(n.vector) for n in o.data.corner_normals],tuple(loop.vertex_index for loop in o.data.loops),tuple((p.loop_start,p.loop_total) for p in o.data.polygons))
        elif action=='PASTE':
            if len(o.data.vertices)!=NORMAL_CLIPBOARD[0] or len(o.data.loops)!=len(NORMAL_CLIPBOARD[1]) or tuple(loop.vertex_index for loop in o.data.loops)!=NORMAL_CLIPBOARD[2] or tuple((p.loop_start,p.loop_total) for p in o.data.polygons)!=NORMAL_CLIPBOARD[3]:raise ValueError('Normal clipboard topology does not match')
            o.data.normals_split_custom_set(NORMAL_CLIPBOARD[1])
        elif action=='AUTO':o.data.normals_split_custom_set([(0,0,0)]*len(o.data.loops))
        elif action=='USER':o.data.normals_split_custom_set([tuple(n.vector) for n in o.data.corner_normals])
        elif action=='ROTATE':return bpy.ops.transform.rotate_normal('INVOKE_DEFAULT')
        else:return {'CANCELLED'}
    elif k=='VIEW_PIVOT':c.scene.transform_orientation_slots[0].type='VIEW';c.scene.tool_settings.transform_pivot_point='CURSOR';return bpy.ops.wm.tool_set_by_id(name='builtin.move')
    elif k=='RELATIVE':c.scene['openxsi_relative_component_mode']=not c.scene.get('openxsi_relative_component_mode',False)
    elif k=='PROPERTY':
        action=r['action']
        if action=='SYMMETRY':
            from mathutils.kdtree import KDTree
            kd=KDTree(len(o.data.vertices))
            for v in o.data.vertices:kd.insert(v.co,v.index)
            kd.balance();attribute=o.data.attributes.get('openxsi_symmetry') or o.data.attributes.new('openxsi_symmetry','INT','POINT')
            for v in o.data.vertices:
                co=v.co.copy();co.x=-co.x;pos,index,delta=kd.find(co);attribute.data[v.index].value=index if delta<=abs(distance) else -1
        elif action in {'TANGENT','BINORMAL'}:
            if not o.data.uv_layers:raise ValueError('Create a UV map first')
            o.data.calc_tangents();attribute=o.data.attributes.get('openxsi_'+action.lower()) or o.data.attributes.new('openxsi_'+action.lower(),'FLOAT_VECTOR','CORNER')
            for loop in o.data.loops:attribute.data[loop.index].vector=loop.tangent if action=='TANGENT' else loop.bitangent_sign*loop.normal.cross(loop.tangent)
        elif action=='TEXT':o['openxsi_text']=text
        elif action=='OVERRIDE':
            if 'openxsi_display_override' not in o:o['openxsi_display_override']=json.dumps(dict(color=list(o.color),display_type=o.display_type,hide_render=o.hide_render))
            o.color=(.8,.2,.2,1);o.display_type='WIRE'
        elif action=='OVERRIDE_DELETE':
            saved=json.loads(o.get('openxsi_display_override','{}'))
            if not saved:raise ValueError('No OpenXSI display override to restore')
            for prop,value in saved.items():setattr(o,prop,value)
            del o['openxsi_display_override']
        elif action=='FACE_HIDE':return bpy.ops.mesh.hide(unselected=False)
        elif action=='TRANSFER':
            source=next(x for x in meshes(c) if x!=o);m=o.modifiers.new('GATOR - Blender Data Transfer','DATA_TRANSFER');m.object=source;m.use_loop_data=True;m.data_types_loops={'CUSTOM_NORMAL'};m.loop_mapping='POLYINTERP_NEAREST'
        elif action=='BAKE':return {'CANCELLED'}
    else:return {'CANCELLED'}
    return {'FINISHED'}

def inspect(lay,c,r):
    if r['kind']=='VOLUME':
        modifier=next((m for m in c.object.modifiers if m.type=='LATTICE' and m.name=='OpenXSI Volume Deform'),None)
        if modifier and modifier.object:
            for prop in ['points_u','points_v','points_w','interpolation_type_u','interpolation_type_v','interpolation_type_w']:lay.prop(modifier.object.data,prop)
        else:lay.label(text='Use Attach/Detach Volume Deform to create a cage first')
    elif r['kind']=='SKELETON':
        o=arm(c)
        if o:
            lay.prop(o.data,'display_type');lay.prop(o,'show_in_front');lay.prop(o.data,'pose_position')
    elif r['kind']=='NORMALS':
        if c.area.type=='VIEW_3D':
            lay.prop(c.space_data.overlay,'show_split_normals');lay.prop(c.space_data.overlay,'normals_length')
    else:
        lay.prop(c.scene.render.bake,'margin');lay.prop(c.scene.render.bake,'use_selected_to_active');lay.prop(c.scene.render.bake,'cage_extrusion')

class OPENXSI_OT_modeling_complete(bpy.types.Operator):
    bl_idname='openxsi.modeling_complete';bl_label='Modeling';bl_options={'REGISTER','UNDO'}
    command:bpy.props.StringProperty()
    count:bpy.props.IntProperty(name='Segments / bones / shift',default=12,min=1,max=128)
    distance:bpy.props.FloatProperty(name='Distance / tolerance',default=2,soft_min=-100,soft_max=100)
    axis:bpy.props.EnumProperty(name='Axis',items=[(x,x,'') for x in 'XYZ'],default='Z')
    limit_angle:bpy.props.FloatProperty(name='Rotation limit',subtype='ANGLE',default=math.pi/4,min=0,max=math.tau)
    seed:bpy.props.IntProperty(name='Random seed',default=0)
    text:bpy.props.StringProperty(name='Text',default='Text')
    name:bpy.props.StringProperty(name='Name',default='Model')
    @classmethod
    def description(cls,c,p):return RECIPES.get(p.command,{}).get('note','Modeling counterpart')
    def invoke(self,c,event):
        r=RECIPES.get(self.command)
        if not r or not available(r,c):return {'CANCELLED'}
        if r['kind']=='TEXT_MESH':
            if not self.properties.is_property_set('text'):self.text='3D Text'
            return self.execute(c)
        if r.get('action') in {'SHIFT','SUBDIVIDE'}:self.count=1
        if r['kind'] in {'NATIVE_ASSET','RELATIVE','SHADER_EDITOR'} or (r['kind']=='NORMALS' and r['action']!='INSPECT') or (r['kind']=='VOLUME' and r['action']=='TOGGLE') or (r['kind']=='SKELETON' and r['action'] in {'DRAW','ADD','MOVE','KEY','RESET','POSE_STORE','POSE_APPLY','ALIGN_SETTING'}):return self.execute(c)
        return c.window_manager.invoke_props_dialog(self,width=480,title=r['path'].rsplit('/',1)[-1])
    def draw(self,c):
        import textwrap
        r=RECIPES[self.command]
        for line in textwrap.wrap(r['note'],72):self.layout.label(text=line)
        k=r['kind']
        if r.get('action')=='INSPECT' or (k=='PROPERTY' and r['action']=='BAKE'):inspect(self.layout,c,r)
        elif k=='ADVANCED':
            if r['action']=='FOUR':self.layout.prop(self,'count',text='Samples per boundary')
            else:self.layout.prop(self,'distance',text='Voxel size' if r['action']=='VOXEL' else 'Maximum gap')
        elif k in {'CONSTRUCTION','SKELETON','CURVE','JITTER','SURFACE_EDIT','LIGHT_BOX'}:self.layout.prop(self,'count');self.layout.prop(self,'distance')
        if k=='CONSTRUCTION' and r['action'] in {'EXTRUDE','REVOLVE'}:self.layout.prop(self,'axis',expand=True)
        if k=='SKELETON' and r['action'] in {'LIMIT_MIN','LIMIT_MAX'}:self.layout.prop(self,'limit_angle')
        if k in {'ANNOTATION','TEXT_MESH'} or r.get('action')=='TEXT':self.layout.prop(self,'text')
        if k=='JITTER':self.layout.prop(self,'seed')
        if k=='MODEL':self.layout.prop(self,'name')
        if k=='NATIVE_ASSET':self.layout.label(text='Uses installed Softimage; conversion can take up to three minutes.')
    def execute(self,c):
        r=RECIPES.get(self.command)
        if not r or not available(r,c):return {'CANCELLED'}
        if r['kind']=='NATIVE_ASSET':
            try:self.job=native_job(r,c)
            except (OSError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
            self.timer=c.window_manager.event_timer_add(.5,window=c.window)
            c.window_manager.progress_begin(0,180);c.window_manager.modal_handler_add(self)
            self.report({'INFO'},'Evaluating the installed Softimage model. Esc cancels.')
            return {'RUNNING_MODAL'}
        if r.get('action')=='INSPECT' or (r['kind']=='PROPERTY' and r['action']=='BAKE'):return {'FINISHED'}
        try:
            result=apply(r,c,self.count,self.distance,self.seed,self.text,self.name,self.axis,self.limit_angle)
            if r['kind']=='TEXT_MESH' and not bpy.app.background:__import__('text_canvas').open_editor(c,c.object)
            return result
        except (RuntimeError,ValueError,TypeError,AttributeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
    def close_job(self,c):
        global ACTIVE_NATIVE_JOB
        c.window_manager.event_timer_remove(self.timer);c.window_manager.progress_end();self.job['stream'].close()
        if ACTIVE_NATIVE_JOB is self.job:ACTIVE_NATIVE_JOB=None
    def modal(self,c,event):
        job=self.job
        elapsed=__import__('time').monotonic()-job['started']
        if event.type=='ESC' or elapsed>180 or c.scene!=job['scene'] or c.mode!='OBJECT':
            if job['process'].poll() is None:job['process'].terminate()
            self.close_job(c);self.report({'WARNING'},'Native model import cancelled; see '+str(job['log']));return {'CANCELLED'}
        # Keep user edits outside the import's Undo transaction. The dedicated
        # worker runs independently; Escape remains available to cancel it.
        if event.type!='TIMER':return {'RUNNING_MODAL'}
        c.window_manager.progress_update(min(179,elapsed))
        # Some installed third-party XSI plug-ins leave the batch host alive
        # after export. The atomic result file marks the end of our work.
        if not job['output'].exists() and job['process'].poll() is None:return {'RUNNING_MODAL'}
        if job['output'].exists() and job['process'].poll() is None:job['process'].terminate()
        self.close_job(c)
        try:
            if not job['output'].exists():raise ValueError('Native export produced no result; see '+str(job['log']))
            result=json.loads(job['output'].read_text());objects=import_native_result(c,result)
            self.report({'INFO'},'Imported '+str(len(objects))+' polygon object(s); rig and shader conversion are not included')
            return {'FINISHED'}
        except (RuntimeError,ValueError,TypeError,KeyError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():
    __import__('text_geometry').register();__import__('text_canvas').register();bpy.utils.register_class(OPENXSI_OT_modeling_complete)
def unregister():
    bpy.utils.unregister_class(OPENXSI_OT_modeling_complete);__import__('text_canvas').unregister();__import__('text_geometry').unregister()

