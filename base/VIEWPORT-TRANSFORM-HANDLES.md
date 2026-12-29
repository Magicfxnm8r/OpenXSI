# OpenXSI for Blender 0.42

Adds the missing object-space transform gizmos: red X, green Y and blue Z handles in every modeling viewport. Scale uses square-end handles, Translate uses arrowheads, and Rotate uses colored rings. They follow S/R/T activation, hide disabled axes, align with the selected Global/Local/View/custom orientation, and hide on return to the Select tool. Mesh component handles use the selected vertices' median. The displayed handles invoke Blender's native axis-constrained transforms rather than merely drawing indicators.

Live verification: Scale handles visible in all four views; Translate handles visible; dragging the red handle moved a cube to X=1.95097 with Y=Z=0. Rotation rings checked. The 264 axis-state regression passes. Native Blender Z-up coordinates are retained; this does not convert scene coordinates to Softimage Y-up. Multiple selection and component pivot support is approximate, not full XSI pivot parity. Previous releases preserved.

