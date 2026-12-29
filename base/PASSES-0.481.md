# OpenXSI 0.481 - active render passes

Double-click Review-Render6x-Passes.cmd to open the prepared AI-300 review in
OpenXSI, initially color_full, with Top/Camera/Front and a Passes Explorer.
The same launcher is at G:/Open_XSI_Project/Review-Render6x-Passes.cmd and can
be downloaded on its own: it falls back to the complete installed release.
Launch-OpenXSI.cmd opens the normal empty OpenXSI workspace.

Choose color_full or color_half in the top pass selector or Passes Explorer.
Use Edit Current Pass... in the selector (also Render > Pass > Edit) for:
- Output: camera, host renderer/options, scene inheritance, resolution/scale,
  pixel aspect, render frame start/end/step, output prefix and image format.
- Visibility: independent viewport eye and render-camera flags per object.
- Pass Shaders: independent World environment, load image, edit shader nodes.
- Scene Render Options: inherited defaults shared by passes.
Preview uses the active pass camera, dimensions, visibility and environment.
Render Pass Frames uses its output range/step, then restores playback bounds
and current frame. Editing/switching passes does not overwrite the timeline.
Duplicate, rename and delete are supported; duplication preserves geometry and
copies the overridden World graph for independent editing. Use PNG/OpenEXR
host output as appropriate. Review outputs go under this release's renders/.

The native capture from Softimage 2015 SP2 13.2.163.0, on a temporary copy of
render_6x_fixed.scn, supplies two passes, actual partition membership/overrides,
resolved visibility, Camera, inherited 1920x1080 square pixels, render frame 1,
framebuffers, renderer properties and environment graph/clip parameters.
All imported mesh visibility compares against native records, including parent
hierarchy; texture supports follow owner visibility and remain nonrendering.
Pass metadata is from render_6x_fixed; geometry, UVs and materials are retained
from the earlier validated render_6x conversion via 0.480's support review.
This is not a fresh geometry conversion/comparison of render_6x_fixed.

Each pass gets an independent spherical World using the original packed
bwrefblur_c.jpg. Camera background intensity is 0, reflection/lighting intensity
is 1. A Light Path camera-ray branch keeps the background black while other
rays use the image. The captured Linear clip uses a separate Non-Color image
datablock so material image settings are preserved. Geometry/materials are not
rebuilt or duplicated for passes. Render settings persist through save/reopen.

Evidence and limits:
The native stack-array enumeration failed with NoneType/Count for all four
stack names. GetAllShaders exposed one environment root per pass and its image
connection. Its environment assignment is supported by that unique root and
Steve's supplied screenshot/description; generic stack connection recovery is
not claimed. Raw errors, renderer properties and framebuffer records remain in
reference/native-passes-481.json. The bounded native_pass_import module requires
explicit confirmation of this binding and rejects unsupported environment modes,
processing controls and unequal reflection/lighting strengths. It is the replay
bridge for the captured case, not automatic arbitrary-SCN pass restoration.
Existing converted scenes do not automatically acquire this capture's passes.

Native mental ray/Redshift renderer options are retained as metadata rather
than translated into equivalent Cycles/EEVEE controls. PIC framebuffer output
uses an explicitly labeled host PNG counterpart; native PIC writing, all
framebuffer/AOV token semantics, partition group editing, pass material
overrides, arbitrary output/volume/lens shaders, gamma/orientation/filtering and
native pixel-render parity remain open. Blender World graphs provide the
environment counterpart, not a general native shader implementation. Linked
objects and objects shared across scenes reject render-visibility changes that
could affect another scene. One managed pass is active per scene across windows.
Managed rendering enables only the active ViewLayer outside render callbacks.
Other host windows or independent external rendering tools are not certified.

35 replacement data checks, 19 automated desktop checks, 26 native-record replay
and preservation checks, 11 actual-scene desktop checks, two controlled
environment-only reflection/diffuse renders, three regression suites and the
self-closing review launcher pass. Actual small AI-300 renders use 96x54 (5%)
and review defaults are restored to 1920x1080 (100%). Synthetic Passes-Review.blend
is a separate two-cube fixture; Render6x-Passes-Review.blend is the AI-300 review.
Desktop events/screenshots are automated checks, not manual native interaction.
The property popup uses host widgets; exact native tabs/chrome/spacing and
complete native pass semantics are not certified. No route is declared exact.

Reproduce replacement tests with Blender 5.3 --background --factory-startup
--python-exit-code 1 --python test_render_passes.py; likewise
test_pass_environment.py (requires the original environment-image path).
Desktop scripts test_render_passes_desktop.py and test_actual_pass_desktop.py
need --factory-startup --enable-event-simulate, and close their own process.
Review-Render6x-Passes.cmd --self-check is the launcher smoke check.
rebuild_render6x_pass_review.py recreates the project-specific review using the
preserved 0.480 review, native receipt and original G:/I: paths. It writes a new
review only; source scene SHA256 is checked before and after. Ordinary use of
the ready review needs no Softimage worker, original image path or SCN import.

All earlier release archives and the original native scene are preserved.
Native worker receipt confirms child-only cleanup; no interactive Softimage
session was attached. Source archive excludes generated blends, profiles and
caches; the review blend remains alongside it. Product Help stays deferred.
This note supersedes the earlier 0.481 draft checkpoint; all native-first,
preservation and owned-process cleanup rules continue.
