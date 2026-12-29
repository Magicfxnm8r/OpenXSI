# First modeling session

1. Launch OpenXSI. The scene starts with a camera and light; there is no default cube.
2. In the left Model workflow, choose Get > Primitive and create a mesh. Working menu items use Blender's modeling tools. Pending entries are disabled.
3. Select the object and use the right-side S/R/T buttons for scale, rotate or translate gizmos. V/C/X remain the translate/rotate/scale shortcuts. Edit numeric local channels directly; locks protect individual axes during transforms. Global/Local/View selects gizmo orientation.
4. Choose Point, Edge or Polygon to enter mesh editing. Click a component with the mouse (Shift-click adds to the selection), then use the right-side Selection position (local) X/Y/Z fields to move it. Multiple selections move together by their median. Use the Model menus for other component edits. Object returns to object mode. Clusters selects an existing vertex group's points; Group selects collection members; Branch selects an object and descendants.
5. Hold O and left-drag to orbit, hold Z and left-drag to pan, and use the mouse wheel to zoom. In Camera view these controls manipulate the actual camera. Use an orthographic viewport or User view when the camera should stay fixed.
6. To trace an image, use the current viewport's Wireframe > Rotoscope Options. References belong to individual viewports. Camera settings are under the same display menu.
7. To inspect hierarchy, choose Explorer from the upper-left viewport label. Click that area's Explorer label and choose Camera, an axis view or another display to return. Right-side Explore instead opens category popups and leaves all viewports alone.
8. Save with File > Save As as a Blender .blend file. Reopen it through OpenXSI's File menu. Use Ctrl+Z/Ctrl+Shift+Z for Undo/Redo.

## Optional animation check

Select an object, set frame 1, and press Set Key. Set another frame, change its transform, and press Set Key again. Play previews the animation; Pause stops at the current frame. Playback options contain frame rate, preview range and removal of transform keys. Set Key keys all selected objects' transform channels, including the appropriate Euler/quaternion/axis-angle rotation channel.

## Transform details

Center/Origin transforms the origin only. Turn it off before ordinary object transforms. Ref creates a Blender custom transform orientation from the selection. Sym X is Blender mesh X symmetry for mesh editing, not a general XSI symmetry system. Freeze applies object transforms; Freeze M converts evaluated objects to meshes. These operations are undoable but differ from XSI's operator stack.

Constrain opens native-equivalent constraint choices. Select the owner object, choose the constraint, pick a different target and confirm. Direction uses Blender Track To, with local -Z toward the target and Y as up.


## Proportional point editing

Enter Point, Edge or Polygon mode and select components. Left-click Prop to turn proportional editing on; right-click Prop to adjust the influence radius and falloff. Red neighboring points show the influence preview, with brighter red indicating stronger influence. Change Selection position X/Y/Z to move the selection with native Blender proportional influence. Turn Prop off for selected-components-only movement. Connected and projected options apply to mesh editing; the popup disables them in Object mode.
