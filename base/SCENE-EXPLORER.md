# 0.44 — Compact scene property hierarchy

Fixed indentation spacers that inflated row heights. Object and property rows now use consistent compact spacing.

Polygon Mesh expands to Geometry (then the actual mesh data name) and Clusters (Blender vertex groups). Kinematics expands to named Global Transform and Local Transform entries. Click a named entry to inspect its properties, rather than a generic Properties item. Global Transform reports read-only world values; Local Transform edits Blender local channels. Visibility and Display remain available, as do real modifiers, constraints and materials.

The popup now uses the medium gray background from the latest reference. This is a Blender data hierarchy; XSI-only operator stacks, ambient-light properties and scene-material inheritance are not fabricated.
