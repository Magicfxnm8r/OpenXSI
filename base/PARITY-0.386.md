# OpenXSI 0.386 — native menu and property-editor parity

This release responds to Steve's side-by-side Sphere comparison. It repairs the Sphere editor and begins a native-first parity review of the entire existing interface. **It does not certify all menus or the whole Sphere editor as native-equivalent.** No additional menu mappings are counted as completed native behavior.

Run **Launch-Open-XSI-Blender.cmd**. Choose **Model > Get > Primitive > Polygon Mesh > Sphere**. The shared Primitive menu in the other workflows uses this same editor.

## Sphere corrections

- A compact custom property canvas replaces the generic Blender Properties layout. Each of the seven numeric rows has one editable value followed by an unlabelled slider, rather than two displayed copies of the number.
- Restore the native group order, flat tabs/headers, dotted leaders and tighter control spacing. Remove the extra Close footer; the ordinary window close control retains the object and its changes.
- Use the native lowercase default `sphere` and a Scene_Root / object / General caption. Toolbar icons, fonts and operating-system chrome remain approximate.
- Match native radius minimum 0.01 and slider range through 50 for new spheres. Native U/V parameter ranges are 1–16384, with slider range 1–24. As observed in the installed engine, U=1/2 still evaluates with at least 3 sections, and V=1 evaluates with at least 2. The build retains a 262,144-cell memory guard, so the full native extreme-range combinations are not supported.
- Fix partial-sphere orientation after the explicit native-to-Blender rotation `(x,y,z) → (x,-z,y)`. Eight fresh native cases compare base-mesh positions and vertex/face counts: default, radius 8, low U/V and a partial-angle case. Face winding remains outward.
- New Sphere objects store orientation schema 2. Existing objects without that marker retain their earlier geometry interpretation and small-radius values when edited; earlier assets are not silently flipped. The original 0.385 build is preserved.
- Parameter rebuilding is blocked on authored shape keys or vertex weights so a replacement mesh cannot silently discard them. This protection differs from native construction-history propagation, which is not implemented.
- Sample the warm panel and field palette from the supplied reference; exact rasterization remains unverified.
- Test numeric entry, live geometry, Escape cancellation of text and slider drags, local property undo, animation-key insertion, rename, Tab navigation, folding, tabs and window close. Opening the editor no longer changes other editors' widget colors, and idle keys cannot invoke hidden 3D transforms in the property region.

## Explicit remaining Sphere differences

The native **XSI-Doo-Sabin** option is now visible in the dropdown, but unavailable. **Use Loop for Triangles** remains unavailable. Selecting a nonfunctional algorithm is not presented as success. Those native algorithms, exact icons/font metrics/chrome, native UV ordering, all animation/context-menu/preset/hierarchy interactions, number-field scrubbing and crossed/zero angle extents have not been established as matching. Ordinary Catmull-Clark/Linear settings still refer to Blender subdivision modifiers, not a verified reproduction of every native subdivision result.

This is a corrected visual/interaction implementation with limited native numeric evidence, not an exact clone.

## Whole-interface audit

**MENU-PARITY-AUDIT.md/.csv/.json** inventory all 1,269 distinct retained/runtime routes. They separate content, appearance and operation status for every route. The audit indexes 989 installed native factory SPDL files and 10,076 parameter declarations, including labels, types, ranges, enum items and layout groups with file hashes. Definition-name matches are candidates, not verified command bindings. Includes and runtime layout logic still need per-dialog review.

Native label/order checks use the retained Softimage menu catalog. They are not new live captures of every native menu. Five sequence deviations are explicit OpenXSI/Blender supplemental sections; their presence does not prove native content parity. Generic Blender widget families are marked for review, rather than accepted because their commands execute.

The inventory is complete as a route/gap assessment. **The per-dialog native visual and operation review is not complete. No route is marked fully native-equivalent.** Start corrective work with the remaining primitive property editors, then common property/transform editors and the Model/Animate/Render/ICE/Simulate/Hair menus. For each dialog compare labels, order, field types/defaults/ranges, tabs/groups, enable rules, dimensions/spacing/icons, mouse/keyboard/cancel/Undo and resulting geometry/animation. Keep direct observations, native declarations, implementation choices and unresolved differences separate.

## Validation and reference provenance

Blender 5.2.0 LTS remains the runtime. Native fixtures use Softimage 2015 SP2 13.2.163.0, an owned batch process closed after its atomic export, and Steve's uploaded comparison. Native SPDL metadata is read from the installed factory files; original software/files are preserved. See reference/sphere-386-provenance.json and reference/native-sphere-386.json.

validation/summary.json lists actual checks. Native position/count tests and automated desktop events are distinct from visual screenshot inspection and from manual interactive native parity review. Existing animation/modeling/creation/save-reopen/workflow regressions are retained. Product Help authoring remains deferred; these are development and review notes.
