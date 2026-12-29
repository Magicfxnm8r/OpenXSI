# OpenXSI Blender 0.457

Run **Launch-OpenXSI.cmd** with Blender 5.3.0.

1. Choose **File → New Project…**, select a parent folder, and name the project. OpenXSI creates **Scenes**, **Models**, **Pictures**, and **Render_Pictures** and registers the project as active.
2. Open **File → Project Manager…** to select a project. **Add Existing…** registers a folder that already has a **Scenes** subfolder. **Set Active** remembers your current project in this release's local profile.
3. Use **Open Scene…** or **Save Scene As…** to start the Blender file browser in the selected project's **Scenes** folder. Opening a file preserves the OpenXSI interface.
4. **Remove from List** removes the entry from the local profile and keeps the project folder and its contents.

This is a project-folder manager for Blender **.blend** scenes, based on the installed Softimage 2015 SP2 User Guide's Project Manager workflow. Native .scn loading, disk scanning and exact dialog matching remain outside this batch.

The Blender 5.3.0 desktop test verified both menu mappings, project creation, duplicate and invalid name protection, registration, selection, list removal, and a scene saved and reopened through the file browser. All 1,139 menu regression assertions passed. The desktop session logged a recovery-file error on shutdown after the checks passed. Logs are under **validation/project-manager-457**.
