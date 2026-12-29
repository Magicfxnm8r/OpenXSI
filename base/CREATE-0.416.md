# OpenXSI 0.416: Model / Create audit and fixes

All six Create categories were inventoried: Curve, Surf. Mesh, Poly. Mesh, Skeleton, Model and Text. The retained catalog contains **81 original leaf entries**, plus **55 separately labeled supplemental tools**. All now have routes. This is route coverage, not a statement that all menus, gestures or results match Softimage. The CSV records every path, operator and existing limitation note. Earlier 0.415 files are hash-verified unchanged.

## Changes

**Create / Poly. Mesh / Boolean** now opens an operand dialog and creates a separate result for Union, Intersection and Difference. Difference is explicitly First Mesh minus Second Mesh. The dialog defaults First Mesh to Blender's active selected mesh; Blender does not expose the full historical selection order, so users should check the named operands. Missing operands can be chosen in the dialog. Source meshes are retained, and the optional Hide Inputs in Viewports control defaults on. Render visibility is unchanged: hidden source geometry can still render until the user changes its render visibility. Result material slots are cleared. The first operand's evaluated geometry and transform are captured at creation; the second remains a live Exact Boolean modifier operand. Later changes to the first source require recreating the result. This is not native generator history. Open/self-intersecting meshes retain Blender solver limitations. Empty/zero-scale/same-object inputs are rejected.

**Modify / Poly. Mesh / Boolean** retains the existing in-place modifier workflow. It now rejects Edit mode before changing anything and rolls back newly added modifiers if setup fails. Create and Modify no longer share the incorrect in-place Create behavior.

**Create / Curve / Fillet Intersection** now creates an independent sampled circular arc tangent to two intersecting straight, two-point open Poly splines. Radius, tolerance, arc segments and side reversals are exposed. Parallel, skew and too-short chosen sides are rejected. General Bezier/NURBS curve fillets, source history, native trimming/picking and exact native property-editor appearance are not implemented. Unlike Softimage's documented failed-fillet unit-circle fallback, this tool cancels with an explanation.

**Create / Surf. Mesh / Fillet Intersection** now creates an independent sampled polygon strip between planar evaluated inputs, bounded by their overlapping intersection span. Side reversals and radius select the corner. Use rectangular planar patches with sufficient room for the radius; arbitrary boundaries are not trimmed. Nonplanar or parallel inputs are rejected. This is a bounded planar counterpart, not the native general NURBS fillet surface solver, continuity controls, trimming or live history.

**Create / Text / Curves** now uses the text dialog and converts to editable curve outlines rather than leaving a Blender FONT object. Planar and Solid Mesh text retain their existing mesh outputs. Fonts, native text tessellation and history still differ.

## Evidence and tests

Installed Softimage 2015 SP2 13.2.163.0 was queried using a dedicated, self-closing batch worker. Its command definitions distinguish BooleanGenUnion/Intersection/Difference via ApplyGenOp from the ApplyTopoOp modification commands. The worker's successful atomic result and probe are retained. Native startup logs contain unrelated installed third-party plugin errors; the probe itself succeeded. This was command-schema evidence, **not fresh native Boolean geometry or visual parity testing**.

The installed offline guide's Performing Boolean Operations on Polygon Meshes documents a new Create result, first-minus-second difference order, retained/manageable generator inputs and no inherited materials. Creating Curves from Other Objects and Building Surfaces document the respective native fillet operations. Source references and hashes are retained below. The new dialogs use Blender widgets; no native visual match is certified. The Boolean screenshot was inspected for readable controls. No fresh side-by-side native PPG comparison was performed.

Passing checks:
- New Boolean semantic fixtures: three operation volumes on overlapping cubes, separate result, preserved sources, hidden inputs, empty result material slots, invalid operand and Edit-mode rejection.
- New fillet/text fixtures: arc endpoints and constant radius, planar strip topology/source preservation, parallel-curve rejection, Text Curves output type.
- Five automated desktop checks: Object-mode availability/dialog, Escape cancellation, actual confirmation, Undo with restored source visibility, Redo. Disposable Blender worker closed itself.
- Modeling completion: 484 assertions, 89 tested actions, 10 interactive actions still pending across the broader suite.
- Surface construction: 26 checks; supplemental workbench: 50 recipes / 246 checks; retained native construction fixture replay: 7 checks; model references: 20 checks. Retained native replay is distinct from rerunning Softimage geometry comparisons.
- Current menu and parity inventories refreshed. Full native-certified route count remains zero.

Not every Create leaf received a new independent interaction fixture. Drawing tools and inherited bounded construction/skeleton counterparts retain the explicit differences in the CSV and existing reports. In particular, native interactive curve drawing, skeleton solvers/effectors, general NURBS surface history, exact property layouts and all source-dependency semantics remain unfinished. This build must not be described as completion of all Create-menu parity.

Use only **Launch-OpenXSI.cmd**. Blender 5.2 baseline, 5.3 planning note, six-main-interface-only main menu bar, deferred native .scn support and deferred Product Help authoring are preserved.
