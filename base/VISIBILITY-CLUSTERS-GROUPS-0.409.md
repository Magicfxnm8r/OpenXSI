# OpenXSI 0.409 — visibility recall, clusters and groups

## Restore hidden objects and polygons

Explorer selection of a hidden Camera, Camera Interest or Light now takes priority over stale viewport selection. **H** shows that logically selected object; pressing H again hides it. Shift/Ctrl logical multiselection can include hidden objects. The existing **Alt+H** object reveal-all fallback remains. Object hiding leaves render-hide flags unchanged. This does not override excluded collections or globally disabled objects.

In mesh Point, Edge or Polygon mode, **H** hides selected components. With no visible selected components in that mode, H restores the last remembered hidden batch and selects it. **Alt+H** reveals all hidden mesh components, including after a selection-mode change. If another visible selection is active, H hides that selection; use the Group entry to recall an earlier hidden set, or Alt+H to reveal everything.

## Automatic Group entry

Hiding components creates a persistent **Group** entry at Scene Root, with the affected object beneath it, following Steve's supplied example. There is one automatic set per object/component type; later hides update that set to include currently hidden members of that type. The same set also appears as Hidden Points, Hidden Edges or Hidden Polygons under Polygon Mesh > Clusters. Display hide-menu operations also record their hidden members.

Click the Group's object entry to recall its component membership without revealing hidden members. Press H to restore those polygons, or right-click the Group/member and choose **Unhide Members**. The Group context menu also offers Select Members, Hide Members, Rename Group and Delete Group. Groups remain available after their members are shown again. Partly hidden meshes now receive the yellow H indicator in Explorer.

## Named clusters and object groups

The right-side **Clusters** menu adds New Cluster for the active mesh selection, with point/edge/polygon membership, Select, Hide, Show, Add, Remove, Rename and Delete. Membership uses real integer mesh attributes. Existing vertex groups remain separately available as point clusters. New component clusters are visible in Explorer's Clusters folder; their context menu exposes recall and visibility actions. Selecting a cluster keeps hidden members hidden and makes H able to restore them.

**Selection > Groups** offers New Group and corresponding object membership/visibility actions. The Edit section's Group button also creates a named object group. Group selection is nonexclusive: adding an object retains its original collection links. New selection-group collections are saved outside the scene's layer hierarchy, with scene ownership and retained membership, so creating a group does not add a new render/exclusion path. Deleting or removing a group's final collection link preserves its scene objects. The top Group/Cluster selection filter uses managed groups and the matching component-domain clusters rather than treating every default Blender collection as a group.

## Preservation and limits

Sets, membership and scene ownership survive save/reopen. Matching-topology Sphere/primitive rebuilds transfer cluster membership and component visibility; edge membership maps by endpoint identity. Rebuilds that would discard topology membership are rejected. The compact sphere editor rejects subdivision edits when clusters exist. This is preservation of static membership, not native procedural cluster-history propagation. Shared mesh data shares its component attributes. General topology-changing modeling tools use Blender's attribute behavior; full native remapping and overlapping point/edge/polygon hide semantics remain unverified. Native group layouts, cluster materials/weights/history, complete group nesting/branches and exhaustive menu parity remain incomplete.

## Evidence and validation

The native requirement is based on Steve's reported workflow and the two supplied screenshots retained in reference/. No fresh Softimage SDK/runtime comparison was performed. This is a bounded workflow implementation, not full native certification.

53 functional checks pass: hidden Camera/Light logical selection, object toggling/multiselection, point/edge/polygon hide/restore, clusters and membership editing, automatic Group recall, menu-hide recall, save/reopen, render-path preservation, last-link deletion safety and generator membership preservation/rejection. 14 actual desktop checks pass in a self-closing Blender session: Explorer selection of the startup-hidden Light and Camera Interest followed by H twice, polygon H twice, automatic Group creation and recall, yellow H state, Alt+H, opening Clusters/Groups menus, and the actual Group > Unhide Members context action. The running capture was inspected against the supplied Group example. These are replacement interaction tests, not an independent live native comparison.

Nine targeted validation scripts also pass, covering the new sets, prior viewport visibility, Explorer, right-panel registration/layout, camera/light fixtures, sphere fixtures, primitive behavior, modeling behavior and material editor data. Historical native fixture evidence remains separate; none was newly generated for this change. All test Blender processes close themselves.

927 earlier 0.408 files were hash-verified unchanged. Launch using **Launch-OpenXSI.cmd**, the sole launcher. Blender 5.2 remains the baseline. Prior property-inspector replacement and material editor improvements remain.
