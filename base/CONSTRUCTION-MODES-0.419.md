# OpenXSI 0.419 — four construction modes

This build replaces the earlier metadata-only construction selector with a working, fixed-topology polygon-mesh pipeline. Earlier 0.417/0.418 verification reports remain historical; this report describes the new bounded implementation.

| Mode | Behavior |
|---|---|
| Modeling | Changes the original base/reference geometry, below shapes and animation. |
| Shape Modeling | Authors point offsets before Animation. Store Shape Key creates an initially inactive key; Store and Apply activates and keys its weight. |
| Animation | Holds envelope/animation modifiers between primary and secondary working deformations. Regional point edits become additive operators here. |
| Secondary Shape Modeling | Authors corrections against the posed/enveloped result. Supported stored corrections are inverse-transformed through the envelope and saved in the Shape Modeling region. |

Opening Shape Manager from Modeling automatically selects Shape Modeling when automatic updates are enabled. New topology modifiers use Modeling; new armatures use Animation. The main-bar options expose automatic updates. Explorer shows all four regions under Polygon Mesh, in native top-down order, with actual operators below each region.

## Editing workflow

Select one editable mesh, choose a construction mode, and use Point/Polygon selection (including U) to edit. Space commits the regional edit and returns to object selection. Non-Modeling point edits preserve the base mesh, using a temporary evaluated mesh while editing and a real additive geometry layer afterward. The viewport footer identifies an active regional edit. Cancel Regional Edit restores the prior mesh and operators. Cluster membership changes must wait until the regional edit finishes.

Use Shape Manager to store primary or secondary keys and adjust their animatable weights. Stored keys are listed by their authoring mode. Internally, both kinds of saved keys evaluate at the bottom of Shape Modeling, consistent with the native storage rule; secondary working operators remain above Animation until stored. Select/edit/replace is implemented for saved keys.

Existing Blender shape-key meshes are preserved on their legacy route and rejected from automatic conversion. Incompatible existing stack order is rejected without silently reordering it. A changed point count disables fixed-index layers; general topology remapping is not implemented. Changes to topology inside a regional draft reject commit and leave a recoverable draft with Cancel available. Normal valid drafts commit when saved. A render-pre commit handler is installed, but an actual render was not part of this verification.

## Verification

20 focused checks pass for separate base/primary/animation/secondary evaluation using a real posed armature, storage, weight application, later pose changes, reference changes, topology rejection and Shape Manager switching. Six additional checks pass for renamed operator/helper references, primary and secondary saved-key replacement, independent duplicated shape data and preservation on unsupported inverse skinning.

A fresh dedicated Softimage 13.2.163.0 batch fixture evaluated eight points at each of the four stages. All 32 coordinates match the Blender replay after coordinate conversion. This verifies cumulative region evaluation for that fixture; it does not verify native envelope inversion or native shape storage at runtime. The inverse storage rule comes from the installed native operator-stack guide, and the supported linear-skin behavior is checked in Blender.

13 desktop checks pass: actual Shape Manager dialog, U and Space editing, Store dialog, Undo/Redo, active-edit save/reopen, secondary storage, Explorer region order and hidden helper exclusion. Both captures were visually inspected. Twelve targeted regression suites pass, plus the 30-check keyboard mapping suite. An Undo-related stale transform-orientation cache and selected-face orientation creation were fixed after desktop tests exposed them.

## Remaining differences

This is polygon-mesh support, not a complete native operator stack for curves, surfaces, lattices or every deformer. Secondary storage supports linear vertex-group armature skinning and additive regional layers. Dual-quaternion skinning, bone-envelope weighting, singular transforms and other unsupported nonlinear deformation inversions reject safely with working operators retained. Existing legacy shape keys are not migrated. There is no general topology remapping, complete native Shape Manager/mixer UI, per-viewport Result/Sync implementation, or complete native command/history parity. External Blender/API edits may bypass the OpenXSI editing facade. Full native parity certification remains zero.

The native guide describes the region order and the conversion of secondary keys into primary storage: [Softimage operator stack](https://download.autodesk.com/global/docs/Softimage2014/en_us/userguide/files/basic_mod_OperatorStack.htm).

Launch with **Launch-OpenXSI.cmd**. Blender 5.2 remains the baseline. Earlier releases are preserved; native .scn and Product Help remain deferred. The main menu bar remains limited to the six main interfaces.
