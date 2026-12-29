# OpenXSI 0.397 — Explorer viewport correction

Steve’s screenshot was Blender’s Outliner. The viewport **Explorer** entry and **View → General → Explorer** still opened that editor, while the separate **XSI Explorer** entry opened the custom tree/preview. That routing mistake is corrected in this release.

## Corrected behavior

Both **Explorer** and **XSI Explorer** now open the custom scene/property tree and adjacent live object viewer. **Blender Outliner** explicitly names the standard Blender editor. Choosing Explorer while an Outliner or other full-sized editor is already in that viewport replaces it **in the same viewport**, preserving the other editors. Right-side/narrow toolbar contexts still open the custom view in viewport D. Small bottom strips are not converted into the Explorer.

The custom view has Scene_Root, expandable object/property/material/shader branches, square expanders, dotted connectors, colored root/camera/light labels, a resizable divider and the object preview. Shared/italic property labels no longer disappear after font/theme repairs. The preview hides the Blender cursor and full viewport axes, adds a small orientation triad, and restores those overlay flags on leaving. Named-camera choices now exit Explorer cleanly, as do normal view choices. Modal sessions are tied to their own state so closing/reopening cannot reuse an older handler’s session.

The right-click shader Properties route and the three material folders from 0.396 remain. These operate on actual Blender material/node data.

## Use

Run the launcher directly inside **Open-XSI-Blender-0.397**. In the viewport selector choose **Explorer** or **XSI Explorer**. The right-side **Scene** button also opens the custom view. Use **Blender Outliner** only when you want Blender’s standard collection tree. Return through a normal Top/Front/Right/Camera choice or **View → Return to 3D View**.

The archive contains one current build folder. An inherited, nested extracted copy of the previous build is excluded from the new package; Steve’s original previous-build folders and archive remain untouched.

## Validation

- Actual keyboard selection of **Explorer** in the displayed editor menu opens the custom tree/preview, including from an existing Outliner. Tests verify viewport identity, other editor types, standard Outliner access, camera exit, property-font availability and preview-overlay restoration.
- 21 inherited self-closing material desktop checks pass, including actual folder clicks and editing RGB on the clicked shader while another object is active.
- Twelve inherited modeling/workflow/data suites pass. Fresh Explorer data checks and two focused editor-switch/right-panel desktop suites also pass. The editor tests cover returning from every display to a selected camera without changing its pose, and the right-panel Freeze dispatch.
- The preview capture is from this running build, not a mockup. The test Blender windows close afterward. Earlier 0.396 files were verified against their baseline hashes.
- Menu audit coverage is unchanged at 1,339 runtime routes and 755 mapped counterparts. The 22 paused operations remain paused. No new native-parity certification is claimed.

## Remaining differences

This fixes the wrong view and missing labels; the custom Explorer remains an approximation. Icons and some toolbar controls, complete native filtering/context menus, other viewer types and saved Explorer layouts still need further matching. The preview is an area-local Blender view with Blender coordinate orientation; it is not Softimage’s native viewer. World/approximation property proxies and Principled/Phong differences from earlier reviews remain. Saving closes the runtime Explorer and restores the original view. No new native UI automation or render comparison is claimed.

[Corrected Explorer viewport](validation/explorer-preview-397.png)
