# Contributing to OpenXSI

Thank you for helping keep the Softimage workflow alive for 3D artists!

## Ways to Collaborate
- **Report Bugs & Parity Differences**: Open a GitHub Issue with screenshots comparing Softimage 2015 SP2 and OpenXSI, plus your Blender 5.3 version and steps to reproduce.
- **Share Test Scenes**: Small `.blend` or `.scn` test cases for shader, rig, pass, or viewport issues help us fix edge cases quickly.
- **Submit Code Pull Requests**: Improvements to PPGs, viewport tools, shader translators, ICE/Geometry Nodes, and offline documentation are all welcome.

## Repository Structure
- Top-level `*.py` files: Active OpenXSI `0.647` overlay modules (make new edits here).
- `base/`: Retained base runtime modules & reference catalogs (**keep changes in the top-level overlay** to avoid conflicts).
- `docs/`: Self-contained offline HTML documentation (`docs/index.html` + `docs/html/*.html`).
- `icons/`: Softimage UI icons.

## Development Workflow
1. Fork this repository and clone it locally.
2. Create a feature branch (`git checkout -b fix/my-improvement`).
3. Launch locally with `Launch-OpenXSI.cmd` (requires Blender 5.3).
4. Verify Python syntax with Blender's bundled Python (`py_compile`) and test interactively in Blender 5.3.
5. Open a Pull Request describing what Softimage behavior was matched or fixed, with a screenshot if UI changed.

## License
By contributing, you agree that your contributions will be licensed under the same **GPL-3.0** license as OpenXSI.
