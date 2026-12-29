# OpenXSI 0.434 — Create > Model popup

Create > Model now shows only New Model, a separator, New Referenced Model and New Empty Referenced Model, matching Steve's screenshot. The supplemental OpenXSI Modeling Tools branch is no longer appended to this popup. Its implementation and callable commands are retained; no new menu location was added. Both the left toolbar and main Model menu use the same corrected catalog.

The retained native menu catalog already had the requested three entries. The modeling-workbench installer was adding the extra branch at runtime; that append is removed. The three existing command bindings are unchanged. Their Blender collection/reference behavior and .blend counterparts remain as previously documented; this change does not add native .emdl or .scn support.

An owned self-closing Blender 5.2 worker opened the actual popup, captured it and recorded its displayed entries and existing bindings. The capture was inspected against Steve's screenshot: the three labels, order and separator match; the shared tear-off header remains. No fresh live Softimage comparison or full native command-behavior certification is claimed. The prior Text, font, selection and quit fixes are unchanged. Earlier 0.433 files are hash-preserved.

Extract and run Launch-OpenXSI.cmd.
