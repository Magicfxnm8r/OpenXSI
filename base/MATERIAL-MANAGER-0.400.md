# OpenXSI 0.400 — Material Manager

Render → Modify → Materials now opens a separate Material Manager window, replacing the old generic material-settings popup. Ctrl+7 also opens it. This is the first manager implementation, guided by Steve's screenshot and the installed Softimage Material Manager documentation.

## Layout and working controls

- Left Scene / Image Clips panel: selected objects and their material slots, or loaded Blender images. Clicking a listed material selects it in the shelf.
- Upper material shelf: local materials grouped as DefaultLib, linked materials grouped by their actual source library. All / Favorites tabs; name search; All, Used, Unused and Highlighted usage filters; alphabetical natural sorting, used-first, reverse and creation order. Filter and sort buttons cycle through the named choices.
- Material selection opens the exact real shader graph in the lower Render Tree. It preserves the active scene object. Ctrl-click toggles shelf highlighting; the current material is used for assignment and editing.
- Real Blender material previews are generated when a local material is first selected. Until available, a shaded viewport-color ball is shown. Materials → Update Shaderball refreshes the rendered preview. Generation can take several seconds. The texture cache is bounded and shaderball generation does not mark the material as an asset.
- New, Duplicate, Rename, Assign, Get Selected Materials, Favorite and Properties work on real materials. Assign changes selected editable geometry, making shared mesh data independent so unselected objects remain unchanged. It replaces the active material slot, rather than implementing native polygon-cluster assignment.
- Right-click a material for the material context menu. Delete Unused Material rejects materials that still have data users; it does not silently break assignments. Linked data cannot be renamed or deleted through these controls.
- Who Uses? lists actual scene objects with the material in a slot; clicking a visible object selects it. Image Clips lists Image Texture nodes in the current material. Render Tree remains the actual editable Blender Shader Editor, with its working node controls.
- Libraries offers Blender Append and Link. These do not implement native Softimage material-library files.
- Closing the manager leaves the scene window open. A load handler rebuilds marked manager layouts with fresh modal-session identity; its reset/reattachment and subsequent real mouse selection are tested. Complete multi-window save/reopen parity remains unverified. Search and shelf selection reset on reload; favorite flags and material assignments are saved with the file.

## Reference and validation

Native Softimage2015SP2 version13.2.163.0: fresh scene, new Phong in DefaultLib, assigned to sphere and cube. Native SelectObjectsUsingMaterial returned both. The same two-object assignment/usage case passes in Blender. Installed documentation confirms the Ctrl+7 route, manager panels, shelf selection, checkmarks, filters and lower tabs. Source hashes and the native fixture are included. This is bounded evidence, not a live interactive comparison of every native command.

15 manager data checks and 14 self-closing desktop checks pass. Desktop checks include actual Ctrl+7 and material/Assign mouse clicks, real pinned node tree, duplicate/favorite actions, rendered preview, runtime reload, and closing only the manager window. Data checks cover search, natural sorting, usage/favorite filters, shared-mesh protection, rejected assignment, renames and saved favorites/assignments. All12 inherited modeling/workflow suites and final menu, manager, material-property, camera-rig and visibility/color data suites pass. Earlier0.399 files verified unchanged against 640 baseline hashes.

## Remaining differences

Texture Layers is visibly unavailable. Native shader types, library formats, shaderball geometry/rendering, drag-and-drop onto scene objects, cluster assignments/inheritance, Shift-range selection, custom favorites tabs, keywords/layer filters, search history and the complete native menus/icons are not finished. Current image listing covers direct Image Texture nodes, not nested node groups or native image-clip operations. Shader nodes retain real Blender names and semantics; Principled is not native Phong. The floating window uses Blender window chrome and its editable Shader Editor, not a native Softimage render-tree clone. Exact visual/behavior parity and Undo/Redo parity are not certified.

Blender5.2 remains the baseline, with5.3 deferred planning retained. The22 paused modeling entries remain paused. Earlier builds are preserved. No new fully native-certified menu routes are claimed.
