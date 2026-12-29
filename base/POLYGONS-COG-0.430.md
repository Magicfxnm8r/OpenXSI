# OpenXSI 0.430 — polygon selection and COG

Selected polygons again have a translucent red fill in Wireframe. The 0.426 grid correction disabled native face fills globally and unintentionally removed selection highlighting. A selected-face-only overlay now restores it at 24% shader alpha; unselected surfaces stay transparent and the grid remains visible. Point mode does not get polygon fills. Blender 5.2's tessellation indices are resolved to world positions before drawing. Shaded-mode selected-face theme colors are also red.

Shift-click adds polygons even while the OpenXSI Translate, Rotate or Scale tool remains active. Shift-clicking an already selected polygon retains it. Existing backface rejection remains. Running transform gestures are excluded from selection routing; ordinary arrow drags still work. Shift-drag in a transform tool is routed to additive front-facing box selection. This resolves the earlier guard that only allowed front-facing selection when no transform tool was active.

COG now toggles off and on. On selects the shared median pivot and existing shared-axis transform route. Off selects individual origins for object transforms. For mesh components, Local mode groups connected selected elements, uses each island's center and Local frame, and displays the active island's arrows. Other component orientations use the owning object's origin for rotation/scale. Adjacent selected points stay together; an unselected bridge edge does not merge selected polygon islands. Mesh COG-off transforms use the common modal transform path, including numeric input, axis constraints, cancel restoration and proportional weights. Weighted neighbors are assigned to their nearest selected island to avoid overlapping writes.

## Validation

Fifteen focused COG/tessellation checks pass: both button states, shared-axis translation/shared-center scaling, disconnected Local frames and directions, active-island arrows, independent island scaling, owning-object Global pivot/rotation, cancel restoration, polygon/point adjacency and resolved fill geometry. Twelve actual desktop checks pass: Shift-add with Local translation active, transform retention, backface exclusion, selection Undo/Redo, Shift retention, two real COG button clicks and typed COG-off scaling with both island centers fixed. Four rendered pixel checks verify red selected polygons, unselected transparency and grid contrast inside the highlight. Estimated alpha from 784 pixels per polygon is approximately .223 in the rendered comparison; the configured shader alpha is .24. The two-polygon capture was inspected.

Six inherited suites also pass: front selection, Local axes, wire display, live proportional weights/colors, editable profiles and coordinates. Self-closing workers leave user windows/scenes untouched. Earlier releases remain unchanged.

## Evidence and limits

Native sources are Steve's requested behavior and installed Softimage 2015 guide sculpting_AboutComponentManipulation.htm, especially COG translation/rotation/scaling: shared frame/center on; disconnected Local frames off; owning-object origin in Global/Object/View. No fresh live native replay or full parity claim. This supersedes the 0.429 common-frame limitation for the implemented COG-off mesh route.

Independent-component options, user-edited reference frames/pivots, multi-object active-island display, all native cluster semantics, curve/lattice COG component behavior and native exact tangent roll remain unverified. Object transforms retain Blender's median/individual-origin counterpart. Snapping is explicitly rejected in the custom COG-off mesh route. Overlapping proportional influences use nearest-island ownership, not certified native operator sequencing. COG-off custom modal controls retain the earlier profile engine's constraints. Multiple selected faces along a wireframe ray may accumulate overlay alpha; shaded/evaluated modifier cages and extreme clipping cases are not newly certified. Other prior deferred features remain deferred.

Extract and run Launch-OpenXSI.cmd.
