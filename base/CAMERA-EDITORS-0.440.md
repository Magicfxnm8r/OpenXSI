# Open XSI 0.440 — retained camera editors

Get > Primitive > Camera now opens a retained property window for Perspective, Telephoto, Wide Angle and Orthographic. Each creates an independent Camera Root / Camera / Camera Interest rig. Explorer inspection opens the existing local camera. Repeated Get creates another rig and replaces the automatic property window.

Four pages follow installed C3DCamera layout definitions: Primitive, Projection Plane, Lens Shaders and Display. Working controls include native-derived format choices, horizontal/vertical FOV, perspective/orthographic projection, height, clipping, physical lens and film aperture, optical shifts, interest distance for unconstrained cameras, AutoKey for Open XSI camera navigation, Save/Remove Key, shutter override and view-volume display. Lens Shaders explicitly reports its unavailable state.

Typing, mouse sliders, parameter key boxes, local Undo/Redo and JSON parameter presets use the shared editor. Closed-window global Undo/Redo is tested. Format history and presets restore actual shared scene output. Existing camera adoption preserves complete perspective and orthographic view gates, including shifted orthographic cameras. Existing host optics/display animation and linked/overridden camera data are guarded. Explicit edits isolate shared Camera data and preserve independent DOF and stereo settings.

## Evidence and validation

An owned Softimage 2015 SP2 worker captured all four native camera rigs and their parameter declarations. Installed C3DCamera.spdl supplies page/group labels, enums and enable rules. Separate native fixtures record 23 formats and optical dependencies. Thirty-one supported scalar cases and fifteen cube-projection UVW cases pass comparison. Projection comparisons use captured post-projection values; native resets of requested orthographic height are explicitly excluded from requested-value parity claims. Failed COM GetFrustum research is retained and is not a passing comparison.

Fresh replacement checks cover camera defaults and real data, shared formats, optics, animation keys, preservation, AutoKey, orbit interest, save/reopen, actual desktop events, creation and closed-window Undo/Redo. Shared primitive, Null, material color/editor and camera/light regressions are included in the validation receipt. Replacement camera screenshots were inspected. A native side-by-side property-window visual comparison was not performed; no route is fully native-certified.

## Remaining differences and unfinished work

Blender output format is scene-wide; native camera formats are independent. Format selection uses observed display ratios and bounded host output settings, with current resolution retained for film standards. Pixel ratio itself, unlocked film aperture, arbitrary shutter offset and stereo-plane display remain read-only/unavailable. Film aperture remains aspect-locked. Per-camera motion blur overrides centered shutter duration only; rendering motion blur must also be enabled globally. Supported shutter duration is 0–1 frame. AutoKey applies to Open XSI camera navigation, not every host operation. Generic host lens shaders and native rotoscopy/lens graph workflows are not reproduced.

Selected/Scene clipping uses positive geometry-bound depths with a five-percent margin; reset and reconstructed frustum display are bounded counterparts, not native-certified algorithms. Perspective FOV is restricted to positive values below 179.999 degrees, dimensions to finite host ranges, and physical gate scaling accommodates the host's 1 mm minima. This preserves projection but does not establish physical DOF equivalence. Direct host optics edits outside this managed editor are not synchronized automatically. Native camera UI spacing, icons, picking and full construction history remain unverified.

The broader Get/Create/Modify conversion remains unfinished. Model/shared audit: 403 routes in 35 branches, 43 dedicated persistent parameter routes plus 3 Text routes, 75 confirmed generic command dialogs, 134 other generic-family routes and 19 unavailable routes. Other immediate/editor/file routes still need individual review. Light preset defaults were researched, but new light editors are not included. Continue with lights and remaining helpers, then Create/Modify semantic pages; earlier extrusion/revolution/loft research remains preparatory.

Earlier builds are preserved. Extract into a new folder and run Launch-OpenXSI.cmd. Blender 5.2 remains the runtime; .scn, Product Help and Blender 5.3 remain deferred.
