# OpenXSI Blender 0.452

Run **Launch-OpenXSI.cmd** with Blender 5.2 installed at the path in the launcher. This source release continues 0.451 with 30 commands in one build.

## Viewports (16)

Open **Layout and Navigation** from the window icon in a viewport header.

- Four arrangements assign views to the existing A–D grid: Top/Camera/Front/Right, Top/Bottom/Front/Right, Bottom/Perspective/Back/Left, and four freely navigable perspectives.
- Match center, distance, orientation, or display mode across views. Center, distance, and orientation synchronization leave camera views alone.
- Frame all or frame selection across free views.
- Maximize or restore A, B, C, or D. Use Ctrl+Alt+1 through Ctrl+Alt+4 in a viewport.
- Toggle perspective/orthographic projection in a free view or refit a camera border without moving the camera.

The arrangements reuse the existing four splits. They require four viewport panes and preserve the workflow strip and bottom controls.

## Animation Editor (8)

Open **View → Time Tools**. Frame visible key times or visible values independently. Jump to the first, previous, next, or last visible key. Alt+Home, Alt+Left, Alt+Right, and Alt+End invoke those four jumps. Set a playback preview range from selected keys on visible channels or clear it. Preview ranges use whole frames enclosing the selected times.

## Sphere Property Editor (6)

Open the animation toolbar menu. Step back or forward one frame, jump to playback start or end, set a preview range from the sphere geometry channels, or clear the preview range. Playback jumps use the preview endpoints while preview is enabled. Sphere ranges exclude object transforms and other animated properties.

## Verification

Blender 5.2.0 LTS passed 30 command checks in a self-closing desktop session. The test executed the viewport and sphere operators and Animation Editor command handlers. It checked fractional time jumps, hidden-channel exclusion, camera-transform preservation, and all four maximize/restore paths. The sphere persistence suite passed 18 checks and the curve suite passed 16. The curve test saved and reopened despite a thumbnail write error. Blender also emitted a theme-field warning and shutdown diagnostics.

The automated test is **test_interface_452.py**. The new menus and physical shortcuts were not exercised by clicking or typing, and this release was not compared with a live Softimage 2015 SP2 session. 0.451's native coverage records are retained as historical evidence.
