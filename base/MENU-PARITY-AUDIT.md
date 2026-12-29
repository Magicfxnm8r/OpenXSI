# Menu and property-editor parity audit - 0.468

All 1284 distinct retained/runtime routes were inventoried. 989 installed native SPDL files and 10076 parameter declarations were indexed. This is an inventory and gap assessment, not 1284 successful live comparisons. No route is marked fully native-equivalent.

## What the check establishes

- Labels/order are compared with the retained Softimage menu catalog, whose provenance is inherited. This is not a new live capture of every native menu.
- Factory SPDL files supply parameter labels/types/ranges/enums/groups and hashes. Includes are recorded; runtime logic, dynamic layouts, localized resources and operator effects require separate checks. Exact-title definition matches are candidates, not verified command-to-dialog bindings.
- Every route records content, appearance and operation status separately. Operator families using generic Blender property dialogs are flagged for visual review; this is not a live check of every branch in those operators. Mapping counts do not establish parity.
- Sphere retains its earlier evidence. Seven polygon primitive editors now use the shared compact canvas, fresh native parameter/mesh samples and rendered previews. Native PPG pixel parity and remaining dialogs are unverified.

## Catalog deviations

Current sequence deviations: 0. Branches: . These are retained-catalog comparisons, not fresh native UI observations.

## Largest UI/operator families to review

- unavailable: 242 routes
- openxsi.modeling_complete: 104 routes
- openxsi.animation451: 100 routes
- openxsi.menu_equivalent: 84 routes
- openxsi.particle_workflow: 83 routes
- openxsi.animate: 51 routes
- openxsi.animate_expand: 50 routes
- openxsi.polygon_command: 43 routes
- openxsi.hair_workflow: 41 routes
- openxsi.interface_batch30: 30 routes
- openxsi.render_tool: 29 routes
- openxsi.display: 26 routes
- openxsi.primitive_parameters: 22 routes
- openxsi.simulation: 22 routes
- openxsi.extension450: 15 routes
- openxsi.model_reference: 13 routes
- openxsi.texture_workflow: 13 routes
- openxsi.construction_refine: 12 routes
- openxsi.render_settings: 12 routes
- openxsi.optional_panels: 12 routes

## Required gate for each menu/dialog

Record native labels/order/separators, tabs/groups, field types, defaults, hard/slider ranges, enum contents and enable rules, dimensions/spacing/colors/icons, keyboard/mouse behavior, live update, cancel/Undo, and resulting geometry/animation. Keep documented facts, direct observations, implementation choices and unresolved differences separate. A native fixture and side-by-side image are required before marking a dialog matched. Do not substitute a count of mapped entries or a successful Blender-only test.

Start with the primitive property editors, then shared property/transform dialogs, Model creation/modification, Animate, Render, ICE, Simulate and Hair. Do not add more bulk menu mappings while hiding these existing parity gaps.
