# Open XSI 0.449 — 100 previously unmapped entries

The requested 100-entry batch is implemented and tested as bounded host counterparts. The unmapped count falls from 545 to **445**. The full inventory contains 1,284 routes, 839 mapped counterparts, 139 branch checks and four supplemental differences. The original 559-entry queue now contains 114 bounded counterparts and 445 unmapped entries. **Full native parity is unfinished; zero routes are fully native-certified.** A mapped counterpart is not a certified native implementation.

## The 100 additions

| Group | Entries | Result |
|---|---:|---|
| Hair creation, grooming and display | 41 | Editable polygon-curve guides, real geometry changes, surface following, preview/render companions and editable material controls |
| Hair force creation | 9 | Real force carriers; Toric uses a torus surface field |
| Multi rigid-body constraints | 5 | Actual active-anchor networks with real endpoints and enabled springs |
| Render regions and option copying | 11 | Actual borders, projected selection tracking, Cycles preview policies, pass/viewport copies and shared image/timing settings |
| Optional panels and Main Shelf alias | 12 | Working popup controls and real MCP/module/transport/ruler visibility |
| View tools | 7 | Object isolation, weight paint/settings, shader text, rendered preview, geometry spreadsheet, scene diagnostics and saved view presets |
| Help resources | 8 | Installed guide/SDK topics and movies, project learning links, honest About identity and project release notes |
| File and plug-in utilities | 5 | Non-overwriting .blend backups, actual .blend merge, external-file inspection and host add-on managers |
| Cluster-center deformers | 2 | Bind existing nulls without moving them; real point deformation |
| **Total** | **100** | Every entry has a contract, limitation and test receipt |

Read BATCH-100-CONTRACTS-0.449.csv or its JSON version for every path and its exact scope. The complete original queue remains in ROUTE-559-WORK-QUEUE-0.449.csv.

## Important compatibility limits

Hair uses explicitly owned guide, preview and render curves, not native Softimage hair interpolation or dynamics. Mesh emission uses face centers; native emission, editable segment representation and defaults differ. Source curves must be open polygon curves; Bezier/NURBS conversion is not implemented. Native frizz, kink, density, maps, solver behavior, operator history and weighting are incomplete. Host defaults include length2, segments8 and full tube preview, whereas observed native parameters include Length10, Segments10, DisplayPercentage10 and a different editable point representation. Host scale default1.2 also differs from native operator default1. Source geometry stays intact; unsupported shared/linked/override/modifier/shape-key guide data is rejected. Allocation is limited before output construction to 2,048 strands and 65,536 guide points.

Preview percentages preserve full render geometry. Cycles pixels verify that the full render companion draws, while guide and preview objects remain excluded from rendering. The material command reuses current materials, exposes bound hair controls and preserves custom shaders; native mental-ray appearance and Eevee hair shading are not calibrated. Surface locking follows source polygon centers, with FIX moving complete strands and STRETCHY retaining tips. Emitter topology mismatches pause following. Native root projection, surface orientation, topology propagation, animation/cache and complete point-transform modes remain incomplete. Root-unlocked cursor/tip rotations are explicit.

Fresh native 2015 SP2 research collected 28 command definitions and seven grooming operator cases. Scaling by two matched all 56 measured editable native points exactly, on four quad-emitter guide samples with roots inferred from emitter vertices. This does not certify the full Scale route. Cutting, combing and attenuation differ numerically in those samples: maximum position errors approximately0.032684,0.075477and0.054728 respectively. Their host operations work and are tested against their documented contracts; these native discrepancies remain open. They are not counted as passing native-parity comparisons.

Force kernels, axes, falloff, units and simulation outputs are approximate host counterparts. Eddy/Fan use vortex/wind fields; Toric uses a real force-bearing torus surface rather than the native analytic kernel. Multi-constraint commands create an active-anchor star at the cursor, replacing native interactive picking. Native solver equivalence is unverified. Existing-null cluster-center commands retain the 0.448 ordinary single-mesh restrictions.

Render refresh policies require Cycles and share scene pause settings. Camera/time/border mode uses a two-second settling period and differs from native triggers. Per-pass borders share the scene renderer; Copy Options covers image size/format, timing and border settings, excluding engine/world/shaders/output path. Optional controls use a compact host popup, with native embedded placement and resizing incomplete. View presets restore poses and panel flags, not physical editor splits. Spreadsheet inspection does not evaluate ICE. Code editing requires an existing internal OSL Script node; weight brushes depend on installed host assets.

Backups/merge use .blend, not .scn. External Files inspects images/libraries and permits image-path edits without automatic reload. Plug-in managers are host add-on managers and do not load XSI binary plug-ins. Help depends on local installed resources; browser rendering and movie codecs are unverified. About/Learning Path/What's New describe this compatibility project. Mental Ray/Syflex links use installed user-guide topics rather than complete external vendor manuals.

## Validation and preservation

1,017 recorded checks pass:173batch data checks,103batch desktop checks,13native-reference/render checks,529shared primitive desktop checks,16main-menu checks,25coordinate checks,102cluster-center checks,31cluster checks and25generator-input checks. The bottom-strip regression also passes. Batch receipts cover all100unique selected paths:56data-operation paths and44desktop/resource paths. Resource checks establish readable targets; they do not certify external browser or codec rendering. Desktop checks include real editors, actual borders, parameter cancellation/confirmation, hair Undo/Redo, matching render companions and shader controls. Screenshot review caught and corrected a UTF-8 regression in four shared-label lines; original label text was restored and menu/transport checks rerun. Screenshots were inspected; no native pixel/UI certification is claimed.

All prior0.448source files are hash-unchanged. Earlier builds and deliverables are preserved. The archive excludes profiles, temporary files and Python caches. Native workers explicitly used -standalone plus child-only Standalone settings, cleared ADSKFLEX_LICENSE_FILE, and additional -processing no-license/no-render plus -nofallback because XSIBatch ignores -standalone. No installed files or global license settings were changed. Both native workers and all owned Blender test workers closed. The user's original Softimage session was not controlled or closed.

Continue from0.449 and preserve this ledger. The remaining445unmapped entries and all documented native gaps remain open.
