# OpenXSI 0.415 — contextual Group/Cluster Edit menu

The **lower-right Edit panel** now has one shared menu behind both its Edit heading and Group/Cluster button. Object mode labels the button **Group**. Point, edge and polygon component modes label it **Cluster**. Both states show the same command sections; Group rows are disabled in component mode and Cluster rows are disabled in Object mode. The ordinary main-bar Edit menu remains the broader menu with Undo/Redo and other entries.

## Screenshot-derived contents

The MCP menu begins with Duplicate/Instantiate and its options, then Transform Group commands, four Group commands, six Cluster commands, Model and Operator submenus, deletion commands, information commands and Properties. Separators follow the supplied captures. In particular, **Remove from Group precedes Remove Group**, matching this MCP screenshot rather than changing the broader main Edit catalog. Native shortcut hints are shown; custom-map hints use the active map where the matching native command is known. The common pop-up uses Blender's menu host, so title, spacing, font and hint alignment are not exact native pixels.

The new button no longer substitutes a list of all membership actions for Softimage's shared Edit menu. Existing named membership selection/hide/show/rename tools remain accessible from the upper Clusters/Group selectors and Explorer context menus.

## Working commands and guards

- Create Cluster uses the actual 0.414 component-cluster dialog and membership storage. Add/Remove/Remove Cluster use its cluster chooser. The mode restrictions are checked again at dispatch, so disabled commands cannot execute merely by calling the UI wrapper.
- Create/Add/Remove/Delete Group use nonexclusive object-selection groups and an explicit group chooser. Group deletion preserves the scene objects. These group routes are shared with the main Edit menu, rather than falling back to the obsolete scene-collection counterpart. Automatically created hidden-component groups are excluded from the object-group chooser.
- Source-backed shortcut counterparts include the implemented removal/info/transform-group routes. The factory inventory now reports 67 explicit command counterparts and 64 unique active bindings. Ctrl+Shift+G is desktop-tested against the chosen object group. Group create/remove shortcuts cannot switch out of component mode to perform a disabled Group operation; Cluster create/remove shortcuts likewise require mesh component mode.
- Commands requiring an existing group, cluster or selected components remain disabled until those prerequisites exist. Unsupported entries remain visible and disabled.

## Remaining differences

**Create Cluster with Center** and **Create Non-Overlapping Cluster** are present but remain unimplemented/disabled. The **Properties** submenu label/arrow is retained, but its contents were not supplied or recovered, so it is disabled instead of inventing a native submenu. The dotted tear-off line is a visual marker for this new MCP menu; it does not add native tear-off interaction. Existing general catalog tear-off menus are unchanged.

Other inherited unsupported menu operations remain unavailable. For example, Transform Group commands still use the existing bounded Object-mode implementation, not native component transform-group semantics. This release does not claim every enabled state or operation in Softimage is fully reproduced. Native cluster centers, operator history, non-overlap enforcement and complete native property menus remain separate work.

## Verification

Focused data checks cover Group/Cluster labels, opposite-section disabling, selection prerequisites, chooser membership/deletion preservation, screenshot ordering, point-mode labeling and common main Edit routes. Desktop checks open both menu states from the right panel, capture them, create a real polygon cluster, preserve component mode, reject disabled Group execution, return to Group with Space, and remove an object group with Ctrl+Shift+G without deleting the mesh. Both menu captures were visually inspected.

Five targeted suites pass: main-menu controls (updated to expect the shared menu in both modes), visibility sets, viewport behavior, camera/light and workflow states. Keyboard mapping checks pass, and menu inventories were refreshed. Three user screenshots and their hashes plus a menu transcription are retained in reference/edit-context-spec-415.json. Evidence is user screenshots and Blender tests; no new live Softimage runtime comparison was performed. Previous 0.414 source hashes were verified unchanged.

Use the sole Launch-OpenXSI.cmd. The six-main-interface-only main-bar scope remains in effect; no main bar was added to floating inspectors. Native .scn support remains deferred; Blender 5.2 baseline and 5.3 planning retained; Product Help deferred.
