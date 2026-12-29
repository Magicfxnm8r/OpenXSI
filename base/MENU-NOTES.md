# OpenXSI for Blender 0.3

An early XSI-inspired workspace and controls running on Blender's real modeling engine. Tested with the installed Blender 5.2.0 LTS on Windows.

## Start

Double-click **Launch-OpenXSI.cmd** in this folder. No Rust, compiler, add-on installation or administrator access is needed. Keep the Python files beside the launcher. If Blender is elsewhere, edit the BLENDER path in the launcher.

The launcher starts a fresh scene in a separate Blender process, using an isolated profile in this folder. It does not replace your normal Blender startup file or preferences, or install into C:\OpenXSI. Your earlier OpenXSI builds are preserved.

## First use

Allow a few seconds for four independent viewports: Top, Camera / user perspective, Front and Right. The Camera label means a navigable perspective view, not the scene render camera. Use the OpenXSI menu in a viewport header, or the OpenXSI sidebar tab in the perspective viewport. Press N over a viewport to show/hide its sidebar. Blender's own menus, Outliner, Properties and timeline remain available.

| Control | Action |
|---|---|
| Hold O, then left-drag | Orbit the view; release O to finish |
| Hold Z, then left-drag | Pan the view; release Z to finish |
| Mouse wheel | Zoom |
| Escape / right-click during navigation | Restore the view before navigation |
| V | Translate selected object/components |
| C | Rotate selected object/components |
| X | Scale selected object/components |
| F | Frame selection |
| T | Mesh point selection |
| Ctrl+Z / Ctrl+Shift+Z | Blender undo / redo |
| Ctrl+Space over a viewport | Maximize / restore |

Transform commands use Blender's modal interaction: move the mouse and left-click or Enter to confirm, Escape to cancel. Keyboard overrides apply in the 3D view for object mode and mesh editing. Other editor types retain Blender shortcuts. X replaces Blender's Delete shortcut here; use the Delete key or Blender menus for deletion.

## Working controls

- Get Primitive: cube, sphere, cylinder, cone, torus, grid, Bezier curve and NURBS curve.
- Polygon Modify: extrude, inset, bevel, subdivide, triangulate, quadrangulate, recalculate normals and merge by distance. Select Point/Edge/Polygon first; these commands require mesh Edit Mode.
- Object, Point, Edge and Polygon selection.
- Editable object scale, Euler rotation and location, plus reset object transforms. These are local object channels; parent, constraint and component editing behavior remains Blender's.
- Blender undo/redo, frame selection and viewport maximize/restore.
- Save/Open use actual Blender .blend files and Blender's save prompts.

## Prototype limits

This is a working starting point, not the completed XSI menu system or a pixel-matched XSI skin. The expanded reference hierarchy includes 174 menu branches, with 85 reference-command connections to Blender, plus the quick modeling tools. Unsupported leaves are dimmed and labeled [unavailable]; branches without recorded contents say Reference contents pending. This is not a complete menu reference audit. The gray skin, a left-side XSI toolbar, remaining menu-reference gaps, project manager, exact navigation cursors and full shortcut parity are still to come. The Model toolbar currently lives in Blender's right OpenXSI sidebar, organized into Get, Create and Modify panels. Enabled commands invoke Blender tools; unavailable commands are reference placeholders. Enabled commands can also dim when selection or mode requirements are not met. Several connections are approximations, explicitly named in the menu.

Native XSI .xsi scenes and Softimage plug-ins, including the existing Redshift installation, are not loaded by this prototype. Blender materials and render engines remain Blender's. No rendering integration is added here. This package is a Windows launcher; Blender itself supplies the cross-platform engine. A webpage version is not included.

Opening an existing .blend file may load its saved workspace instead of these four views. OpenXSI controls remain registered for this launch. Launching again starts a fresh scene; save your work before closing.

## Verification

Automated checks passed against Blender 5.2: registration and cleanup, exposed operator availability, real sphere creation/subdivision, component selection, all object rotation-mode resets, orbit/pan calculations and shortcut registration. The visible Blender process started without a Python error. Desktop inspection now confirms the four-view presentation and OpenXSI sidebar. Live mouse checks confirmed wheel zoom, hand-control panning, axis-view switching and navigation-sphere dragging. The desktop control tool cannot hold a keyboard key during a mouse drag, so the user has now confirmed O+drag orbit and Z+drag pan work as expected. Their calculations and keymap registration also passed automated checks.

For a repeatable background check, run Blender with --background --factory-startup --python-exit-code 1 --python test_blender.py from this folder.

## New in 0.2

The OpenXSI menu now contains File, Edit, View, Display, Window, Model, Animate, Render, ICE, Simulate, Hair, Face Robot and Help reference categories. Model is also directly accessible in viewport headers. Get, Create and Modify sidebar panels expose the Model branches. No render integration was added.

The hierarchy reuses our existing local Softimage reference catalog and the earlier Model reference labels. The entire hierarchy has not been freshly audited. In 0.3, Primitive root, Curve, Camera, Light and Model preset labels were compared directly against the installed Softimage 2015 SP2 menus. Installed Softimage plug-in entries in that reference do not imply Blender support. Missing submenu contents are explicitly marked.

Additional working Blender connections include mesh loop cut, knife, connect vertices, merge, collapse, split, dissolve, duplicate, normal extrusion, bridge, hole fill, normal reversal, curve direction/cyclic controls, text objects, shear/smooth/randomize, plus all-view grid/framing. Menu labels name substantial differences. Blender prerequisites, parameter panels and operator behavior apply. No custom XSI operator stack is emulated.

Live inspection confirmed the root menu, Get/Create/Modify hierarchy, toolbar sections and disabled polygon command states. The toolbar sections start collapsed to keep transforms accessible; click a section heading to expand it.

The automated check validates every reference operator and its supplied properties against the installed Blender 5.2 API, draws every menu through a test layout, and tests real primitive creation and subdivision. This does not establish full behavioral parity for all commands.

## 0.2.1 cursor change

O navigation now uses the same two white curved arrows with black outlines as the earlier standalone OpenXSI prototype. It is drawn in the viewport at the mouse position, using Blender GPU drawing. The ordinary pointer returns when O is released or navigation is cancelled. Z pan keeps its existing cursor. Restart with this version's launcher to load the change.

Verification: Blender 5.2 GPU rendering check passed for the white arrow fill and black outline. Full navigation/menu regression checks also passed.

## New in 0.3

Get > Primitive now has nested Polygon Mesh, Curve, Surface and Light menus, plus Null, Lattice and Camera. Standard polygon primitives include a filled disc, a base icosahedron and an empty mesh. NURBS surface grid/cylinder/sphere/torus and Bezier/NURBS curves/circles use Blender primitives. Curves and surfaces support Point selection and returning to Object selection. Other component filters are disabled for those objects. Primitive creation is restricted to Object Mode so new geometry is not accidentally added to an existing edit mesh.

Edit > Duplicate/Instantiate adds normal and linked duplication. Clone and Instantiate are explicitly labeled Blender linked duplicate: they share Blender geometry and do not emulate XSI model instances or operator stacks. Duplicate Tool invokes Blender's interactive duplicate-and-move. Display adds hide/reveal, hide unselected, and active-viewport type visibility checkboxes. Object reveal affects local object hiding in the current view layer; it does not turn excluded collections back on.

The Curve submenu preserves the native Arc/Circle/Spiral/Square labels, with additional Blender curve primitives separated below them. The polygon/surface hierarchy follows the earlier OpenXSI reference; unsupported solids and surface types remain marked unavailable. This build does not finish the entire XSI menu audit or add a renderer. O retains the curved-arrow cursor from 0.2.1.

Live UI check: nested Primitive / Polygon Mesh menus opened correctly; Disc creation and undo worked. The startup state is explicitly recorded so undo can preserve the initial camera/light visibility.

The native Camera and Model preset submenus are now represented. Unsupported camera variants, stock character meshes and rigs are marked unavailable. Softimage Redshift and Character plug-in additions observed in the native menus are not presented as Blender features.
