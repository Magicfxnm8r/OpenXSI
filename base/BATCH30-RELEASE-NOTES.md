# Open XSI – Blender 0.232: 30 more interface actions

Continues the recovered 0.202 source from `G:\Open_XSI_Project`. This is one release containing 30 additions; versions 0.203–0.231 were not separately built. Earlier sources, Blender installations, profiles, and archives were not overwritten.

## Launch

Run **Launch-Open-XSI-Blender.cmd** in this folder. Requires the installed Blender 5.2 at the path already used by the project. The launcher uses a separate local profile and opens the existing XSI-style four-view layout. New commands occupy their reference menu positions and become available when the required selection/editor exists.

## Changes

The 30 actions below were previously disabled in 0.202. Existing colors, menu order, spacing, navigation, and workflow tools are retained. New toggle actions supply menu checkmarks. Multiple duplication supplies a copy-count and offset dialog; model creation supplies a collection-name dialog. New property editors use labeled Blender controls.

1. **Display/Attributes/Attachments (Annotation and Synoptic)** — Toggle Blender annotations; Synoptic attachments are not implemented.
2. **Display/Attributes/Invisible Components** — Toggle Blender retopology overlay for occluded edit geometry; not XSI hidden-component display.
3. **Display/Attributes/NURBS Hulls** — Toggle Blender viewport wire overlay; does not independently filter NURBS hulls.
4. **Display/Attributes/Sampled Points** — Toggle Blender edit-mode element indices; not XSI sampled-point markers.
5. **Display/Attributes/Cones** — Toggle selected Blender spot light cones; not the complete XSI cone attribute filter.
6. **Display/Attributes/Distance to Output Camera** — Toggle selected Blender camera distance limits; not distance labels on all scene objects.
7. **Display/Attributes/Subdivision Surfaces** — Toggle viewport evaluation of selected objects' subdivision modifiers; differs from XSI surface display attributes.
8. **Display/Objects/Control Objects** — Toggle Blender Empty viewport filter; XSI control objects have additional types.
9. **Display/Objects/Implicit Geometry** — Toggle Blender metaball viewport filter; not XSI implicit geometry.
10. **Display/Objects/Instances** — Hide/reveal collection-instance objects in the current view layer.
11. **Display/Objects/Transform Groups** — Hide/reveal OpenXSI transform-group nulls in the current view layer.
12. **Edit/Copy** — Blender object clipboard; component and XSI scene clipboard formats are not supported.
13. **Edit/Cut** — Blender object clipboard; component and XSI scene clipboard formats are not supported.
14. **Edit/Paste** — Blender object clipboard; component and XSI scene clipboard formats are not supported.
15. **Edit/Model/New Model** — Create a Blender collection containing selected objects; not an XSI model namespace.
16. **Edit/Duplicate/Instantiate/Duplicate Multiple** — Create offset Blender object copies; linked data for Clone/Instance. XSI operator propagation is not implemented.
17. **Edit/Duplicate/Instantiate/Clone Multiple** — Create offset Blender object copies; linked data for Clone/Instance. XSI operator propagation is not implemented.
18. **Edit/Duplicate/Instantiate/Instance Multiple** — Create offset Blender object copies; linked data for Clone/Instance. XSI operator propagation is not implemented.
19. **Edit/Duplicate/Instantiate/Duplicate Symmetry** — Duplicate selected objects and reflect world transforms about the global X plane; not XSI symmetry operators.
20. **Render/Get/Shader/Surface (=)/Edit** — Inspect active Blender material surface parameters; not the XSI shader PPG.
21. **Render/Get/Shader/Surface (=)/Disconnect** — Disconnect active Blender material Surface output links, retaining shader nodes; shared materials affect every user.
22. **Property/Attribute Display** — Inspect active Blender viewport overlays; not XSI attribute display properties.
23. **Property/Render Map** — Edit Blender bake settings; does not run a bake or reproduce XSI render maps.
24. **Property/Static KineState** — Inspect delta transforms and transform locks; not XSI Static KineState evaluation.
25. **Render/Render/Regions/Display/Alpha** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.
26. **Render/Render/Regions/Display/Alpha-Blended RGB** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.
27. **Render/Render/Regions/Display/Blue** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.
28. **Render/Render/Regions/Display/Green** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.
29. **Render/Render/Regions/Display/RGB Only** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.
30. **Render/Render/Regions/Display/Red** — Set display channels in an existing Blender Render Result image editor; does not create an XSI render region.

## Using the additions

Select a spot light for Cones, a camera for Distance to Output Camera, or an object with a subdivision modifier for Subdivision Surfaces. Instances filters collection instances; Transform Groups filters nulls created by OpenXSI's existing transform-group command. Some overlays only draw in Blender Edit mode, with overlays enabled. NURBS Hulls currently controls the general wire overlay. Sampled Points currently controls edit element indices. These four attribute substitutes are deliberately documented as approximations.

Copy/Cut/Paste operate on objects. Cut copies successfully before deleting. Duplicate Multiple creates independent geometry; Clone Multiple and Instance Multiple share Blender object data. Copies use world-space offsets and preserve selected parent relationships. Animation, constraints, and XSI operator propagation can produce different results. Duplicate Symmetry mirrors across the global X plane only. New Model adds a collection membership; it does not create XSI namespaces or remove existing memberships.

Shader Edit requires an active object and exposes its material parameters. Disconnect removes links to the active material Surface output and keeps shader nodes; changes to a shared material affect all its users. Render Map exposes bake settings without starting a bake. Static KineState exposes delta transforms and locks, not an XSI static state.

The six Render Regions display commands require an **existing Image Editor showing Render Result**. Open Blender's render display first. These actions change channel display there; they do not render or create an XSI render region. Unavailable actions stay disabled.

## Verification and limits

Blender 5.2.0 LTS: **196 new state/routing checks passed**, including all 30 menu routes, reversible toggles, copy offsets, mesh sharing, parented duplication, clipboard changes, shader disconnection, channels, and save/reopen persistence. Inherited menu, menu-equivalent, Blender, animation, workflow, and sphere-trial suites passed. The desktop check opened the updated Property popup and new Render Map dialog, verified bounds, captured screenshots, and closed its disposable window.

See `validation/summary.json`, the logs, `batch30-test-results.json`, and `validation/reference-provenance.json`. Tests use factory startup, isolated configuration, temporary files, and disabled thumbnail generation. `run_validation.py -- test_interface_batch30.py` can be run with Blender's background Python runner; inherited suites use the same runner.

Native basis: installed Softimage 2015 documentation plus the previously recovered Softimage menu catalog. The duplicate guide documents count-based duplication, clone relationships, and symmetry plane choices; this implementation supports a smaller subset. No new native Softimage behavior comparison or interactive manual visual review was performed. Automated Blender checks establish replacement behavior, not Softimage parity. No full Softimage compatibility is claimed.

## Preservation

`BASELINE-PRESERVATION.json` records SHA-256 hashes of the 120 original top-level 0.202 source/artifact files and was verified after testing. All work occurred in this new release folder. The ZIP excludes profiles, caches, temporary clipboard data, and generated test scenes. It includes sources, documentation, tests, logs, and desktop screenshots.
