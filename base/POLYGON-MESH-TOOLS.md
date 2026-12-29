# Polygon Mesh tools — 0.11

This release enables all 43 commands in Model > Modify > Poly. Mesh, its three Boolean commands, and all 14 Get > Primitive > Polygon Mesh entries. These are Blender equivalents; they do not reproduce every XSI tool option.

## Start

Run Launch-OpenXSI.cmd in this folder. It uses an isolated profile and leaves your normal Blender startup alone. Keep the folder together. Existing releases remain available.

Create a mesh from Get > Primitive > Polygon Mesh. Select a mesh before opening Modify > Poly. Mesh. Commands enter Edit mode automatically. Use Point, Edge or Polygon selection on the right and select suitable components with the mouse. Most commands affect selected components only. Undo with Ctrl+Z.

## Selection and interaction

- Add/Edit Polygon activates Blender Poly Build. Knife and Split Polygon activate Knife; draw the cut and confirm with Enter. Add Smooth Edge Loop activates Loop Cut; point at an edge and follow Blender's on-screen controls.
- Add Vertex adds one point at the scene 3D cursor. It is not a click-to-place tool.
- Add Edge and Apply Slice Between Two Vertices connect selected vertices through faces. Select two nonadjacent vertices on a face.
- Weld Point merges selected vertices at their center. Weld Points To Target requires the target vertex to be selected last and active.
- Bevel, extrude, inset/outset, thickness, subdivision, slicing, reduction, filters and path commands open settings when needed. Accept the settings to apply the operation.
- Bridge Polygons bridges two disjoint selected faces, removing their caps, or selected boundary loops. Bridge Boundary Points/Edges requires compatible open edge loops.
- Cap Hole needs an open boundary; zero sides means no side-count limit. Edge rotation requires a suitable shared internal edge.
- Boolean Union/Intersection/Difference requires at least two selected mesh objects; the active object receives editable Exact Boolean modifiers. Operand objects are retained. Hide operands to inspect the result clearly.

## Differences from XSI

- Curve duplication/extrusion requires one curve object with one spline. Choose its name in the dialog and increase Steps for a curved path. The selected patch follows relative path offsets without rotation or banking. The original curve is retained.
- Local Subdivision Refinement and Dice use selected-component subdivision. Turn Polygon Internal Edges creates alternate triangles. Polygon Reduction triangulates selected faces before decimation.
- Filters select matching components; they do not remove geometry. Point Count means valence and Size means distance from the local origin. Edge Count means adjacent faces and Size means length. Polygon Count means sides and Size means area. Boundary selects open-boundary components.
- Blender's selection requirements and topology rules apply. An operation may reject unsuitable geometry; enabled does not mean every selection is valid.
- Empty creates an empty mesh; the six special solids are native meshes with no external add-on dependency.

## Validation

Automated Blender 5.2 tests exercise all 43 command paths, all 14 primitive creation paths, editable Boolean results, automatic Edit-mode entry, closed curve-extrusion topology, and uniform special-solid topology. The four interactive tools were also activated and verified in windowed Blender. This verifies dispatch and representative inputs; it is not a claim that every XSI interaction or every possible mesh has been tested.

See SOFTIMAGE-MENU-GAPS.md and MENU-COVERAGE.csv for the remaining menu gaps throughout the interface.
