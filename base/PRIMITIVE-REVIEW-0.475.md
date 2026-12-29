# OpenXSI Blender 0.475 - seven polygon primitive editor review

Launch-OpenXSI.cmd starts this release. Earlier releases are preserved.

Cube, Grid, Cylinder, Cone, Torus, Disc and Icosahedron now use the approved
Sphere family styling: compact tabs/name/groups, dark subdivision combo,
joined rounded value/slider controls, fixed divider and light range fill,
shared borderless revert/preset icons and descriptive hover labels. Tab spacing
uses actual font widths. Width and height resize independently; text stays at
its normal size and input uses the same anchors as rendering. These layouts
adapt the reviewed Sphere measurements to retained primitive declarations;
they are not newly native-certified layouts for all seven kinds.

Numeric/name/Boolean/method/rule edits, key insertion and preset loading use
Blender's shared scene Undo. Drag previews commit once on release and restore
on Escape; Undo/Redo during a preview cancels that uncommitted gesture. Stable
Blender session identity follows rename and object recreation. Missing targets
remain inactive until Redo restores them. Closing an inspector does not discard
its global scene history. Camera/light/curve/implicit/surface/operator families
retain their prior behavior; they are not included in this review batch.

151 real desktop assertions pass across all seven: typing, independent width and
height resizing, mapped input, unrelated-object Undo/Redo ordering, rename,
preset restoration, key insertion/removal, slider preview/cancel, and main-window
Undo/Redo after closing the editor. 44 guard/scope/identity checks pass. The
32 retained native Softimage geometry cases pass count/positions/connectivity/
winding replay; one previously unsupported degenerate Torus case remains
explicitly skipped. Registration/keymap/modeling entrypoint checks pass. Desktop
screenshots were inspected separately from native evidence. Owned windows close.

Fresh native defaults/geometry/global-Undo capture is prepared in project root:
Run-Primitive-Editors-Comparison.cmd. Its receipt was not yet available when this
release was packaged, so no fresh native editor contract result is claimed.
The current content/default/range provenance remains the retained Softimage
2015 SP2 13.2.163.0 fixtures. Native PPG screenshots for these seven have not
been freshly supplied or compared side by side. No manual interactive native
visual certification was performed. Native exact fonts/chrome/icons, full
construction history, subdivision semantics, extreme dimension limits and
broader animation remain gaps. Existing finite mesh/authored-data/UV/shape/weight
protection is retained; Sphere's special huge-radius behavior is not generalized
without native evidence. Do not mark all seven editors or all menus finished.

See validation/summary.json, validation/primitive-review-475, and
validation/primitive-389-results.json. Run test_primitive_review.py with the
bounded project controller tools/run_owned_blender_test.py --timeout 240.
Run test_primitive_review_guards.py, test_primitive_parity.py and test_blender.py
with Blender --background --factory-startup --python-exit-code 1 --python SCRIPT.
Product Help stays deferred. Earlier menu counts do not establish native parity.
