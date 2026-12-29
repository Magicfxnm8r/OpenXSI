# OpenXSI Blender 0.476 - curve primitive editor review

Continue with Launch-OpenXSI.cmd on Blender 5.3.0. Circle, Arc, Spiral and
Square now share the reviewed polygon/Sphere canvas styling, measured tab
widths, borderless revert/preset icons, descriptive hover labels, fixed slider
divider, range fill and independent width/height resizing. Curves retain only
their own primitive and Geometry sections; no polygon subdivision rule is added.
Layouts adapt the approved shared styling; fresh native curve PPG screenshots
and native interaction traces were not captured for this batch.

Typed edits, rename, key insertion and preset loading use Blender global Undo.
Drag previews commit once and cancel without consuming scene history. Target
session identity survives rename and Undo/Redo. Closing the inspector retains
scene Undo history. Geometry evaluators, defaults, limits and authored-data
guards are unchanged. Existing Square repeated-knot/Bezier representation and
other native geometry/history/animation limits remain; no exact parity claim.

84 real desktop assertions pass across four editors, including widened input,
unrelated-object Undo ordering, rename, preset/key Undo, slider Escape and
main-window Undo/Redo after closing. Six background suites pass: retained native
curve/surface fixtures, low-subdivision fixtures, preservation, animation/save,
polygon native replay and application registration/modeling entrypoints.
These are retained fixture replays and replacement desktop tests, not fresh
native observations or manual interactive native visual certification.

Earlier releases and original native installations are preserved. Generated
caches, profiles and blend test files are excluded from the source archive.
Other editor families, unavailable menu routes and full native certification
remain unfinished. Product Help stays deferred.
