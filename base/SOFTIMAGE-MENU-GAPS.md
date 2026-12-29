# Softimage menu gaps in Open XSI - Blender 0.423

This is a snapshot of the supplied reference catalog and screenshot-based interface additions. It is not a claim to enumerate every menu in every Softimage installation or installed plug-in.

The catalog contains 1339 unique command paths: 779 have explicit Blender command/toggle mappings; 560 remain disabled reference entries. Menu branches and screenshot-only additions are counted separately.

A disabled reference entry is visually represented by a label, but has no working action at that exact menu path. Related controls may exist elsewhere; for example, Group/Clusters/Freeze have right-panel implementations even when a similar catalog command is still disabled. These are current implementation gaps, not a finding that Blender can never implement them.

## Screenshot-based items without a working equivalent

- Stereo Cameras: selecting a stereo viewport camera
- Spot Lights: looking through a spot light
- Custom Displays: XSI custom display host
- Sequencer Camera
- Schematic
- Object View as a separate XSI display
- XSI Explorer as a distinct editor
- Lip Sync
- Shape Manager as an XSI editor
- Texture Layer Editor
- Weight Editor as an XSI editor
- Netview
- Fx Viewer
- Fx Operator Selector
- Override Object Properties (per-viewport XSI semantics)
- Fast Manipulation
- Fast Playback
- Mixer Ghosting
- Animation Ghosting
- Skeleton / IK / FK Ghosting
- Construction Mode Display
- Bounding Box per-viewport override
- Depth Cue
- Hidden Line Removal
- Textured Decal
- Realtime Shaders (XSI)
- Proportional custom curve/bias editor, Slide on Surface and surface U/V controls
- Edge/polygon clusters, dedicated working plane, component constraints and Immediate mode
- XSI marked-parameter keying, XSI project settings and XSI scene/compound compatibility
- Species / Exocortex and Softimage Redshift plug-in menu integration (not implemented in this Blender mod)

## Available through Blender equivalents, with different behavior

- ICE Tree uses Geometry Nodes; it does not load or execute XSI ICE compounds.
- Animation Mixer uses NLA; Camera Sequencer Editor uses the Video Sequencer, not XSI sequencer-camera behavior.
- Fx Tree uses Blender Compositor; Render Tree uses Shader Editor; Texture Editor uses UV Editor.
- Explorer uses Outliner; Browser uses File Browser; Animation Editor uses the inherited custom Fcurve Editor over Blender animation data.
- Shaded, Textured and High Quality use Blender Solid, Material Preview and Rendered modes. They do not recreate XSI viewport renderers.
- Group uses collections; point Clusters use vertex groups; Freeze applies transforms and Freeze M converts geometry.

## Disabled reference entries by family

| Menu family | Disabled command entries |
| --- | ---: |
| Animate | 87 |
| Display | 12 |
| Edit | 15 |
| Face Robot | 5 |
| File | 44 |
| Hair | 59 |
| Help | 18 |
| ICE | 169 |
| Model | 18 |
| Property | 1 |
| Render | 43 |
| Simulate | 24 |
| View | 62 |
| Window | 3 |

## Full disabled reference command list

### Animate

- Animate > Actions > Apply > Paste Action...
- Animate > Actions > Apply > Reconnect Animation Mixer
- Animate > Actions > Store > Animated Parameters - Fcurves & Expressions
- Animate > Actions > Store > Character Key Set - Animation or Current Values
- Animate > Actions > Store > Character Key Set - Current Values
- Animate > Actions > Store > Character Key Set - Fcurves
- Animate > Actions > Store > Keyable Parameters - All Sources
- Animate > Actions > Store > Marked Parameters - All Sources
- Animate > Actions > Store > Transformations - All Sources
- Animate > Create > Character > Biped - Define Step Marks
- Animate > Create > Character > Biped - Deform Motion
- Animate > Create > Character > Biped Dog Leg Guide
- Animate > Create > Character > Biped Guide
- Animate > Create > Character > Biped Tags > Center of Gravity
- Animate > Create > Character > Biped Tags > Left Foot
- Animate > Create > Character > Biped Tags > Right Foot
- Animate > Create > Character > Constraints Outside Model Boundaries > Activate
- Animate > Create > Character > Constraints Outside Model Boundaries > Deactivate
- Animate > Create > Character > Constraints Outside Model Boundaries > Remove
- Animate > Create > Character > Constraints Outside Model Boundaries > Select
- Animate > Create > Character > Hierarchy from Guide
- Animate > Create > Character > Quadruped Guide
- Animate > Create > Character > Rig from Biped Dog Leg Guide
- Animate > Create > Character > Rig from Biped Guide
- Animate > Create > Character > Rig from Quadruped Guide
- Animate > Create > Curve > Blend
- Animate > Create > Curve > Draw Cubic by Knot Points
- Animate > Create > Curve > Extract Segment
- Animate > Create > Curve > Extract from Edges
- Animate > Create > Curve > Extract from Subcurves
- Animate > Create > Curve > Extract from Surface
- Animate > Create > Curve > Fillet Intersection
- Animate > Create > Curve > Fit on Curve
- Animate > Create > Curve > Intersect Surfaces
- Animate > Create > Curve > Merge
- Animate > Create > Curve > Sketch
- Animate > Create > Parameter > Custom Property Wizard
- Animate > Create > Parameter > New DisplayInfo from Marked Parameters
- Animate > Create > Skeleton > Align Root to First Bone
- Animate > Create > Skeleton > Align Root to First Bone When Drawing
- Animate > Create > Skeleton > Chain Preferred Axis
- Animate > Create > Skeleton > Chain Up-Vector
- Animate > Create > Skeleton > Create Spine
- Animate > Create > Skeleton > Create Tail
- Animate > Create > Skeleton > Draw Bones
- Animate > Create > Skeleton > SI|3D Skeleton Drawing
- Animate > Deform > Deform > Bulge
- Animate > Deform > Deform > Cluster Center
- Animate > Deform > Deform > Fold
- Animate > Deform > Deform > Footprints (ice)
- Animate > Deform > Deform > Quick Stretch
- Animate > Deform > Deform > Shape Jitter
- Animate > Deform > Deform > by Spine
- Animate > Deform > Deform > by Surface
- Animate > Deform > Deform > by Volume
- Animate > Deform > Envelope > Associate Bounding Volume > Exclusive
- Animate > Deform > Envelope > Associate Bounding Volume > Inclusive
- Animate > Deform > Envelope > Associate Bounding Volume > Limit
- Animate > Deform > Envelope > Create Symmetry Mapping Template
- Animate > Deform > Envelope > Mirror Weights
- Animate > Deform > Envelope > Reassign Locally
- Animate > Deform > Envelope > Remove Deformers
- Animate > Deform > Envelope > Reset Actor
- Animate > Deform > Envelope > Set Reference Poses
- Animate > Deform > Shape > Convert Shape Reference Mode...
- Animate > Deform > Shape > Deform Keys > Apply Deform Key
- Animate > Deform > Shape > Deform Keys > Link Deform with Orientation...
- Animate > Deform > Shape > Deform Keys > Link Deform with...
- Animate > Deform > Shape > Deform Keys > Save Deform Key
- Animate > Deform > Shape > Preferences...
- Animate > Tools > Devices > Disable All Devices
- Animate > Tools > Devices > Enable All Devices
- Animate > Tools > Devices > Manage Device Drivers
- Animate > Tools > Devices > Start Capture
- Animate > Tools > Devices > Stop Capture
- Animate > Tools > Import > Export > Export Action
- Animate > Tools > Import > Export > Export Mixer
- Animate > Tools > Import > Export > Import Action
- Animate > Tools > Import > Export > Import Mixer (replace)
- Animate > Tools > Import > Export > Import Referenced Action
- Animate > Tools > MOTOR > Load Motion
- Animate > Tools > MOTOR > Mocap to Rig
- Animate > Tools > MOTOR > Rig to Rig
- Animate > Tools > MOTOR > Save Motion
- Animate > Tools > MOTOR > Tag Rig
- Animate > Tools > Plot > Cache Manager...
- Animate > Tools > Plot > Shearing and SRT

### Display

- Display > Attributes > Display > ICE Attributes
- Display > Attributes > Knots
- Display > Attributes > NURBS Boundaries
- Display > Attributes > Points
- Display > Attributes > Unselected Clusters (except Sample)
- Display > Attributes > Unselected Tag Points
- Display > Attributes > User Keywords
- Display > Attributes > Weight Points
- Display > Hide Texture Supports
- Display > Objects > Texture Controls
- Display > Show Texture Supports
- Display > Unhide All Polygon Clusters

### Edit

- Edit > Create Cluster with Center
- Edit > Create Non-Overlapping Cluster
- Edit > Delete All
- Edit > Delete Selected Permanent
- Edit > Duplicate > Instantiate Options...
- Edit > Duplicate > Instantiate > Duplicate Using Geometry Approx. (Poly. Mesh only)
- Edit > Duplicate > Instantiate > Duplicate > Instantiate Options...
- Edit > Duplicate > Instantiate > Duplicate > Instantiate from Animation
- Edit > Model > Update Referenced Model
- Edit > Operator > Add Input (Loft and Curves-to-Mesh only)
- Edit > Operator > Freeze Generator & Delete Inputs
- Edit > Operator > Hide > Unhide Generator Inputs
- Edit > Operator > Remove Input (Loft and Curves-to-Mesh only)
- Edit > Operator > Select Generator Inputs
- Edit > Operator > Substitute Input

### Face Robot

- Face Robot > Enable Face Robot
- Face Robot > Face Robot Help...
- Face Robot > Face Robot Layout
- Face Robot > Face Robot Wiki...
- Face Robot > Softimage Layout

### File

- File > Add-On > Edit...
- File > Add-On > Install...
- File > Add-On > Package Location...
- File > Add-On > Package...
- File > Add-On > UnInstall...
- File > Alembic > Export Alembic...
- File > Alembic > Import Alembic...
- File > Crosswalk > Export FBX...
- File > Crosswalk > Import FBX...
- File > Export > Export FBX...
- File > Export > Export Redshift Proxy... [add-on]
- File > Export > IGES File...
- File > Export > Model...
- File > Export > Obj File...
- File > Export > dotXSI...
- File > External Files...
- File > Import > Acclaim File...
- File > Import > Biovision File...
- File > Import > EPS File...
- File > Import > FaceRobot Shape Animation Rig
- File > Import > IGES File...
- File > Import > Import FBX...
- File > Import > Model...
- File > Import > Obj File...
- File > Import > Referenced Model...
- File > Import > dotXSI...
- File > Interaction Mode...
- File > Keyboard Mapping...
- File > Merge...
- File > Migrate Preferences...
- File > New Project...
- File > Plug-in Manager...
- File > Project Manager...
- File > Save Backup
- File > Send to 3ds Max > Update current 3ds Max scene
- File > Send to Maya > Add to current Maya scene
- File > Send to Maya > Preferences...
- File > Send to Maya > Select previously sent objects
- File > Send to Maya > Send as new Maya scene
- File > Send to Maya > Update current Maya scene
- File > Send to Mudbox > Add to current Mudbox scene
- File > Send to Mudbox > Select previously sent objects
- File > Send to Mudbox > Send as new Mudbox scene
- File > Send to Mudbox > Update current Mudbox scene

### Hair

- Hair > Create > Dynamics
- Hair > Create > Forces > Attractor
- Hair > Create > Forces > Drag
- Hair > Create > Forces > Eddy
- Hair > Create > Forces > Fan
- Hair > Create > Forces > Gravity
- Hair > Create > Forces > Toric
- Hair > Create > Forces > Turbulence
- Hair > Create > Forces > Vortex
- Hair > Create > Forces > Wind
- Hair > Create > Hair > From Curves
- Hair > Create > Hair > From Selection
- Hair > Display > Fix
- Hair > Display > Render Hairs > 10%
- Hair > Display > Render Hairs > 100% (Show All)
- Hair > Display > Render Hairs > 25%
- Hair > Display > Render Hairs > 5%
- Hair > Display > Render Hairs > 50%
- Hair > Display > Render Hairs > 75%
- Hair > Display > Render Hairs > 80%
- Hair > Display > Render Hairs > 90%
- Hair > Display > Render Hairs > Show Render Hairs
- Hair > Display > Stretchy
- Hair > Display > Style
- Hair > Modify > Brush
- Hair > Modify > Clump
- Hair > Modify > Comb > Along Negative X Axis
- Hair > Modify > Comb > Along Negative Y Axis
- Hair > Modify > Comb > Along Negative Z Axis
- Hair > Modify > Comb > Along Normals
- Hair > Modify > Comb > Along X Axis
- Hair > Modify > Comb > Along Y Axis
- Hair > Modify > Comb > Along Z Axis
- Hair > Modify > Comb > Away from Camera View A
- Hair > Modify > Comb > Away from Camera View B
- Hair > Modify > Comb > Away from Camera View C
- Hair > Modify > Comb > Away from Camera View D
- Hair > Modify > Comb > Recomb
- Hair > Modify > Copy Style
- Hair > Modify > Cut
- Hair > Modify > Environment > Apply Force
- Hair > Modify > Environment > Set Obstacle
- Hair > Modify > Interpolation > Merge
- Hair > Modify > Interpolation > Shatter
- Hair > Modify > Interpolation > Split
- Hair > Modify > Length > Attenuate
- Hair > Modify > Length > Pop Selected Hairs
- Hair > Modify > Length > Pop Zero Hairs
- Hair > Modify > Length > Resample Stretched Hairs
- Hair > Modify > Puff > Puff Roots
- Hair > Modify > Puff > Stand On End
- Hair > Modify > Rotate > Around Cursor
- Hair > Modify > Rotate > Around Root
- Hair > Modify > Rotate > Around Tip
- Hair > Modify > Scale
- Hair > Modify > Shader
- Hair > Modify > Surf Lock > Lock
- Hair > Modify > Surf Lock > Unlock
- Hair > Modify > Transfer Map

### Help

- Help > 1-Minute Startup Movies
- Help > About Autodesk Softimage...
- Help > Communities > AREA Discussion Forums
- Help > Communities > AREA Product Community
- Help > Communities > Facebook
- Help > Customer Involvement Program...
- Help > Desktop Analytics...
- Help > Learning Path
- Help > Resources and Tools > Mental Ray Help
- Help > Resources and Tools > Syflex Help
- Help > Services and Support
- Help > Softimage Help
- Help > Softimage Home Page
- Help > Softimage Learning Channel
- Help > Softimage SDK Help
- Help > Softimage Wiki
- Help > Try Other Autodesk Products
- Help > What's New

### ICE

- ICE > CrowdFX > Actors > Edit > Inspect Actor Proxies...
- ICE > CrowdFX > Actors > Get Actor > Default Pedestrian
- ICE > CrowdFX > Actors > Get Actor > Get From Scene
- ICE > CrowdFX > Actors > Get Actor > Import Model
- ICE > CrowdFX > Crowd > Create > Add Emitter(s) From Selection
- ICE > CrowdFX > Crowd > Create > Add Goal
- ICE > CrowdFX > Crowd > Create > Add Path
- ICE > CrowdFX > Crowd > Create > Add Terrain
- ICE > CrowdFX > Crowd > Create > Draw Directional Emitter
- ICE > CrowdFX > Crowd > Create > Draw Wall
- ICE > CrowdFX > Crowd > Edit > Select Current Crowd
- ICE > CrowdFX > Crowd > Edit > Set As Current Crowd
- ICE > CrowdFX > Crowd > Edit > Show > Hide Emitters
- ICE > CrowdFX > Crowd > Edit > Show > Hide PolyMesh Copies
- ICE > CrowdFX > Crowd > Edit > Show > Hide Walls
- ICE > CrowdFX > Crowd > Export > Export Crowd as FBX (Geometry Pointcache)
- ICE > CrowdFX > Crowd > Export > Export Crowd as FBX (Null Rig and Geometry)
- ICE > CrowdFX > Crowd > Export > Export Crowd as FBX (Null Rig)
- ICE > CrowdFX > Simulation > Create > New Basic Crowd
- ICE > CrowdFX > Simulation > Create > New Crowd with Collision Avoidance
- ICE > CrowdFX > Simulation > Create > New Pedestrian Crowd
- ICE > CrowdFX > Simulation > Create > New Stadium Crowd
- ICE > CrowdFX > Simulation > Edit > Inspect Collision Avoidance...
- ICE > CrowdFX > Simulation > Edit > Inspect Crowd Simulation Tree
- ICE > CrowdFX > Simulation > Edit > Inspect Emitter...
- ICE > CrowdFX > Simulation > Edit > Inspect Init. Animations...
- ICE > CrowdFX > Simulation > Edit > Inspect Init. Collision Avoidance...
- ICE > CrowdFX > Simulation > Edit > Select Crowd Simulation Tree
- ICE > Deform > Create > Lagoa Fluid Shaper
- ICE > Deform > Create > Sculpt
- ICE > Deform > Create > Subframe Deformation
- ICE > Deform > Simulate > Footprints
- ICE > Deform > Simulate > Lagoa Cloth Mesh
- ICE > Deform > Simulate > Syflex Cloth
- ICE > Kinematics > Constrain > Turret
- ICE > Kinematics > Effects > Remove Particles Constraint
- ICE > Kinematics > Effects > Transform Objects by Particles
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Advect Points
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Delete by Density
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Density Color Gradient
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Duplicate and Stretch
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Point Duplicator
- ICE > Particles > After Emission > Lagoa Particles > Cached Sim Post Effect > Velocity Color Gradient
- ICE > Particles > After Emission > Lagoa Particles > Color From Gradient Data
- ICE > Particles > After Emission > Lagoa Particles > Substep Data to Strands
- ICE > Particles > After Emission > Lagoa Particles > Transform Constraint
- ICE > Particles > After Emission > Particles > Add Curl Noise
- ICE > Particles > After Emission > Particles > Align on Velocity
- ICE > Particles > After Emission > Particles > Align to Camera
- ICE > Particles > After Emission > Particles > Control Instance Animation
- ICE > Particles > After Emission > Particles > Delete At Age Limit
- ICE > Particles > After Emission > Particles > Kill Particles
- ICE > Particles > After Emission > Particles > Modify Color
- ICE > Particles > After Emission > Particles > Modify Color at Age Limit
- ICE > Particles > After Emission > Particles > Roll Particles
- ICE > Particles > After Emission > Particles > Spawn Trails
- ICE > Particles > After Emission > Particles > Spin Particles
- ICE > Particles > After Emission > Particles > State Machine > Add State
- ICE > Particles > After Emission > Particles > State Machine > Distance to Surface Trigger
- ICE > Particles > After Emission > Particles > State Machine > Every Nth Particle Trigger
- ICE > Particles > After Emission > Particles > State Machine > Inside Geometry Trigger
- ICE > Particles > After Emission > Particles > State Machine > Particle Age Trigger
- ICE > Particles > After Emission > Particles > State Machine > Particle ID Trigger
- ICE > Particles > After Emission > Particles > State Machine > Particle Position Trigger
- ICE > Particles > After Emission > Particles > State Machine > Particle Reached Age Limit Trigger
- ICE > Particles > After Emission > Particles > State Machine > Particle Velocity Trigger
- ICE > Particles > After Emission > Particles > State Machine > Random Probability Trigger
- ICE > Particles > After Emission > Particles > State Machine > Visibility From Camera Trigger
- ICE > Particles > After Emission > Particles > State Machine > Weightmap Value Trigger
- ICE > Particles > After Emission > Particles > Stick to Location
- ICE > Particles > After Emission > Particles > Turbulize Velocity
- ICE > Particles > After Emission > Strands > Align To Particle Trajectory
- ICE > Particles > After Emission > Strands > Constrain Strand Length
- ICE > Particles > After Emission > Strands > Generate Strand Trails
- ICE > Particles > Collision > Lagoa Particles > Add Passive Body
- ICE > Particles > Collision > Lagoa Particles > Remove Passive Body
- ICE > Particles > Collision > Lagoa Particles > Set Collision Data
- ICE > Particles > Collision > Particles > Align to Surface
- ICE > Particles > Collision > Particles > Bounce off Surface
- ICE > Particles > Collision > Particles > Delete by Volume
- ICE > Particles > Collision > Particles > Delete on Collision
- ICE > Particles > Collision > Particles > Flow along Curve
- ICE > Particles > Collision > Particles > Flow around Surface
- ICE > Particles > Collision > Particles > Slide on Surface
- ICE > Particles > Collision > Particles > Spawn on Collision
- ICE > Particles > Collision > Particles > Stick to Surface
- ICE > Particles > Collision > Strands > Add Geometry
- ICE > Particles > Collision > Syflex > Add Collide Capsule
- ICE > Particles > Collision > Syflex > Add Collide Mesh
- ICE > Particles > Collision > Syflex > Add Collide Plane
- ICE > Particles > Collision > Syflex > Add Collide Self
- ICE > Particles > Collision > Syflex > Add Collide Sphere
- ICE > Particles > Create > Lagoa Particles > Jello
- ICE > Particles > Create > Lagoa Particles > Mesh Advection
- ICE > Particles > Create > Lagoa Particles > Pouring Liquid
- ICE > Particles > Create > Lagoa Particles > Sticky Paste
- ICE > Particles > Create > Lagoa Particles > Surface Tension
- ICE > Particles > Create > Lagoa Particles > Throw Breakable Structure
- ICE > Particles > Create > Lagoa Particles > Throw Elastic Clusters
- ICE > Particles > Create > Lagoa Particles > Volume Emission
- ICE > Particles > Create > Particles > Basic Emission
- ICE > Particles > Create > Particles > Basic Fire
- ICE > Particles > Create > Particles > Blast
- ICE > Particles > Create > Particles > Bubbles
- ICE > Particles > Create > Particles > Cigarette Smoke
- ICE > Particles > Create > Particles > Falling Leaves
- ICE > Particles > Create > Particles > Rigid Bodies
- ICE > Particles > Create > Particles > Splash from Surface Collision
- ICE > Particles > Create > Particles > Trail at Surface Intersection
- ICE > Particles > Create > Polygonizer > Lagoa Fluid Shaper
- ICE > Particles > Create > Polygonizer > Surface from Point Cloud
- ICE > Particles > Create > Strands > Dynamic Strands
- ICE > Particles > Create > Strands > Growing Strands
- ICE > Particles > Create > Strands > Strands Trails
- ICE > Particles > Force > Lagoa Particles > Inspect Air Density...
- ICE > Particles > Force > Lagoa Particles > Inspect Gravity...
- ICE > Particles > Force > Particles > Coagulate
- ICE > Particles > Force > Particles > Drag
- ICE > Particles > Force > Particles > Gravity
- ICE > Particles > Force > Particles > Neighboring
- ICE > Particles > Force > Particles > Null Controller
- ICE > Particles > Force > Particles > Point
- ICE > Particles > Force > Particles > Wind
- ICE > Particles > Force > Strands > Drag
- ICE > Particles > Force > Strands > Gravity
- ICE > Particles > Force > Syflex > Damp Air
- ICE > Particles > Force > Syflex > Nail Null
- ICE > Particles > Force > Syflex > Volume
- ICE > Particles > Force > Syflex > Wind
- ICE > Particles > Model Library > Lagoa Particles > Lagoa Flexible Structure
- ICE > Particles > Model Library > Lagoa Particles > Lagoa Inelastic
- ICE > Particles > Model Library > Lagoa Particles > Lagoa Mesh Hanging
- ICE > Particles > Model Library > Lagoa Particles > Lagoa Simulate Mesh
- ICE > Particles > Model Library > Model Library > Asteroid Impacts
- ICE > Particles > Model Library > Model Library > Candle
- ICE > Particles > Model Library > Model Library > Cigarette
- ICE > Particles > Model Library > Model Library > Layered Fumes
- ICE > Particles > Model Library > Model Library > Particle Spawning Fireworks
- ICE > Particles > Model Library > Model Library > Polymesh to Dust
- ICE > Particles > Model Library > Strands > Dynamic Hair
- ICE > Particles > Model Library > Strands > Particle Strands Fish
- ICE > Particles > Model Library > Strands > Particle Strands Seaweed
- ICE > Particles > On Emission > Lagoa Particles > Color Gradient Axis
- ICE > Particles > On Emission > Lagoa Particles > Color Gradient XYZ
- ICE > Particles > On Emission > Lagoa Particles > Lagoa Resolution to Substeps
- ICE > Particles > On Emission > Particles > Emit from Weightmap
- ICE > Particles > On Emission > Particles > Limit Time Range
- ICE > Particles > On Emission > Particles > Offset Emitter
- ICE > Particles > On Emission > Particles > Randomize Color
- ICE > Particles > On Emission > Particles > Randomize Direction
- ICE > Particles > On Emission > Particles > Randomize Mass
- ICE > Particles > On Emission > Particles > Randomize Size
- ICE > Particles > On Emission > Particles > Randomize Speed
- ICE > Particles > On Emission > Particles > Set Age Limit
- ICE > Particles > On Emission > Particles > Use Instance Geometry
- ICE > Particles > On Emission > Strands > Bend
- ICE > Particles > On Emission > Strands > Create Strands
- ICE > Particles > On Emission > Strands > Curl
- ICE > Particles > On Emission > Strands > Segment Size Mode
- ICE > Particles > On Emission > Strands > Turbulize
- ICE > Particles > Simulation > Cache Manager...
- ICE > Particles > Simulation > Inspect Emitter...
- ICE > Particles > Simulation > Inspect Environment
- ICE > Particles > Simulation > Inspect Simulation Node...
- ICE > Particles > Simulation > Inspect Simulation Root...
- ICE > Particles > Simulation > Load Cache from Selection
- ICE > Particles > Simulation > Remove Initial State
- ICE > Particles > Simulation > Save Cache on Selection
- ICE > Particles > Simulation > Set Initial State

### Model

- Model > Get > Primitive > Geometry Shader Primitive
- Model > Get > Primitive > Light > Light Rig from Image
- Model > Get > Primitive > Model > Biped - Rig
- Model > Get > Primitive > Model > Biped - SI|3D Skeleton
- Model > Get > Primitive > Model > Biped - Skeleton
- Model > Get > Primitive > Model > Quadruped - Rig
- Model > Get > Primitive > Model > Skeleton - Man - Basic
- Model > Get > Primitive > Model > Skeleton - Man - Complete
- Model > Get > Primitive > Model > Skeleton - Woman - Basic
- Model > Get > Primitive > Model > Skeleton - Woman - Complete
- Model > Get > Primitive > Stand-in
- Model > Modify > Deform > Footprints (ICE)
- Model > Modify > Model > Advanced > Commit To Reference
- Model > Modify > Surf. Mesh > Clean
- Model > Modify > Surf. Mesh > Delete Trim
- Model > Modify > Surf. Mesh > Extend to Curve
- Model > Modify > Surf. Mesh > Snip
- Model > Modify > Surf. Mesh > Trim by Projection

### Property

- Property > Synoptic

### Render

- Render > Get > Clip > Create Clip from Source > XSI source > clip system unavailable
- Render > Get > Clip > Delete Unused Image Sources
- Render > Get > Clip > Delete Unused Image Sources and Clips
- Render > Get > Shader > Contour > XSI shader system unavailable
- Render > Get > Shader > Lightmap > XSI shader system unavailable
- Render > Get > Shader > Photon (=) > XSI shader system unavailable
- Render > Get > Shader > Photon Volume > XSI shader system unavailable
- Render > Get > Shader > Surface (=) > Ambient Occlusion
- Render > Get > Shader > Surface (=) > Edit Conversions
- Render > Get > Shader > Surface (=) > Toon Host
- Render > Get > Shader > Surface (=) > Toon Paint
- Render > Get > Shader > Surface (=) > Toon Paint Ambient
- Render > Get > Shader > Surface (=) > Toon Paint Highlight
- Render > Get > Shader > Surface (=) > Toon Paint RimLight
- Render > Get > Shader > Surface (=) > Toon Paint Rounded
- Render > Get > Shader > Surface (=) > Toon Paint and Host
- Render > Pass > Edit > New Pass > Based on Layers
- Render > Pass > Edit > New Pass > Caustics
- Render > Pass > Edit > New Pass > Global Illumination
- Render > Pass > Edit > New Pass > Image Based Lighting
- Render > Pass > Edit > New Pass > Isolate Matte
- Render > Pass > Edit > New Pass > Lens Flare
- Render > Pass > Edit > New Pass > More...
- Render > Pass > Edit > New Pass > RGBA Matte
- Render > Pass > Edit > New Pass > Selective Shadow
- Render > Pass > Edit > New Pass > Toon
- Render > Pass > Edit > New Pass > White Matte
- Render > Render > Export > All Passes
- Render > Render > Export > Current Pass
- Render > Render > Export > Selected Object...
- Render > Render > Export > Selected Passes
- Render > Render > Regions > Hide > Unhide
- Render > Render > Regions > Refresh Mode > Camera, Time and Region State
- Render > Render > Regions > Refresh Mode > Interactive
- Render > Render > Regions > Refresh Mode > Manual
- Render > Render > Regions > Region Copy > Active Viewport to All Viewports
- Render > Render > Regions > Region Copy > Active Viewport to Current Pass
- Render > Render > Regions > Region Copy > Active Viewport to Global Renderer
- Render > Render > Regions > Region Copy > Current Pass to Active Viewport
- Render > Render > Regions > Track Selection
- Render > Render > Render > Copy Render Options...
- Render > Render > Render > KA_BatchMaker
- Render > Render > Render > Selected Passes

### Simulate

- Simulate > Create > Cloth > Local Cloth Cluster
- Simulate > Create > Rigid Body > Compound Rigid Body
- Simulate > Create > Rigid Body > Multi Constraint Tool > Ball and Socket
- Simulate > Create > Rigid Body > Multi Constraint Tool > Fixed
- Simulate > Create > Rigid Body > Multi Constraint Tool > Hinge
- Simulate > Create > Rigid Body > Multi Constraint Tool > Slider
- Simulate > Create > Rigid Body > Multi Constraint Tool > Spring
- Simulate > Get > Force > Toric
- Simulate > Modify > Cloth > Apply Force
- Simulate > Modify > Cloth > Disconnect Obstacle > Force > Emitter
- Simulate > Modify > Deform > Bulge
- Simulate > Modify > Deform > Cluster Center
- Simulate > Modify > Deform > Fold
- Simulate > Modify > Deform > Footprints (ice)
- Simulate > Modify > Deform > Quick Stretch
- Simulate > Modify > Deform > Shape Jitter
- Simulate > Modify > Deform > by Spine
- Simulate > Modify > Deform > by Surface
- Simulate > Modify > Deform > by Volume
- Simulate > Modify > Rigid Body > Add Compound Shape...
- Simulate > Modify > Rigid Body > Set Initial State
- Simulate > Modify > Rigid Body > Use Animation as Initial State
- Simulate > Modify > Soft Body > Apply Force
- Simulate > Modify > Soft Body > Disconnect Obstacle > Force > Emitter

### View

- View > Animation > Animation Layer Manager
- View > Animation > Expression Editor
- View > Animation > Lip Sync
- View > Animation > Parameter Connection Editor
- View > Animation > Weight Paint Panel
- View > Compositing > Fx Color Selector
- View > Compositing > Fx Operator Selector
- View > Compositing > Fx Paint Brush List
- View > Compositing > Fx Viewer
- View > Customize Toolbars...
- View > General > Audio Output Monitor
- View > General > Custom Display Host
- View > General > Netview
- View > General > Object View
- View > General > Preset Manager
- View > General > Scene Debugger
- View > General > Schematic
- View > General > Synoptic Editor
- View > ICE > ICE Attribute Editor
- View > ICE > ICE Compound Version Manager
- View > Layouts > 1024 x 768
- View > Layouts > Autohide
- View > Layouts > Camera Sequencer
- View > Layouts > Compositing
- View > Layouts > Default
- View > Layouts > Dual
- View > Layouts > Edit Current Layout
- View > Layouts > Exit Layout Editing
- View > Layouts > Face Robot
- View > Layouts > Save Layouts
- View > Layouts > Tools Development Environment
- View > Manage...
- View > New Custom Relational View
- View > New Custom Shelf...
- View > New Custom Toolbar...
- View > Optional Panels > Hide All
- View > Optional Panels > MCP
- View > Optional Panels > Main Shelf
- View > Optional Panels > Module Menu
- View > Optional Panels > Panel Switcher
- View > Optional Panels > Playback
- View > Optional Panels > Restore Default
- View > Optional Panels > Send To
- View > Optional Panels > Show All
- View > Optional Panels > Timeline
- View > Optional Panels > Timerange
- View > Rendering > Texturing > Copy Render Options
- View > Rendering > Texturing > Render Preview
- View > Rendering > Texturing > Shader Code Editor
- View > Rendering > Texturing > Shader Version Manager
- View > Rendering > Texturing > Shaderball Viewer
- View > Rendering > Texturing > Texture Layer Editor
- View > Scripting > Plugin Manager
- View > Scripting > SDK Explorer
- View > Scripting > Scripted Operator Editor
- View > Toolbars > Camera Sequencer Playcontrols
- View > Toolbars > Camera Sequencer Tools
- View > Toolbars > Main Shelf
- View > Toolbars > Palettes
- View > Toolbars > Panel Switcher
- View > Toolbars > Scripts
- View > Toolbars > Syflex

### Window

- Window > Close All
- Window > Minimize All
- Window > Restore All

## Branches whose reference contents are still missing

- File > Export > Point Oven
- File > Import > Point Oven
- File > Recent Models
- File > Recent Scenes
- View > Layouts > New Blank Layout
- View > Layouts > New Layout From

The accompanying MENU-COVERAGE.csv also lists the mapped entries and their Blender notes. Disabled items may be enabled in a later release after their behavior is implemented and tested.
