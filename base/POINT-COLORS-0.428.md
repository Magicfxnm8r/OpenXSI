# OpenXSI 0.428 — red selected points, yellow connecting edges

Selected points no longer color connecting edges red in Point mode. The theme's point-mode selected-edge color now matches the yellow edit wire (#ffd400). Selected points retain their red color. The separate edge-mode selected-edge color remains red, so deliberate edge selection still works as before. This is a theme correction; no selection, geometry, animation, proportional weight, or grid settings are changed.

A self-closing desktop fixture selected both endpoints of a connected edge. Actual screenshot pixels verify red points and a yellow edge with Prop off, and red points with the same yellow edge with Prop on. In Edge mode the selected edge remains red. Sample rendered colors include point RGB(255,38,0) with Prop off, (255,12,12) with Prop on, and antialiased edge RGB(239,199,38). The point-mode edge sample contains no red pixels. Proportional displacement/gradient and wire-display regressions pass.

The native/workflow evidence is Steve's requested distinction and screenshot. No new live Softimage comparison or claim of full native parity. Grid transparency and falloff tools from 0.427/0.425 are retained, along with their documented limits. Earlier releases remain unchanged. Extract this build and run Launch-OpenXSI.cmd so its corrected theme is loaded.
