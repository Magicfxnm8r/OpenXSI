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
