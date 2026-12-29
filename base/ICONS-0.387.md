# OpenXSI 0.387 — Sphere toolbar icons

Replaces the nine toolbar font symbols with original vector reconstructions based on Steve's two supplied Softimage screenshots. The key, previous/next, inspect-up, back/forward, revert, presets and question-mark silhouettes now use explicit filled strokes, with compact raised button borders. No proprietary bitmap artwork is copied. The existing button positions and command dispatch are unchanged.

Visual review: inspected the newly rendered Blender client area at its normal 318-pixel width against the supplied native close-up. These are closer, clearer reconstructions, not an exact pixel match. Operating-system titlebar controls remain Windows/Blender controls. The Help icon retains the previously deferred behavior; no new Help implementation is claimed.

Validation: self-closing Blender 5.2 desktop preview, 17 Sphere interaction checks and 32 Sphere data/native-fixture replay checks passed. The replay uses retained native evidence; Softimage was not rerun for this icon-only change. No new manual native interaction review or full menu parity certification. Earlier test reports are inherited evidence, not newly executed suites.

All 0.386 baseline files were hash-checked unchanged. Other documented Sphere and menu parity limitations remain. Launch with Launch-Open-XSI-Blender.cmd.
