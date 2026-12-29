# OpenXSI 0.424 — selected proportional points are red

Selected points now draw red when the proportional influence overlay is on. Unselected neighboring points retain the blue-purple-red falloff gradient. This supersedes the earlier blue-anchor interpretation in the 0.421/0.422 historical notes. The existing theme already uses red for selected mesh vertices when Prop is off; no global theme change was necessary. The obsolete settings hint was updated to say selected points are red.

The proportional displacement/falloff suite passes all 11 checks with the corrected selected-point expectation. Prop toggle and front-facing selection regressions also pass. The existing seven desktop editor/toggle interactions pass, and the selected point was verified red in the actual viewport capture (RGB 255,12,12 at its projected position). This checks rendered output without changing mesh data or deformation weights.

Native evidence is the user's explicit correction and attached screenshot. No new live Softimage replay or full parity certification. Other Prop editor, deformation, construction and picking limitations remain as documented in earlier notes. Launch with Launch-OpenXSI.cmd; earlier releases are preserved.
