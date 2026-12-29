# OpenXSI for Blender 0.5 — modeling menus and Rotoscope

Double-click **Launch-OpenXSI.cmd**. Requires the installed Blender 5.2 LTS. No compiler or add-on installation is needed. The launcher uses a separate profile beside these files; normal Blender preferences and older OpenXSI versions are preserved.

## Add an image to trace

1. Open **Rotoscope** in the header of the viewport where you want the reference image.
2. Choose **Load / Replace Image...** and select a still image.
3. Adjust **Opacity**, **Size** and **Offset**. Image proportions are preserved. Offset X/Y uses fractions of the viewport width/height; zero centers the image.
4. Use **Flip X / Flip Y**, **Show Rotoscope** and **Reset Image Placement** as needed.
5. Repeat in other viewports for separate reference images.
6. Save your scene as a **.blend** file. The loaded image is packed into the file automatically.

The same controls appear in the OpenXSI sidebar's Rotoscope panel for the active viewport. Clear Viewport Image detaches that viewport's reference; it does not delete the original disk image. The controls operate on the viewport where the popover was opened, even while the file picker is open.

## How this first Rotoscope version behaves

This is a transparent, screen-attached overlay for tracing. It stays in place while the model view pans, zooms or orbits. It is drawn over the viewport, so use partial opacity to keep model edges visible. Size fits the current viewport while preserving the source image's proportions. Maximize/restore retains the same viewport association.

It adds no scene object and does not appear in rendered images. Each viewport has its own image, visibility, opacity, position and flip settings. These settings and packed images survive scene save/reopen. Open the scene through an OpenXSI launch to see its overlays. Normal Blender can still open the geometry.

Still PNG, JPEG, BMP, TGA, TIFF and EXR files are offered. XSI's image sequences, image-cache controls, pixel-ratio overrides, fixed world-plane placement, behind-geometry compositing and exact camera-filmback alignment are not implemented. Those are not presented as working controls. Reference display uses a basic sRGB display conversion, not a full render color-management pipeline.

Viewport associations are stored by workspace, screen and ordered viewport slot. They are intended for the supplied four-view layout; renaming workspaces/screens or adding/reordering viewports can require reassigning images after reopening.

## Existing features retained

Four independent Top / Camera-user-perspective / Front / Right views; O + left-drag orbit with the curved-arrow cursor; Z + left-drag pan; wheel zoom; V translate / C rotate / X scale; F frame; T point selection; Ctrl+Space maximize/restore. Blender Undo/Redo and .blend saving remain available.

The XSI-inspired menu hierarchy and Get/Create/Modify panels remain, with unsupported commands explicitly labeled. See MENU-NOTES.md for prior menu work and limitations. This is not native .xsi scene compatibility or a full Softimage emulator. No Redshift or other render integration is added.

## Verification

- Blender 5.2 regression checks passed for existing navigation calculations, selection, primitive/modeling tools, menu registration and properties.
- Rotoscope load/pack, independent settings, aspect fit, saved image/viewport association, reset and clear passed a scene save/reopen test.
- A GPU test confirmed actual image texture drawing and 50% opacity blending.
- A windowed integration test confirmed that maximizing/restoring preserves the image's viewport and other views remain unassigned.
- Desktop inspection confirmed the tracing overlay, header controls and show/hide behavior.

Source and repeatable checks are included. test_rotoscope.py creates temporary fixtures under test-artifacts beside itself. demo_rotoscope.py is a separate integration preview that creates a blue-circle tracing image; the normal launcher starts with no reference image.

## New modeling tools in 0.5

- Model > Modify > Deform > Bend / Twist / Taper: choose a local axis and angle/factor, then confirm. These add an editable Blender Simple Deform modifier to the active mesh in Object Mode. More mesh divisions give smoother deformation.
- Model > Create > Poly. Mesh > Subdivision: add an editable Blender Catmull-Clark modifier with viewport levels 1–4.
- Open **Modeling Operators** in the OpenXSI sidebar to change the modifier method, axis, angle/factor, viewport visibility or subdivision level afterward. Blender's native modifier panel offers the remaining settings. These are Blender modifiers rather than XSI operator-stack replicas.
- Curve controls now include endpoint extrusion, deletion, point dissolve, aligned/vector handles, Bezier/NURBS spline conversion and segment subdivision. Blender counterparts are named in the menu; these do not emulate every XSI knot-editing behavior. Switch the curve to Point mode first.
- Curves To Mesh / Nurbs To Mesh convert only the active object and leave other selected objects unchanged. Conversion replaces the active curve/surface; Undo restores it.
- Extract Polygons (keep) duplicates selected faces into a separate object while retaining the original faces. It supports one mesh being edited at a time.
- Push and Relax invoke Blender Shrink/Fatten and Smooth Vertices in mesh Edit Mode.

The reference hierarchy now has 104 mapped command paths. Several paths share a Blender equivalent; this count is not a claim of 104 distinct or fully XSI-equivalent tools. Unsupported commands remain labeled.

Modify Curve and Deform labels were checked read-only against the installed Softimage 2015 SP2 menus for this release. No Softimage scene changes were made. Tests confirmed evaluated Bend/Twist/Taper geometry changes, preservation of base mesh data, subdivision, face extraction, curve subdivision/handle conversion, active-only mesh conversion and clean unregister.
