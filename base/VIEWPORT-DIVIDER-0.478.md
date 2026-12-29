# OpenXSI Blender 0.478 - connected four-view divider

Launch-OpenXSI.cmd starts this release on Blender 5.3.0. Detached downloaded
launcher copies retain the permanent-project fallback, tested through bootstrap.

Drag the center junction OR any segment of the internal horizontal/vertical
divider with the left mouse button. Both split coordinates follow the movement
relative to the initial grab, resizing all four views together. Release keeps
the layout; Escape or right-click during dragging restores both original split
coordinates. Axis-only mouse motion moves only that split coordinate. Hover
uses a two-axis resize cursor. Explorer contents retain their view slot.

This acts on the aligned four-view workspace using documented Blender
screen.area_move operators. Other screen boundaries retain host behavior.
The grab band is 8 pixels; requested positions are bounded to at least 120
pixels of view width and 100 pixels of height, with additional host limits.
Maximized, non-four-view and unaligned layouts are excluded. Scene Undo is not
used for layout gestures. This is a bounded implementation, not full native
workspace/layout certification.

Native evidence: Steve's two supplied Autodesk Softimage 2015 SP2 screenshots
and his statements that the center and every internal border move the four
views together. Screenshot titles identify that application/version; exact
mouse hit regions, minimum sizes, cancellation and cursor behavior were not
measured in a new native session. Those details are OpenXSI implementation
choices. Screenshot proportions guided two representative desktop test layouts.

42 actual desktop checks pass: two center drags, all four internal border
segments, coupled dimensions, preserved Explorer identity, scene transforms,
selection, visibility, view orientations/locations/zoom, and Escape restoration.
Two background regression suites pass (registration/modeling entrypoints and
viewport/Explorer behavior). Detached-launcher check passes and closes itself.
Replacement screenshots were inspected; no manual interactive native comparison
or fresh native runtime capture was performed. Geometry kernels and all earlier
editor functionality are unchanged; prior numerical evidence is inherited.

Earlier releases/installations remain preserved. Source archive excludes
profiles, caches and generated blend files. Product Help stays deferred.
