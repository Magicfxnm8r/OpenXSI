# OpenXSI Blender 0.459

Run **Launch-OpenXSI.cmd** with Blender 5.3.0.

**File → Open…**, the OpenXSI **Ctrl+O** binding, and Project Manager's **Open Scene…** now use a shared picker for **.blend** and **.scn** scenes. Selecting .scn routes to the installed Softimage conversion worker. Selecting .blend routes to Blender's normal scene opener. The OpenXSI interface is retained.

This fixes the previous Project Manager/Open Scene path, which still sent selected files straight to Blender's .blend opener and produced “File format is not supported” for native .scn files.

The desktop test selected **AI_110/Scenes/animate_d.scn** through Project Manager/Open Scene and opened the converted scene. It contained 13 meshes, one camera, two lights, 13 empties and one action. Original .scn and .scntoc hashes matched before and after. All 1,139 menu assertions and the registration/keymap/modeling entrypoint regression passed.

The conversion still requires the local Softimage installation and uses FBX. Native history, ICE, shaders and complete animation fidelity remain unverified. Converted scenes and logs stay in unique folders under the release profile's config/converted-scenes directory.
