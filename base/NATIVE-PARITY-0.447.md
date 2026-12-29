# Open XSI 0.447 — file exchange and generator inputs

Full native parity is unfinished. Of the original 559 unmapped inventory entries, 12 now have tested, bounded counterparts and 547 remain unmapped. No route is fully native-certified. The full inventory contains 1,284 routes, 737 mapped counterparts, 139 branch checks and four supplemental sequence differences. Mapping does not establish parity. The accompanying 559-row work queue preserves every original entry, including supplemental unavailable placeholders.

## Working changes

Nine File routes now open actual OBJ, FBX, Alembic or BVH backends: OBJ import/export, FBX import/export in both File and Crosswalk, Alembic import/export, and Biovision import. Static geometry was exchanged in both directions with Softimage 2015 SP2 for OBJ, FBX and Alembic. Fresh native settings showed centimeters; the tests exposed and corrected a 100-fold FBX scale error using import scale 100 and export scale 0.01. BVH tests cover a two-joint, two-frame fixture, offsets, parenting, root translation and timing while preserving scene FPS/range; native BVH equivalence is unverified.

Three Edit/Operator commands now work for retained extrusion/revolution and subdivision outputs: Select Generator Inputs, Hide/Unhide Generator Inputs, and Freeze Generator & Delete Inputs. Fresh native fixtures establish source-only selection, toggling both viewport and rendering visibility, and retaining output geometry after input deletion. Freeze retains authored output and refuses shared references, linked/overridden data, hierarchy and multi-scene input use. Shared mesh data is preserved. This is a limited single-input implementation, not complete native operator-stack behavior.

Owned parameter inspectors retire safely before deleting an input and close after the operation returns. Interactive testing found a GPU-context crash when closing a window synchronously during confirmation; deferred cleanup fixes it. The main window and unrelated graph editor remain open. Existing axis-inspector Hide and local Undo now update both visibility channels.

## Explicit limits

The file chooser uses Blender controls. Native dialogs, full options, materials/shaders, rigs, animation interchange, animated Alembic/cache, hair and ICE are unverified. FBX normalization was checked with default Blender scene scale_length=1; arbitrary scene units are untested. Host OBJ export bakes world transforms, whereas the observed native default ObjExport produced local coordinates. Native local/global/default option parity remains open. Static geometry comparisons do not certify complete file-format support.

Select Input currently requires a visible, unlocked input. Shared-input deletion is conservatively refused; complete native reference/history policies are unverified. Exact native UI and broader .scn, animation, render, modeling, simulation and history behavior remain unfinished. Earlier subdivision and primitive limitations remain in their retained release notes.

## Validation and preservation

1,163 fresh checks pass: file exchange 49, generator inputs 25, real file choosers and inspector cleanup 34, shared primitive desktop 529, axis desktop 21, construction guards 44, subdivision replay/persistence 461. The subdivision suite replays previously captured native evidence; this release does not recollect its native subdivision corpus. Native interchange and generator fixtures, scripts and logs are retained under reference/file-exchange-447 and reference/generator-inputs-447. Raw research scripts contain original collection paths and must be adapted before rerunning. The FBX screenshot was visually inspected; it documents the host chooser, not native visual parity.

The prior 0.446 source is hash-unchanged. The archive excludes profiles, temporary files and Python caches. All reference/test workers were owned, bounded and closed; cleanup of a failed desktop worker checked its exact task command line. The original user Softimage session was not controlled or closed.

All Softimage launches used explicit -standalone and child-only Standalone settings, with ADSKFLEX_LICENSE_FILE cleared. XSIBatch reports -standalone ignored, so workers additionally used documented -processing no-license/no-render mode and -nofallback. No installed files or global license settings were changed. Continue from this build, preserving earlier releases and the full unfinished ledger.
