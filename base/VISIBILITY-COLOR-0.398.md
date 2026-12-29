# OpenXSI 0.398 — visibility, shaded color and Explorer tree

This release addresses the three reported problems: H could hide but not restore the sphere, a red shader appeared grey in Shaded mode, and the Explorer tree differed from the supplied Softimage reference.

## Visibility

**H now toggles the selected objects between hidden and visible.** A logical selection is retained while the objects are hidden, so pressing H again restores them. Multiple selected objects and renames are covered. The Explorer keeps hidden selected objects highlighted and adds an H badge to their icons. Selecting a hidden object in the Explorer and pressing H reveals it. Hide and Deselect remains a separate command.

**Alt+H**, or **Display → Unhide All Objects**, reveals all object-level viewport hides. If an object was already hidden using the previous build, use either of those once, or select its Explorer row and press H. Unhide All retains a logical toggle selection when one exists. It does not change render visibility or override excluded/hidden collections and other visibility layers.

Explorer isolation membership is refreshed after visibility changes. The viewer also notices visibility changes on its focused object, rather than waiting for a different active object. This addresses the case where the hide flag was cleared but the object was still absent from the preview.

Blender cannot keep a hidden object in its ordinary visible selection list. The new logical selection uses actual object references, not names, to implement this bounded Softimage-style behavior. Complete native selection and pass/override semantics are not claimed. H is the native shortcut; Alt+H is a provided compatibility alias for Unhide All.

## Shaded material colors

The Shaded choice now uses Blender Solid with **material colors**, rather than leaving the viewport in another color mode. OpenXSI material creation, assignment, material-browser assignment and shader inspection connect simple surface colors to the material’s viewport color. Subsequent unlinked Base Color/Color edits update that viewport color automatically. A live edit through the actual RGB material popup is tested.

This covers local, simple unlinked constant colors on a directly connected surface shader, including the red Principled counterpart used in the captures. Linked/texture-driven colors are not guessed; use Material Preview for evaluated shader graphs. Linked read-only materials are not rewritten. Workbench lighting remains an approximation, not native Phong rendering. The shader graph is preserved; the synchronized property is the material’s viewport color.

## Explorer appearance

The Sphere generator is now nested **inside Geometry**. Clusters and Geometry Approximation sit under Polygon Mesh, matching the supplied hierarchy more closely. Clusters currently represents Blender vertex groups; Geometry Approximation retains its existing modifier-based counterpart.

Original small vector icons distinguish the scene root, mesh object, Polygon Mesh, Geometry, Sphere generator, Clusters folder, material, shader and property rows. Connector stems stop at the last sibling, and horizontal connectors are dotted. Display uses italic styling; the World proxy is labeled Ambient Lighting without the implementation suffix in the tree. Actual object, material and shader names remain unchanged. Camera_Root and inherited Scene_Root material ownership are not fabricated where Blender has no corresponding rig/property ownership.

These are improvements toward the native reference. Full toolbar menus, exact glyph/spacing parity, saved Explorer layouts and native shader/property semantics remain unfinished. Earlier Explorer runtime/save limitations and material-folder limitations still apply. The 22 disabled operations remain set aside.

## Evidence and checks

- Fresh **Softimage 13.2.163.0** fixture: the selected sphere stays in native selection through two ToggleVisibility(viewvis) calls; viewport visibility changes true/false/true and render visibility stays true. The worker closes after its atomic result.
- **17 data checks** cover toggle selection, multi-object hide/show, rename, explicit reveal, selecting a hidden tree object, render visibility, live solid color, linked-input preservation and hierarchy.
- **16 self-closing desktop checks** exercise actual H events over ordinary viewports and the Explorer, repeated reveal, Unhide All, local-view membership, live red shader color and real captures.
- **22 inherited material desktop checks** pass, including real folder clicks, RGB editing and confirmation that an RGB popup edit also updates the material’s Solid viewport color.
- Twelve inherited data/workflow suites pass; enabled-menu and modeling-behavior suites were repeated after the final visibility changes. Fresh menu audits retain 1,339 runtime routes and 755 mapped counterparts, with zero newly fully native-certified routes.
- Previous 0.397 release files were checked against their baseline hashes. Earlier releases are preserved.

[Explorer with the red shaded sphere](validation/398-explorer-preview.png) · [Ordinary shaded viewport](validation/398-red-shaded-preview.png)
