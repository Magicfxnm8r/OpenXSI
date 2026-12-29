# OpenXSI for Blender 0.41

Transform-axis controls replace the mistaken channel-lock buttons beneath S/R/T. The stacked icon is All Axes. S, R or T activates its tool and shows enabled X/Y/Z in red/green/blue. Disabled axes and inactive tools are gray. Each tool remembers its own mask. Click an individual axis for exclusive selection, Shift-click to add it, Ctrl-click to toggle it, click All Axes to enable all, or Ctrl-click All Axes to invert all. Axis choices never alter object lock flags. Select or primary selection modes clear the active transform indication.

For Object and Edit Mesh modes, dedicated OpenXSI tools bind native Blender transform drag operators to the remembered masks. Orientation changes update those tool keymaps. Other object edit types fall back to Blender's native tools. Numeric fields remain directly editable independent of the interactive mask, as in Softimage. The native tool does not reproduce the full XSI manipulator or Shift-right-click multi-parameter editing. The existing Global/Local/View and other lower transform controls retain their previous Blender mappings; Uni/Vol/Add mode parity is not implemented by this release.

Validation: 264 axis-mask/modifier combinations; SRT activation; Select reset; unchanged object locks; component-coordinate regression; previous selection-state matrix. Live S click showed RGB and active highlight. Automated viewport drags completed without a measurable displacement, so actual interactive displacement is not claimed as verified. Numeric editing is tested.

Reference: https://download.autodesk.com/global/docs/softimage2014/en_us/userguide/files/transforms_TransformationBasics.htm

Earlier releases preserved.

