# OpenXSI 0.411 — Explorer recovery and scene formats

The reported file was found at `D:/My Clients/My Clients/Error/error.blend`. It contains a sphere in mesh Edit mode. The previous Explorer operator explicitly refused all modes except Object mode, reproducing the failure. The original file was only read and its SHA-256 was verified unchanged after the checks.

## Changes

- Explorer opens from the viewport display selector while editing polygons, edges or points, without leaving component editing or changing its geometry, hidden flags or selection.
- The Object-mode viewer retains its isolated preview. In component modes a newly opened viewer frames the focused object but keeps the current scene visible, avoiding object-selection changes required to initialize isolation. Object selection from the tree still requires Object mode; Space returns to that mode using the existing workflow.
- Saving restores the underlying ordinary viewport for serialization while retaining an Explorer marker. After save, Explorer reopens. Reopening the scene restores marked Explorer viewport types after layout repair. Multiple Explorer viewports are supported. Closing Explorer removes its marker, so it stays closed after reopening.
- File loads clear stale Explorer modal state, cached toolbar pointers and viewport labels. The Explorer refresh timer survives file loading. Explorer's header letter follows its viewport slot rather than the preview's orientation.

Explorer scroll position, expanded branches, filter text and pane width are not serialized by this change; the view type is retained. This is Blender-side regression verification, not a fresh Softimage parity comparison.

## Scene format decision

Keep `.blend` as OpenXSI's working scene format. It stores the actual Blender geometry, modifiers, materials, animation and OpenXSI metadata. This release does not add `.scn` import/export and does not rename `.blend` files to `.scn`.

Autodesk documents `.scn` as a compiled Softimage scene containing objects, animation, shaders and passes. Its SDK exposes OpenScene and SaveSceneAs in Softimage. A genuine bridge should run an isolated installed Softimage worker to read/write native scenes, using a separately specified conversion contract. The existing OpenXSI native-model worker transfers preset geometry only and explicitly does not save `.scn` or `.emdl` files.

An appropriate first bridge trial would cover static polygon meshes, hierarchy, transforms and a bounded material/camera/light subset, with native-to-Blender-to-native comparison fixtures. Unsupported operators, ICE graphs, rigs, shaders and passes would need an explicit loss report. Full scene round-trip equivalence is not established. No native scene conversion was attempted in this fix.

Primary references reviewed:
- https://download.autodesk.com/global/docs/softimage2013/en_us/userguide/files/data_scenes.htm
- https://download.autodesk.com/global/docs/softimage2013/en_us/sdkguide/si_cmds/OpenScene.html
- https://download.autodesk.com/global/docs/softimage2014/en_us/sdkguide/si_cmds/SaveScene.html

## Verification

See `validation/explorer-recovery-411.json` for checks against the reported scene, including component-state preservation, save/reopen, closed-view persistence and two independent Object-mode viewers. Existing Explorer selector/Outliner replacement/camera-restoration desktop checks and the Main Menu Bar desktop suite also pass. Explorer data fixtures and five targeted suites (main menu, visibility sets, viewport behavior, camera/light and workflow states) pass. The captured screenshot was visually inspected. Previous 0.410 source hashes were verified unchanged. Earlier validation artifacts remain historical, identified by their original versioned filenames; current rerun logs carry the 411 prefix.

Use `Launch-OpenXSI.cmd`, then open your existing `.blend` file and choose Explorer in the desired viewport. The original scene has not been replaced. Blender 5.2 remains the baseline; the 5.3 planning note and deferred Product Help remain in effect.
