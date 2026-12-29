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
