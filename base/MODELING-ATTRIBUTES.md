# Modeling measurement attributes

These attributes are static measurements of the geometry at execution time. Mesh attributes use the original active local mesh, excluding modifiers. World-space distances are in scene world units, not automatically converted to display units. Read the named attributes in Geometry Nodes as needed.

| First build | Attribute | Domain / type | Meaning |
| --- | --- | --- | --- |
| 0.252 | openxsi_arc_length | Point / Float | Cumulative sampled curve length from the first point |
| 0.253 | openxsi_curvature | Point / Float | Discrete turning angle in radians per world unit; open endpoints use zero |
| 0.269 | openxsi_island_id | Point / Integer | Connected vertex-island index, starting at zero |
| 0.270 | openxsi_edge_length | Edge / Float | World-space edge length |
| 0.271 | openxsi_face_area | Face / Float | World-space polygon area |
| 0.272 | openxsi_corner_angle | Corner / Float | Interior angle in radians, including concave reflex angles |
| 0.273 | openxsi_valence | Point / Integer | Number of incident edges |
| 0.274 | openxsi_boundary_distance | Point / Float | Shortest edge-path distance to a boundary; -1 when unreachable |
| 0.275 | openxsi_planarity | Face / Float | Maximum vertex distance from the polygon's calculated plane |

An existing attribute with an incompatible type or domain is rejected and preserved. Compatible named attributes are updated. Values are not automatically recalculated after editing geometry or transforms.
