# 0.55 — Softer keyed red, key navigation and parameter context menu

Changed keyed indicator fill to a muted salmon red closer to the supplied Softimage reference. Added previous/next key buttons above the three tabs. These navigate keys across the inspected object's action channels, updating geometry and fields through the existing frame handler.

Right-click any sphere parameter box to access Set Key, Remove Key, Copy/Paste Animation, Remove Animation, Go To Key (previous/next/first/last), Animation Editor, Expression Editor (Blender Drivers), and Locks. Context actions target the clicked parameter. Copy/paste retains key times, values, interpolation, easing and handles, replacing the target parameter curve. Locks disable its fields and direct keying and lock its F-curves. Native Blender context-menu entries may also appear and long menus scroll within the window.

XSI-only expressions/operators, layer animation, parameter linking/connection editor and tags are visibly disabled; the Drivers editor is explicitly labeled as the Blender equivalent. Unmark All Parameters is disabled when none are marked. This is not a full XSI animation system.

Visually verified the muted indicator, navigation toolbar, next-key movement with geometry updates and right-click menu activation. Automated tests passed for set/remove keys, copy/paste/remove animation, previous/next/first/last navigation, locking/unlocking and the existing live geometry/indicator workflow. Final compact/flat context-menu styling was syntax checked.

