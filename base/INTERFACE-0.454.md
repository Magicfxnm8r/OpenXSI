# OpenXSI Blender 0.454

Run **Launch-OpenXSI.cmd** with Blender 5.3.0. This release continues 0.453 and improves popup menus in the dedicated Animation Editor.

- Use Up and Down to move through available commands, Home and End to jump to the first and last, and Enter or Space to activate the highlighted command. Mouse selection remains available.
- Use the wheel to scroll long menus in a short editor window. The menu stays within the editor, and the wheel leaves the graph zoom alone while a menu is open.
- Escape, right-click, or click outside to dismiss. Escape closes just the menu and preserves Retime markers. Clicking a disabled item leaves the menu open.

The desktop test opens the Animation Editor from an animated sphere, clicks View, enters Time Tools by keyboard, and jumps to the first key. It also verifies graph range preservation, Escape with Retime markers, compact menu geometry, wheel scrolling, disabled-row skipping, and command dispatch after scrolling.

See **INTERFACE-0.452.md** for the viewport and timing commands and **BLENDER-5.3-VALIDATION.md** for the prior compatibility pass. The new menu behavior was tested on Blender 5.3.0. Native Softimage popup appearance and shortcut parity were not measured in this batch.
