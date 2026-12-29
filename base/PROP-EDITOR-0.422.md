# OpenXSI 0.422 — Prop editor and toggle correction

Right-clicking the lower-right Prop button now opens a dedicated MoveProportional property window directly. It uses the existing reviewed PPG palette/icons and compact numeric-slider design, with General/Move Point Tool tabs, Proportional Options, Surface Options and a profile plot. The standard Blender property context menu is bypassed for this button in the dedicated right panel.

Prop is a true toggle: light when enabled and darker when disabled. It derives mesh Edit state from the active object, rather than relying on the Properties editor's context mode. Clicking off explicitly redraws views and disables the influence overlay immediately. Ordinary mesh point/selection colors remain, but the proportional blue-purple-red gradient is not drawn. Toggling preserves point coordinates and object proportional settings independently.

The PPG Distance Limit supports typed numbers and slider dragging. The Falloff Profile dropdown selects the actual deterministic transform profile, and the plot displays that profile. Reference switches between supported Global and projected View distance; Local remains unsupported. Consider Neighborhood controls edge-distance connectivity. Settings are live, not a new geometry operation. Reopening Prop reuses the existing window; it participates in the same automatic single-inspector replacement policy as the other property editors.

## Verification

Six focused toggle checks pass, including mesh context resolution, independent object/edit state, overlay gating and point preservation. Seven actual desktop interaction checks pass: click on, direct right-click, shared scene, repeated right-click reuse, typed distance, dropdown choice and click off while the PPG remains open. Two additional visual checks confirm the editor/main window and on/off captures. Pixel sampling also confirms the on button is lighter than off in the tested layout. Eight targeted suites pass, including all seven deterministic proportional displacement profiles, preview, coordinates, construction modes, visibility and keyboard mapping.

The supplied Softimage screenshot, inherited installed native guide references and earlier reviewed PPG assets are the native reference. No new live Softimage runtime comparison or full parity certification was performed. The right-panel mouse target uses the fixed Transform row in native View2D coordinates, accounting for scrolling/zoom and UI scale. The desktop verification used the current standard layout; arbitrary UI-scale/layout alterations were not independently certified.

## Remaining differences

Bias, custom curve editing, Local reference, NURBS U/V limits, Slide on Surface and Tagged Points Only remain unsupported. These controls are disabled or identified as pending. The profile plot is read-only, with working preset selection rather than editable curve handles. Unsupported toolbar navigation/key/preset actions are decorative in this inspector. Neighborhood currently always uses edge distance. The native prior-operation history editor is not implemented. The implementation continues to use Blender proportional transform semantics, with active mesh influence preview; exact native deformation/PPG equivalence is not claimed.

Earlier releases are preserved. Launch with **Launch-OpenXSI.cmd**. Blender 5.2, six-main-interface menu scope, deferred .scn/Product Help and other inherited policies remain in effect.
