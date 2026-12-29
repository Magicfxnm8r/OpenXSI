# OpenXSI 0.385: Animate build 50 of 50

Adds **Animate/Tools/Plot/Curve**.

Run **Launch-Open-XSI-Blender.cmd**, choose **Animate (2)**, and use the original Animate menu paths listed below. These are bounded Blender counterparts, not native parity claims. Shared Get menus and the Model work remain preserved. Product Help remains deferred; this is a development/review record.

## Parameters

New Custom Parameter Set creates a scene-local numeric ID-property group on the active object. In Edit Custom Parameter Sets, enter the set name and parameter name and confirm the new value; existing values are listed. New Proxy Parameter records a source object ID and one numeric path. Edit a proxy through the same editor using its proxy name; confirmation changes the real source value. Renaming a source preserves the reference. Removing a proxy leaves its source untouched. There is no native scripted property layout or proxy animation-channel clone. Numeric edits currently require floats.

Parameter paths use Blender RNA notation: `location[0]`, `rotation_euler[2]`, `["Speed"]`, or `["Controls"]["Speed"]`. Separate marked paths with commas. A vector path without an index expands to all components for storage, sampling or randomization. Driver source/destination require exactly one component. The **Keyable paths** field is an explicit list for this operation, not Softimage's global marking/keying panel. Booleans, strings, invalid components and nonfinite values are rejected. At most 256 selected components are supported.

Set/Edit Expression uses an affine single-input Blender driver: Scale × Source + Offset. Choose a different source object and a destination path. Existing keyed destinations, unowned drivers and detected parent/driver/constraint cycles are protected. General Softimage expression syntax, scripting, multi-input expressions and native expression-editor UI are not implemented. Driver editing requires entering the existing destination and desired source/settings.

Randomize Marked Parameters uses a repeatable seed. Relative choices sample uniformly within ±10/25/50% of each current value's magnitude; a zero value remains zero. Absolute 75/100% choices sample from Minimum to Minimum + fraction × (Maximum − Minimum). These interval choices are explicit OpenXSI behavior, not a verified reproduction of native random distributions. Values are current-property edits; they do not automatically insert keys. Sample/Bracket reports sampled minima/maxima over integer frames; it does not reproduce native slider-range bracketing controls.

## Actions and templates

Store commands operate on the active object and an explicit channel scope. Current Values writes a static held key at the current frame; Fcurves copies matching active-slot curves, including keys/handles/modifiers. Animation or Current Values copies curves where present and adds static channels otherwise. Local Transformations uses location, current rotation representation and scale. Animated Parameters copies active-slot curves only. Multiple objects, NLA evaluation, drivers, expressions and constraints are not converted by these storage commands. The assigned action and its slot stay intact, and the new Blender action is retained as a separate saved datablock. It is not a Softimage mixer source/clip.

Template commands create named scene-local metadata on the active object. Empty connection/value variants start without channels; populated variants record marked component paths, and value templates also record current values. Existing names are protected. The Info report and scene `openxsi_animate_report` retain the confirmed result. No native mixer template format, automatic template application or rig retargeting is supplied.

## Paths and skeletons

Set Trajectory adds a fixed-position Follow Path constraint without tangent orientation. Choose a curve source. Save Key on Path keys the current Offset Factor. Save Locked Key uses **constant interpolation as a bounded hold counterpart**; it does not reproduce native velocity-lock semantics. Path Retime scales and offsets active-slot Offset Factor key times and handles around Start. Path edits copy an existing action before changing it to protect shared users. Convert Position Fcurves to Path samples evaluated world translation and keeps the original animation. Motion curves require at least two samples.

Create Chain from Curve requires one open, un-beveled 3D spline and builds 2–64 connected rest bones from arc-length samples. It does not create native IK solvers/effectors. Store/Apply Skeleton Pose keeps named local bone-basis matrices on an armature; matching bone names are required, and existing pose names are protected. It does not store native mixer skeleton-pose sources or overwrite existing keyed animation. Rotation limits use selected Pose-mode bones and Blender local-space Limit Rotation constraints on one axis, displayed as angles. Inspect Chain reports rest lengths, parent/connectivity and limits. Create Control Splines creates static world-space rest-bone lines, not a driven control rig. Duplicate Symmetry copies the armature/data across world X=0 using a reflected object transform, without bone-name remapping or live symmetry constraints.

Set Neutral Pose is **object-level only**: an owned helper parent zeroes the object basis while preserving world placement. It requires an unanimated, unconstrained object with ordinary object parenting. Remove restores the previous parent and world placement. This extra helper differs from native hidden neutral transform layers and does not implement per-bone neutral poses. Modified/missing helpers or helpers with extra children are protected.

## Envelopes, shapes and plotting

Edit Weights assigns a chosen existing unlocked group on selected mesh vertices; select vertices and return to Object mode first. Assign to No Deformer removes selected memberships from unlocked groups. Smooth Envelope Weights averages unlocked weights over edge neighbors, with strength/iterations. It does not normalize groups or reproduce native deformer semantics. Locked groups are preserved. Weight editing requires single-user mesh data; smoothing is limited to 100,000 vertices and 20 iterations. Select Deformer selects selectable in-view armatures from mesh Armature modifiers.

Bounding Volume Box/Sphere create wireframe, render-hidden helpers enclosing evaluated world bounds. They are not automatically associated with envelopes; flat inputs are rejected. Shape modulation assigns an existing vertex group to the active non-Basis relative shape key as a mask, requiring single-user mesh data.

Plot Marked/Keyable samples explicit scalar channels into a separate saved action. Plot Shape samples relative shape-key **value channels**, not evaluated vertex deformation. Plot Curve samples evaluated world translation into a static POLY curve. Actions, drivers and constraints remain assigned. To use a generated plot action, assign it deliberately through the existing Action command or Blender data tools. Sampling restores frame/subframe, includes the end frame and allows at most 2,000 frames/100,000 channel samples. Constraints/NLA are not automatically removed. No native cache files, shear bake or mixer source creation is supplied.

## Evidence and review

Runtime: Blender 5.2.0 LTS; Blender 5.3 remains a planning note. Native reference: Autodesk Softimage 2015 SP2 13.2.163.0. `reference/animate-provenance.json` records offline guide/SDK paths and hashes. `native-animate-reference.json` contains fresh numeric fixtures from a dedicated owned Softimage worker, closed after its atomic result. Comparison scope is same-coordinate scalar samples at frames 1/2/3, static/curve action storage, original-curve preservation and affine-expression values. Other new routes have Blender fixtures and documented native references, not fresh native numerical parity evidence. Native mixer, rigs, general expressions, path-velocity locks, weights and visual interaction parity are unestablished.

Each build runs its cumulative enabled-command fixtures, rejection/preservation checks, limited native comparisons, workflow-state checks and a self-closing desktop newest-menu/dialog/Esc check. The final build additionally runs inherited animation/modeling regressions, real workflow events and UI-confirmed Animate Undo/Redo. Representative screenshots are inspected separately; automated checks are not a manual interactive parity review. `validation/summary.json` records actual results.

`ANIMATE-MENU-GAPS.md` tracks unfinished work. The original Animate catalog has 182 specific leaf commands. The older 185-entry ledger included three supplemental Blender Modes entries; they are now counted separately. Shared Get menus are not duplicated in Animate coverage. Model coverage is retained in its own ledger.


## Cumulative Animate additions

- 0.336: **Animate/Create/Parameter/New Custom Parameter Set** — Scene-local numeric property group on the active object; no scripted property layout.
- 0.337: **Animate/Create/Parameter/Edit Custom Parameter Sets...** — Edit numeric properties in recorded object groups in a focused dialog.
- 0.338: **Animate/Create/Parameter/New Proxy Parameter** — Record an object-ID/property reference and expose the real parameter in the set editor; no cloned animation channel.
- 0.339: **Animate/Create/Parameter/Remove Proxy Parameter** — Remove a recorded proxy reference without changing the real parameter.
- 0.340: **Animate/Create/Parameter/Set Expression...** — One-input affine Blender driver (scale × source + offset), not arbitrary Softimage expression syntax.
- 0.341: **Animate/Create/Parameter/Edit Expression...** — Edit an existing OpenXSI affine driver; other drivers are protected.
- 0.342: **Animate/Create/Parameter/Randomize Marked Parameters/10% Relative** — Seeded numeric randomization of explicit marked paths. Relative bounds use magnitude; absolute bounds use the dialog range.
- 0.343: **Animate/Create/Parameter/Randomize Marked Parameters/25% Relative** — Seeded numeric randomization of explicit marked paths. Relative bounds use magnitude; absolute bounds use the dialog range.
- 0.344: **Animate/Create/Parameter/Randomize Marked Parameters/50% Relative** — Seeded numeric randomization of explicit marked paths. Relative bounds use magnitude; absolute bounds use the dialog range.
- 0.345: **Animate/Create/Parameter/Randomize Marked Parameters/75% Absolute** — Seeded numeric randomization of explicit marked paths. Relative bounds use magnitude; absolute bounds use the dialog range.
- 0.346: **Animate/Create/Parameter/Randomize Marked Parameters/100% Absolute** — Seeded numeric randomization of explicit marked paths. Relative bounds use magnitude; absolute bounds use the dialog range.
- 0.347: **Animate/Create/Parameter/Sample/Bracket Parameter Values...** — Sample the active object numeric parameter at integer frames and report min/max; no UI slider bracketing override.
- 0.348: **Animate/Actions/Store/Marked Parameters - Current Values** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.349: **Animate/Actions/Store/Keyable Parameters - Current Values** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.350: **Animate/Actions/Store/Marked Parameters - Fcurves** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.351: **Animate/Actions/Store/Animated Parameters - Fcurves** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.352: **Animate/Actions/Store/Keyable Parameters - Fcurves** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.353: **Animate/Actions/Store/Marked Parameters - Animation or Current Values** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.354: **Animate/Actions/Store/Keyable Parameters - Animation or Current Values** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.355: **Animate/Actions/Store/Local Transformations - Animation or Current Values** — Store selected active-object channels into a separate slotted Blender action; preserve the assigned action. Fcurves copy active-slot keys/modifiers; mixed adds static channels. No native mixer source.
- 0.356: **Animate/Actions/Templates/Create Empty Cnx Template** — Store named scene-local connection/value template metadata for explicit marked channels; not an XSI mixer template or automatic retargeter.
- 0.357: **Animate/Actions/Templates/Create Empty Value Template** — Store named scene-local connection/value template metadata for explicit marked channels; not an XSI mixer template or automatic retargeter.
- 0.358: **Animate/Actions/Templates/Create Connection Template** — Store named scene-local connection/value template metadata for explicit marked channels; not an XSI mixer template or automatic retargeter.
- 0.359: **Animate/Actions/Templates/Create Value Template** — Store named scene-local connection/value template metadata for explicit marked channels; not an XSI mixer template or automatic retargeter.
- 0.360: **Animate/Create/Path/Set Trajectory** — Add a fixed-position Follow Path constraint without tangent orientation; animate Offset Factor.
- 0.361: **Animate/Create/Path/Save Key on Path** — Key current Follow Path Offset Factor at the current frame.
- 0.362: **Animate/Create/Path/Save Locked Key on Path** — Key Follow Path Offset Factor with constant interpolation; native velocity-lock semantics differ.
- 0.363: **Animate/Create/Path/Convert Position Fcurves to Path** — Sample evaluated world translation into a static POLY path; animation is retained.
- 0.364: **Animate/Create/Path/Path Retime** — Scale and offset existing active-slot Follow Path Offset Factor key times, including handles.
- 0.365: **Animate/Create/Skeleton/Create Chain from Curve** — Sample an open 3D curve into a connected rest-bone chain; no native IK solver/effector.
- 0.366: **Animate/Create/Skeleton/Store Skeleton Pose** — Store named local bone basis matrices in the armature; no mixer action source.
- 0.367: **Animate/Create/Skeleton/Apply Skeleton Pose** — Restore a named stored pose after checking bone names and matrices.
- 0.368: **Animate/Create/Skeleton/Set Neutral Pose** — Object-level neutral helper parent preserving world transform; not per-bone native neutral layers. Requires unanimated/unconstrained object.
- 0.369: **Animate/Create/Skeleton/Remove Neutral Pose** — Remove the owned neutral helper and restore the previous parent while preserving world transform.
- 0.370: **Animate/Create/Skeleton/Set Minimum Rotation Limit** — Set selected pose-bone local Euler minimum on a chosen axis using Blender Limit Rotation.
- 0.371: **Animate/Create/Skeleton/Set Maximum Rotation Limit** — Set selected pose-bone local Euler maximum on a chosen axis using Blender Limit Rotation.
- 0.372: **Animate/Create/Skeleton/Duplicate Symmetry** — Duplicate armature and data reflected across world X=0; no live symmetry constraint or bone name remapping.
- 0.373: **Animate/Create/Skeleton/Inspect Chain Properties...** — Report rest length, parent/connected state and pose-bone limit constraints.
- 0.374: **Animate/Create/Skeleton/Create Control Splines** — Create static world-space rest-bone line splines; not a driven control rig.
- 0.375: **Animate/Deform/Envelope/Smooth Envelope Weights** — Average unlocked vertex-group weights over mesh-edge neighbors, with strength and iterations; no native envelope operator.
- 0.376: **Animate/Deform/Envelope/Edit Weights...** — Assign an explicit group weight to selected vertices on the active original mesh in Object mode.
- 0.377: **Animate/Deform/Envelope/Assign to No Deformer** — Remove selected-vertex memberships from unlocked groups; locked groups are preserved.
- 0.378: **Animate/Deform/Envelope/Select Deformer from Envelope** — Select in-view armatures referenced by the active mesh armature modifiers.
- 0.379: **Animate/Deform/Envelope/Create Bounding Volume/Box** — Create a wireframe evaluated-world-bounds helper; it is not associated with an envelope automatically.
- 0.380: **Animate/Deform/Envelope/Create Bounding Volume/Sphere** — Create a wireframe evaluated-world-bounds helper; it is not associated with an envelope automatically.
- 0.381: **Animate/Deform/Shape/Modulate Shape Key with Weight Map** — Assign an existing vertex group as the active relative shape key mask; topology unchanged.
- 0.382: **Animate/Tools/Plot/Marked Parameters** — Sample bounded integer frames into a new action or world motion curve; preserve original actions, drivers and constraints. Shape plots key values, not evaluated vertex deformation.
- 0.383: **Animate/Tools/Plot/Keyable Parameters** — Sample bounded integer frames into a new action or world motion curve; preserve original actions, drivers and constraints. Shape plots key values, not evaluated vertex deformation.
- 0.384: **Animate/Tools/Plot/Shape** — Sample bounded integer frames into a new action or world motion curve; preserve original actions, drivers and constraints. Shape plots key values, not evaluated vertex deformation.
- 0.385: **Animate/Tools/Plot/Curve** — Sample bounded integer frames into a new action or world motion curve; preserve original actions, drivers and constraints. Shape plots key values, not evaluated vertex deformation.
