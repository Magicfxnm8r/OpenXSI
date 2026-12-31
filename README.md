# OpenXSI 0.649

**An Autodesk Softimage 2015 SP2 user interface, workflow, and pipeline environment running natively on Blender 5.3 & Cycles GPU.**

- **Website & Download Hub:** https://magicfxnm8r.github.io/OpenXSI/
- **Direct Windows Download (`v0.649`):** https://github.com/Magicfxnm8r/OpenXSI/releases/latest/download/OpenXSI-0.649-Windows.zip
- **Online Documentation:** https://magicfxnm8r.github.io/OpenXSI/docs/index.html
- **Community Discussions:** https://github.com/Magicfxnm8r/OpenXSI/discussions

> **No Softimage or Redshift 3D license required!** OpenXSI works completely standalone with free, open-source **Blender 5.3**. If you *do* have Softimage 2015 SP2 installed locally, OpenXSI also bridges directly into native `.scn` scenes.

---

## Key Features
- **Authentic Softimage 2015 SP2 UI & Direct Startup**: Launches straight into OpenXSI mode (switch to/from native Blender anytime via the upper-right button) with the 4-view layout (`Top`, `Camera`, `Front`, `Right`), all 13 Softimage root menus, left workflow toolbar, right MCP / KP/L / PPG panel, hover ViewCube, Softimage Eye visibility dropdown, clean Softimage Preferences window, persistent window position/size memory, and bottom Timeline / Playback / Command Line strip.
- **Factory Softimage 2015 Keyboard Map & Navigation**: Hold `O` + LMB drag to orbit, hold `Z` + LMB drag to pan, `Z` + MMB click/hold to zoom in, `Z` + RMB click/hold to zoom out, `R` reset view in Camera & 3D viewports, `V`/`C`/`X` SRT transforms, `Space`/`T`/`I`/`U` selection modes, `F`/`A` framing, `K` key marked parameters, and `Pad +`/`-` subdivision.
- **Component Manipulation & Object Pivots**: Full Softimage Component Manipulation (`Obj`/`Par`/`Plane`/`Uni`/`Vol` modes, `Shift` temporary `Uni`, separate Object vs Component COG & per-tool orientation memory, `Transform Components Independently in Local Mode`, `Modify > Component > Relative Mode`, live 3D Cluster Reference Frame & Multiple Transformation Axes overlays) plus animatable Softimage **Object Pivots** with automatic closed-form Pivot Compensation, zero-jump `Active` toggle, `Ctrl+K → Pivot` tab, Constant-interpolation pivot keying, and 3D RGB axes + bull's-eye overlay.
- **Material Manager & Redshift 3.0.67-to-Cycles Shaders**: Zero-split synchronous 3-pane Material Manager (stays cleanly above the main window) with Softimage apple shader balls raytraced on Cycles GPU, Material Library tabs, Image Clips with native Softimage `.pic` decoding, Render Tree authoring, and Redshift 3.0.67 shader PPGs (`Standard Material`, `Redshift Material` with all 14 official presets, `Material Blender`, `Car Paint`, `Hair`, `Skin`, `Bump Map` Height/Object/Tangent Normal, `Displacement`, plus legacy `.scn` migration for deprecated `Architectural`, `Matte Shadow Catcher`, and `Normal Map`).
- **Interactive Render Region (`Q`) & Render Passes**: Press `Q` (Region Tool) or `Shift+Q` (Hide/Unhide) for Softimage's yellow border with 8 blue resize handles, upper-left `[▾]` menu & `[×]` close button, right-edge Max Samples slider, `Track Selection`, `Render Selection Only`, `Ctrl+Hover` RGBA readout, `Save As...`, and live cropped Cycles GPU + Redshift Matte shadow/reflection + sRGB rotoscope compositing inside Camera views, plus full Render Passes with partition visibility & material overrides.
- **Dedicated Softimage Editors**:
  - **Texture Editor (`Alt+7`)** — Softimage UV projection, relax, pack, flip, rotate, and weld toolbar.
  - **Animation Editor** — Softimage FCurve Editor & Dopesheet with `.fraw2` I/O and `HLE`.
  - **Animation Mixer (`Alt+0`)** — Softimage NLA track & clip mixer (`Store Action`, tracks, mute/solo, blend modes).
  - **Shape Manager** — 3-tab (`Create`, `Animate`, `Edit`) Shape Key / blendshape manager.
  - **Construction History Stack** — Softimage's 4-region operator stack (`Modeling`, `Shape`, `Animation`, `Secondary`) with `FreezeM` and `Freeze`.
  - **XSI Explorer (`8`)**, **2D/3D IK Skeleton Chains (`Ctrl+R`)**, **Constraints (`CnsComp` & `ChldComp`)**, and **ICE / Geometry Nodes**.
- **Built-in Offline HTML Documentation**: Open `docs/index.html` (or click **`?`** in any OpenXSI PPG, menu, or editor) for full offline help with instant search and annotated illustrations.

---

## Quick Start (Windows)
1. Install **Blender 5.3** from [blender.org/download](https://www.blender.org/download/).
2. Download and unzip [`OpenXSI-0.649-Windows.zip`](https://github.com/Magicfxnm8r/OpenXSI/releases/latest/download/OpenXSI-0.649-Windows.zip) anywhere on your drive (for example `C:\Tools\OpenXSI-0.649`).
3. Double-click **`Launch-OpenXSI.cmd`**.
   - OpenXSI launches directly into OpenXSI mode in an isolated `--factory-startup` profile and **never overwrites** your regular Blender preferences.
   - If Blender 5.3 is installed in a custom folder, set `OPENXSI_BLENDER=D:\Path\To\blender.exe` or edit `Launch-OpenXSI.cmd`.
4. Double-click **`Open-OpenXSI-Docs.cmd`** (or browse [online docs](https://magicfxnm8r.github.io/OpenXSI/docs/index.html)) to view the user guide.

---

## Optional: Importing Legacy Softimage `.scn` Files
If you have Autodesk Softimage 2015 SP2 installed locally, use `File > Open...` or `File > Import Softimage Scene (.scn)` to convert `.scn` files directly into self-contained `.blend` scenes (including cameras, rotoscopes, lights, passes, partition visibility & material overrides, Image Clips, `.pic` files, and Redshift/Softimage shaders).

---

## Contributing & Collaboration
Contributions from Softimage & Blender artists and developers are very welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on reporting bugs, suggesting Softimage parity improvements, and submitting pull requests.

## License
Distributed under the **GNU General Public License v3.0 (GPL-3.0)** — see [LICENSE](LICENSE).
