# OpenXSI for Blender 0.38

The right selection-filter button starts as Point and opens the reference Sample menu, with Custom Subcomponent, Objects, Scene Elements, Lights and Cameras, Control Objects, Rigging, Custom Object, Properties and Custom Property groups. The complete reference labels are present; unsupported entries are disabled. The button displays the chosen filter. Sample restores the Point choice.

Connected component actions: border edges/points, crease edges/points, polygon island (expand linked selection), triangles, quads and n-gons. These currently select matching components immediately rather than imposing a persistent component-picking mask. Object-type choices restrict mouse selection among existing scene objects using reversible selection locks; switching filter, Sample or unregister restores prior locks. Types include empties, curves, polygon/surface meshes, point clouds, metaballs, geometry, lights, cameras and lattices. SceneObject clears the object-type restriction. Bone/Joint enters armature Edit mode. New objects created after choosing an object filter are not automatically filtered.

Validation: live submenu opened; triangle/quad/border component selection, object-type restriction and restoration tests pass. Earlier versions preserved.

