"""Reference menu hierarchy with explicit, context-aware Blender equivalents."""
import json
from pathlib import Path
import bpy
import modeling_tools
import polygon_tools
import animate_tools
import workflow_tools
import menu_equivalents
import interface_batch30
import modeling_completion
import model_reference
import layout_state
import project_manager

CATALOG = json.loads(Path(__file__).with_name('menu-reference-catalog.json').read_text())
ROOTS = ['File', 'Edit', 'View', 'Display', 'Window', 'Model', 'Animate',
         'Render', 'ICE', 'Simulate', 'Hair', 'Face Robot', 'Help']
# Only explicit mappings dispatch an operator. No fuzzy label matching.
COMMANDS = {
    'File/Project Manager...': ('openxsi.project_manager', {}),
    'File/New Project...': ('openxsi.project_folder', {'create': True}),
    'File/New Scene': ('wm.read_homefile', {'load_ui': False}),
    'File/Open...': ('openxsi.open_scene', {}),
    'File/Save': ('openxsi.project_save', {}),
    'File/Save As...': ('openxsi.project_save', {'save_as': True}),
    'File/Preferences...': ('openxsi.preferences_ppg', {}),
    'File/Exit': ('openxsi.exit', {}),
    'Edit/Repeat': ('screen.repeat_last', {}),
    'Edit/Undo': ('ed.undo', {}),
    'Edit/Redo': ('ed.redo', {}),
    'Edit/Delete Selected': ('openxsi.delete_selection', {}),
    'Edit/Delete All': ('wm.read_homefile', {'load_ui': False}),
    'Edit/Select All': ('openxsi.select_all', {}),
    'Display/Grid (All Cameras)': ('openxsi.grid_all_views', {}),
    'Display/Frame Selection (All 3D Views)': ('openxsi.frame_all_views', {'selection': True}),
    'Display/Frame All (All 3D Views)': ('openxsi.frame_all_views', {'selection': False}),
    'Edit/Duplicate/Instantiate/Duplicate Single': ('object.duplicate_move', {}),
    'Model/Modify/Component/Move Point Tool': ('transform.translate', {}),
    'Model/Modify/Component/Tweak Component Tool': ('transform.translate', {}),
    'Model/Modify/Poly. Mesh/Add/Edit Polygon Tool': ('mesh.edge_face_add', {}),
    'Model/Modify/Poly. Mesh/Add Edge Tool': ('mesh.vert_connect_path', {}),
    'Model/Modify/Poly. Mesh/Add Smooth Edge Loop Tool': ('mesh.loopcut_slide', {}),
    'Model/Modify/Poly. Mesh/Knife Tool': ('mesh.knife_tool', {}),
    'Model/Modify/Poly. Mesh/Split Edge Tool': ('mesh.subdivide', {'number_cuts': 1}),
    'Model/Modify/Poly. Mesh/Weld Point Tool': ('mesh.merge', {'type': 'CENTER'}),
    'Model/Modify/Poly. Mesh/Bevel Components': ('mesh.bevel', {}),
    'Model/Modify/Poly. Mesh/Collapse Components': ('mesh.edge_collapse', {}),
    'Model/Modify/Poly. Mesh/Delete Components': ('mesh.delete', {}),
    'Model/Modify/Poly. Mesh/Disconnect Components': ('mesh.split', {}),
    'Model/Modify/Poly. Mesh/Dissolve Components': ('mesh.dissolve_mode', {}),
    'Model/Modify/Poly. Mesh/Duplicate Polygons': ('mesh.duplicate_move', {}),
    'Model/Modify/Poly. Mesh/Extrude Along Normal': ('mesh.extrude_region_shrink_fatten', {}),
    'Model/Modify/Poly. Mesh/Inset Polygons': ('mesh.inset', {}),
    'Model/Modify/Poly. Mesh/Cap Hole': ('mesh.fill_holes', {}),
    'Model/Modify/Poly. Mesh/Split Edges (with split control)': ('mesh.edge_split', {}),
    'Model/Modify/Poly. Mesh/Subdivide Polygons/Edges': ('mesh.subdivide', {}),
    'Model/Modify/Poly. Mesh/Bridge Polygons': ('mesh.bridge_edge_loops', {}),
    'Model/Modify/Poly. Mesh/Invert Polygons': ('mesh.flip_normals', {}),
    'Model/Modify/Poly. Mesh/Spin Edges': ('mesh.edge_rotate', {}),
    'Model/Modify/Poly. Mesh/Quadrangulate': ('mesh.tris_convert_to_quads', {}),
    'Model/Modify/Poly. Mesh/Triangulate': ('mesh.quads_convert_to_tris', {}),
    'Model/Modify/Poly. Mesh/Weld Boundary Points/Edges': ('mesh.remove_doubles', {}),
    'Model/Modify/Poly. Mesh/Bridge Boundary Points/Edges': ('mesh.bridge_edge_loops', {}),
    'Model/Modify/Curve/Inverse': ('curve.switch_direction', {}),
    'Model/Modify/Curve/Open/Close': ('curve.cyclic_toggle', {}),
    'Model/Modify/Curve/Make Bezier-Knots Corners': ('curve.handle_type_set', {'type': 'VECTOR'}),
    'Model/Modify/Surf. Mesh/Invert Normals': ('curve.switch_direction', {}),
    'Model/Modify/Deform/Shear': ('transform.shear', {}),
    'Model/Modify/Deform/Smooth': ('mesh.vertices_smooth', {}),
    'Model/Modify/Deform/Randomize': ('transform.vertex_random', {}),

    'Model/Create/Poly. Mesh/Extract Polygons (delete)': ('mesh.separate', {'type': 'SELECTED'}),
}
PRIMITIVE = 'Model/Get/Primitive'
COMMANDS.update({
    PRIMITIVE+'/Null': ('object.empty_add', {'type': 'PLAIN_AXES'}),
    PRIMITIVE+'/Lattice': ('openxsi.lattice', {}),
    PRIMITIVE+'/Camera/Perspective': ('openxsi.add_camera_rig', {}),
    PRIMITIVE+'/Polygon Mesh/Empty': ('openxsi.empty_mesh', {}),
    PRIMITIVE+'/Polygon Mesh/Disc...': ('mesh.primitive_circle_add', {'fill_type': 'NGON'}),
    PRIMITIVE+'/Polygon Mesh/Icosahedron...': ('mesh.primitive_ico_sphere_add', {'subdivisions': 1}),
    'Edit/Duplicate/Instantiate/Duplicate Tool': ('openxsi.duplicate', {'move': True}),
    'Edit/Duplicate/Instantiate/Duplicate Single': ('openxsi.duplicate', {}),
    'Edit/Duplicate/Instantiate/Duplicate Single without Options': ('openxsi.duplicate', {}),
    'Edit/Duplicate/Instantiate/Clone Single': ('openxsi.duplicate', {'linked': True}),
    'Edit/Duplicate/Instantiate/Clone Single without Options': ('openxsi.duplicate', {'linked': True}),
    'Edit/Duplicate/Instantiate/Instantiate Single': ('openxsi.duplicate', {'linked': True}),
    'Edit/Duplicate/Instantiate/Instance Single without Options': ('openxsi.duplicate', {'linked': True}),
    'Display/Hide and Deselect': ('openxsi.visibility', {'action': 'HIDE'}),
    'Display/Unhide All Objects': ('openxsi.visibility', {'action': 'SHOW'}),
    'Display/Unhide All Polygons': ('openxsi.visibility', {'action': 'SHOW_COMPONENTS'}),
    'Display/Hide Unselected Objects/Polygons': ('openxsi.visibility', {'action': 'HIDE_OTHER'}),
})
for label, op in [('Cone','cone'),('Cube','cube'),('Cylinder','cylinder'),
                  ('Grid','grid'),('Sphere','uv_sphere'),('Torus','torus')]:
    COMMANDS[PRIMITIVE+'/Polygon Mesh/'+label+'...'] = ('mesh.primitive_'+op+'_add', {})
COMMANDS[PRIMITIVE+'/Polygon Mesh/Sphere...']=('openxsi.sphere_parameters',{})
for label in ['Cube','Grid','Cylinder','Cone','Torus','Disc','Icosahedron']:
    COMMANDS[PRIMITIVE+'/Polygon Mesh/'+label+'...']=('openxsi.primitive_parameters',{'kind':label})
for label, op in [('Grid','surface'),('Cylinder','cylinder'),('Sphere','sphere'),('Torus','torus')]:
    COMMANDS[PRIMITIVE+'/Surface/'+label] = ('surface.primitive_nurbs_surface_'+op+'_add', {})
for label, op in [('Bezier Curve','bezier_curve'),('Bezier Circle','bezier_circle'),
                  ('NURBS Curve','nurbs_curve'),('NURBS Circle','nurbs_circle')]:
    COMMANDS[PRIMITIVE+'/Curve/Blender Tools/'+label+' (Blender)'] = ('curve.primitive_'+op+'_add', {})
for label, kind in [('Point','POINT'),('Spot','SPOT'),('Infinite','SUN'),('Flat','AREA')]:
    COMMANDS[PRIMITIVE+'/Light/'+label] = ('object.light_add', {'type': kind})

# These are visibility filters for the active viewport, not scene visibility keys.
TOGGLES = {'Display/Objects/'+label: 'show_object_viewport_'+suffix for label,suffix in [
    ('Lights','light'),('Cameras','camera'),('3D Geometry','mesh'),('Curves','curve'),
    ('Hair','curves'),('Nulls','empty'),('Chains','armature'),('Lattices','lattice')]}
FILTER_NAMES = {'3D Geometry':'Meshes','Hair':'Hair Curves','Chains':'Armatures'}
COMMANDS[PRIMITIVE+'/Curve/Circle'] = ('openxsi.primitive_parameters', {'kind':'Circle'})
# Describe behavioral differences directly in menu labels and the coverage report.
NOTES = {
    'Model/Modify/Poly. Mesh/Add/Edit Polygon Tool': 'Blender Make Edge/Face',
    'Model/Modify/Poly. Mesh/Add Edge Tool': 'Blender Connect Vertex Path',
    'Model/Modify/Poly. Mesh/Add Smooth Edge Loop Tool': 'Blender Loop Cut',
    'Model/Modify/Poly. Mesh/Split Edge Tool': 'Blender Subdivide',
    'Model/Modify/Poly. Mesh/Weld Point Tool': 'Blender Merge at Center',
    'Model/Modify/Poly. Mesh/Weld Boundary Points/Edges': 'Blender Merge by Distance',
    'Model/Modify/Poly. Mesh/Bridge Polygons': 'Blender Bridge Edge Loops',
    'Model/Modify/Poly. Mesh/Split Edges (with split control)': 'Blender Split Edges',
    'Model/Modify/Component/Tweak Component Tool': 'Blender Move',
    'Model/Create/Text/Curves': 'Blender Text Object',
    'Model/Create/Poly. Mesh/Extract Polygons (delete)': 'Blender Separate Selection',
}
for label in ['Clone Single','Clone Single without Options','Instantiate Single','Instance Single without Options']:
    NOTES['Edit/Duplicate/Instantiate/'+label] = 'Blender linked duplicate'
NOTES.update({PRIMITIVE+'/Null':'Blender Empty', PRIMITIVE+'/Lattice':'Fit and connect a subdivided lattice to selected geometry',
              PRIMITIVE+'/Light/Infinite':'Blender Sun',
              PRIMITIVE+'/Light/Flat':'Blender Area Light',
              PRIMITIVE+'/Curve/Circle':'Native-derived Y-up Circle with live Radius and Subdivisions',
              PRIMITIVE+'/Camera/Perspective':'Camera with Interest',
              'Display/Unhide All Objects':'Blender reveal hidden objects',
              'Display/Unhide All Polygons':'Blender reveal mesh components'})

# Explicit counterparts for native Curve/Deform menu paths.
for label,op,props,note in [
 ('Tweak Curve','transform.translate',{},'Blender Move selected points'),
 ('Add-Point Tool by CVs','curve.extrude_move',{},'Blender Extrude selected endpoints'),
 ('Delete Point Tool','curve.delete',{},'Blender Delete selection menu'),
 ('Remove Knots','curve.dissolve_verts',{},'Blender Dissolve selected points'),
 ('Align Bezier Handles','curve.handle_type_set',{'type':'ALIGNED'},'Blender Aligned handles'),
 ('Make Knots Bezier','curve.spline_type_set',{'type':'BEZIER'},'Blender Convert selected splines to Bezier'),
 ('Make Bezier-Knots Corners','curve.handle_type_set',{'type':'VECTOR'},'Blender Vector handles'),
 ('Make Knot Segments Linear','curve.handle_type_set',{'type':'VECTOR'},'Blender Vector handles on Bezier curves'),
 ('Make Knots Non-Bezier','curve.spline_type_set',{'type':'NURBS'},'Blender Convert selected splines to NURBS'),
 ('Insert Bezier-Knot','curve.subdivide',{},'Blender Subdivide selected segments'),
 ('Insert Knot','curve.subdivide',{},'Blender Subdivide selected segments')]:
 path='Model/Modify/Curve/'+label;COMMANDS[path]=(op,props);NOTES[path]=note
for label in ['Bend','Twist','Taper']:
 path='Model/Modify/Deform/'+label
 COMMANDS[path]=('openxsi.deform',{'method':label.upper()})
 NOTES[path]='Blender Simple Deform modifier'
for label,op,props,note in [
 ('Subdivision','openxsi.subdivision',{},'Retained native-indexed Catmull-Clark / Linear output, verified levels 1-4; native full history and XSI-Doo-Sabin remain incomplete'),
 ('Curves To Mesh','openxsi.convert_mesh',{},'Blender Convert active curve to Mesh'),
 ('Nurbs To Mesh','openxsi.convert_mesh',{},'Blender Convert active surface to Mesh'),
 ('Extract Polygons (keep)','openxsi.extract_copy',{},'Blender Duplicate and Separate faces')]:
 path='Model/Create/Poly. Mesh/'+label;COMMANDS[path]=(op,props);NOTES[path]=note
COMMANDS[PRIMITIVE+'/Null']=('openxsi.primitive_parameters',{'kind':'Null'})
COMMANDS['Model/Modify/Deform/Push']=('transform.shrink_fatten',{})
NOTES['Model/Modify/Deform/Push']='Blender Shrink/Fatten selected mesh components'
COMMANDS['Model/Modify/Deform/Relax']=('mesh.vertices_smooth',{})
NOTES['Model/Modify/Deform/Relax']='Blender Smooth selected vertices'

# Editor choices are explicit Blender equivalents of the reference View menu.
VIEW_DISPLAY_MAP={
 'View/Animation/Animation Editor':('FCURVES','Blender Graph Editor'),
 'View/Animation/Animation Mixer':('NLA_EDITOR','Blender NLA Editor'),
 'View/Animation/Camera Sequencer Editor':('SEQUENCE_EDITOR','Blender Video Sequencer, not XSI camera cuts'),
 'View/Animation/DopeSheet':('DOPESHEET','Blender Dope Sheet'),
 'View/Compositing/Fx Tree':('CompositorNodeTree','Blender Compositor'),
 'View/General/Browser':('FILES','Blender File Browser'),
 'View/General/SpreadSheet':('SPREADSHEET','Blender Spreadsheet'),
 'View/ICE/ICE Tree':('GeometryNodeTree','Blender Geometry Nodes; no ICE compatibility'),
 'View/Rendering/Texturing/Image Clip Viewer':('IMAGE_EDITOR','Blender Image Editor'),
 'View/Rendering/Texturing/Render Tree':('ShaderNodeTree','Blender Shader Editor'),
 'View/Rendering/Texturing/Texture Editor':('UV','Blender UV Editor'),
 'View/Scripting/Script Editor':('TEXT_EDITOR','Blender Text Editor'),
 'View/Scripting/Text Editor':('TEXT_EDITOR','Blender Text Editor'),
}
for path,(display,note) in VIEW_DISPLAY_MAP.items():
 COMMANDS[path]=('openxsi.display',{'display':display});NOTES[path]=note


COMMANDS['Display/Hide/Unhide Selection']=('openxsi.toggle_visibility',{})
COMMANDS['View/General/Explorer']=('openxsi.xsi_explorer',{})
NOTES['View/General/Explorer']='Alias for the custom XSI Explorer tree and preview'
COMMANDS['View/General/XSI Explorer']=('openxsi.xsi_explorer',{})
NOTES['View/General/XSI Explorer']='Embedded property hierarchy and area-local Blender preview'

POLYGON_ROOT='Model/Modify/Poly. Mesh'
for label,identifier in polygon_tools.IDS.items():
 COMMANDS[POLYGON_ROOT+'/'+label]=('openxsi.polygon_command',{'command':identifier})
 if label in polygon_tools.NOTES:NOTES[POLYGON_ROOT+'/'+label]=polygon_tools.NOTES[label]
 else:NOTES.pop(POLYGON_ROOT+'/'+label,None)
CATALOG[POLYGON_ROOT+'/Boolean']=['Union','Intersection','Difference']
for label,operation in [('Union','UNION'),('Intersection','INTERSECT'),('Difference','DIFFERENCE')]:
 COMMANDS[POLYGON_ROOT+'/Boolean/'+label]=('openxsi.polygon_boolean',{'operation':operation})
 NOTES[POLYGON_ROOT+'/Boolean/'+label]='Editable Boolean modifiers on active mesh; operands retained'
# The supplied reference also places Boolean under Create > Poly. Mesh.
# Keep the existing Modify entry and restore the missing native Create cascade.
CATALOG['Model/Create/Poly. Mesh/Boolean']=['Union','Intersection','Difference']
for label,operation in [('Union','UNION'),('Intersection','INTERSECT'),('Difference','DIFFERENCE')]:
 COMMANDS['Model/Create/Poly. Mesh/Boolean/'+label]=('openxsi.create_boolean',{'operation':operation})
 NOTES['Model/Create/Poly. Mesh/Boolean/'+label]='New mesh result with explicit operand order; base snapshot and live cutter; inputs retained'
for label,kind in [('Tetrahedron...','TETRAHEDRON'),('Octahedron...','OCTAHEDRON'),('Icosahedron...','ICOSAHEDRON'),('Dodecahedron...','DODECAHEDRON'),('Rhombicosidodecahedron...','RHOMBICOSIDODECAHEDRON'),('Soccer Ball','SOCCER')]:
 COMMANDS[PRIMITIVE+'/Polygon Mesh/'+label]=('openxsi.polyhedron',{'kind':kind})
 NOTES[PRIMITIVE+'/Polygon Mesh/'+label]='Native mesh, no add-on required'



HOST_SUBMENUS = {
    'Animate/Create/Skeleton': 'Blender Modes',
    'ICE': 'Blender',
    'Simulate/Modify/Cloth': 'Blender Options',
    'Simulate/Modify/Soft Body': 'Blender Options',
}
CATALOG['Animate/Create/Skeleton/Blender Modes'] = ['Edit Bones','Pose Mode','Object Mode']
# Animate uses the same reference hierarchy in the left strip and main menu.
for path,(op,props,note) in animate_tools.MAPPINGS.items():
 if props.get('command','').startswith('MODE_'):path=path.rsplit('/',1)[0]+'/Blender Modes/'+path.rsplit('/',1)[1]
 COMMANDS[path]=(op,props);NOTES[path]=note
for label in ['Bend','Twist','Taper','Shear','Push','Randomize']:
 source='Model/Modify/Deform/'+label
 if source in COMMANDS:
  path='Animate/Deform/Deform/'+label;COMMANDS[path]=COMMANDS[source];NOTES[path]=NOTES.get(source,'Blender selected-component transform')


# Native counterparts live in explicitly labeled Blender sections where the
# historical catalog lacks the original shader-specific submenu contents.
for path,(op,props,note) in workflow_tools.MAPPINGS.items():
 COMMANDS[path]=(op,props);NOTES[path]=note
for root in ['Simulate/Modify/Deform','ICE/Deform/Create']:
 for label in ['Bend','Twist','Taper','Shear','Push','Randomize','Relax','Smooth']:
  source='Model/Modify/Deform/'+label
  if source in COMMANDS and (root!='ICE/Deform/Create' or label in ['Bend','Smooth']):
   path=root+'/'+label;COMMANDS[path]=COMMANDS[source];NOTES[path]=NOTES.get(source,'Blender selected-component transform')
for path,(op,props,note) in animate_tools.MAPPINGS.items():
 if path.startswith('Animate/Deform/Deform/'):
  new=path.replace('Animate/Deform/Deform/','Simulate/Modify/Deform/')
  COMMANDS[new]=(op,props);NOTES[new]=note
for root in ['Simulate/Modify/Soft Body','Simulate/Modify/Cloth']:
 CATALOG[root+'/Blender Options']=['Physics Options...']
 path=root+'/Blender Options/Physics Options...';COMMANDS[path]=('openxsi.physics_options',{});NOTES[path]='Live Blender physics settings'
# A supplemental Geometry Nodes submenu is honest about the different engine.
CATALOG['ICE/Blender'] = ['Geometry Nodes>']
CATALOG['ICE/Blender/Geometry Nodes']=['Open ICE Tree / Geometry Nodes','New Geometry Tree','Static Point Scatter','Simulation Zone Template']
for label,op,props,note in [
 ('Open ICE Tree / Geometry Nodes','openxsi.display',{'display':'GeometryNodeTree'},'Blender Geometry Nodes; cannot load XSI ICE compounds'),
 ('New Geometry Tree','openxsi.geometry',{'command':'TREE'},'Passthrough geometry node group on active mesh'),
 ('Static Point Scatter','openxsi.geometry',{'command':'POINTS'},'Static scatter with small sphere instances; not particle emission'),
 ('Simulation Zone Template','openxsi.geometry',{'command':'SIMULATION'},'Geometry state feedback only; no force or collision solver')]:
 path='ICE/Blender/Geometry Nodes/'+label;COMMANDS[path]=(op,props);NOTES[path]=note
for branch,label,op,props,note in [
 ('Render/Get/Texture','Load Image Texture...','openxsi.image_file',{'command':'TEXTURE'},'Image Texture node; connect in Shader Editor'),
 ('Render/Modify/Texture','Shader Editor','openxsi.display',{'display':'ShaderNodeTree'},'Blender Shader Editor'),
 ('Render/Modify/Projection','UV Editor','openxsi.display',{'display':'UV'},'Blender UV Editor'),
 ('Render/Get/Shader/Volume','Principled Volume','openxsi.render_tool',{'command':'MATERIAL','preset':'VOLUME','name':'Volume'},'New Blender volume material'),
 ('Render/Get/Shader/Environment','World Options...','openxsi.render_settings',{'section':'WORLD'},'Blender world settings'),
 ('Render/Get/Shader/Material','Material Options...','openxsi.render_settings',{'section':'MATERIAL'},'Active Blender material'),
 ('Render/Get/Shader/Surface (=)/Sources','Image Texture...','openxsi.image_file',{'command':'TEXTURE'},'Image texture node; connect in Shader Editor')]:
 if branch not in CATALOG:CATALOG[branch]=['@Blender equivalents']
 CATALOG[branch].append(label);path=branch+'/Blender equivalents/'+label
 COMMANDS[path]=(op,props);NOTES[path]=note
# World gravity is an acceleration, not a force-field object.
COMMANDS['Render/Get/Shader/Surface (=)/More...']=('openxsi.display',{'display':'ShaderNodeTree'})
NOTES['Render/Get/Shader/Surface (=)/More...']='Blender Shader Editor'
# Original Gravity is a command; keep it as a direct popup instead of a branch.
COMMANDS['Simulate/Get/Force/Gravity']=('openxsi.gravity_options',{});NOTES['Simulate/Get/Force/Gravity']='Scene gravity used by Blender physics; not an XSI force object'


# Explicit fallback contents for historical shader slots whose vendor-specific
# listings are not in the supplied catalog. Never invent XSI shader support.
for branch,node_type,label in [('Displacement','ShaderNodeDisplacement','Displacement Node'),('Bump Map','ShaderNodeBump','Bump Node'),('Shadow (=)','ShaderNodeLightPath','Light Path Node')]:
 root='Render/Get/Shader/'+branch
 CATALOG[root]=['@Blender equivalents',label,'Shader Editor']
 COMMANDS[root+'/Blender equivalents/'+label]=('openxsi.shader_node',{'node_type':node_type})
 NOTES[root+'/Blender equivalents/'+label]='Unconnected Blender shader node; connect it in Shader Editor'
 COMMANDS[root+'/Blender equivalents/Shader Editor']=('openxsi.display',{'display':'ShaderNodeTree'})
for branch in ['Contour','Photon (=)','Photon Volume','Lightmap']:
 root='Render/Get/Shader/'+branch
 CATALOG[root]=['XSI shader system unavailable','-','@Blender equivalents','Shader Editor']
 COMMANDS[root+'/Blender equivalents/Shader Editor']=('openxsi.display',{'display':'ShaderNodeTree'})
 NOTES[root+'/Blender equivalents/Shader Editor']='Blender Shader Editor; this does not implement the XSI shader slot'
for branch in ['Insert','Clips']:
 root='Render/Get/Shader/Surface (=)/'+branch
 CATALOG[root]=['@Blender equivalents','Image Texture...','Shader Editor']
 COMMANDS[root+'/Blender equivalents/Image Texture...']=('openxsi.image_file',{'command':'TEXTURE'})
 NOTES[root+'/Blender equivalents/Image Texture...']='Add an image texture node; connect it in Shader Editor'
 COMMANDS[root+'/Blender equivalents/Shader Editor']=('openxsi.display',{'display':'ShaderNodeTree'})
root='Render/Get/Clip/Create Clip from Source'
CATALOG[root]=['XSI source/clip system unavailable','@Blender equivalents','Load Image...']
COMMANDS[root+'/Blender equivalents/Load Image...']=('openxsi.image_file',{'command':'LOAD'})
NOTES[root+'/Blender equivalents/Load Image...']='Load Blender image datablock; no XSI source/clip relationship'
COMMANDS['Simulate/Modify/Shader']=('openxsi.render_settings',{'section':'MATERIAL'})
NOTES['Simulate/Modify/Shader']='Active Blender material options'
COMMANDS['ICE/Deform/Create/Deform by Curve']=('openxsi.animate',{'command':'DEFORM_CURVE','label':'Deform by Curve'})
NOTES['ICE/Deform/Create/Deform by Curve']='Blender Curve modifier; not an ICE compound'
COMMANDS['ICE/Deform/Create/Smooth']=('openxsi.animate',{'command':'SMOOTH','label':'Smooth'})
NOTES['ICE/Deform/Create/Smooth']='Blender Smooth modifier; not an ICE compound'

COMMANDS[PRIMITIVE+'/Polygon Mesh/Icosahedron...']=('openxsi.primitive_parameters',{'kind':'Icosahedron'})

# Render menu aliases, Clip cleanup commands, and Redshift -> Cycles PPG shortcuts.
for _dst,_src in [
 ('Render/Ambience','Render/Modify/Ambience'),
 ('Render/Materials','Render/Modify/Materials'),
 ('Render/Preview','Render/Render/Preview'),
 ('Render/Shader','Render/Modify/Shader')]:
 if _src in COMMANDS:
  COMMANDS[_dst]=COMMANDS[_src];NOTES[_dst]=NOTES.get(_src,'OpenXSI Render shortcut')
COMMANDS['Render/Get/Clip/Delete Unused Image Sources']=('openxsi.delete_unused_images',{'include_clips':False})
NOTES['Render/Get/Clip/Delete Unused Image Sources']='Remove Blender image datablocks with zero users'
COMMANDS['Render/Get/Clip/Delete Unused Image Sources and Clips']=('openxsi.delete_unused_images',{'include_clips':True})
NOTES['Render/Get/Clip/Delete Unused Image Sources and Clips']='Remove unused and fake-user-only Blender image datablocks'

if 'Redshift (Cycles)>' not in CATALOG.get('Render/Get/Shader',[]):
 CATALOG.setdefault('Render/Get/Shader',[]).append('Redshift (Cycles)>')
CATALOG['Render/Get/Shader/Redshift (Cycles)']=[
 'Redshift Shaders & Presets...',
 'Redshift Volume & Height Fog...',
 'Redshift Matte Parameters...',
 'Redshift Mesh Parameters...',
 'Redshift Options...',
 '-',
 'Render Matte Composite',
]
for _lbl,_op,_props,_note in [
 ('Redshift Shaders & Presets...','openxsi.redshift_shaders_ppg',{},'Standard, Material (14 presets), Blender, Car Paint, Skin, Hair'),
 ('Redshift Volume & Height Fog...','openxsi.redshift_volume_ppg',{},'OpenVDB / Principled Volume shader & height-gradient World fog'),
 ('Redshift Matte Parameters...','openxsi.redshift_matte_ppg',{},'Softimage Redshift_Matte_Parameters PPG on active mesh'),
 ('Redshift Mesh Parameters...','openxsi.redshift_mesh_ppg',{},'Softimage Redshift_Mesh_Parameters (Adaptive Tessellation & Displacement)'),
 ('Redshift Options...','openxsi.redshift_options_ppg',{},'Cycles Output / Sampling / GI / Volume & single-video export'),
 ('Render Matte Composite','openxsi.render_matte_composite',{},'1-click Beauty + Shadow Catcher + Glossy Reflection composite'),
]:
 _p='Render/Get/Shader/Redshift (Cycles)/'+_lbl
 COMMANDS[_p]=(_op,_props);NOTES[_p]=_note
for _lbl,_op,_props,_note in [
 ('Redshift Options...','openxsi.redshift_options_ppg',{},'Cycles Output / Sampling / GI / Volume & single-video export'),
 ('Render Matte Composite','openxsi.render_matte_composite',{},'1-click Beauty + Shadow Catcher + Glossy Reflection composite'),
]:
 if _lbl not in CATALOG.get('Render/Render/Render',[]):
  CATALOG.setdefault('Render/Render/Render',[]).append(_lbl)
 _p='Render/Render/Render/'+_lbl
 COMMANDS[_p]=(_op,_props);NOTES[_p]=_note

# Remaining 11 New Pass presets + Render Selected Passes.
for _preset in [
 'Based on Layers','RGBA Matte','White Matte','Isolate Matte',
 'Selective Shadow','Image Based Lighting','Caustics',
 'Global Illumination','Lens Flare','Toon',
]:
 COMMANDS['Render/Pass/Edit/New Pass/'+_preset]=('openxsi.pass_preset',{'preset':_preset})
 NOTES['Render/Pass/Edit/New Pass/'+_preset]='Create Blender View Layer configured for '+_preset
COMMANDS['Render/Pass/Edit/New Pass/More...']=('openxsi.pass_preset_more',{})
NOTES['Render/Pass/Edit/New Pass/More...']='Choose a Render Pass preset to create'
COMMANDS['Render/Render/Render/Selected Passes']=('openxsi.render_selected_passes',{})
NOTES['Render/Render/Render/Selected Passes']='Render passes flagged openxsi_selected (or the active pass)'

# Ambient Occlusion, 7 Toon* surface shaders, and Edit Conversions.
for _sp in [
 'Ambient Occlusion','Toon Host','Toon Paint','Toon Paint Ambient',
 'Toon Paint Highlight','Toon Paint RimLight','Toon Paint Rounded',
 'Toon Paint and Host',
]:
 COMMANDS['Render/Get/Shader/Surface (=)/'+_sp]=('openxsi.surface_preset',{'preset':_sp})
 NOTES['Render/Get/Shader/Surface (=)/'+_sp]='Blender shader preset: '+_sp
COMMANDS['Render/Get/Shader/Surface (=)/Edit Conversions']=('openxsi.edit_shader_conversions',{})
NOTES['Render/Get/Shader/Surface (=)/Edit Conversions']='Inspect conversion report and open Redshift Shaders PPG'

# Render > Render > Export commands.
for _lbl,_scope in [('Current Pass','CURRENT'),('Selected Passes','SELECTED'),('All Passes','ALL')]:
 COMMANDS['Render/Render/Export/'+_lbl]=('openxsi.export_passes',{'scope':_scope})
 NOTES['Render/Render/Export/'+_lbl]='Export pass manifest JSON for '+_lbl.lower()
COMMANDS['Render/Render/Export/Selected Object...']=('openxsi.export_selected_object',{})
NOTES['Render/Render/Export/Selected Object...']='Export selected object(s) to FBX, OBJ, glTF/GLB, or Alembic'

def entries(key):
    section = ''
    for item in CATALOG.get(key, []):
        if item.startswith('@'):
            section = item[1:]
            yield 'section', section, ''
        elif item == '-':
            yield 'separator', '', ''
        else:
            branch = item.endswith('>')
            label = item[:-1] if branch else item
            path = '/'.join(filter(None, [key, section, label]))
            if branch and key in ROOTS and section == 'Get':
                path = {'Material': 'Material', 'Property': 'Property',
                        'Primitive': 'Model/Get/Primitive'}.get(label, path)
            yield 'branch' if branch else 'command', label, path

    if key in HOST_SUBMENUS:
        label = HOST_SUBMENUS[key]
        yield 'branch', label, key+'/'+label


def reachable():
    result = set()
    def visit(key):
        if key in result or key == '$primitive': return
        result.add(key)
        for kind, label, path in entries(key):
            if kind == 'branch': visit(path)
    for key in ROOTS: visit(key)
    return result

for _path,_recipe in menu_equivalents.RECIPES.items():
    COMMANDS[_path]=('openxsi.menu_equivalent',{'command':_path})
    if _recipe['kind']=='CLUSTER_NEW':COMMANDS[_path]=('openxsi.component_cluster',{'action':'CREATE'})
    elif _recipe['kind'] in {'CLUSTER_ADD','CLUSTER_REMOVE','CLUSTER_DELETE'}:COMMANDS[_path]=('openxsi.cluster_edit',{'action':{'CLUSTER_ADD':'ADD','CLUSTER_REMOVE':'REMOVE','CLUSTER_DELETE':'DELETE'}[_recipe['kind']]})
    NOTES[_path]=_recipe['note']

for _path,_recipe in interface_batch30.RECIPES.items():
    assert _path not in COMMANDS, _path
    COMMANDS[_path]=('openxsi.interface_batch30',{'command':_path})
    NOTES[_path]=_recipe['note']

for _path,_recipe in modeling_completion.RECIPES.items():
    assert _path not in COMMANDS, _path
    COMMANDS[_path]=('openxsi.modeling_complete',{'command':_path})
    NOTES[_path]=_recipe['note']

for _path,(_action,_note) in model_reference.MAPPINGS.items():
    assert _path not in COMMANDS, _path
    COMMANDS[_path]=('openxsi.model_reference',{'action':_action})
    NOTES[_path]=_note

import sys,modeling_workbench
modeling_workbench.install(sys.modules[__name__])

import construction_refine
construction_refine.install(sys.modules[__name__])

import animate_expansion
animate_expansion.install(sys.modules[__name__])

import submenu_recovery
submenu_recovery.install(sys.modules[__name__])

import texture_projection
texture_projection.install(sys.modules[__name__])

import userdata_tools
userdata_tools.install(sys.modules[__name__])

import implicit_helpers
implicit_helpers.install(sys.modules[__name__])

import texture_workflows
texture_workflows.install(sys.modules[__name__])

COMMANDS['Display/Hide/Unhide Selection']=('openxsi.toggle_visibility',{})
import deferred_operations
deferred_operations.install(sys.modules[__name__])

for _curve_kind in ['Arc','Spiral','Square']:COMMANDS[PRIMITIVE+'/Curve/'+_curve_kind]=('openxsi.primitive_parameters',{'kind':_curve_kind})
for _surface_kind in ['Cube','Grid','Cylinder','Cone','Torus','Disc','Sphere']:COMMANDS[PRIMITIVE+'/Surface/'+_surface_kind]=('openxsi.primitive_parameters',{'kind':'Surface '+_surface_kind})

for _solid_kind in ['Tetrahedron','Octahedron','Dodecahedron']:COMMANDS[PRIMITIVE+'/Polygon Mesh/'+_solid_kind+'...']=('openxsi.primitive_parameters',{'kind':_solid_kind})
for _label,_kind in [('Rhombicosidodecahedron...','Rhombicosidodecahedron'),('Soccer Ball','SoccerBall')]:COMMANDS[PRIMITIVE+'/Polygon Mesh/'+_label]=('openxsi.geometry_preset',{'kind':_kind})

COMMANDS['Model/Modify/Deform/Push']=('openxsi.model_operator',{'kind':'Push'})
NOTES['Model/Modify/Deform/Push']='Retained normal displacement with native Amplitude/Mute parameters; base mesh and shapes preserved'
import file_exchange,generator_inputs
import cluster_commands
cluster_commands.install(__import__(__name__))
import hair_workflows,region_workflows,batch_views,batch_utilities,particle_workflows,extension450,animation451
for module in [hair_workflows,region_workflows,batch_views,batch_utilities,particle_workflows,extension450,animation451]:module.install(__import__(__name__))
file_exchange.install(__import__(__name__))
generator_inputs.install(__import__(__name__))

import menu_parity
menu_parity.install(__import__(__name__))

MENU_IDS = {key: 'OPENXSI_MT_ref_%03d' % i for i, key in enumerate(sorted(reachable()))}

def checked(path, context):
    if path == 'Render/Render/Regions/Auto-Refresh':
        return bool(context.scene.get('openxsi_preview_auto_refresh', True))
    if path == 'Render/Get/Shader/Contour/Contour (Freestyle Toggle)':
        return bool(context.scene.render.use_freestyle)
    if path in {'Render/Render/Preview','View/Rendering/Texturing/Render Preview'}:
        return __import__('render_preview').active(context)
    if path in modeling_completion.RECIPES:return modeling_completion.checked(modeling_completion.RECIPES[path],context)
    if path in interface_batch30.RECIPES:
        import xsi_layout
        view=xsi_layout.target_view(context)
        if not view:return False
        with context.temp_override(area=view,region=next(r for r in view.regions if r.type=='WINDOW')):
            return interface_batch30.checked(interface_batch30.RECIPES[path],context)
    recipe=menu_equivalents.RECIPES.get(path)
    if path not in TOGGLES and (not recipe or recipe['kind'] not in {'OVERLAY','SHADING','OBJECT_BOOL','PROPORTIONAL'}):return False
    import xsi_layout
    view=xsi_layout.target_view(context)
    if not view:return False
    with context.temp_override(area=view,region=next(r for r in view.regions if r.type=='WINDOW')):
        return bool(getattr(context.space_data,TOGGLES[path])) if path in TOGGLES else menu_equivalents.checked(recipe,context)

def allowed(path, context):
    for module in [hair_workflows,region_workflows,batch_views,batch_utilities,particle_workflows,extension450,animation451]:
        if path in module.MAPPINGS:return module.available(path,context)
    if path in cluster_commands.MAPPINGS:return cluster_commands.available(path,context)
    if path in generator_inputs.MAPPINGS:return generator_inputs.available(path,context)
    if path in file_exchange.MAPPINGS:return file_exchange.available(path,context)
    if COMMANDS.get(path,('',{}))[0]=='openxsi.model_operator':return bool(context.mode in {'OBJECT','EDIT_MESH'} and context.object and context.object.type=='MESH' and not context.object.library and not context.object.data.library)
    if path in {'Edit/Create Group','Edit/Add to Group','Edit/Remove from Group','Edit/Remove Group'} and COMMANDS.get(path,('',{}))[0] in {'openxsi.object_group','openxsi.edit_group'}:
        return __import__('edit_context_menu').enabled(context,path.split('/')[-1],path)
    if COMMANDS.get(path,('',{}))[0]=='openxsi.create_material_preset':
        return context.mode=='OBJECT'
    if path=='Material/More...' and COMMANDS.get(path,('',{}))[0]=='openxsi.material_manager':
        return True
    if COMMANDS.get(path,('',{}))[0]=='openxsi.phong_material':
        obj=context.object
        return bool(context.mode=='OBJECT' and obj and obj.type in {'MESH','CURVE','SURFACE','FONT'} and not obj.library and not obj.data.library)
    if path in deferred_operations.MAPPINGS:return deferred_operations.available(path,context)
    if path in texture_workflows.MAPPINGS:return texture_workflows.available(path,context)
    if path in implicit_helpers.MAPPINGS:return implicit_helpers.available(path,context)
    if path in userdata_tools.MAPPINGS:return userdata_tools.available(path,context)
    if path in texture_projection.MAPPINGS:return texture_projection.available(context)
    if path in submenu_recovery.MAPPINGS:return submenu_recovery.available(path,context)
    if path in animate_expansion.ROUTES:return animate_expansion.available(animate_expansion.ROUTES[path]['action'],context)
    if path in construction_refine.ROUTES:return construction_refine.available(construction_refine.ROUTES[path],context)
    if path in modeling_workbench.RECIPES:return modeling_workbench.available(modeling_workbench.RECIPES[path],context)
    if path in model_reference.MAPPINGS:return model_reference.available(model_reference.MAPPINGS[path][0],context)
    if path in modeling_completion.RECIPES:return modeling_completion.available(modeling_completion.RECIPES[path],context)
    if path in interface_batch30.RECIPES:return interface_batch30.available(interface_batch30.RECIPES[path],context)
    if path=='Display/Hide/Unhide Selection':return context.mode=='OBJECT' and bool(__import__('viewport_behavior').selected(context))
    if path in menu_equivalents.RECIPES:return menu_equivalents.available(menu_equivalents.RECIPES[path],context)
    op,props=COMMANDS.get(path,('',{}))
    if op.startswith('openxsi.') and op in workflow_tools.OPERATORS:
        return workflow_tools.allowed(op,props,context)
    if path.startswith(('Simulate/Modify/Deform/','ICE/Deform/Create/')):
        if op=='openxsi.deform':return modeling_tools.active_mesh(context)
        if op=='openxsi.animate':return animate_tools.available(props['command'],context)
        if op in {'mesh.vertices_smooth','transform.shear','transform.shrink_fatten','transform.vertex_random'}:return context.mode=='EDIT_MESH'

    if COMMANDS.get(path,('',{}))[0]=='openxsi.animate':
        return animate_tools.available(COMMANDS[path][1]['command'],context)
    if path.startswith('Animate/Deform/Deform/') and path in COMMANDS:
        if COMMANDS[path][0]=='openxsi.deform':return modeling_tools.active_mesh(context)
        return context.mode=='EDIT_MESH'

    if op in {'openxsi.create_boolean','openxsi.create_fillet'}:return context.mode=='OBJECT'
    if op=='openxsi.polygon_boolean':return context.mode=='OBJECT' and bool(context.object and context.object.type=='MESH')
    if COMMANDS.get(path,('',{}))[0] == 'openxsi.polygon_command':
        return bool(context.object and context.object.type=='MESH' and context.mode in {'OBJECT','EDIT_MESH'})
    if path in {'Model/Modify/Deform/Bend','Model/Modify/Deform/Twist','Model/Modify/Deform/Taper','Model/Create/Poly. Mesh/Subdivision'}:
        return modeling_tools.active_mesh(context)
    if path=='Model/Create/Poly. Mesh/Curves To Mesh':
        return context.mode=='OBJECT' and context.object is not None and context.object.type=='CURVE'
    if path=='Model/Create/Poly. Mesh/Nurbs To Mesh':
        return context.mode=='OBJECT' and context.object is not None and context.object.type=='SURFACE'

    if path == 'Display/Unhide All Objects': return context.mode == 'OBJECT'
    if path == 'Display/Unhide All Polygons': return context.mode == 'EDIT_MESH'
    if path.startswith('Model/Get/Primitive'):
        return context.mode == 'OBJECT'
    if path.startswith('Edit/Duplicate/Instantiate/'):
        return context.mode in {'OBJECT','EDIT_MESH','EDIT_CURVE','EDIT_SURFACE'} and (
            not COMMANDS.get(path, ('',{}))[1].get('linked') or context.mode == 'OBJECT')
    if path.startswith('Model/Modify/Poly. Mesh') or path.startswith('Model/Create/Poly. Mesh'):
        return context.mode == 'EDIT_MESH'
    if path.startswith('Model/Modify/Component') or path.endswith('/Deform/Randomize'):
        return context.mode in {'EDIT_MESH', 'EDIT_CURVE', 'EDIT_SURFACE'}
    if path.startswith('Model/Modify/Curve'):
        if context.mode != 'EDIT_CURVE': return False
        if COMMANDS.get(path, ('',{}))[0]=='curve.handle_type_set':
            return any(s.type=='BEZIER' for s in context.object.data.splines)
        return True
    if path.startswith('Model/Modify/Surf. Mesh'):
        return context.mode == 'EDIT_SURFACE'
    return True

def draw_reference(layout, context, key):
    layout.operator_context = 'INVOKE_REGION_WIN'
    if key not in CATALOG:
        row = layout.row(); row.enabled = False
        row.label(text='Reference contents pending', icon='INFO')
        return
    layout.operator('openxsi.tearoff_menu',text='····························',emboss=False).key=key
    for kind, label, path in entries(key):
        if key=='Model/Create/Surf. Mesh' and label in {'Blend','Assemble'}:layout.separator()
        if kind == 'section':
            layout.separator(); layout.label(text=label)
        elif kind == 'separator': layout.separator()
        elif kind == 'branch':
            if path == 'File/Recent Scenes':
                layout.menu('OPENXSI_MT_recent_scenes', text=label)
            elif path == 'File/Recent Models':
                layout.menu('OPENXSI_MT_recent_models', text=label)
            else:
                row=layout.row();row.enabled=path in CATALOG or path=='$primitive'
                row.menu('OPENXSI_MT_primitive' if path == '$primitive' else MENU_IDS[path], text=label)
        elif path in COMMANDS:
            op, props = COMMANDS[path]
            row = layout.row(); row.enabled = allowed(path, context)
            shown = label
            if context.area and (context.area.type!='VIEW_3D' or layout_state.is_toolbar(context.area)) and op not in {'ed.undo','ed.redo','wm.read_homefile','wm.open_mainfile','wm.save_mainfile','wm.save_as_mainfile','wm.quit_blender','openxsi.exit','screen.userpref_show','openxsi.preferences_ppg','openxsi.project_data_preferences'}:
                import xsi_layout
                target=xsi_layout.target_view(context)
                if target:
                    with context.temp_override(area=target,region=next(r for r in target.regions if r.type=='WINDOW')):
                        namespace,command=op.split('.')
                        row.enabled=allowed(path,context) and getattr(getattr(bpy.ops,namespace),command).poll()
                else:row.enabled=False
                row.operator('openxsi.toolbar_command',text=shown,icon='CHECKMARK' if checked(path,context) else 'NONE').path=path
            else:
                if op in {'transform.translate','transform.rotate','transform.resize'}:__import__('coordinates').button(row,context,op,shown)
                else:
                    item = row.operator(op, text=shown,icon='CHECKMARK' if checked(path,context) else 'NONE')
                    for name, value in props.items(): setattr(item, name, value)
        elif path in TOGGLES:
            import xsi_layout
            target=xsi_layout.target_view(context) if (not context.space_data or context.space_data.type!='VIEW_3D' or layout_state.is_toolbar(context.area)) else context.area
            if target:layout.prop(target.spaces.active, TOGGLES[path], text=FILTER_NAMES.get(label,label))
        else:
            row = layout.row(); row.enabled = False
            row.operator('openxsi.toolbar_command',text=label).path=path

def make_menu(key):
    def draw(self, context): draw_reference(self.layout, context, key)
    return type(MENU_IDS[key], (bpy.types.Menu,), {
        '__module__': __name__, 'bl_label': key.rsplit('/', 1)[-1], 'draw': draw})

class OPENXSI_OT_exit(bpy.types.Operator):
    bl_idname='openxsi.exit'
    bl_label='Exit OpenXSI'
    def execute(self,context):
        __import__('quit_guard').request_exit(context)
        return {'FINISHED'}


class OPENXSI_OT_select_all(bpy.types.Operator):
    bl_idname = 'openxsi.select_all'
    bl_label = 'Select All'
    bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): return context.mode in {'OBJECT', 'EDIT_MESH', 'EDIT_CURVE', 'EDIT_SURFACE'}
    def execute(self, context):
        if context.mode == 'EDIT_MESH': return bpy.ops.mesh.select_all(action='SELECT')
        if context.mode in {'EDIT_CURVE','EDIT_SURFACE'}: return bpy.ops.curve.select_all(action='SELECT')
        return bpy.ops.object.select_all(action='SELECT')

class OPENXSI_OT_empty_mesh(bpy.types.Operator):
    bl_idname = 'openxsi.empty_mesh'
    bl_label = 'Empty Polygon Mesh'
    bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): return context.mode == 'OBJECT'
    def execute(self, context):
        mesh = bpy.data.meshes.new('PolygonMesh')
        obj = bpy.data.objects.new('PolygonMesh', mesh)
        context.collection.objects.link(obj)
        for other in context.selected_objects: other.select_set(False)
        obj.location = context.scene.cursor.location
        obj.select_set(True); context.view_layer.objects.active = obj
        return {'FINISHED'}

class OPENXSI_OT_duplicate(bpy.types.Operator):
    bl_idname = 'openxsi.duplicate'
    bl_label = 'Duplicate Selection'
    bl_options = {'REGISTER', 'UNDO'}
    linked: bpy.props.BoolProperty(default=False)
    move: bpy.props.BoolProperty(default=False)
    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT','EDIT_MESH','EDIT_CURVE','EDIT_SURFACE'} and context.object is not None
    def invoke(self, context, event):
        if not self.move: return self.execute(context)
        if context.mode == 'OBJECT':
            return bpy.ops.object.duplicate_move('INVOKE_REGION_WIN', OBJECT_OT_duplicate={'linked':self.linked})
        if context.mode == 'EDIT_MESH': return bpy.ops.mesh.duplicate_move('INVOKE_REGION_WIN')
        return bpy.ops.curve.duplicate_move('INVOKE_REGION_WIN')
    def execute(self, context):
        if context.mode == 'OBJECT': return bpy.ops.object.duplicate(linked=self.linked)
        if self.linked:
            self.report({'WARNING'}, 'Linked duplicates require Object Mode')
            return {'CANCELLED'}
        if context.mode == 'EDIT_MESH': return bpy.ops.mesh.duplicate()
        return bpy.ops.curve.duplicate()

class OPENXSI_OT_visibility(bpy.types.Operator):
    bl_idname = 'openxsi.visibility'
    bl_label = 'Selection Visibility'
    bl_options = {'REGISTER','UNDO'}
    action: bpy.props.EnumProperty(items=[(x,x,'') for x in ['HIDE','HIDE_OTHER','SHOW','SHOW_COMPONENTS']])
    @classmethod
    def poll(cls, context): return context.mode in {'OBJECT','EDIT_MESH','EDIT_CURVE','EDIT_SURFACE'}
    def execute(self, context):
        if self.action == 'SHOW' and context.mode != 'OBJECT':
            self.report({'WARNING'}, 'Reveal objects requires Object Mode')
            return {'CANCELLED'}
        if self.action == 'SHOW_COMPONENTS' and context.mode != 'EDIT_MESH':
            self.report({'WARNING'}, 'Reveal polygons requires mesh Edit Mode')
            return {'CANCELLED'}
        if context.mode == 'OBJECT':
            logical=__import__('viewport_behavior').selected(context)
            selected = set(context.selected_objects)
            targets = [obj for obj in context.view_layer.objects
                       if obj.hide_get() and self.action == 'SHOW'
                       or self.action in {'HIDE','HIDE_OTHER'} and (obj in selected) == (self.action == 'HIDE') and not obj.hide_get()]
            for obj in __import__('pass_manager').editable_visibility(context,targets):
                if self.action == 'SHOW': obj.hide_set(False)
                elif (obj in selected) == (self.action == 'HIDE'):
                    obj.hide_set(True); obj.select_set(False)
                    if context.view_layer.objects.active == obj:
                        context.view_layer.objects.active = None
            if self.action=='SHOW':
                for obj in logical:obj.select_set(True)
            __import__('viewport_behavior').remember(context,[])
            __import__('viewport_behavior').refresh(context)
            return {'FINISHED'}
        api = bpy.ops.object if context.mode == 'OBJECT' else (
            bpy.ops.mesh if context.mode == 'EDIT_MESH' else bpy.ops.curve)
        if self.action in {'SHOW','SHOW_COMPONENTS'}:
            if context.mode == 'OBJECT': return bpy.ops.object.hide_view_clear(select=False)
            return api.reveal(select=False)
        result=api.hide_view_set(unselected=self.action=='HIDE_OTHER') if context.mode=='OBJECT' else api.hide(unselected=self.action=='HIDE_OTHER')
        if context.mode=='EDIT_MESH':__import__('selection_sets').capture_hidden(context)
        return result

class OPENXSI_OT_delete_selection(bpy.types.Operator):
    bl_idname = 'openxsi.delete_selection'
    bl_label = 'Delete Selected'
    bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): return context.mode in {'OBJECT', 'EDIT_MESH', 'EDIT_CURVE', 'EDIT_SURFACE'}
    def invoke(self, context, event):
        return self.execute(context)
    def execute(self, context):
        return __import__('hierarchy_delete').execute(self, context)

class OPENXSI_OT_frame_all_views(bpy.types.Operator):
    bl_idname = 'openxsi.frame_all_views'
    bl_label = 'Frame in All Views'
    selection: bpy.props.BoolProperty(default=True)
    @classmethod
    def poll(cls, context): return context.screen is not None
    def execute(self, context):
        for area in context.screen.areas:
            if area not in layout_state.views(context.screen): continue
            region = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if region is None: continue
            with context.temp_override(area=area, region=region):
                if self.selection: bpy.ops.view3d.view_selected(use_all_regions=False)
                else: bpy.ops.view3d.view_all(center=False)
        return {'FINISHED'}

class OPENXSI_OT_grid_all_views(bpy.types.Operator):
    bl_idname = 'openxsi.grid_all_views'
    bl_label = 'Toggle Grid in All Views'
    @classmethod
    def poll(cls, context): return context.screen is not None
    def execute(self, context):
        spaces = [a.spaces.active for a in context.screen.areas if a in layout_state.views(context.screen)]
        show = not all(s.overlay.show_floor and s.overlay.show_ortho_grid for s in spaces)
        for space in spaces:
            space.overlay.show_floor = show
            space.overlay.show_ortho_grid = show
        return {'FINISHED'}

class OPENXSI_PT_model(bpy.types.Panel):
    bl_label = 'Model â€” OpenXSI 0.5'
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'OpenXSI'
    bl_order = 0
    def draw(self, context):
        self.layout.label(text='Blender modeling equivalents')
        self.layout.menu(MENU_IDS['Model'], text='Full Model Menu')

def make_toolbar(section, items):
    def draw(self, context):
        for label, path in items:
            self.layout.menu('OPENXSI_MT_primitive' if path == '$primitive' else MENU_IDS[path], text=label)
    return type('OPENXSI_PT_model_'+section.lower(), (bpy.types.Panel,), {
        '__module__': __name__, 'bl_label': section, 'bl_parent_id': 'OPENXSI_PT_model',
        'bl_space_type': 'VIEW_3D', 'bl_region_type': 'UI', 'bl_category': 'OpenXSI',
        'bl_options': {'DEFAULT_CLOSED'}, 'draw': draw})

TOOLBARS = []
for section in ['Get', 'Create', 'Modify']:
    current = ''; items = []
    for kind, label, path in entries('Model'):
        if kind == 'section': current = label
        elif kind == 'branch' and current == section: items.append((label, path))
    TOOLBARS.append(make_toolbar(section, items))

CLASSES = [OPENXSI_OT_exit, OPENXSI_OT_select_all, OPENXSI_OT_delete_selection,
           OPENXSI_OT_frame_all_views, OPENXSI_OT_grid_all_views,
           OPENXSI_OT_empty_mesh, OPENXSI_OT_duplicate, OPENXSI_OT_visibility]
CLASSES += list(project_manager.CLASSES)
CLASSES += [make_menu(key) for key in sorted(MENU_IDS)]
# Workflow tools now live in the dedicated left strip, not the transform sidebar.

def register():
    __import__('viewport_capture').register()
    __import__('selection_sets').register()
    __import__('phong_material').register()
    __import__('material_canvas').register()
    __import__('light_properties').register()
    __import__('lattice_tools').register()
    __import__('sphere_parameters').register()
    __import__('primitive_parameters').register()
    submenu_recovery.register()
    texture_projection.register()
    userdata_tools.register()
    implicit_helpers.register()
    texture_workflows.register()
    deferred_operations.register()
    modeling_tools.register()
    generator_inputs.register()
    cluster_commands.register()
    for module in [hair_workflows,region_workflows,batch_views,batch_utilities,particle_workflows,extension450,animation451]:module.register()
    polygon_tools.register()
    import create_fillets
    create_fillets.register()
    animate_tools.register()
    workflow_tools.register()
    menu_equivalents.register()
    for cls in CLASSES: bpy.utils.register_class(cls)
    project_manager.register_handlers()

def unregister():
    project_manager.unregister_handlers()
    __import__('selection_sets').unregister()
    __import__('viewport_capture').unregister()
    __import__('material_canvas').unregister()
    __import__('phong_material').unregister()
    __import__('light_properties').unregister()
    __import__('lattice_tools').unregister()
    for cls in reversed(CLASSES): bpy.utils.unregister_class(cls)
    menu_equivalents.unregister()
    workflow_tools.unregister()
    animate_tools.unregister()
    import create_fillets
    create_fillets.unregister()
    polygon_tools.unregister()
    generator_inputs.unregister()
    cluster_commands.unregister()
    for module in [animation451,extension450,particle_workflows,batch_utilities,batch_views,region_workflows,hair_workflows]:module.unregister()
    modeling_tools.unregister()
    deferred_operations.unregister()
    texture_workflows.unregister()
    implicit_helpers.unregister()
    userdata_tools.unregister()
    texture_projection.unregister()
    submenu_recovery.unregister()
    __import__('primitive_parameters').unregister()
    __import__('sphere_parameters').unregister()



# Analytic bounded counterparts: native general curve/surface solvers remain distinct.
for _surface,_category in [(False,'Curve'),(True,'Surf. Mesh')]:
    _path='Model/Create/'+_category+'/Fillet Intersection'
    COMMANDS[_path]=('openxsi.create_fillet',{'surface':_surface})
    NOTES[_path]='Planar surfaces only; sampled polygon strip' if _surface else 'Two straight two-point Poly curves only; sampled fillet arc'

for _label,_preset in [('Perspective','Camera'),('Telephoto','Telephoto'),('Wide Angle','Wide_Angle'),('Orthographic','Orthographic')]:
 COMMANDS[PRIMITIVE+'/Camera/'+_label]=('openxsi.camera_parameters',{'preset':_preset})
 NOTES[PRIMITIVE+'/Camera/'+_label]='Retained native-derived camera optics and interest rig; shared scene format, lens shaders unavailable'

for _label,_preset in [('Point','LightPoint'),('Infinite','LightInfinite'),('Spot','LightSpot'),('Flat','LightFlat'),('Light Box','Light_Box')]:
 COMMANDS[PRIMITIVE+'/Light/'+_label]=('openxsi.light_parameters',{'preset':_preset})
 NOTES[PRIMITIVE+'/Light/'+_label]='Retained native-derived light controls; host rendering differs and unavailable controls remain disabled'

# Retained axis construction routes must follow all legacy menu installers.
for _family in ['Poly. Mesh','Surf. Mesh']:
 for _kind in ['Extrusion Along Axis','Revolution Around Axis']:
  COMMANDS['Model/Create/'+_family+'/'+_kind]=('openxsi.axis_generator',{'kind':_kind,'surface':_family=='Surf. Mesh'})
