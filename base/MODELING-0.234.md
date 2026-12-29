# Open XSI – Blender 0.234: modeling menu implementation pass

**Modeling completion remains in progress.** This build adds 127 working menu routes and restores the Create > Poly. Mesh > Boolean cascade. The current ledger has **296 mapped entries out of 333 catalog leaf paths**, including shared Material and Property menus. **37 commands remain unimplemented and 9 submenu contents remain unrecovered.** A mapped entry may be a bounded Blender counterpart with differences; it is not a statement of full Softimage parity.

Run **Launch-Open-XSI-Blender.cmd**. It uses installed Blender 5.2 and an isolated profile. Earlier 0.232 and 0.233 releases are preserved.

## Implemented in this pass

- Curve profiles: axis extrusion, curve sweep, loft/two-profile construction, axis revolution, and merged polygon output. Axis and signed distance controls are provided. Closed profiles keep a connected side seam. These constructors sample single, unbevelled 3D curves; polygon results retain source curves. The surface-menu constructors that use this backend still produce polygons. Native NURBS generator history is not reproduced.
- Editable NURBS Cone, Cube and Disc primitives; surface Assemble/Merge retain separate NURBS patches in a joined Surface object. Surface U closure, control-grid subdivision/removal, endpoint reparameterization, square-grid U/V transposition and cyclic-U shifting are available. Swap requires a square grid; Shift currently supports U only. Knot changes can alter shape and differ from native knot insertion/removal.
- Curve Sketch, segment extraction, endpoint joining, sampled fit curves, curve merge, endpoint/order controls and cyclic polyline shifting. Native fitting and multiplicity semantics remain different.
- Armature drawing/extrusion/move tools, straight chains, curve-to-chain creation, control shapes, stored poses, rest-pose save/restore, rotation keys, limits, up-vector constraints and symmetry. Spine/Tail currently create straight chains; SI|3D drawing uses Blender tools. Preferred Axis currently resets edit-bone roll, and Preferred Rotation zeros pose rotation. These are explicitly limited counterparts rather than reconstructed XSI solvers.
- Text-to-mesh, annotations, stereo camera settings, six-light boxes and selected-light receiver association.
- Mesh/Surface/Curve deformers, seeded vertex jitter, Hook cluster centers and fitted lattice cages. Relative Mode now makes the component-position fields apply zero-based translation offsets. Native relative rotation/scale modes are not implemented.
- Whole-mesh custom-normal copy/paste with corner-topology validation, automatic/custom normal states and normal rotation. Normal clipboard commands currently use Object mode; normal display settings and normal rotation support mesh editing.
- Tangent/binormal attributes, symmetry-index maps, text properties, face hiding, reversible display overrides, bake settings and a custom-normal Data Transfer counterpart for GATOR. GATOR UV, weight and shape transfers are not implemented by this counterpart.
- AO and toon-style Blender materials, with separate Eevee/Cycles-compatible toon graphs. Native mental ray shader behavior differs.
- Blender collection references: new/empty references, export to a new library, reload, append local, offload/restore, alternative collection resolutions and OpenXSI transform-snapshot import/export. These use .blend/.json, not .emdl/native deltas. Existing library and snapshot files are not overwritten. Exported local originals remain hidden and recoverable.
- Point Oven Morph Property has an MDD Mesh Cache counterpart with header/vertex-count validation. A two-frame binary cache was tested against evaluated vertex positions.

See **MODELING-0.234-ADDITIONS.csv** for every added route and its comparison note, and **MODELING-MENU-COVERAGE.csv** for the complete current modeling ledger.

## Actual Softimage sample geometry

Thirteen geometry-bearing installed model presets now import through a dedicated Softimage 2015 SP2 batch process: Man, Woman, Character Man, both Face presets, Bull, Car, Fish, Horse, Lizard, Male, T_rex and Biped Box. The original installed files are read. Factory asset data is not bundled into the release ZIP.

Imported vertices use **(x, y, z) → (x, −z, y)** to adapt Softimage Y-up to Blender Z-up. Original coordinates are retained in the `openxsi_native_position` point attribute. Object transforms are baked into exported positions. Vertex positions and polygon connectivity were compared for all 13 presets within float-storage tolerance. Rigging, animation, visibility setup, UVs, shaders and native operator history are not converted. Rig-only presets stay disabled.

Choose a preset from **Primitive > Model**. Conversion runs one import at a time. Editing pauses during the import so Undo stays isolated; Escape cancels. The worker closes when its atomic geometry export is ready, avoiding the installed plug-ins' unreliable batch shutdown. Import completion, cancellation cleanup, Undo/Redo and source preservation were checked. Use **F** to frame the imported selection, or Display > Frame Selection (All 3D Views).

## Verification

| Check | Result |
| --- | ---: |
| Modeling route/context/state checks | 471 passed |
| Additional geometry and behavior checks | 15 passed |
| Reference, snapshot and MDD checks | 20 passed |
| Interactive tools and modeling popup checks | 19 passed |
| Native import, framing, cancellation and Undo/Redo checks | 13 passed |
| Native preset geometry comparisons | 13 passed |
| Six-workflow state checks | 106 passed |
| Six-workflow keyboard/dropdown desktop checks | 195 passed |

Inherited menu, menu-equivalent, prior 30-action, modeling, polygon, animation, component-coordinate and save/reopen suites also passed. The desktop tests used disposable factory-startup windows and closed them. Logs and `validation/summary.json` preserve the evidence. Screenshots were inspected; this is not a new interactive manual comparison against every Softimage menu.

Run **Validate-Modeling.ps1** for background checks, or add **-Desktop** for the self-closing tool/workflow checks. The optional **-NativeEvidence** argument points to the local Softimage export fixtures for native comparisons and native-import desktop checks. Raw native fixtures remain local in the task's work folder and are excluded from the source release; the exporter and validation script are included.

## Remaining work

**MODELING-REMAINING.md** lists all 37 disabled commands and 9 unrecovered submenu contents. Main unfinished areas include advanced NURBS construction/intersection/filleting/continuity/trimming, native rig conversion, renderer-dependent primitives and light rigs, ICE Footprints, native reference commits and Synoptic. The missing shared property submenus need reference recovery; their labels were not invented to fill the gaps. Bounded mapped tools also retain the differences described above and in the CSV.

The installed Softimage engine supplied the preset-geometry comparison. Other new operations were validated in Blender and do not yet establish native behavior parity. Blender 5.2 remains the tested runtime; Blender 5.3 Geometry Nodes stays a future compatibility evaluation.

## Preservation

The previous release's 167 source/artifact files and its ZIP hash were verified unchanged, and all 13 native sample source hashes still match the recorded comparison inputs. Profiles, generated scenes, clipboard data, caches and raw factory-model exports are excluded from the release ZIP.
