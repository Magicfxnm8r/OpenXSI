# OpenXSI 0.399 — camera hierarchy and hidden badges

Hidden Explorer objects now carry a small yellow **H** over the icon, with a dark edge for legibility. Camera_Root and Camera_Interest have distinct axis-style icons. These are original vector approximations of the supplied reference.

## Real camera rig

Fresh launcher scenes now contain **Camera_Root → Camera and Camera_Interest**, using three real Blender objects. Moving Camera_Root moves both children. Moving Camera or Camera_Interest independently keeps the camera aimed at its interest through a target constraint. Renaming the objects retains the reference. The hierarchy and constraint survive saving and reopening.

Native Softimage 2015 SP2 (13.2.163.0) defaults were measured from a fresh scene: root/camera (0,2,20), interest (0,0,0), horizontal FOV53.638°, focal35mm, near0.1 and far32768. OpenXSI converts Y-up to Blender Z-up, so the camera starts at (0,-20,2). The film gate and horizontal field of view reproduce the native focal length. The native fixture also records root translation carrying both children and independent interest translation.

**Existing saved scenes are not migrated.** Registering or loading the add-on never reparents or changes existing cameras. To add a rig in an existing scene use **Model → Primitive → Camera → Perspective**. This creates a new independent rig and preserves the current render camera. Choose the new camera in the viewport camera selector or scene camera setting when wanted. The factory launcher alone configures its factory camera and assigns it as the scene camera.

## Explorer

Camera Root and Camera Interest primitive rows correspond to actual Empty objects. Their Properties control the displayed icon and size; transform branches edit their actual transforms. Camera Display, Camera Rotoscopy and Camera Visibility expose actual Blender camera controls. Rotoscopy uses camera background images; Add Background Image targets the clicked camera. Constraints now sit under Kinematics. Camera Root, Camera and Camera Interest have their own Visibility and Display entries, with no unrelated ambient-lighting row. Selecting the root previews its visible children and enables their camera/axis display and relationship lines locally.

## Validation

- 20 focused data checks: parenting, native position/FOV/focal, root movement, independent camera/target motion, aim, root rotation/uniform scale, renames, multiple rigs, existing-camera preservation, exact background target, menu routing, save/reopen.
- 5 self-closing desktop checks of factory setup and the live Explorer hierarchy; camera Display and Rotoscopy popups opened without draw errors. Actual running Explorer capture included.
- 17 inherited visibility/color data checks, 16 actual visibility/color desktop checks, and 22 material desktop checks passed on this release.
- All 12 inherited modeling/workflow suites passed. Earlier 0.398 source files verified unchanged against the saved baseline hashes. Earlier releases remain preserved.

## Limits

This is a functional Blender counterpart, not complete Softimage camera/Explorer parity. Blender Track To uses its own roll/up-vector and constraint semantics; coincident camera/interest positions and nonuniform or negative parent scale are not certified. Native camera projection planes, stereo/DOF/renderer semantics, full native rotoscopy controls and exact icon/chrome rendering remain different. Camera Rotoscopy here is Blender background-image display, not a copied native property page. Existing user camera animation/constraints are preserved by avoiding automatic conversion.

Blender5.2 remains the baseline; 5.3 remains a future consideration. The 22 deferred modeling operations remain paused. No new fully-native-certified menu routes are claimed.
