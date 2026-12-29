# Open XSI 0.448 — two component-cluster commands

Two previously unmapped entries now have working, native-referenced implementations. The inventory is 1,284 routes, 739 mapped counterparts and 545 unmapped entries, with 139 branch checks and four supplemental differences. Of the original 559 unavailable entries, 14 now have tested bounded counterparts across 0.447–0.448. No route is fully native-certified. Full native parity remains unfinished.

## Implemented

**Edit → Create Non-Overlapping Cluster** creates a real point, edge or polygon cluster, excluding members already in existing clusters of the same domain. Other domains do not exclude components. A fully covered selection creates no empty cluster. Multiple edited meshes retain independent per-mesh memberships; batches validate name conflicts before writing. Hidden components are not added. Existing clusters remain unchanged. Native fixtures directly compare all three domains and the fully-covered case.

**Edit → Create Cluster with Center** creates a component cluster, a null parented to its mesh and a real Hook deformation. The null is selected. Its position averages selected component centers, rather than the unique bound vertices: points use their coordinates, edges use midpoints, and polygons use vertex-mean centers. Fresh Softimage cube and asymmetric mixed quad/triangle fixtures verify placement, parenting, unchanged creation geometry and every point after a center translation in all three domains. The original mesh points remain intact; the retained deformation survives save/reopen.

## Limits and safeguards

Cluster Center currently accepts one ordinary edited mesh with unshared data, no modifiers or shape keys, and no retained OpenXSI primitive/subdivision history. Linked and overridden data, regional drafts, collapsed transforms and nonfinite coordinates are rejected. This is a deliberately limited counterpart, not native construction-stack parity. Bound cluster membership edits/deletion are refused until its Hook modifier is removed, preventing stale bindings. Rename and selection remain available. Later topology changes, native membership propagation, animation, weighting, complete rotation/scale and arbitrary parent transforms lack native comparisons. Host Hook point indices and host null display are used. Native PPG, Explorer selection and pixel parity are unverified. Non-overlap recognizes tracked OpenXSI clusters, not unrelated host attributes or vertex groups.

Interactive testing exposed cluster metadata loss when Undo crossed mesh-editing and object modes. The command now commits the pre-command mesh and records an object-mode checkpoint before creating cluster metadata and deformation. Desktop Undo/Redo verifies exact earlier cluster metadata, null and modifier restoration. Exact native Undo stack structure remains unverified. A newly added, initially unindexed point is assigned a valid index before binding.

## Validation and preservation

170 fresh checks pass: 102 data/native-fixture/preservation checks, 12 actual desktop menu/Undo/Redo/keyboard-transform checks, 31 existing cluster regression checks, and 25 retained generator-input regression checks. Nine final native cases were collected: three non-overlap and six center cases; earlier cube-only center probes are retained in the work folder as research. Native workers were isolated and closed after results. No original user Softimage session was controlled or closed. The screenshot was inspected and documents host behavior, not native visual certification.

All native launches explicitly included -standalone and child-only Standalone settings with ADSKFLEX_LICENSE_FILE cleared. Because XSIBatch ignores -standalone, workers also used documented -processing no-license/no-render mode and -nofallback. No global licensing or installed files changed. The portable collector under reference/clusters-448 takes a fresh output directory and refuses to replace prior evidence.

The prior 0.447 source is hash-unchanged. The package excludes profiles, temporary files and Python caches. Continue from 0.448, preserving prior builds and the 559-row work queue. The file-exchange, subdivision, rendering, animation, .scn, ICE/hair and exact UI gaps recorded in earlier releases remain open.
