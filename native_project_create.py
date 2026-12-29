"""Create/configure Blender 5.3 project settings (.blender_project/project.toml)
with Softimage standard folder variables and per-project Asset Libraries in an isolated offline process."""
import bpy
import sys
import json
from pathlib import Path

SOFTIMAGE_VARIABLES = (
    ('xsi_scenes', 'Scenes', 'Softimage Scenes folder'),
    ('xsi_models', 'Models', 'Softimage Models folder'),
    ('xsi_pictures', 'Pictures', 'Softimage Pictures / textures folder'),
    ('xsi_render', 'Render_Pictures', 'Softimage Render_Pictures output folder'),
    ('xsi_composites', 'Composites', 'Softimage Composites / rotoscope folder'),
    ('xsi_cache', 'Cache', 'Softimage Cache folder'),
    ('xsi_simulation', 'Simulation', 'Softimage Simulation folder'),
    ('xsi_audio', 'Audio', 'Softimage Audio folder'),
)

SOFTIMAGE_ASSET_LIBRARIES = (
    ('Models', 'Models'),
    ('MatLib', 'MatLib'),
)

args = sys.argv[sys.argv.index('--') + 1:]
root = Path(args[0]).resolve()
receipt = Path(args[1])
result = {}

try:
    bpy.context.preferences.use_preferences_save = False
    if (root / '.blender_project').is_dir():
        bpy.ops.project.open('EXEC_DEFAULT', directory=str(root), skip_save_check=True)
    else:
        bpy.ops.project.new('EXEC_DEFAULT', name=root.name, directory=str(root), update_directory_from_name=False)

    proj = bpy.data.project
    if proj is not None:
        existing_vars = {v.name for v in proj.variables}
        for vname, vval, vdesc in SOFTIMAGE_VARIABLES:
            if vname in existing_vars:
                continue
            bpy.ops.project.variable_add('EXEC_DEFAULT', variable_type='STRING')
            var = proj.variables[-1]
            var.name = vname
            var.value = vval
            var.description = vdesc

        existing_libs = {lib.name.casefold() for lib in proj.asset_libraries}
        for lib_name, folder_name in SOFTIMAGE_ASSET_LIBRARIES:
            lib_dir = root / folder_name
            if lib_dir.is_dir() and lib_name.casefold() not in existing_libs:
                bpy.ops.project.asset_library_add(
                    'EXEC_DEFAULT',
                    directory=str(lib_dir),
                    name=lib_name,
                    type='LOCAL',
                )
                proj.asset_libraries[-1].use_relative_path = True

        if proj.is_dirty:
            bpy.ops.project.config_save()

    if not (root / '.blender_project').is_dir():
        raise ValueError('Native project configuration was not created')
    result = {'ok': True, 'root': str(root)}
except Exception as exc:
    result = {'ok': False, 'error': str(exc)}

receipt.write_text(json.dumps(result), encoding='utf-8')
