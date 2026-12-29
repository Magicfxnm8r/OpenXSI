# OpenXSI 0.418: clickable Edit triangle

The triangle at the left of the lower-right **Edit** section now opens the same contextual popup as its Edit heading and Group/Cluster button. It was previously a decorative icon. The shared section helper now makes a triangle clickable whenever that section supplies a popup menu; sections without a popup retain a plain icon.

The existing menu follows the supplied screenshots: Duplicate/Instantiate, transform groups, Group commands, Cluster commands, Model, Operator, deletion, information and Properties sections. In Object mode the membership button reads **Group** and cluster rows are disabled. In mesh component mode it reads **Cluster**, Group rows are disabled, and implemented cluster rows become available when selection/membership prerequisites are met. Existing command order and shortcut hints are retained. The two new user screenshots and their hashes are preserved in reference/edit-triangle-418.json.

Create/Add/Remove Group and Create/Add/Remove Cluster continue to use real selection memberships. A separate Save Group/Cluster command has not been invented: memberships are saved as part of the Blender scene. An eight-check fixture creates an object group and separate point/polygon clusters, saves/reopens the scene and checks names, domains, membership and continued edit availability.

The inherited 31 contextual-menu checks pass. Desktop captures were taken after actual clicks at the triangle in Object and polygon modes, and both popup captures were inspected. The shared menu content and opposite-section disabling were verified visually; this is automated Blender interaction plus screenshot review, not a fresh live Softimage replay. Main-menu bar, visibility and Y-up coordinate regressions also pass. Earlier 0.417 files are hash-preserved.

## Remaining differences

Create Cluster with Center and Create Non-Overlapping Cluster still remain disabled. The unrecovered Properties submenu and other inherited unsupported actions are not implemented by this change. Availability may therefore differ from the native captures. Blender popup fonts, spacing, shortcut alignment and chrome are not certified pixel-equivalent. The dotted line remains decorative rather than a native tear-off interaction. Full native parity is not established.

The four construction-mode evaluation gaps documented in the preceding verification remain unchanged. This release fixes the Edit-triangle access point and verifies existing membership persistence; it does not implement a four-region modeling stack.

Use only **Launch-OpenXSI.cmd**. Earlier releases are retained. Y-up transform controls, Blender 5.2 baseline/5.3 planning, deferred native .scn support, six-main-interface-only main bar and deferred Product Help remain in effect.
