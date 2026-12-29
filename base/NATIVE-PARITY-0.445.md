# 0.445 native comparison checkpoint

Full native parity remains incomplete; no complete route is certified. Earlier builds are preserved.

Mandatory licensing: every new Softimage GUI or batch launch uses -standalone and child-only Standalone license settings, with ADSKFLEX_LICENSE_FILE cleared. A fresh GUI reference session launched successfully this way without a network-license prompt. Use native_standalone.py for new batch workers; historical scripts retain past commands and must not be launched unchanged.

The Windows reference helper recovered. Fresh native Sphere screenshots and measured section sizes are retained in reference/native-sphere-ui-445. The native outer-height measurements are 178 (all closed), 209 (Sphere only), 232 (Mesh only), 263 (Sphere and Mesh), 365 (Geometry only), 419 (Mesh and Geometry), and 450 (all open). Only four states have dedicated layout JSON records; the other captures retain their original filenames.

The replacement Sphere editor now fits its owned window to visible sections, accounts for the actual Windows frame, uses tighter measured group spacing, and scales hit targets against the current content height. All eight section combinations are tested for window sizing and control containment. Blender enforces a 240-pixel outer minimum (201-pixel client on this machine), so the two smallest states still retain extra space. Modern Windows caption styling, exact fonts/icons and precise pixel parity remain unfinished. This is partial improvement, not complete native auto-fit parity.

Fresh validation: 38 real desktop interaction/layout checks and 762 geometry/data checks replaying the 94 recorded native Sphere cases pass. Native geometry fixtures were collected in 0.444; they are not newly collected in 0.445. Desktop checks close their own Blender process. Full native parity remains open, including 559 unavailable inventory routes, Doo-Sabin/Loop, history/UV propagation, animation preferences, render controls and native formats. See the inherited 0.444 ledger for the full gap inventory; its helper-failure note is historical and superseded by this checkpoint.
