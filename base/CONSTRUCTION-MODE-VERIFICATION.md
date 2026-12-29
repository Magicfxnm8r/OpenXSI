# Construction-mode verification — OpenXSI 0.417

**Result: does not conform to the supplied construction-mode documentation.** This was a read-only release audit with disposable Blender fixtures. No new build was created, and production files/scenes were not modified.

| Requirement from the supplied tutorial | Observed implementation | Assessment |
|---|---|---|
| Modeling operations establish the base/reference geometry used by shape keys | Ordinary mesh editing changes the base mesh. There is no implemented four-region construction evaluation system. Updating existing shapes from a changed modeling reference was not verified. | Partial |
| Shape Modeling separates edits used to build/store shape keys | The selector tags added modifiers, but it does not redirect mesh edits or place deformation history into a separate shape region. Existing Store Shape Key commands are independent Blender relative-shape operations. | Does not conform |
| Animation region contains envelopes and animated deformations | Blender armature/deformation counterparts exist, but construction-mode selection does not place or evaluate them in the required region. | Does not conform |
| Secondary Shape saves keys relative to the animated/enveloped result | No post-envelope shape-editing/evaluation path was found; the SECONDARY setting is modifier metadata. | Does not conform |
| Explorer exposes the four region markers in construction history | The construction-region metadata is not presented as the four native history markers in the inspected Explorer implementation. | Missing |
| Opening Shape Manager automatically changes Modeling to Shape Modeling | Its invoke path opens the existing popup while the scene remains in MODELING. | Does not conform |

## Runtime evidence

For each of MODELING, SHAPE, ANIMATION and SECONDARY, the same selected-vertex translation directly changed the underlying mesh. No mode-specific history or shape storage was created by that edit. A modifier added in the selected mode received the corresponding JSON tag; a second modifier added after returning to MODELING stayed after the first in the actual Blender stack. The tags do not control region ordering or evaluation.

The absence of automatically created Blender shape keys alone is **not** treated as proof of a mismatch: native shape authoring also includes an explicit storage step. The decisive findings are the metadata-only selector implementation, absence of separate region evaluation, unchanged insertion ordering and the Shape Manager mode-switch failure.

The actual Shape Manager invoke method was called with a stub popup host to verify its mode-setting behavior without opening a desktop window. This is implementation/runtime-path evidence, not a visual or live native comparison. Nine audit checks completed. Raw observations are in OpenXSI-0.417-Construction-Verification.json; the test runner/log are retained under work/construction-verification.

## Evidence sources and limits

Expected behavior: Steve's supplied tutorial image, PART I: Saving Shape Keys / Building Shapes with Construction Modes. The installed Softimage 2015 offline guide, basic_mod_OperatorStack.htm, also documents four construction regions and placement of operators according to the selected mode. Implementation inspected: main_menu_bar.py (mode enumeration and tag_modifiers), animate_tools.py (Shape Manager and shape actions), xsi_explorer.py and scene_explorer.py. Blender runtime: 5.2 baseline. No fresh Softimage process was run and no claim of native parity is made.

A proper correction requires mode-aware operator placement/evaluation, shape edits stored relative to the modeling reference, animation/envelope evaluation between primary and secondary shapes, the Shape Manager auto-switch and visible Explorer history regions. Existing authored modifier/shape stacks need preservation and migration rules before applying such a correction broadly. This verification does not implement those changes.
