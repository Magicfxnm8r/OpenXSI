# OpenXSI 0.396 — three material folders

The Material/Shader Properties popup now uses **Illumination**, **Transparency / Reflection**, and **Indirect Illumination** in the two-row arrangement shown in Steve’s reference. This continues the Explorer work; the 22 disabled operations remain set aside.

## Use

Run **Launch-Open-XSI-Blender.cmd**. Open XSI Explorer, expand an object’s material, right-click the shader icon and choose **Properties**. Select a folder at the top of the popup. The material row’s Properties also finds that material’s connected surface shader. It never substitutes the active object’s material.

- **Illumination:** Diffuse and Specular groups, with extra Sheen, Geometry and Additional controls initially collapsed. Colors have a swatch and separate R/G/B slider/value rows.
- **Transparency / Reflection:** real Alpha, IOR, transmission and thin-wall inputs; reflection-related coat inputs.
- **Indirect Illumination:** Translucency groups the actual subsurface inputs; Incandescence groups actual emission inputs.

Every previously supported input remains accessible in one folder. A linked socket displays its connection instead of offering an ineffective local value. Browsing folders preserves values and node connections. Material and shader renames keep their clicked identity for the lifetime of the popup. Missing or unassigned targets are guarded. The popup opening is deferred until the Explorer mouse event returns, avoiding input-handler ordering conflicts. Mouse tests allow a redraw between pointer movement and clicking.

## Native evidence and validation

Softimage 2015 SP2’s installed **material-phong.spdl**, Default layout, directly confirms the folder labels, order and native group structure. A fresh Softimage **13.2.163.0** batch fixture records default Phong parameter names and scalar/flag values, including Specular Decay 50. Its COM color values are not numeric RGB fixtures. The reference screenshot, probe result and source fingerprint are retained. The dedicated worker was closed after its atomic result.

**18 material data checks**, **11 inherited Explorer data checks**, **21 self-closing desktop checks**, and **12 inherited regression suites** pass. Desktop checks use actual right-click Properties, mouse folder switching in both directions, an actual RGB numeric edit on the clicked shader, unrelated active-object preservation, original view/selection/visibility restoration and safe file-save cleanup. All supported sockets are checked for complete, nonduplicated page assignment; rename, disconnected targets and linked inputs are covered. Native render and Undo/Redo parity are not established by these checks.

The fresh menu audit retains 1,339 runtime routes and 755 mapped counterparts; none are newly certified as fully native-matched. The paused modeling ledger is unchanged. Earlier 0.395 release files were verified against their baseline hashes before packaging. Earlier releases are preserved.

## Remaining differences

This change matches the requested folder organization, not the full native shader. Blender Principled inputs remain labeled with their actual names and retain their actual semantics. Base Color is not a separate native diffuse/ambient pair; Specular IOR Level is not native Specular Decay; coat is not native Phong reflection; subsurface is not native Phong translucency. Native Ambient, the GI/Caustics/Final Gathering radiance group, native Enable switches, Phong decay and native reflection/transparency sampling require additional implementations. They have not been replaced with inert controls.

The popup still uses Blender chrome and widgets. Native toolbar icons, RGB hue ramps, animation marks, complete layout dimensions and floating PPG behavior are not fully matched. Group heights vary by shader and extra controls can expand. The popup’s values are live Blender RNA; no native shading conversion or color-space equivalence is claimed. Blender 5.2 remains the tested baseline; earlier Explorer runtime/save limits continue to apply.

## Captures

[Illumination](validation/explorer-properties-396.png) · [Transparency / Reflection](validation/material-transparency-396.png) · [Indirect Illumination](validation/material-indirect-396.png)
