# OpenXSI Blender 0.458

Run **Launch-OpenXSI.cmd** with Blender 5.3.0. Opening a native scene requires the locally installed Softimage 2015 SP2 batch tools and its FBX exporter.

1. Open **File → Project Manager…** and use **Add Existing…** to select the project root, for example `I:\XSI_DATABASES\AI_110`.
2. Reopen Project Manager, select the project, and click **Open Softimage Scene…**. The browser opens in **Scenes** and filters for **.scn** files.
3. Select a scene and wait for conversion. Esc cancels the worker. The converted **.blend** opens in the current OpenXSI layout and Blender handles any unsaved-scene prompt.
4. Use **Save Scene As…** to save the converted scene where you want it. The initial conversion and logs are under `profile\config\converted-scenes` in a unique folder.

OpenXSI asks the installed Softimage batch exporter to read the original project scene and exports a separate FBX for Blender to import. It does not write a Blender file into the Softimage project. The .scntoc file is a sidecar, so choose the .scn. This is an FBX conversion path. Softimage construction history, ICE, renderer-specific shaders, animation fidelity, external assets and other native features require case-by-case checks.

## Verified sample

On Softimage 2015 SP2 and Blender 5.3.0, the Project Manager picker opened **AI_110/Scenes/animate_h.scn** as a converted .blend containing 14 meshes, one camera, two lights, 13 empties and one animation action. SHA-256 of the original .scn and .scntoc matched before and after, and the existing four-view layout was preserved. All 1,139 menu regression assertions passed. The sample scene and converted assets are not bundled.
