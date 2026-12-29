# OpenXSI 0.431 — Text editors

Create > Text > Curves, Planar Mesh and Solid Mesh now create their output immediately and open a compact Softimage-style property editor. Default wording is 3D Text. Curves creates actual cyclic outline curves, Planar Mesh starts flat, and Solid Mesh starts with forward extrusion. All retain a hidden font input and saved generation parameters. Opening a new automatic inspector replaces the previous one. Explorer can reopen the editor.

The combined mesh editor has General, Tessellation, Extrude and Bevel tabs above Text To Curve and Text controls. Live wording, installed font family and style, point size/ratio or fitted height, alignment, character/line spacing, single/multiple lines and width are implemented. Auto/Apply, text file open/save, font loading, editing commands, scrolling and local parameter Undo/Redo are available. Fit Size measures glyph height. Green parameter boxes insert animation keys, with keyed-state colors and right-click removal; numeric text animation regenerates geometry on frame changes.

Converter controls implement contour/hole sampling, holes on/off, colinear filtering, offset, minimum-polygon or triangular output, extrusion length/direction/subdivisions/caps/sides, and symmetric round bevel. Planar Mesh can subsequently be extruded. Input visibility/deletion and transform-follow controls are provided. Mesh island/depth cluster buttons store actual polygon membership; Explode Mesh separates disconnected parts. Cluster creation and separation freeze regeneration to preserve edits. Rebuild refuses authored mesh/UV changes, shape keys and vertex groups rather than silently overwriting them. The retained source and parameters survive save/reopen. Text uses the existing Softimage Y-up coordinate adapter.

## Validation

31 focused checks pass for the three routes, live geometry updates, holes, extrusion, font variants, spacing, transform-follow, animation, persistence and edit protection. Fifteen desktop checks pass for real menu invocation, one inspector at a time, text typing, Fit Size entry, extrusion entry and green-key interaction. Five additional checks cover planar extrusion, stored depth clusters, frozen membership and exploded outputs. Five bounded header-formatting checks pass. Six inherited suites pass: COG, front-facing selection, wire display, proportional profiles and coordinates. Final Curves, Planar Mesh, Solid Mesh and Extrude screenshots were inspected. Self-closing test workers leave user windows untouched. Previous 0.430 files are hash-preserved.

## Evidence and limitations

Appearance and control definitions use Steve's two screenshots and installed Softimage 2015 SP2 C3DCurveListToMeshOp.spdl / primtextop.spdl. Validation above is against the Blender replacement; no fresh live native replay was performed, and no route is full-native certified. Generated topology, sampling formulas, font metrics and operator history are not certified identical to Softimage.

Advanced Delaunay/Medial Axis tessellation, independently shaped bevel ends/custom bevel profiles, spike-specific filtering, Add Curve and curve partition/explode functions remain unavailable and are shown disabled. Input construction stage is a read-only Result counterpart. Bevel uses Blender's symmetric round profile. Cluster creation freezes regeneration; it is not a persistent native cluster-generation operator. Windows fonts are loaded from the user's installation and are not bundled. Prior deferred features, including .scn support, remain deferred.

A startup header-label formatting hang discovered during development was corrected with bounded label shortening. Failed diagnostic runs are not counted as passing validation.

Extract the archive and run Launch-OpenXSI.cmd. Blender 5.2 is the baseline.
