# Open XSI – Blender 0.235: modeling construction

Four more catalog entries are connected: Four-Sided under Poly. Mesh and Surf. Mesh, plus Poly. Mesh Blend and Polygonizer. Modeling completion remains in progress: 300 of 333 catalog leaves are mapped; 33 commands remain disabled and 9 submenu contents remain unrecovered. A mapped counterpart does not establish native parity.

Run Launch-Open-XSI-Blender.cmd and select Model (1). Earlier builds remain preserved. Blender 5.2 remains the baseline; the Blender 5.3 planning note remains separate.

## Four-Sided

Select exactly four open, single-spline 3D curve objects, with no bevel or extrusion. Make the first boundary active. Ends must form a connected perimeter; other boundaries are ordered and reversed by endpoint proximity. Choose Create > Poly. Mesh > Four-Sided, or the corresponding Surf. Mesh entry. Samples per boundary controls a square grid (4–128 samples).

The tool samples world-space curves and builds a Coons patch. Endpoints within a relative tolerance of 0.00001 of the boundary extent are averaged. Larger gaps and collapsed corner spans are rejected. Sources remain editable and unchanged, but the result is a static polygon mesh on both routes. Native NURBS history, isoline/trim-curve picking, separate U/V subdivision controls, and automatic fold/self-intersection repair are unavailable. Use simple boundaries with unambiguous corners.

## Blend

Select exactly two mesh objects, each with one simple closed boundary loop. Both loops must have equal vertex counts, at most 512. Choose Create > Poly. Mesh > Blend and set Maximum gap. The tool finds the best cyclic alignment and direction, then bridges corresponding vertices with quads. Every gap must be within the limit. Coincident vertices, multiple loops, non-manifold edges and mismatched counts are rejected.

A new mesh contains both evaluated sources and the bridge. Sources remain. This bounded counterpart does not reproduce native partial boundary matching, attribute transfer or construction history. Face normals are recalculated on the new object. UVs, materials, custom normals and other source attributes are not transferred. Check complex boundary shapes for crossing or twisted faces.

## Polygonizer

Select closed manifold mesh objects, choose Create > Poly. Mesh > Polygonizer and set Voxel size. Evaluated world-space geometry is assembled and Blender voxel remeshing generates a static mesh. Smaller voxels increase detail and memory use. The operation rejects a bounding grid exceeding 256 cells on an axis or 256 cubed cells total. Sources remain; an empty remesh rolls back the output.

Native null, curve and point-cloud isofields, density/falloff, motion vectors, cache and time-dependent field controls are unavailable. Materials and custom attributes are not carried over. This is a mesh-volume counterpart, not the Softimage Polygonizer algorithm.

## Reference evidence

Documented reference: installed Autodesk Softimage 2015 SP2 offline user guide, pages generating_PickingBoundariesUsingFourSided.htm, polys_BlendingandMergingPolygonMeshes.htm, and propref_topogen_Polygonizer.htm. Native Four-Sided uses four boundary curves; native polygon Blend bridges nearby boundaries; native Polygonizer builds an isosurface around multiple input types. These descriptions informed the command mapping. No live Softimage output comparison or manual interactive review was performed for the four additions. Their algorithms and limits are OpenXSI implementation choices.

## Verification

See validation/summary.json. The new analytical and failure fixtures check curved boundary interpolation, a known Coons interior, reversed/unordered inputs, mesh counts, closed bridge topology, gap rejection, voxel bounds, output manifold topology, source preservation, open-mesh rejection and actual operator dispatch for all four routes. Existing modeling, reference, workflow, animation, component and menu suites are rerun. Automated desktop checks remain distinct from native comparisons and manual review. The 0.234 native preset comparison evidence is historical; that bridge is unchanged in this release.

The complete remaining list is in MODELING-REMAINING.md. Historical MODELING-0.234.md explains inherited modeling features.
