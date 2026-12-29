# OpenXSI Blender 0.456

Run **Launch-OpenXSI.cmd** with Blender 5.3.0.

Open **Render → Preview** in the Render module and choose **Cycles** or **EEVEE**. The active or last-used 3D viewport shows a live rendered preview. Choosing an engine updates the scene renderer, including the renderer used for final output. **Stop Preview** restores the viewport shading mode through Blender's shading toggle. The selected scene renderer stays active.

**View → Rendering/Texturing → Render Preview** toggles the viewport preview with the current scene renderer. Both routes use the same viewport logic and skip Explorer panes. Existing Cycles pause and render-region settings still apply.

This release previews the live scene in a viewport. A separate Softimage-style shaderball preview window and native visual matching were outside this batch.

## Validation

Blender 5.3.0 desktop testing opened the Render Preview popup, rendered an emissive plane with EEVEE and with Cycles CPU, sampled the viewport screenshot pixels, and verified engine selection, peer viewport shading, View-menu toggle behavior, and return to Wireframe on stop. All 1,137 menu regression assertions passed. Logs are in **validation/preview-456**. Blender reported a shutdown recovery-file error after the desktop assertions passed.
