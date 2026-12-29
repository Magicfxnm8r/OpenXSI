# OpenXSI Blender 0.455

Run **Launch-OpenXSI.cmd** with Blender 5.3.0. This release separates the Blender-only tools from the retained Softimage menu rows in four branches.

| Menu | Blender tools |
|---|---|
| Animate → Create → Skeleton | Blender Modes → Edit Bones, Pose Mode, Object Mode |
| ICE | Blender → Geometry Nodes → four existing commands |
| Simulate → Modify → Cloth | Blender Options → Physics Options |
| Simulate → Modify → Soft Body | Blender Options → Physics Options |

The four parent menus now preserve the retained catalog’s labels, order, section headers and separators. Each ends with a supplemental submenu. All nine relocated commands retain their existing dispatch paths. This batch verifies menu structure against the retained catalog. Live Softimage appearance and operation parity remain open.

On Blender 5.3.0, the desktop menu controller verified all four branches and nine relocated entries. The full menu regression passed 1,137 assertions. See **validation/menus-455**.
