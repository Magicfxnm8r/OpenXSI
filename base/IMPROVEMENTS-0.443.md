# Open XSI - Blender 0.443: next 30 improvements

Continues the existing 0.442 working copy, which extends preserved 0.441. These are 30 focused improvements in one version, not 30 separately versioned builds. Earlier releases and the original working copy are unchanged.

| # | Improvement | Result |
|---|---|---|
| 1 | Preset schema validation | Unknown operators and missing/extra fields receive explicit errors; malformed presets preserve the result. |
| 2 | Boolean validation | Axis and closure flags reject ambiguous numeric values. |
| 3 | Whole subdivision validation | Fractional subdivision counts are rejected before allocation. |
| 4 | Enum validation | Unknown subdivision/construction choices cannot enter saved state. |
| 5 | Finite numeric validation | NaN/infinite parameter values fail before geometry changes. |
| 6 | Retained source type validation | Replaced or invalid input pointers receive a curve-specific error. |
| 7 | Scene dependency validation | Inputs outside the current scene pause construction with a recovery message. |
| 8 | Shape-key input protection | Unevaluated shape-key profiles require explicit freezing. |
| 9 | Swept input protection | Bevel/extrusion/bevel-object input geometry cannot be silently ignored. |
| 10 | Finite transform validation | Nonfinite source transforms are rejected before grid generation. |
| 11 | Collapsed transform validation | Near-singular transforms preserve the last result and report the problem. |
| 12 | Empty input diagnosis | An empty retained curve receives a specific error. |
| 13 | Incomplete spline diagnosis | Single-point splines receive a specific error. |
| 14 | Coordinate validation | Nonfinite points and Bezier handles are rejected before evaluation. |
| 15 | Collapsed spline diagnosis | Coincident profile controls receive a zero-extent error. |
| 16 | Knot-mode validation | Unsupported Bezier-knot NURBS cannot silently use uniform knots. |
| 17 | Aggregate construction budget | The 65,536 control-cell budget now covers all splines/Bezier patches together. |
| 18 | Zero-area feedback | Native-valid degenerate mesh output remains available and receives an explicit editor diagnostic. |
| 19 | Data animation protection | Animated or overridden geometry data blocks are protected from replacement. |
| 20 | Custom normal protection | Authored split normals block destructive regeneration. |
| 21 | Seam/sharp protection and recovery | Authored edge flags pause regeneration; clearing them permits recovery despite empty host attributes. |
| 22 | Data metadata protection | Authored data-block custom properties participate in the preservation guard. |
| 23 | Surface sampling protection | Surface resolution/render resolution/smoothing edits participate in the preservation guard. |
| 24 | Independent input visibility | Hide/Unhide and its Undo change visibility without rebuilding authored output. |
| 25 | Independent result naming | Renaming remains possible after authoring output, without regeneration. |
| 26 | No-op history handling | Entering an unchanged value avoids data replacement and an empty Undo step. |
| 27 | Read-only enforcement | Direct editor calls and animation key insertion respect inactive construction fields. |
| 28 | Select Input button | Select the retained input directly; hidden, locked and unavailable inputs receive recovery messages. |
| 29 | Live status and recovery | Compact wrapped input/status text shows renames, edit pauses, missing inputs, authored protection and failures; corrected inputs clear stale errors. |
| 30 | Owned timer lifecycle | Unload/load cleanup cancels pending work, rejects stale callbacks and resumes scene dependencies with one owned load handler. |

## Use and verified paths

Extract the new ZIP into its own directory and run Launch-OpenXSI.cmd. It uses the installed Blender 5.2 at C:/Program Files/Blender Foundation/Blender 5.2/blender.exe. Open Create > Poly. Mesh or Surf. Mesh > Extrusion Along Axis / Revolution Around Axis with one curve selected. Select Input, Hide / Unhide and live diagnostics appear in the Inputs group.

Permanent project: G:/Open_XSI_Project. Original setup: C:/Users/Steve/Documents/Codex/2026-10-16/referenced-chatgpt-conversation-this-is-an/outputs/Open_XSI_Project-setup. Both README and AGENTS were inspected. Permanent instructions point through 0.441; the October 30 Codex workspace also contains an unfinalized 0.442 working copy with native fixtures and tests. This release preserves and continues that newer source. Softimage 2015 SP2 executable and offline guide paths were verified against the retained reference inventory. No native installation or user application was modified.

## Evidence and limits

The validation receipt lists fresh runs against this source. The 46 native checks replay previously collected Softimage 2015 SP2 fixtures; no fresh native worker or side-by-side native UI review was performed. New validation/preservation rules are conservative Blender implementation policies, not native editor semantics. Screenshot inspection covers the replacement editor only. Automated desktop tests use actual simulated events and self-close their owned Blender process.

The original axis parameter/geometry defaults, native fixture provenance and four retained menu routes remain. No new native route is claimed. Exact native knot/history, delete-inputs, generated UVs, broad menu/editor conversion, renderer gaps, .scn support, Product Help and Blender 5.3 remain unresolved/deferred. The menu audit still has zero fully native-certified routes.

Small/nonfinite/collapsed input rejection is intentionally conservative. A determinant magnitude below 1e-12 pauses source evaluation. Existing shapes, normals, metadata and other protected authored data are not automatically frozen or discarded. Restore the source or deliberately create a fresh result to resume. Source Edit mode pauses updates until Object mode. Retained-source pointer reconstruction after deleting that source is not automatic.

Run Blender with --background --factory-startup --python test_axis_safety_443.py for the new data/recovery fixtures, and --factory-startup --enable-event-simulate --python test_axis_desktop_443.py for the new desktop interactions. Test receipts retain their originating suite version in filenames; the top-level 0.443 receipt identifies which were freshly rerun. Profiles, caches and scratch scene files are excluded from the archive.
