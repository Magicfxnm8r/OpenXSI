# OpenXSI for Blender 0.30

The viewport bevel now surrounds the header and 3D view together, matching Softimage's enclosing frame. Header and body draw the same outer rectangle in shared coordinates, with no separate top border across the viewport contents. The frame also follows a header placed at the bottom.

Verified visually in Blender's four-view layout, and opened the viewport title selector to check that its native hit target remains usable. Selection modes, sidebar blocking, the clean right panel and footer are retained. Version 0.29 is preserved.

# OpenXSI for Blender 0.29

The four viewport frames now use an inset three-tone bevel. The previous one-pixel frame lay in Blender's composited editor edge and could disappear. The stronger inset outline remains visible around the viewport contents. The circular selection arrow retains its real native button hit target, with the button emboss and redundant native icon removed so there is no rectangular box behind the emblem.

Object, Point, Edge and Polygon buttons are always selectable. The active mode has a persistent light highlight. Without an eligible active object, the choice is armed and applies when a supported object is selected/created. With a mesh active, the buttons switch directly between Object mode and exclusive vertex/edge/face domains. Point mode also supports curves/surfaces; Edge/Polygon require meshes. The active highlight follows actual edit-mode state, including keyboard mode changes.

Verified live empty-scene highlighting and visible viewport frames/emblem. Tests cover all four empty-scene choices, deferred selection intent, exclusive mesh domains, return to Object, existing component numeric translation and the live layout monitor/right-panel context. Previous versions preserved.

# OpenXSI 0.20 viewport controls

Each viewport has a circled letter, purple view selector, four recessed view memories, camera menu, visibility menu, plain X/Y/Z controls, shading menu, and maximize/restore.

View memories:
- Middle-click a dent to save or replace its view. It turns orange.
- Left-click an orange dent to recall its view. Empty dents do nothing.
- Right-click a dent to clear its saved view. It returns to gray.

The old Shift-click and automatic left-click save behavior has been removed.
Memories remain session-only. Camera memories currently recall viewport framing and the camera reference; they do not restore the camera object's transform or lens. X/Y/Z are Blender axis-view equivalents (Right/Front/Top). Unsupported existing menu commands remain disabled.

Header mouse bindings apply only over the four memory slots. They are removed on unregister and normal Blender preferences are not saved by the isolated launcher.

Validation: real middle-click routed to save in a windowed Blender preview; save/recall checked in all four views; all four save/clear paths and unrelated-click pass-through checked; unboxed axes and orange dents visually inspected.
