"""Apply the original OpenXSI palette and restore Blender's session theme."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from _rna_xml import xml_file_write

MENU = 'USERPREF_MT_interface_theme_presets'
BASE = Path(__file__).resolve().parent / 'base'
snapshot = None

def load_preset(path):
    result = bpy.ops.script.execute_preset(filepath=str(path), menu_idname=MENU)
    if result != {'FINISHED'}:
        raise RuntimeError(f'Could not apply theme: {path}')
    # Blender reloads its font system when a theme preset is applied.
    # Refresh the custom draw handlers' font IDs before their next redraw.
    __import__('xsi_layout').reload_ui_fonts()

def apply_openxsi(*, reversible=False):
    global snapshot
    import xsi_layout

    if reversible and snapshot is not None:
        return
    if reversible:
        folder = TemporaryDirectory(prefix='openxsi-theme-')
        path = Path(folder.name) / 'blender.xml'
        previous = bpy.context.preferences.themes[0].filepath
        try:
            xml_file_write(bpy.context, str(path), getattr(bpy.types, MENU).preset_xml_map)
        except Exception:
            folder.cleanup()
            raise
        snapshot = folder, path, previous

    version = 'B530' if bpy.app.version >= (5, 3, 0) else 'B520'
    preset = BASE / 'themes' / f'Softimage_XSI_{version}.xml'
    try:
        if preset.is_file():
            load_preset(preset)
        xsi_layout.apply_softimage_menu_theme()
        grid = bpy.context.preferences.themes[0].node_editor.grid
        grid[:3] = (.53, .54, .56)
        graph = bpy.context.preferences.themes[0].graph_editor
        graph.space.back = (.70, .72, .74)
        graph.space.header = (.45, .51, .57, 1)
        graph.space.text = (.12, .15, .18)
        graph.space.text_hi = (.98, .98, .98)
        graph.grid = (.57, .60, .63)
        theme = bpy.context.preferences.themes[0]
        channels = theme.regions.channels
        channels.back = (.76, .77, .78)
        channels.text = (.07, .09, .12)
        channels.text_selected = (.07, .09, .12)
        for name, color in {
            'channels': (.73, .75, .77),
            'channels_sub': (.76, .78, .80),
            'channel_group': (.67, .73, .77),
            'channel_group_active': (.61, .72, .80),
            'channel': (.84, .85, .86),
            'channel_selected': (.66, .77, .84),
        }.items():
            getattr(theme.common.anim, name)[:3] = color
    except Exception:
        restore_blender()
        raise

def restore_blender():
    global snapshot
    import xsi_layout

    xsi_layout.restore_menu_theme()
    if snapshot is None:
        return
    folder, path, previous = snapshot
    load_preset(path)
    bpy.context.preferences.themes[0].filepath = previous
    snapshot = None
    folder.cleanup()
