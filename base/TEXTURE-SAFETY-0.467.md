# OpenXSI Blender 0.467 — texture-display preservation

Launch with Launch-OpenXSI.cmd using installed Blender 5.3.0.

Textured display now creates a separately owned placement UV layer when an
artist or an older release already uses the preferred name. Existing maps,
including legacy 0.466 placement maps, are preserved. Ownership survives saving
and reopening. Deleting the generated layer allows a fresh one to be created.

UV capacity is checked before shared meshes are copied. Each object update
rolls back partial UV writes, active UV/image changes and temporary mesh copies
on failure. Other independently valid objects can still update. Diagnostic
details are available in texture_display.LAST_REPORT. This is per-object
atomicity, not a transaction covering the whole scene.

Node selections and shader links stay intact. Named UVs, direct image colors,
direct bump/normal image fallback and finite constant UV repeats are supported.
Linked repeat inputs and unsupported color mixes/procedurals are skipped rather
than represented by a guessed image. Float32 comparisons prevent repeated writes
when large fractional repeats have rounded coordinates.

Limits: this is still static Workbench image display, not full native shader or
projection evaluation. Materials that are skipped may retain Workbench's existing
active image; skipping does not certify their appearance. Existing generated
layers consume UV slots; legacy layers are not silently deleted or adopted. A
mesh with eight occupied slots and no owned map is left unchanged. Edit original
UVs with Textured off, then refresh Textured; generated UVs are for display.
Linked/library-overridden targets and linked materials are not modified.

Validation on Blender 5.3.0 (02f0899d78e3): 42 preservation/failure/persistence
assertions; 10 real desktop event checks for Textured, Explorer O orbit/isolation,
C rotation and Escape cancellation; 1,139 menu assertions; registration/keymap/
modeling-entrypoint suite. Desktop screenshot inspected. The disposable window
closed. No fresh Softimage run, native pixel matching or manual interactive parity
review. This is one incremental release in the continuing improvement work, not
completion of the requested 30 improvements. Earlier releases remain preserved.

Reproduce from this folder:

    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python-exit-code 1 --python test_texture_safety.py
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python-exit-code 1 --python test_menu_batch.py
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python-exit-code 1 --python test_blender.py
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --factory-startup --enable-event-simulate --python validation/texture-safety-467/desktop.py

Evidence: validation/texture-safety-467. Blender's sandboxed save-thumbnail warning
did not prevent roundtrip saving or reopening. Startup/desktop logs also retain a
small Blender exit-allocation warning; all explicit fixtures and exit completed.
Native evidence and older validation folders are inherited, not newly rerun.
