"""Project Manager bridge from native Softimage scenes to independent .blend files."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import bpy
import native_standalone

ROOT = Path(__file__).resolve().parent / 'base'
TIMEOUT = 600
METADATA_TIMEOUT = 150
UNTITLED_FILENAME = 'Untitled.blend'


def windows_save_prompt(message):
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL('user32')
    user32.GetActiveWindow.argtypes = ()
    user32.GetActiveWindow.restype = wintypes.HWND
    user32.MessageBoxW.argtypes = (wintypes.HWND, wintypes.LPCWSTR,
                                   wintypes.LPCWSTR, wintypes.UINT)
    user32.MessageBoxW.restype = ctypes.c_int
    yes_no_cancel, question_icon, default_cancel = 0x03, 0x20, 0x200
    result = user32.MessageBoxW(user32.GetActiveWindow(), message, 'OpenXSI',
                                yes_no_cancel | question_icon | default_cancel)
    return {6: 'SAVE', 7: 'DISCARD'}.get(result, 'CANCEL')


def set_project_directory(operator):
    if not operator.filepath:
        import project_manager
        try:
            active = project_manager.read_projects()['active']
            if active:
                operator.filepath = str(project_manager.scenes_folder(active)) + os.sep
        except (OSError, ValueError):
            pass


def after_dialog(window_pointer, action):
    """Run the next UI action after Blender has dismissed the outgoing dialog."""
    def resume():
        window = next((w for w in bpy.context.window_manager.windows
                       if str(w.as_pointer()) == window_pointer), None)
        if window is None:
            return None
        area = next((a for a in window.screen.areas if a.type == 'VIEW_3D'), None)
        region = next((r for r in area.regions if r.type == 'WINDOW'), None) if area else None
        with bpy.context.temp_override(window=window, area=area, region=region):
            action()
        return None

    bpy.app.timers.register(resume, first_interval=.05)
    return {'FINISHED'}


class SaveBeforeImport(bpy.types.Operator):
    bl_idname = 'openxsi.save_before_import'
    bl_label = 'Save Changes Before Import'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    source: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    host_window: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    check_existing: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    filter_glob: bpy.props.StringProperty(default='*.blend', options={'HIDDEN'})

    def invoke(self, context, event):
        self.filepath = bpy.path.ensure_ext(self.filepath, '.blend')
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = bpy.path.ensure_ext(self.filepath, '.blend')
        source = self.source

        def save_then_import():
            if bpy.ops.wm.save_as_mainfile(filepath=path) == {'FINISHED'}:
                bpy.ops.openxsi.open_softimage_scene(filepath=source, confirmed=True)

        return after_dialog(self.host_window, save_then_import)


class ConfirmSceneImport(bpy.types.Operator):
    bl_idname = 'openxsi.confirm_scene_import'
    bl_label = 'Save Changes Before Import'
    bl_description = 'Choose how to handle the current scene before importing'
    source: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    host_window: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    choice: bpy.props.EnumProperty(items=[
        ('SAVE', 'Save', 'Save the current Blender scene'),
        ('DISCARD', "Don't Save", 'Import without saving the current Blender scene'),
        ('CANCEL', 'Cancel', 'Keep the current scene and cancel import'),
    ], default='CANCEL', options={'SKIP_SAVE'})

    def invoke(self, context, event):
        source, host = self.source, self.host_window
        name = Path(bpy.data.filepath).name or UNTITLED_FILENAME
        message = f'Do you want to save changes to {name}?'

        if sys.platform == 'win32':
            self.choice = windows_save_prompt(message)
            return self.execute(context)

        def draw(menu, _context):
            layout = menu.layout
            layout.label(text=message, icon='QUESTION')
            layout.separator()
            actions = layout.grid_flow(row_major=True, columns=3, even_columns=True, align=False)
            actions.scale_x = 1.35
            actions.operator_context = 'EXEC_DEFAULT'
            for choice, label in (('SAVE', 'Yes'), ('DISCARD', 'No'), ('CANCEL', 'Cancel')):
                button = actions.operator(ConfirmSceneImport.bl_idname, text=label)
                button.source, button.host_window, button.choice = source, host, choice

        context.window_manager.popup_menu(draw, title='OpenXSI')
        return {'FINISHED'}

    def execute(self, context):
        source, host, choice = self.source, self.host_window, self.choice
        if choice == 'CANCEL':
            return {'CANCELLED'}

        def continue_import():
            if choice == 'SAVE':
                if not bpy.data.filepath:
                    bpy.ops.openxsi.save_before_import('INVOKE_DEFAULT', source=source,
                                                      host_window=host, filepath=UNTITLED_FILENAME)
                    return
                if bpy.ops.wm.save_mainfile() != {'FINISHED'}:
                    return
            bpy.ops.openxsi.open_softimage_scene(filepath=source, confirmed=True)

        return after_dialog(host, continue_import)


class OpenSoftimageScene(bpy.types.Operator):
    bl_idname = 'openxsi.open_softimage_scene'
    bl_label = 'Import Softimage Scene'
    bl_description = 'Convert a Softimage scene to a separate Blender scene using the installed Softimage exporter'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.scn', options={'HIDDEN'})
    confirmed: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    host_window: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        if __import__('project_manager_gate').request_close(context):return {'CANCELLED'}
        self.host_window = str(context.window.as_pointer())
        set_project_directory(self)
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
        if __import__('project_manager_gate').request_close(context):return {'CANCELLED'}
        self.worker=None;self.timer=None;self.notice=None
        try:
            source = Path(bpy.path.abspath(self.filepath)).resolve()
            if source.suffix.lower() != '.scn' or not source.is_file():
                raise ValueError('Choose an existing Softimage .scn scene')
            if not self.confirmed and not bpy.app.background and (bpy.data.is_dirty or not bpy.data.filepath):
                host = self.host_window or str(context.window.as_pointer())
                return after_dialog(host, lambda: bpy.ops.openxsi.confirm_scene_import(
                    'INVOKE_DEFAULT', source=str(source), host_window=host))
            self.source=source
            self.notice=__import__('import_notice').begin(context,source)
            self.window=context.window;self.original_file=bpy.data.filepath
            self.phase='Preparing import'
            self.ready_at=time.monotonic()+.2
            self.timer=context.window_manager.event_timer_add(.1,window=self.window)
            context.window_manager.modal_handler_add(self)
            self.report({'INFO'},'Importing Softimage scene... Please wait. Press Esc to cancel.')
            return {'RUNNING_MODAL'}
        except (OSError,ValueError,RuntimeError) as error:
            self.cancel(context);self.report({'WARNING'},str(error));return {'CANCELLED'}

    def prepare(self):
            source=self.source
            binary = native_standalone.BIN / 'XSIBatch.exe'
            if not binary.is_file():
                raise ValueError('Softimage 2015 SP2 batch tools were not found')
            library = Path(bpy.utils.user_resource('CONFIG', create=True)) / 'converted-scenes'
            library.mkdir(exist_ok=True)
            self.folder = Path(tempfile.mkdtemp(prefix='softimage-', dir=library))
            self.fbx = self.folder / 'scene.fbx'
            self.blend = self.folder / (source.stem + '.blend')
            self.environment = native_standalone.environment()
            self.environment.update(OPENXSI_SCN_MODULES=str(ROOT), OPENXSI_SCN_OVERLAY=str(Path(__file__).resolve().parent), OPENXSI_SCN_SOURCE=str(source),
                                    OPENXSI_SCN_FBX=str(self.fbx),
                                    OPENXSI_SCN_BLEND=str(self.blend))
            self.phase = 'Softimage export'
            self.notice.update('Exporting scene from Softimage')
            self.start([str(binary), '-standalone', '-processing', '-nofallback',
                        '-script', str(Path(__file__).resolve().parent/'scn_export_worker.py'), '-lang', 'Python', '-continue'],
                       'softimage.log', native_standalone.BIN)

    def cancel(self, context):
        __import__('import_notice').end(getattr(self,'notice',None));self.notice=None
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
            if self.phase=='Preparing import':
                if time.monotonic()<self.ready_at:return {'RUNNING_MODAL'}
                self.prepare();return {'RUNNING_MODAL'}
            code = self.worker.poll()
            if self.phase == 'Softimage export' and self.fbx.with_suffix('.fbx.ready').is_file():
                self.phase = 'Softimage metadata'
                self.notice.update('Collecting Softimage materials and passes')
                self.deadline = time.monotonic() + METADATA_TIMEOUT
            if code is None and self.phase == 'Softimage metadata' and time.monotonic() > self.deadline:
                self.worker.terminate()
                self.phase = 'Stopping metadata capture'
                self.deadline = time.monotonic() + 10
                return {'RUNNING_MODAL'}
            if code is None:
                if time.monotonic() > self.deadline:
                    raise ValueError(self.phase + ' timed out')
                return {'RUNNING_MODAL'}
            if self.phase in {'Softimage export', 'Softimage metadata', 'Stopping metadata capture'}:
                if self.phase == 'Softimage export' or not self.fbx.is_file() or not self.fbx.stat().st_size:
                    raise ValueError('Softimage did not export an FBX scene')
                self.metadata_incomplete = bool(code or not self.fbx.with_suffix('.fbx.json').is_file())
                self.phase = 'Blender import'
                self.notice.update('Converting scene for OpenXSI')
                self.start([bpy.app.binary_path, '--background', '--factory-startup',
                            '--disable-autoexec', '--python-exit-code', '1',
                            '--python', str(Path(__file__).resolve().parent/'scn_import_worker.py')],
                           'blender.log', self.folder)
                return {'RUNNING_MODAL'}
            if code or not self.blend.is_file():
                raise ValueError('Blender could not save the converted scene')
            self.cancel(context)
            path = str(self.blend)
            import json
            summary=''
            receipt=Path(str(self.fbx)+'.materials.json')
            if receipt.is_file():
                records=json.loads(receipt.read_text(encoding='utf-8')).get('bindings',[])
                count=sum(r.get('status')=='approximated' for r in records)
                unresolved=sum(r.get('status') in {'retained_fallback','unbound'} for r in records)
                summary=f' | {count} Redshift materials approximated; {unresolved} unresolved bindings. Report: {receipt}'
            self.report({'INFO'}, 'Converted scene: ' + path + summary)
            metadata_incomplete = self.metadata_incomplete
            original = self.original_file
            window = self.window

            window_id = window.as_pointer()
            attempts = 0

            def configure_converted():
                nonlocal attempts
                if bpy.data.filepath != path:
                    return None
                windows = list(bpy.context.window_manager.windows)
                imported_window = next((item for item in windows if item.as_pointer() == window_id),
                                       windows[0] if len(windows) == 1 else None)
                if imported_window is None or imported_window.screen is None:
                    attempts += 1
                    return .1 if attempts < 20 else None
                screen = imported_window.screen
                scene = imported_window.scene
                if scene.get('openxsi_fabric_shaver_review') or scene.get('openxsi_imported_camera'):
                    screen['openxsi_optional_playback'] = True
                    screen['openxsi_optional_timeline'] = True
                    __import__('workspace_switch').frame_imported_camera(scene, screen)
                    for area in screen.areas:
                        if area.type == 'VIEW_3D':
                            space = area.spaces.active
                            if space.region_3d and space.region_3d.view_perspective == 'CAMERA':
                                space.shading.type = 'SOLID'
                                space.overlay.show_floor = False
                                space.overlay.show_relationship_lines = False
                            area.tag_redraw()
                if scene.get('openxsi_ice_procedural'):
                    with bpy.context.temp_override(window=imported_window):
                        __import__('footer_controls').notice(
                            bpy.context, 'Shaver particles rebuilt from the emitter animation (approximate).')
                missing_cache = None
                if missing_cache:
                    def draw_cache_notice(menu, _context):
                        if scene.get('openxsi_untranslated_ice'):
                            menu.layout.label(text='Some ICE trees have no automatic Blender translation.')
                        else:
                            menu.layout.label(text='The scene imported. ICE particles need a baked cache for playback.')
                        menu.layout.label(text='For supported particle playback, bake the frame range in Softimage and reimport.')
                        menu.layout.label(text='Cache folder next to the .scn: ' + Path(missing_cache).name)
                    with bpy.context.temp_override(window=imported_window):
                        bpy.context.window_manager.popup_menu(draw_cache_notice, title='ICE Cache Needed', icon='INFO')
                if metadata_incomplete:
                    with bpy.context.temp_override(window=imported_window):
                        __import__('footer_controls').notice(bpy.context, 'Scene imported. Some Softimage materials or pass settings may be unavailable.')
                if not bpy.app.background and 'converted-scenes' in str(path).lower():
                    def prompt_save_project():
                        if bpy.data.filepath != path:
                            return None
                        if imported_window not in list(bpy.context.window_manager.windows):
                            return None
                        a3d = next((a for a in imported_window.screen.areas if a.type == 'VIEW_3D'), imported_window.screen.areas[0])
                        r3d = next((r for r in a3d.regions if r.type == 'WINDOW'), a3d.regions[0])
                        with bpy.context.temp_override(window=imported_window, area=a3d, region=r3d):
                            bpy.ops.openxsi.save_imported_project_scene('INVOKE_DEFAULT')
                        return None
                    bpy.app.timers.register(prompt_save_project, first_interval=.45)
                return None

            def open_converted():
                if __import__('project_manager_gate').is_open():return .25
                if window in list(bpy.context.window_manager.windows) and bpy.data.filepath == original:
                    with bpy.context.temp_override(window=window):
                        result = bpy.ops.wm.open_mainfile('EXEC_DEFAULT', filepath=path, load_ui=False,
                                                          use_scripts=False, display_file_selector=False)
                    if result == {'FINISHED'}:
                        bpy.app.timers.register(configure_converted, first_interval=.1)
                return None

            bpy.app.timers.register(open_converted, first_interval=.05)
            return {'FINISHED'}
        except (OSError, RuntimeError, ValueError) as error:
            self.cancel(context)
            self.report({'ERROR'}, f'{error}. Conversion logs: {getattr(self,"folder","not created")}')
            return {'CANCELLED'}

class SaveImportedProjectScene(bpy.types.Operator):
    bl_idname = 'openxsi.save_imported_project_scene'
    bl_label = 'Save Imported Scene Into Project'
    bl_description = 'Save the imported Softimage scene into an OpenXSI Project Scenes folder and configure Render_Pictures'

    filepath: bpy.props.StringProperty(name='Save Scene As', subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.blend', options={'HIDDEN'})
    check_existing: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    browse_mode: bpy.props.BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})
    add_to_project_list: bpy.props.BoolProperty(
        name='Add & activate project in Project Manager',
        default=True,
    )
    enable_blender_project: bpy.props.BoolProperty(
        name='Enable Blender 5.3 Project Setup (.blender_project)',
        default=True,
    )
    route_render_pictures: bpy.props.BoolProperty(
        name='Route renders & passes to Project/Render_Pictures',
        default=True,
    )

    def _source_project(self, context):
        src = str(context.scene.get('openxsi_softimage_source', '') or '') if context.scene else ''
        if not src:
            return None
        p = Path(src)
        if p.parent.name.casefold() == 'scenes':
            return p.parent.parent
        return None

    def _default_target(self, context):
        import project_manager as pm
        import project_store as store
        stem = Path(bpy.data.filepath).stem if bpy.data.filepath else 'Untitled'
        src_proj = self._source_project(context)
        data = pm.read_projects()
        # Prefer the source project if it is already an OpenXSI/copied project
        if src_proj is not None and (
            (src_proj / 'system' / 'openxsi-project.json').is_file()
            or (src_proj / '.blender_project').is_dir()
            or any(Path(x).resolve() == src_proj.resolve() for x in data['projects'] if store.valid(x))
        ):
            return str(pm.scenes_folder(src_proj) / (stem + '.blend'))
        active = data.get('active', '')
        if active and store.valid(active):
            return str(pm.scenes_folder(active) / (stem + '.blend'))
        if src_proj is not None and store.valid(src_proj):
            return str(pm.scenes_folder(src_proj) / (stem + '.blend'))
        return str(Path.home() / (stem + '.blend'))

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = self._default_target(context)
        if self.browse_mode:
            self.filepath = bpy.path.ensure_ext(self.filepath, '.blend')
            context.window_manager.fileselect_add(self)
            return {'RUNNING_MODAL'}
        return context.window_manager.invoke_props_dialog(self, width=540, confirm_text='Save Into Project')

    def draw(self, context):
        import project_manager as pm
        layout = self.layout
        src_proj = self._source_project(context)
        layout.label(text='Softimage scene imported. Save it into a Project folder?', icon='FILE_FOLDER')
        if src_proj is not None:
            known = any(
                Path(p).resolve() == src_proj.resolve()
                for p in pm.read_projects().get('projects', [])
                if Path(p).exists()
            )
            tag = 'listed in Project Manager' if known else 'NOT in Project Manager list'
            layout.label(text=f'Source Project: {src_proj} ({tag})')
        layout.prop(self, 'filepath', text='Scene .blend')
        layout.prop(self, 'add_to_project_list')
        layout.prop(self, 'enable_blender_project')
        layout.prop(self, 'route_render_pictures')
        layout.label(text='Click Cancel to keep working in the temporary converted scene.')

    def execute(self, context):
        if self.browse_mode:
            return bpy.ops.openxsi.save_imported_project_scene(
                'INVOKE_DEFAULT',
                filepath=self.filepath,
                add_to_project_list=self.add_to_project_list,
                enable_blender_project=self.enable_blender_project,
                route_render_pictures=self.route_render_pictures,
            )
        import project_manager as pm
        import project_store as store
        import native_project_bridge as npb
        try:
            raw = self.filepath.strip()
            if not raw:
                raise ValueError('Choose a destination .blend path inside a project Scenes folder')
            target = Path(bpy.path.abspath(bpy.path.ensure_ext(raw, '.blend'))).resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            proj_root = target.parent.parent if target.parent.name.casefold() == 'scenes' else target.parent
            if self.route_render_pictures:
                pm.apply_project_render_paths(context.scene, proj_root)
            res = bpy.ops.wm.save_as_mainfile('EXEC_DEFAULT', filepath=str(target), check_existing=False)
            if res != {'FINISHED'}:
                raise RuntimeError('Could not save scene to ' + str(target))
            if self.route_render_pictures:
                pm.apply_project_render_paths(context.scene, proj_root)
                bpy.ops.wm.save_mainfile('EXEC_DEFAULT')
            if self.enable_blender_project:
                npb.enable(proj_root)
            if self.add_to_project_list:
                if not store.valid(proj_root):
                    (proj_root / 'Scenes').mkdir(exist_ok=True)
                    (proj_root / 'system').mkdir(exist_ok=True)
                pm.remember_project(proj_root)
                pm.notify(context)
            self.report({'INFO'}, f'Saved into project {proj_root.name}: {target.name}')
            return {'FINISHED'}
        except (OSError, ValueError, RuntimeError) as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}


class OpenScene(bpy.types.Operator):
    bl_idname = 'openxsi.open_scene'
    bl_label = 'Open Scene'
    bl_description = 'Open a Blender scene'
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.blend', options={'HIDDEN'})

    def invoke(self, context, event):
        if __import__('project_manager_gate').request_close(context):return {'CANCELLED'}
        set_project_directory(self)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if __import__('project_manager_gate').request_close(context):return {'CANCELLED'}
        path = Path(bpy.path.abspath(self.filepath))
        if not path.is_file():
            self.report({'WARNING'}, 'Choose an existing .blend scene')
            return {'CANCELLED'}
        if path.suffix.lower() == '.blend':
            return bpy.ops.wm.open_mainfile('INVOKE_DEFAULT', filepath=str(path),
                                           load_ui=False, display_file_selector=False)
        self.report({'WARNING'}, 'Use File > Import > Softimage Scene (.scn) for Softimage files' if path.suffix.lower()=='.scn' else 'Choose a .blend scene file')
        return {'CANCELLED'}









