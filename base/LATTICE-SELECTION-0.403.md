# OpenXSI 0.403 — lattice selection feedback

The selected lattice now has **yellow cage wires in Point mode**. Press **Space** with the pointer over a modeling viewport to return to **Object selection**, keep the lattice selected, and show its **white object wire**. Space also returns to the selection tool; it does not start playback. Press T or click Point to resume editing.

The yellow drawing is specific to the active edit lattice. Blue/unselected and selected-point colors remain driven by the existing theme. Cage geometry, subdivision settings, parent and sphere modifier connection are preserved. Other objects keep their original wire colors. A small edit-cage cache follows actual point transforms and is cleared on leaving edit mode; redraws update all modeling views. The updater persists across scene loads.

## Evidence and tests

Steve's supplied Softimage screenshot and stated Space behavior define this bounded UI requirement. The running Blender build was checked with actual T/Space keyboard events, Point/Object button state, retained selection, unchanged cage coordinates, a live cage-point transform, retained modifier links and playback staying stopped. Actual captures are included for both states, with one Wireframe viewport and one Shaded viewport. The images were inspected and their yellow/white pixel transitions were checked separately.

10 feedback/data checks, 23 desktop checks, 4 captured-color checks and all 9 suites pass. The suites include the lattice creation/preservation tests, retained native lattice numeric replay, selection-intent, trial, workflow states, menu, viewport behavior and prior deferred-operation tests. No new Softimage SDK fixture or exhaustive native visual certification was performed for this color/shortcut correction. The retained 0.402 native numeric comparison and its Curve-kernel difference remain unchanged.

## Scope

Space is overridden only for a lattice in an OpenXSI modeling viewport; text/property windows and other active object types are excluded. Hide Overlays and normal viewport visibility are respected. This fixes the requested Point/Object feedback and shortcut, not the full native selection, rendering or lattice deformation engine. Blender's remaining icon, transform representation, scope/falloff and interpolation differences are described in LATTICE-0.402.md.

Launch with **Launch-OpenXSI.cmd**, the only launcher in this build. Earlier releases are unchanged; 782 prior files were hash-verified. Blender 5.2 remains the baseline.
