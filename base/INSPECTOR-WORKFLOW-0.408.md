# OpenXSI 0.408 — replace automatic property inspectors

Opening **Get > Material > Phong** now closes the preceding Sphere property editor after the Material editor is ready. Opening Sphere properties again replaces the Material editor. The same single-inspector rule covers the compact Sphere, polygon primitive, Lattice and Material property editors in the same scene. Opening an editor via Properties uses the same rule.

Applied scene data is retained: closing an inspector does not delete its object, remove its material, reset its values or undo its changes. Valid pending text is committed before closing; invalid uncommitted text is discarded while keeping the last applied value. A material color submenu is committed and its sampling timer is stopped when its owning inspector is replaced. Active property edits commit during the handoff, after the new operation has created its data; this does not retroactively regenerate other operations that already sampled earlier geometry (for example, a newly fitted lattice cage).

Only the previous automatic property inspector is replaced, and only after its replacement has initialized. Main scene windows, graph editors, Material Manager, Animation Editor, and separate Apply/Cancel forms are outside this rule. This release does not introduce native lock/pin or full inspector history behavior. Closure is deferred to the next event cycle so a command invoked from an old property window can return safely. Rapid consecutive opens retain the latest inspector.

## Validation and provenance

The behavior requirement comes from Steve's reported Softimage workflow. No fresh native Softimage runtime comparison was performed. This is a bounded correction to automatic inspector lifetime, not full native property-editor certification.

50 automated desktop checks pass across two self-closing sessions. These include actual Get Material menu selection after opening Sphere, a pending radius edit, retained geometry/material assignment, reverse Material-to-Sphere inspection, rapid repeated opening, an unrelated work window surviving, cross-family Cube/Lattice/Material/Sphere replacement and existing material color-popup/Undo inspector interactions. Seven focused functional regression suites pass: material color popup, material canvas, material properties, material manager, sphere parity fixtures, polygon primitive behavior, and lattice. These are replacement checks and inherited fixture comparisons, not new comprehensive native tests.

911 prior 0.407 files were hash-verified unchanged. Launch with **Launch-OpenXSI.cmd**, the only launcher. Blender 5.2 remains the baseline, and earlier shading and other documented limits continue.
