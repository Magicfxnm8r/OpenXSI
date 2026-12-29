# Blender 5.3.0 validation for OpenXSI 0.453

Tested on the installed Windows release, Blender 5.3.0, build 02f0899d78e3. The 59 final run logs are under **validation/blender-5.3**. That folder also contains four desktop result files and the 5.2 comparison log for the old keymap assertion.

| Scope | Representative results |
|---|---|
| Interface and navigation | 30 checks from 0.452, 19 desktop main-menu checks, 1,137 menu checks and 30 keyboard mapping checks |
| Sphere and modeling | 38 sphere desktop checks, 18 sphere persistence checks, 762 sphere fixture checks, 529 primitive desktop checks, and 461 subdivision checks |
| Animation | Dedicated Animation Editor rendered its canvas and accepted Alt+End in a desktop event test. Animation, rig, deformation, envelope, shape, action and mixer suites also passed. |
| Other workflows | Camera, OBJ/FBX/Alembic/BVH exchange, clusters, textures, projection, visibility, particles, hair, physics, and Cycles and EEVEE lighting suites passed. |
| Older files | Opened the archived workflow trial scene, resaved a disposable copy and reopened it. Linked an object from the archived localization library fixture. |

Blender 5.3 removed theme fields used by registration and startup. The release subscribes to existing theme properties, uses the appropriate top-bar text fields, and loads a 5.3-specific theme preset. A stale hard-coded keymap count failed on both 5.2 and 5.3. The test now checks the actual bindings in each of the four registered modes.

Some tests emitted Blender shutdown diagnostics or thumbnail write errors. The affected persistence tests still saved and reopened their test files. This was a regression pass on the current cumulative build. Individual historical launchers, every command combination, manual visual parity, and external integrations were outside this run.
