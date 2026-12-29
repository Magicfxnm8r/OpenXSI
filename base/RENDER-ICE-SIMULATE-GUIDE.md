# Render, ICE and Simulate — OpenXSI 0.13

Run Launch-OpenXSI.cmd. The launcher uses an isolated profile and does not save its menu-theme changes into normal Blender preferences. Older release folders remain available. Keep each release folder intact.

## Appearance and menu structure

Render, ICE and Simulate now show their reference submenus from both the top menu and left workflow strip. Main group order was compared with the installed Softimage 2015 SP2 application. Menus use lighter gray backgrounds, concise captions, and workflow-colored section bars. Render's single-click Materials, Shader, Ambience and Preview entries now appear and dispatch correctly. Native Blender controls remain in the popups; this is not a pixel-perfect XSI skin.

With the pointer over a 3D viewport or the left strip, use 1 Model, 2 Animate, 3 Render, 4 ICE, Ctrl+4 Simulate, Ctrl+2 Hair. These take precedence over Blender's number-key commands in Object/Mesh contexts. Hair is still its existing reference menu, not newly implemented hair tools. Other editor areas keep their own keymaps.

Some historic shader-slot submenu listings were absent from the reference catalog. Those menus now contain explicitly labeled **Blender equivalents**, not invented Softimage shader entries. Supplemental Geometry Nodes and physics options are labeled Blender. Original commands without an implementation remain disabled and marked unavailable. Menu coverage means an explicit dispatch path, not exact XSI behavior or universal selection compatibility.

## Render

- **Get > Material / Shader > Surface:** creates a new Blender material and assigns it to the active mesh or curve's active material slot. Phong, Blinn, Cook-Torrance and Strauss use Principled BSDF approximations; Lambert uses Diffuse, Constant uses Emission, Anisotropic adjusts Principled anisotropy. Architectural uses a transmission/glass approximation; Car Paint uses a metallic approximation. These are not the original shader models. Volume uses Principled Volume. UnAssign clears all material slots on the object's geometry; shared mesh data can affect other linked objects. Make Material Local copies the active material.
- **Modify > Materials / Shader:** compact material popup. **Ambience:** World/background controls. Create a World if the scene has none. More involved node editing is available through Shader Editor entries.
- **Textures / Clips:** load Blender image datablocks or add Image Texture nodes. Nodes are not automatically connected; connect them in the Shader Editor. Bump, Displacement and Light Path submenu tools likewise add unconnected nodes. UV Editor replaces the projection editor entry; XSI texture projection and source/clip systems are not recreated.
- **Render > Scene Options:** resolution, frame range, file format/path, transparency. **Renderer Options:** engine, Cycles samples/denoising/device, color management. **Pass Options:** active View Layer and supported output channels. Settings popups edit live scene settings and close when clicked away.
- **Current Frame:** render the current View Layer through the scene camera. **Current Pass:** render the animation frame range for the current View Layer. **All Passes:** animation for enabled View Layers. **Current Frame (All Passes):** current frame for enabled layers. Rendering uses the scene's camera and render engine, not necessarily the camera locally selected in a viewport. Configure output path before animation rendering.
- **Regions > Region Tool:** Blender camera render border. Use it in a camera viewport. Refresh renders the current frame/layer. Save Region Image As saves the Blender Render Result using scene image-output settings; it is not an independent XSI render-region buffer. All Options / Active Viewport Options open the corresponding Blender scene/engine settings, not XSI region-specific options.
- **Preview:** rendered viewport shading, not XSI's shaderball preview.
- **Pass > Edit:** Empty creates an empty Blender View Layer, Duplicate copies the current layer, Depth copies the current layer and enables Z output. Empty may exclude scene collections until configured. Delete removes the current layer but preserves at least one. These are View Layers, not complete XSI passes with independent renderer settings. Sky initialization enables World nodes and does not create an XSI physical sky.
- **Partition:** named top-level Blender collections. New/Add links selected objects; Remove unlinks them, retaining scene membership when necessary. Objects may remain in other collections. These are not exclusive per-pass XSI partitions.

## ICE

The original Particles, Deform, Kinematics and CrowdFX menu groups are represented. This release does not load ICE trees or execute ICE compounds, Lagoa, Syflex or CrowdFX.

Under **Blender > Geometry Nodes**:

- **New Geometry Tree:** adds a passthrough Geometry Nodes modifier to the active mesh.
- **Static Point Scatter:** distributes points on faces and instances small icospheres. This replaces the evaluated output with static instances; it does not emit particles over time or preserve an emitter surface in the output. Change density in the dialog.
- **Simulation Zone Template:** creates paired Simulation Input/Output with geometry state feedback. It is a starting graph, not a gravity, fluid or collision solver.
- **Open ICE Tree / Geometry Nodes:** opens Blender's node editor in the target viewport; use the viewport contents selector to return to a 3D view. Select the appropriate modifier/group there to edit it.

**Deform > Create:** Transform Mesh adds a Transform Geometry node; Turbulize Mesh adds a noise-driven Set Position graph. Change their node inputs in Geometry Nodes. Deformer Template adds a passthrough graph. Bend and Smooth use editable native modifiers; Deform by Curve uses a Curve modifier. These native modifiers are not ICE node compounds.

**Kinematics > Constrain:** Orientation, Pose, Position, Closest Surface and Look At create Blender object constraints with a named target. Select the constrained object first; choose another valid target in the dialog. Closest Surface requires a mesh target. Constraint axes, spaces and offsets can differ from XSI.

## Simulate

- **Force:** Attractor uses negative Force, Drag uses Drag, Eddy/Vortex use Vortex, Fan/Wind use Wind, Turbulence uses Turbulence. They are Blender fields with Blender-specific behavior. Toric stays unavailable. Gravity edits scene gravity rather than creating an XSI gravity object. Fields affect compatible native simulations; they do not automatically affect the Geometry Nodes template.
- **Create > Rigid Body:** Active/Passive configures the active mesh in Object mode. Mass, friction and restitution are available. Environment / Edit Simulation Properties controls world frame range and substeps.
- **Rigid Constraint:** select exactly two mesh objects that already have rigid bodies. Hinge, Ball and Socket, Spring, Slider and Fixed add native constraints at the 3D cursor. Move the cursor to the desired pivot first. Spring creates a Generic Spring constraint with native defaults; adjust limits and spring settings in Blender Physics properties.
- **Create > Cloth / Soft Body > From Selection:** adds the native modifier to the active mesh. Subdivide geometry appropriately before simulation. Defaults differ from XSI. **Modify > Cloth / Soft Body > Blender Options > Physics Options** exposes common settings. Set Obstacle adds Collision to the active mesh. Bake/free/cache controls remain in Blender Physics properties.
- **Modify > Rigid Body:** edits active body mass/friction/restitution or removes its rigid-body behavior. It does not implement XSI initial-state/compound tools.
- **Deform:** uses the existing native modifier and component-transform equivalents. **Shader** opens the material popup.

Save the scene as .blend to retain these settings, modifiers, constraints and node graphs.

## Validation and current limits

Blender 5.2 checks cover seven material graphs, assignment/copy/removal, collections and view layers, force creation, all five rigid constraint types, active/passive bodies, an actual gravity simulation, cloth/soft-body/collision modifier creation, evaluated Geometry Nodes trees and scatter instances, image loading and shader nodes, and a camera render saved and reopened at the expected resolution. Visual checks compare the three main menu groupings with installed XSI and exercise toolbar dispatch/shortcuts. They do not validate every XSI preset, shader output, simulation scenario, or every possible mesh.

See WORKFLOW-MENU-GAPS.md for exact unmapped paths and missing reference branches, and WORKFLOW-MENU-COVERAGE.csv for mappings. Renderer-specific exports, mental ray photon/contour/lightmap behavior, original ICE particle presets, CrowdFX, Lagoa, Syflex, third-party XSI plug-ins and many advanced controls remain unsupported.

Reference: [Softimage interface and toolbar shortcuts](https://download.autodesk.com/global/docs/softimage2014/en_us/userguide/files/ui_intro.htm), [render options](https://download.autodesk.com/global/docs/softimage2014/en_us/userguide/files/renderoptions_managing_AccessingRenderOptions.htm). The installed application was used for the main menu layout comparison; these links supplement that comparison.
