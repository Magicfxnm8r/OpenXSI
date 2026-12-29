# OpenXSI 0.436 — Y-up Circle and menu-editor inventory

Get > Primitive > Curve > Circle now creates an editable curve in Softimage's X/Y plane, mapped to Blender X/Z so displayed Y is vertical. The old route directly called Blender's default NURBS circle, without the coordinate adapter or an OpenXSI property editor. New circles use radius 4 and 16 subdivisions and immediately open a persistent two-tab Circle/Geometry editor with Name, Radius and Subdivisions. No Polygon Mesh tab or native redo overlay appears. Existing plain Blender circles are not automatically rotated or converted.

Radius and subdivision changes rebuild the curve live. The editor shares primitive keys, parameter Undo, presets, rename and single-automatic-inspector behavior. It can reopen from Explorer and its parameters survive saving/reopening. Object transforms/materials are retained; authored control-point edits, shapes and weights block regeneration. Native radius/subdivision limits and suggested slider ranges come from factory SPDL and fresh native parameter queries, subject to finite Blender coordinate storage.

## Evidence and validation

An isolated Softimage 2015 SP2 batch worker (version 13.2.163.0) created Circle and captured its native defaults, ranges, degree, uniform knots and control positions for radius4/subdivisions16, radius6/subdivisions8 and radius6/subdivisions3. The plane is native XY. Periodic cubic control radius is R*3/(2+cos(2*pi/N)); 16- and 8-point replacements match native control positions within 0.00001. At N=3 Blender cannot store a three-CV cyclic cubic NURBS, so equivalent cubic Bezier spans are used; anchor/handle representation differs from native CV editing. That fallback is not full control-point workflow parity.

Eighteen focused Circle checks pass, including native samples, orientation, three-span basis, invalid input/edit protection, transform/material preservation, actual frame-driven geometry and persistence.129 actual desktop primitive checks pass across the seven mesh primitives plus Circle, including typed/live edits, slider cancellation, animation keys, tabs, editor closure and the two-tab Circle/no-redo layout.47 mesh preservation/rejection checks and32 inherited native mesh replay cases also pass. The final Circle property capture was inspected against Steve's screenshot. These bounded cases do not certify full native interpolation/history/render or UI pixel parity.

## Remaining Get/Create/Modify work

The broader menu conversion is NOT complete. MODEL-MENU-EDITOR-AUDIT-0.436.md and CSV inventory403 Model-interface routes/35branches.78 routes explicitly invoke generic dialogs;145 additional routes are in generic-dialog operator families and require per-command review.19 are unavailable. Other immediate tools/file browsers/custom editors also need native workflow checks. The audit distinguishes those source findings from live UI verification and records zero fully certified native routes. Other interfaces remain outside this initial inventory. The list is a continuation ledger, not a claim that all menus have been fixed.

Earlier 0.435 files and all prior deferred policies are preserved. Extract and run Launch-OpenXSI.cmd. Blender5.2 remains the baseline.
