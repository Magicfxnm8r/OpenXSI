# OpenXSI 0.405 — continuous camera orbit, startup visibility and light Explorer

## Changes

- Hold **O** and left-drag in the Camera viewport. The cursor wraps at viewport edges so the drag can continue. The original cursor position is restored after a wrapped drag finishes. Release O to finish; Esc restores the starting camera pose.
- Orbit uses the camera's actual interest as its center and preserves the actual camera-to-interest distance. A free camera without an aim constraint uses selected geometry bounds, with the current viewport center as fallback. Drag rotation is stored independently of camera redraws, which previously reset pitch near the poles.
- A fresh startup scene hides **Camera_Root, Camera and Camera_Interest**, as well as the light, in the viewports. They remain in Explorer with the existing yellow H badges. Render-hide flags are unchanged. This applies to factory startup, not an automatic rewrite of saved scenes or newly added extra camera rigs.
- Expanded **Light** data now contains **Associated Models** and the actual light shader. The startup light has a connected Emission node named **soft_light**. Double-click or use Properties on these branches to inspect their real controls. Light shader popups use the same delayed handoff as material properties so the tree does not retain their input.
- Associated Models uses the light's actual receiver collection. With no collection, the tree represents all scene geometry. Properties offers the existing collection picker, **Use Selected Geometry** and **Affect All Geometry**. Receiver references and shaders survive save/reopen. Creating a receiver collection preserves the objects' original scene membership.

## Validation and evidence

19 camera/light data and preservation checks pass, including actual receiver linking, shader-to-output connection, save/reopen of receiver links, light nodes and viewport-only hidden flags. 14 continuous-orbit desktop checks pass: multiple viewport wraps, more than two horizontal revolutions in a held drag, motion above and below the object, stable distance, retained lattice Point mode and unchanged cage geometry. The startup camera rig is hidden during these tests, and the Camera viewport remains usable. The live Explorer and actual shader Properties popup were captured and inspected. 10 prior orbit desktop checks also pass for O drag/release, Esc restoration and Space back to Object mode.

All 14 suites pass, including navigation, camera view/rig, selection, workflows, menu, viewport behavior, materials/manager, deferred operations and lattice/native replay. These are Blender tests and bounded retained comparisons; they do not establish full Softimage equivalence. The user's screenshot defines the requested hierarchy/hidden markers. Installed official selective-light documentation explains the Associated Models group. No new native SDK orbit/light-shader fixture or exhaustive native UI comparison was performed.

## Remaining differences

The existing Track To up-vector behavior remains, including possible roll changes at a pole; complex constraints and nonuniform camera-parent scaling are not certified. Orbit geometry is continuous, but full Softimage navigation parity is not claimed. Cursor wrapping applies during held navigation drags and returns the cursor on completion.

The startup **soft_light** is Blender's real **Emission** shader, not the native Softimage Soft Light implementation. Its properties expose actual Blender light power/color and node inputs. Associated Models is a receiver-collection counterpart; the full native Inclusive/Exclusive selector, linking exclusions, native shadow/shader features and engine-specific illumination behavior are not certified by these tests. Existing collection membership is displayed, rather than a computed final lighting influence list. Prior lattice interpolation and broader modeling limitations remain documented.

Use **Launch-OpenXSI.cmd**, the only launcher. Blender 5.2 remains the baseline. Earlier releases are unchanged; 831 earlier files were hash-verified.
