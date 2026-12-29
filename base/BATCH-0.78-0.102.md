# Open XSI - Blender: 25 menu updates (0.78–0.102)

Completed on Blender 5.2.0 LTS. Native reference: Autodesk Softimage 2015 SP2. These are 25 focused menu corrections and usability updates, not 25 major modeling/ICE capabilities.

| Build | Update |
|---|---|
| 0.78 | Clean reference command labels |
| 0.79 | Clean unavailable camera labels |
| 0.80 | Disable unresolved native submenus |
| 0.81 | Clean viewport-toggle labels |
| 0.82 | Guard stale command dispatch |
| 0.83 | Constrain popup width to the window |
| 0.84 | Elide oversized menu labels |
| 0.85 | Reject clipped row hit targets |
| 0.86 | Cancel popups after window resize |
| 0.87 | Show popup overflow indicators |
| 0.88 | Home and End menu navigation |
| 0.89 | Page Up and Page Down menu navigation |
| 0.90 | Incremental menu typeahead |
| 0.91 | Up Arrow initially selects last command |
| 0.92 | Reveal submenu keyboard focus |
| 0.93 | Keep Left Arrow at root stationary |
| 0.94 | Dim unavailable cascade arrows |
| 0.95 | Draw checkmarks as scalable geometry |
| 0.96 | Add restrained popup shadow |
| 0.97 | Keep flipped submenus inside the window |
| 0.98 | Dismiss workflow selector on outside press |
| 0.99 | Cancel workflow selector on deactivation |
| 0.100 | Workflow selector Home and End |
| 0.101 | Workflow selector letter navigation |
| 0.102 | Workflow wheel navigation, plain popup rows and label-margin correction |

Validation:

- All 25 versioned source archives, checksums and desktop checks verified; final menu suite: 381 assertions.
- 18 desktop checks also opened a real polygon-modification popup and checked its bounds. Each desktop check exited automatically. The other checks verified workspace startup.
- Combined preflight modeling and nine sphere/component/animation/Geometry Nodes/save-reopen checks passed. Final regression logs record the checks repeated against the released working source.
- Every inventoried file in the original Blender 0.71 folder and all five prior 0.73–0.77 archives remain unchanged. Standalone development was not modified.

Final manual review:

- Compared native Softimage Edit, workflow selector and camera menus without invoking scene commands.
- Final visual pass found boxed Blender camera-menu rows. After correction, directly confirmed plain rows and unchanged concise disabled labels.
- Workflow selector retains six ordered colored entries; End focused Hair, the I key focused ICE, and Escape dismissed the selector without applying a workflow change.
- Inspected custom Primitive popup shadow and dimmed unavailable cascade arrows. A longest-label elision exposed a two-pixel padding mismatch; the final margin adjustment received automated checks, not another manual visual pass.
- Prefix search, paging, mouse-wheel transitions, clipping, resize cancellation and scale bounds are covered by automated controller checks; no full native keyboard or DPI parity claim is made.
- The disposable review window saved its factory scene to menu25-review-session.blend and closed automatically. No manual scene objects were created. Softimage reference work remains open and preserved.

Limits:

Native observations are recorded in observations/2026-10-30-blender-menu-25.md. Font metrics, RGB values, complete icon coverage, dynamic Undo/Repeat labels and full shortcut parity remain unfinished. Native viewport Undo/Redo, tear-off menus and many catalog commands are still unavailable. Prefix search, paging and workflow wheel/letter controls are tested usability additions; their exact native equivalents were not measured. Analytic scale tests are not full DPI visual validation. Geometry Nodes does not provide ICE compound/file compatibility. The inherited nonfatal ThemeDopeSheet.interpolation_line theme warning remains.

Launch the working build with blender/open-xsi-blender/Launch-Open-XSI-Blender.cmd. Versioned ZIPs and validation reports are under releases/open-xsi-blender-0.<version>-2026-10-30. Earlier builds are preserved and test windows are closed after review. Product Help remains deferred.
