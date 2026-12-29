# OpenXSI 0.414 — component clusters and corrected menu routes

The reported Create Cluster dialog was an obsolete vertex-group counterpart. The 0.409 component-attribute implementation already supported named point, edge and polygon membership, but the original Edit menu still called the older operator. This release unifies those routes and expands creation across edited meshes.

## Use

Select points (T), edges (E/I) or polygons (U/Y). Choose **Edit > Create Cluster**, use **Ctrl+L**, or use the lower-right **Edit > Cluster > New Cluster** menu. Name the cluster and choose Create. The dialog identifies the current component type and no longer says edge/polygon clusters are unimplemented. New dialog defaults choose an unused Cluster/Cluster1/... name.

The cluster contains the selected, visible components of the current active selection domain. If several meshes are being edited, each mesh with selected components gets a separate cluster of the same name. Mesh datablocks shared by linked object copies are processed once. This follows the installed Softimage guide's distinction: a cluster belongs to one object; components selected across objects create separate clusters. It is not a cluster spanning several objects. A name conflict on any participating mesh rejects the batch before modifying the others. Empty selections and read-only data are rejected. Object mode does not silently include the whole mesh.

**Edit > Add to Cluster, Remove from Cluster and Remove Cluster** now open a cluster chooser targeting the active mesh. They operate on actual component membership, not the active Blender weight group. The lower-right Cluster menu exposes Select, Hide, Show, Add, Remove, Rename and Delete for each cluster. Select restores the matching component mode and membership. Hidden members remain hidden when recalled and can be revealed using Show/the existing visibility workflow. Add/Remove require matching component type.

Explorer lists the clusters under **Polygon Mesh > Clusters**. Existing Explorer selection and context-menu membership/visibility actions continue. The active cluster identity is retained through rename/save/reopen and supported same-topology generator rebuilds. Earlier topology-change rejection remains to prevent silently dropping sets. Clusters and memberships persist in `.blend` files.

Blender weight groups are separate and are labeled **Blender Weight Groups** in the right-panel menu. Existing weight groups are preserved, not automatically reinterpreted or deleted. For a point set previously created by the obsolete route, select its vertices via that weight-group entry and create a new point cluster if desired. The old compatibility operator also forwards interactive cluster requests to the new dialog/chooser, so scripted legacy entry paths do not display the old warning.

## Scope and limits

These are mesh point, edge and polygon selection/membership clusters backed by integer attributes. They support recalling components for ordinary transforms, but do not add Softimage's native cluster centers, cluster-scoped deformer history, procedural memberships, UV/sample/subsurface clusters, cluster material/weight property editors, or a complete native PPG. Mixed component domains in one invocation use the current highest-priority Blender selection domain; native simultaneous multi-type creation is not implemented. Add/Remove/Delete target a chosen cluster on the active mesh, not a cross-object batch. Ordinary topology edits propagate Blender custom attributes; that is not certified native history remapping.

## Evidence and checks

- Installed Softimage 2015 guide components_Clusters documents point/edge/polygon types, single-object membership and separate clusters per object. Source fingerprints and the user's old-dialog screenshot are retained. No new live Softimage runtime comparison was performed.
- 31 focused checks cover all three domains on two edited meshes, exact membership, separate identities, no invented weight groups, corrected routes, chooser add/remove, preflight conflict rejection, rename, active identity and save/reopen.
- Eight desktop checks exercise the original Edit Create/Add routes and confirm real polygon membership, hide/show, Explorer display and exact selection recall. The Create dialog and Explorer screenshots were inspected.
- The inherited 53-check visibility/set suite passes, as do 100 menu-equivalent recipes with 299 checks, the menu-batch check and five targeted suites (main bar, visibility sets, viewport behavior, camera/light, workflow states). Old menu-equivalent fixtures were updated to assert actual membership instead of the obsolete weight-group behavior. Menu inventories were refreshed.
- Earlier 0.413 source files were hash-verified unchanged. Previous versioned results remain historical; current logs carry the 414 prefix. Full native cluster parity is not certified.

Use the sole `Launch-OpenXSI.cmd`. Six-main-interface-only main-bar scope is retained. Native .scn support remains deferred; Blender 5.2 is the baseline, 5.3 planning retained, Product Help deferred.
