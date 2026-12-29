# Native parity status — 0.444

Full native parity is NOT complete. This checkpoint corrects measurable base-Sphere behavior and replaces the stale full-project inventory with a current audit. It does not certify a complete dialog or all workflows.

## Implemented and tested

New spheres use schema 3: native pole-first/meridian-major vertex indices, native oriented polygon loops, native edge index order (undirected endpoints), and no unsolicited UV layer. Ninety-four fresh Softimage 2015 SP2 13.2.163.0 cases compare actual Blender data against native geometry. They cover defaults, odd/low tessellation, partial extents, reversed and zero extents, full/reversed seam cases, radius values, seeded mixed cases and angular closure boundaries. Native invalid-radius attempts are retained with their reported actual values and errors; rejected requests are not counted as accepted parameter values.

Reversed U wraps forward; reversed V is sorted for evaluation while requested values remain retained. Zero-width extents keep native indexed degenerate topology. Four native workers were closed after their atomic exports. Seventy-five additional bisection queries measured pole/seam closure boundaries. All three brackets contain 0.0001 radians; the implementation uses this inferred tolerance and passes fixtures immediately above and below each measured boundary. Intermediate coordinates retain the requested angles rather than silently snapping them.

Existing schema-1 and schema-2 sphere point/face indexing and legacy UV behavior are preserved. New authored UV layers block destructive regeneration. Real editor events cover reversed/zero entry and local Undo; presets, keyed frame evaluation, material/transform retention and save/reopen pass replacement-side tests. These checks do not certify native key interpolation or history propagation. Fresh sphere captures were inspected against the retained user reference; there was no fresh live native UI capture.

Position comparisons convert native points into Blender float32 vectors before the 0.000002 tolerance check. This does not establish native double-precision equivalence, especially at large radii. The 262,144-cell bound remains. Native XSI-Doo-Sabin/Loop subdivision, operator-stack propagation, complete context menus/preferences, extreme native tessellation and exact UI artwork/chrome remain open. No existing authored scene is automatically migrated to the new representation.

## Current full-project inventory

- 1284 distinct retained/runtime routes; 725 mapped counterparts and 559 unavailable routes. Mapping is not parity.
- 139 retained-catalog branch checks; 4 current sequence deviations.
- 989 installed SPDL files / 10076 parameter declarations indexed. Declarations are not live UI certification.
- Model Get/Create/Modify subset: 403 routes / 35 branches, 52 dedicated parameter routes plus 3 Text routes; 70 confirmed temporary dialogs, 134 other generic-family routes and 19 unavailable commands.
- Fully native-certified routes: **zero**.

Other outstanding work includes native menu/property-editor operation and appearance across Animate/Render/ICE/Simulate/Hair; animation editor retiming/HLE/preferences; native construction and operator history; NURBS knot semantics; camera optics/control limits; native light shader/render controls (54 of 68 displayed fields remain read-only in the light editor); native formats such as .scn; and commands listed in the machine-readable status ledger. Prior deferrals are retained as historical notes, not proof these gaps satisfy the new full-parity request.

## Visual comparison blocker

The Windows Computer Use helper timed out during all three initialization attempts, including reset/recovery. No native window was selected or controlled. Its recovery instructions require stopping after that failure. Native numerical work continued using the documented application scripting API in isolated batch workers. Visual certification remains blocked, and the broader implementation queue remains unfinished independently of that blocker.

## Validation and reproduction

1029 checks across 10 freshly run suites passed. The receipt identifies fresh suites; inherited receipts are historical evidence only. Separate point/edge/polygon coordinate assertions also passed. Tests include 94 fresh native cases, replacement editor/persistence checks, inherited sphere behavior, workflow save/reopen, clusters, coordinates, projections and 0.443 construction preservation. All desktop test processes self-close.

Run the installed Blender 5.2 with --background --factory-startup --python test_sphere_native_444.py for the native geometry comparisons, and --factory-startup --enable-event-simulate --python test_sphere_desktop_444.py for real replacement editor events. Read reference/sphere-parity-444/provenance.json for native source hashes, worker scripts and the limits of each comparison. Use the single Launch-OpenXSI.cmd launcher after extracting into a separate directory.

All 1844 files in the prior 0.443 working source were hash-verified unchanged. Earlier releases, native installations and user work are preserved. Profiles, caches, scratch scenes and dependency directories are excluded from the archive. The full parity request remains open; continue from 0.444, not an earlier build.
