# Camera-icon menu — OpenXSI 0.21

Menu order and separators follow Steve's Softimage screenshot. The viewport-title dropdown remains the place to choose viewport contents; the camera-icon menu controls the current view.

Working commands:
- Select Camera; Select Interest when the camera has a Blender Track To, Damped Track, or Locked Track target. Blender's default camera has no separate interest object.
- Properties: camera properties while looking through a camera; viewport lens, clipping and distance otherwise.
- New Camera: perspective or orthographic camera placed at the current view, assigned locally to this viewport. Other viewports keep their camera assignment. New cameras can be undone.
- Isolate Selection toggles Blender Local View. Update Isolated replaces its membership. Add/Remove Selected change membership. To add an object outside Local View, select it in an Explorer/Outliner first.
- Frame Selection, Center Selection (preserves distance), Frame All, Reset to the startup home view.
- Black/Grey backgrounds and Scene Colors: per-viewport Blender colors, not changes to the render world.
- Pan & Zoom and Track use Blender pan; the wheel remains available for zoom. Rectangle zoom, orbit, dolly, roll, zoom, fly, and walk activate Blender navigation tools. Confirm/cancel follow Blender's tool behavior. Existing O/Z hold shortcuts remain unchanged. Navigation in an actual camera view enables camera-view locking.

Unavailable entries are visibly gray and disabled: view Undo/Redo history, Start Capture, combined Softimage Navigation Tool, Pivot Tool, Drive Tool, Mute, Solo. This menu does not substitute scene Undo for viewport-history Undo. Exact Softimage shortcuts have not been assigned to these new menu entries.

Validation: menu inspected in Blender 5.2 against the supplied screenshot; Orbit activated from the menu and cancelled; camera creation/selection, backgrounds, isolate/update/add/remove, and centering distance tested against actual Blender data. Previous versions preserved.
