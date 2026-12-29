# OpenXSI 0.420 — immediate Cluster and Group creation

Create Cluster now immediately creates membership from the selected points, edges or polygons. Create Group immediately creates an object selection group. The extra name/confirmation dialog is removed from both commands. Menu routes and Ctrl+L/Ctrl+G share these operators. Existing Rename actions still open their name editor.

Default names are Cluster, Cluster1, Cluster2 and Group, Group1, Group2 as names become occupied. Existing memberships are preserved. Cluster name discovery reads live Edit-mode attribute layers, so repeated creations in one component-edit session remain visible and distinct. Explicit named scripting calls remain supported. Empty selections reject without creating a set.

12 focused checks cover immediate completion, selected membership, point/edge/polygon domains, repeated names, empty selection and source-object preservation. Desktop checks cover real invocation with no modal dialog, Undo/Redo for both types and actual Ctrl+L/Ctrl+G events. Eight targeted suites pass, including group/cluster persistence, contextual menu availability, visibility, construction modes and keyboard mappings.

Native evidence for removal of the Cluster dialog is Steve's report and attached screenshot of the unwanted OpenXSI dialog. Group behavior follows the requested analogous change. No new live Softimage replay or exact native default-name comparison was performed; this is not full parity certification. Other existing cluster/group limitations remain, including disabled Create Cluster with Center and Non-Overlapping Cluster.

Launch with **Launch-OpenXSI.cmd**. Earlier releases are preserved. See CONSTRUCTION-MODES-0.419.md for the retained construction-mode scope and limitations.
