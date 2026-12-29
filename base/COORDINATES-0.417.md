# OpenXSI 0.417: Y-up transform interface

OpenXSI transform coordinates now follow Steve's requested Softimage convention: **X horizontal, Y vertical, Z depth**. Positive Softimage Z points toward the viewer in the standard Front view. Conversion is Softimage `(x,y,z)` to Blender `(x,-z,y)`, matching the existing native-geometry import bridge. For example, OpenXSI translation `(1,2,3)` is stored as Blender `(1,-3,2)`.

Existing scene geometry, camera rigs, lights and stored animation are **not rotated or migrated**. Opening an older scene leaves its native transforms intact; its old Blender Z position is now displayed as OpenXSI Y. The .blend data and stock Blender editors still use Blender's Z-up coordinates. No export/import axis defaults were changed. Any later native .scn implementation must use an explicit conversion rather than treating .blend channel values as Y-up.

## Updated controls

- Main right-panel object translation fields display/edit Y-up coordinates. Selected mesh point/edge/polygon positions and relative offsets use the same conversion. Proportional numeric movement still uses Blender's falloff behavior.
- Transform scale axes are reordered; negative scales keep their signs. Object rotation display/edit converts the basis, including Euler, quaternion and axis-angle objects. These values describe the same orientation; an Euler decomposition can differ from a simple channel swap.
- Red X, green Y and blue Z handles, remembered axis masks and move/rotate/scale commands use the corresponding axes. Global constraints use a named OpenXSI orientation so pressing Y inside an active transform also selects vertical Y. The orientation is selected while the modal operation is active and the prior selection is restored afterward. Helper orientations are retained as metadata in saved scenes.
- Local handles follow the rotated object basis with the same axis convention. View orientation retains screen axes; deliberately authored custom/reference orientations retain their own axes. NORMAL/GIMBAL retain the existing object-basis approximation; native component-normal/gimbal parity is not established.
- Custom handles are available in Object, Mesh Edit, Lattice Edit, Curve Edit and Surface Edit modes. Lattice/curve pivots use selected control points. Mesh component numeric fields are supported; disabled numeric fields for other component types have not been newly implemented.
- Keyboard V/C/X, quick transform buttons and mapped move-point menu routes share the conversion. Default Blender axis cycling when an axis is pressed repeatedly still applies. An already-constrained Y followed by another Y can release/change that constraint; this is separate from coordinate conversion.
- The viewport triad, header X/Y/Z view choices and grid-axis menu labels/colors agree with Y-up. Top is the Y-axis view and Front is the Z-axis view. Navigation face names and scene camera placement are retained.
- Explorer local and read-only global transform inspectors show the converted values. Local translation fields retain their existing parent-local channel meaning; choosing a manipulator orientation does not change these numeric channel definitions.

The adapters are a presentation/input boundary, not a replacement of Blender's coordinate engine. Other inherited modeling-operation axis parameters, stock Blender Item/Properties panels, Fcurve channel names, scripting APIs and exporters are not comprehensively converted in this release. Some older construction dialogs may still expose Blender-axis parameters; do not assume every axis-labelled field in every tool has been converted.

## Animation and preservation

Animation stays on native Blender channels. Right-click Insert/Delete Keyframe on adapted object position/rotation fields targets those native channels; Y translation keys Blender location Z. Rotation key insertion keys the native rotation representation rather than a computed proxy. Auto Key is supported by the setters. Proxy properties themselves are non-animatable and are not stored as a second set of transform curves. Use the supplied right-click key commands; direct I-on-field/key-color behavior is not certified. Scale fields remain direct reordered native channels.

Converted Euler fields use an XYZ orientation decomposition. Multi-turn numeric entry, native rotation-order presentation, delta layers, all keying-set interactions and complete native animation-editor channel relabeling are not implemented. Existing animation data is retained. No claim is made that all transform interaction and property-editor appearance now match native Softimage.

## Verification

25 focused checks cover basis/round trips, preservation of existing transforms on registration, object fields, nonuniform/negative scales, four rotation modes, parent-local channels, constrained global X/Y/Z and rotated Local Y movement, selected/relative mesh-point edits, native Y key storage, absence of proxy animation paths, save/reopen of a keyed transform, and unregister cleanup.

Ten automated desktop checks cover numeric entry, actual V-Y-2 and V-Z-3 actions, preservation of vertical displacement, C-Y-90 rotation, X-Y-2 scaling, actual green-handle dragging, Undo, lattice tool activation and actual lattice point V-Y-1. A separate short lattice worker also passes. The disposable workers close themselves. The Y-up screenshot was inspected; no fresh live native Softimage transform or side-by-side PPG comparison was performed.

Twelve focused/regression suites pass: coordinates, mesh component coordinates, component modes, proportional editing, modeling completion, six workflow states, viewport visibility/selection, camera/light behavior, main menu bar, keyboard mapping, Create Boolean and bounded fillets. Existing menu/parity inventories were refreshed. Retained native primitive reference data records provenance for the existing conversion convention; it is not a new native transform replay. Full native-certified route count remains zero.

All previous 0.416 source files are hash-verified unchanged. Use only **Launch-OpenXSI.cmd**. Blender 5.2 baseline, Blender 5.3 planning, deferred native .scn support, six-main-interface-only menu bar and deferred Product Help remain in effect.
