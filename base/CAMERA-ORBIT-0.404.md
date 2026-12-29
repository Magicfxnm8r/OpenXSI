# OpenXSI 0.404 — restore O orbit during lattice editing

**Hold O and drag with the left mouse button in the camera viewport to orbit. Release O to finish; Esc cancels the navigation.** This now works while the lattice is in Point mode as well as Object mode. Space still returns the selected lattice to white Object selection; Point mode retains the yellow cage.

## Cause and fix

The actual 0.403 fixture reproduced the failure: with a lattice in Point mode, O toggled Blender proportional editing and did not move the camera. OpenXSI had navigation overrides in the general 3D View, Object Mode and Mesh keymaps, but not the higher-priority Lattice keymap. The Lattice mode was added to the same existing override registration. Camera orbit/pivot mathematics and the camera rig were not changed. The existing O/Z navigation and V/C/X/F/T mappings now have the intended priority in lattice editing as they already did for mesh editing.

## Validation

10 actual desktop checks pass, using an actual camera viewport, a fitted sphere/lattice and physical event simulation for O, mouse drag/release, Esc and Space. O moves the camera in Point mode without toggling proportional editing; Esc restores the camera; Space returns to Object mode and O moves the camera there too. Selection, lattice mode and cage coordinates remain intact. Nine suites pass: navigation widget, camera view, camera rig, selection intent, trial, workflow states, menu, viewport behavior and lattice selection. The expected failing 0.403 fixture is retained separately under reference/; it is not a passing test.

This is a shortcut-priority regression fix. The native-equivalence limits of earlier builds, including lattice interpolation differences, remain documented in their release notes. No new native Softimage comparison was performed, and no new full-parity claim is made.

Use **Launch-OpenXSI.cmd**, the only launcher. Earlier releases remain unchanged; 810 prior files were hash-verified. Blender 5.2 remains the baseline.
