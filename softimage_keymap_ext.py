"""Softimage 2015 SP2 factory-default keyboard shortcut parity layer.

Completes high-value factory bindings from Softimage's official dskeys.html
("Softimage Key Map") without modifying base/keyboard_mapping.py.
"""
import bpy

KEYMAPS = []


def _in_3d_viewport(context):
    if not context.area or context.area.type != 'VIEW_3D':
        return False
    try:
        if __import__('layout_state').is_toolbar(context.area):
            return False
        if __import__('xsi_explorer').state(context.area):
            return False
    except Exception:
        pass
    if context.screen:
        for k in (
            'openxsi_floating_menu', 'openxsi_material_window', 'openxsi_shader_node_ppg_window',
            'openxsi_geom_approx_ppg_window', 'openxsi_preferences_ppg_window',
            'openxsi_softimage_obj_ppg', 'openxsi_softimage_prompt_ppg', 'openxsi_generic_ppg_window',
            'openxsi_rs_light_ppg_window', 'openxsi_rs_matte_ppg_window', 'openxsi_rs_mesh_ppg_window',
            'openxsi_rs_env_ppg_window', 'openxsi_rs_options_ppg_window', 'openxsi_pass_options_ppg_window',
        ):
            if context.screen.get(k):
                return False
    return True


def _notice(context, msg):
    try:
        __import__('footer_controls').notice(context, msg)
    except Exception:
        pass


class OPENXSI_OT_factory_shortcut(bpy.types.Operator):
    bl_idname = 'openxsi.factory_shortcut'
    bl_label = 'Softimage Factory Shortcut'
    bl_options = {'REGISTER', 'UNDO'}

    action: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        if not context.window:
            return False
        return True

    def execute(self, context):
        act = self.action
        in_3d = _in_3d_viewport(context)

        # Global shortcuts
        if act == 'HELP':
            __import__('openxsi_docs').open_help('welcome', context=context)
            return {'FINISHED'}
        if act == 'VIEW_ANIM_EDITOR':
            try:
                bpy.ops.openxsi.display('INVOKE_DEFAULT', display='FCURVE')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}
        if act == 'VIEW_ANIM_MIXER':
            try:
                __import__('softimage_editors').open_animation_mixer(context)
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}
        if act == 'VIEW_RENDER_TREE':
            try:
                bpy.ops.openxsi.material_manager('INVOKE_DEFAULT')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}
        if act == 'VIEW_TEXTURE_EDITOR':
            try:
                __import__('softimage_editors').open_texture_editor(context)
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}
        if act == 'VIEW_ICE_TREE':
            try:
                bpy.ops.openxsi.display('INVOKE_DEFAULT', display='GeometryNodeTree')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}
        if act == 'VIEW_MAT_MANAGER':
            try:
                bpy.ops.openxsi.material_manager('INVOKE_DEFAULT')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}

        if not in_3d:
            return {'PASS_THROUGH'}

        obj = context.active_object or (context.selected_objects[0] if context.selected_objects else None)

        if act == 'INSPECT_OBJECT':
            if obj is None:
                return {'CANCELLED'}
            if obj.get('openxsi_primitive_kind'):
                try:
                    __import__('primitive_canvas').open_editor(context, obj)
                    return {'FINISHED'}
                except Exception:
                    pass
            if obj.type == 'LIGHT':
                try:
                    __import__('redshift_light_ppg').open_rs_light_ppg(context, obj)
                    return {'FINISHED'}
                except Exception:
                    pass
            __import__('softimage_submenus').open_object_ppg(context, obj, 'KINEMATICS')
            return {'FINISHED'}

        if act == 'INSPECT_KINEMATICS':
            if obj is None:
                return {'CANCELLED'}
            __import__('softimage_submenus').open_object_ppg(context, obj, 'KINEMATICS')
            return {'FINISHED'}

        if act == 'CAMERA_VISIBILITY':
            try:
                bpy.ops.openxsi.display_options_dialog('INVOKE_DEFAULT')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}

        if act == 'RESET_CAMERA':
            try:
                res = bpy.ops.openxsi.camera_menu_action('EXEC_DEFAULT', action='RESET')
                if res == {'FINISHED'}:
                    _notice(context, 'Reset View')
                    return {'FINISHED'}
            except Exception:
                pass
            try:
                s = context.space_data
                rv = s.region_3d
                rv.view_location = (0.0, 0.0, 0.0)
                rv.view_distance = 12.0
                if rv.view_perspective == 'CAMERA':
                    rv.view_camera_offset = (0.0, 0.0)
                    rv.view_camera_zoom = 0.0
                    __import__('layout_state').FRAME_SIZES.pop(s.as_pointer(), None)
                context.area.tag_redraw()
                _notice(context, 'Reset View')
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}

        if act in {'RESET_TRANSFORM', 'RESET_ALL_TRANSFORMS'}:
            objs = [o for o in context.selected_objects if not o.library] or ([obj] if obj and not obj.library else [])
            if not objs:
                return {'CANCELLED'}
            for o in objs:
                o.location = (0.0, 0.0, 0.0)
                o.rotation_euler = (0.0, 0.0, 0.0)
                o.scale = (1.0, 1.0, 1.0)
            _notice(context, f'Reset transforms on {len(objs)} object(s)')
            return {'FINISHED'}

        if act == 'HIDE_UNSELECTED':
            if context.mode == 'EDIT_MESH':
                bpy.ops.mesh.hide(unselected=True)
            else:
                sel = set(context.selected_objects)
                for o in context.view_layer.objects:
                    if o not in sel:
                        o.hide_set(True)
            _notice(context, 'Hid unselected')
            return {'FINISHED'}

        if act == 'DUP_OR_EXTRUDE':
            if context.mode == 'EDIT_MESH':
                return bpy.ops.mesh.extrude_region_move('INVOKE_DEFAULT')
            if context.mode == 'OBJECT' and context.selected_objects:
                bpy.ops.object.duplicate(linked=False)
                _notice(context, 'Duplicated selection')
                return {'FINISHED'}
            return {'CANCELLED'}

        if act == 'INSTANTIATE':
            if context.mode == 'OBJECT' and context.selected_objects:
                bpy.ops.object.duplicate(linked=True)
                _notice(context, 'Instantiated selection (linked data)')
                return {'FINISHED'}
            return {'CANCELLED'}

        if act == 'SUBDIVIDE':
            if context.mode == 'EDIT_MESH':
                bpy.ops.mesh.subdivide()
                _notice(context, 'Subdivided selected geometry')
                return {'FINISHED'}
            if context.mode == 'OBJECT':
                __import__('geom_approx_ppg').step_subdivision(context, +1)
                return {'FINISHED'}
            return {'CANCELLED'}

        if act == 'SELECT_TREE':
            if obj is None:
                return {'CANCELLED'}
            for o in [obj] + list(obj.children_recursive):
                try:
                    o.select_set(True)
                except Exception:
                    pass
            _notice(context, f'Selected tree under {obj.name}')
            return {'FINISHED'}

        if act == 'SELECT_PARENT':
            if obj and obj.parent:
                for o in context.selected_objects:
                    o.select_set(False)
                obj.parent.select_set(True)
                context.view_layer.objects.active = obj.parent
                _notice(context, f'Selected parent: {obj.parent.name}')
                return {'FINISHED'}
            return {'CANCELLED'}

        if act == 'SELECT_CHILD':
            if obj and obj.children:
                ch = sorted(obj.children, key=lambda o: o.name)[0]
                for o in context.selected_objects:
                    o.select_set(False)
                ch.select_set(True)
                context.view_layer.objects.active = ch
                _notice(context, f'Selected child: {ch.name}')
                return {'FINISHED'}
            return {'CANCELLED'}

        if act in {'SELECT_PREV_SIBLING', 'SELECT_NEXT_SIBLING'}:
            if obj is None:
                return {'CANCELLED'}
            pool = sorted(obj.parent.children if obj.parent else [o for o in context.scene.objects if o.parent is None], key=lambda o: o.name)
            if obj in pool and len(pool) > 1:
                idx = (pool.index(obj) + (-1 if act == 'SELECT_PREV_SIBLING' else 1)) % len(pool)
                nxt = pool[idx]
                for o in context.selected_objects:
                    o.select_set(False)
                nxt.select_set(True)
                context.view_layer.objects.active = nxt
                _notice(context, f'Selected sibling: {nxt.name}')
                return {'FINISHED'}
            return {'CANCELLED'}

        if act in {'KEY_POS', 'KEY_ROT', 'KEY_SCL', 'REMOVE_KEY'}:
            objs = list(context.selected_objects) or ([obj] if obj else [])
            if not objs:
                return {'CANCELLED'}
            dp_map = {'KEY_POS': ('location',), 'KEY_ROT': ('rotation_euler',), 'KEY_SCL': ('scale',), 'REMOVE_KEY': ('location', 'rotation_euler', 'scale')}
            frame = context.scene.frame_current
            for o in objs:
                for dp in dp_map[act]:
                    try:
                        if act == 'REMOVE_KEY':
                            o.keyframe_delete(data_path=dp, frame=frame)
                        else:
                            o.keyframe_insert(data_path=dp, frame=frame)
                    except Exception:
                        pass
            _notice(context, f'{act.replace("_", " ").title()} at frame {frame}')
            return {'FINISHED'}

        if act == 'REFRESH_REGION':
            for a in context.screen.areas:
                if a.type == 'VIEW_3D':
                    a.tag_redraw()
            _notice(context, 'Refreshed Render Region')
            return {'FINISHED'}

        if act == 'SAVE_BACKUP':
            try:
                bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', copy=True)
                return {'FINISHED'}
            except Exception:
                return {'CANCELLED'}

        return {'PASS_THROUGH'}


def register():
    bpy.utils.register_class(OPENXSI_OT_factory_shortcut)
    kc = getattr(bpy.context.window_manager, 'keyconfigs', None)
    addon = kc.addon if kc else None
    if addon is None:
        return

    # Window-level global Softimage shortcuts (F1 Help, View Shortcuts)
    km_win = addon.keymaps.new(name='Window', space_type='EMPTY')
    for key_t, ctrl, shift, alt, act in (
        ('F1', False, False, False, 'HELP'),
        ('ZERO', False, False, True, 'VIEW_ANIM_MIXER'),
        ('SEVEN', False, False, True, 'VIEW_TEXTURE_EDITOR'),
        ('SEVEN', True, False, False, 'VIEW_MAT_MANAGER'),
        ('NINE', False, False, True, 'VIEW_ICE_TREE'),
    ):
        kmi = km_win.keymap_items.new('openxsi.factory_shortcut', key_t, 'PRESS', ctrl=ctrl, shift=shift, alt=alt, head=True)
        kmi.properties.action = act
        KEYMAPS.append((km_win, kmi))

    # 3D Viewport Softimage factory defaults (from dskeys.html)
    km_3d = addon.keymaps.new(name='3D View', space_type='VIEW_3D')
    for key_t, ctrl, shift, alt, act in (
        ('RET', False, False, False, 'INSPECT_OBJECT'),
        ('K', True, False, False, 'INSPECT_KINEMATICS'),
        ('S', False, True, False, 'CAMERA_VISIBILITY'),
        ('R', False, False, False, 'RESET_CAMERA'),
        ('R', False, True, False, 'RESET_TRANSFORM'),
        ('R', True, True, False, 'RESET_ALL_TRANSFORMS'),
        ('H', True, True, False, 'HIDE_UNSELECTED'),
        ('D', True, False, False, 'DUP_OR_EXTRUDE'),
        ('I', True, False, False, 'INSTANTIATE'),
        ('D', False, True, False, 'SUBDIVIDE'),
        ('T', True, False, False, 'SELECT_TREE'),
        ('UP_ARROW', False, False, True, 'SELECT_PARENT'),
        ('DOWN_ARROW', False, False, True, 'SELECT_CHILD'),
        ('LEFT_ARROW', False, False, True, 'SELECT_PREV_SIBLING'),
        ('RIGHT_ARROW', False, False, True, 'SELECT_NEXT_SIBLING'),
        ('NUMPAD_1', False, False, False, 'KEY_POS'),
        ('NUMPAD_4', False, False, False, 'KEY_ROT'),
        ('NUMPAD_7', False, False, False, 'KEY_SCL'),
        ('K', False, True, False, 'REMOVE_KEY'),
        ('F5', False, False, False, 'REFRESH_REGION'),
        ('S', True, False, True, 'SAVE_BACKUP'),
        ('ZERO', False, False, False, 'VIEW_ANIM_EDITOR'),
        ('SEVEN', False, False, False, 'VIEW_RENDER_TREE'),
    ):
        kmi = km_3d.keymap_items.new('openxsi.factory_shortcut', key_t, 'PRESS', ctrl=ctrl, shift=shift, alt=alt, head=True)
        kmi.properties.action = act
        KEYMAPS.append((km_3d, kmi))

    # Mode-specific keymaps run BEFORE '3D View' in Blender — override Blender's
    # default 'R' (transform.rotate) so Softimage 'R' always triggers Reset View
    # in Camera and 3D viewports across Object / Edit / Pose / Lattice / Curve modes.
    for km_name in ('Object Mode', 'Mesh', 'Lattice', 'Pose', 'Curve'):
        km_mode = addon.keymaps.new(name=km_name, space_type='EMPTY')
        kmi = km_mode.keymap_items.new('openxsi.factory_shortcut', 'R', 'PRESS', ctrl=False, shift=False, alt=False, head=True)
        kmi.properties.action = 'RESET_CAMERA'
        KEYMAPS.append((km_mode, kmi))


def unregister():
    for km, kmi in KEYMAPS:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    KEYMAPS.clear()
    try:
        bpy.utils.unregister_class(OPENXSI_OT_factory_shortcut)
    except Exception:
        pass
