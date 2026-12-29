# OpenXSI 0.435 — single sphere property editor

Get > Primitive > Polygon Mesh > Sphere now opens the compact OpenXSI sphere editor without Blender's overlapping Adjust Last Operation panel. The extra native panel was the redo HUD, using the sphere operator's older generic draw controls, rather than a second OpenXSI property window. The duplicated viewport used for the sphere editor inherited its enabled HUD setting.

The sphere editor now disables show_region_hud when its viewport is created, alongside its existing hidden standard header, toolbar and sidebar. The main viewports keep their previous HUD settings. Sphere creation, geometry parameters, operator registration and Undo behavior are unchanged; the custom editor's local Undo and parameter keys remain available. The existing single-automatic-inspector policy remains in effect.

## Validation

Seventeen actual desktop control checks pass: compact dimensions, no global retheming, seven single-value sliders, prevention of hidden viewport transforms, live radius edit, local Undo, invalid-value protection, text/slider Escape cancellation, animation keys, rename, keyboard navigation, section toggles, tab focus and geometry retention after closing. Seven additional checks create two spheres through the actual catalog binding, verify one automatic sphere editor after each creation, one new sphere per invocation, disabled native redo HUD in each sphere editor and unchanged main-viewport HUD settings. Both final sphere-editor captures were inspected; the second reproduces the sphere.001 scenario without the overlaid panel.

Evidence is Steve's OpenXSI screenshot plus replacement-side code and desktop captures. No fresh live Softimage comparison or full native parity certification is claimed. Previous 0.434 files are hash-preserved. Earlier menu, Text, font, quit and slider fixes remain unchanged. No new native file-format support is added.

Extract and run Launch-OpenXSI.cmd. Blender 5.2 remains the baseline.
