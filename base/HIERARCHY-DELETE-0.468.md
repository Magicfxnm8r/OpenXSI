# OpenXSI Blender 0.468

Launch with Launch-OpenXSI.cmd using Blender 5.3.0 (02f0899d78e3).

## Hierarchy deletion and Undo

For supported local static objects, deleting a node-selected parent replaces its
geometry with a same-name null and retains its children, transforms and object
references. Branch-select a root with middle-click in XSI Explorer to delete the
whole subtree, including hidden children. A changed selection invalidates the
stored branch intent. Branch intent is transient and is not persisted across
file reopening. Ordinary leaf deletion removes the object. Delete-key dispatch
now requests its own Undo step; real desktop Delete/Undo/Redo checks pass.

Unsupported parent animation, constraints, generated-history tags, bone parenting,
parent types, linked/overridden targets or objects used by multiple scenes are
rejected before mutation. This is bounded support, not full native deletion
parity. Child shapes, weights, geometry, references and world transforms are
preserved in the tested cases. Empty parents with children are retained. All
placeholder allocations are prepared before commit and failed preparation is
cleaned up. This does not claim complete rollback of an unforeseen commit error.
Data-level mesh removal retains orphan geometry for Blender Undo; no purge runs.
Blender modifier/animation/history propagation, arbitrary native selection and
component deletion semantics remain unfinished.

Edit/Delete All now uses the same New Scene route and Blender save confirmation
as File/New Scene, matching the installed SDK's documented command relationship.
Native default scene contents and dialog visuals remain different or unverified.
Delete Selected Permanent remains disabled: silently keeping Undo would not match
its documented behavior of clearing the entire prior undo stack.

## Current full parity status

The refreshed inventory contains 1,284 routes and 139 retained-catalog sequence
checks. All 139 sequences match the retained catalog. This is not a fresh live
native menu capture. There are 242 unavailable routes and zero fully certified
native-equivalent routes. Mapped routes also retain substantial visual, editor,
animation, history, renderer, ICE, simulation, hair and interchange gaps. This
release does not finish Softimage parity. See PARITY-WORK-QUEUE-0.468.csv,
MENU-PARITY-AUDIT.json and FULL-NATIVE-PARITY-STATUS-0.468.json for current details;
historical completion notes do not supersede these limits.

The installed Softimage 2015 guide/SDK documents the new deletion contracts.
Fresh native runs were attempted using the required child-only standalone,
processing and no-fallback policy. Neither produced a receipt. The environment
retry reported an execution failure and worker exit code 1; the cause is not
established. No fresh native numeric fixture, side-by-side screenshot or exact
behavior claim is made. Failed probes and document hashes are retained under
reference/hierarchy-delete-468. Original installations and earlier releases were
not modified.

## Validation

40 focused hierarchy/preservation/rejection/preparation-failure/save-reopen
assertions, seven real desktop Delete/Undo/Redo checks, 1,140 menu assertions,
42 inherited texture-safety assertions and the registration/keymap/modeling
entrypoint suite pass on Blender 5.3. Desktop screenshot inspected; manual native
interactive parity review was not performed. The disposable Blender window
closed. Older evidence folders are inherited; the new texture regression writes
to its own versioned output directory.

Run test_hierarchy_delete.py, test_menu_batch.py, test_blender.py and
test_texture_safety.py with Blender --background --factory-startup
--python-exit-code 1 --python SCRIPT. Run test_hierarchy_delete_desktop.py with
--factory-startup --enable-event-simulate --python SCRIPT; it closes itself.
