"""Project Manager bridge from native Softimage scenes to independent .blend files."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

import bpy
import native_standalone

ROOT = Path(__file__).resolve().parent
TIMEOUT = 150


class OpenSoftimageScene(bpy.types.Operator):
    bl_idname = 'openxsi.open_softimage_scene'
    bl_label = 'Open Softimage Scene'
    bl_description = 'Convert a Softimage scene to a separate Blender scene using the installed Softimage exporter'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.scn', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def start(self, command, name, cwd):
        with (self.folder / name).open('wb') as log:
            self.worker = subprocess.Popen(
                command, cwd=cwd, env=self.environment, stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
        self.deadline = time.monotonic() + TIMEOUT

    def execute(self, context):
        try:
            source = Path(bpy.path.abspath(self.filepath)).resolve()
            if source.suffix.lower() != '.scn' or not source.is_file():
                raise ValueError('Choose an existing Softimage .scn scene')
            binary = native_standalone.BIN / 'XSIBatch.exe'
            if not binary.is_file():
                raise ValueError('Softimage 2015 SP2 batch tools were not found')
            library = Path(bpy.utils.user_resource('CONFIG', create=True)) / 'converted-scenes'
            library.mkdir(exist_ok=True)
            self.folder = Path(tempfile.mkdtemp(prefix='softimage-', dir=library))
            self.fbx = self.folder / 'scene.fbx'
            self.blend = self.folder / (source.stem + '.blend')
            self.environment = native_standalone.environment()
            self.environment.update(OPENXSI_SCN_MODULES=str(ROOT), OPENXSI_SCN_SOURCE=str(source),
                                    OPENXSI_SCN_FBX=str(self.fbx),
                                    OPENXSI_SCN_BLEND=str(self.blend))
            self.phase = 'Softimage export'
            self.start([str(binary), '-standalone', '-processing', '-nofallback',
                        '-script', str(ROOT/'scn_export_worker.py'), '-lang', 'Python', '-continue'],
                       'softimage.log', native_standalone.BIN)
        except (OSError, ValueError) as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        self.window = context.window
        self.original_file = bpy.data.filepath
        self.timer = context.window_manager.event_timer_add(.25, window=self.window)
        context.window_manager.modal_handler_add(self)
        self.report({'INFO'}, 'Converting Softimage scene. Press Esc to cancel.')
        return {'RUNNING_MODAL'}

    def cancel(self, context):
        if getattr(self, 'timer', None):
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        if getattr(self, 'worker', None) and self.worker.poll() is None:
            self.worker.terminate()

    def modal(self, context, event):
        if event.type == 'ESC' and event.value == 'PRESS':
            self.cancel(context)
            return {'CANCELLED'}
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        try:
            code = self.worker.poll()
            if code is None:
                if time.monotonic() > self.deadline:
                    raise ValueError(self.phase + ' timed out')
                return {'RUNNING_MODAL'}
            if self.phase == 'Softimage export':
                if code or not self.fbx.is_file() or not self.fbx.stat().st_size:
                    raise ValueError('Softimage did not export an FBX scene')
                self.phase = 'Blender import'
                self.start([bpy.app.binary_path, '--background', '--factory-startup',
                            '--disable-autoexec', '--python-exit-code', '1',
                            '--python', str(ROOT/'scn_import_worker.py')],
                           'blender.log', self.folder)
                return {'RUNNING_MODAL'}
            if code or not self.blend.is_file():
                raise ValueError('Blender could not save the converted scene')
            self.cancel(context)
            path = str(self.blend)
            self.report({'INFO'}, 'Converted scene: ' + path)
            original = self.original_file
            window = self.window

            def open_converted():
                if window in list(bpy.context.window_manager.windows) and bpy.data.filepath == original:
                    with bpy.context.temp_override(window=window):
                        bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=path, load_ui=False,
                                                 use_scripts=False, display_file_selector=False)
                return None

            bpy.app.timers.register(open_converted, first_interval=.05)
            return {'FINISHED'}
        except (OSError, RuntimeError, ValueError) as error:
            self.cancel(context)
            self.report({'WARNING'}, f'{error}. Conversion logs: {self.folder}')
            return {'CANCELLED'}

class OpenScene(bpy.types.Operator):
    bl_idname = 'openxsi.open_scene'
    bl_label = 'Open Scene'
    bl_description = 'Open a Blender scene or convert a Softimage scene'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.blend;*.scn', options={'HIDDEN'})

    def invoke(self, context, event):
        if not self.filepath:
            import project_manager
            try:
                active = project_manager.read_projects()['active']
                if active:
                    self.filepath = str(project_manager.scenes_folder(active)) + os.sep
            except (OSError, ValueError):
                pass
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = Path(bpy.path.abspath(self.filepath))
        if not path.is_file():
            self.report({'WARNING'}, 'Choose an existing .blend or .scn scene')
            return {'CANCELLED'}
        if path.suffix.lower() == '.scn':
            return bpy.ops.openxsi.open_softimage_scene('EXEC_DEFAULT', filepath=str(path))
        if path.suffix.lower() == '.blend':
            return bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=str(path),
                                           load_ui=False, display_file_selector=False)
        self.report({'WARNING'}, 'Choose a .blend or .scn scene file')
        return {'CANCELLED'}
