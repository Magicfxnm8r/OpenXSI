# OpenXSI 0.406 — compact Get Material and material editor

**Get > Material > Phong** now creates and assigns a material and opens its compact editor directly. Material/Shader Properties in Explorer and Properties in Material Manager use the same editor for the new Phong counterpart and existing Principled shaders. Material Manager New creates the same Phong counterpart without assigning it; unassigned material Properties also works.

## Reference layout

The editor follows Steve's supplied Phong image: the reviewed vector toolbar, shader header, two rows of tabs, dark Name entry, bordered **Diffuse** and **Specular** groups, green/keyed parameter indicators, right-hand Enable boxes, color swatches, RGB numbers beside channel color ramps, and a compact two-line **Specular Decay** slider label. The initial Illumination values are Diffuse .7/.7/.7, Ambient .3/.3/.3, Specular 1/1/1 and Decay 50, with both sections enabled.

Click an RGB number to type; click or drag its ramp to set a channel. The swatch opens a real color picker. Enable switches, names and the scalar slider edit actual shader inputs. Parameter indicators and the key toolbar insert real node-tree keyframes; previous/next navigate those keys. Ctrl+Z or Revert restores inspector edits. File offers JSON preset save/load with rollback on invalid data. Connection buttons open the actual pinned Shader Editor. Up/back/forward provide a bounded material/shader overview, rather than complete native inspection history. Product Help remains deferred.

The other folders expose supported Transparency/Reflection and Indirect controls in the same visual style. This is not a complete reconstruction of every native Phong field or its conditional layout behavior.

## Data preservation and shading

Existing shader graphs are **not converted or rewired** by inspection. Existing Principled shaders use matching actual controls; Ambient and enable controls without an equivalent are shown unavailable. Decay maps to existing Roughness through sqrt(2/(decay+2)). Other unsupported shader types retain the existing actual-socket editor. Shaders without nodes are not silently enabled.

New Phong materials use an editable Blender node-group counterpart. Diffuse is connected to a Principled base, and Specular to a separate glossy lobe with the same roughness approximation. Ambient becomes a .1-scaled emission contribution gated by Diffuse Enable, matching the declared default ambience factor but not implementing native global ambient illumination. Transparency color is reduced to a scalar transmission weight; reflection uses coat weight/tint, translucency uses subsurface weight, and incandescence uses emission. **These mappings are approximations, not the Softimage Phong renderer.** Solid/Shaded material preview follows diffuse color; use Material Preview or rendering for shader effects.

Linked inputs are protected. Shared-mesh assignment uses the existing material-manager protection. Material renames remain pinned by real material/node identity. Closing the editor preserves assignment and values. The new preset format is JSON, not a native Softimage preset or material library format. HDR editing, full native connection menus, transparency/reflection alpha/invert/scale/glossy-sample/no-trace controls, GI/radiance controls, texture semantics, native window chrome and full shader equivalence remain incomplete.

## Validation

61 functional/preservation checks pass, including all 16 exposed defaults compared with installed factory SPDL declarations, real shader connections, RGB/decay switches, actual keyframes, JSON preset save/load/invalid-data rollback, preservation of existing graphs and connected inputs, and save/reopen. 18 actual desktop checks pass: Get Material menu selection, compact window, numeric RGB edits, immediate ramp clicks, checkbox and Ctrl+Z, swatch picker routing, all three tabs, close/reopen through Material Properties, a real pinned connection graph, and the unassigned-material editor. The running editor capture was inspected against the supplied reference; it is not pixel-identical native certification.

10 Cycles CPU checks render finite images and verify that illumination switches, Decay and incandescence change actual rendered output. This is replacement-render validation, not a native render comparison. All 12 suites pass, covering materials/manager, modeling, menus/submenus, sphere, workflows, viewport behavior, camera/lighting and earlier deferred operations. The installed material-phong.spdl source path/hash and parsed defaults are retained under reference/. No fresh native SDK material runtime export or exhaustive native UI comparison was performed.

Earlier builds are unchanged; 864 prior files were hash-verified. The startup camera/light and orbit fixes remain. Use **Launch-OpenXSI.cmd**, the only launcher. Blender 5.2 remains the baseline.
