# Open XSI - Blender: first five menu updates

Completed 2026-10-30 on installed Blender 5.2.0 LTS. Behavioral/visual reference: Autodesk Softimage 2015 SP2. See observations/2026-10-30-blender-menu-batch.md for observations, implementation judgments and remaining differences.

| Build | Change |
|---|---|
| 0.73 | Tahoma custom-menu typography and lower-contrast workflow-button bevels. |
| 0.74 | Aligned pale popup selection colors, dark selected text, square Blender-managed popup corners and custom-popup label alignment. |
| 0.75 | Moved four explicitly Blender-specific curve commands into Blender Tools, preserving their operator mappings and the main Primitive order. |
| 0.76 | Enter and Right Arrow open highlighted submenu branches and focus the first enabled entry. |
| 0.77 | Scalable circular viewport badges, geometric cascade indicators without corrupted text suffixes, and popup cancellation on window deactivation. |

Each version has a source ZIP, SHA256 checksum and validation.json in its release folder. All five passed menu regression checks and separate self-closing desktop startup checks. Final menu suite: 350 assertions, mainly operator-property/context/catalog checks; this number does not count implemented Softimage features. Unsupported catalog branches are listed in the report rather than represented as working features. Final inherited test_blender.py passed (166 menu branches, 320 explicit command mappings). The nine sphere/component/animation/Geometry Nodes/save-reopen workflow checks passed again on 0.77.

Final manual review used the Computer Use skill with the same installed Blender executable. Confirmed revised workflow-button appearance, circular view badges, Primitive popup readability and pale keyboard selection. Down selected Null then Curve; Enter opened Curve and focused the first enabled entry (Circle). Down skipped disabled entries to Blender Tools; Right Arrow opened its four-command submenu and focused Bezier Curve. Escape dismissed the whole cascade. No scene objects were created in this manual review. Earlier 0.73–0.76 builds received automated startup checks, not separate manual reviews.

Known differences: exact font metrics/colors remain approximate; native menu tear-offs are absent; third-party Redshift entries are absent; unsupported commands remain disabled. Native full icon coverage, all workflows and DPI scales still need comparison. Geometry Nodes is not ICE compound/file compatibility. The inherited XML theme's unavailable ThemeDopeSheet.interpolation_line warning remains nonfatal. The existing Animation Editor was not visually revalidated in this batch.

Open the working build with blender/open-xsi-blender/Launch-Open-XSI-Blender.cmd. Earlier builds, including the standalone project, are preserved. Product Help remains deferred.
