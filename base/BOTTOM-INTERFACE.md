# Footer utility selectors — 0.25

Left to right above the layout buttons: standard workflow menus; weight-paint tools; wire colors/display choices; Explorer and material browser. The current arrangement has a blue highlight. The first icon always returns to the standard workflow menus. Alternative panels are compact Blender equivalents; see LEFT-ARRANGEMENTS.md for differences. These icons do not replace the content of a modeling viewport.

The footer uses an arrow pointer. Editor boundaries use matching gray in the isolated theme to remove the black seam. Native Blender preferences are not saved.

# Window resizing — 0.24

The footer starts at 110 UI-scaled pixels and keeps that target height when the application window changes size. The left workflow strip keeps its button size, pitch and 106px width. Its lower items clip against the actual footer boundary rather than scaling to fit. Viewport space absorbs changes in window height.

Blender can temporarily defer a layout correction during an editor/modal interaction. The monitor retries automatically. This does not add functions to previously disabled footer controls.

# Bottom interface — OpenXSI 0.23

Reworked using the three comparison images supplied by Steve:

- Footer spans the full application width, including beneath the right properties panel.
- Range fields line up after the left workflow toolbar; utility icons sit to their left.
- Two timeline tracks with dark end fields and subrange end ticks.
- Eight beveled layout icons, followed by a slim dark command bar.
- Transport controls use larger drawn silhouettes, including a loop symbol.
- Animation and Auto are stacked. The transform-key button is a key silhouette. Key Marked Parameters has a top caption and separate dark field underneath.
- MCP/KP/L/PPG tabs line up with the second range track on the far right.
- A single Softimage-style status row replaces Blender's duplicate status bar in the isolated layout.
- New empty launcher scenes use frames 1–100. Existing saved scenes retain their own ranges.

Working controls remain: ruler scrubbing; scene and preview-range settings; forward/reverse playback and stop; first/last and previous/next frame/key; Auto Key; selected-object transform keys; command search; A/B/C/D view maximize shortcuts. Animation/Playback and frame fields open timeline settings. The Loop icon explains Blender's range looping. All exits the preview range. Restore a maximized viewport using its header button.

Gray/starred placeholders: three additional layout presets, utility/script/lock/audio controls, key-set stepping arrows, Key Marked Parameters, MCP, KP/L, PPG. Utility icons are reference artwork only. Status hints are a styled general guide, not a full Softimage tool-context service. The command bar shows the most recent available Blender operator label; it does not execute Softimage script text.

The lower panel is a custom drawn Blender editor. Keyframe markers can be viewed here; edit keys in an Animation Editor/DopeSheet chosen from a viewport dropdown. Open saved layouts through the OpenXSI launcher to load the custom interface. The native Timeline and status-bar visibility are restored on unregister; the expanded screen-area arrangement remains.

Validation: compared in a windowed Blender preview; full-width footer and right-panel separation inspected; ruler scrubbed to frame 51; frame bounds/midpoint, Auto Key, stepping, full range, actual transform key insertion, non-overlapping stacked controls and unregister restoration passed. Earlier versions and source backups preserved.
