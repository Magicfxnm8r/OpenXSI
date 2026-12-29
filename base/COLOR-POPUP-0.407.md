# OpenXSI 0.407 — material color submenu

Click the Diffuse, Ambient, Specular or other supported color swatch in the compact material inspector. The new 156 by 250 pixel submenu follows Steve's supplied Softimage screenshot: a rectangular rainbow spectrum fading towards gray, a separate brightness strip, current-color preview, RGB entries, small tools and a Close button. It replaces the round Blender picker on this route.

Click or drag the spectrum to change hue/saturation, and the right strip to change brightness. Click an RGB entry, type a number and press Enter. Edits affect the real shader immediately and Diffuse updates the shaded preview. Close or clicking outside keeps the change; Escape or right-click restores the color from before opening. Inspector Ctrl+Z after Close undoes the whole popup transaction. The small palette button restores the opening color. The arrow and ellipsis toggle a compact HSV readout; they do not reproduce the full native advanced color dialogs.

The eyedropper samples the desktop at the real cursor on Windows. Click to accept; Escape cancels the sample and returns to the submenu. Desktop display sRGB values are converted to linear shader values. This is a basic display-pixel sampler, without advanced monitor/HDR color management. RGB edits here are limited to 0–1 and preserve alpha. Existing shader graphs and material assignment remain intact, and connected/read-only controls retain their protections. No shade-model changes were made in this release.

## Evidence and validation

Reference: Steve's uploaded Softimage screenshot, retained in reference/user-color-popup-407.png. No new native Softimage runtime capture or interaction test was performed. Native advanced picker semantics, palette libraries/history and exact font/chrome remain unverified. This is a screenshot-guided reconstruction, not full native certification.

16 functional checks pass: actual socket/viewport updates, one-step Undo and cancellation, all six color sockets, hue preservation at black, numeric validation and graph preservation. 27 automated desktop checks pass, including actual Get Material menu, custom popup, spectrum selection, brightness, RGB entry, Close, Escape rollback, eyedropper activation/cancellation/timer cleanup and desktop-pixel reading, plus inherited inspector tabs, Undo, graph opening and unassigned material editing. The running popup capture was inspected against the reference. These checks do not establish a full native interaction comparison. All four targeted regression suites pass: color popup, material canvas, material properties and material manager.

898 earlier 0.406 files were hash-verified unchanged. Launch with **Launch-OpenXSI.cmd**, the only launcher. Blender 5.2 remains the baseline. Previous material rendering approximations and broader documented differences remain.
