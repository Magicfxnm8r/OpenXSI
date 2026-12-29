# OpenXSI 0.401 — the 22 deferred modeling operations

Steve explicitly resumed the 22-entry deferred list from0.394. All22 entries now have working, evaluated counterparts at their original menu paths. This completes that implementation list; native equivalence remains partial.

## What is now usable

- **Model/Create/Curve/Extract from Surface** — Connected U/V isolines, open boundaries and knot curves on uniform rational NURBS surface patches.
- **Model/Get/Primitive/Control Object/Attractor** — Signed radial attraction/repulsion, local range and decay.
- **Model/Get/Primitive/Control Object/Drag** — Laminar/turbulent resistance with point-radius or specified-area scaling.
- **Model/Get/Primitive/Control Object/Eddy** — Cylindrical tangential/radial/axial flow, viscosity and two falloffs.
- **Model/Get/Primitive/Control Object/Fan** — Local cylindrical wind flow, velocity, viscosity and radial/axial falloff.
- **Model/Get/Primitive/Control Object/Gravity** — 98.1-unit acceleration with four semi-implicit substeps per frame.
- **Model/Get/Primitive/Control Object/Toric** — Toroidal tube influence with three flow components, extent, decay and viscosity.
- **Model/Get/Primitive/Control Object/Turbulence** — Seeded coherent Simplex/Perlin field, spatial/time frequencies and octave detail.
- **Model/Get/Primitive/Control Object/Volume Deform** — Control-transform delta with spherical smooth falloff and saved bind pose; reversible/bakeable connection.
- **Model/Get/Primitive/Control Object/Vortex** — Tangential swirl plus radial attraction/repulsion and local-range decay.
- **Model/Get/Primitive/Control Object/Wave** — Circular/planar/spherical waves, up/directional/normal displacement, periodicity, falloff and editable Bezier amplitude keys.
- **Model/Get/Primitive/Control Object/Wind** — Global flow with viscosity approaching the selected velocity, including size response.
- **Model/Get/Primitive/Implicit/Bone** — Parametric non-rendering primary/shadow wire icons, 13 styles and retained native display settings.
- **Property/Map Paint Tools/Brush Properties...** — Actual active Weight Paint, Vertex Paint or Sculpt brush; radius, strength, pressure and editable falloff.
- **Property/Store in Override/Geometry Approximation** — Live hierarchy subdivision override; reuses/restores existing subdivision settings.
- **Property/Store in Override/Materials** — Editable per-material copies with hierarchy precedence and reversible object-linked slot assignments.
- **Property/Store in Override/Selected Properties** — Live numeric Object-property overrides with nearest-owner precedence and original-driver conflict rejection.
- **Property/Store in Override/Visibility** — Hierarchy-driven viewport/render visibility with reversible values and nearest-owner precedence.
- **Property/Texture Projection/Connect to Projection** — Persistent source-definition/support references; inherited and local UV transforms; preserved original source coordinates.
- **Property/Texture Projection/Connect to Support** — Live transform-dependent projection on a shared texture-support Empty.
- **Property/Texture Projection/Constrain Support to Bounding Box** — Live fitted bounds in the support parent space, including this release's evaluated control positions.
- **Property/Texture Projection/Contour Stretch UVs** — Four-corner boundary mapping with arc-length sides and harmonic interior; live updates and component-mode support.

## Using the connections

Create a force/deformation control with an editable single-user mesh selected to connect it immediately. Alternatively, select the mesh and control, make the control active, then choose **Connect Selected Geometry** in its Properties or the **OpenXSI** sidebar. Use the control's Data row in the XSI Explorer to open its editor. The **Connected Controls** sidebar on the target exposes enable switches and timing/sampling settings. Negative/native force amplitudes, mute, range/falloff, flow velocity/viscosity, radius response, animated scalar settings and ordinary keyed Euler transforms are evaluated. Native scalar defaults are retained. Control glyphs are approximations.

Control output is an evaluated Geometry Nodes deformation layer. Original mesh vertex coordinates stay editable; saved rest geometry and initial-velocity attributes are retained. Mesh edits feed the evaluated layer. Disconnect / Restore removes the connection and leaves the authored mesh; disabling Restore or disabling the volume's Save Geometry switch bakes the current output when the last connection is removed. This Save Geometry treatment is an OpenXSI workflow, not a claim about identical native caching internals. Wave and volume deformation do not require a simulation step for every elapsed frame. Point motion has a bounded 500,000 point-substep limit and requires stable topology and single-user meshes. It is not an automatic replacement for native ICE, rigid-body, cloth or hair simulation. Collision handling, general mass calibration, constrained/driver-based transform history and native noise kernels remain outside verified behavior.

Extract from Surface creates actual rational NURBS curves linked to a Blender NURBS surface. Choose U/V, boundary or knot curves in the dialog; edit the connection or disable live rebuilding in the OpenXSI sidebar. The source surface and its transforms are preserved. Trim curves, projected-curve selection and custom/Bezier-knot surface types remain unsupported.

Store in Override acts on the active object and descendants. The nearest enabled owner wins. Use the Hierarchy Overrides sidebar to edit or disable settings. Material variants copy the local shader graphs and preserve original material pointers; original shared mesh material data is retained. Selected Properties supports numeric Object transforms, visibility and numeric custom properties. Existing authored drivers are rejected without replacing them, and original animation actions are retained. Geometry Approximation edits an existing Subdivision Surface modifier if present and restores it when disabled, rather than stacking an extra subdivision. Native groups, render partitions, shader-parameter override sets and arbitrary property inheritance remain different.

For Connect to Projection, choose the source mesh and source UV property, with other target meshes selected. For Connect to Support, choose the support Empty and selected target meshes. The new layers have persistent Object references. Local UV offset/scale/rotation compound with the source definition. Automatic support creation retains the source's coordinate frame and bounds, including rotated/nonuniformly scaled sources. Constrain Support to Bounding Box keeps a support fitted to one mesh; parented supports are handled in parent space. Use Texture Projection Connections in the sidebar to edit or disable the relationships. Zero-scale supports are rejected before target UV creation; cycles and missing sources preserve the last valid UV output.

Contour Stretch UVs accepts an Object-mode polygon selection or selected faces in Edit mode, preserving that mode. Automatic corner detection or four boundary vertex indices define a four-sided patch. The operator creates a new UV layer and preserves existing ones. Boundary geometry changes update the map; disable Live Contour Stretch to freeze it. Unsupported closed, holed or disconnected contours are rejected. The regular native grid case matches all256 face-corner samples; general irregular patches use the documented harmonic counterpart.

Brush Properties edits the real current brush in Weight Paint, Vertex Paint or Sculpt. From Object mode it enters Weight Paint and creates a weight group if needed. It respects Blender5.2's per-mode unified brush settings and uses its actual falloff editor. The active paint view changes to Shaded so weight/color feedback is visible. Painting is tested against actual vertex weights. Native brush units, image-map painting and native stroke output are not certified.

## Native evidence and checks

Softimage2015SP2, version13.2.163.0, was queried through bounded, individually closed SDK workers. Earlier installations and builds were preserved.

- Captured default gravity positions at frames1–7 match within2e-6 at30fps using four semi-implicit substeps per frame.
- Default circular/up Wave geometry matches the captured81-point grid at frames1,2,5,10 within1e-5; native Bezier amplitude-profile samples also match. Other Wave variants are implementation-tested, not native-certified.
- Rectangular Contour Stretch matches all256 recorded native face-corner UV samples with zero measured difference.
- A one-unit translation of an eight-unit native support shifts U by−0.125, matching the live connection test.
- Seven native rational NURBS surface samples match the extraction mathematics; a real connected Blender NURBS curve is separately tested for live control-point updates.
- Native Override.AddParameterEntry2 authoring is confirmed. Native raw source values remain authored while entry values differ; this fixture does **not** establish native evaluated render/viewport precedence. Blender hierarchy precedence and reversible effects have their own tests.

The release passes207 operation/data checks,50 preservation and save/reopen checks,32 native comparison checks, and the recorded self-closing desktop checks. Desktop coverage includes actual native-order menu selection, painting, weight falloff, all three brush modes, control creation Undo/Redo, and confirmation of the extraction, override, support and contour dialogs. Preview captures are from the running build. These checks are distinct from a manual all-dialog native comparison, which was not performed.

All12 inherited modeling/workflow suites pass. Additional final suites cover the new operations/native replay/preservation plus inherited texture workflows, material manager/properties, camera rig and visibility/color behavior. Two historical assertions that those operations must stay disabled were updated to the new implementations; native catalog order checks remain unchanged.

Blender's essential-brush browser attempted thumbnail-cache writes outside the test workspace. The sandbox denied those cache writes; brush activation, UI drawing and painting passed. No permission expansion or home-directory cache workaround was used.

## Coverage and remaining differences

The resumed list now has **22 enabled,0 disabled** entries. The wider historical Model/shared catalog is376/397 mapped, with21 unrelated legacy disabled entries listed in MODELING-REMAINING.md. The historical ledger had retained a broader43-entry list while the deferred22 were a narrower implementation list; it is now explicit. This release does not claim complete modeling coverage.

Runtime audit:1339 routes,777 mapped counterparts. Fully native-certified routes remain0. Mapping and the bounded native cases above are not full content/appearance/engine parity. The CSV provides per-operation limits; glyphs, complete native property layouts, native solver internals, trimming, native brush semantics, projection corner-picking and complete override precedence still differ.

Blender5.2 remains the baseline. The existing5.3 planning note is preserved. Earlier releases and user-created files remain in place. Live updates require an OpenXSI session; saved evaluated attributes/geometry remain in the file, while plain Blender does not run these Python handlers automatically.
