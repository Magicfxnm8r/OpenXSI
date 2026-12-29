# OpenXSI for Blender 0.28

The sidebar drag-out command is disabled in the isolated OpenXSI process, along with native 3D View sidebar/tool-shelf shortcuts. Edge presses are consumed before they can start sidebar resizing or navigation-cube orbiting. The 0.27 auto-close guard is retained only as a fallback for panels already open in loaded files. Actual edge dragging and the N shortcut were checked with auto-close disabled in a disposable QA process: no sidebar opened, and the edge guard left the camera view unchanged.

The right panel now uses the Properties Tool host with a dedicated OpenXSI panel. This removes Blender's built-in Scene breadcrumb and pin/icons rather than covering them. Native Tool/Workspace panels are excluded from that host. Existing saved OpenXSI layouts are corrected to the clean host. The panel starts at Select, with larger vertical spacing and a blank name field when nothing is selected.

Viewport bevel lines and small colored orientation compasses restore a more Softimage-like framed appearance. The existing camera, orthographic views, hover navigation cube and viewport dropdown controls are retained. This remains a Blender adaptation, with native editable controls; unsupported commands remain disabled.

Verified in the live four-view layout and through checks for binding disable/restore, clean Tool host, channel locks, orientation, snapping and component numeric translation. Earlier releases preserved. Changes to input bindings apply only to this isolated OpenXSI process and are restored on unregister; Blender preferences are not saved.

# OpenXSI for Blender 0.27

Blender's native viewport sidebar, left tool shelf and secondary tool header are now kept closed in the OpenXSI layout. Dragging an edge or pressing a native toggle cannot leave the Tool/View/Animation/OpenXSI sidebar panels open. The existing layout monitor closes reopened panels on its next tick (normally about 0.1 seconds). This covers all four viewports and maximized viewports in the OpenXSI workspace. The OpenXSI viewport title bars and dedicated right command panel remain available.

Verified repeated reopening, retained viewport headers, normal-Blender exclusion and OpenXSI workspace recognition. A live four-viewport integration check reopens all native panels and verifies that the monitor closes them again. Previous releases preserved.

