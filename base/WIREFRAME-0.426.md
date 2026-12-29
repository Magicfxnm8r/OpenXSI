# OpenXSI 0.426 — restore pure wire display

Wireframe was correctly labeled but inherited Blender's occluded-wire and edit-face overlays, producing the filled appearance Steve reported. Startup now explicitly enables through-object wires at full opacity and disables filled edit-face overlays for Wireframe. Selecting Wireframe from the viewport menu or object-display controls reapplies these settings. Switching to Shaded restores face overlays and retains the existing material-color behavior.

A deferred load handler repairs existing Wireframe areas on saved OpenXSI main screens. It leaves areas intentionally set to Shaded/Material/Rendered alone and does not alter unrelated Blender workspaces. This is a startup/load/menu correction, not a timer that continually overrides manual viewport choices.

Six focused checks and five actual desktop checks pass. All four startup viewports, repair of existing wire settings, Shaded/Wireframe switching and preserved selection were verified. Before/after sphere screenshots were inspected: filled faces disappear and the rear wires are visible. Front-facing polygon selection and proportional curve/deformation/color regressions pass. Display-through wires and front-facing polygon picking remain separate. No mesh data, animation keys, or proportional settings are changed by this fix.

Native evidence is Steve's screenshot and established Softimage wireframe preference; no fresh native runtime comparison or full parity claim. Falloff tools and all prior scoped limitations remain as documented in FALLOFF-EDITOR-0.425.md. Existing scenes are not rewritten; the loaded viewport display is repaired in memory. Earlier releases remain unchanged. Launch with Launch-OpenXSI.cmd.
