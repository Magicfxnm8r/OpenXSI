# OpenXSI Blender 0.480 - picking imported texture support guides

Launch-OpenXSI.cmd starts this release on Blender 5.3.0. Open the existing
converted scene or Render6x-Support-Review.blend beside the launcher.

Left-click a visible imported support outline in an ordinary viewport or the
Explorer viewer to select that support as the active transform target. A plain
click replaces object selection; Shift-click adds the support. Clicks away
from guides pass through to regular host selection. The Explorer cursor/focus
updates without reframing or changing camera position/rotation/zoom. A locked
Explorer viewer keeps its prior focus while scene selection can still change.

Picking requires Object mode and visible overlays. Hidden, local-view-excluded
and selection-locked supports are excluded, as are viewport borders and the
Explorer tree/toolbar. Ctrl/Alt/OS-key modified events retain their existing
behavior. Picking uses a six-UI-scaled-pixel screen-space tolerance with the
nearest projected segment, then depth/name to resolve ties. This follows the
existing X-ray overlay visibility; scene geometry does not occlude the guides.
Segments with endpoints behind the perspective eye are skipped. These rules
are bounded OpenXSI implementation choices, not freshly measured native picking
thresholds, cycling, modifier or occlusion semantics.

19 actual desktop checks pass: ordinary guide selection and active target,
Shift additive selection, hidden/locked/overlay/component/border guards,
ordinary mesh selection away from guides, Explorer viewer selection and focus,
no view jump, tree/toolbar exclusion and locked-viewer behavior. Three background
suites pass (application registration/modeling, viewport behavior and imported
support preservation). The latter repeats 31 data checks including original
scene preservation, native family replay, geometry/UV/material retention,
transform following and save/reopen. Detached launcher startup also passes.
Screenshot inspected separately; no manual interactive native comparison.

No new native capture was performed. 0.479's five native support type/plane/SRT
records are inherited unchanged. Guide bounds remain an explicitly labeled
OpenXSI fit to owner geometry; exact native dimensions are unverified. This
release does not implement native support property/history workflows or live
UV reevaluation when moving imported supports. It does not change guide shapes,
fit bounds, material graphs or geometry. See TEXTURE-SUPPORTS-0.479.md.

Earlier archives and source paths are hash-checked unchanged. The source archive
excludes generated blends, caches and profiles; the review blend is separate.
Owned desktop checks close their windows. Product Help remains deferred.
