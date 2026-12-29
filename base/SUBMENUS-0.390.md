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
