# OpenXSI 0.402 — fitted and connected lattice

Get > Primitive > Lattice now fits a subdivided cage around selected geometry and connects a real deformation modifier. Previously it only added Blender's small default lattice. The selected object becomes the cage's parent, so moving it carries both together. The cage is selected after creation.

## Use

1. Launch with **Launch-OpenXSI.cmd**, create or select the sphere, then choose **Get > Primitive > Lattice**.
2. The separate Lattice inspector opens with **Subdivision**, **Interpolation**, and **Pre-Deformed Size**, each with X/Y/Z fields. Default subdivisions are 4/4/4 (five points per axis, 125 total), and interpolation is Curve. A radius-four sphere receives an eight-unit cage.
3. Close the inspector, click **Point**, select cage points and use **Translate**, **Rotate**, or **Scale** to deform the sphere. Click **Object** to leave point editing. Double-click the lattice in XSI Explorer or use its Properties action to reopen the inspector.
4. Changing **Pre-Deformed Size regenerates the cage and resets its point edits**, as observed in Softimage. Inspector Ctrl+Z/revert restores its own edits. Creation and connection support Blender Undo/Redo. Settings, parenting and modifier connections survive save/reopen.

With no selected geometry, the command creates an independent eight-unit cage at the cursor. Multiple supported selected objects receive modifiers referencing the same cage. This build uses the active selected geometry's local coordinate frame and parents to that object; multiple-object native parenting/fit semantics have not been certified. Flat objects receive a small nonzero thickness for a usable deformation volume.

## Evidence and validation

The installed Softimage 2015 SP2, version 13.2.163.0, was queried in a dedicated self-closing SDK worker. Retained JSON contains the actual preset parameters, sphere and lattice coordinates, selected lattice, parent hierarchy, two-unit uniform cage displacement, a single corner displacement with Curve/Linear interpolation, and rest-size/subdivision regeneration. The installed lattice SPDL and official offline guide/SDK sources are fingerprinted under reference/. The user's screenshot supplies the visual reference.

Fresh checks: 25 functional/preservation checks, 5 bounded native replay checks and 16 automated desktop checks. 14 inherited suites pass, including modeling, sphere, workflow, previous deferred operations, camera, material manager and viewport behavior. Desktop checks select the actual menu entry, type a subdivision value, use the interpolation dropdown, enter lattice point editing, inspect actual selected points, deform the evaluated sphere, and test Undo/Redo. Actual running-build screenshots are included. This is not a manual all-dialog native comparison.

Native uniform-shift replay has maximum position error 0.00000239 units. Linear corner replay has maximum error 0.00000257. Curve uses Blender's B-spline lattice kernel, with maximum measured error **0.000658 scene units** for the captured corner case (test tolerance 0.001). This is a documented approximation, not an identical Softimage kernel or full native certification.

## Limits

- Subdivision supports 1–25 cells per axis. Changing subdivision on an already deformed or animated cage is rejected to preserve that work; Softimage can regenerate its cage instead. Reset/bake the deformation first.
- Linked/shared/shape-key lattice data is protected. Rest-size edits on animated cage-point data are rejected. Pre-deformed-size parameter animation is supported; it regenerates the rest cage.
- The full native deformation-scope/falloff editor, cluster/branch/model expansion, picking an existing lattice, and arbitrary stack/constraint parity remain outside this fix. Existing Blender Lattice modifiers remain editable through Blender.
- Native Y-up inspector axes are mapped to Blender Z-up. Blender stores normalized rest points with cage object scale carrying its dimensions, so its transform scale differs from Softimage's unit-scale representation. Curve kernel and native field/window chrome still differ.

Blender 5.2 remains the baseline. Earlier builds are unchanged; 744 prior release files were hash-verified. This archive includes only **Launch-OpenXSI.cmd**. The broader legacy catalog gaps and 0.401's documented limits remain unchanged. Fully native-certified routes remain zero.
