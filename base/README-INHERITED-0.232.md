# Current batch: 0.232

See [BATCH30-RELEASE-NOTES.md](BATCH30-RELEASE-NOTES.md) for 30 new actions and verification. The material below documents inherited features.

# Open XSI - Blender 0.232

Resumed Blender branch. Start with START-HERE.md and Launch-Open-XSI-Blender.cmd. The history below belongs to the preserved predecessor.

# 0.71 - Retime markers and persistent key-axis locks

Added the marker-based Retime Keys tool: double-click to add/remove snapped markers, drag the thick middle to retime animation, drag the thin ends to reposition guides, Shift-drag for fractional marker positions, select multiple markers, lock spans, toggle ripple, and insert a key at a marker. Right-click markers/spans for their commands. Ctrl+Left/Right moves selected guides without changing animation. Undo/redo restores animation and marker positions. Marker snapping and clear-on-exit are configurable in the current Preferences popup.

Added Keys > Lock in X (Time), Lock in Y (Value), and Unlock All Keys, with the documented green/blue/dark-green key indicators. Locks survive saving/reopening, participate in local undo and clipboard operations, and hold during numeric edits, mouse transforms and HLE changes. Time-locked keys become stationary retiming anchors. Constrained FRAW2 export is explicitly rejected until its flags are mapped rather than silently dropping locks.

Data/controller tests passed for retiming, ripple, non-ripple boundaries, locked-key anchors, span insertion/deletion, guide-only movement, undo/redo and key locks, including save/reopen and clipboard. Live mouse checks confirmed marker dragging changes the sphere in viewports and undo restores the animation and marker position. Final minor preference/marker-edge/render changes were syntax and controller checked after the live pass.

Exact Softimage parity remains unfinished; see ANIMATION-EDITOR-STATUS.md. Previous builds remain intact.

# 0.70 - Animation Editor behavior and layout checkpoint

Added live HLE sculpt editing, relative/offset/scaling modes, region scaling and ripple, Dopesheet timing edits, data-block/shape-key channels, and saved editor-state recovery. Added curve processing, tangent angle/length inputs, corrected selection/navigation shortcuts and key tools, shape-preserving insertion, and curve-buffer swapping. Toolbar wrapping and popup spacing were aligned more closely with the Softimage reference.

Seven automated suites passed. Live checks verified HLE updating the sphere, Dopesheet dragging/undo, scene reopen and revised toolbar layout. Final compact popup changes still need live comparison.

Exact parity remains unfinished. See ANIMATION-EDITOR-STATUS.md. Earlier releases are preserved; product Help remains deferred.

# 0.69 - Reference-aligned Fcurve Editor layout

Reordered the first toolbar to match the supplied side-by-side reference: Explorer, inspector lock/recycle, Editor, menus, key navigation, Frame/Value, offset mode, then four tangent vector fields. Tangent fields show left value/time and right value/time; left time is displayed as a positive handle length. Rounded numeric fields and beveled buttons replace the sharp boxes. Added function-backed selection tool buttons before the curve tools, rounded curve icons and square hierarchy expansion controls in the Explorer, denser ruler intervals and minor frame ticks.

The offset dropdown now selects absolute offset, relative offset or scaling input. Rectangle and pan modes have toolbar buttons, with the existing scaling pivot tool retained. Channel isolation now clears key selections on hidden channels to prevent unintended edits. No animation values are changed to force the two screenshots' different curves to coincide.

The revised toolbar, fields, explorer and ruler were visually verified in the running application. Existing extended data tests passed. Final small key/recycle icon and channel-selection changes were syntax checked after the live verification. Complete Softimage parity is not claimed: HLE/ripple/region tools, other editor views, all Explorer filters and exact icon/interaction fidelity remain unfinished. The HLE label remains visibly disabled rather than simulating unsupported behavior.

# 0.68 - Dedicated editor details and curve operations

Expanded the dedicated editor using the supplied offline Fcurve documentation. Added multiple-object selection tracking and inspector lock, numeric left/right tangent-vector fields, Sx/Sy scaling fields, relative numeric input (suffix +, -, *, /), curve selection by clicking its graph, tangent-priority selection, frame snapping, nearest-frame command, curve mute/lock, constant/linear/cyclic/offset-cyclic extrapolation, and local undo for those curve properties. Added stored curve snapshots for comparison, pivot scaling (B, click pivot, then drag; V/Escape returns to moving), and grouped handle dragging that preserves aligned slopes, with Shift angle-only and Ctrl length-only constraints.

Replaced letter toolbar placeholders with vector glyphs, added checked/disabled menu states, and exposed track/snap/mute/lock controls. Tangents appear for selected keys by default. Wheel/pan/ruler scrubbing and existing real-time scene evaluation remain.

File Open/Save now supports the documented continuous standard .fraw2 subset. Time and tangent-time vectors convert between scene frames and seconds using scene frame rate. Save writes visible curves; Open replaces the active curve with the first curve in the file, matching the guide's mapping behavior. Imported discontinuous/raw keys, unsupported key constraint locks and out-of-range data are rejected before modifying animation. Export rejects easing types beyond Constant/Linear/Spline. File interchange has passed internal round-trip tests, but loading the exported files in Softimage has not been verified.

Automated tests passed for existing curve operations, relative/scaled input, numeric tangents, curve-state undo, .fraw2 sampled shape round-trip and file operators, malformed-file rejection, multi-object tracking and inspector lock. A running GUI verified the revised icon toolbar and tangent/scale fields. Later additions (snapshots, pivot scaling, multi-object tree and constrained handle dragging) passed data/syntax checks but need broader mouse testing.

Full parity remains incomplete: HLE/ripple editing, all Explorer filters, data-block/shape animation, region retiming, dopesheet/expression views, old .fraw files, advanced key constraint types, and exact toolbar artwork/hotkey parity remain unfinished. Product Help remains deferred.

# 0.67 - Dedicated Animation Editor, first implementation

Replaces the native Graph Editor skin with a dedicated GPU-drawn editor and input controller in an independent Blender window. Blender continues to own the F-curves and scene evaluation. There are no native Graph Editor channels, Action/group rows, native ruler overlays, or blue channel highlights in this editor. The existing Animation Editor entry point opens the new editor; Drivers remains Blender's editor.

Implemented together: two toolbar rows, compact custom menus, simple object-to-parameter explorer, gray canvas, dotted grid, thin white curves, bottom frame ruler, thin red playhead, selected-key numeric Frame/Value fields, key and rectangle selection, key dragging, tangent display/dragging, zoom around cursor, middle-button pan, ruler scrubbing, Constant/Linear/Spline, automatic/aligned/vector/free slopes, flatten slopes, key insert/delete, copy/paste, previous/next key, framing, and editor-local undo/redo. Locked F-curves are protected by edit commands. Numeric fields offset selected keys relative to the active key. Existing object animation updates in modeling viewports immediately. Changes create Blender undo checkpoints for file-dirty tracking while local undo avoids undoing object creation.

Visual checks in the running editor verified the object/parameter explorer, menus, grid, rulers and curve, changing spline to linear through the custom menu, reversing that with the toolbar Undo, and typing a new Value that changed the sphere in the viewports. Automated tests passed for coordinate mapping, interpolation, actual sphere mesh evaluation, local undo/redo, clipboard, key insertion/deletion, navigation, curve locks and unregister cleanup. Minor final additions (right-click Keys menu, native undo checkpoints, delayed window caption) were syntax/data checked after the live run.

This is the dedicated editor foundation, not complete Softimage parity. Only the inspected object's object-action F-curves are currently listed. Selection tracking across objects, all Explorer filters, shape/data-block animation, dopesheet/expression views, advanced retiming/curve processing, exact icon artwork, slope numeric fields, scrollbars and complete Softimage hotkey parity remain unfinished. Help documentation remains deferred. Large scenes, high-DPI scaling and all tangent modes need broader UI testing. Earlier versions are preserved.

# 0.66 - Readable neutral animation channel list

Replaced blue/dark-blue channel colors with gray backgrounds, light-gray selected rows and near-black text using Blender 5.2's shared regions.channels and common.anim theme settings. Theme originals are retained and restored on add-on unregister. Shared animation colors also affect other animation editors in this isolated profile while the addon is active. Channels expand automatically when opening the animation editor, exposing the actual parameter curves.

Live GUI verification confirmed the gray channel list and expanded Radius channel. Configuration/animation tests passed. Remaining parity gaps include Blender's extra action/group hierarchy, native channel icons, search bar, toolbar detail and some native overlays. This is not a complete Softimage Animation Editor reproduction.

# 0.65 - Dedicated Fcurve toolbars and dotted curve canvas

Replaced the clipped multi-row native header with a dedicated upper Properties Tool area and two visible rows. Menus and compact icon controls dispatch to the adjacent Graph Editor via context override. Native graph header is hidden. Stock Tool panels are suppressed only in tagged animation windows; normal editors retain their UI.

A graph drawing layer uses native evaluated F-curves to draw a thin white curve on a clean gray surface, a dotted grid and lower frame ticks/labels. Native data, evaluation, key picking and transform operators remain authoritative. Tangent handles start hidden and draw when enabled on selected keys. Native overlays such as value labels, scrollbars and the current-frame marker remain; this is not exact Softimage parity. Native selection/transform overlays and dense multi-curve performance still need broader testing. Channel hierarchy and specialized Softimage tools remain different.

Live GUI checks verified the visible two-row toolbar, dotted canvas, white curve and Curves popup opening from the toolbar. Configuration and existing animation tests passed. Duplicate custom value/current-frame labels seen in the GUI were removed afterward; that final small drawing change passed syntax/configuration checks. This release is progress toward the requested match, not a claim of completion.

# 0.64 - Softimage-style Fcurve Editor presentation

Read the supplied offline HTML guide's Fcurve Editor overview. Animation Editor now opens a tagged native Graph Editor with gray backdrop and grid, white curves/keys, channel list visible, sidebar/cursor/markers hidden initially, normalization off and real-time evaluation on. View frames the inspected object's animation automatically.

Custom compact two-row header provides File/Edit/View/Select/Curves/Keys, selected key Frame/Value fields, Constant/Linear/Spline interpolation, Auto/Aligned/Vector/Free handles, insert/delete keys, Frame All/Selection and channel/sidebar toggles. Commands use native Blender operators and retain normal native keyboard/mouse editing. Existing untagged graph editors keep their stock header. Graph theme and curve color settings are restored when the addon unregisters.

This is not an exact reproduction of the Softimage editor: native channel hierarchy, grid line style, time ruler, icon shapes, tangent semantics and unsupported Softimage-only operations remain different. File saves the scene rather than exporting Softimage curve files. Configuration tests passed for white curves, sidebar state, live evaluation and existing animation commands. Syntax checks passed. Final two-row header appearance and interactive controls have not been visually verified in this release.

# 0.63 - Geometry groups and matching subdivision slider ranges

Removed Smooth Shading from the sphere properties UI while preserving existing object/preset shading values. Subdivision Rule now shares a row with Use Loop for Triangles. The latter is disabled and explicitly described as unsupported; no Blender option is substituted for Loop subdivision. Subdivisions and Extent (Angles) now have thin native group-box outlines around their controls and labels. Native group titles sit inside the border rather than interrupting the top border exactly as in Softimage.

Both U and V sliders have identical soft bounds 3..32, so equal displayed values have equal fill positions. Hard topology limits remain U>=3 and V>=2; V=2 can still be typed. Values up to 512 remain supported. Existing navigation, value revert and animation tests passed; syntax checks passed. Final appearance has not been visually verified in this release.

# 0.62 - Inspector navigation, value revert and neutral key indicator

The top key button is neutral gray when unanimated. Parameter squares remain pale green as shown in the reference. The inspection arrows now navigate property editors instead of tabs: Right/Up opens Scene Root; Left returns to the sphere. Scene Root exposes the actual Blender scene name and a disabled Referenced Model placeholder (no XSI referenced model equivalent implemented). Navigation is currently limited to these two supported editors; property tabs remain separate.

The curved-arrow button now reverts inspector parameter edits using a local history instead of Blender global Undo, so reverting values does not remove the created sphere. Consecutive slider updates on the same parameter within 0.4 seconds are grouped. History retains up to 100 snapshots and includes geometry settings, name and subdivision rule. This value history does not undo animation key insertion/deletion; those remain animation commands.

Automated tests passed for Scene Root/back navigation and reversing U and radius edits in order while retaining the created object. Syntax checks passed. The final popup appearance was not visually verified in this release.

# 0.61 - Flat inspector sections and extended toolbar

Sphere inspector section boxes now use a solid light gray with gradients disabled; temporary theme changes restore when inspectors close. Added section navigation (Up expands all, Back/Forward switch the three sections), Blender Undo, and JSON preset load/save. Help is a disabled placeholder while documentation is deferred. Navigation currently operates on sections, not Softimage inspection history. Presets validate geometry ranges before applying and preserve the inspected object's name; subdivision rule is included. Spline/animation behavior is unchanged.

Automated checks passed for section navigation, preset round-trip and live geometry updates, flat box theme state and restoration. Flat section appearance was verified in a running GUI. Toolbar grouping was subsequently adjusted to separate key controls on the left from inspection controls on the right and syntax checked. Help documentation is intentionally not created in this release.

# 0.60 - Restore floating editor ordering and expose the exit confirmation

Reverts the 0.59 removal of native window ownership: sphere properties again stay above the main interface during ordinary work. On Windows, the main window close request now dismisses OpenXSI sphere inspectors through Blender's window-close operator before forwarding the original native close request. Their live object and animation edits are retained. Blender continues to handle Save, Don't Save and Cancel itself. Cancel leaves the inspectors closed; reopen them from the scene explorer when continuing work.

A native close hook is installed only on the owner of the exact newly created sphere editor and restored on add-on unregister. No save/discard decision is automated. Live GUI verification: keyed a sphere parameter, clicked the main titlebar X with the inspector open, observed the unobstructed save prompt, then clicked Cancel and confirmed the scene and timeline key remained present.

# 0.59 - Floating editor no longer forced over the quit prompt

The exact newly created sphere properties window is detached from its native Windows owner. This removes the Windows rule that kept the editor and its menus above the main window, where Blender draws its save-on-exit confirmation. The editor remains an independent Blender window with live updates. As an independent window it can also remain visible when the main window is minimized.

Targeted API tests passed: only the single newly created top-level editor is detached; child controls and ambiguous window sets are untouched. Python syntax checks passed. The complete close/save/cancel interaction has not been visually verified in this release.

# 0.58 - Top keyframe button context menu

Right-click the key button beside the previous/next arrows for Animation Editor, Remove Key, Remove Animation, First Key, Last Key, Autokey, Constant, Linear and Spline, with separators and checkmarks following the supplied reference. First/last navigation disables at the matching endpoint. Removal and interpolation target the inspected sphere geometry channels and respect locked curves. Spline uses Blender Bezier interpolation. The interpolation choice also applies to newly inserted keys. Autokey uses the scene autokey toggle and inserts keys immediately when an unlocked sphere parameter changes. Individual parameter right-click menus remain separate.

Automated tests passed for menu actions, interpolation of existing/new keys, automatic key insertion, removal, navigation and locks. Native Blender context-menu additions may still appear. The popup appearance has not been visually verified in a running window.

# 0.57 - Compact keyframe indicator and navigation strip

The sphere properties window now uses a compact colored key button followed by small previous/next triangle buttons, arranged like the supplied Softimage reference. The key button reflects parameter animation state (muted red at a key, green between keys, yellow for unkeyed edits) and sets keys for all unlocked sphere parameters at the current frame. Individual parameter indicators remain available for keying one parameter. Navigation follows the inspected object's keys and updates the live geometry.

Automated checks passed for keying all unlocked parameters, previous/next navigation, context actions and locks. The icon arrangement was checked in source; this release has not been visually verified in a running window.

# 0.56 - Hold Space to select objects

Hold Space and click an object in a modeling viewport to select it. Space no longer starts timeline playback. Shift-click adds to the selection and Ctrl-click toggles it while Space is held. Releasing Space restores the previous transform tool; losing window focus also restores it. Playback remains available from the timeline controls, and Ctrl+Space remains available for maximizing the viewport.

Original conflicting shortcuts are restored when the add-on is disabled. Tests passed for shortcut restoration, temporary tool switching, focus loss, and native object picking in a running viewport without starting playback.

# 0.55 — Softer keyed red, key navigation and parameter context menu

Changed keyed indicator fill to a muted salmon red closer to the supplied Softimage reference. Added previous/next key buttons above the three tabs. These navigate keys across the inspected object's action channels, updating geometry and fields through the existing frame handler.

Right-click any sphere parameter box to access Set Key, Remove Key, Copy/Paste Animation, Remove Animation, Go To Key (previous/next/first/last), Animation Editor, Expression Editor (Blender Drivers), and Locks. Context actions target the clicked parameter. Copy/paste retains key times, values, interpolation, easing and handles, replacing the target parameter curve. Locks disable its fields and direct keying and lock its F-curves. Native Blender context-menu entries may also appear and long menus scroll within the window.

XSI-only expressions/operators, layer animation, parameter linking/connection editor and tags are visibly disabled; the Drivers editor is explicitly labeled as the Blender equivalent. Unmark All Parameters is disabled when none are marked. This is not a full XSI animation system.

Visually verified the muted indicator, navigation toolbar, next-key movement with geometry updates and right-click menu activation. Automated tests passed for set/remove keys, copy/paste/remove animation, previous/next/first/last navigation, locking/unlocking and the existing live geometry/indicator workflow. Final compact/flat context-menu styling was syntax checked.

# 0.54 — Animation indicator colors and curve symbols

Sphere parameter indicators now query the actual action channels and current frame. A small plain green square indicates an unanimated parameter. A larger red square with a curve symbol indicates a key at the current frame. Between keys, an animated parameter has a larger green square with the same curve symbol. An unkeyed edit takes priority and appears yellow until the value is keyed or the timeline changes.

Clicking an indicator still sets a real key immediately. Timeline scrubbing refreshes the indicator from the stored keys; no Apply is required. Existing live geometry and floating-window behavior is retained.

Automated tests cover unanimated, keyed-at-current-frame, animated-between-keys and dirty states, plus the complete immediate creation/live editing/keying/scrubbing workflow. The green animated and red keyed curve indicators were visually checked.

# 0.53 — Immediate sphere creation, live geometry and direct keying

Choosing Polygon Mesh > Sphere immediately creates a default sphere (radius 4, U/V 8/8) and opens its independent properties window. Radius, subdivisions, angles, smooth shading and name changes update the existing object immediately. There is no Apply button. Closing the window preserves the object and current valid changes.

Click a green parameter square to set a key immediately at the current timeline frame. After a parameter is animated, editing its value turns its square yellow, meaning that value has not been keyed. Click the yellow square to key the edited value and return it to green. Editing alone does not overwrite existing keys. Scrubbing evaluates the geometry and refreshes all open sphere editors to the current frame, clearing unkeyed edits. Initial unanimated squares remain green; clicking them creates their first key. Keys are retained as native Blender action channels.

Controls are disabled if the object is in Edit mode, missing or its generated geometry was manually changed. The original geometry protection remains. The legacy Apply operator is retained internally for compatibility, but is absent from the editor UI.

Validation: visually verified immediate 8/8 sphere creation with the floating window open and no Apply. Automated end-to-end checks exercised the real invoke logic with window creation mocked for background execution, live radius and subdivision changes, direct key insertion, green/yellow/green state, animated mesh evaluation and editor synchronization at frames 1, 5 and 10. Existing sphere geometry and animation regressions also pass. Final horizontal-tab layout correction was syntax checked.

# 0.52 — Independent Sphere Properties window

Sphere creation and Scene/Geometry editing now open a separate native OS window containing only the sphere property controls. Its title bar can move independently of the main interface. The main four-view layout is preserved. Apply creates or updates the sphere and commits requested keys, keeping the window open. Close (or the window X) discards unapplied values while leaving previously applied geometry intact.

Each parameter row now has a separate numeric entry and a native horizontal drag slider to its right. These edit the same property; Blender also displays the current number inside the slider. U/V sliders use a more useful soft range through 32, while typed subdivisions can still reach 512. Sphere/Polygon Mesh/Geometry tabs, collapsible sections and green key buttons are retained. Key requests commit with Apply rather than OK.

The window uses Blender's native Duplicate Area into New Window API. On Windows, only the newly created process-owned window is sized to a compact initial rectangle. The native caption may read Properties. Native title-bar/frame styling differs from XSI. Numeric theme changes are restored after the last sphere editor closes.

Verified: new native properties window, independent movement with the main window stationary, Apply creating geometry while keeping the window open, and closing without losing the sphere. Native slider layout visually checked; automated drag did not produce a confirmed value change. Automated tests passed for repeated Apply updating the same object, stored defaults, changed radius/subdivisions, key commit, animated geometry and cleanup. The final shorter initial window height was syntax checked.

# 0.51 — Sphere property tabs and animation controls

The Sphere editor now has Sphere, Polygon Mesh and Geometry tabs, with matching independently collapsible sections. Clicking a tab opens its matching section. Fields use separate labels and lighter numeric sliders. Creation still waits for OK, with radius 4 and U/V 8/8 defaults.

Small light green buttons beside Radius, U, V and all angular limits queue a keyframe for that parameter. Click a square to select it (yellow), then OK to commit the value and key at the current frame. Click again before OK to clear that request; Cancel discards requests. They do not delete previously stored keys, and green indicates no key request in this dialog rather than a complete animation-state indicator.

Sphere parameter keys are real Blender action channels in the Sphere Geometry group. A persistent frame-change handler regenerates parametric geometry when animated values change, including subdivision counts. Geometry manually edited outside the generator remains protected. The handler is available while OpenXSI is enabled and is removed on unregister. Generated UVs are rebuilt along with topology.

Polygon Mesh contains Smooth Shading and a Subdivision Rule setting. The latter is stored on the object and applies to existing Blender Subdivision Surface modifiers; it does not add a modifier or subdivide the base mesh. XSI's Loop-for-Triangles option and standalone floating-window chrome are not emulated.

Visual checks: tabs, collapse/reopen behavior, labeled sliders, green squares, queued-key feedback. Automated checks: 8/8 topology, parameter rebuilds, key creation, radius evaluation at frames 1/5/10, animated U topology changes, temporary theme restoration and handler cleanup. Final compact width/row-height adjustment was syntax checked.

# 0.50 — Editable sphere parameters

Model > Get > Primitive > Polygon Mesh > Sphere now opens a parameter dialog before creation. Defaults: Radius 4, U subdivisions 8, V subdivisions 8. Set name, radius, subdivision counts, U/V angular extents and smooth shading, then confirm with OK. Cancel creates nothing.

To edit a sphere created with this release: Scene > Sphere > Polygon Mesh > Geometry > Sphere. Click the final Sphere data entry to reopen its saved parameters. Click OK to rebuild. Existing object transforms and material slots are retained; generated mesh UVs are regenerated. The parameters are stored in the blend file. Spheres from older releases have no generator parameters and remain ordinary meshes. Directly edited sphere geometry is detected and preserved rather than overwritten by the generator.

This implements polygon spheres; other primitive commands retain their prior behavior. Native Blender confirmation dialogs are used; there is no live preview or full XSI construction-history stack. Catmull-Clark rule controls from the reference are not emulated.

Verified the creation dialog appears with empty viewports, 8/8 creation, and reopening from Scene/Geometry. Automated checks passed for default topology (58 vertices, 64 faces), radius, UV generation, subdivision rebuilding, transform retention, angular extents and manually edited mesh detection.

# 0.49 — Anchored left workflow menus

All standard left workflow menus now use a dedicated compact popup renderer. Root menus align to the clicked button's top and open against the toolbar's right edge. Rows use 18-pixel pitch and 11-point text at normal UI scale; width follows the longest label with a 168-pixel minimum. Children open on hover beside their parent, with edge-aware placement. Separators, section bands, hover highlighting and context-disabled commands are retained. Escape, right click or an outside click dismisses the menu; arrows and Enter support keyboard navigation. Long menus scroll with the wheel.

Mapped commands dispatch through the existing modeling-viewport command handler. Visually verified anchored Primitive and cascading Polygon Mesh menus, and created a Cube through the cascade. Automated catalog/geometry, hit-testing, branch expansion, keyboard navigation and registration checks passed. This does not add unsupported Softimage commands, Redshift integration or detachable/scissor tear-off menus. The four alternate footer toolbar arrangements retain their existing controls.

# 0.48 — Left workflow buttons and menus

Changed all standard workflow-strip buttons to shallower bevels and smaller corner radii, removing the bright pill outline. Shared geometry preserves the existing button spacing and hit targets across Model, Animate, Render, ICE, Simulate and Hair.

Left toolbar popups explicitly use light gray and no extra title row. Unsupported entries retain their reference labels and remain disabled, with their availability explained in the tooltip. Create/Surf. Mesh separator groups restored. This changes presentation, not command coverage.

Visually checked the revised buttons and light gray Surf. Mesh popup. Final label and separator edits were syntax checked; command audit coverage is unchanged.

# 0.47 — Explore popup colors

Explore now opens a dedicated compact popup with a light gray background, darker full-width section bands, black left-aligned entries, and a left-facing triangle on its button. Scene restores its medium gray hierarchy background when opened. Both popups share Blender theme slots, so other popups inherit the most recently opened popup background until the theme is reapplied.

Visually checked the Explore background, heading bands and label alignment. All 22 category draw checks passed. Native heading bands retain a slight bevel.

# 0.46 — Explore menu

Explore now uses the reference category order and compact grouped layout, including separate Animation and Audio entries. Removed pending suffixes; added real Blender data listings for attributes (Property Maps), UV maps (Texture Projections), custom properties, animation actions, NLA tracks (Mixers), movie clips and audio sources. Current Layer/Pass and Environment now restrict their results to the current view layer and world. The existing gray popup theme is preserved.

These use Blender equivalents; they do not emulate XSI operator stacks or proxy parameter sets. Native menu headings remain text rather than the reference's darker full-width bands. Automated draw checks passed for all 22 categories, including custom properties. No visual verification of this release was performed.

# 0.45 — Softimage gray popup background

Changed shared popup backgrounds from white to flat medium gray (RGB 169, 168, 167), matching the latest Softimage reference. Popup text remains black. This applies to the Scene hierarchy and other native popup menus in the isolated OpenXSI session.

# 0.44 — Compact scene property hierarchy

Fixed indentation spacers that inflated row heights. Object and property rows now use consistent compact spacing.

Polygon Mesh expands to Geometry (then the actual mesh data name) and Clusters (Blender vertex groups). Kinematics expands to named Global Transform and Local Transform entries. Click a named entry to inspect its properties, rather than a generic Properties item. Global Transform reports read-only world values; Local Transform edits Blender local channels. Visibility and Display remain available, as do real modifiers, constraints and materials.

The popup keeps the white background requested previously. This is a Blender data hierarchy; XSI-only operator stacks, ambient-light properties and scene-material inheritance are not fabricated.

# OpenXSI for Blender 0.43

The right-panel Scene button now opens a persistent interactive Scene_Root hierarchy popup instead of the old scene-category menu. Existing viewports stay in place. Expand/collapse object and parent/child branches, select objects (Shift adds, Ctrl toggles), and explore Kinematics, Visibility, Display, object data, modifiers, constraints and materials. Property entries open native editable property popups. Expansion state is remembered for the session. Popup backgrounds retain the previously requested white theme.

This adapts Blender objects and properties, without fabricating XSI Camera_Root/Camera_Interest nodes or unsupported XSI operator stacks. New objects created while the popup is open acquire expansion controls on reopening it. The popup uses native Blender placement and is not a permanently docked editor.

Validation: live Scene popup opened; Camera branch expanded; Camera selected while the popup remained open. Tests cover expansion-state retention, parent/child discovery, Shift/Ctrl object selection, unchanged editor types and unregister cleanup. Previous releases preserved.

# OpenXSI for Blender 0.42

Adds the missing object-space transform gizmos: red X, green Y and blue Z handles in every modeling viewport. Scale uses square-end handles, Translate uses arrowheads, and Rotate uses colored rings. They follow S/R/T activation, hide disabled axes, align with the selected Global/Local/View/custom orientation, and hide on return to the Select tool. Mesh component handles use the selected vertices' median. The displayed handles invoke Blender's native axis-constrained transforms rather than merely drawing indicators.

Live verification: Scale handles visible in all four views; Translate handles visible; dragging the red handle moved a cube to X=1.95097 with Y=Z=0. Rotation rings checked. The 264 axis-state regression passes. Native Blender Z-up coordinates are retained; this does not convert scene coordinates to Softimage Y-up. Multiple selection and component pivot support is approximate, not full XSI pivot parity. Previous releases preserved.

# OpenXSI for Blender 0.41

Transform-axis controls replace the mistaken channel-lock buttons beneath S/R/T. The stacked icon is All Axes. S, R or T activates its tool and shows enabled X/Y/Z in red/green/blue. Disabled axes and inactive tools are gray. Each tool remembers its own mask. Click an individual axis for exclusive selection, Shift-click to add it, Ctrl-click to toggle it, click All Axes to enable all, or Ctrl-click All Axes to invert all. Axis choices never alter object lock flags. Select or primary selection modes clear the active transform indication.

For Object and Edit Mesh modes, dedicated OpenXSI tools bind native Blender transform drag operators to the remembered masks. Orientation changes update those tool keymaps. Other object edit types fall back to Blender's native tools. Numeric fields remain directly editable independent of the interactive mask, as in Softimage. The native tool does not reproduce the full XSI manipulator or Shift-right-click multi-parameter editing. The existing Global/Local/View and other lower transform controls retain their previous Blender mappings; Uni/Vol/Add mode parity is not implemented by this release.

Validation: 264 axis-mask/modifier combinations; SRT activation; Select reset; unchanged object locks; component-coordinate regression; previous selection-state matrix. Live S click showed RGB and active highlight. Automated viewport drags completed without a measurable displacement, so actual interactive displacement is not claimed as verified. Numeric editing is tested.

Reference: https://download.autodesk.com/global/docs/softimage2014/en_us/userguide/files/transforms_TransformationBasics.htm

Earlier releases preserved.

# OpenXSI for Blender 0.40

Selection-panel state now follows one shared model, checked against the live Softimage panel and Autodesk selection documentation.

- Object/Point/Edge/Polygon have exclusive primary highlights. Center operates on object origins, clears the primary highlight while active, and is disabled in component modes. Choosing a primary mode clears Center.
- Group becomes Cluster in component modes and retains an independent toggle. Blender equivalents expand selected objects through their collections, or selected mesh points through vertex-group membership. Edge/face clusters are approximated via complete selected member vertices, not native XSI typed clusters.
- The lower selector remembers its label across primary-mode changes. Its main area highlights only while the remembered filter is active; its triangle alone opens the white popup.
- The large Select icon reactivates the native selection tool without changing the current mode/filter.
- The name display is empty for no selection, shows the selected object's name for one object, and Multi (N) for multiple objects. The second field lists selected component indices and is blank in Object mode. Component counts use the active vertex/edge/face domain. Display fields are read-only; Softimage wildcard selection text entry is not implemented.
- Standard primary-mode changes clear temporary object-type picking restrictions.

Validation: 32 ordered mode/group transitions; Center transitions; empty pending choices; remembered filter highlights; domain-specific edge count and indices; multiple/empty object labels; Select tool mode preservation; point-cluster expansion. Existing component-coordinate and Sample menu regressions pass. Live GUI confirmed Point highlight, lower Point highlight, Cluster label, and disabled Center. Previous releases preserved.

References: https://download.autodesk.com/global/docs/softimage2012/en_us/userguide/files/selecting_SelectionBasics.htm and https://download.autodesk.com/global/docs/Softimage2014/en_us/userguide/files/components_Clusters.htm

# OpenXSI for Blender 0.39

Point/filter labels and their triangle are separate native controls. Clicking the label activates the current selection choice; only clicking the right triangle opens the Sample menu. Popup menu backgrounds are white with black text and blue selected/hover text treatment; this shared popup theme also affects other popup menus in the isolated OpenXSI process.

Verified live: label click leaves popup closed and activates Point; triangle click opens the white Sample menu. Selection/filter regression passes. Earlier releases preserved.

# OpenXSI for Blender 0.38

The right selection-filter button starts as Point and opens the reference Sample menu, with Custom Subcomponent, Objects, Scene Elements, Lights and Cameras, Control Objects, Rigging, Custom Object, Properties and Custom Property groups. The complete reference labels are present; unsupported entries are disabled. The button displays the chosen filter. Sample restores the Point choice.

Connected component actions: border edges/points, crease edges/points, polygon island (expand linked selection), triangles, quads and n-gons. These currently select matching components immediately rather than imposing a persistent component-picking mask. Object-type choices restrict mouse selection among existing scene objects using reversible selection locks; switching filter, Sample or unregister restores prior locks. Types include empties, curves, polygon/surface meshes, point clouds, metaballs, geometry, lights, cameras and lattices. SceneObject clears the object-type restriction. Bone/Joint enters armature Edit mode. New objects created after choosing an object filter are not automatically filtered.

Validation: live submenu opened; triangle/quad/border component selection, object-type restriction and restoration tests pass. Earlier versions preserved.

# OpenXSI for Blender 0.37

Right-panel styling moves closer to Softimage: larger Select emblem with a taller native button row, beveled section bars with right-aligned titles, separate dark numeric transform fields, and shaded rounder buttons. Stock Options and Workspace panels are removed from the dedicated host by re-registering only their complete small panel groups. Native editable Blender controls remain in use. The top-right version label is white, and the native widget font increases slightly to 12 points (this also increases other native control text).

Caption recovery now reacts to focus, title/file, workspace/screen and top-bar theme changes as well as completed moves/resizes, with a settling delay and no repaint thread. Verified the white caption after a deliberate theme notification; the full-width gray menu bar remains. Unsupported actions remain disabled.

Validation: live visual check with all right-panel sections visible; component point/edge/polygon numeric-translation regression passed; register/theme apply/theme restore/unregister passed. Earlier releases preserved.

# OpenXSI for Blender 0.36

Hide Blender collapsed-region visibility handles throughout the isolated OpenXSI interface using the native application preference. Editor-divider resizing remains enabled. The previous preference is restored on unregister; normal Blender preferences are not saved. The Select emblem is smaller and positioned within its own row, leaving clearance above the Object button.

Verified visually in the four-view layout. A background check confirms handles hidden, edge resizing preserved, and the visibility preference restored after unregister. Previous releases preserved.

# OpenXSI for Blender 0.35

Fixes rapidly flashing title-bar colors. The footer monitor only assigns border theme colors when their values actually change, avoiding repeated theme notifications that reset Blender caption colors. The independent caption helper now applies each window color after startup and after a completed window move/resize using a main-thread discovery timer; it does not write colors while the window geometry is unchanged; the background repaint thread is removed. Matching full-width gray menus, right-aligned version text and white caption are retained. Verified live after startup and while opening/closing menus. Prior releases preserved.

# OpenXSI for Blender 0.34

The top menu uses the actual native header background, sampled from the interface gray, instead of an inset box. It spans the window width without an added outline. The version label uses the native right-aligned header region. A Windows-only caption helper keeps the white title bar independent of the gray menu bar; it only touches windows owned by this Blender process, restores defaults on unregister, and never changes Windows theme settings. Its worker uses only Windows APIs, never Blender data. On systems without caption-color support the native title color remains.

Verified visually in the live four-view layout and at maximized size. Earlier releases preserved.

# OpenXSI for Blender 0.33

One continuous gray subheader below the white title bar replaces separate menu backing panels. The strip spans the available window width and contains the native menus and version label. Verified in the live four-view layout and opened the Model dropdown. Previous releases preserved.

# OpenXSI for Blender 0.32

Native gray panels behind the top menu labels and version label retain a white Windows title bar. Menus remain native clickable Blender controls. Verified visually in the live four-view layout and checked the File dropdown. Version 0.31 is preserved.

# OpenXSI for Blender 0.31

White top strip with black menu text, matching the pale white Softimage title bar. Blender shares the title-bar and top menu background color, so both are white. The gray viewport headers, side panels and joined viewport frames are retained. Verified visually in the live four-view layout. Version 0.30 is preserved.

# OpenXSI for Blender 0.30

The viewport bevel now surrounds the header and 3D view together, matching Softimage's enclosing frame. Header and body draw the same outer rectangle in shared coordinates, with no separate top border across the viewport contents. The frame also follows a header placed at the bottom.

Verified visually in Blender's four-view layout, and opened the viewport title selector to check that its native hit target remains usable. Selection modes, sidebar blocking, the clean right panel and footer are retained. Version 0.29 is preserved.

# OpenXSI for Blender 0.29

The four viewport frames now use an inset three-tone bevel. The previous one-pixel frame lay in Blender's composited editor edge and could disappear. The stronger inset outline remains visible around the viewport contents. The circular selection arrow retains its real native button hit target, with the button emboss and redundant native icon removed so there is no rectangular box behind the emblem.

Object, Point, Edge and Polygon buttons are always selectable. The active mode has a persistent light highlight. Without an eligible active object, the choice is armed and applies when a supported object is selected/created. With a mesh active, the buttons switch directly between Object mode and exclusive vertex/edge/face domains. Point mode also supports curves/surfaces; Edge/Polygon require meshes. The active highlight follows actual edit-mode state, including keyboard mode changes.

Verified live empty-scene highlighting and visible viewport frames/emblem. Tests cover all four empty-scene choices, deferred selection intent, exclusive mesh domains, return to Object, existing component numeric translation and the live layout monitor/right-panel context. Previous versions preserved.

# OpenXSI for Blender 0.28

The sidebar drag-out command is disabled in the isolated OpenXSI process, along with native 3D View sidebar/tool-shelf shortcuts. Edge presses are consumed before they can start sidebar resizing or navigation-cube orbiting. The 0.27 auto-close guard is retained only as a fallback for panels already open in loaded files. Actual edge dragging and the N shortcut were checked with auto-close disabled in a disposable QA process: no sidebar opened, and the edge guard left the camera view unchanged.

The right panel now uses the Properties Tool host with a dedicated OpenXSI panel. This removes Blender's built-in Scene breadcrumb and pin/icons rather than covering them. Native Tool/Workspace panels are excluded from that host. Existing saved OpenXSI layouts are corrected to the clean host. The panel starts at Select, with larger vertical spacing and a blank name field when nothing is selected.

Viewport bevel lines and small colored orientation compasses restore a more Softimage-like framed appearance. The existing camera, orthographic views, hover navigation cube and viewport dropdown controls are retained. This remains a Blender adaptation, with native editable controls; unsupported commands remain disabled.

Verified in the live four-view layout and through checks for binding disable/restore, clean Tool host, channel locks, orientation, snapping and component numeric translation. Earlier releases preserved. Changes to input bindings apply only to this isolated OpenXSI process and are restored on unregister; Blender preferences are not saved.

# OpenXSI for Blender 0.27

Blender's native viewport sidebar, left tool shelf and secondary tool header are now kept closed in the OpenXSI layout. Dragging an edge or pressing a native toggle cannot leave the Tool/View/Animation/OpenXSI sidebar panels open. The existing layout monitor closes reopened panels on its next tick (normally about 0.1 seconds). This covers all four viewports and maximized viewports in the OpenXSI workspace. The OpenXSI viewport title bars and dedicated right command panel remain available.

Verified repeated reopening, retained viewport headers, normal-Blender exclusion and OpenXSI workspace recognition. A live four-viewport integration check reopens all native panels and verifies that the monitor closes them again. Previous releases preserved.

# OpenXSI for Blender 0.26

Right command panel reorganized around the supplied Softimage screenshot. It is narrower (166 UI-scaled pixels), with a round selection-arrow emblem, Group/Center, paired Object/Point and Edge/Polygon buttons, a Sample selection-filter menu, name/count fields, Explore/Scene and Selection/Clusters. Scale, rotation and translation use stacked numeric fields with axis labels on the right, tool buttons and group channel locks. Orientation, COG/Prop/Sym, a single snap row, Constrain and Edit sections follow the reference order. Extra explanations were removed from the main panel; section menus expose options. Dropdown buttons use light gray with black text in the isolated theme.

Native numeric editing, component translation and proportional options remain available. Tested point selection and return to object mode through the selection emblem in the live UI. Automated checks passed for channel locks, orientation, COG, snapping, selection counts, branch/collection/cluster selection and component translation. Earlier releases preserved.

This is a Blender adaptation: the Properties breadcrumb remains visible; the selection emblem and bevels approximate Softimage. Parent orientation, Plane, component constraints/compensation and Immediate mode are disabled. Sym uses mesh X mirroring. Quaternion/axis-angle rotation keeps its native four channels rather than showing inaccurate Euler values. Right-click Prop still opens proportional settings. MCP/KP/L/PPG footer tabs retain their earlier placeholder status.

# OpenXSI for Blender 0.25

The four footer utility icons now select Standard, Paint Tools, Wire Colors, and Explorer/Materials arrangements, with a blue highlight on the active icon. Their roles were checked by clicking all four in the installed Softimage 2015 SP2. OpenXSI uses compact Blender equivalents in the left strip. The Explorer browser lists scene objects and materials, rather than Softimage/Redshift shader libraries. Weight painting uses Blender vertex groups and brush settings. Wire colors and supported display choices operate on Blender objects and viewports. H (Hidden Line Removal) and D (Textured Decal) remain gray/starred because exact equivalents are not implemented.

The isolated theme uses matching gray editor borders so the black separator against the footer disappears. Footer movement and clicks set a normal arrow pointer. The existing four-view layout button is also highlighted when that arrangement is active. Fixed a startup timing conflict between initial viewport creation and the resize monitor.

Verified selector clicks in the live Blender UI, return to the standard menu, arrow pointer and border appearance. Automated checks cover object selection, material assignment, wire colors, display modes and existing timeline/keying behavior. Earlier releases preserved.

# OpenXSI for Blender 0.24

Short-window clipping now follows the supplied Softimage reference: the workflow strip keeps its button pitch and a 106px width, lower buttons clip at the footer boundary, and the footer retains a 110px height (scaled with Blender UI scale). Startup creates the footer at that height directly. A layout monitor restores its height after window resizing and keeps Blender's duplicate status bar hidden.

Checked in Blender 5.2 LTS in a 1500px-wide window at roughly 650px and 550px outer heights, plus maximized sizing. Timeline selection after resizing worked. Existing footer regression checks pass. Blender may defer a boundary correction while an editor or modal tool owns the screen; the monitor retries when the boundary operator becomes available. Earlier releases preserved.

# OpenXSI for Blender 0.23

Footer proportions and arrangement reworked from the three Softimage comparison images: full width, aligned range fields, slim command bar, stacked animation/key controls, revised icons and one status row. New empty scenes start at frames 1â€“100. See BOTTOM-INTERFACE.md for functioning controls and placeholders. Previous releases preserved.

# OpenXSI for Blender 0.22

Softimage-style bottom interface: two timeline/range tracks, dark command bar, layout icons, transport icons, and animation controls. Scrubbing, playback, Auto Key and transform keying work with Blender. Starred controls remain placeholders. See BOTTOM-INTERFACE.md. Previous releases preserved.

# OpenXSI for Blender 0.21

Camera-icon menu reorganized to match the supplied Softimage reference, with working Blender equivalents and visibly disabled unsupported commands. See CAMERA-MENU.md. Previous releases preserved.

# OpenXSI for Blender 0.20

View memories now use middle-click to save (orange), left-click to recall, and right-click to clear (gray). X/Y/Z no longer have boxes. See VIEWPORT-HEADERS.md for current controls. Earlier versions preserved.

# OpenXSI for Blender 0.19

Pink/purple viewport titles, recognizable movie-camera icons, and four shaded recessed view-memory dents. Stored slots have an inset marker. Click to recall; Shift-click to store. Memories remain session-only. Checked visually in Blender; title dropdown opens and memory store/recall passes in all four views. Earlier releases preserved.

# OpenXSI for Blender 0.18

Softimage-inspired header controls added to all four viewports. See VIEWPORT-HEADERS.md for controls and differences.

# OpenXSI for Blender 0.17

Toolbar proportions adjusted to the Softimage reference: narrower strip, taller menu buttons, shorter section bars, and smaller side margins. Existing commands unchanged. Previous releases preserved.

# OpenXSI for Blender 0.16

Button labels now use solid black, heavier text for better contrast. Buttons have rounder corners with inset highlights and shadows. Run Launch-OpenXSI.cmd. Earlier releases remain preserved.

# OpenXSI for Blender 0.15

Run Launch-OpenXSI.cmd. The included XSI theme remains the default.

The left toolbar now uses black labels, centered menu names, rounded raised buttons with highlight and shadow edges, and the timeline header's light gray background. The full-width workflow heading uses a bold font and the current workflow color (purple for Model). Its right-side triangle opens the colored workflow selector.

The extra OpenXSI / All Menus footer was a fallback shortcut and has been removed. All menu families remain accessible from the top menu bar. Existing unavailable tools remain marked unavailable in their menus; this release changes appearance, not tool coverage.

Visual checks verified the heading, dropdown, workflow changes and toolbar styling in Blender 5.2. Previous releases are preserved. Normal Blender preferences remain separate.

# OpenXSI for Blender 0.14

Run Launch-OpenXSI.cmd in this folder. The Softimage XSI theme by RobWu is now included and loaded automatically. Your normal Blender preferences are kept separate, and previous OpenXSI releases are preserved.

Click the workflow name or its downward triangle at the top left. The colored dropdown contains Model, Animate, Render, ICE, Simulate and Hair, with shortcut labels. Select with the mouse, use Up/Down and Enter, or press the workflow shortcut. Escape, right-click or a click outside the list closes it. The active name and left toolbar update together.

This is an interface update; previously unavailable tools remain marked unavailable. See the modeling, Animate, and Render/ICE/Simulate guides and menu-gap reports below. Theme credit and license are in themes/NOTICE.md.

# New in 0.13

Render, ICE and Simulate menus now have additional working Blender tools, lighter menus and workflow shortcuts. Read [RENDER-ICE-SIMULATE-GUIDE.md](RENDER-ICE-SIMULATE-GUIDE.md) for usage and compatibility limits.

# New in 0.12

Animate menus now include working Blender animation workflows. Start with [ANIMATE-GUIDE.md](ANIMATE-GUIDE.md); unsupported commands are still marked unavailable.

# New in 0.11

Polygon Mesh commands are enabled. Read [POLYGON-MESH-TOOLS.md](POLYGON-MESH-TOOLS.md) for selection requirements and differences from XSI.

# OpenXSI for Blender 0.11

Launch **Launch-OpenXSI.cmd**. Blender 5.2 LTS must already be installed. Keep the folder's files together. No add-on installation or compiler is required. The launcher uses an isolated profile and fresh scene, preserving normal Blender preferences and previous builds. Save work before closing a running version.

This is an XSI-inspired interface over Blender, ready for an initial practical modeling workflow. It is not a complete recreation of Softimage. Disabled or pending entries identify features without a working equivalent. Blender scene files use **.blend**, not XSI scene formats. Existing XSI ICE trees, compounds and binary plug-ins do not run directly.

## Expanded menus in 0.11

The main bar exposes Model, Animate, Render, ICE, Simulate, Hair and Face Robot alongside File/Edit/View/Display/Window/Help. The left workflow selector remains available.

The viewport-label menu now includes Cameras, Stereo Cameras, Spot Lights, Custom Displays, axis views, more Blender editor equivalents, and disabled XSI-specific references. New working editor displays include Animation Mixer (NLA), Fx Tree (Compositor), Camera Sequencer Editor (Video Sequencer) and Browser. The Video Sequencer is a Blender substitute, not XSI sequencer-camera behavior. The main View menu also opens the explicitly mapped editors in the last modeling viewport.

Wireframe adds Headlight/Lighting choices, Wireframe on Shaded, XRay, Material Preview/Rendered modes and Display Options for grid, axes, extras, relationship lines, statistics and backface culling. Other XSI display items are shown as pending rather than silently mapped to an inaccurate action. The right panel adds Snap Options and More Edit Commands.

**Menu appearance is more complete than command implementation.** See SOFTIMAGE-MENU-GAPS.md for every currently disabled reference command and MENU-COVERAGE.csv for both wired and unwired catalog paths. The current catalog contains 1,172 unique command paths, of which 126 have explicit Blender command/toggle mappings and 1,046 remain disabled reference entries. These counts exclude custom interface controls outside that catalog. The report reflects the references collected so far, not every menu from every Softimage installation or plug-in.

## Proportional editing in 0.9.2

Left-click Prop to enable proportional editing for the current Object or component mode. Right-click Prop for Influence Radius, Falloff, Connected Only and Projected from View. The menu uses native Blender settings. Its standard Blender context-menu entries may appear above the proportional controls.

In mesh Edit mode, nearby affected points are drawn red: brighter red means stronger influence. Selected points keep their normal selection color. The overlay is read-only and disappears when Prop is off. It updates from the current selection and radius in each modeling viewport.

Selection position X/Y/Z now uses Blender's native proportional transform when Prop is on; with Prop off it continues to move only selected vertices. Influence radius and falloff are real transform settings. Connected Only restricts influence through mesh connections; Projected uses the working viewport for the native transform.

The color preview is an estimate from current mesh positions: connected distance follows mesh edges, and projected distance uses the viewport viewing plane. During a modal transform or with deformed geometry this can differ from Blender's internally cached influence. Random falloff shows a linear influence envelope rather than an exact random sample. XSI's custom curve/bias editor and surface U/V options remain pending.

## Component selection fix in 0.9.1

Point, Edge and Polygon buttons explicitly activate a single mode and highlight it. Right-side actions support both invoked and executed UI calls. Select a mesh component with the mouse, then change its X/Y/Z under **Selection position (local)** in the Transform section. For multiple selected components these values are their shared median; editing an axis translates the selection together. The object transform and unselected vertices are left unchanged. Whole-object numeric fields are only shown in Object mode. You can drag a numeric field or click and enter a value.

## Interface

- Left workflow selector: Model, Animate, Render, ICE, Simulate and Hair, with the reference menu hierarchy. Working commands dispatch explicit Blender equivalents.
- Four initial views: Top, Front and Right are orthographic; Camera uses an actual scene camera, including its lens and output frame. Hover the upper-right corner for navigation. Camera navigation moves the viewed camera.
- Upper-left viewport label: selects a camera, axis view or editor display. Explorer and other displays retain that selector so you can return to Camera. The small window button maximizes/restores the area.
- Wireframe menu: display mode, Rotoscope, camera settings and contextual controls.
- Right panel: selection, object-local transform channels and locks, orientation/pivot, snapping, constraints and edit operations. Explore opens category popups without replacing a viewport.
- Bottom transport: start/end frames, reverse/play/pause, key jumps, current frame, Auto Key and Set Key. Playback opens FPS, synchronization and preview-range options.
- Set Key inserts location, rotation and scale keys on selected objects at the current frame. It is not an XSI marked-parameter system. Auto Key uses Blender's native behavior.
- Additional viewport contents: Explorer, Property Editor, Render Tree, ICE Tree (Geometry Nodes), animation editors, image/UV editors, Spreadsheet, Command History and Script Editor.

## New in this consolidated pass

Added the transport strip and transform keying; Position, Orientation, Scaling, Pose and Direction constraints with target selection; Ref custom orientation; mesh Sym X; and additional editor displays. Editor displays retain maximize/restore controls. Fixed toolbar font loss and unwanted native panels after reopening saved layouts.

## Practical use and limits

See **USAGE.md** for the first modeling workflow and **CAPABILITIES.md** for the distinctions between XSI terminology and implemented Blender behavior. Changes and earlier releases are preserved. The classic XSI artwork and some advanced behavior are still unfinished.

## Validation

Checked a real Blender window through geometry creation/editing, transform key interpolation, evaluated constraints, Explorer/axis switching, maximize/restore, saving and reopening. Also checked camera navigation, hierarchy/point selection, rotoscope persistence, registered menu commands and cleanup. These are regression checks, not a claim that every XSI command has been implemented.
