# OpenXSI Blender 0.479 - imported texture support display

Launch-OpenXSI.cmd starts this build on Blender 5.3.0. Open the existing converted
render_6x/render_6x_fixed Blender scene, or Render6x-Support-Review.blend beside
the launcher. The original native SCN and previous converted blends are unchanged.

Five existing imported EMPTY objects are recognized using retained native type,
parent and local-transform comparisons. The four captured cylindrical supports
draw two rings and a seam; the planar support draws its projection rectangle.
These are viewport-only overlays, not added mesh/render objects. Selected guides
are white; unselected guides green. Explorer gives supports a green label and
an original reconstructed support icon. Exact icon/palette matching is unverified.

Support outline sizing is an explicit OpenXSI fit to the imported owner mesh,
stored once in support-local coordinates. Cylinder radius uses the radial
bounding-box diagonal. The native receipt exposes projection families/planes,
SRT and visibility, but not native glyph bounds. Therefore exact native guide
dimensions are NOT established. Bounds fitting and tessellation are implementation
choices; no pixel or whole support/editor parity certification is claimed.

Explorer selection frames the support together with its owner mesh, and owner
framing includes attached imported guides. Hide/Show Texture Supports includes
these imported controls. Visibility and local-view isolation are respected, and
unrelated Blender extras need not be enabled. Select guides through Explorer;
direct picking of the custom-drawn outlines is not implemented. Moving a support
moves its display guide; imported UVs/materials do not reevaluate. Native live
projection links, support property editing/history and exact native sizing remain
unfinished. Imported guides are kept separate from existing live OpenXSI support
operators so they do not accidentally imply supported UV reevaluation.

The SCN metadata collector now exports support primitive definitions for future
imports. Known older render_6x conversions can reuse the verified receipt only
when support names, parents and local transforms match. Unknown families, linked
objects, missing owners and singular transforms are skipped. Already migrated
scenes are not refitted, preserving subsequent edits. Save/reopen retains metadata.

Fresh native evidence: Softimage 2015 SP2 13.2.163.0, five supports, captured by
Steve's normal-Windows owned worker on a scene copy. Probe hash and unchanged
original SCN hash independently verified. Worker received its atomic receipt and
was closed without timeout; deliberate final process code 1 is not a failure.
See reference/native-texture-supports-479.json and validation/supports-479/native.

31 data/preservation checks and seven actual desktop checks pass. These cover
native family recognition, parenting/transforms/visibility/selection, vertex and
polygon data, UVs, shader nodes/links, no added render objects, guide transforms,
invalid bounds, idempotence, save/reopen, actual Explorer row selection, owner
isolation, hidden-extras display and hide behavior. Two background registration/
viewport regression suites and detached-launcher startup check pass. Screenshots
were inspected separately; no manual interactive native comparison performed.

Earlier releases are preserved and hash-checked. Source archive omits generated
blend files, caches and profiles; the review blend remains alongside the source.
Product Help stays deferred; whole native parity remains unfinished.
