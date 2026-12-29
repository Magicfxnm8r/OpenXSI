# Model Get/Create/Modify — property-editor gaps, 0.436

This is a source-based inventory, not a completed native-menu conversion. It covers 403 menu routes in 35 branches, including shared Material/Property menus. It does not cover all six interfaces. Operator-family source can contain multiple conditional UI routes; those rows need individual verification.

| Classification | Routes |
|---|---:|
| Immediate/native host operator; property-window behavior needs review | 35 |
| Temporary/generic Blender property dialog in operator family | 145 |
| Dedicated persistent primitive/material editor; native parity remains partial | 11 |
| OpenXSI action/tool; dedicated parameter editor not established | 50 |
| Temporary/generic Blender property dialog for this command | 78 |
| Unavailable | 19 |
| Immediate action/tool/editor; no native parameter-page certification | 31 |
| Custom editor route in operator family; per-command coverage needs review | 18 |
| File browser route (family); native format/command differences require review | 13 |
| Dedicated persistent Text editor; native parity remains partial | 3 |

Circle now has a dedicated persistent editor. Seventy-eight modeling-completion routes are confirmed to invoke generic property dialogs by their dispatch branch; another 145 routes are in generic-dialog operator families and need per-route verification. Nineteen routes are unavailable. Remaining immediate tools, file browsers and custom editor families still need native workflow review; some tools correctly need interactive picking rather than a parameter popup. No route is certified fully native-equivalent.

The CSV lists every path and binding. Review order: remaining Get primitives, Create curves/surfaces/meshes, then Modify operations. For each route, match the native command and its parameter-page fields/defaults, persistent live behavior, Undo/cancel and object result. Do not substitute a generic wrapper for native properties or certify geometry from a menu label. This broader pass remains open.
