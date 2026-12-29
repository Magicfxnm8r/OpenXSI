# OpenXSI 0.413 — Main Menu Bar across six main interfaces

The scope follows Steve's clarification: **Model, Animate, Render, ICE, Simulate and Hair only**. Floating Keyboard Mapping, Material Manager, property inspectors and tear-off windows retain their existing interfaces. Their implementation files were checked byte-for-byte against 0.412; the desktop check also confirms Keyboard Mapping does not gain a header bar.

The existing 0.410 main bar is now drawn through one explicit common definition, retaining the standard **File, Edit, View, Display, Window, Help** order, followed by **Model, Animate, Render, ICE, Simulate, Hair, Face Robot**, the construction selector, render-pass selector and Quick Filter. It is shown in all six workflow interfaces. Switching workflows retains the bar and current scene controls. This release consolidates and refines the existing bar; it does not claim the main bar was entirely absent in 0.412.

The **Window** menu exposes its retained native-reference commands directly, removing the extra XSI Window Reference submenu layer. The supplemental Blender Tools submenu remains at the bottom. Existing unimplemented reference entries remain disabled; menu presence does not establish native operation parity.

Right-click the bar or use its options arrow to show/hide the optional sections. **Show Complete Main Menu Bar** restores Toolbar Menus, Construction Mode, Render Pass and Quick Filter together, from any of the six interfaces. Standard menus remain available when optional sections are hidden. The restore command changes visibility only; it does not reset the scene's construction context, pass, Quick Filter or objects.

The construction/pass/filter controls use compact widths in smaller main windows. The product label gives way to the controls below the wide-layout threshold. The 1280px check verifies the main bar fits with abbreviated field values; it does not claim that every existing side panel is fully responsive at that width. Full field values remain in the underlying controls.

Existing semantic limits continue: construction regions are metadata rather than the native evaluated operator stack; render passes use actual Blender View Layers, rather than all Softimage pass/partition features; Quick Filter searches object names, not every native scene element. Face Robot and other reference menu gaps remain. Tear-off behavior is unchanged from 0.410. `.scn` support remains deferred and Blender 5.2 is the baseline, with the 5.3 planning note retained. Product Help remains deferred.

## Verification

- 35 data checks verify native menu-group order, construction/pass/filter controls in each workflow, hide/restore behavior and unchanged scene data.
- Desktop checks use actual 1/2/3/4/Ctrl+4/Ctrl+2 events and confirm that the complete bar draws in every workflow. Six full-window captures are retained. Hide/restore, actual pass selection, Quick Filter, unchanged floating Keyboard Mapping and a compact-window capture are checked.
- Five targeted suites pass: main-menu controls, visibility sets, viewport behavior, camera/light and workflow states. Menu inventories were refreshed. Previous 0.412 source hashes were verified unchanged.
- Representative Model, Hair and compact-window screenshots were visually inspected. The supplied documentation capture is retained with a fingerprint. No new live Softimage runtime comparison or full menu parity certification was performed.

Use `Launch-OpenXSI.cmd`. Screenshots for each workflow and the exact check results are under validation. Earlier releases remain preserved.
