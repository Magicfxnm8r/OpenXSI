# OpenXSI Blender 0.460

Run **Launch-OpenXSI.cmd** with Blender 5.3.0. Reopen the original **.scn** through **File → Open…** to make a new converted copy. In a viewport, open the view dropdown, then **Cameras**, and select a camera.

Scene conversion explicitly enables cameras and exports the whole scene through Softimage's FBX exporter. Previously converted .blend files contain the objects that were included at the time of conversion.

Validation used a disposable Softimage scene containing Camera, PreviewClose and PreviewWide. The test started with selection-only export and cameras disabled, then ran the updated export settings. Blender imported all three cameras. The camera menu listed each one, and choosing each changed only the viewport's camera. The user's exact scene was not identified for this test. Full native camera rig, constraints, and animation fidelity remain unverified.
