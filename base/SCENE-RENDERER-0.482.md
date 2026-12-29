# OpenXSI 0.482 - renderer selection in Scene Render Options

Launch-OpenXSI.cmd opens this release. Review-Render6x-Passes.cmd opens the
prepared AI-300 pass review. Updated copies are also at G:/Open_XSI_Project/.
Close the previous OpenXSI build and launch the new one to use these changes.

In the Render workflow, choose Render > Scene Options... (the catalog path is
Render/Render/Render/Scene Options...). Scene Renderer selects Cycles or EEVEE.
The Scene Render Options tab of pass properties and the Explorer scene-options
entry use the same managed scene default. Preview now starts directly in a
separate result window without showing a renderer-selection popup. Preview
retains the active pass dimensions, visibility, camera and environment.

Passes with Use Scene Renderer enabled follow this setting. An explicit pass
renderer override still takes precedence, as in the existing pass inheritance
model. Pass Options... now opens the managed pass Output tab and Renderer
Options... opens actual host renderer properties. Scene settings, pass settings
and Preview therefore share one state model instead of editing disconnected
host fields. Legacy explicit renderer operator arguments remain accepted for
existing scripts; the normal Preview interaction does not expose them.

Reference: Steve's supplied Softimage screenshot directly shows Scene Renderer
inside Scene Render Options reached through Render > Scene Options..., and his
request specifies removing the Preview chooser. This is supplied visual and
user-reported evidence, not a fresh native runtime comparison. This change does
not certify exact native property-editor appearance or renderer equivalence.
Inherited native pass capture, environment/renderer/import limitations and
original-scene preservation details remain in PASSES-0.481.md.

15 automated desktop checks passed: menu routing, both engine selections,
direct Preview invocation without a popup, scene/pass inheritance and overrides,
pass switching, save/reopen, actual Cycles Preview at64x32 and separate output
window. EEVEE renderer dispatch/settings were checked with an intercepted render
entry point; EEVEE pixel output was not rerendered. The Scene Options screenshot
was inspected. The main-menu regression suite passed. Owned desktop windows
closed automatically. This is not a manual Softimage parity check.

The review file's output prefixes point to this release's renders/ directory.
Previous0.481 source archive and review blend hashes are unchanged. The source
archive excludes profiles, caches, generated blends and render output. The
prepared review blend remains alongside the source archive. Blender5.3.0 is
the runtime. No native scene or installation is modified.
