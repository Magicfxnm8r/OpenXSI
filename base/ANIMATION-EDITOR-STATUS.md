# Added in 0.71

Core marker-based retiming and persistent key-axis locks are implemented. Live marker dragging updated the sphere, with local undo restoring both curve data and marker positions. New tests also cover span locks and marker insertion/deletion, ripple, stationary time-locked keys, guide-only movement, lock colors, clipboard and save/reopen. Full preferences and exact Softimage artwork/retiming comparisons remain incomplete.

# Animation Editor status - 0.71

Implemented and data tested: native F-curves and viewport evaluation; multi-object/object-data/shape-key explorer; tracking/lock; key/curve/box selection; local undo/redo; clipboard and cut; interpolation/slope/extrapolation controls; snapshots and buffer swap; angle/length tangent fields; numeric expressions and time code; shape-preserving spline insertion; curve processing; region movement/scaling/ripple; HLE offset/scaling/relative reference editing; Dopesheet timing edits; saved editor-state recovery; continuous standard FRAW2 interchange.

Live verified: HLE radius changes update viewports; Dopesheet mouse dragging and undo; dedicated canvas recovery after reopening; gray Explorer and revised toolbar. The final compact popup/File-menu change and native caption recovery need another live pass.

Remaining parity gaps:
- Exact artwork, native title bar, full toolbar panel groups, menus and context menus.
- Full preferences property editor; current preferences popup exposes a subset.
- Complete Dopesheet tools, expression/scripted-operator editor views and all Explorer filters. Core Retime markers are now implemented; the complete Retime preference editor and exact Softimage interpolation/visual comparisons remain unfinished.
- Region Shift-selection resizing and every snapping variant.
- Exact HLE relative filtering kernel; current low-pass filter is an approximation. Mode switching preserves sculpt shapes but rebases against the current result.
- Unified slope-length and tangent-lock constraints, quaternion tools and old/discontinuous/raw FRAW/FRAW2 types. Per-key time/value locks are implemented; exporting these flags through FRAW2 remains unsupported.
- Time reversal currently supports consecutive spline/linear keys; unsupported selections remain unchanged with a status message.
- External Softimage validation of exported FRAW2 files.
- Broader testing of native global undo, externally modified scenes and simultaneous editor windows.
- Product Help remains deferred as requested.

Key tools: Y select, Space temporary curve selection, T key selection, I Add Key, D Delete Key, Shift+E Edit Key, Q region, B pivot scaling, V translation. Add Key middle-drag inserts without changing spline shape. S/C/Z/X temporarily navigate; M temporarily moves one key. A frames all; Ctrl+A selects all; comma/period select neighboring keys. Right-click toolbar for optional panels. Ctrl+Z/Y undo/redo editor changes.

A sandbox-denied thumbnail write in the background reopen test did not prevent scene saving or reopening. Previous releases remain intact.
