# OpenXSI Blender 0.474 - borderless revert and preset icons

Steve requested removing the black button outlines from the Sphere revert and
preset/file-defaults icons. The outlines are removed for only those two icons.
Their shaded vector shapes, hover descriptions and existing actions are kept.
Other toolbar button borders are unchanged. Launch with Launch-OpenXSI.cmd.

A self-closing desktop preview passed five checks for the background/dropdown
rendering and both hover labels/clearing. Default and hover screenshots were
inspected at actual size. The earlier 52-check functional suite and native
radius evidence remain inherited from 0.473/0.472; they were not rerun for this
cosmetic border removal. No numerical or scene behavior changed. Earlier builds
and their archive hashes are preserved. Exact overall native appearance remains
uncertified. Product Help remains deferred.

Preview: validation/sphere-global-471/sphere-default.png.
Reproduce: preview_toolbar.py using tools/run_owned_blender_test.py.
