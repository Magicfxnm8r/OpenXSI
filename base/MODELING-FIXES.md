# Inherited construction fixes from 0.275

Polygon Mesh Merge previously accepted Surface inputs in the menu, but then filtered those inputs out during construction. It now includes every selected editable Surface object's evaluated geometry. A numerical regression fixture compares the merged vertex and face totals with both source evaluations.

Inherited Extrude, Loft, Sweep, Revolution and mesh Merge outputs now retain source object references. Four-Sided, Blend and Polygonizer outputs retain the same references. The Select Construction Sources command introduced in 0.285 can restore those inputs even after they are renamed. These references support selection; they do not create live construction history or automatic rebuilding.

## Diagnostic selection Undo in 0.285

Diagnostic selection now enters Edit mode before changing the selected components. This gives Blender a prior selection state to restore. UI-confirmed checks cover Undo/Redo of generated geometry, measurement attributes and diagnostic selection. The earlier 0.262�0.284 diagnostic builds predate this selection-Undo fix; their per-build checks covered numerical selection and dialog cancellation.

