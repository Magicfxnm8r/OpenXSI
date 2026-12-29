# 100-entry menu comparison batch: 0.103Ã¢â‚¬â€œ0.202

Steve authorized 100 individual updates, one newly enabled reference-menu entry per version. These are 100 menu mappings, not 100 independent major features. Entries share underlying Blender operations. Earlier menu structure, typography, colors, icons and popup rendering are retained; this batch primarily expands functional coverage. Native menu labels remain in place. Approximation notes appear in command descriptions and relevant dialogs. From version 0.156, new display toggles show state checkmarks and dialogs use the reference command label with Apply/Close actions.

## Evidence and scope

Reference: installed Autodesk Softimage 2015 SP2 (previously measured 13.2.163.0), and its installed offline 2015 user guide at D:/My Documents/Softimage_Docs/softimage_2015_offline_help_enu/userguide/files.

Documented native behavior (read 2026-10-30):

- components_Clusters.htm: clusters contain one component type from one object. XSI supports points, edges and polygons. This batch implements only Blender vertex-group membership; it does not implement cluster construction-history relationships or edge/polygon clusters.
- ani_xform_CreatingTransformGroupsParentingwithNullObjects.htm: a null parents selected objects, normally at their bounding-box center; removal reparents children upward. The Blender implementation preserves world transforms and handles selecting the null or its children. Native model boundaries and hidden transform-group display are not reproduced.
- poly_shading_SettingUserNormalsonPolygonMeshes.htm: user normals are stored per polygon corner; Average uses selected normals at each vertex. Blender custom corner normals implement these bounded operations. This batch lacks native polynode selection, threshold averaging across disconnected points, non-unit normals, the user-normal cluster and its operator stack. Reset requests Blender auto normals rather than reproducing XSI's persistent explicit-normal membership.
- render_DifferenceBetweenRenderPassandRenderChannel.htm: XSI distinguishes render passes, channels, partitions and scene layers. The new Blender View Layers enable output flags only. They do not isolate XSI pass shaders or construct final composite images. Blender render-engine support for particular output flags must be checked when rendering.

Replacement tests use installed Blender 5.2.0 LTS. Menu routing tests, geometry/state tests and automated desktop drawing checks are distinct evidence. None establishes complete Softimage appearance or functional parity. No new manual side-by-side visual comparison has been claimed for these 100 entries.

## Review limits

Curve drawing menu entries create starter curves; they do not provide Softimage's interactive drawing workflow. Curve cleaning uses Blender Bezier decimation. Curve-edge extraction creates one spline per edge. Inspectors are bounded Blender property dialogs, not full native editor recreations. Camera-wide settings dialogs currently affect only the active viewport. Annotation creates a text object. Neon creates a rectangular area light. Ghost uses In Front. Reset All restores the captured Open XSI view/camera homes; native home definitions remain unverified. Shared group/cluster functions are separately exposed at their reference paths and tested with their respective state changes.

Destructive commands retain normal Blender Undo behavior when invoked through the registered operator. Freeze converts selected mesh objects; this is not native construction-region freezing. Hidden selections require Undo or the Outliner to reveal. Linked objects and data are guarded for editing operations; Make Referenced Model Local instead invokes Blender localization.

## Entry ledger

Availability in any archived build is determined by its bundled menu-equivalents.json, which grows by one entry per release. The complete planned ledger follows; release validation files and tests/blender100-progress.json show completed builds.

| Version | Reference menu entry | Bounded implementation / difference |
|---|---|---|
| 0.103 | Display/Attributes/Animation Cues | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.104 | Display/Attributes/Centers | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.105 | Display/Attributes/Normals | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.106 | Display/Attributes/Polygon Normals | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.107 | Display/Attributes/Relations | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.108 | Display/Attributes/PolyMesh Boundaries and Hard Edges | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.109 | Display/Attributes/PolyMesh Hulls | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.110 | Display/Attributes/Weight Maps | Toggle the active Blender viewport overlay; native display semantics may differ |
| 0.111 | Display/Attributes/Name | Toggle the named Blender visibility property on selected objects |
| 0.112 | Display/Attributes/XRay Surfaces | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.113 | Display/Ghost/Unghost Selection | Blender In Front visibility; not Softimage ghost material rendering |
| 0.114 | Display/Unghost All Objects | Clear Blender In Front on editable scene objects; does not remove XSI ghost materials |
| 0.115 | Display/Hide/Unhide Selection | Toggle Blender viewport hide on current selection; hidden objects are deselected, so use Undo or Outliner to reveal them |
| 0.116 | Display/Display Options (All Cameras) | Blender settings dialog for the current viewport only; does not edit all XSI camera properties |
| 0.117 | Display/Visibility Options (All Cameras) | Blender settings dialog for the current viewport only; does not edit all XSI camera properties |
| 0.118 | Display/Frame Rate (All Cameras) | Blender settings dialog for the current viewport only; does not edit all XSI camera properties |
| 0.119 | Edit/Create Group | Named Blender collection; native selection-group display, filtering and membership rules differ |
| 0.120 | Edit/Add to Group | Add selection to a chosen Open XSI collection; retains other collection membership |
| 0.121 | Edit/Remove Group | Delete an Open XSI collection while retaining objects and child collections |
| 0.122 | Edit/Remove from Group | Remove collection membership while preserving scene objects |
| 0.123 | Edit/Create Transform Group | Parent selection under a Blender Empty at bounding-box center; XSI model/hierarchy rules and hidden-null display differ |
| 0.124 | Edit/Remove Transform Group | Remove selected transform-group Empty or selected children's group, preserving child world transforms |
| 0.125 | Edit/Create Cluster | Blender vertex group on selected mesh vertices (all vertices in Object mode); edge, polygon and multi-object clusters are not implemented |
| 0.126 | Edit/Add to Cluster | Add selected vertices to active Blender vertex group with weight one |
| 0.127 | Edit/Remove Cluster | Delete active Blender vertex group; native cluster/operator relationships differ |
| 0.128 | Edit/Remove from Cluster | Remove selected vertices from active Blender vertex group |
| 0.129 | Edit/Info Scene... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.130 | Edit/Info Selection... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.131 | Edit/Info Geometry... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.132 | Edit/Model/Make Referenced Model Local | Make selected linked Blender objects, data and materials local; does not read XSI reference models |
| 0.133 | Edit/Operator/Freeze Operator Stack | Convert selected Blender mesh objects to evaluated mesh data; destructive and not XSI construction-region freezing |
| 0.134 | Model/Get/Primitive/Curve/Arc | Create an editable Blender curve primitive; construction and parameterization differ from XSI |
| 0.135 | Model/Get/Primitive/Curve/Spiral | Create an editable Blender curve primitive; construction and parameterization differ from XSI |
| 0.136 | Model/Get/Primitive/Curve/Square | Create an editable Blender curve primitive; construction and parameterization differ from XSI |
| 0.137 | Model/Create/Curve/Draw Cubic by CVs | Creates an editable Blender starter curve; native interactive drawing and knot semantics differ |
| 0.138 | Model/Create/Curve/Draw Cubic by Bezier-Knot Points | Creates an editable Blender starter curve; native interactive drawing and knot semantics differ |
| 0.139 | Model/Create/Curve/Draw Cubic by Knot Points | Creates an editable Blender starter curve; native interactive drawing and knot semantics differ |
| 0.140 | Model/Create/Curve/Draw Linear | Creates an editable Blender starter curve; native interactive drawing and knot semantics differ |
| 0.141 | Model/Modify/Curve/Add-Point Tool by Bezier-Knot Points | Blender selected control-point extrusion, not native XSI add-point interaction |
| 0.142 | Model/Modify/Curve/Add-Point Tool by Knot Points | Blender selected control-point extrusion, not native XSI add-point interaction |
| 0.143 | Model/Modify/Curve/Align Bezier Handles Back to Forward | Align opposite selected Bezier handles, retaining their lengths; native knot handling is unverified |
| 0.144 | Model/Modify/Curve/Align Bezier Handles Forward to Back | Align opposite selected Bezier handles, retaining their lengths; native knot handling is unverified |
| 0.145 | Model/Modify/Curve/Clean | Reduce selected Bezier control points using Blender decimation at 0.5; not native curve cleanup tolerances |
| 0.146 | Model/Modify/Curve/Raise Degree | Raise Blender NURBS order by one, maximum six; shape preservation is not guaranteed |
| 0.147 | Model/Modify/Curve/Stitch | Blender Make Segment between selected spline endpoints; not native tolerance stitching |
| 0.148 | Model/Create/Curve/Extract from Subcurves | Separate selected Blender control points into a new curve object |
| 0.149 | Model/Create/Curve/Extract from Edges | Copy each selected mesh edge into a separate linear spline; source mesh retained, connected spline reconstruction is not implemented |
| 0.150 | Model/Modify/Deform/Quick Stretch | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.151 | Model/Modify/Deform/Bulge | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.152 | Model/Modify/Deform/Wave | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.153 | Model/Modify/Deform/by Curve | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.154 | Model/Modify/Deform/by Lattice | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.155 | Model/Modify/Deform/Shrink Wrap | Editable Blender modifier; parameters, axes and evaluation differ from XSI |
| 0.156 | Model/Get/Primitive/Camera/Orthographic | Create a Blender camera with specified projection/lens; native XSI camera presets and framing differ |
| 0.157 | Model/Get/Primitive/Camera/Telephoto | Create a Blender camera with specified projection/lens; native XSI camera presets and framing differ |
| 0.158 | Model/Get/Primitive/Camera/Wide Angle | Create a Blender camera with specified projection/lens; native XSI camera presets and framing differ |
| 0.159 | Model/Get/Primitive/Camera/More... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.160 | Model/Get/Primitive/Light/Neon | Blender rectangular area light, not the native Softimage light primitive |
| 0.161 | Model/Get/Primitive/Light/More... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.162 | Property/Display | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.163 | Property/Transform Setup | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.164 | Property/CustomColor | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.165 | Property/Geometry Approximation | Blender subdivision modifier; not the complete XSI Geometry Approximation property |
| 0.166 | Property/Color At Vertices Map | Creates a Blender corner color attribute; XSI map projection semantics are not reproduced |
| 0.167 | Property/Weight Map | Blender vertex group weights, not an XSI weight-map property |
| 0.168 | Property/Annotation | Text object used as a scene label; not the native Annotation property/editor |
| 0.169 | Model/Modify/Component/Set User Normals/Average | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.170 | Model/Modify/Component/Set User Normals/Vertex | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.171 | Model/Modify/Component/Set User Normals/Polygon | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.172 | Model/Modify/Component/Set User Normals/Invert | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.173 | Model/Modify/Component/Set User Normals/Normalize | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.174 | Model/Modify/Component/Set User Normals/Reset | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.175 | Model/Modify/Component/Set User Normals/Set Value... | Blender custom corner normals on selected vertices (all in Object mode); not native normal-editor parity; vertex selection only, object-space unit vectors, no distance-threshold merging or native normal stack |
| 0.176 | Model/Modify/Component/Proportional | Toggle Blender proportional editing; native falloff and interaction differ |
| 0.177 | Model/Modify/Component/Proportional Setup... | Blender workflow equivalent; exact Softimage behavior remains unverified |
| 0.178 | Model/Modify/Component/View Plane Proportional Transform Tool | Blender move tool with View orientation and proportional editing |
| 0.179 | Model/Modify/Component/Mark Hard Edge/Vertex | Mark selected Blender edges sharp; native hard-vertex behavior is not implemented |
| 0.180 | Model/Modify/Component/Set Edge/Vertex Crease Value | Set Blender crease_edge and crease_vert attributes on selected mesh components, range zero to one |
| 0.181 | View/Animation/Weight Editor | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.182 | View/Animation/Shape Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.183 | View/Animation/Keying Panel | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.184 | View/Animation/Keyable Parameters Editor | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.185 | View/General/Mini Transform Panel | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.186 | View/General/Scene Search | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.187 | View/General/Scene Layer Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.188 | View/General/External Files Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.189 | View/Rendering/Texturing/Material Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.190 | View/Rendering/Texturing/Material Panel | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.191 | View/Rendering/Texturing/Render Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.192 | View/Animation/Cache Manager | Bounded Blender inspector; not a full reconstruction of the named XSI editor |
| 0.193 | Render/Pass/Edit/New Pass/Diffuse | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.194 | Render/Pass/Edit/New Pass/Reflection | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.195 | Render/Pass/Edit/New Pass/Refraction | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.196 | Render/Pass/Edit/New Pass/Shadow | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.197 | Render/Pass/Edit/New Pass/Ambient | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.198 | Render/Pass/Edit/New Pass/Glow | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.199 | Render/Pass/Edit/New Pass/Highlight | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.200 | Render/Pass/Edit/New Pass/Ambient/Diffuse | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.201 | Render/Pass/Edit/New Pass/Volumic | New Blender View Layer with these render outputs enabled; not an XSI pass shader or composited pass |
| 0.202 | Display/Reset (All 3D Views) | Restore saved Open XSI viewport and camera homes in all modeling views; exact native home definitions remain unverified |
