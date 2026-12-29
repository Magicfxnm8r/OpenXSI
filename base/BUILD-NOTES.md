# Texture map and projection workflows — 0.394

This release implements thirteen bounded counterparts from the previous 35 disabled entries: all ten Texture Map entries, plus Create New Projection..., Camera Projection and Unique UVs (polymesh). Twenty-two entries remain disabled. It does not finish all 35, the native property editors, or full native behavior. DISABLED-READINESS-0.394.csv records a specific gate for each remaining entry.

## Using the new entries

Choose Model > Get > Property > Texture Map > a projection type on editable polygon meshes. XY/YZ/XZ, Cylindrical, Spherical, Spatial, Cubic and UV add the tested static projection and an associated reusable image-lookup shader group. Camera uses the perspective scene camera and preserves full projective UVW/depth. Existing UVs and assigned materials are retained; no authored shader is automatically rewired. Repeated maps receive unique names with numeric suffixes.

To select a still image, select one mesh and choose Texture Map > Texture Map. Pick the existing map in the Texture Map list, or leave (new map) to create an independent blank map. Choose an already loaded Image Clip Name or enter a New Image File path, choose the Projection List entry, and set Repeats, Alternate and UV Remap for U/V. OK applies the changes; Cancel leaves graph/data unchanged. Invalid values keep the form open with an error. Existing map edits update the same node group so shader consumers retain their connections. External graph edits, duplicate map identifiers and mismatched owners are guarded to preserve authored data.

The map is an actual ShaderNodeTree named OpenXSI Map - followed by its name. In Blender's Shader Editor, add that node group and deliberately connect its Color/Alpha output to the desired material input. This corresponds to the documented native Map Lookup use; it is not automatic material assignment. Node groups and still images persist in .blend files. Map references use UUIDs, so renaming the node group preserves the owner reference. Graphs retain fake users to keep unassigned maps available; deleting an owner does not automatically purge its reusable graph. File images retain their file references unless packed separately.

Create New Projection... opens a compact Type chooser for the eight retained factory modes plus perspective Camera Projection. It creates new UV/UVW layers after OK. It does not expose every native support/fitting/type option. Unique UVs (polymesh) opens Low U/V, Width/Height and Space U/V controls. The new generator places an independent planar chart for each nondegenerate planar polygon in a disjoint grid within the requested rectangle, with per-face aspect preserved. It is a working nonoverlap generator, not a reproduction of native packing, island joins or relative texel density. Each selected mesh receives its own layout; this is not a combined multi-object atlas. Nonplanar faces and excessive spacing are rejected before changes.

## Camera projection

Softimage's camera fixture stores homogeneous (u*depth, v*depth, depth), not just ordinary two-component UVs. Camera Projection stores that full corner-vector attribute and a normalized UV layer for inspection. Camera image-map groups read the full attribute and divide in the shader after interpolation; this prevents distortion on slanted faces. A CPU-rendered continuous gradient verifies the image stays in screen coordinates across varying depth. Ordinary UV-only material consumers do not perform this projective division; use the associated map group when that behavior is required.

Camera operations use the perspective scene camera rather than a native camera-picking session. Orthographic/panoramic cameras and vertices on/behind the camera plane are rejected. The coordinates are static snapshots; moving the camera/object or changing render aspect later does not regenerate them. Native camera/support history, broad camera calibration and other projection fit modes are unfinished. The normalized UV layer and full camera attribute are separate snapshots; manual UV-layer edits do not synchronize the projective attribute.

## Evidence and limits

A fresh Softimage 2015 SP2 13.2.163.0 batch ran eight Create2DMapWithProjection variants, capturing real TextureProp defaults and UVReference bindings. Runtime UV Remap Min defaults are zero even though shipped SPDL declarations show one; the implementation follows the observed values. A separate native camera case compares all cube-corner homogeneous values within 0.00002; maximum error is about 0.00000182. A fresh GenerateUniqueUVs cube fixture records the native result, while the replacement is tested against the nonoverlap goal rather than its exact packing coordinates. Source hashes, successful probes and data are under reference/. Failed exploratory probes are not counted as successful operation evidence. All dedicated workers closed after atomic export or their bounded timeout.

There are 59 map/UV data and preservation checks, three CPU image-lookup render checks, eight camera checks including the native comparison and slanted-plane render, 82 self-closing desktop checks, and twelve passing inherited suites. Actual menu events cover all ten Texture Map entries and the three projection entries. Dialog events test Cancel, validation, existing-map edits and Undo/Redo. Inherited suites cover menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity, workflow_states, submenus, primitive_behavior, projection_native, projection_behavior, userdata and implicit. Save/reopen, authored UV/material/shape/weight preservation, ambiguous UUID protection and later-target rollback are checked. Blender dialog/menu screenshots were inspected. No fresh native side-by-side PPG screenshot or manual interactive native review was performed.

The shader uses Blender image color space/filtering and a chosen repeat/alternate/remap graph: first multiply the UV by Repeats, then fractional wrapping or ping-pong alternation, then Min + (Max-Min) times that coordinate. This is an explicit OpenXSI implementation choice, not a freshly verified native image-evaluation formula. A native render comparison of filtering, remap order, seams and image colors is still needed. Native projected maps reference the noIcon placeholder clip by default; these maps start with no image instead. Native image previews/playback, sequences/movies/tiled clips, W controls, clip management and mappable particle/hair/ICE parameters are unfinished. This editor supports still-image shader lookups on polygon meshes. Existing periodic projection U/tile allowances from 0.391 remain relevant, especially with non-integer repeats/alternation. Remap/repeat magnitudes are bounded to 100,000 and unique-layout values to 1,000,000.

Node graphs and UVW data are functional Blender data, not stand-in metadata. However, native clip serialization, every native command option, support/history relationships and full appearance are not reconstructed. No route is certified fully native-equivalent. The eleven implicit helpers added in 0.393 also retain their creation-only limitations.

## Work on the remaining entries

Native preset observations now cover all eleven Control Object labels and Bone. These are parameter/preset observations, not simulations or deformer tests. Wind exposes velocity and flow viscosity; Vortex has radial and attenuation controls; Turbulence includes temporal frequency, complexity and noise choices. Renaming a Blender force or creating an inert gizmo would not implement those behaviors. Wave/Volume Deform need their geometry bindings as well. Those eleven entries and Bone remain disabled.

All four Store in Override entries remain disabled. The native source stores local properties from a hierarchy; this is not merely saving a visibility/material snapshot. Batch UI commands reach an unsupported InspectObj call, and follow-up direct API diagnostics do not establish evaluated override precedence or complete material/approximation entries. Visibility API storage was called successfully, but correct entry/evaluation behavior is unverified. No equivalent engine has been added. Extract from Surface needs its native isoline/trim selection and NURBS dependencies; Brush Properties needs brush-unit/context and painting comparisons. Connect to Projection, Connect to Support and Constrain Support to Bounding Box need persistent shared/support relationships. Contour Stretch UVs needs its actual contour workflow. They remain explicit work, not generic substitutes.

The requested queue is now 22 disabled entries: Extract from Surface (1), Control Object (11), Implicit Bone (1), Brush Properties (1), Store in Override (4), and live-support/contour Texture Projection commands (4). Native Modeling/shared-property coverage is 397 leaves: 354 bounded mapped counterparts and 43 disabled. Six Boolean aliases and 55 supplemental tools stay separate. Mapping counts are not completion counts. Earlier 0.393 files are hash-verified unchanged. Blender 5.2 remains the runtime; the 5.3 planning note and deferred Product Help preference remain intact.

---

# Implicit creation helpers — 0.393

Eleven entries from the prior 46 disabled operations now create non-rendering wire helpers: Arc, Circle, Cone, Cube, Cylinder, Disc, Grid, Sphere, Spiral, Square and Torus, under Model > Get > Primitive > Implicit. Thirty-five operations in that queue remain disabled. These eleven entries support creation only. Their full native operation, property editors and viewport appearance remain unfinished; enabling them is not a native-parity certification.

## What is created

Each entry creates a separate Blender Curve object at the world origin, selects it and makes it active. The 3D cursor is intentionally ignored to follow native origin placement. Earlier objects are retained. Helpers have no bevel/extrusion, no path-animation behavior, and hide_render enabled. They can be selected, transformed, renamed and saved. Repeated commands create separate uniquely named objects. Global Undo/Redo removes/restores the helper.

Arc, Circle, Spiral and Square are 257-point polygonal samples of the freshly converted native NURBS curves. Cone, Cube, Cylinder, Disc, Grid, Sphere and Torus use line splines for every edge of the native default polygon conversion. Coordinates are rotated from native Y-up into Blender Z-up. These are sampled creation snapshots, not analytic native implicit objects. Polygon conversion edges can differ substantially in density and structure from native viewport glyphs. Curves are sampled approximations between native samples; exact continuous curves are not claimed.

The factory parameters are preserved in the reference evidence. They are not exposed as editable properties that pretend to drive geometry. Native GetPrim automatically inspects the primitive, while this release creates the helper without opening a substitute parameter dialog. The native implicit property editors, live parameter regeneration/animation/history, native conversion operations, shader/constraint/ICE semantics and path behavior remain unfinished. Manual Blender curve edits are ordinary authored edits and are not overwritten by this module. Bone stays disabled: its additional primary/shadow display parameters and bone-specific behavior are not reconstructed. No renderable surface primitive or armature is silently substituted for it.

## Evidence

Softimage 2015 SP2 13.2.163.0 supplied fresh GetPrim parameter captures for all twelve listed implicit presets, including Bone. A separate successful probe converted eleven shapes with the same SIConvert commands used by the installed primitive scripts. Four were converted to NURBS curves and evaluated across their knot ranges; seven were converted to polygon meshes and their point/edge arrays captured. Both dedicated workers closed after atomic export. Native implicit primitives themselves report no ordinary point geometry; converted data is an implementation reference, not a capture of their viewport drawing. Source declarations, observations and the chosen Blender representation are separated in reference/implicit-provenance-393.json. The reference contains fixture data and probe scripts, with source hashes; no Autodesk executable or SPDL source is redistributed.

71 data checks pass. All eleven actual operator outputs replay the recorded converted coordinates within 0.00001 after axis rotation. Tests cover active selection, world-origin placement, non-rendering settings, source geometry/UV/shape/weight/material preservation, malformed-reference rejection without leaked datablocks, Edit-mode rejection, Bone staying disabled, and save/reopen persistence. 67 self-closing desktop checks pass using actual menu keyboard events, dispatch and Undo/Redo for every shape. Eleven inherited suites pass: menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity, workflow_states, submenus, primitive_behavior, projection_native, projection_behavior and userdata.

The rendered Blender menu and helper overview were inspected. No fresh native side-by-side menu/glyph/PPG capture or manual interactive native review was performed. Native labels/order retain the earlier compiled-template provenance. The default-conversion replay establishes coordinate import, not visual equivalence or native implicit behavior. There are no fully native-certified routes.

## Remaining work

The 35 disabled operations are Extract from Surface (1), Control Object (11), Implicit Bone (1), Brush Properties (1), Store in Override (4), Texture Map (10), and Texture Projection (7). OPERATIONS-REMAINING-0.393.md lists every exact path. The eleven creation-only implicit entries added here also need their native editors, analytic semantics and visual comparisons before completion.

Native Modeling/shared-property coverage is 397 leaves: 341 bounded mapped counterparts and 56 disabled. Six Boolean aliases and 55 supplemental tools remain separate. Mapping counts are not completion counts. No recovered compiled-template submenu content gap has returned. Earlier 0.392 files are hash-verified unchanged. Blender 5.2 is the runtime; the 5.3 planning note and deferred Product Help preference remain intact.

---

# User Data Map operations — 0.392

Five commands from the 51-operation queue now have bounded working counterparts under Model > Get > Property > User Data Map: New Template, New Template Parameter, New Templated Data Map, Set User Data Value and Edit User Data Value. Forty-six operations from that queue remain disabled. This is one real release, not 51 artificial builds.

## Use

1. Select an editable object in Object mode and choose New Template. New Template Parameter adds Float, Integer, Boolean or String fields. Without a template it creates CustomPset automatically. Names receive numeric suffixes on duplicates. Numeric fields use hard ranges and optional UI slider ranges.
2. On a polygon mesh with a nonempty vertex-group point cluster, choose New Templated Data Map. Select an existing nonempty template, a name and a point cluster. A template can live on another object. The new map initially contains no initialized component records.
3. Enter mesh Edit mode and select vertices inside the cluster. Choose Set or Edit User Data Value, and choose the map if several cover that selection. Unset components show template defaults without being initialized. The first selected point, in ascending Blender index order, supplies a complete record. OK writes all fields to every selected point; Cancel writes nothing. This overwrites the other selected points' complete records, as documented by Softimage.
4. Successful component writes return to Object mode so Blender's global Undo can restore these object-level records. The form states this explicitly. Undo/Redo is tested there. Re-enter Edit mode to edit another component selection. Cancel preserves Edit mode. This mode transition differs from Softimage and is not presented as native parity.

## Preservation and bounded implementation

Templates are real typed object custom-property groups plus a JSON schema. Maps store sparse typed records, UUID template references and captured cluster membership/topology in OpenXSI JSON on their object. Save/reopen retains records and Unicode strings. Vertex movement and template-owner renaming retain access. Template structure is locked once referenced, following the native warning against schema changes. Missing templates preserve records but block inspection; changed topology, cluster membership or cluster names block editing rather than silently reassign data. Restoring the captured structure restores access.

Only point clusters represented by existing vertex groups are supported. Edge, polygon, sample, NURBS and native binary-blob maps, binary interchange, arbitrary custom types, native picking sessions and ICE integration remain unfinished. This build supports 24 scalar fields per template, strings up to 65,536 characters and 16 MiB of new record data per write. Parameter names use ASCII identifiers up to 40 characters. Templates must have at least one field to create a map. Native empty-template behavior and general parameter-set editing are not fully reconstructed. Component data is not animated. Shift+P is not newly bound.

Changes validate before record writes; commit failures roll back this tool's metadata and typed properties. Unrelated object data is left alone. Renaming a vertex group currently blocks access because this build has no stable group UUID. Topology checks compare indexed connectivity, not geometric correspondence after arbitrary index-preserving edits. Other editing tools do not automatically propagate or interpolate records. Unsupported menu entries remain grey.

## Evidence and tests

The installed Softimage 2015 SP2 API produced a fresh cube fixture with cluster points 0, 2 and 5, four scalar types, empty initial entries, two distinct populated entries and one untouched point. A scripted complete-record multi-write reproduces the documented first-component rule. This is a native API observation plus documented interaction behavior, not a native dialog event test. The successful probe, result and source fingerprints are retained under reference/. Failed exploratory probes remain outside the release and are not counted as successful evidence. The dedicated worker closed after atomic export.

33 data/preservation checks pass, including native fixture replay, range/type rejection, rollback, cross-object templates, topology/membership guards and save/reopen. Fifteen self-closing desktop checks pass using real keyboard/mouse events in all five custom forms, actual toolbar-command dispatch, Cancel, Set/Edit and Undo/Redo. Ten inherited suites pass: menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity, workflow_states, submenus, primitive_behavior, projection_native and projection_behavior. The new userdata suite is an eleventh passing suite in the regression runner.

The compact forms share the reviewed native-style primitive palette and controls and use native documented field labels. Rendered Blender forms were inspected. No fresh side-by-side native PPG screenshot was captured, so appearance remains unverified. Existing native menu-template provenance is retained; this is not a fresh capture of plug-in-expanded native menus. No route is fully native-certified.

The native Modeling/shared-property catalog has 397 leaves: 330 bounded counterparts, 67 disabled. Six Boolean aliases and 55 supplemental tools stay separate. The requested queue now has 46 remaining: Extract from Surface (1), Control Object (11), Implicit (12), Brush Properties (1), Store in Override (4), Texture Map (10), Texture Projection (7). All earlier builds are preserved. Blender 5.2 remains the runtime and the 5.3 planning note is retained.

---

# Work on the 59 recovered operations — 0.391

Eight Texture Projection entries now create static, native-derived UV/UVW coordinates: Planar XY, Planar YZ, Planar XZ, Cylindrical, Spherical, Spatial, Cubic and UV. This implements eight bounded counterparts from the requested 59; 51 remain disabled. It does not finish native projection editing/history.

## Behavior

Choose Model > Get > Property > Texture Projection with editable polygon meshes selected in Object mode. Each selected mesh receives a uniquely named Texture_Projection UV layer and a matching corner-domain vector attribute named after the layer with ::UVW appended. The latter retains all three coordinates, including Spatial W. Existing UV maps, render-map selection, material slots, mesh geometry, object transforms, shapes, weights and component selection are retained. The new layer becomes the active UV editor layer; material node trees are not rewritten. Repeated commands add new layers.

The fit is a static snapshot in object coordinates, using the agreed inverse Blender-to-native axis conversion. Planar XZ and YZ include the native axis flips. Cylindrical and spherical generation include branch-cut and axis/pole handling. Cubic orientation is selected per face. Polygon-mesh UV follows the tested native default spherical fallback; NURBS UV parameterization is not supported.

All selected targets are computed before any layer changes. A later failure rolls back prior commits. Linked/read-only or shared mesh data, non-Object mode, full eight-layer UV capacity and animated OpenXSI primitive generators are rejected. Non-mesh selection is left untouched. The linked/support, camera, unique-UV and contour workflows remain disabled.

## Important limits

- These are static coordinate generators. Native texture-support objects, support fitting/editing sessions, automatic re-evaluation after modeling, native UVW SRT/wrap controls, projection property editors and native shader wiring are not reconstructed. No generic Blender dialog is presented as a native editor.
- Native comparisons permit one integer U shift for an entire face on periodic modes. This retains the tested wrapping/interpolation relationship, but exact unwrapped tile offsets can differ. Clamped textures and UDIM tile selection can therefore differ; full unwrapped native equivalence is not claimed.
- Full UVW attributes and 2D UV layers are snapshots. Later manual edits to one representation do not automatically synchronize the other.
- Static projections on generated OpenXSI primitives block subsequent geometry regeneration so it cannot erase the new UV/UVW data. Both the generated UV layer and its ::UVW attribute must be removed before rebuild protection releases. This differs from native construction-history propagation. Primitive generators with parameter animation/drivers are rejected at projection time rather than silently freezing their animation. Object transform animation is unaffected.
- Other native fit modes, transformed texture supports, groups/child expansion, NURBS, unusual/degenerate topology and broad shader evaluation remain outside the verified scope.

## Native evidence and checks

A dedicated Softimage 2015 SP2 worker ran CreateProjection with object-relative fitting and the factory spherical polygon fallback. It captured 32 cases: Cube, Sphere, Grid and an off-center stretched Cube, each with all eight projection types. The worker was closed after its atomic result. reference/native-projections-391.json contains points, faces, sample indices and UVW arrays. Native SDK enums, Texture.vbs and c3duvprojectiondef.spdl are separately fingerprinted in reference/projection-provenance-391.json. Their declarations support implementation choices; they do not establish a completed property editor.

All 32 native cases pass for the algorithm, operator-generated 2D UV data and stored corner UVW data, within 0.00002 and the documented face-wide periodic U allowance. There are 79 preservation/context/rejection/atomic-rollback checks and 57 self-closing desktop checks. The desktop checks dispatch each entry through the actual menu, verify the selected operation and test Undo/Redo. Eight inherited suites passed: menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity, workflow_states, submenus and primitive_behavior. The enabled menu screenshot was visually inspected. No fresh native menu/PPG screenshot match or manual interactive native review is claimed.

## Remaining queue

Of the requested 59 operations, 51 remain: Extract from Surface (1), Control Object (11), Implicit (12), Brush Properties (1), Store in Override (4), Texture Map (10), Texture Projection (7), and User Data Map (5). OPERATIONS-REMAINING-0.391.md lists every exact path.

The native Modeling/shared-property catalog remains 397 leaves: 325 bounded counterparts and 72 disabled. Six legacy Boolean aliases and 55 supplemental Modeling tools are separate. No submenu content gaps were reintroduced; no route is certified fully native-equivalent. Earlier releases are unchanged. Blender 5.2 remains the runtime, with the Blender 5.3 planning note retained.

---

# Nine Modeling submenu gaps — 0.390

All nine previously unrecovered Modeling/shared-property catalog gaps are now resolved against the installed Softimage 2015 SP2 compiled Model-toolbar menu template. Eight are real popups; Extract from Surface is a command, not a popup. This is catalog recovery, not completion of every operation exposed by those menus.

## Recovered menu structures

| Menu | Commands | Separators |
| --- | ---: | ---: |
| Primitive / Point Cloud | 8 | 1 |
| Primitive / Implicit | 12 | 1 |
| Primitive / Control Object | 11 | 1 |
| Property / Texture Projection | 15 | 1 |
| Property / Texture Map | 10 | 0 |
| Property / User Data Map | 5 | 2 |
| Property / Map Paint Tools | 4 | 0 |
| Property / Store in Override | 4 | 0 |

The resource also corrects the Curve parent ordering: Extract Segment, Extract from Edges, Extract from Surface, Extract from Subcurves, Fit on Curve; a separator precedes Blend. Extract from Surface remains disabled because the native surface-component picker, adaptor and linked extraction history are not implemented.

## Working entries and limits

Point Cloud: Cone, Cube, Cylinder, Disc, Grid, Sphere and Torus create real Blender Point Cloud datablocks using fresh native default point samples, rotated from native Y-up to Blender Z-up. Empty creates a zero-point datablock. The display radius of 0.025 is an OpenXSI choice. Creation uses recorded factory-default geometry; editable implicit parameters, native ICE trees, native history and subsequent parameter evaluation are not reconstructed. No native fixture for Empty was captured.

Map Paint Tools: Paint Tool enters Blender Weight Paint only with an active vertex group; Paint Push Tool enters Sculpt mode with the current Blender brush; Paint Vertex Color Tool enters Vertex Paint only with an active color attribute. These are checked mode-entry counterparts. Native paint maps, push-map behavior, brush defaults, brush properties and tool-option editors remain different or unavailable. Entering these modes does not paint or alter geometry by itself.

Eleven entries are enabled. Fifty-nine newly cataloged/corrected entries remain disabled, including native implicit primitives, control-object workflows, texture support/projection connections, templated user-data maps, override stacks, Brush Properties and Extract from Surface. They are not replaced with unrelated operations. See SUBMENU-OPERATIONS-0.390.csv for every entry.

## Provenance and validation

Labels, order, separators, command/popup classification and native command IDs come from toolbarobj.dll, MENU resource 204. Source path and SHA-256 hashes are recorded in reference/native-nine-submenus-390.json. The DLL is loaded for read-only resource access; no Autodesk binary or bitmap is redistributed. Native menu accelerators are retained as metadata; accelerator execution is not newly implemented. These are compiled template observations, not a fresh live capture of dynamically expanded plug-in menus or native runtime enable rules. The earlier retained catalog is supplemented by this new source.

Fresh native Point Cloud samples are recorded in reference/native-pointclouds-390.json. The dedicated XSIBATCH worker exported its result atomically and was closed. Seven shape point counts and coordinates were checked after conversion into actual Blender Point Clouds. The mode-entry checks preserve the original mesh and transform.

146 structure, creation, context and preservation checks passed. Thirty-three desktop checks opened all eight popups and the corrected Curve parent, captured screenshots, checked Esc dismissal and exercised keyboard type-ahead, cascade navigation, command dispatch and Point Cloud Undo/Redo. Six inherited suites passed: menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity and workflow_states. The disposable Blender checks closed themselves. All nine rendered menu views were inspected; no fresh native menu screenshot comparison or manual interactive native review is claimed.

## Coverage interpretation

There are now 397 retained/recovered native Modeling/shared-property leaf paths, up from 327 because 69 popup commands and the corrected surface-extraction command are newly known. The older 333-entry ledger included six Boolean runtime aliases that were not in the retained reference catalog; those aliases remain working and are now counted separately. Of those, 317 have bounded counterparts and 80 remain disabled. The increase from 21 disabled commands exposes newly recovered work; it does not remove previously working entries. Fifty-five supplemental Modeling tools and six legacy Boolean aliases remain separate. There are zero unrecovered Modeling submenu contents in this compiled-template baseline, but full native behavior and visual parity remain unfinished. Previous primitive-editor and whole-interface limitations continue.

Run Launch-Open-XSI-Blender.cmd. Open Model > Get > Primitive or the shared Property menu. Previous releases are unchanged.

---

# Modeling menu refinement — 0.389

Seven original Polygon Mesh primitive menu paths now open compact editors: Cube, Grid, Cylinder, Cone, Torus, Disc and Icosahedron. They share the reviewed 0.388 icons, palette, tabs, collapsible groups, single-value numeric fields and unlabelled sliders. Numeric and slider edits rebuild live geometry; Esc restores pending edits/drags; local Undo and the curved toolbar button restore property snapshots. Key indicators and the key toolbar insert real parameter animation; previous/next navigate keyframes. File controls save/load OpenXSI JSON presets. These are not native Softimage preset files.

Native defaults replace Blender defaults: Cube length 8; Grid lengths 8/8 with 8/8 subdivisions; Cylinder/Cone radius 1 and height 4; Torus major/section radii 3/1; Disc inner/outer radii 2/4; Icosahedron radius 4. Cone uses the observed native vertical origin. Existing old objects/builds are not migrated. New base meshes use the established (x,y,z) -> (x,-z,y) rotation.

## Evidence and validation

Fresh owned Softimage 2015 SP2 batch runs recovered parameter defaults/hard and suggested ranges and base meshes. The workers were closed after atomic result files. Installed C3D*/prim* SPDL definitions additionally establish field labels and the Icosahedron Linear/Angular enum. Stored native metadata/mesh evidence is reference/native-primitives-389.json. The retained runner/probe files are provenance, not standalone release launchers.

32 native mesh cases pass point/face counts, positions, face connectivity and winding. Cases include defaults, subdivision changes, dimensional changes and partial U extents. One native degenerate Torus V=2 case is explicitly skipped and rejected by the implementation. There are 47 preservation/animation/rejection checks and 112 self-closing desktop checks across all seven editors. Six inherited suites passed: menu_batch, modeling_completion, modeling_behavior, polygon_primitives, sphere_parity and workflow_states.

The seven fresh client-area screenshots were inspected together. The viewport-axis leak into inspectors is fixed. Native PPG screenshots for these seven editors were not newly captured; layout is reconstructed from native declarations and the reviewed Sphere visual language. This is not pixel-equivalence or manual interactive native certification.

## Remaining differences — Modeling is still in progress

- Icosahedron frequency above 1 and Angular subdivision are rejected. The native radius declaration has an unbounded suggested range; OpenXSI deliberately uses a finite -50..50 slider while typed finite values follow the declaration.
- Torus V below 3, equal/reversed extents, degenerate Disc radii and overly large cell counts are rejected. The resource guard limits generated meshes to 262,144 cells by a conservative estimate.
- XSI-Doo-Sabin and Loop evaluation remain unavailable. Catmull-Clark/Linear selection is stored as base-mesh metadata; subdivision levels/native construction-history evaluation are not implemented here.
- Primitive parameter edits preserve transforms and materials and reject authored mesh changes, shape keys and vertex groups. Native history propagation, UV generation/preservation, topology-changing animation, full native parameter marking/locking and undo-stack semantics remain incomplete. Native preset compatibility and Product Help remain deferred. The Scene_Root inspector page is a limited navigation counterpart.
- Other Modeling editors still need the same per-dialog content, appearance and operation review. Original catalog coverage remains 312 mapped of 333 leaves, 21 disabled commands and 9 unrecovered submenu contents. Fifty-five supplemental tools are separate. No route is marked fully native-equivalent.

Launch Launch-Open-XSI-Blender.cmd and choose Model > Get > Primitive > Polygon Mesh. See MODELING-REMAINING.md and MENU-PARITY-AUDIT.csv for the remaining queue. Earlier builds are preserved.

---

# OpenXSI 0.388 — clearer Sphere toolbar icons

Refines the keyframe, curved back/revert, file/presets and Help silhouettes from Steve's sharper native screenshot. Uses heavier drawn strokes and removes hard boxes around the three rightmost icons to better follow the reference. Fixes concave icon drawing by triangulating silhouettes rather than drawing a triangle fan. Original reconstructed artwork; no Autodesk bitmap redistribution. Button positions and dispatch remain unchanged.

Reviewed the new normal-size client-area screenshot. Seventeen automated Sphere interaction checks passed with self-closing Blender 5.2 windows. Earlier data/native-fixture tests are inherited, not rerun. This is a visual refinement, not exact icon, font or operating-system titlebar parity. Help behavior remains deferred. All earlier menu/native parity limitations continue.

Baseline 0.387 files were hash-checked unchanged. Launch with Launch-Open-XSI-Blender.cmd.

---

# OpenXSI 0.387 — Sphere toolbar icons

Replaces the nine toolbar font symbols with original vector reconstructions based on Steve's two supplied Softimage screenshots. The key, previous/next, inspect-up, back/forward, revert, presets and question-mark silhouettes now use explicit filled strokes, with compact raised button borders. No proprietary bitmap artwork is copied. The existing button positions and command dispatch are unchanged.

Visual review: inspected the newly rendered Blender client area at its normal 318-pixel width against the supplied native close-up. These are closer, clearer reconstructions, not an exact pixel match. Operating-system titlebar controls remain Windows/Blender controls. The Help icon retains the previously deferred behavior; no new Help implementation is claimed.

Validation: self-closing Blender 5.2 desktop preview, 17 Sphere interaction checks and 32 Sphere data/native-fixture replay checks passed. The replay uses retained native evidence; Softimage was not rerun for this icon-only change. No new manual native interaction review or full menu parity certification. Earlier test reports are inherited evidence, not newly executed suites.

All 0.386 baseline files were hash-checked unchanged. Other documented Sphere and menu parity limitations remain. Launch with Launch-Open-XSI-Blender.cmd.

---

# OpenXSI 0.386 — native menu and property-editor parity

This release responds to Steve's side-by-side Sphere comparison. It repairs the Sphere editor and begins a native-first parity review of the entire existing interface. **It does not certify all menus or the whole Sphere editor as native-equivalent.** No additional menu mappings are counted as completed native behavior.

Run **Launch-Open-XSI-Blender.cmd**. Choose **Model > Get > Primitive > Polygon Mesh > Sphere**. The shared Primitive menu in the other workflows uses this same editor.

## Sphere corrections

- A compact custom property canvas replaces the generic Blender Properties layout. Each of the seven numeric rows has one editable value followed by an unlabelled slider, rather than two displayed copies of the number.
- Restore the native group order, flat tabs/headers, dotted leaders and tighter control spacing. Remove the extra Close footer; the ordinary window close control retains the object and its changes.
- Use the native lowercase default `sphere` and a Scene_Root / object / General caption. Toolbar icons, fonts and operating-system chrome remain approximate.
- Match native radius minimum 0.01 and slider range through 50 for new spheres. Native U/V parameter ranges are 1–16384, with slider range 1–24. As observed in the installed engine, U=1/2 still evaluates with at least 3 sections, and V=1 evaluates with at least 2. The build retains a 262,144-cell memory guard, so the full native extreme-range combinations are not supported.
- Fix partial-sphere orientation after the explicit native-to-Blender rotation `(x,y,z) → (x,-z,y)`. Eight fresh native cases compare base-mesh positions and vertex/face counts: default, radius 8, low U/V and a partial-angle case. Face winding remains outward.
- New Sphere objects store orientation schema 2. Existing objects without that marker retain their earlier geometry interpretation and small-radius values when edited; earlier assets are not silently flipped. The original 0.385 build is preserved.
- Parameter rebuilding is blocked on authored shape keys or vertex weights so a replacement mesh cannot silently discard them. This protection differs from native construction-history propagation, which is not implemented.
- Sample the warm panel and field palette from the supplied reference; exact rasterization remains unverified.
- Test numeric entry, live geometry, Escape cancellation of text and slider drags, local property undo, animation-key insertion, rename, Tab navigation, folding, tabs and window close. Opening the editor no longer changes other editors' widget colors, and idle keys cannot invoke hidden 3D transforms in the property region.

## Explicit remaining Sphere differences

The native **XSI-Doo-Sabin** option is now visible in the dropdown, but unavailable. **Use Loop for Triangles** remains unavailable. Selecting a nonfunctional algorithm is not presented as success. Those native algorithms, exact icons/font metrics/chrome, native UV ordering, all animation/context-menu/preset/hierarchy interactions, number-field scrubbing and crossed/zero angle extents have not been established as matching. Ordinary Catmull-Clark/Linear settings still refer to Blender subdivision modifiers, not a verified reproduction of every native subdivision result.

This is a corrected visual/interaction implementation with limited native numeric evidence, not an exact clone.

## Whole-interface audit

**MENU-PARITY-AUDIT.md/.csv/.json** inventory all 1,269 distinct retained/runtime routes. They separate content, appearance and operation status for every route. The audit indexes 989 installed native factory SPDL files and 10,076 parameter declarations, including labels, types, ranges, enum items and layout groups with file hashes. Definition-name matches are candidates, not verified command bindings. Includes and runtime layout logic still need per-dialog review.

Native label/order checks use the retained Softimage menu catalog. They are not new live captures of every native menu. Five sequence deviations are explicit OpenXSI/Blender supplemental sections; their presence does not prove native content parity. Generic Blender widget families are marked for review, rather than accepted because their commands execute.

The inventory is complete as a route/gap assessment. **The per-dialog native visual and operation review is not complete. No route is marked fully native-equivalent.** Start corrective work with the remaining primitive property editors, then common property/transform editors and the Model/Animate/Render/ICE/Simulate/Hair menus. For each dialog compare labels, order, field types/defaults/ranges, tabs/groups, enable rules, dimensions/spacing/icons, mouse/keyboard/cancel/Undo and resulting geometry/animation. Keep direct observations, native declarations, implementation choices and unresolved differences separate.

## Validation and reference provenance

Blender 5.2.0 LTS remains the runtime. Native fixtures use Softimage 2015 SP2 13.2.163.0, an owned batch process closed after its atomic export, and Steve's uploaded comparison. Native SPDL metadata is read from the installed factory files; original software/files are preserved. See reference/sphere-386-provenance.json and reference/native-sphere-386.json.

validation/summary.json lists actual checks. Native position/count tests and automated desktop events are distinct from visual screenshot inspection and from manual interactive native parity review. Existing animation/modeling/creation/save-reopen/workflow regressions are retained. Product Help authoring remains deferred; these are development and review notes.
