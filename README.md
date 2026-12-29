# OpenXSI 0.647

**An Autodesk Softimage 2015 SP2 user interface, workflow, and pipeline environment running natively on Blender 5.3 & Cycles GPU.**

- **Website & Download Hub:** https://magicfxnm8r.github.io/OpenXSI/
- **Direct Windows Download (`v0.647`):** https://github.com/Magicfxnm8r/OpenXSI/releases/latest/download/OpenXSI-0.647-Windows.zip
- **Online Documentation:** https://magicfxnm8r.github.io/OpenXSI/docs/index.html
- **Community Discussions:** https://github.com/Magicfxnm8r/OpenXSI/discussions

> **No Softimage or Redshift 3D license required!** OpenXSI works completely standalone with free, open-source **Blender 5.3**. If you *do* have Softimage 2015 SP2 installed locally, OpenXSI also bridges directly into native `.scn` scenes.

---

## Key Features
- **Authentic Softimage 2015 SP2 UI**: 4-view layout (`Top`, `Camera`, `Front`, `Right`), 100% coverage of all 13 Softimage root menus, left workflow toolbar, right MCP / KP/L / PPG panel, hover ViewCube, Softimage Eye visibility dropdown, and bottom Timeline / Playback / Command Line strip.
- **Softimage Navigation & Shortcuts**: Hold `O` + LMB drag to orbit, hold `Z` + LMB drag to pan, `Z` + MMB click/hold to zoom in, `Z` + RMB click/hold to zoom out, `V`/`C`/`X` SRT transforms, `Space`/`T`/`I`/`U` selection modes, `F`/`A` framing, `K` key marked parameters.
- **Material Manager & Redshift 3.0.67-to-Cycles Shaders**: Softimage apple shader balls raytraced on Cycles GPU, Material Library tabs, Image Clips with native Softimage `.pic` decoding, Render Tree authoring, and Redshift 3.0.67 shader PPGs (`Standard Material`, `Redshift Material` with all 14 official presets, `Material Blender`, `Car Paint`, `Hair`, `Skin`, `Bump Map` Height/Object/Tangent Normal, `Displacement`, plus legacy `.scn` migration for deprecated `Architectural`, `Matte Shadow Catcher`, and `Normal Map`).
- **Interactive Render Region (`Q`) & Render Passes**: Press `Q` (or `Shift+Q` to drag-draw) for live Cycles GPU progressive rendering clipped strictly inside the region frame, plus Softimage Render Passes with per-pass cameras, environments, visibility overrides, and partition material overrides.
- **Dedicated Softimage Editors**:
  - **Texture Editor (`Alt+7`)** — Softimage UV projection, relax, pack, flip, rotate, and weld toolbar.
  - **Animation Editor** — Softimage FCurve Editor & Dopesheet with `.fraw2` I/O and `HLE`.
  - **Animation Mixer (`Alt+0`)** — Softimage NLA track & clip mixer (`Store Action`, tracks, mute/solo, blend modes).
  - **Shape Manager** — 3-tab (`Create`, `Animate`, `Edit`) Shape Key / blendshape manager.
  - **Construction History Stack** — Softimage's 4-region operator stack (`Modeling`, `Shape`, `Animation`, `Secondary`) with `FreezeM` and `Freeze`.
  - **XSI Explorer (`8`)**, **2D/3D IK Skeleton Chains (`Ctrl+R`)**, **Constraints (`CnsComp` & `ChldComp`)**, and **ICE / Geometry Nodes**.
- **Built-in Offline HTML Documentation**: Open `docs/index.html` (or click **`?`** in any OpenXSI PPG, menu, or editor) for full offline help with instant search.

---

## Quick Start (Windows)
1. Install **Blender 5.3** from [blender.org/download](https://www.blender.org/download/).
2. Download and unzip [`OpenXSI-0.647-Windows.zip`](https://github.com/Magicfxnm8r/OpenXSI/releases/latest/download/OpenXSI-0.647-Windows.zip) anywhere on your drive (for example `C:\Tools\OpenXSI-0.647`).
3. Double-click **`Launch-OpenXSI.cmd`**.
   - OpenXSI runs in an isolated `--factory-startup` profile and **never overwrites** your regular Blender preferences.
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
