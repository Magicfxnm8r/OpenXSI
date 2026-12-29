"""Render > Render > Export commands for OpenXSI 0.647:
Current Pass, Selected Passes, All Passes, and Selected Object... (.fbx / .obj / .glb / .abc).
"""
import json
import tempfile
from pathlib import Path
import bpy


def _default_export_dir():
    if bpy.data.filepath:
        return Path(bpy.data.filepath).resolve().parent / 'exports'
    return Path(tempfile.gettempdir()) / 'openxsi_exports'


def _export_pass_manifest(scene, layer_name, out_dir):
    layer = scene.view_layers.get(layer_name)
    if layer is None:
        return None
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = scene.openxsi_passes.get(layer_name)
    data = {
        'pass': layer_name,
        'engine': scene.render.engine,
        'frame_start': int(scene.frame_start),
        'frame_end': int(scene.frame_end),
        'resolution': [int(scene.render.resolution_x), int(scene.render.resolution_y), int(scene.render.resolution_percentage)],
        'camera': scene.camera.name if scene.camera else '',
        'output_path': p.output_path if p else scene.render.filepath,
        'visible_objects': [o.name for o in layer.objects if not o.hide_render],
        'blend_source': bpy.data.filepath or '',
    }
    manifest = out_dir / f'{bpy.path.clean_name(layer_name)}.pass.json'
    manifest.write_text(json.dumps(data, indent=2), encoding='utf-8')
    return str(manifest)


class OPENXSI_OT_export_passes(bpy.types.Operator):
    bl_idname = 'openxsi.export_passes'
    bl_label = 'Export Render Pass(es)'

    scope: bpy.props.EnumProperty(
        items=[('CURRENT', 'Current Pass', ''), ('SELECTED', 'Selected Passes', ''), ('ALL', 'All Passes', '')],
        default='CURRENT',
    )
    directory: bpy.props.StringProperty(subtype='DIR_PATH', default='')

    def invoke(self, context, _event):
        if not self.directory:
            self.directory = str(_default_export_dir())
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        sc = context.scene
        out_dir = Path(self.directory) if self.directory else _default_export_dir()
        if self.scope == 'CURRENT':
            names = [context.view_layer.name]
        elif self.scope == 'SELECTED':
            names = [p.name for p in sc.openxsi_passes if p.get('openxsi_selected') and p.name in sc.view_layers]
            if not names:
                names = [context.view_layer.name]
        else:
            names = [vl.name for vl in sc.view_layers]

        written = []
        for nm in names:
            mp = _export_pass_manifest(sc, nm, out_dir)
            if mp:
                written.append(mp)
        if not written:
            self.report({'WARNING'}, 'No passes exported')
            return {'CANCELLED'}
        self.report({'INFO'}, f'Exported {len(written)} pass manifest(s) to {out_dir}')
        return {'FINISHED'}


class OPENXSI_OT_export_selected_object(bpy.types.Operator):
    bl_idname = 'openxsi.export_selected_object'
    bl_label = 'Export Selected Object...'

    filepath: bpy.props.StringProperty(subtype='FILE_PATH', default='')
    filter_glob: bpy.props.StringProperty(default='*.fbx;*.obj;*.glb;*.gltf;*.abc', options={'HIDDEN'})

    def invoke(self, context, _event):
        if not context.selected_objects:
            self.report({'WARNING'}, 'Select at least one object first')
            return {'CANCELLED'}
        if not self.filepath:
            act = context.view_layer.objects.active or context.selected_objects[0]
            self.filepath = str(_default_export_dir() / (bpy.path.clean_name(act.name) + '.fbx'))
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if not context.selected_objects:
            self.report({'WARNING'}, 'Select at least one object first')
            return {'CANCELLED'}
        out_path = Path(self.filepath) if self.filepath else (_default_export_dir() / 'selection.fbx')
        out_path.parent.mkdir(parents=True, exist_ok=True)
        ext = out_path.suffix.lower() or '.fbx'
        if not out_path.suffix:
            out_path = out_path.with_suffix('.fbx')
        if ext == '.obj':
            res = bpy.ops.wm.obj_export(filepath=str(out_path), export_selected_objects=True)
        elif ext in {'.glb', '.gltf'}:
            res = bpy.ops.export_scene.gltf(filepath=str(out_path), use_selection=True)
        elif ext == '.abc':
            res = bpy.ops.wm.alembic_export(filepath=str(out_path), selected=True, as_background_job=False)
        else:
            res = bpy.ops.export_scene.fbx(filepath=str(out_path), use_selection=True)
        if res != {'FINISHED'}:
            self.report({'WARNING'}, f'Export failed for {out_path.name}')
            return {'CANCELLED'}
        self.report({'INFO'}, f'Exported selection to {out_path}')
        return {'FINISHED'}


CLASSES = (OPENXSI_OT_export_passes, OPENXSI_OT_export_selected_object)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
