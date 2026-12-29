# OpenXSI for Blender 0.29

The four viewport frames now use an inset three-tone bevel. The previous one-pixel frame lay in Blender's composited editor edge and could disappear. The stronger inset outline remains visible around the viewport contents. The circular selection arrow retains its real native button hit target, with the button emboss and redundant native icon removed so there is no rectangular box behind the emblem.

Object, Point, Edge and Polygon buttons are always selectable. The active mode has a persistent light highlight. Without an eligible active object, the choice is armed and applies when a supported object is selected/created. With a mesh active, the buttons switch directly between Object mode and exclusive vertex/edge/face domains. Point mode also supports curves/surfaces; Edge/Polygon require meshes. The active highlight follows actual edit-mode state, including keyboard mode changes.

Verified live empty-scene highlighting and visible viewport frames/emblem. Tests cover all four empty-scene choices, deferred selection intent, exclusive mesh domains, return to Object, existing component numeric translation and the live layout monitor/right-panel context. Previous versions preserved.

# OpenXSI for Blender 0.28

The sidebar drag-out command is disabled in the isolated OpenXSI process, along with native 3D View sidebar/tool-shelf shortcuts. Edge presses are consumed before they can start sidebar resizing or navigation-cube orbiting. The 0.27 auto-close guard is retained only as a fallback for panels already open in loaded files. Actual edge dragging and the N shortcut were checked with auto-close disabled in a disposable QA process: no sidebar opened, and the edge guard left the camera view unchanged.

The right panel now uses the Properties Tool host with a dedicated OpenXSI panel. This removes Blender's built-in Scene breadcrumb and pin/icons rather than covering them. Native Tool/Workspace panels are excluded from that host. Existing saved OpenXSI layouts are corrected to the clean host. The panel starts at Select, with larger vertical spacing and a blank name field when nothing is selected.

Viewport bevel lines and small colored orientation compasses restore a more Softimage-like framed appearance. The existing camera, orthographic views, hover navigation cube and viewport dropdown controls are retained. This remains a Blender adaptation, with native editable controls; unsupported commands remain disabled.

Verified in the live four-view layout and through checks for binding disable/restore, clean Tool host, channel locks, orientation, snapping and component numeric translation. Earlier releases preserved. Changes to input bindings apply only to this isolated OpenXSI process and are restored on unregister; Blender preferences are not saved.

# OpenXSI for Blender 0.26

Right command panel reorganized around the supplied Softimage screenshot. It is narrower (166 UI-scaled pixels), with a round selection-arrow emblem, Group/Center, paired Object/Point and Edge/Polygon buttons, a Sample selection-filter menu, name/count fields, Explore/Scene and Selection/Clusters. Scale, rotation and translation use stacked numeric fields with axis labels on the right, tool buttons and group channel locks. Orientation, COG/Prop/Sym, a single snap row, Constrain and Edit sections follow the reference order. Extra explanations were removed from the main panel; section menus expose options. Dropdown buttons use light gray with black text in the isolated theme.

Native numeric editing, component translation and proportional options remain available. Tested point selection and return to object mode through the selection emblem in the live UI. Automated checks passed for channel locks, orientation, COG, snapping, selection counts, branch/collection/cluster selection and component translation. Earlier releases preserved.

This is a Blender adaptation: the Properties breadcrumb remains visible; the selection emblem and bevels approximate Softimage. Parent orientation, Plane, component constraints/compensation and Immediate mode are disabled. Sym uses mesh X mirroring. Quaternion/axis-angle rotation keeps its native four channels rather than showing inaccurate Euler values. Right-click Prop still opens proportional settings. MCP/KP/L/PPG footer tabs retain their earlier placeholder status.

