> Historical 0.12 guide. Availability statements below describe that earlier build. Read **ANIMATE-BUILDS.md** and **ANIMATE-MENU-GAPS.md** for the current implementation, input limits and coverage.

# Animate menu — OpenXSI 0.12

Choose Animate in the workflow selector at the top left, or use the top Animate menu. Both expose the same Softimage-style hierarchy: Get; Create (Parameter, Curve, Path, Skeleton, Character); Deform (Shape, Envelope, Deform); Actions (Store, Apply, Templates); Tools (Plot, Devices, Import/Export, MOTOR).

The main group order was compared with the installed Softimage 2015 SP2 Animate menu and your screenshot. Submenus follow the existing Softimage reference catalog. This is not a claim that every command works or every subcommand was exercised in Softimage. Blender equivalents are described on hover and below; unavailable items remain disabled and labeled.

## Working workflows

- **Parameter:** New Custom Parameter, Remove Custom Parameter and Edit Parameter Definition manage a numeric custom property on the active object. Enter the property's name. Custom parameter sets, proxy parameters and XSI expressions remain unavailable.
- **Curve:** Cubic by CVs creates a NURBS spline; Cubic by Bezier-Knot Points creates a Bezier spline; Linear creates a poly spline. Each enters Edit mode. These are editable starting curves, not XSI's click-drawing tools.
- **Path > Set Path:** Select the moving object, choose a curve by name in the dialog. Adds Follow Path. Animate its Offset Factor from Constraints properties; this does not automatically create travel keys.
- **Skeleton > 2D/3D Chain:** Creates a straight connected bone chain at the 3D cursor, with bone count and total length settings. Both start along local Z. They do not reproduce XSI's interactive 2D/3D chain drawing or solvers.
- **Skeleton > Blender Modes:** Edit Bones, Pose Mode and Object Mode make Blender armature modes accessible. In Edit Bones, Add Bone extrudes selected bones interactively, Break Chain splits selected bones, and Move Joint starts Translate. In Pose mode, Key All Bone Rotations keys selected bones only; Reset Bone to Preferred Rotation clears selected bone rotation to Blender's zero/rest rotation, not a saved XSI preferred angle. Cancel an interactive move with Escape; confirm with left click or Enter.
- **Shape:** Store Shape Key captures the current mixed shape as a new relative key. Store and Apply also sets its weight to one and keys it at the current frame. Select chooses the active stored key; Replace copies the current mixed coordinates into it; Apply sets its weight to one and keys it. Shape Manager is a compact popup with live shape-weight sliders. Other weights are not automatically zeroed. No XSI mixer clips are created. Mesh Object mode is required.
- **Envelope:** Select the mesh and the armature last (active), then Set Envelope to parent with automatic weights. Lock/Unlock/Clear Weight Locks affect all vertex groups on the active mesh. Remove Envelope removes Armature modifiers and clears armature parenting while keeping the current world transform; it retains vertex groups.
- **Deform:** Curve, Cage, Lattice and Shrink Wrap create editable modifiers with a named target. Cage still requires Bind in Blender Modifier Properties. Bend/Taper/Twist use Simple Deform. Wave, Smooth and Relax add editable modifiers; Relax uses Smooth. Push, Shear and Randomize use Blender component tools in mesh Edit mode.
- **Actions > Store:** Transformations - Current Values saves SRT at the current frame into a separate retained action without replacing the current action. Transformations - Fcurves copies the whole active Blender action, including non-transform channels. Other parameter/character/expression storage variants remain disabled.
- **Actions > Apply > Action:** Assign an existing Blender object action to the active object. Blender action slots and the rig's channel names must be compatible; this is not retargeting or XSI action import.
- **Plot:** All Transformations and Constrained Transforms bake selected object SRT; Positions bakes location; Rotations bakes rotation. Choose frame range and step. Visual Keying defaults on. Baking creates new actions and retains constraints/parents; constraints can continue influencing playback. This is object transform baking, not pose-bone, shape, or simulation caching.

Use Ctrl+Z for completed editing operations. Save as a .blend file to retain animation, custom parameters, shape keys and actions. Old releases are preserved.

## Still unavailable

Character guides/rig generation, MOTOR retargeting, device capture, XSI mixer/action import/export, connection/value templates, proxy parameters, XSI expressions, preferred-axis and up-vector skeleton tools, spine/tail generation, stored skeleton poses, many envelope tools and advanced shape/deform tools remain reference entries. See ANIMATE-MENU-COVERAGE.csv and ANIMATE-MENU-GAPS.md for exact paths.

## Validation and references

Blender 5.2 tests verify creation and data changes for parameters, curves, connected skeleton chains, pose rotation keys/reset, automatic weights, relative shape keys, action storage/assignment, path constraints, modifiers and object baking. Interface preview checks verify menu display. Interactive bone extrusion/move uses native Blender tools; not every selection and every topology has been tested.

Softimage references: [Animation tools](https://download.autodesk.com/global/docs/softimage2014/en_us/files/ani_conc_ToolsforAnimation.htm), [Applying Shape Keys](https://download.autodesk.com/global/docs/softimage2014/en_us/userguide/files/shape_anim_ApplyingShapeKeys.htm). XSI shape application creates mixer clips; this mod uses Blender relative-key animation instead.
