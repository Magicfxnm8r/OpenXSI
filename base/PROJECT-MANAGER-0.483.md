# OpenXSI 0.483 - Project Manager

Run Open-Project-Manager.cmd to start OpenXSI with its project browser open.
File > Project Manager... opens it in the normal workspace. Root launchers
Launch-OpenXSI.cmd and Review-Render6x-Passes.cmd now target0.483 as well.
Close an older build before launching this one. Blender5.3.0 remains the runtime.

The browser follows the supplied layout: project list, project controls,
scene list and scene controls. It imports installed native user/factory lists
read-only on first setup, retaining unavailable paths as Invalid entries and
their U/F origins. The active and default projects are separate: selecting a
row browses its scenes; Set Active Project changes the current project; Set as
Default changes the next startup project and pins it first. Sorting offers
(none), Name and Origin. The active project also appears in the wide header.

New Project creates the twenty folders observed in the existing AI-300 project
and an OpenXSI-owned system marker. Add Project accepts an existing Scenes root.
Scan Disk searches the chosen folder up to8 levels/10000 visited directories,
pruning found projects and recovery folders. It recognizes native Scenes/system
projects and the earlier four-folder OpenXSI layout. A reported scan limit means
the search is partial. Remove from List and Clear List only remove list entries.
Import List merges native .xsiprojects path,label records or OpenXSI JSON;
Export List writes either format. Missing projects survive list import. Native
$XSI_HOME factory paths resolve to the installed reference path. Common ASCII
native list syntax is verified from installed files; Unicode text export/native
Softimage re-import is not certified. JSON supports Unicode and retains origin
metadata. Text export rejects comma/newline labels instead of writing ambiguous
records. Workgroup auto-discovery, auto-import/export preferences and native
startup -projlist handling are not implemented.

Scene lists include .scn and .blend files. Single-click selects; double-click or
Open Scene opens the selection. New Scene creates an Untitled host scene with
the OpenXSI camera and no factory cube, and uses the selected project. Save Scene
As... and File > Save As... start in the active project's Scenes directory.
File > Save keeps an existing file location; an untitled scene opens Save As in
the active project. Native host file-open/new-scene confirmation protects dirty
work. Explicit cancellation of every dirty-file prompt is not separately tested.
Loading a scene in a known Scenes folder, or a converted scene with its original
Softimage source path, adopts that project into OpenXSI's list and activates it.
This is an explicit OpenXSI auto-add policy, not a recovered preference system.

Delete Project rejects active/default projects, projects owning the current
file, drive roots, the registry owner and parents of other registered projects.
Delete Scene rejects the current file and paths outside that project's Scenes.
Both ask for confirmation and move data into .OpenXSI-Trash, rather than native
permanent deletion. Scene deletion also moves a .scntoc sidecar. Recovery paths
are reported: move the directory/files back to their original names/locations,
then Add Project if necessary. Project moves roll back on registry commit failure.
This recoverable deletion is an intentional difference from native behavior.

OpenXSI's registry is G:/Open_XSI_Project/user-data/projects.json for this project
installation, shared across builds. Other source installations use their host
configuration directory. OPENXSI_PROJECT_REGISTRY can override it for isolated
tests. Existing0.482 OpenXSI state is migrated if available; native project-list
files and installations are never edited. Close and Cancel both dismiss the
manager; list actions commit when clicked rather than being undone by Cancel.
Help opens the installed native Project Manager reference when available.

Native .scn opening delegates to the existing owned conversion bridge. This
release does not add native .scn writing or improve shader/rig/animation import,
and fresh native scene conversion was not rerun. New project folders are valid
OpenXSI projects, not certified native Softimage projects: the system marker is
OpenXSI JSON, not a generated Autodesk system file. Available Scenes is the host
validity criterion, retaining compatibility with earlier four-folder projects;
this differs from native system-metadata validation. Host dialog chrome/icons,
extra Open/Save buttons, Close/Cancel footer and exact native spacing remain
different. No full native visual or behavioral certification is claimed.

Validation: backend filesystem/list tests cover creation, path guards, duplicate
handling, native/JSON import-export, invalid input atomicity, scanning, deletion
guards, recoverable scene/TOC moves and failure rollback. Automated desktop tests
cover browser population, sorting, active/default independence, list operations,
scene selection/opening, the real Save As browser and preservation of OpenXSI's
layout. Direct scene-row operator tests check single selection and two-activation
dispatch; actual blend opening is checked separately. Virtual mouse and Windows
message experiments did not establish popup mouse interaction. The separate
Computer Use helper failed to start (app-server program not found), so actual
mouse/double-click interaction remains unverified. Use Open Scene if needed. The native SCN dispatch test intercepts its entry
point so it does not send a fake fixture to Softimage. A separate actual new-scene
test verifies Untitled/no-cube/camera defaults. Read-only native list tests find
render_6x_fixed.scn after adding AI-300 and verify both native list hashes. The
self-closing launcher displays30 native project entries and119 BIONIC_BURNER
scene rows in this installation. Registration/unregister and main-menu suites pass.
See validation/summary.json for exact counts and process receipts. Desktop and
documentation checks are distinct from fresh native runtime comparisons.

Reproduce backend checks with the bundled Blender Python test_project_store.py.
Use Blender --background --factory-startup --python-exit-code1 --python followed
by test_project_new_scene.py or test_native_project_lists.py. Desktop tests need
--factory-startup --enable-event-simulate --python test_project_manager_desktop.py;
the script uses disposable projects/registry and closes its own process. The
manual mouse check remains pending; no synthetic mouse result certifies it.
Open-Project-Manager.cmd --self-check checks the real startup/browser and closes.
Native list tests/reference paths are installation-specific. The source archive
excludes profiles, caches, generated blends and disposable test-project folders.
Previous0.482 archive/review and original render_6x_fixed scene hashes are unchanged.
The native-list probe verified unchanged source hashes within its read-only test.
The user-list hash differs between that probe and packaging reads; the cause is
unverified. No OpenXSI project-manager code writes that file, and no restoration
or overwrite was attempted. The factory list hash matches. OpenXSI retains its
separate list snapshot, rather than resynchronizing over user list changes. All earlier release sources are preserved.
