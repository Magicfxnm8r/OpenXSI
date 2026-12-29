# OpenXSI Blender 0.477 - surface primitive editor review

Launch-OpenXSI.cmd starts this release on Blender 5.3.0. The detached-launcher
folder fix is retained and tested from a temporary standalone copy.

Surface Cube, Grid, Cylinder, Cone, Torus, Disc and Sphere now share the reviewed
Sphere/polygon/curve styling, measured tab widths, borderless revert/preset
icons and hover labels, joined number/slider controls, fixed divider and range
fill. Width and height resize independently with mapped input. Surface editors
retain primitive and Geometry sections, subdivisions, angular extents and
closure controls; polygon-only subdivision rules are not added.

Numeric edits, rename, key insertion and preset loading use Blender global
Undo. Slider previews commit once and Escape restores without consuming scene
history. Stable session identity follows rename and global Undo/Redo; closing
an inspector retains scene history. Geometry/default/range implementations and
authored-data guards are unchanged.

147 actual desktop assertions pass across seven editors, covering widened
input, unrelated-object Undo ordering, rename, presets, key Undo, slider Escape
and main-window Undo/Redo after closing. Six background suites pass, including
50 retained native curve/surface and 24 low-subdivision fixture cases, 50 data
preservation and 20 animation/save checks, polygon replay and registration.
Fresh native captures and native PPG side-by-side/manual interactive visual
certification were not performed. Screenshots were inspected separately.

These layouts adapt the approved common styling to retained native parameter
declarations. Native single-patch topology, repeated knots, full construction
history, subdivision/animation semantics, extreme limits and exact appearance
remain open. Some Blender surfaces use multiple clamped patches or equivalent
Bezier spans; no full native editor certification is claimed. See retained
PRIMITIVE-EDITORS-0.437.md for representation limits and reference provenance.

Earlier releases and Softimage installations remain preserved. Source archive
excludes profiles, cache and generated blend test files. Product Help remains
deferred. This batch does not complete all menus or property editors.
