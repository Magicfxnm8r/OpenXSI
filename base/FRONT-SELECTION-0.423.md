# OpenXSI 0.423 — front-facing polygon selection in wireframe

After U (or the Polygon button), wireframe mouse selection now rejects rear-facing and effectively edge-on polygons. It uses the actual current viewport, so changing the view changes which faces can be newly picked. Polygon normals are transformed to world space; orthographic selection uses view direction and perspective selection uses the eye-to-face direction.

Click selects the nearest intersected front-facing polygon. Rectangle, lasso and circle tools consider projected polygon centers and the facing test. Shift adds, Ctrl toggles, and Ctrl+Shift subtracts. Catalog/keyboard rectangle/lasso/circle command routes also enter the facing-aware gesture. The existing XSI B shortcut remains reserved; this change does not introduce a new B binding. Selection is undoable. Wireframe/X-ray display settings are not changed by the implementation.

Existing selections are retained when orbiting. Named cluster/group recall, Select All and other deliberate selection operations can still include rear faces; this is a mouse-picking policy, not a global prohibition on those memberships. Point/Edge/Object selection and ordinary Blender workspaces use their existing input routes. Entering Polygon selection activates a selection tool rather than retaining an incompatible transform tool.

## Verification

13 focused checks cover orthographic/perspective facing, edge-on rejection, normal scaling, lasso containment, Set/Add/Subtract/Toggle membership and sphere selection flushing. Thirteen real desktop behavior checks pass: actual U, rectangle front-only selection, edge/back exclusion, Undo/Redo, view-change preservation, opposite-view click, Ctrl toggle, lasso, circle, isolated rear-facing plane rejection, and a perspective sphere with every newly selected face passing the facing test. The sphere capture was visually inspected, adding one review check. Nine targeted suites pass, covering selection state, contextual Edit, membership save/reopen, coordinates, construction modes, visibility, keyboard mapping and Prop toggling.

Native evidence is Steve's reported preferred workflow plus the installed Softimage guide's backface option for raycast selection. The guide does not prove all native rectangle-selection defaults, and there was no fresh live Softimage picking replay. These checks are replacement behavior/visual evidence, not full native parity certification.

## Scope and remaining differences

The default primary mouse selection tools in OpenXSI wireframe Polygon mode use this route. Solid/textured views keep the existing host selection behavior. Rectangle/lasso/circle use face centers; native partial-polygon overlap/surround variants are not reconstructed. Front-facing polygons are eligible even behind other surfaces in wireframe; this is facing rejection, not an added occlusion rule. Hidden faces are excluded. Custom tools and external Blender scripting may bypass this route. Picking live evaluated modifier cages, unusual clipping cases, multi-object instancing/mirrored transform edge cases and full native near-silhouette tolerance are not certified by the current desktop fixtures. Regional drafts and ordinary mesh point coordinates continue to use the existing mesh editing architecture.

Use **Launch-OpenXSI.cmd**. Earlier releases remain preserved; previous construction-mode, Prop-editor and other scope/deferred policies remain in effect.
