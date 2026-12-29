# OpenXSI 0.439 — Null property editor and primitive creation

Get > Primitive > Null now opens a persistent property window rather than leaving the generic Empty creation operation as its only controls. The object remains a non-rendering Blender Empty with no mesh data, so parenting and object transforms retain their usual behavior.

The editor retains all sixteen parameters observed on a Softimage 2015 SP2 Null. Primary Display has Icon, Size and Use Display Mode. Shadow Display has its own Icon and Use Display Mode; choosing a shadow icon reveals Color, Position and Size controls. Wireframe/Custom color selection enables the RGB fields and the reviewed color submenu. X/Y/Z offsets, per-axis size and Lock Shadow Size When Scaling change the displayed shadow. Both icon selectors offer the eleven native choices. Native animatable fields have key boxes; the two nonanimatable options do not accept keys. Icon and Boolean keys use constant interpolation.

Typing, mouse dragging, Escape, local Undo/Redo, presets, Name, Explorer reopening, save/reopen and closed-window whole-data Undo/Redo are supported. The window expands/collapses when shadow options change, including animated icon changes. Explorer exposes a Null primitive entry. Tab navigation avoids hidden/disabled Null number fields. Empty orbit fallback now uses the actual object origin rather than Blender's non-geometry bounding-box sentinel.

A shared creation correction separates creation from inspection: Get always creates a new primitive, while Explorer opens the existing object's inspector directly. Stale object_name values retained from earlier operator invocations can no longer turn a Get command into inspection of a previous object.

## Evidence and validation

An owned, self-closing Softimage 2015 SP2 13.2.163.0 worker captured all sixteen runtime defaults, types, hard/suggested ranges and animatability flags. Installed C3DNull.spdl supplies the icon choices, dynamic field order and visibility rules; its source path and checksum are recorded in reference/null-editor-439/provenance.json. Default values and declarations are native evidence. New display glyphs and their numeric transforms are replacement behavior, not a native geometry comparison.

798 checks pass: 33 Null data/animation/preservation checks, 21 Null desktop checks, 529 shared desktop checks across all 33 primitive types, 99 local history checks, 16 material color-submenu checks, 27 actual material-editor desktop checks, 12 Push data checks, 15 Push desktop checks and 46 primitive behavior checks. Source files parse successfully. Null editor and four-view replacement captures were inspected. The material desktop regression includes actual color submenu editing, cancellation and the eyedropper interaction. Existing native geometry fixtures remain retained; this release does not claim new native geometry comparisons.

## Remaining differences

Null glyphs are original wire reconstructions drawn over an Empty. Their exact native shapes, filled appearance, dimensions and display-mode behavior have not been certified against native viewport captures. Picking and framing still use the host Empty's small origin anchor; clicks across the full reconstructed glyph and native shadow bounds are not reproduced. None icons can retain the host origin anchor. The color widget has separate RGB rows alongside the reused color submenu. Exact native spacing, icons, color management and every scale/shear/zero-scale combination remain unverified. Display fields are limited to finite values of magnitude at most 1e12 for viewport storage, whereas native declarations permit larger values.

The wider conversion remains unfinished. The Model/shared Material/Property audit still contains 403 routes in 35 branches: 39 dedicated persistent parameter-editor routes and 3 Text routes, 75 confirmed generic modeling-completion dialogs, 137 other generic-dialog-family routes, and 19 unavailable routes. Remaining immediate tools, editor and file-browser families require individual review. Zero routes are fully native-certified. Continue with remaining light/camera/helper pages, then Create and Modify editors, including the retained extrusion/revolution/loft research from 0.438. This is one further editor and shared behavior fixes, not completion of all Get/Create/Modify menus.

Earlier builds are unchanged. Extract this archive into a new folder and run Launch-OpenXSI.cmd. Blender 5.2 remains the runtime. Native .scn and Product Help remain deferred.
