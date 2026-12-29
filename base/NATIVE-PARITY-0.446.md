# Native parity checkpoint 0.446

Full native parity is NOT finished. This release continues 0.445 and replaces the old Subdivision route's generic Catmull-Clark modifier with a retained, native-indexed mesh generator. No whole route is certified.

## Implemented

Model > Create > Poly. Mesh > Subdivision creates a new polymsh while retaining its input, as observed from native MeshSubdivide. Catmull-Clark and Linear reproduce indexed points and exact oriented polygon loops at levels 1 through 4. XSI-Doo-Sabin level 1 reproduces the native corner-cutting refinement, including boundaries and n-gons. Loop at level 1 reproduces pure-triangle Catmull-Clark and Linear triangle splitting, including Linear mixed-face inputs. XSI-Doo-Sabin ignores the Loop flag as native does.

Native subdivision orders original vertices, edge chains and face-interior rings separately. The evaluator reproduces these orders and native polygon starting corners rather than accepting a visually similar host modifier. Comparisons use a 0.000002 position tolerance after coordinate conversion into Blender float32 data; this is not native double-precision bit equivalence.

The retained output stores its input ID reference and regenerates after supported input mesh edits. It preserves input data, output transforms, parent-face material assignments and smooth flags. Authored output geometry, UVs, shapes, weights or unsupported attributes pause regeneration. Missing inputs preserve the last result. Save/reopen retains the input reference and regeneration behavior. Inspect through Explorer Data or Modeling Operators. Existing old modifier stacks and earlier builds are not migrated or changed.

## Evidence and tests

136 fresh native MeshSubdivide operator cases were collected in isolated Softimage 2015 SP2 13.2.163.0 workers. The final 112-case comparison corpus covers cube, sphere, grid, triangle, bent open quads, mixed faces, pentagon and tetrahedron. Eighty-six cases match actual Blender mesh points and oriented polygon loops. Twenty-six cases remain explicitly unsupported: 16 repeated Loop cases, 2 mixed-face Catmull-Clark Loop cases and 8 repeated XSI-Doo-Sabin cases. These cases are retained as open failures of coverage, not counted as implemented.

1266 fresh checks pass: 461 subdivision/native/preservation checks, 5 real desktop dialog/Explorer confirmation-and-cancel checks, 762 replayed native Sphere/data checks and 38 Sphere desktop/layout checks. The separate existing modeling regression passes for evaluated Bend/Twist/Taper, extraction, curve conversion, retained subdivision and input-UV preservation. The 94 Sphere fixtures are historical 0.444 evidence replayed here; they are not fresh native captures in this release. Replacement Subdivision dialog screenshot inspected; it is visibly a Blender confirmation form and is not native UI certification.

Reproduce with Blender 5.2 --background --factory-startup --python test_subdivision_native_446.py. Use --factory-startup --enable-event-simulate --python test_subdivision_desktop_446.py for disposable desktop tests. reference/subdivision-446/collect_reference.py recollects native data into a new output directory with --kind extended, higher or doo. Provenance and original query scripts/logs are retained. Native edge index order, normals and UV transfer have not been certified.

## Licensing

Every Softimage launch includes -standalone and child-only ADLM_LICENSE_METHOD, SOFTIMAGE_LICENSE_METHOD and SILicMethod set to Standalone, with ADSKFLEX_LICENSE_FILE cleared. XSIBatch logs -standalone as unknown/ignored; its effective reference-worker mode uses the Standalone environment and -processing, which the installed help documents as not taking a license. The current helper also includes -nofallback. No rendering, system-license changes or network-license configuration is used. Historical launch scripts retain their original flags as evidence and must be adapted before reuse. Every owned worker closed; the original user session was not controlled or closed this release.

## Still unfinished

The Subdivision form is a confirmation dialog with explicit unsupported cases, not a complete persistent native PPG. Loop starts disabled here, while native MeshSubdivide defaults to enabled. Native levels 5-10, repeated Doo-Sabin/Loop, mixed-face Catmull-Clark Loop smoothing, animated parameters, native construction-stack placement, evaluated/linked source data, UV/shape/weight/cluster/crease transfer, edge indices, shading normals and exact transformed-input semantics remain open. Unsupported inputs are rejected while retaining data. This is a conservative implementation policy, not native rejection behavior.

The full audit remains 1284 routes, 725 mapped, 559 unavailable, 139 retained-catalog branch checks and 4 supplemental-section deviations. Mapping does not establish parity. All native animation/retiming/HLE/preferences, camera/light/render controls, native formats including .scn, and exact UI/font/icon/chrome gaps in the full ledger remain open. Native helper recovery in 0.445 supersedes the historical timeout note. Full native-certified routes remain zero.

All prior 0.445 source files were hash-verified unchanged. Use Launch-OpenXSI.cmd from this separate release. Read FULL-NATIVE-PARITY-STATUS-0.446.json for the current gap ledger.
