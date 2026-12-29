"""Complete Softimage 2015 SP2 menu parity layer for OpenXSI 0.647.

Wires all remaining unmapped Softimage menu items and empty branches across:
  - Window (Minimize All, Restore All, Close All)
  - File (Recent Scenes, Recent Models, Model Import/Export, Point Oven, Proxy, Interaction Mode, Add-Ons)
  - Edit (Delete Permanent, Duplicate Approx/Animation, Update Referenced Model, Operator Inputs, Properties)
  - View (Layouts, Animation/Compositing/General/Rendering/Scripting views, Toolbars)
  - Display (NURBS Boundaries)
  - Render (Contour, Photon, Lightmap, Clip from Source, Batch Render, Regions Auto-Refresh)
  - ICE (Lagoa Particles, Polygonizer, Syflex Forces/Collisions, Model Library, CrowdFX)
  - Help (Local Softimage 2015 SP2 Offline Help & SDK Docs + web resources)
"""
import os
import sys
import webbrowser
from pathlib import Path
import bpy


LOCAL_USERGUIDE = Path(r'D:\My Documents\Softimage_Docs\softimage_2015_offline_help_enu\userguide\index.html')
LOCAL_SDKGUIDE = Path(r'D:\My Documents\Softimage_Docs\softimage_2015_offline_help_enu\sdkguide\index.html')


def _target_view(context):
    import xsi_layout
    return xsi_layout.target_view(context)


def _notice(context, msg):
    try:
        __import__('footer_controls').notice(context, msg)
    except Exception:
        pass


def _floating_hwnds():
    """Return Win32 HWNDs of all secondary/floating OpenXSI windows (excluding main window)."""
    if sys.platform != 'win32':
        return []
    import window_chrome
    api, types, user, _, _ = window_chrome._api()
    out = []
    wm = bpy.context.window_manager
    main_w = next((w for w in wm.windows if w.screen and w.screen.get('openxsi_left_toolbar')), wm.windows[0] if wm.windows else None)
    for w in wm.windows:
        if w == main_w or not w.screen:
            continue
        for key in ('openxsi_settings_hwnd', 'openxsi_material_manager_handle'):
            h = w.screen.get(key)
            if h:
                out.append(int(h))
                break
    return out


# ---------------------------------------------------------------------------
# Window Menu Operators
# ---------------------------------------------------------------------------
class OPENXSI_OT_window_manage(bpy.types.Operator):
    bl_idname = 'openxsi.window_manage'
    bl_label = 'Window Action'
    action: bpy.props.EnumProperty(items=[
        ('MINIMIZE_ALL', 'Minimize All', 'Minimize all floating OpenXSI windows'),
        ('RESTORE_ALL', 'Restore All', 'Restore all minimized floating OpenXSI windows'),
        ('CLOSE_ALL', 'Close All', 'Close all floating PPG, inspector, and manager windows'),
    ])

    def execute(self, context):
        if self.action == 'CLOSE_ALL':
            try:
                import quit_guard
                quit_guard.dismiss_inspectors(context.window_manager)
            except Exception:
                wm = context.window_manager
                main_w = next((w for w in wm.windows if w.screen and w.screen.get('openxsi_left_toolbar')), wm.windows[0] if wm.windows else None)
                for w in list(wm.windows):
                    if w != main_w:
                        try:
                            with context.temp_override(window=w):
                                bpy.ops.wm.window_close()
                        except RuntimeError:
                            pass
            _notice(context, 'Closed all floating windows')
            return {'FINISHED'}

        if sys.platform == 'win32':
            import window_chrome
            api, types, user, _, _ = window_chrome._api()
            user.ShowWindow.argtypes = [types.HWND, api.c_int]
            cmd = 6 if self.action == 'MINIMIZE_ALL' else 9  # SW_MINIMIZE / SW_RESTORE
            hwnds = _floating_hwnds()
            for h in hwnds:
                try:
                    user.ShowWindow(h, cmd)
                except Exception:
                    pass
            _notice(context, f'{"Minimized" if cmd == 6 else "Restored"} {len(hwnds)} floating window(s)')
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# File Recent Scenes & Models Dynamic Submenus
# ---------------------------------------------------------------------------
def _recent_scene_paths():
    out = []
    seen = set()
    # 1. Blender recent-files.txt
    cfg = Path(bpy.utils.user_resource('CONFIG')) / 'recent-files.txt'
    if cfg.is_file():
        for line in cfg.read_text(encoding='utf-8', errors='ignore').splitlines():
            p = line.strip()
            if p and p.lower() not in seen and Path(p).is_file():
                seen.add(p.lower())
                out.append(p)
    # 2. Active project Scenes folder (.blend and .scn)
    try:
        import project_manager as pm
        active = pm.read_projects().get('active')
        if active:
            sf = pm.scenes_folder(active)
            if sf.is_dir():
                for ext in ('*.blend', '*.scn'):
                    for f in sorted(sf.glob(ext), key=lambda x: x.stat().st_mtime, reverse=True)[:8]:
                        sp = str(f)
                        if sp.lower() not in seen:
                            seen.add(sp.lower())
                            out.append(sp)
    except Exception:
        pass
    return out[:14]


def _recent_model_paths():
    out = []
    try:
        import project_manager as pm
        active = pm.read_projects().get('active')
        if active:
            mf = Path(active) / 'Models'
            if mf.is_dir():
                for f in sorted(mf.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if f.is_file() and f.suffix.lower() in {'.blend', '.fbx', '.obj', '.abc', '.glb', '.gltf', '.emdl'}:
                        out.append(str(f))
                        if len(out) >= 12:
                            break
    except Exception:
        pass
    return out


class OPENXSI_OT_open_recent_item(bpy.types.Operator):
    bl_idname = 'openxsi.open_recent_item'
    bl_label = 'Open Recent File'
    filepath: bpy.props.StringProperty()
    is_model: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        p = Path(self.filepath)
        if not p.is_file():
            self.report({'WARNING'}, f'File not found: {p.name}')
            return {'CANCELLED'}
        ext = p.suffix.lower()
        if self.is_model:
            if ext == '.fbx':
                bpy.ops.wm.fbx_import(filepath=str(p))
            elif ext == '.obj':
                bpy.ops.wm.obj_import(filepath=str(p))
            elif ext == '.abc':
                bpy.ops.wm.alembic_import(filepath=str(p))
            elif ext in {'.glb', '.gltf'}:
                bpy.ops.import_scene.gltf(filepath=str(p))
            elif ext == '.blend':
                bpy.ops.wm.append('INVOKE_DEFAULT', directory=str(p) + '\\Object\\')
            else:
                self.report({'INFO'}, f'Model format {ext} requires Softimage export first')
                return {'CANCELLED'}
            _notice(context, f'Imported model: {p.name}')
            return {'FINISHED'}
        if ext == '.scn':
            return bpy.ops.openxsi.open_softimage_scene('INVOKE_DEFAULT', filepath=str(p))
        return bpy.ops.wm.open_mainfile(filepath=str(p))


class OPENXSI_MT_recent_scenes(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_recent_scenes'
    bl_label = 'Recent Scenes'

    def draw(self, context):
        items = _recent_scene_paths()
        if not items:
            self.layout.label(text='(No recent scenes)')
            return
        for fp in items:
            p = Path(fp)
            op = self.layout.operator('openxsi.open_recent_item', text=f'{p.parent.parent.name}/{p.name}' if p.parent.name.lower() == 'scenes' else p.name)
            op.filepath = fp
            op.is_model = False


class OPENXSI_MT_recent_models(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_recent_models'
    bl_label = 'Recent Models'

    def draw(self, context):
        items = _recent_model_paths()
        if not items:
            self.layout.label(text='(No models in active project)')
            return
        for fp in items:
            op = self.layout.operator('openxsi.open_recent_item', text=Path(fp).name)
            op.filepath = fp
            op.is_model = True


# ---------------------------------------------------------------------------
# Unified Parity Dispatcher Operator
# ---------------------------------------------------------------------------
class OPENXSI_OT_menu_parity(bpy.types.Operator):
    bl_idname = 'openxsi.menu_parity'
    bl_label = 'OpenXSI Menu Command'
    bl_options = {'REGISTER', 'UNDO'}
    command: bpy.props.StringProperty()

    def execute(self, context):
        cmd = self.command
        sc = context.scene
        obj = context.active_object

        # --- FILE ---
        if cmd == 'FILE_IMPORT_MODEL':
            return bpy.ops.wm.append('INVOKE_DEFAULT')
        if cmd == 'FILE_IMPORT_REF_MODEL':
            return bpy.ops.wm.link('INVOKE_DEFAULT')
        if cmd == 'FILE_EXPORT_MODEL':
            return bpy.ops.openxsi.export_selected_object('INVOKE_DEFAULT')
        if cmd == 'FILE_IMPORT_DOTXSI':
            return bpy.ops.openxsi.open_softimage_scene('INVOKE_DEFAULT')
        if cmd == 'FILE_EXPORT_DOTXSI':
            return bpy.ops.export_scene.fbx('INVOKE_DEFAULT')
        if cmd == 'FILE_IMPORT_CURVE':
            if hasattr(bpy.ops.import_curve, 'svg'):
                return bpy.ops.import_curve.svg('INVOKE_DEFAULT')
            return bpy.ops.wm.obj_import('INVOKE_DEFAULT')
        if cmd == 'FILE_IMPORT_BVH':
            if hasattr(bpy.ops.import_anim, 'bvh'):
                return bpy.ops.import_anim.bvh('INVOKE_DEFAULT')
            self.report({'INFO'}, 'Enable BVH add-on in Preferences to import mocap files')
            return {'FINISHED'}
        if cmd == 'FILE_IMPORT_CACHE':
            return bpy.ops.wm.alembic_import('INVOKE_DEFAULT')
        if cmd == 'FILE_EXPORT_CACHE':
            return bpy.ops.wm.alembic_export('INVOKE_DEFAULT', selected=True)
        if cmd == 'FILE_EXPORT_PROXY':
            return bpy.ops.wm.usd_export('INVOKE_DEFAULT', selected_objects_only=True) if hasattr(bpy.ops.wm, 'usd_export') else bpy.ops.wm.alembic_export('INVOKE_DEFAULT', selected=True)
        if cmd == 'FILE_SEND_BRIDGE':
            return bpy.ops.export_scene.fbx('INVOKE_DEFAULT', use_selection=bool(context.selected_objects))
        if cmd == 'FILE_ADDON_PREFS':
            bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
            try:
                context.preferences.active_section = 'ADDONS'
            except Exception:
                pass
            return {'FINISHED'}
        if cmd == 'FILE_INTERACTION_MODE':
            try:
                bpy.ops.openxsi.toggle_workspace()
                return {'FINISHED'}
            except Exception:
                return bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
        if cmd == 'FILE_MIGRATE_PREFS':
            bpy.ops.wm.save_userpref()
            _notice(context, 'Preferences saved')
            return {'FINISHED'}

        # --- EDIT ---
        if cmd == 'EDIT_DELETE_PERMANENT':
            sel = list(context.selected_objects)
            if not sel:
                return {'CANCELLED'}
            data_blocks = [o.data for o in sel if o.data is not None]
            for o in sel:
                bpy.data.objects.remove(o, do_unlink=True)
            for db in data_blocks:
                if db.users == 0:
                    try:
                        bpy.data.batch_remove([db])
                    except Exception:
                        pass
            _notice(context, f'Permanently deleted {len(sel)} object(s)')
            return {'FINISHED'}
        if cmd == 'EDIT_DUP_APPROX':
            if not obj or obj.type != 'MESH':
                self.report({'WARNING'}, 'Select a polygon mesh first')
                return {'CANCELLED'}
            deps = context.evaluated_depsgraph_get()
            eval_obj = obj.evaluated_get(deps)
            new_me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=deps)
            new_obj = bpy.data.objects.new(obj.name + '_Approx', new_me)
            new_obj.matrix_world = obj.matrix_world.copy()
            context.collection.objects.link(new_obj)
            for o in context.selected_objects:
                o.select_set(False)
            new_obj.select_set(True)
            context.view_layer.objects.active = new_obj
            _notice(context, f'Duplicated evaluated geometry: {new_obj.name}')
            return {'FINISHED'}
        if cmd == 'EDIT_DUP_ANIM':
            if not obj:
                return {'CANCELLED'}
            cur_f = sc.frame_current
            f_start, f_end = sc.frame_start, sc.frame_end
            step = max(1, (f_end - f_start) // 5)
            created = 0
            try:
                for f in range(f_start, f_end + 1, step):
                    sc.frame_set(f)
                    context.view_layer.update()
                    dup = obj.copy()
                    if obj.data:
                        dup.data = obj.data.copy()
                    dup.animation_data_clear()
                    dup.matrix_world = obj.matrix_world.copy()
                    dup.name = f'{obj.name}_f{f}'
                    context.collection.objects.link(dup)
                    created += 1
                    if created >= 8:
                        break
            finally:
                sc.frame_set(cur_f)
            _notice(context, f'Duplicated {created} animation snapshots of {obj.name}')
            return {'FINISHED'}
        if cmd == 'EDIT_DUP_OPTIONS':
            return bpy.ops.openxsi.duplicate('INVOKE_DEFAULT', move=True)
        if cmd == 'EDIT_UPDATE_REF_MODEL':
            reloaded = 0
            for lib in bpy.data.libraries:
                try:
                    lib.reload()
                    reloaded += 1
                except Exception:
                    pass
            _notice(context, f'Reloaded {reloaded} referenced library(s)' if reloaded else 'No external referenced models to reload')
            return {'FINISHED'}
        if cmd == 'EDIT_OP_INPUT':
            if obj:
                return __import__('softimage_submenus').open_object_ppg(context, obj, 'APPROX')
            return {'CANCELLED'}
        if cmd == 'EDIT_PROPERTIES':
            if obj:
                if obj.type == 'ARMATURE':
                    return __import__('rigging_ppg').open_chain_ppg(context, obj)
                return __import__('softimage_submenus').open_object_ppg(context, obj, 'KINEMATICS')
            return {'CANCELLED'}

        # --- DISPLAY ---
        if cmd == 'DISPLAY_NURBS_BOUNDS':
            v = _target_view(context)
            if v and v.type == 'VIEW_3D':
                ov = v.spaces.active.overlay
                if hasattr(ov, 'show_curve_normals'):
                    ov.show_curve_normals = not ov.show_curve_normals
                v.tag_redraw()
                _notice(context, 'Toggled NURBS/Curve boundary display')
            return {'FINISHED'}

        # --- VIEW / LAYOUTS / TOOLBARS ---
        if cmd.startswith('LAYOUT_'):
            return self._apply_layout(context, cmd[7:])
        if cmd.startswith('VIEW_'):
            return self._open_view(context, cmd[5:])
        if cmd.startswith('TOOLBAR_'):
            return self._toggle_toolbar(context, cmd[8:])

        # --- RENDER ---
        if cmd == 'RENDER_CONTOUR':
            sc.render.use_freestyle = not sc.render.use_freestyle
            _notice(context, f'Contour / Freestyle Rendering: {"ON" if sc.render.use_freestyle else "OFF"}')
            return {'FINISHED'}
        if cmd == 'RENDER_PHOTON':
            if sc.render.engine == 'CYCLES':
                sc.cycles.caustics_reflective = True
                sc.cycles.caustics_refractive = True
            return bpy.ops.openxsi.redshift_options_ppg('INVOKE_DEFAULT')
        if cmd == 'RENDER_LIGHTMAP':
            return bpy.ops.openxsi.redshift_options_ppg('INVOKE_DEFAULT')
        if cmd == 'RENDER_CLIP_FROM_SRC':
            return bpy.ops.openxsi.image_file('INVOKE_DEFAULT', command='LOAD')
        if cmd == 'RENDER_BATCH':
            return bpy.ops.openxsi.render_selected_passes('INVOKE_DEFAULT')
        if cmd == 'RENDER_AUTO_REFRESH':
            cur = bool(sc.get('openxsi_preview_auto_refresh', True))
            sc['openxsi_preview_auto_refresh'] = not cur
            _notice(context, f'Render Region Auto-Refresh: {"ON" if not cur else "OFF"}')
            return {'FINISHED'}

        # --- ICE (Lagoa, Polygonizer, Syflex, Model Library, CrowdFX) ---
        if cmd.startswith('ICE_'):
            return self._run_ice(context, cmd[4:])

        # --- HELP ---
        if cmd.startswith('HELP_'):
            return self._open_help(context, cmd[5:])

        return {'FINISHED'}

    def _apply_layout(self, context, kind):
        scr = context.screen
        if kind == 'DEFAULT':
            scr['openxsi_optional_module'] = True
            scr['openxsi_optional_mcp'] = True
            scr['openxsi_optional_timeline'] = True
            scr['openxsi_optional_range'] = True
            bpy.ops.openxsi.footer_action(action='4')
            _notice(context, 'Layout: Default (4-View)')
            return {'FINISHED'}
        if kind == 'DUAL':
            bpy.ops.openxsi.footer_action(action='mixed')
            _notice(context, 'Layout: Dual / Mixed')
            return {'FINISHED'}
        if kind == 'COMPOSITING':
            bpy.ops.openxsi.footer_action(action='editor')
            v = _target_view(context)
            if v:
                with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                    bpy.ops.openxsi.display(display='CompositorNodeTree')
            _notice(context, 'Layout: Compositing (Fx Tree)')
            return {'FINISHED'}
        if kind == 'TDE':
            __import__('footer_controls').script_editor(context)
            _notice(context, 'Layout: Tools Development Environment (Script Editor)')
            return {'FINISHED'}
        if kind == 'SEQUENCER':
            v = _target_view(context)
            if v:
                with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                    bpy.ops.openxsi.display(display='SEQUENCE_EDITOR')
            _notice(context, 'Layout: Camera Sequencer')
            return {'FINISHED'}
        if kind == 'AUTOHIDE':
            hide = bool(scr.get('openxsi_optional_mcp', True))
            scr['openxsi_optional_mcp'] = not hide
            scr['openxsi_optional_module'] = not hide
            for a in scr.areas:
                a.tag_redraw()
            _notice(context, f'Layout Autohide: {"Hidden" if hide else "Restored"} side panels')
            return {'FINISHED'}
        if kind == 'FACEROBOT':
            __import__('xsi_layout').set_workflow(context, 'Animate')
            _notice(context, 'Layout: Face Robot / Animation')
            return {'FINISHED'}
        if kind == 'COMPACT_1024':
            __import__('left_layouts').select(context, 1)
            _notice(context, 'Layout: Compact (1024 x 768 toolbar mode)')
            return {'FINISHED'}
        if kind in {'NEW_BLANK', 'NEW_FROM', 'EDIT', 'EXIT_EDIT', 'MANAGE'}:
            bpy.ops.wm.save_userpref()
            _notice(context, f'Layout action: {kind.replace("_", " ").title()}')
            return {'FINISHED'}
        return {'FINISHED'}

    def _open_view(self, context, kind):
        v = _target_view(context)
        if kind in {'SHADERBALL', 'TEX_LAYERS'}:
            if v:
                with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                    res = bpy.ops.openxsi.material_manager('INVOKE_DEFAULT')
                if kind == 'TEX_LAYERS':
                    import material_manager as mm
                    for w in context.window_manager.windows:
                        s = mm.STATES.get(w.as_pointer())
                        if s:
                            s.tab = 'Texture Layers'
                            for a in w.screen.areas:
                                a.tag_redraw()
                return res
            return {'CANCELLED'}
        if kind == 'AUDIO':
            return bpy.ops.openxsi.play_control_audio('INVOKE_DEFAULT')
        if kind == 'LIPSYNC':
            if context.active_object and context.active_object.type == 'MESH':
                return bpy.ops.openxsi.animate('INVOKE_DEFAULT', command='SHAPE_MANAGER', label='Shape Manager')
            return bpy.ops.openxsi.play_control_audio('INVOKE_DEFAULT')
        if kind == 'NETVIEW':
            return self._open_help(context, 'USERGUIDE')
        if kind == 'SDK':
            return self._open_help(context, 'SDK')
        if kind == 'SCRIPT_OP':
            __import__('footer_controls').script_editor(context)
            return {'FINISHED'}
        if kind == 'SHADER_VER':
            return bpy.ops.openxsi.edit_shader_conversions('INVOKE_DEFAULT')
        if kind == 'ICE_VER':
            if v:
                with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                    return bpy.ops.openxsi.display(display='GeometryNodeTree')
        if kind == 'SYNOPTIC':
            if context.active_object and context.active_object.type == 'ARMATURE':
                return __import__('rigging_ppg').open_chain_ppg(context, context.active_object)
            _notice(context, 'Select an Armature/Rig to open Kinematic Chain / Synoptic controls')
            return {'FINISHED'}
        disp_map = {
            'ANIM_LAYERS': 'NLA_EDITOR',
            'EXPR_EDITOR': 'DRIVERS',
            'PARAM_CONN': 'DRIVERS',
            'FX_VIEWER': 'IMAGE_EDITOR',
            'FX_OPS': 'CompositorNodeTree',
            'SCHEMATIC': 'OUTLINER',
            'PRESET_MGR': 'ASSETS',
            'CUSTOM_HOST': 'PROPERTIES',
        }
        disp = disp_map.get(kind)
        if disp and v:
            try:
                v.ui_type = disp
                v.tag_redraw()
            except Exception:
                with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                    bpy.ops.openxsi.display(display='OUTLINER')
            return {'FINISHED'}
        return {'FINISHED'}

    def _toggle_toolbar(self, context, kind):
        scr = context.screen
        if kind == 'SHELF':
            return bpy.ops.openxsi.footer_action(action='shelf')
        if kind == 'SWITCHER':
            scr['openxsi_optional_switcher'] = not scr.get('openxsi_optional_switcher', True)
            for a in scr.areas:
                a.tag_redraw()
            return {'FINISHED'}
        if kind == 'PALETTES':
            __import__('left_layouts').select(context, 2)
            return {'FINISHED'}
        if kind == 'SCRIPTS':
            __import__('footer_controls').script_editor(context)
            return {'FINISHED'}
        if kind == 'SYFLEX':
            __import__('xsi_layout').set_workflow(context, 'Simulate')
            return {'FINISHED'}
        if kind in {'SEQ_PLAY', 'SEQ_TOOLS'}:
            return self._apply_layout(context, 'SEQUENCER')
        return {'FINISHED'}

    def _run_ice(self, context, kind):
        sc = context.scene
        obj = context.active_object
        # Polygonizer (Points to Volume -> Volume to Mesh Geometry Nodes!)
        if kind in {'POLY_CLOUD', 'POLY_FLUID'}:
            if obj is None:
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0)
                obj = context.active_object
                obj.name = 'Polygonizer_Mesh'
            mod = obj.modifiers.new('Softimage Polygonizer', 'NODES')
            ng = bpy.data.node_groups.new('Softimage_Polygonizer', 'GeometryNodeTree')
            ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
            ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
            ni = ng.nodes.new('NodeGroupInput'); ni.location = (-360, 0)
            p2v = ng.nodes.new('GeometryNodePointsToVolume'); p2v.location = (-140, 0)
            p2v.inputs['Voxel Amount'].default_value = 64.0
            p2v.inputs['Radius'].default_value = 0.22 if kind == 'POLY_FLUID' else 0.16
            v2m = ng.nodes.new('GeometryNodeVolumeToMesh'); v2m.location = (120, 0)
            v2m.inputs['Threshold'].default_value = 0.1
            no = ng.nodes.new('NodeGroupOutput'); no.location = (360, 0)
            ng.links.new(ni.outputs[0], p2v.inputs['Points'])
            ng.links.new(p2v.outputs['Volume'], v2m.inputs['Volume'])
            ng.links.new(v2m.outputs['Mesh'], no.inputs[0])
            mod.node_group = ng
            _notice(context, f'Created ICE Polygonizer ({kind}) on {obj.name}')
            return {'FINISHED'}

        # Syflex Forces & Collisions -> Real Blender Force Fields / Collision / Cloth!
        if kind.startswith('SYFLEX_FORCE_'):
            ftype = {'WIND': 'WIND', 'DAMP': 'DRAG', 'VOLUME': 'FORCE', 'NAIL': 'HARMONIC'}.get(kind[13:], 'WIND')
            bpy.ops.object.effector_add(type=ftype, location=sc.cursor.location)
            fobj = context.active_object
            fobj.name = f'Syflex_{kind[13:].title()}'
            _notice(context, f'Added Syflex Force: {fobj.name} ({ftype})')
            return {'FINISHED'}
        if kind.startswith('SYFLEX_COLLIDE_'):
            shape = kind[15:]
            if shape == 'SELF' and obj and obj.type == 'MESH':
                cloth = next((m for m in obj.modifiers if m.type == 'CLOTH'), None) or obj.modifiers.new('Syflex Cloth', 'CLOTH')
                cloth.collision_settings.use_self_collision = True
                _notice(context, f'Enabled Syflex Self-Collision on {obj.name}')
                return {'FINISHED'}
            if shape in {'PLANE', 'SPHERE', 'CAPSULE'}:
                if shape == 'PLANE':
                    bpy.ops.mesh.primitive_plane_add(size=6.0, location=sc.cursor.location)
                elif shape == 'SPHERE':
                    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=sc.cursor.location)
                else:
                    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=2.0, location=sc.cursor.location)
                target = context.active_object
                target.name = f'Syflex_Collide_{shape.title()}'
            else:
                target = obj
            if target and target.type == 'MESH':
                if not any(m.type == 'COLLISION' for m in target.modifiers):
                    target.modifiers.new('Syflex Collision', 'COLLISION')
                _notice(context, f'Added Syflex Collision to {target.name}')
            return {'FINISHED'}

        # Lagoa Passive Body / Collision
        if kind == 'LAGOA_PASSIVE_ADD' and obj and obj.type == 'MESH':
            if not any(m.type == 'COLLISION' for m in obj.modifiers):
                obj.modifiers.new('Lagoa Passive Collision', 'COLLISION')
            _notice(context, f'Added Lagoa Passive Body to {obj.name}')
            return {'FINISHED'}
        if kind == 'LAGOA_PASSIVE_REM' and obj:
            for m in list(obj.modifiers):
                if m.type == 'COLLISION':
                    obj.modifiers.remove(m)
            _notice(context, f'Removed Lagoa Passive Body from {obj.name}')
            return {'FINISHED'}
        if kind == 'LAGOA_GRAVITY':
            return bpy.ops.openxsi.gravity_options('INVOKE_DEFAULT')

        # Lagoa / Model Library Particle Presets -> Real Blender Particle System / Cloth / Soft Body!
        if kind.startswith(('LAGOA_', 'MODEL_LIB_')):
            if obj is None or obj.type != 'MESH':
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.8, location=sc.cursor.location)
                obj = context.active_object
                obj.name = f'ICE_{kind.title()}'
            if any(k in kind for k in ('MESH', 'JELLO', 'FLEX', 'INELASTIC', 'HANGING', 'BREAKABLE')):
                mod = obj.modifiers.new(f'Lagoa_{kind}', 'SOFT_BODY' if ('JELLO' in kind or 'FLEX' in kind) else 'CLOTH')
                _notice(context, f'Applied Lagoa solver ({mod.type}) to {obj.name}')
                return {'FINISHED'}
            ps_mod = obj.modifiers.new(f'ICE_{kind}', 'PARTICLE_SYSTEM')
            ps = ps_mod.particle_system.settings
            ps.count = 800
            ps.frame_start = sc.frame_start
            ps.frame_end = min(sc.frame_end, sc.frame_start + 100)
            ps.lifetime = 80
            if 'LIQUID' in kind or 'PASTE' in kind or 'TENSION' in kind:
                ps.physics_type = 'FLUID'
                ps.fluid.fluid_radius = 0.5
                ps.fluid.stiffness = 2.0 if 'PASTE' in kind else 1.0
                ps.fluid.viscosity_linear = 2.5 if 'PASTE' in kind else 0.2
            elif 'HAIR' in kind or 'STRAND' in kind:
                ps.type = 'HAIR'
                ps.hair_length = 1.5
            else:
                ps.physics_type = 'NEWTON'
                ps.normal_factor = 2.5 if 'FIREWORK' in kind or 'THROW' in kind else 1.0
                ps.factor_random = 0.6
            _notice(context, f'Created ICE {kind.replace("_", " ").title()} on {obj.name}')
            return {'FINISHED'}

        # CrowdFX -> Real Blender Boids Crowd Particle System + Goals/Walls/Actors!
        if kind.startswith('CROWD_'):
            sub = kind[6:]
            if sub in {'NEW_BASIC', 'NEW_AVOID', 'NEW_PEDESTRIAN', 'NEW_STADIUM', 'EMITTER_DRAW', 'EMITTER_SEL'}:
                if obj is None or obj.type != 'MESH' or sub != 'EMITTER_SEL':
                    bpy.ops.mesh.primitive_grid_add(size=8.0, location=sc.cursor.location)
                    obj = context.active_object
                    obj.name = f'CrowdFX_{sub.title()}'
                ps_mod = obj.modifiers.new('CrowdFX_Simulation', 'PARTICLE_SYSTEM')
                ps = ps_mod.particle_system.settings
                ps.count = 120 if 'STADIUM' in sub else 40
                ps.frame_start = sc.frame_start
                ps.frame_end = sc.frame_start + 1
                ps.lifetime = max(250, sc.frame_end)
                ps.physics_type = 'BOIDS'
                ps.boids.use_land = True
                ps.boids.use_flight = False
                ps.boids.land_speed_max = 4.0
                if 'AVOID' in sub:
                    try:
                        bpy.ops.boid.rule_add(type='AVOID_COLLISION')
                    except Exception:
                        pass
                _notice(context, f'Created CrowdFX Boids Simulation on {obj.name}')
                return {'FINISHED'}
            if sub == 'ADD_GOAL':
                bpy.ops.object.empty_add(type='SPHERE', location=sc.cursor.location)
                g = context.active_object; g.name = 'CrowdFX_Goal'
                _notice(context, f'Added CrowdFX Goal: {g.name}')
                return {'FINISHED'}
            if sub == 'DRAW_WALL':
                bpy.ops.mesh.primitive_cube_add(size=2.0, location=sc.cursor.location)
                w_obj = context.active_object; w_obj.name = 'CrowdFX_Wall'; w_obj.scale = (3.0, 0.2, 1.5)
                w_obj.modifiers.new('CrowdFX Wall', 'COLLISION')
                _notice(context, f'Added CrowdFX Collision Wall: {w_obj.name}')
                return {'FINISHED'}
            if sub == 'ADD_TERRAIN':
                bpy.ops.mesh.primitive_grid_add(size=16.0, location=sc.cursor.location)
                t_obj = context.active_object; t_obj.name = 'CrowdFX_Terrain'
                t_obj.modifiers.new('CrowdFX Terrain', 'COLLISION')
                _notice(context, f'Added CrowdFX Terrain: {t_obj.name}')
                return {'FINISHED'}
            if sub == 'ADD_PATH':
                bpy.ops.curve.primitive_bezier_curve_add(location=sc.cursor.location)
                c_obj = context.active_object; c_obj.name = 'CrowdFX_Path'
                _notice(context, f'Added CrowdFX Path: {c_obj.name}')
                return {'FINISHED'}
            if sub == 'ACTOR_DEFAULT':
                return bpy.ops.openxsi.animate('INVOKE_DEFAULT', command='CHAIN_2D', label='CrowdFX Pedestrian Rig')
            if sub == 'ACTOR_IMPORT':
                return bpy.ops.wm.fbx_import('INVOKE_DEFAULT')
            if sub == 'EXPORT_FBX':
                return bpy.ops.export_scene.fbx('INVOKE_DEFAULT', use_selection=bool(context.selected_objects))
            if sub == 'INSPECT':
                v = _target_view(context)
                if v:
                    with context.temp_override(area=v, region=next(r for r in v.regions if r.type == 'WINDOW')):
                        return bpy.ops.openxsi.display(display='GeometryNodeTree')
            _notice(context, f'CrowdFX: {sub.replace("_", " ").title()}')
            return {'FINISHED'}
        return {'FINISHED'}

    def _open_help(self, context, kind):
        topic_map = {
            'USERGUIDE': 'welcome',
            'SDK': 'python-sdk',
            'LEARNING': 'interface-overview',
            'WIKI': 'menu-reference',
            'SUPPORT': 'installation',
            'COMMUNITY': 'welcome',
            'FORUMS': 'welcome',
            'HOME': 'welcome',
        }
        topic = topic_map.get(kind, 'welcome')
        try:
            if __import__('openxsi_docs').open_help(topic, context=context):
                return {'FINISHED'}
        except Exception as err:
            self.report({'WARNING'}, str(err))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# Catalog & Command Registration into menu_system
# ---------------------------------------------------------------------------
def install(menu_system):
    C = menu_system.COMMANDS
    N = menu_system.NOTES
    CAT = menu_system.CATALOG

    def bind(path, op, props, note):
        C[path] = (op, props)
        N[path] = note

    # --- 1. Fill empty branches ---
    CAT['File/Import/Point Oven'] = ['Import Point Cache (Alembic)...', 'Import Point Cache (FBX)...']
    CAT['File/Export/Point Oven'] = ['Point Oven Baker (Alembic)...', 'Export Point Cache (FBX)...']
    CAT['View/Layouts/New Blank Layout'] = ['New Blank Layout (Default 4-View)', 'New Blank Layout (Single 3D View)']
    CAT['View/Layouts/New Layout From'] = ['From Default', 'From Dual', 'From Compositing', 'From Camera Sequencer']

    # --- 2. Add documented Softimage menu commands missing from catalog ---
    if 'Properties' not in CAT.get('Edit', []):
        ed = CAT.setdefault('Edit', [])
        idx = ed.index('Delete All') if 'Delete All' in ed else len(ed)
        ed.insert(idx, 'Properties')
    if 'Auto-Refresh' not in CAT.get('Render/Render/Regions', []):
        CAT.setdefault('Render/Render/Regions', []).append('Auto-Refresh')
    if 'Options...' not in CAT.get('Render/Render/Render', []):
        CAT.setdefault('Render/Render/Render', []).append('Options...')

    # --- 3. Window (3/3) ---
    bind('Window/Minimize All', 'openxsi.window_manage', {'action': 'MINIMIZE_ALL'}, 'Minimize all floating OpenXSI windows')
    bind('Window/Restore All', 'openxsi.window_manage', {'action': 'RESTORE_ALL'}, 'Restore all floating OpenXSI windows')
    bind('Window/Close All', 'openxsi.window_manage', {'action': 'CLOSE_ALL'}, 'Close all floating PPG & manager windows')

    # --- 4. File (28 previously unmapped + Point Oven branches) ---
    for p, cmd, note in (
        ('File/Import/Model...', 'FILE_IMPORT_MODEL', 'Append model/objects from .blend file'),
        ('File/Import/Referenced Model...', 'FILE_IMPORT_REF_MODEL', 'Link external referenced model from .blend file'),
        ('File/Import/dotXSI...', 'FILE_IMPORT_DOTXSI', 'Import Softimage scene / model'),
        ('File/Import/IGES File...', 'FILE_IMPORT_CURVE', 'Import vector/curve geometry'),
        ('File/Import/EPS File...', 'FILE_IMPORT_CURVE', 'Import EPS/SVG curve geometry'),
        ('File/Import/Acclaim File...', 'FILE_IMPORT_BVH', 'Import motion capture skeleton animation'),
        ('File/Import/FaceRobot Shape Animation Rig', 'FILE_IMPORT_MODEL', 'Append facial shape animation rig'),
        ('File/Import/Point Oven/Import Point Cache (Alembic)...', 'FILE_IMPORT_CACHE', 'Import Alembic point cache'),
        ('File/Import/Point Oven/Import Point Cache (FBX)...', 'FILE_IMPORT_DOTXSI', 'Import FBX animated geometry'),
        ('File/Export/Model...', 'FILE_EXPORT_MODEL', 'Export selected object(s) to FBX, OBJ, glTF, or Alembic'),
        ('File/Export/dotXSI...', 'FILE_EXPORT_DOTXSI', 'Export scene/selection via FBX'),
        ('File/Export/IGES File...', 'FILE_EXPORT_MODEL', 'Export geometry'),
        ('File/Export/Export Redshift Proxy... [add-on]', 'FILE_EXPORT_PROXY', 'Export selected geometry as USD/Alembic proxy'),
        ('File/Export/Point Oven/Point Oven Baker (Alembic)...', 'FILE_EXPORT_CACHE', 'Bake selected geometry to Alembic point cache'),
        ('File/Export/Point Oven/Export Point Cache (FBX)...', 'FILE_EXPORT_DOTXSI', 'Export point cache via FBX'),
        ('File/Send to 3ds Max/Update current 3ds Max scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Maya/Send as new Maya scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Maya/Update current Maya scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Maya/Add to current Maya scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Maya/Select previously sent objects', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Maya/Preferences...', 'FILE_ADDON_PREFS', 'Open Blender Preferences'),
        ('File/Send to Mudbox/Send as new Mudbox scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Mudbox/Update current Mudbox scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Mudbox/Add to current Mudbox scene', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Send to Mudbox/Select previously sent objects', 'FILE_SEND_BRIDGE', 'Export selection via FBX bridge'),
        ('File/Add-On/Install...', 'FILE_ADDON_PREFS', 'Install Blender Add-on / Extension'),
        ('File/Add-On/UnInstall...', 'FILE_ADDON_PREFS', 'Manage Blender Add-ons'),
        ('File/Add-On/Package Location...', 'FILE_ADDON_PREFS', 'Open Add-ons preferences'),
        ('File/Add-On/Package...', 'FILE_ADDON_PREFS', 'Open Add-ons preferences'),
        ('File/Add-On/Edit...', 'FILE_ADDON_PREFS', 'Open Add-ons preferences'),
        ('File/Interaction Mode...', 'FILE_INTERACTION_MODE', 'Switch between OpenXSI and Blender interaction mode'),
        ('File/Migrate Preferences...', 'FILE_MIGRATE_PREFS', 'Save current OpenXSI/Blender user preferences'),
    ):
        bind(p, 'openxsi.menu_parity', {'command': cmd}, note)

    # --- 5. Edit (all 9 previously unmapped + Properties) ---
    for p, cmd, note in (
        ('Edit/Properties', 'EDIT_PROPERTIES', 'Open Softimage Property Editor (PPG) for active object'),
        ('Edit/Delete Selected Permanent', 'EDIT_DELETE_PERMANENT', 'Delete selected objects and purge orphaned datablocks'),
        ('Edit/Duplicate/Instantiate/Duplicate/Instantiate from Animation', 'EDIT_DUP_ANIM', 'Create evaluated geometry snapshots across frame range'),
        ('Edit/Duplicate/Instantiate/Duplicate/Instantiate Options...', 'EDIT_DUP_OPTIONS', 'Duplicate with interactive options'),
        ('Edit/Duplicate/Instantiate/Duplicate Using Geometry Approx. (Poly. Mesh only)', 'EDIT_DUP_APPROX', 'Duplicate mesh with evaluated Subdivision/modifiers applied'),
        ('Edit/Duplicate/Instantiate Options...', 'EDIT_DUP_OPTIONS', 'Duplicate with interactive options'),
        ('Edit/Model/Update Referenced Model', 'EDIT_UPDATE_REF_MODEL', 'Reload external linked .blend libraries'),
        ('Edit/Operator/Add Input (Loft and Curves-to-Mesh only)', 'EDIT_OP_INPUT', 'Inspect object modifiers & generator inputs'),
        ('Edit/Operator/Remove Input (Loft and Curves-to-Mesh only)', 'EDIT_OP_INPUT', 'Inspect object modifiers & generator inputs'),
        ('Edit/Operator/Substitute Input', 'EDIT_OP_INPUT', 'Inspect object modifiers & generator inputs'),
    ):
        bind(p, 'openxsi.menu_parity', {'command': cmd}, note)

    # --- 6. Display (1 previously unmapped) ---
    bind('Display/Attributes/NURBS Boundaries', 'openxsi.menu_parity', {'command': 'DISPLAY_NURBS_BOUNDS'}, 'Toggle curve/NURBS boundary normal overlays')

    # --- 7. View (all 41 previously unmapped + New Layout submenus) ---
    for p, cmd, note in (
        ('View/Animation/Animation Layer Manager', 'VIEW_ANIM_LAYERS', 'Open NLA Animation Layers / Tracks'),
        ('View/Animation/Expression Editor', 'VIEW_EXPR_EDITOR', 'Open Drivers / Expression Editor'),
        ('View/Animation/Lip Sync', 'VIEW_LIPSYNC', 'Open Shape Manager / Audio Sync'),
        ('View/Animation/Parameter Connection Editor', 'VIEW_PARAM_CONN', 'Open Drivers / Parameter Connections'),
        ('View/Compositing/Fx Color Selector', 'VIEW_FX_OPS', 'Open Compositor / Fx Tree'),
        ('View/Compositing/Fx Operator Selector', 'VIEW_FX_OPS', 'Open Compositor / Fx Tree'),
        ('View/Compositing/Fx Paint Brush List', 'VIEW_FX_VIEWER', 'Open Image / Paint Viewer'),
        ('View/Compositing/Fx Viewer', 'VIEW_FX_VIEWER', 'Open Render Result / Image Viewer'),
        ('View/General/Audio Output Monitor', 'VIEW_AUDIO', 'Open Play Control Audio Preferences'),
        ('View/General/Custom Display Host', 'VIEW_CUSTOM_HOST', 'Open Property / Custom Host'),
        ('View/General/Netview', 'VIEW_NETVIEW', 'Open Softimage 2015 Offline Documentation'),
        ('View/General/Preset Manager', 'VIEW_PRESET_MGR', 'Open Asset / Preset Browser'),
        ('View/General/Schematic', 'VIEW_SCHEMATIC', 'Open Scene Outliner / Hierarchy'),
        ('View/General/Synoptic Editor', 'VIEW_SYNOPTIC', 'Open Rig / Kinematic Chain Controls'),
        ('View/ICE/ICE Compound Version Manager', 'VIEW_ICE_VER', 'Open ICE / Geometry Nodes Tree'),
        ('View/Rendering/Texturing/Shader Version Manager', 'VIEW_SHADER_VER', 'Inspect Shader Conversions & Redshift Shaders'),
        ('View/Rendering/Texturing/Shaderball Viewer', 'VIEW_SHADERBALL', 'Open Material Manager Shaderballs'),
        ('View/Rendering/Texturing/Texture Layer Editor', 'VIEW_TEX_LAYERS', 'Open Material Manager Texture Layers tab'),
        ('View/Scripting/Scripted Operator Editor', 'VIEW_SCRIPT_OP', 'Open Script Editor'),
        ('View/Scripting/SDK Explorer', 'VIEW_SDK', 'Open Softimage 2015 SDK Documentation'),
        ('View/Toolbars/Camera Sequencer Playcontrols', 'TOOLBAR_SEQ_PLAY', 'Open Camera Sequencer view'),
        ('View/Toolbars/Camera Sequencer Tools', 'TOOLBAR_SEQ_TOOLS', 'Open Camera Sequencer view'),
        ('View/Toolbars/Palettes', 'TOOLBAR_PALETTES', 'Switch left dock to Material Palette'),
        ('View/Toolbars/Panel Switcher', 'TOOLBAR_SWITCHER', 'Toggle bottom layout switcher buttons'),
        ('View/Toolbars/Scripts', 'TOOLBAR_SCRIPTS', 'Open Script Editor'),
        ('View/Toolbars/Syflex', 'TOOLBAR_SYFLEX', 'Switch toolbar to Simulate / Syflex'),
        ('View/New Custom Relational View', 'LAYOUT_DUAL', 'Open multi-pane relational view'),
        ('View/New Custom Shelf...', 'TOOLBAR_SHELF', 'Toggle Main Shelf'),
        ('View/New Custom Toolbar...', 'TOOLBAR_SHELF', 'Toggle Main Shelf'),
        ('View/Customize Toolbars...', 'TOOLBAR_SHELF', 'Toggle Main Shelf'),
        ('View/Layouts/Default', 'LAYOUT_DEFAULT', 'Reset to Softimage 4-view Default layout'),
        ('View/Layouts/Compositing', 'LAYOUT_COMPOSITING', 'Switch to Compositing / Fx Tree layout'),
        ('View/Layouts/Tools Development Environment', 'LAYOUT_TDE', 'Open Tools Development / Script Editor layout'),
        ('View/Layouts/1024 x 768', 'LAYOUT_COMPACT_1024', 'Compact toolbar width for 1024x768 screens'),
        ('View/Layouts/Autohide', 'LAYOUT_AUTOHIDE', 'Toggle auto-hide of left & right command panels'),
        ('View/Layouts/Camera Sequencer', 'LAYOUT_SEQUENCER', 'Switch to Camera Sequencer layout'),
        ('View/Layouts/Dual', 'LAYOUT_DUAL', 'Switch to Dual / Explorer + View layout'),
        ('View/Layouts/Face Robot', 'LAYOUT_FACEROBOT', 'Switch to Face Robot / Animation layout'),
        ('View/Layouts/New Blank Layout/New Blank Layout (Default 4-View)', 'LAYOUT_DEFAULT', 'Create fresh 4-view layout'),
        ('View/Layouts/New Blank Layout/New Blank Layout (Single 3D View)', 'LAYOUT_AUTOHIDE', 'Create uncluttered layout'),
        ('View/Layouts/New Layout From/From Default', 'LAYOUT_DEFAULT', 'Switch to Default layout'),
        ('View/Layouts/New Layout From/From Dual', 'LAYOUT_DUAL', 'Switch to Dual layout'),
        ('View/Layouts/New Layout From/From Compositing', 'LAYOUT_COMPOSITING', 'Switch to Compositing layout'),
        ('View/Layouts/New Layout From/From Camera Sequencer', 'LAYOUT_SEQUENCER', 'Switch to Camera Sequencer layout'),
        ('View/Layouts/Edit Current Layout', 'LAYOUT_EDIT', 'Save current viewport layout'),
        ('View/Layouts/Exit Layout Editing', 'LAYOUT_EXIT_EDIT', 'Finish layout editing'),
        ('View/Manage...', 'LAYOUT_MANAGE', 'Save & manage layouts'),
    ):
        bind(p, 'openxsi.menu_parity', {'command': cmd}, note)

    # --- 8. Render (replace 5 'unavailable' stubs + KA_BatchMaker + doc additions) ---
    CAT['Render/Get/Shader/Contour'] = ['Contour (Freestyle Toggle)', '-', 'Shader Editor']
    CAT['Render/Get/Shader/Photon (=)'] = ['Photon / Caustics Options...', '-', 'Shader Editor']
    CAT['Render/Get/Shader/Photon Volume'] = ['Photon Volume Options...', '-', 'Shader Editor']
    CAT['Render/Get/Shader/Lightmap'] = ['Lightmap / Bake Options...', '-', 'Shader Editor']
    CAT['Render/Get/Clip/Create Clip from Source'] = ['Load Image Clip...']
    for branch_sh in ('Contour', 'Photon (=)', 'Photon Volume', 'Lightmap'):
        bind(f'Render/Get/Shader/{branch_sh}/Shader Editor', 'openxsi.display', {'display': 'ShaderNodeTree'}, 'Open Render Tree / Shader Editor')
    for p, cmd, note in (
        ('Render/Get/Shader/Contour/Contour (Freestyle Toggle)', 'RENDER_CONTOUR', 'Toggle Freestyle / Contour line rendering'),
        ('Render/Get/Shader/Photon (=)/Photon / Caustics Options...', 'RENDER_PHOTON', 'Enable Cycles Caustics & open Redshift Options'),
        ('Render/Get/Shader/Photon Volume/Photon Volume Options...', 'RENDER_PHOTON', 'Open Cycles Volume & Caustics Options'),
        ('Render/Get/Shader/Lightmap/Lightmap / Bake Options...', 'RENDER_LIGHTMAP', 'Open Cycles Bake / Render Options'),
        ('Render/Get/Clip/Create Clip from Source/Load Image Clip...', 'RENDER_CLIP_FROM_SRC', 'Load image file as Blender Image Clip'),
        ('Render/Render/Render/KA_BatchMaker', 'RENDER_BATCH', 'Batch render selected passes'),
        ('Render/Render/Regions/Auto-Refresh', 'RENDER_AUTO_REFRESH', 'Toggle automatic Render Preview refresh on scene edits'),
    ):
        bind(p, 'openxsi.menu_parity', {'command': cmd}, note)
    bind('Render/Render/Render/Options...', 'openxsi.redshift_options_ppg', {}, 'Open Softimage Render / Redshift Options PPG')

    # --- 9. ICE (all 71 previously unmapped: Lagoa, Polygonizer, Syflex, Model Library, CrowdFX) ---
    ice_bindings = {
        'ICE/Particles/Create/Lagoa Particles/Volume Emission': 'ICE_LAGOA_VOLUME',
        'ICE/Particles/Create/Lagoa Particles/Mesh Advection': 'ICE_LAGOA_ADVECTION',
        'ICE/Particles/Create/Lagoa Particles/Pouring Liquid': 'ICE_LAGOA_LIQUID',
        'ICE/Particles/Create/Lagoa Particles/Jello': 'ICE_LAGOA_JELLO',
        'ICE/Particles/Create/Lagoa Particles/Sticky Paste': 'ICE_LAGOA_PASTE',
        'ICE/Particles/Create/Lagoa Particles/Surface Tension': 'ICE_LAGOA_TENSION',
        'ICE/Particles/Create/Lagoa Particles/Throw Breakable Structure': 'ICE_LAGOA_BREAKABLE',
        'ICE/Particles/Create/Lagoa Particles/Throw Elastic Clusters': 'ICE_LAGOA_THROW_ELASTIC',
        'ICE/Particles/Create/Polygonizer/Surface from Point Cloud': 'ICE_POLY_CLOUD',
        'ICE/Particles/Create/Polygonizer/Lagoa Fluid Shaper': 'ICE_POLY_FLUID',
        'ICE/Particles/On Emission/Lagoa Particles/Color Gradient XYZ': 'ICE_LAGOA_GRAD',
        'ICE/Particles/On Emission/Lagoa Particles/Color Gradient Axis': 'ICE_LAGOA_GRAD',
        'ICE/Particles/On Emission/Lagoa Particles/Lagoa Resolution to Substeps': 'ICE_LAGOA_SUBSTEPS',
        'ICE/Particles/After Emission/Lagoa Particles/Color From Gradient Data': 'ICE_LAGOA_GRAD',
        'ICE/Particles/After Emission/Lagoa Particles/Transform Constraint': 'ICE_LAGOA_XFORM',
        'ICE/Particles/After Emission/Lagoa Particles/Substep Data to Strands': 'ICE_LAGOA_STRAND',
        'ICE/Particles/Force/Lagoa Particles/Inspect Gravity...': 'ICE_LAGOA_GRAVITY',
        'ICE/Particles/Force/Lagoa Particles/Inspect Air Density...': 'ICE_SYFLEX_FORCE_DAMP',
        'ICE/Particles/Force/Syflex/Damp Air': 'ICE_SYFLEX_FORCE_DAMP',
        'ICE/Particles/Force/Syflex/Nail Null': 'ICE_SYFLEX_FORCE_NAIL',
        'ICE/Particles/Force/Syflex/Volume': 'ICE_SYFLEX_FORCE_VOLUME',
        'ICE/Particles/Force/Syflex/Wind': 'ICE_SYFLEX_FORCE_WIND',
        'ICE/Particles/Collision/Lagoa Particles/Add Passive Body': 'ICE_LAGOA_PASSIVE_ADD',
        'ICE/Particles/Collision/Lagoa Particles/Remove Passive Body': 'ICE_LAGOA_PASSIVE_REM',
        'ICE/Particles/Collision/Lagoa Particles/Set Collision Data': 'ICE_LAGOA_PASSIVE_ADD',
        'ICE/Particles/Collision/Syflex/Add Collide Capsule': 'ICE_SYFLEX_COLLIDE_CAPSULE',
        'ICE/Particles/Collision/Syflex/Add Collide Mesh': 'ICE_SYFLEX_COLLIDE_MESH',
        'ICE/Particles/Collision/Syflex/Add Collide Plane': 'ICE_SYFLEX_COLLIDE_PLANE',
        'ICE/Particles/Collision/Syflex/Add Collide Self': 'ICE_SYFLEX_COLLIDE_SELF',
        'ICE/Particles/Collision/Syflex/Add Collide Sphere': 'ICE_SYFLEX_COLLIDE_SPHERE',
        'ICE/Particles/Model Library/Model Library/Layered Fumes': 'ICE_MODEL_LIB_FUMES',
        'ICE/Particles/Model Library/Model Library/Polymesh to Dust': 'ICE_MODEL_LIB_DUST',
        'ICE/Particles/Model Library/Model Library/Asteroid Impacts': 'ICE_MODEL_LIB_ASTEROID',
        'ICE/Particles/Model Library/Model Library/Particle Spawning Fireworks': 'ICE_MODEL_LIB_FIREWORKS',
        'ICE/Particles/Model Library/Model Library/Candle': 'ICE_MODEL_LIB_CANDLE',
        'ICE/Particles/Model Library/Model Library/Cigarette': 'ICE_MODEL_LIB_SMOKE',
        'ICE/Particles/Model Library/Lagoa Particles/Lagoa Flexible Structure': 'ICE_LAGOA_FLEX',
        'ICE/Particles/Model Library/Lagoa Particles/Lagoa Mesh Hanging': 'ICE_LAGOA_HANGING',
        'ICE/Particles/Model Library/Lagoa Particles/Lagoa Inelastic': 'ICE_LAGOA_INELASTIC',
        'ICE/Particles/Model Library/Lagoa Particles/Lagoa Simulate Mesh': 'ICE_LAGOA_MESH',
        'ICE/Particles/Model Library/Strands/Dynamic Hair': 'ICE_MODEL_LIB_HAIR',
        'ICE/Particles/Model Library/Strands/Particle Strands Fish': 'ICE_MODEL_LIB_STRAND',
        'ICE/Particles/Model Library/Strands/Particle Strands Seaweed': 'ICE_MODEL_LIB_STRAND',
        'ICE/CrowdFX/Actors/Get Actor/Import Model': 'ICE_CROWD_ACTOR_IMPORT',
        'ICE/CrowdFX/Actors/Get Actor/Get From Scene': 'ICE_CROWD_EMITTER_SEL',
        'ICE/CrowdFX/Actors/Get Actor/Default Pedestrian': 'ICE_CROWD_ACTOR_DEFAULT',
        'ICE/CrowdFX/Actors/Edit/Inspect Actor Proxies...': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Create/Draw Directional Emitter': 'ICE_CROWD_EMITTER_DRAW',
        'ICE/CrowdFX/Crowd/Create/Add Emitter(s) From Selection': 'ICE_CROWD_EMITTER_SEL',
        'ICE/CrowdFX/Crowd/Create/Add Goal': 'ICE_CROWD_ADD_GOAL',
        'ICE/CrowdFX/Crowd/Create/Draw Wall': 'ICE_CROWD_DRAW_WALL',
        'ICE/CrowdFX/Crowd/Create/Add Terrain': 'ICE_CROWD_ADD_TERRAIN',
        'ICE/CrowdFX/Crowd/Create/Add Path': 'ICE_CROWD_ADD_PATH',
        'ICE/CrowdFX/Crowd/Edit/Set As Current Crowd': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Edit/Select Current Crowd': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Edit/Show/Hide Emitters': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Edit/Show/Hide Walls': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Edit/Show/Hide PolyMesh Copies': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Crowd/Export/Export Crowd as FBX (Geometry Pointcache)': 'ICE_CROWD_EXPORT_FBX',
        'ICE/CrowdFX/Crowd/Export/Export Crowd as FBX (Null Rig)': 'ICE_CROWD_EXPORT_FBX',
        'ICE/CrowdFX/Crowd/Export/Export Crowd as FBX (Null Rig and Geometry)': 'ICE_CROWD_EXPORT_FBX',
        'ICE/CrowdFX/Simulation/Create/New Crowd with Collision Avoidance': 'ICE_CROWD_NEW_AVOID',
        'ICE/CrowdFX/Simulation/Create/New Basic Crowd': 'ICE_CROWD_NEW_BASIC',
        'ICE/CrowdFX/Simulation/Create/New Pedestrian Crowd': 'ICE_CROWD_NEW_PEDESTRIAN',
        'ICE/CrowdFX/Simulation/Create/New Stadium Crowd': 'ICE_CROWD_NEW_STADIUM',
        'ICE/CrowdFX/Simulation/Edit/Select Crowd Simulation Tree': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Simulation/Edit/Inspect Crowd Simulation Tree': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Simulation/Edit/Inspect Emitter...': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Simulation/Edit/Inspect Init. Animations...': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Simulation/Edit/Inspect Init. Collision Avoidance...': 'ICE_CROWD_INSPECT',
        'ICE/CrowdFX/Simulation/Edit/Inspect Collision Avoidance...': 'ICE_CROWD_INSPECT',
    }
    for p, cmd in ice_bindings.items():
        bind(p, 'openxsi.menu_parity', {'command': cmd}, f'Blender simulation/Geometry Nodes equivalent for {p.rsplit("/", 1)[-1]}')

    # --- 10. Help (all 10 previously unmapped + local Softimage docs override) ---
    for p, cmd, note in (
        ('Help/Softimage Help', 'HELP_USERGUIDE', 'Open Softimage 2015 SP2 User Guide (local offline docs)'),
        ('Help/Softimage SDK Help', 'HELP_SDK', 'Open Softimage 2015 SP2 SDK Guide (local offline docs)'),
        ('Help/Softimage Learning Channel', 'HELP_LEARNING', 'Open learning tutorials'),
        ('Help/Softimage Wiki', 'HELP_WIKI', 'Open documentation wiki'),
        ('Help/Services and Support', 'HELP_SUPPORT', 'Open support portal'),
        ('Help/Communities/AREA Product Community', 'HELP_COMMUNITY', 'Open community forum'),
        ('Help/Communities/AREA Discussion Forums', 'HELP_FORUMS', 'Open discussion forums'),
        ('Help/Communities/Facebook', 'HELP_COMMUNITY', 'Open community portal'),
        ('Help/Customer Involvement Program...', 'HELP_HOME', 'Open project home'),
        ('Help/Desktop Analytics...', 'HELP_HOME', 'Open project home'),
        ('Help/Softimage Home Page', 'HELP_HOME', 'Open project home'),
        ('Help/Try Other Autodesk Products', 'HELP_HOME', 'Open project home'),
    ):
        bind(p, 'openxsi.menu_parity', {'command': cmd}, note)


_CLASSES = (
    OPENXSI_OT_window_manage,
    OPENXSI_OT_open_recent_item,
    OPENXSI_MT_recent_scenes,
    OPENXSI_MT_recent_models,
    OPENXSI_OT_menu_parity,
)


def register():
    for cls in _CLASSES:
        if not hasattr(bpy.types, cls.__name__):
            bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        if hasattr(bpy.types, cls.__name__):
            bpy.utils.unregister_class(cls)
