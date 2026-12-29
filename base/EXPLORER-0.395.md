# OpenXSI 0.395 — Explorer and shader Properties

The 22 disabled modeling operations are set aside at Steve’s request. This build adds a viewport XSI Explorer and the clarified **right-click shader icon → Properties** interaction. Earlier releases are preserved.

## Using this build

Run **Launch-Open-XSI-Blender.cmd**. Choose **XSI Explorer** in a viewport’s view selector, **View → General → XSI Explorer**, or the right-side **Scene** button (opens it in viewport D). Expand an object and its assigned material, right-click a shader’s colored icon, then choose **Properties**. The inspector targets that clicked object/material/node even if another object remains active. Double-click and Enter also inspect the row. Linked shader inputs show their connection rather than exposing an ineffective local value. Removed targets report that they no longer exist.

The tree displays actual Blender objects, parenting, geometry, transforms, visibility, display, modifiers, constraints, assigned materials and shader nodes. Shared materials use italic labels. Scene_Root is a visual root; Ambient Lighting (World) is a Blender World proxy. Geometry Approximation currently leads to modifier visibility controls, not a native approximation editor. Native Phong is not silently substituted or relabeled: the test screenshot explicitly labels its Principled shader as a reference fixture.

The adjacent viewport previews the clicked element using area-local isolation. Tree object clicks select, Shift adds and Ctrl toggles; middle-click selects the object’s branch. Property clicks preserve scene selection. The tree has expand/collapse, a divider, scroll, object filters, selection scope, name search, keyboard navigation, and object rename. Track Selection follows the external active object; viewer lock stops preview updates. These auxiliary controls have partial automated coverage and remain subject to further interactive comparison.

Choose **View → Return to 3D View**, or choose a normal viewport orientation, to restore the original view and local isolation. The Explorer is a runtime view: saving safely closes it and restores the original viewport before writing the file. Reopen Explorer after loading. This is an explicit limitation, not saved Explorer-layout support.

## Evidence and checks

- Native Softimage 13.2.163.0 API fixture confirms sphere property names, Kinematics branches and the Scene_Material → Phong shader relationship. Successful result and probe are retained under reference.
- Steve’s supplied screenshot and right-click clarification guide the interaction; local XSI Explorer documentation fingerprints are recorded.
- Eleven data checks cover parent hierarchy, actual shared material/node targeting, filters, empty selection scope, ancestor search, the menu route, shader socket controls and stale targets.
- Fourteen self-closing Blender desktop checks exercise real mouse right-click on the shader icon, selecting Properties, unrelated active-object preservation, authored visibility and selection preservation, view restoration, reopening and save cleanup.
- Twelve inherited modeling, primitive, projection, userdata, implicit-helper and workflow suites pass. Fresh menu audits retain 1,339 runtime routes, now 755 mapped; the paused modeling operations remain unchanged. Mapping counts do not certify native parity.
- The original 0.394 files were rechecked against all 481 baseline hashes.

## Remaining visual and behavior differences

This is an initial embedded Explorer implementation, not a fully matched XSI Explorer. The tree uses newly drawn small icons and simplified toolbar glyphs. Some long toolbar labels truncate. The shader inspector currently exposes actual Blender shader inputs in a Blender popup; Softimage’s floating Scene_Material/Phong tabs, RGB sliders, toolbar and Phong parameter semantics still need their own faithful property-page implementation. The long Principled test inspector illustrates that gap.

The preview is a masked Blender viewport rather than a separately implemented native viewer; navigation, deep trees, nonmesh previews, collection visibility and all tracking modes need broader review. Only the 3D viewer is implemented. Other native viewer types, complete toolbar/context menus, parameter filtering, material libraries and saved Explorer state are incomplete. No fresh native UI event test or exact native shader/render comparison is claimed. Blender 5.2 remains the tested baseline; the earlier 5.3 planning note is preserved.

![Blender Explorer and clicked shader Properties](validation/explorer-properties-395.png)
