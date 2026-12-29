# Open XSI – Blender 0.233: six workflow states

This release checks and corrects the general toolbar switching interface using Steve's six supplied Softimage 2015 SP2 screenshots. It continues 0.232 and preserves previous builds. It adds no further batch of unrelated modeling tools.

## Switch workflows

Use the upper-left dropdown or the following shortcuts outside an active text field:

| Workflow | Shortcut | Section groups |
| --- | --- | --- |
| Model | 1 | Get, Create, Modify |
| Animate | 2 | Get, Create, Deform, Actions, Tools |
| Render | 3 | Get, Modify, Render, Pass |
| ICE | 4 | Get, Particles, Deform, Kinematics, CrowdFX |
| Simulate | Ctrl+4 | Get, Create, Modify |
| Hair | Ctrl+2 | Create, Modify, Display |

Both inputs use one transition function. Switching shows the standard workflow toolbar, resets its scroll position, closes the workflow dropdown or any old left cascade, and updates the section and viewport-title colors. Geometry, selection, current frame, editing mode, camera transforms, shading, and pane layout are preserved.

## Corrections from 0.232

- All six states follow the supplied section/button order. The supplemental Geometry Nodes group no longer extends the native ICE toolbar; it remains accessible through the top ICE menu.
- Selector, section, and all four viewport-title colors use separate values sampled from the reference screenshots. Viewport titles no longer remain purple outside Model. The slight native shade differences in Simulate and Hair are represented.
- Render includes its missing dark pass selector between Pass and Edit. It lists and switches real Blender View Layers and follows the active layer's name. A disposable factory launch labels its default layer `Default_Pass`; opening an existing scene does not rename its layers.
- Render's Shader and Texture toolbar entries grey out without a material target. Unimplemented Hair Transfer Map, Copy Style, Style, Stretchy, and Fix remain grey and do not dispatch.
- Shortcuts work over the four 3D views, left toolbar, and right command panel. Mesh and curve Edit modes retain their editing mode and component selection. Other common editor/mode keymaps are registered, but only the contexts listed in the verification below received event-dispatch testing.
- Dropdown keyboard shortcuts use the same mapping. Shift/Alt/OS-key variants and unassigned Ctrl+1/Ctrl+3 are not added as workflow shortcuts. Text-oriented editors retain numeric typing, and an actual native text field was tested with `1234`.

## Verification

`workflow-state-results.json` records **106 state/reference checks**. `workflow-desktop-results.json` records **195 desktop checks** using Blender's own event simulation in a disposable factory-startup process. This includes all six shortcuts over each of four viewports, the left toolbar, the right panel, mesh Edit mode, and curve Edit mode; all six dropdown mouse choices; all six shortcuts inside the dropdown; preserved scene/view state; and numeric text entry. The window closes itself after the checks.

All six resulting screenshots were visually inspected. Eighteen sampled color patches (selector, section, and top viewport title for each workflow) match the reference samples within two RGB code values per component. This is a bounded pixel check rather than a claim that every pixel matches.

The prior 30-action suite and inherited menu, menu-equivalent, Blender, animation, workflow, and sphere save/reopen suites also pass. Logs and a consolidated result are in `validation/`.

## Review all six states

| Workflow | Supplied Softimage reference | OpenXSI 0.233 capture |
| --- | --- | --- |
| Model | [Reference](reference/Softimage-2015-SP2-Model.png) | [Current](validation/workflow-states/Model.png) |
| Animate | [Reference](reference/Softimage-2015-SP2-Animate.png) | [Current](validation/workflow-states/Animate.png) |
| Render | [Reference](reference/Softimage-2015-SP2-Render.png) | [Current](validation/workflow-states/Render.png) |
| ICE | [Reference](reference/Softimage-2015-SP2-ICE.png) | [Current](validation/workflow-states/ICE.png) |
| Simulate | [Reference](reference/Softimage-2015-SP2-Simulate.png) | [Current](validation/workflow-states/Simulate.png) |
| Hair | [Reference](reference/Softimage-2015-SP2-Hair.png) | [Current](validation/workflow-states/Hair.png) |

## Scope and remaining differences

The supplied screenshots establish the visible six toolbar states. Steve supplied the shortcut assignments. No new live Softimage session or native command execution was used in this review. Button functionality beyond switching remains as documented by the existing project; showing an XSI toolbar does not establish complete implementation of every Hair, ICE, or simulation command. Blender View Layers remain a bounded counterpart for XSI passes.

Common top-bar controls, the right command panel, pane dimensions, camera projection/grid appearance, and the footer still contain inherited Blender/OpenXSI differences. They remain consistent when switching workflows. This release establishes the six workflow toolbar states and their switching behavior, rather than full interface or tool parity.

## Reproduce the checks

Run `Validate-Workflow-States.ps1` for background regressions, or `Validate-Workflow-States.ps1 -Desktop` to include the disposable keyboard/mouse checks and regenerate six screenshots. The script uses the installed Blender 5.2 and an isolated profile. `verify_workflow_colors.py` uses Python with Pillow to check the captured pixel patches.

Original screenshots and SHA-256 provenance are retained under `reference/`. `reference/baseline-0.232-preservation.json` records hashes of the prior release's files. The final package excludes profiles, caches, temporary clipboard files, and generated test scenes.
