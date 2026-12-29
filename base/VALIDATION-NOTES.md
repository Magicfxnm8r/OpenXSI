# Reproducing the workbench checks

Run Validate-Workbench.ps1 for cumulative command fixtures, behavior/rejection tests, replayed native fixture comparisons, workflow-state checks and a fresh coverage audit. Add -Desktop to open one disposable build window, test the newest menu/dialog and close it. The project’s existing Validate-Modeling.ps1 covers inherited modeling functionality; audit_workbench.py is the current native/supplemental coverage ledger.

The series runner uses test_build50.py. In 0.285 that runner additionally opens a disposable Undo/Redo test window after the background checks. Test scripts isolate configuration and temporary files under profile/. No user session or project is loaded. Generated profiles and recovery files are excluded from release archives.

Curve sampling is approximate: poly and Bezier sources are sampled from their control-spline definitions; NURBS sampling uses Blender’s evaluated wire. General curve-modifier stack behavior is not established. Generated outputs have static geometry and do not maintain native construction history. Use source curve copies if their modified evaluated appearance is required.

Some Blender test exits emit a small “Not freed memory blocks” diagnostic. Such an exit is recorded in the log; it is not a geometry or test assertion failure, and each owned process exits. Desktop checks, numerical geometry assertions, native comparisons and manual review are reported separately.
