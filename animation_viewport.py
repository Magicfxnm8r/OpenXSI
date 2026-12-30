"""Animation Editor controls for the OpenXSI workspace."""
from math import ceil, floor, log10, pi

import bpy


focused_objects = {}
_ANIM_OPENED_AT = 0.0
plot_panels = {}
plot_selection = {}
plot_views = {}


class OPENXSI_OT_animation_focus(bpy.types.Operator):
    bl_idname = 'openxsi.animation_focus'
    bl_label = 'Frame Animation Channels'
    bl_description = 'Expand the channels and frame their keys without changing the animation'

    rotation_only: bpy.props.BoolProperty()
    object_name: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.ui_type == 'FCURVES')

    def execute(self, context):
        space = context.space_data
        filters = space.dopesheet
        region = next((item for item in context.area.regions if item.type == 'WINDOW'), None)
        if region is None:
            return {'CANCELLED'}
        if self.object_name:
            target = context.view_layer.objects.get(self.object_name)
            if not target or not target.visible_get(view_layer=context.view_layer):
                self.report({'WARNING'}, 'The object is unavailable in this view layer')
                return {'CANCELLED'}
            for obj in context.selected_objects:
                obj.select_set(False)
            target.select_set(True)
            context.view_layer.objects.active = target
            filters.show_only_selected = True
            filters.show_only_slot_of_active_object = True
        filters.filter_fcurve_name = 'Rotation' if self.rotation_only else ''
        if self.rotation_only:
            filters.show_only_selected = True
            filters.show_only_slot_of_active_object = True
            space.use_normalization = False
            space.show_region_ui = False
        with context.temp_override(region=region):
            if bpy.ops.anim.channels_expand.poll():
                bpy.ops.anim.channels_expand(all=True)
            if bpy.ops.graph.view_all.poll():
                bpy.ops.graph.view_all(include_handles=False)
        plot_views.pop(context.area.as_pointer(), None)
        focused_objects[context.area.as_pointer()] = object_key(context.active_object)
        context.area.tag_redraw()
        return {'FINISHED'}


def animated_branch(root, view_layer):
    for obj in (root, *root.children_recursive):
        data = obj.animation_data
        if data and (data.action or data.nla_tracks) and obj.visible_get(view_layer=view_layer):
            yield obj


class OPENXSI_OT_explorer_action(bpy.types.Operator):
    bl_idname = 'openxsi.explorer_action'
    bl_label = 'Animation Explorer Action'
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_editor_ui as fe
        area = context.area
        ptr = area.as_pointer() if area else 0
        if self.action == 'EXPAND':
            fe.node_expanded[ptr] = True
            fe.explorer_collapsed[ptr] = False
        elif self.action == 'COLLAPSE':
            fe.node_expanded[ptr] = False
        elif self.action == 'RESET':
            fe.node_expanded[ptr] = True
            fe.explorer_collapsed[ptr] = False
            plot_views.pop(ptr, None)
            if area:
                area.id_data['openxsi_more_choice'] = 'ROT'
                area.id_data['openxsi_rot_only'] = True
                area.id_data['openxsi_channel_filter'] = 'ROT'
                area.id_data['openxsi_axis_filter'] = 'ALL'
                area.id_data['openxsi_anim_only'] = True
                area.id_data['openxsi_isolate_curve'] = False
        elif self.action == 'TRACK':
            bpy.ops.openxsi.fcurve_lock()
        elif self.action == 'FIND_NEXT':
            plot_views.pop(ptr, None)
        elif self.action == 'ANIM_ONLY':
            if area:
                area.id_data['openxsi_anim_only'] = not fe.is_animated_only(area)
                plot_views.pop(ptr, None)
        elif self.action == 'ALL_NODES':
            if area:
                area.id_data['openxsi_more_choice'] = ''
                area.id_data['openxsi_rot_only'] = False
                area.id_data['openxsi_channel_filter'] = 'ALL'
                area.id_data['openxsi_axis_filter'] = 'ALL'
                area.id_data['openxsi_isolate_curve'] = False
                plot_views.pop(ptr, None)
        elif self.action == 'CUSTOM_PROPS':
            if area:
                area.id_data['openxsi_more_choice'] = 'CUSTOM'
                area.id_data['openxsi_rot_only'] = False
                area.id_data['openxsi_channel_filter'] = 'NONE'
                area.id_data['openxsi_axis_filter'] = 'ALL'
                area.id_data['openxsi_isolate_curve'] = False
                plot_views.pop(ptr, None)
        elif self.action.startswith('MORE_'):
            if area:
                parts = self.action.split('_')
                choice = parts[1] if parts[1] != 'LOCAL' else 'LOCAL_XFORM'
                ax_val = parts[2] if len(parts) > 2 and choice in {'POS', 'ROT', 'SCL'} else 'ALL'
                area.id_data['openxsi_more_choice'] = choice
                area.id_data['openxsi_axis_filter'] = ax_val
                fmap = {'ANIMATION': 'ALL', 'POS': 'POS', 'ROT': 'ROT', 'SCL': 'SCL', 'KINEMATICS': 'XFORM', 'LOCAL_XFORM': 'XFORM'}
                fm = fmap.get(choice, 'NONE')
                area.id_data['openxsi_channel_filter'] = fm
                area.id_data['openxsi_rot_only'] = (fm == 'ROT')
                area.id_data['openxsi_isolate_curve'] = False
                plot_views.pop(ptr, None)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

def _make_axis_menu(idname, title, prefix):
    class _AxisMenu(bpy.types.Menu):
        bl_label = title
        bl_idname = idname
        def draw(self, context):
            layout = self.layout
            cur_c = context.area.id_data.get('openxsi_more_choice', 'ROT') if context.area else 'ROT'
            cur_a = context.area.id_data.get('openxsi_axis_filter', 'ALL') if context.area else 'ALL'
            for ax_code, ax_lbl in (('ALL', 'All'), ('0', 'X'), ('1', 'Y'), ('2', 'Z')):
                on = (cur_c == prefix and cur_a == ax_code)
                layout.operator('openxsi.explorer_action', text=ax_lbl, icon='RADIOBUT_ON' if on else 'RADIOBUT_OFF').action = f'MORE_{prefix}_{ax_code}'
    _AxisMenu.__name__ = idname
    return _AxisMenu

OPENXSI_MT_explorer_axis_pos = _make_axis_menu('OPENXSI_MT_explorer_axis_pos', 'Position', 'POS')
OPENXSI_MT_explorer_axis_rot = _make_axis_menu('OPENXSI_MT_explorer_axis_rot', 'Rotation', 'ROT')
OPENXSI_MT_explorer_axis_scl = _make_axis_menu('OPENXSI_MT_explorer_axis_scl', 'Scaling', 'SCL')
class OPENXSI_MT_explorer_more(bpy.types.Menu):
    bl_label = 'More...'
    bl_idname = 'OPENXSI_MT_explorer_more'

    def draw(self, context):
        layout = self.layout
        cur = context.area.id_data.get('openxsi_more_choice', 'ROT') if context.area else 'ROT'
        items = (
            ('GENERAL', 'General Properties'),
            ('MODELING', 'Modeling Properties'),
            ('ANIMATION', 'Animation Properties'),
            ('KINEMATICS', 'Kinematics'),
            ('LOCAL_XFORM', 'Local Transform'),
            ('POS', 'OPENXSI_MT_explorer_axis_pos'),
            ('ROT', 'OPENXSI_MT_explorer_axis_rot'),
            ('SCL', 'OPENXSI_MT_explorer_axis_scl'),
            ('COLOR', 'Color Only'),
            ('RENDERING', 'Rendering Properties'),
            ('VIEWING', 'Viewing Properties'),
        )
        for key, label in items:
            if key in {'POS', 'ROT', 'SCL'}:
                layout.menu(label, text={'POS': 'Position', 'ROT': 'Rotation', 'SCL': 'Scaling'}[key], icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF')
            else:
                layout.operator('openxsi.explorer_action', text=label, icon='RADIOBUT_ON' if cur == key else 'RADIOBUT_OFF').action = f'MORE_{key}'
class OPENXSI_MT_animation_objects(bpy.types.Menu):
    bl_label = 'Explorer'
    bl_idname = 'OPENXSI_MT_animation_objects'

    def draw(self, context):
        import fcurve_editor_ui as fe
        layout = self.layout
        area = context.area
        ptr = area.as_pointer() if area else 0
        tracking = ptr not in fe.locked_objects
        anim_only = fe.is_animated_only(area)

        layout.operator('openxsi.explorer_action', text='Expand All').action = 'EXPAND'
        layout.operator('openxsi.explorer_action', text='Collapse All').action = 'COLLAPSE'
        layout.operator('openxsi.explorer_action', text='Reset                                  R').action = 'RESET'
        layout.separator()
        layout.operator('openxsi.explorer_action', text='Track Selection', icon='CHECKMARK' if tracking else 'BLANK1').action = 'TRACK'
        layout.operator('openxsi.explorer_action', text='Find Next Selected Node       F').action = 'FIND_NEXT'
        layout.separator()
        layout.operator('openxsi.explorer_action', text='Animated Parameters Only', icon='CHECKMARK' if anim_only else 'BLANK1').action = 'ANIM_ONLY'
        layout.operator('openxsi.explorer_action', text='Keyable Parameters Only', icon='BLANK1').action = 'ALL_NODES'
        layout.separator()
        more_cur = area.id_data.get('openxsi_more_choice', 'ROT') if area else 'ROT'
        layout.operator('openxsi.explorer_action', text='All Nodes', icon='RADIOBUT_ON' if more_cur == '' else 'RADIOBUT_OFF').action = 'ALL_NODES'
        layout.operator('openxsi.explorer_action', text='Custom Properties', icon='RADIOBUT_ON' if more_cur == 'CUSTOM' else 'RADIOBUT_OFF').action = 'CUSTOM_PROPS'
        layout.menu('OPENXSI_MT_explorer_more', text='More...', icon='CHECKMARK' if (more_cur and more_cur != 'CUSTOM') else 'BLANK1')
        layout.separator()
        layout.menu('OPENXSI_MT_explorer_more', text='Parameter Filters')
        layout.operator('openxsi.explorer_action', text='Flattening').action = 'EXPAND'
        layout.operator('openxsi.explorer_action', text='Display').action = 'RESET'
        layout.separator()
        root = fe.get_target_object(context, area)
        if root is not None:
            for obj in animated_branch(root, context.view_layer):
                lbl = obj.name.rsplit(':', 1)[-1]
                layout.operator('openxsi.animation_focus', text=f'Focus: {lbl}').object_name = obj.name
            layout.separator()
        layout.operator('openxsi.preferences_ppg', text='Preferences...').category = 'ANIMATION'


def _target_fcurves(context):
    curves = list(getattr(context, 'selected_editable_fcurves', None) or ())
    if not curves and context.active_object:
        curves = list(object_curves(context.active_object))
    return curves

def _active_curve_state(context):
    curves = _target_fcurves(context)
    if not curves:
        return None, None
    fc = curves[0]
    interp = None
    for kp in fc.keyframe_points:
        if kp.select_control_point:
            interp = kp.interpolation
            break
    if interp is None and fc.keyframe_points:
        interp = fc.keyframe_points[0].interpolation
    cyc = next((m for m in fc.modifiers if m.type == 'CYCLES' and not m.mute), None)
    if cyc is not None:
        extrap = 'CYCLE_OFFSET' if cyc.mode_after == 'REPEAT_OFFSET' else 'CYCLE'
    else:
        extrap = fc.extrapolation
    return interp, extrap

class OPENXSI_OT_curve_interpolation(bpy.types.Operator):
    bl_idname = 'openxsi.curve_interpolation'
    bl_label = 'Curve Interpolation'
    mode: bpy.props.StringProperty()
    handle_mode: bpy.props.StringProperty(default='')

    def execute(self, context):
        fe = __import__('fcurve_editor_ui')
        obj = fe.get_target_object(context, context.area)
        if obj is None:
            return {'CANCELLED'}
        sel_ch = plot_selection.get(context.area.as_pointer()) if context.area else None
        curves = fe.filtered_curves(context.area, obj, list(object_curves(obj)), sel_ch, apply_isolate=True)
        if sel_ch:
            matched = [c for c in curves if (obj.as_pointer(), c.data_path, c.array_index) == sel_ch]
            if matched:
                curves = matched
        any_sel = any(kp.select_control_point for c in curves for kp in c.keyframe_points)
        for c in curves:
            for idx, kp in enumerate(c.keyframe_points):
                if not any_sel or kp.select_control_point:
                    if not any_sel and idx == 0:
                        kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
                    kp.interpolation = self.mode
                    hm = self.handle_mode or ('FREE' if self.mode == 'BEZIER' else '')
                    if hm:
                        kp.handle_left_type = hm
                        kp.handle_right_type = hm
            c.update()
        fe.sync_key_fields(context)
        if context.area:
            context.area.tag_redraw()
        return {'FINISHED'}
class OPENXSI_OT_curve_extrapolation(bpy.types.Operator):
    bl_idname = 'openxsi.curve_extrapolation'
    bl_label = 'Set Pre/Post Extrapolation'
    bl_options = {'REGISTER', 'UNDO'}
    mode: bpy.props.StringProperty(default='CONSTANT')

    def execute(self, context):
        curves = _target_fcurves(context)
        if not curves:
            self.report({'WARNING'}, 'No editable F-Curves found')
            return {'CANCELLED'}
        for fc in curves:
            for m in list(fc.modifiers):
                if m.type == 'CYCLES':
                    fc.modifiers.remove(m)
            if self.mode in ('CYCLE', 'CYCLE_OFFSET'):
                fc.extrapolation = 'CONSTANT'
                cyc = fc.modifiers.new(type='CYCLES')
                rep = 'REPEAT_OFFSET' if self.mode == 'CYCLE_OFFSET' else 'REPEAT'
                cyc.mode_before = rep
                cyc.mode_after = rep
            else:
                fc.extrapolation = self.mode
            fc.update()
        if context.space_data and hasattr(context.space_data, 'show_extrapolation'):
            context.space_data.show_extrapolation = True
        if context.area:
            context.area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_animation_extrapolation(bpy.types.Menu):
    bl_label = 'Pre/Post Extrapolation'
    bl_idname = 'OPENXSI_MT_animation_extrapolation'

    def draw(self, context):
        layout = self.layout
        _, extrap = _active_curve_state(context)
        for mode, label in (
            ('CYCLE', 'Cycle'),
            ('CYCLE_OFFSET', 'Cycle with Offset'),
            ('LINEAR', 'Linear'),
            ('CONSTANT', 'Constant'),
        ):
            icon = 'CHECKMARK' if extrap == mode else 'BLANK1'
            layout.operator('openxsi.curve_extrapolation', text=label, icon=icon).mode = mode

def _filtered_target_curves(context):
    import fcurve_editor_ui as fe
    area = context.area
    obj = fe.get_target_object(context, area)
    if obj is None:
        return None, []
    sel_ch = plot_selection.get(area.as_pointer()) if area else None
    curves = fe.filtered_curves(area, obj, list(object_curves(obj)), sel_ch, apply_isolate=True)
    return obj, curves

class OPENXSI_OT_fcurve_fraw2_open(bpy.types.Operator, __import__('bpy_extras').io_utils.ImportHelper):
    bl_idname = 'openxsi.fcurve_fraw2_open'
    bl_label = 'Open (.fraw2)...'
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = '.fraw2'
    filter_glob: bpy.props.StringProperty(default='*.fraw2', options={'HIDDEN'})

    def execute(self, context):
        import fcurve_tools
        obj, curves = _filtered_target_curves(context)
        if obj is None or not curves:
            self.report({'WARNING'}, 'No active F-Curves to load into')
            return {'CANCELLED'}
        try:
            with open(self.filepath, 'r', encoding='utf-8') as fh:
                loaded = fcurve_tools.loads(fh.read(), context.scene.render.fps / context.scene.render.fps_base)
        except Exception as exc:
            self.report({'ERROR'}, f'Failed to load .fraw2: {exc}')
            return {'CANCELLED'}
        for fc, item in zip(curves, loaded):
            while len(fc.keyframe_points) > 0:
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            for kdata in item['keys']:
                kp = fc.keyframe_points.insert(kdata['co'][0], kdata['co'][1], options={'FAST'})
                kp.interpolation = kdata['interpolation']
                kp.handle_left_type = kdata['lt']
                kp.handle_right_type = kdata['rt']
                kp.handle_left = kdata['left']
                kp.handle_right = kdata['right']
                kp.select_control_point = bool(kdata.get('selected', True))
            for m in list(fc.modifiers):
                if m.type == 'CYCLES':
                    fc.modifiers.remove(m)
            ex = item['extrapolation']
            if ex in (3, 4):
                fc.extrapolation = 'CONSTANT'
                cyc = fc.modifiers.new(type='CYCLES')
                rep = 'REPEAT_OFFSET' if ex == 4 else 'REPEAT'
                cyc.mode_before = rep
                cyc.mode_after = rep
            else:
                fc.extrapolation = 'LINEAR' if ex == 2 else 'CONSTANT'
            fc.update()
        if context.area:
            context.area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_fraw2_save(bpy.types.Operator, __import__('bpy_extras').io_utils.ExportHelper):
    bl_idname = 'openxsi.fcurve_fraw2_save'
    bl_label = 'Save (.fraw2)...'
    filename_ext = '.fraw2'
    filter_glob: bpy.props.StringProperty(default='*.fraw2', options={'HIDDEN'})

    def execute(self, context):
        import fcurve_tools
        obj, curves = _filtered_target_curves(context)
        if obj is None or not curves:
            self.report({'WARNING'}, 'No active F-Curves to save')
            return {'CANCELLED'}
        names = [f'{obj.name}.{c.data_path}.{c.array_index}' for c in curves]
        try:
            text = fcurve_tools.dumps(curves, names, context.scene.render.fps / context.scene.render.fps_base)
            with open(self.filepath, 'w', encoding='utf-8') as fh:
                fh.write(text)
        except Exception as exc:
            self.report({'ERROR'}, f'Failed to save .fraw2: {exc}')
            return {'CANCELLED'}
        return {'FINISHED'}

class OPENXSI_OT_fcurve_edit_action(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_edit_action'
    bl_label = 'FCurve Edit Action'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_editor_ui as fe
        import fcurve_tools
        area = context.area
        obj, curves = _filtered_target_curves(context)
        if self.action == 'TOGGLE_SNAP_FRAMES':
            if area:
                area.id_data['openxsi_snap_frames'] = not fe.is_snap_frames(area)
                area.tag_redraw()
            return {'FINISHED'}
        if obj is None or not curves:
            return {'CANCELLED'}
        ripple = fe.is_ripple_mode(area)
        if self.action in {'COPY', 'CUT'}:
            sel_items = [(c, kp) for c in curves for kp in c.keyframe_points if kp.select_control_point]
            if not sel_items:
                return {'CANCELLED'}
            min_t = min(kp.co.x for _, kp in sel_items)
            max_t = max(kp.co.x for _, kp in sel_items)
            fe.KEY_CLIPBOARD.clear()
            for c, kp in sel_items:
                fe.KEY_CLIPBOARD.append({
                    'path': c.data_path,
                    'idx': c.array_index,
                    'dt': kp.co.x - min_t,
                    'val': kp.co.y,
                    'interp': kp.interpolation,
                    'lt': kp.handle_left_type,
                    'rt': kp.handle_right_type,
                    'dlx': kp.handle_left.x - kp.co.x,
                    'dly': kp.handle_left.y - kp.co.y,
                    'drx': kp.handle_right.x - kp.co.x,
                    'dry': kp.handle_right.y - kp.co.y,
                })
            if self.action == 'CUT':
                span = max_t - min_t
                for c in curves:
                    to_del = [kp for kp in c.keyframe_points if kp.select_control_point]
                    if not to_del:
                        continue
                    if len(c.keyframe_points) > len(to_del):
                        for kp in reversed(to_del):
                            c.keyframe_points.remove(kp, fast=True)
                    if ripple and span > 1e-4:
                        for kp in c.keyframe_points:
                            if kp.co.x > max_t:
                                fcurve_tools.move_key(kp, 0, kp.co.x - span)
                    c.update()
                fe.sync_key_fields(context)
        elif self.action == 'PASTE':
            if not fe.KEY_CLIPBOARD:
                return {'CANCELLED'}
            base_f = float(context.scene.frame_current)
            span = max((it['dt'] for it in fe.KEY_CLIPBOARD), default=0.0)
            cmap = {(c.data_path, c.array_index): c for c in curves}
            touched = set()
            if ripple and span > 1e-4:
                for it in fe.KEY_CLIPBOARD:
                    c = cmap.get((it['path'], it['idx']))
                    if c is not None and c not in touched:
                        touched.add(c)
                        for kp in c.keyframe_points:
                            if kp.co.x >= base_f - 1e-4:
                                fcurve_tools.move_key(kp, 0, kp.co.x + span)
            elif not ripple and fe.ds_paste_mode(area) == 'REPLACE':
                for it in fe.KEY_CLIPBOARD:
                    c = cmap.get((it['path'], it['idx']))
                    if c is not None and c not in touched:
                        touched.add(c)
                        to_rm = [kp for kp in c.keyframe_points if (base_f - 1e-4) <= kp.co.x <= (base_f + span + 1e-4)]
                        for kp in reversed(to_rm):
                            c.keyframe_points.remove(kp, fast=True)
            fe.clear_selection(curves)
            for it in fe.KEY_CLIPBOARD:
                c = cmap.get((it['path'], it['idx']))
                if c is None:
                    continue
                nf = base_f + it['dt']
                nv = it['val']
                kp = c.keyframe_points.insert(nf, nv, options={'FAST'})
                kp.interpolation = it['interp']
                kp.handle_left_type = 'FREE'
                kp.handle_right_type = 'FREE'
                kp.handle_left = (nf + it['dlx'], nv + it['dly'])
                kp.handle_right = (nf + it['drx'], nv + it['dry'])
                kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
            for c in curves:
                c.update()
            fe.sync_key_fields(context)
        elif self.action == 'ROUND_FRAMES':
            any_sel = any(kp.select_control_point for c in curves for kp in c.keyframe_points)
            for c in curves:
                if c.lock:
                    continue
                for kp in c.keyframe_points:
                    if not any_sel or kp.select_control_point:
                        fcurve_tools.move_key(kp, 0, float(round(kp.co.x)))
                c.update()
            fe.sync_key_fields(context)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_view_action(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_view_action'
    bl_label = 'FCurve View Action'
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_editor_ui as fe
        area = context.area
        if not area:
            return {'CANCELLED'}
        ptr = area.as_pointer()
        obj, curves = _filtered_target_curves(context)
        a = self.action
        if a == 'PARAM_ALL':
            area.id_data['openxsi_anim_only'] = False
            area.id_data['openxsi_isolate_curve'] = False
            area.id_data['openxsi_channel_filter'] = 'ALL'
            area.id_data['openxsi_more_choice'] = ''
            area.id_data['openxsi_axis_filter'] = 'ALL'
            area.id_data['openxsi_rot_only'] = False
            plot_views.pop(ptr, None)
        elif a == 'TOGGLE_AUTO_FRAME':
            val = not fe.is_auto_frame(area)
            area.id_data['openxsi_auto_frame'] = val
            if val:
                plot_views.pop(ptr, None)
        elif a == 'TOGGLE_SHOW_BUFFER':
            area.id_data['openxsi_show_buffer'] = not fe.is_show_buffer(area)
        elif a == 'TOGGLE_UNSEL_KEYS':
            area.id_data['openxsi_unsel_keys'] = not fe.is_unsel_keys(area)
        elif a == 'TOGGLE_UNSEL_SLOPES':
            area.id_data['openxsi_unsel_slopes'] = not fe.is_unsel_slopes(area)
        elif a == 'TOGGLE_KEY_COORDS':
            area.id_data['openxsi_key_coords'] = not fe.is_key_coords(area)
        elif a == 'TOGGLE_LABELS':
            area.id_data['openxsi_curve_labels'] = not fe.is_curve_labels(area)
        elif a == 'TOGGLE_CLASSIC':
            area.id_data['openxsi_classic_mode'] = not fe.is_classic_mode(area)
        elif a == 'FRAME_SEL_KEYS':
            pts = [(kp.co.x, kp.co.y * fe.curve_factor(c)) for c in curves for kp in c.keyframe_points if kp.select_control_point]
            if not pts:
                plot_views.pop(ptr, None)
            else:
                xs, ys = zip(*pts)
                lo, hi = min(xs), max(xs)
                if hi <= lo:
                    lo, hi = lo - 1.0, hi + 1.0
                xp = max(2.0, (hi - lo) * 0.06)
                bot, top = min(ys), max(ys)
                yp = (top - bot) * 0.12 or 1.0
                plot_views[ptr] = [lo - xp, hi + xp, bot - yp, top + yp]
        elif a == 'FRAME_SEL_CURVES':
            sel_ch = plot_selection.get(ptr)
            target = [c for c in curves if obj and (obj.as_pointer(), c.data_path, c.array_index) == sel_ch] if sel_ch else curves
            plot_views[ptr] = bounds_for_curves(target or curves, context.scene)
        elif a == 'FRAME_RANGE':
            vb = plot_views.get(ptr) or bounds_for_curves(curves, context.scene)
            fs, fe_end = float(context.scene.frame_start), float(context.scene.frame_end)
            xp = max(2.0, (fe_end - fs) * 0.04)
            vb[0], vb[1] = fs - xp, fe_end + xp
            plot_views[ptr] = vb
        elif a == 'CENTER_TIME':
            vb = plot_views.get(ptr) or bounds_for_curves(curves, context.scene)
            half = 0.5 * max(1.0, vb[1] - vb[0])
            cf = float(context.scene.frame_current)
            vb[0], vb[1] = cf - half, cf + half
            plot_views[ptr] = vb
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_select_action(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_select_action'
    bl_label = 'FCurve Select Action'
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_editor_ui as fe
        area = context.area
        if not area:
            return {'CANCELLED'}
        obj, curves = _filtered_target_curves(context)
        if self.action == 'TOGGLE_PRIORITY':
            area.id_data['openxsi_tangent_priority'] = not fe.is_tangent_priority(area)
            area.tag_redraw()
            return {'FINISHED'}
        if self.action == 'ALL_KEYS':
            for c in curves:
                for kp in c.keyframe_points:
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
        elif self.action == 'NONE_KEYS':
            fe.clear_selection(curves)
        elif self.action == 'INVERT_KEYS':
            for c in curves:
                for kp in c.keyframe_points:
                    nv = not kp.select_control_point
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = nv
        elif self.action == 'ALL_CURVES':
            for c in curves:
                c.select = True
                for kp in c.keyframe_points:
                    kp.select_control_point = kp.select_left_handle = kp.select_right_handle = True
        elif self.action == 'NONE_CURVES':
            plot_selection.pop(area.as_pointer(), None)
            for c in curves:
                c.select = False
            fe.clear_selection(curves)
        fe.sync_key_fields(context)
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_curve_action(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_curve_action'
    bl_label = 'FCurve Operation'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_tools
        area = context.area
        obj, curves = _filtered_target_curves(context)
        if obj is None or not curves:
            return {'CANCELLED'}
        sel_ch = plot_selection.get(area.as_pointer()) if area else None
        target = [c for c in curves if (obj.as_pointer(), c.data_path, c.array_index) == sel_ch] if sel_ch else curves
        target = target or curves
        if self.action == 'toggle_mute':
            val = not all(c.mute for c in target)
            for c in target:
                c.mute = val
                c.update()
        elif self.action == 'toggle_lock':
            val = not all(c.lock for c in target)
            for c in target:
                c.lock = val
                c.update()
        else:
            fs, fe_end = context.scene.frame_start, context.scene.frame_end
            for c in target:
                if c.lock:
                    continue
                try:
                    fcurve_tools.process_curve(c, self.action, fs, fe_end)
                except Exception as exc:
                    self.report({'ERROR'}, f'Curve operation failed: {exc}')
                    return {'CANCELLED'}
        __import__('fcurve_editor_ui').sync_key_fields(context)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_fcurve_keys_action(bpy.types.Operator):
    bl_idname = 'openxsi.fcurve_keys_action'
    bl_label = 'FCurve Keys Action'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.StringProperty()

    def execute(self, context):
        import fcurve_constraints
        import fcurve_editor_ui as fe
        area = context.area
        obj, curves = _filtered_target_curves(context)
        if obj is None or not curves:
            return {'CANCELLED'}
        if self.action == 'DEL_AT_CURRENT':
            cf = float(context.scene.frame_current)
            for c in curves:
                to_del = [kp for kp in c.keyframe_points if abs(kp.co.x - cf) < 1e-3]
                if to_del and len(c.keyframe_points) > len(to_del):
                    for kp in reversed(to_del):
                        c.keyframe_points.remove(kp, fast=True)
                    c.update()
            fe.sync_key_fields(context)
        elif self.action == 'LOCK_TIME':
            for c in curves:
                sel = [j for j, kp in enumerate(c.keyframe_points) if kp.select_control_point]
                if sel:
                    fcurve_constraints.toggle(c, sel, fcurve_constraints.TIME)
        elif self.action == 'LOCK_VALUE':
            for c in curves:
                sel = [j for j, kp in enumerate(c.keyframe_points) if kp.select_control_point]
                if sel:
                    fcurve_constraints.toggle(c, sel, fcurve_constraints.VALUE)
        elif self.action == 'UNLOCK_ALL':
            for c in curves:
                fcurve_constraints.write(c, [])
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_fcurve_file(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_file'
    bl_label = 'File'

    def draw(self, context):
        layout = self.layout
        layout.operator('openxsi.fcurve_fraw2_open', text='Open (.fraw2)...                    Ctrl+O')
        layout.operator('openxsi.fcurve_fraw2_save', text='Save (.fraw2)...                    Ctrl+S')
        layout.separator()
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.fcurve_fraw2_open', text='Import (.fraw)...')
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.fcurve_fraw2_save', text='Export (.fraw)...')
        layout.separator()
        layout.operator('openxsi.preferences_ppg', text='Preferences...').category = 'ANIMATION'

class OPENXSI_MT_fcurve_xform_tools(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_xform_tools'
    bl_label = 'Transformation Tools'

    def draw(self, context):
        r2 = __import__('fcurve_row2')
        cur = r2.ACTIVE_TOOL.get(context.area.as_pointer(), 'SEL') if context.area else 'SEL'
        layout = self.layout
        layout.operator('openxsi.row2_action', text='Region Keys Tool                      Q', icon='RADIOBUT_ON' if cur == 'BOX' else 'BLANK1').code = 'BOX'
        layout.operator('openxsi.row2_action', text='Retime Keys Tool', icon='RADIOBUT_ON' if cur == 'RETIME' else 'BLANK1').code = 'RETIME'
        layout.operator('openxsi.row2_action', text='Scale Keys Tool                       B', icon='RADIOBUT_ON' if cur == 'SCL' else 'BLANK1').code = 'SCL'

class OPENXSI_MT_fcurve_edit(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_edit'
    bl_label = 'Edit'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        area = context.area
        layout = self.layout
        layout.operator('ed.undo', text='Undo')
        layout.operator('ed.redo', text='Redo')
        layout.separator()
        layout.operator('openxsi.fcurve_edit_action', text='Cut                                 Ctrl+X').action = 'CUT'
        layout.operator('openxsi.fcurve_edit_action', text='Copy                                Ctrl+C').action = 'COPY'
        layout.operator('openxsi.fcurve_edit_action', text='Paste                               Ctrl+V').action = 'PASTE'
        layout.separator()
        layout.menu('OPENXSI_MT_fcurve_xform_tools', text='Transformation Tools')
        layout.separator()
        layout.operator('openxsi.row2_action', text='Ripple', icon='CHECKMARK' if fe.is_ripple_mode(area) else 'BLANK1').code = 'RIPPLE'
        layout.operator('openxsi.fcurve_edit_action', text='Snap to Frames', icon='CHECKMARK' if fe.is_snap_frames(area) else 'BLANK1').action = 'TOGGLE_SNAP_FRAMES'
        layout.operator('openxsi.fcurve_edit_action', text='Move Keys to Nearest Frame').action = 'ROUND_FRAMES'
        layout.separator()
        layout.operator('openxsi.preferences_ppg', text='Preferences...').category = 'ANIMATION'

class OPENXSI_MT_fcurve_navigate(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_navigate'
    bl_label = 'Navigate'

    def draw(self, context):
        layout = self.layout
        for label in ('Navigate Tool                         S', 'Interactive Zoom Tool                 C'):
            row = layout.row()
            row.enabled = False
            row.operator('openxsi.animation_z_nav', text=label)
        layout.operator('openxsi.animation_z_nav', text='Pan and Zoom Tool                     Z')
        for label in ('Pan in X Tool                         X', 'Pan in Y Tool', 'Automatic Pan'):
            row = layout.row()
            row.enabled = False
            row.operator('openxsi.animation_z_nav', text=label)

class OPENXSI_MT_fcurve_frame(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_frame'
    bl_label = 'Frame'

    def draw(self, context):
        layout = self.layout
        layout.operator('openxsi.fcurve_view_action', text='Frame Selected Keys                   F').action = 'FRAME_SEL_KEYS'
        layout.operator('openxsi.fcurve_view_action', text='Frame Selected Curves').action = 'FRAME_SEL_CURVES'
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.fcurve_frame_all', text='Frame Region')
        layout.operator('openxsi.fcurve_frame_all', text='Frame All                             A')
        layout.operator('openxsi.fcurve_view_action', text='Frame Playback Range                  R').action = 'FRAME_RANGE'
        layout.operator('openxsi.fcurve_view_action', text='Center Current Time').action = 'CENTER_TIME'

class OPENXSI_MT_fcurve_view(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_view'
    bl_label = 'View'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        area = context.area
        layout = self.layout
        layout.operator('openxsi.fcurve_view_action', text='All Parameters                        6').action = 'PARAM_ALL'
        layout.operator('openxsi.row2_action', text='Animated Parameters                   7', icon='CHECKMARK' if fe.is_animated_only(area) and not fe.is_isolate_mode(area) else 'BLANK1').code = 'ANIM_P'
        layout.operator('openxsi.row2_action', text='Marked Parameters                     8', icon='CHECKMARK' if not fe.is_animated_only(area) and not fe.is_isolate_mode(area) else 'BLANK1').code = 'MARK_P'
        layout.operator('openxsi.row2_action', text='Selected Parameters                   9', icon='CHECKMARK' if fe.is_isolate_mode(area) else 'BLANK1').code = 'SEL_P'
        layout.separator()
        layout.operator('openxsi.row2_action', text='Isolate Curve', icon='CHECKMARK' if fe.is_isolate_mode(area) else 'BLANK1').code = 'ISOLATE'
        layout.operator('openxsi.fcurve_view_action', text='Auto Frame', icon='CHECKMARK' if fe.is_auto_frame(area) else 'BLANK1').action = 'TOGGLE_AUTO_FRAME'
        layout.separator()
        layout.menu('OPENXSI_MT_fcurve_navigate', text='Navigate')
        layout.menu('OPENXSI_MT_fcurve_frame', text='Frame')
        layout.separator()
        layout.operator('openxsi.fcurve_view_action', text='Show Buffer Curves', icon='CHECKMARK' if fe.is_show_buffer(area) else 'BLANK1').action = 'TOGGLE_SHOW_BUFFER'
        layout.operator('openxsi.fcurve_view_action', text='Keys on Unselected Curves', icon='CHECKMARK' if fe.is_unsel_keys(area) else 'BLANK1').action = 'TOGGLE_UNSEL_KEYS'
        layout.operator('openxsi.fcurve_view_action', text='Slopes on Unselected Keys', icon='CHECKMARK' if fe.is_unsel_slopes(area) else 'BLANK1').action = 'TOGGLE_UNSEL_SLOPES'
        layout.operator('openxsi.fcurve_view_action', text='Keys Coordinates', icon='CHECKMARK' if fe.is_key_coords(area) else 'BLANK1').action = 'TOGGLE_KEY_COORDS'
        layout.operator('openxsi.fcurve_view_action', text='Curve and Axis Labels', icon='CHECKMARK' if fe.is_curve_labels(area) else 'BLANK1').action = 'TOGGLE_LABELS'
        layout.operator('openxsi.fcurve_view_action', text='Classic Mode', icon='CHECKMARK' if fe.is_classic_mode(area) else 'BLANK1').action = 'TOGGLE_CLASSIC'

class OPENXSI_MT_fcurve_select(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_select'
    bl_label = 'Select'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        r2 = __import__('fcurve_row2')
        area = context.area
        cur = r2.ACTIVE_TOOL.get(area.as_pointer(), 'SEL') if area else 'SEL'
        layout = self.layout
        layout.operator('openxsi.row2_action', text='Select Tool                           Y', icon='RADIOBUT_ON' if cur == 'SEL' else 'BLANK1').code = 'SEL'
        layout.operator('openxsi.row2_action', text='Select Curve Tool                 Space', icon='RADIOBUT_ON' if cur == 'SEL_CRV' else 'BLANK1').code = 'SEL_CRV'
        layout.operator('openxsi.row2_action', text='Select Key Tool                       T', icon='RADIOBUT_ON' if cur == 'SEL_KEY' else 'BLANK1').code = 'SEL_KEY'
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.row2_action', text='Select and Move Curve Tool            N', icon='BLANK1').code = 'SEL_CRV'
        layout.operator('openxsi.row2_action', text='Select and Move Key Tool', icon='RADIOBUT_ON' if cur == 'MOV' else 'BLANK1').code = 'MOV'
        layout.separator()
        layout.operator('screen.keyframe_jump', text='Select Previous Key                   ,').next = False
        layout.operator('screen.keyframe_jump', text='Select Next Key                       .').next = True
        layout.separator()
        layout.operator('openxsi.fcurve_select_action', text='Select All Keys                  Ctrl+A').action = 'ALL_KEYS'
        layout.operator('openxsi.fcurve_select_action', text='Deselect All Keys          Ctrl+Shift+A').action = 'NONE_KEYS'
        layout.operator('openxsi.fcurve_select_action', text='Select All Curves').action = 'ALL_CURVES'
        layout.operator('openxsi.fcurve_select_action', text='Deselect All Curves').action = 'NONE_CURVES'
        layout.operator('openxsi.fcurve_select_action', text='Invert Key Selection').action = 'INVERT_KEYS'
        layout.separator()
        layout.operator('openxsi.fcurve_select_action', text='Select with Priority to Tangents      P', icon='CHECKMARK' if fe.is_tangent_priority(area) else 'BLANK1').action = 'TOGGLE_PRIORITY'

class OPENXSI_MT_animation_curves(bpy.types.Menu):
    bl_label = 'Curves'
    bl_idname = 'OPENXSI_MT_animation_curves'

    def draw(self, context):
        layout = self.layout
        interp, _ = _active_curve_state(context)
        for mode, label in (
            ('CONSTANT', 'Stepped'),
            ('LINEAR', 'Linear'),
            ('BEZIER', 'Spline'),
        ):
            icon = 'CHECKMARK' if interp == mode else 'BLANK1'
            layout.operator('openxsi.curve_interpolation', text=label, icon=icon).mode = mode
        layout.separator()
        layout.menu('OPENXSI_MT_animation_extrapolation', text='Pre/Post Extrapolation')
        layout.separator()
        layout.operator('openxsi.row2_action', text='Buffer Curve Snapshot').code = 'BUF_SNAP'
        layout.operator('openxsi.row2_action', text='Swap Buffer Curve').code = 'BUF_SWAP'
        layout.separator()
        for act, lbl in (
            ('smooth', 'Smooth'),
            ('clean', 'Clean'),
            ('resample', 'Resample'),
            ('samples_to_keys', 'Convert Samples to Keys'),
            ('flip_value', 'Flip Values'),
            ('flip_time', 'Reverse Time'),
        ):
            layout.operator('openxsi.fcurve_curve_action', text=lbl).action = act
        layout.separator()
        _, curves = _filtered_target_curves(context)
        all_muted = bool(curves) and all(c.mute for c in curves)
        all_locked = bool(curves) and all(c.lock for c in curves)
        layout.operator('openxsi.fcurve_curve_action', text='Mute', icon='CHECKMARK' if all_muted else 'BLANK1').action = 'toggle_mute'
        layout.operator('openxsi.fcurve_curve_action', text='Lock', icon='CHECKMARK' if all_locked else 'BLANK1').action = 'toggle_lock'

class OPENXSI_MT_fcurve_keys(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_fcurve_keys'
    bl_label = 'Keys'

    def draw(self, context):
        r2 = __import__('fcurve_row2')
        cur = r2.ACTIVE_TOOL.get(context.area.as_pointer(), 'SEL') if context.area else 'SEL'
        layout = self.layout
        layout.operator('openxsi.row2_action', text='Edit Key Tool                   Shift+E', icon='RADIOBUT_ON' if cur == 'MOV' else 'BLANK1').code = 'MOV'
        layout.operator('openxsi.row2_action', text='Add Key Tool                          I', icon='RADIOBUT_ON' if cur == 'INS' else 'BLANK1').code = 'INS'
        layout.operator('openxsi.row2_action', text='Delete Key Tool                       D', icon='RADIOBUT_ON' if cur == 'DEL' else 'BLANK1').code = 'DEL'
        layout.separator()
        layout.operator('openxsi.fcurve_insert_key', text='Insert Key at Current Time')
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.fcurve_insert_key', text='Insert Key at Key Time')
        layout.operator('openxsi.fcurve_delete_keys', text='Remove Keys                         Del')
        layout.operator('openxsi.fcurve_keys_action', text='Delete Key at Current Time').action = 'DEL_AT_CURRENT'
        layout.separator()
        layout.operator('openxsi.row2_action', text='Unified Slope Orientation             O').code = 'UNIFY_O'
        layout.operator('openxsi.row2_action', text='Unified Slope Length                  L').code = 'UNIFY_L'
        layout.separator()
        for code, lbl in (
            ('MANUAL', 'Manual Slope'),
            ('AUTO', 'Auto Slope                      Shift+A'),
            ('SPL_T', 'Spline Slope'),
            ('FLAT', 'Zero Slope Orientation          Shift+0'),
            ('PLAT', 'Plateau Slope                   Shift+-'),
            ('LIN_T', 'Point at Neighboring Keys'),
            ('MIRROR', 'Mirror Slope Orientation'),
            ('ZERO', 'Zero Slope Length               Shift+B'),
        ):
            layout.operator('openxsi.row2_action', text=lbl).code = code
        layout.separator()
        layout.operator('openxsi.fcurve_keys_action', text='Lock in X (Time)').action = 'LOCK_TIME'
        layout.operator('openxsi.fcurve_keys_action', text='Lock in Y (Value)').action = 'LOCK_VALUE'
        layout.operator('openxsi.fcurve_keys_action', text='Unlock All Keys').action = 'UNLOCK_ALL'

ANIMATION_MODES = (
    ('EXPRESSION', 'Expression Editor'),
    ('SCRIPTED_OP', 'Scripted Operator Editor'),
    ('FCURVES', 'FCurve Editor'),
    ('DOPESHEET', 'DopeSheet'),
)


class OPENXSI_OT_toggle_hle(bpy.types.Operator):
    bl_idname = 'openxsi.toggle_hle'
    bl_label = 'High-Level Editing (HLE)'
    bl_description = 'Toggle Softimage High-Level Editing sculpting curve mode'

    def execute(self, context):
        import fcurve_editor_ui as fe
        if not context.area:
            return {'CANCELLED'}
        fe.toggle_hle(context, context.area)
        return {'FINISHED'}

class OPENXSI_OT_toggle_hle_c(bpy.types.Operator):
    bl_idname = 'openxsi.toggle_hle_c'
    bl_label = 'Detach HLE Reference (C)'
    bl_description = 'Move the HLE curve without changing the slave curves'

    def execute(self, context):
        import fcurve_editor_ui as fe
        if not context.area:
            return {'CANCELLED'}
        fe.toggle_hle_detached(context, context.area)
        return {'FINISHED'}

class OPENXSI_OT_set_anim_editor_mode(bpy.types.Operator):
    bl_idname = 'openxsi.set_anim_editor_mode'
    bl_label = 'Switch Animation Editor Mode'
    mode: bpy.props.EnumProperty(items=[(k, v, '') for k, v in ANIMATION_MODES])

    def execute(self, context):
        area = context.area
        if not area:
            return {'CANCELLED'}
        if self.mode != 'FCURVES':
            __import__('fcurve_editor_ui').close_hle(area.as_pointer())
        area.id_data['openxsi_anim_editor_mode'] = self.mode
        is_float = bool(context.screen and (len(context.screen.areas) == 1 or context.screen.get('openxsi_floating_anim_editor')))
        if not is_float and self.mode in {'FCURVES', 'DOPESHEET'} and area.ui_type in {'FCURVES', 'DOPESHEET'} and area.ui_type != self.mode:
            bpy.ops.openxsi.display(display=self.mode)
        try:
            __import__('window_chrome').invalidate()
        except Exception:
            pass
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_animation_editor_mode(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_animation_editor_mode'
    bl_label = 'Editor'

    def draw(self, context):
        import fcurve_editor_ui as fe
        cur = fe.editor_mode(context.area)
        for mode, label in ANIMATION_MODES:
            icon = 'RADIOBUT_ON' if cur == mode else 'BLANK1'
            self.layout.operator('openxsi.set_anim_editor_mode', text=label, icon=icon).mode = mode

_SLOPE_PREVIEWS = None
_ROW2_PREVIEWS = None

def _slope_icon(name):
    global _SLOPE_PREVIEWS
    import os
    import bpy.utils.previews
    if _SLOPE_PREVIEWS is None:
        _SLOPE_PREVIEWS = bpy.utils.previews.new()
        icon_dir = os.path.join(os.path.dirname(__file__), 'icons', 'fcurve')
        for key in ('slope_l_angle', 'slope_l_len', 'slope_r_angle', 'slope_r_len'):
            p = os.path.join(icon_dir, key + '.png')
            if os.path.isfile(p):
                _SLOPE_PREVIEWS.load(key, p, 'IMAGE')
    entry = _SLOPE_PREVIEWS.get(name)
    return entry.icon_id if entry is not None else 0

def _row2_icon(code, fname):
    global _ROW2_PREVIEWS
    import os
    import bpy.utils.previews
    if not fname:
        return 0
    if _ROW2_PREVIEWS is None:
        _ROW2_PREVIEWS = bpy.utils.previews.new()
        r2 = __import__('fcurve_row2')
        for grp in r2.GROUPS:
            for c_code, _tip, fn in grp:
                if fn:
                    p = os.path.join(r2.ICON_DIR, fn)
                    if os.path.isfile(p) and c_code not in _ROW2_PREVIEWS:
                        _ROW2_PREVIEWS.load(c_code, p, 'IMAGE')
    entry = _ROW2_PREVIEWS.get(code)
    return entry.icon_id if entry is not None else 0

class OPENXSI_OT_row2_action(bpy.types.Operator):
    bl_idname = 'openxsi.row2_action'
    bl_label = 'FCurve Toolbar Action'
    code: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, properties):
        r2 = __import__('fcurve_row2')
        for grp in r2.GROUPS:
            for c_code, tip, _fn in grp:
                if c_code == properties.code:
                    return tip
        return ''

    def execute(self, context):
        area = context.area
        if not area:
            return {'CANCELLED'}
        __import__('fcurve_row2').execute_row2_action(context, area, self.code)
        area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_OT_dopesheet_action(bpy.types.Operator):
    bl_idname = 'openxsi.dopesheet_action'
    bl_label = 'DopeSheet Action'
    action: bpy.props.StringProperty()

    @classmethod
    def description(cls, context, properties):
        return {
            'TOOL_SEL': 'Select Tool (Space)',
            'TOOL_BOX': 'Region Tool (Q)',
            'TOGGLE_RIPPLE': 'Toggle Ripple Edit Mode',
            'DESELECT_ALL': 'Deselect all keys, tracks, and regions',
            'ACTIVATE': 'Activate tracks',
            'DEACTIVATE': 'Deactivate tracks',
            'COLLAPSE': 'Collapse tracks (C)',
            'EXPAND': 'Expand tracks (E)',
            'HELP': 'Animation Editor Help',
        }.get(properties.action, 'DopeSheet Action')

    def execute(self, context):
        fe = __import__('fcurve_editor_ui')
        r2 = __import__('fcurve_row2')
        area = context.area
        ptr = area.as_pointer() if area else 0
        obj = fe.get_target_object(context, area)
        curves = fe.filtered_curves(area, obj, list(object_curves(obj))) if obj else []
        if self.action == 'DESELECT_ALL':
            fe.clear_selection(curves)
            fe.ds_regions.pop(ptr, None)
        elif self.action == 'DESELECT_REGION':
            fe.ds_regions.pop(ptr, None)
        elif self.action in {'ACTIVATE_REGION', 'DEACTIVATE_REGION'}:
            mute_val = (self.action == 'DEACTIVATE_REGION')
            ds_reg = fe.ds_regions.get(ptr)
            if ds_reg:
                rows = fe.visible_explorer_rows(area, curves)
                rmap = {key: idx for idx, key in enumerate(rows)}
                for c in curves:
                    ri = rmap.get((c.data_path, c.array_index))
                    if ri is not None and ds_reg['r1'] <= ri <= ds_reg['r2']:
                        c.mute = mute_val
                        c.update()
            else:
                for c in curves:
                    c.mute = mute_val
                    c.update()
        elif self.action == 'ACTIVATE':
            for c in curves:
                c.mute = False
                c.update()
        elif self.action == 'DEACTIVATE':
            for c in curves:
                c.mute = True
                c.update()
        elif self.action == 'COLLAPSE':
            fe.node_expanded[ptr] = False
        elif self.action == 'EXPAND':
            fe.node_expanded[ptr] = True
            fe.explorer_collapsed[ptr] = False
        elif self.action == 'TOOL_SEL':
            r2.ACTIVE_TOOL[ptr] = 'SEL'
        elif self.action == 'TOOL_BOX':
            r2.ACTIVE_TOOL[ptr] = 'BOX'
        elif self.action == 'TOGGLE_RIPPLE':
            area.id_data['openxsi_ripple_mode'] = not bool(area.id_data.get('openxsi_ripple_mode', False))
        elif self.action == 'PASTE_MERGE':
            area.id_data['openxsi_ds_paste_mode'] = 'MERGE'
        elif self.action == 'PASTE_REPLACE':
            area.id_data['openxsi_ds_paste_mode'] = 'REPLACE'
        elif self.action == 'TOGGLE_ALIGN_TREE':
            area.id_data['openxsi_ds_align_tree'] = not fe.is_ds_align_tree(area)
        elif self.action == 'TOGGLE_DS_SUMMARY':
            area.id_data['openxsi_ds_show_summary'] = not fe.is_ds_show_summary(area)
        elif self.action == 'TOGGLE_SCENE_SUMMARY':
            area.id_data['openxsi_ds_show_scene_summary'] = not fe.is_ds_show_scene_summary(area)
        elif self.action == 'HIDE_TRACK':
            sel_ch = plot_selection.get(ptr)
            hid = fe.hidden_ds_tracks.setdefault(ptr, set())
            if sel_ch:
                hid.add((sel_ch[1], sel_ch[2]))
            elif curves:
                hid.add((curves[0].data_path, curves[0].array_index))
        elif self.action == 'UNHIDE_ALL_TRACKS':
            fe.hidden_ds_tracks.pop(ptr, None)
        elif self.action == 'CLEAR_ALL_TRACKS':
            hid = fe.hidden_ds_tracks.setdefault(ptr, set())
            for c in curves:
                hid.add((c.data_path, c.array_index))
            plot_selection.pop(ptr, None)
        elif self.action == 'HELP':
            r2._show_help_popup(context)
        if area:
            area.tag_redraw()
        return {'FINISHED'}

class OPENXSI_MT_dopesheet_edit(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_dopesheet_edit'
    bl_label = 'Edit'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        area = context.area
        pm = fe.ds_paste_mode(area)
        layout = self.layout
        layout.operator('openxsi.fcurve_edit_action', text='Cut Keys                          Ctrl+X').action = 'CUT'
        layout.operator('openxsi.fcurve_edit_action', text='Copy Keys                         Ctrl+C').action = 'COPY'
        layout.operator('openxsi.fcurve_edit_action', text='Paste Keys                        Ctrl+V').action = 'PASTE'
        layout.operator('openxsi.fcurve_delete_keys', text='Delete Keys                          Del')
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Merge Keys When Pasting', icon='RADIOBUT_ON' if pm == 'MERGE' else 'BLANK1').action = 'PASTE_MERGE'
        layout.operator('openxsi.dopesheet_action', text='Replace Keys When Pasting', icon='RADIOBUT_ON' if pm == 'REPLACE' else 'BLANK1').action = 'PASTE_REPLACE'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Ripple Mode', icon='CHECKMARK' if fe.is_ripple_mode(area) else 'BLANK1').action = 'TOGGLE_RIPPLE'
        layout.operator('openxsi.fcurve_edit_action', text='Auto Snap to Frames', icon='CHECKMARK' if fe.is_snap_frames(area) else 'BLANK1').action = 'TOGGLE_SNAP_FRAMES'
        layout.separator()
        layout.operator('openxsi.fcurve_select_action', text='Select All Keys').action = 'ALL_KEYS'
        layout.operator('openxsi.fcurve_select_action', text='Deselect All Keys').action = 'NONE_KEYS'
        layout.operator('openxsi.fcurve_select_action', text='Select All Tracks                 Ctrl+A').action = 'ALL_CURVES'
        layout.operator('openxsi.fcurve_select_action', text='Deselect All Tracks').action = 'NONE_CURVES'
        layout.operator('openxsi.dopesheet_action', text='Deselect All').action = 'DESELECT_ALL'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Activate Tracks').action = 'ACTIVATE'
        layout.operator('openxsi.dopesheet_action', text='Deactivate Tracks').action = 'DEACTIVATE'
        layout.operator('openxsi.dopesheet_action', text='Activate Region').action = 'ACTIVATE_REGION'
        layout.operator('openxsi.dopesheet_action', text='Deactivate Region').action = 'DEACTIVATE_REGION'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Expand                                 E').action = 'EXPAND'
        layout.operator('openxsi.dopesheet_action', text='Collapse                               C').action = 'COLLAPSE'
        layout.operator('openxsi.dopesheet_action', text='Collapse All Tracks').action = 'COLLAPSE'
        row = layout.row()
        row.enabled = False
        row.operator('openxsi.dopesheet_action', text='Collapse Objects Individually').action = 'COLLAPSE'
        layout.separator()
        layout.operator('openxsi.preferences_ppg', text='Preferences...').category = 'ANIMATION'

class OPENXSI_MT_dopesheet_tools(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_dopesheet_tools'
    bl_label = 'Tools'

    def draw(self, context):
        r2 = __import__('fcurve_row2')
        cur = r2.ACTIVE_TOOL.get(context.area.as_pointer(), 'SEL') if context.area else 'SEL'
        layout = self.layout
        layout.operator('openxsi.dopesheet_action', text='Select Tool                        Space', icon='RADIOBUT_ON' if cur == 'SEL' else 'BLANK1').action = 'TOOL_SEL'
        layout.operator('openxsi.dopesheet_action', text='Region Tool                            Q', icon='RADIOBUT_ON' if cur == 'BOX' else 'BLANK1').action = 'TOOL_BOX'
        layout.separator()
        for lbl in ('Navigate Tool                          S', 'Rectangular Zoom Tool            Shift+Z'):
            row = layout.row()
            row.enabled = False
            row.operator('openxsi.animation_z_nav', text=lbl)
        layout.operator('openxsi.animation_z_nav', text='Pan & Zoom Tool                        Z')
        for lbl in ('Horizontal Pan & Zoom Tool             X', 'Vertical Pan & Zoom Tool'):
            row = layout.row()
            row.enabled = False
            row.operator('openxsi.animation_z_nav', text=lbl)

class OPENXSI_MT_dopesheet_view(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_dopesheet_view'
    bl_label = 'View'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        area = context.area
        layout = self.layout
        layout.operator('openxsi.row2_action', text='Animated Parameters', icon='CHECKMARK' if fe.is_animated_only(area) and not fe.is_isolate_mode(area) else 'BLANK1').code = 'ANIM_P'
        layout.operator('openxsi.row2_action', text='Marked Parameters', icon='CHECKMARK' if not fe.is_animated_only(area) and not fe.is_isolate_mode(area) else 'BLANK1').code = 'MARK_P'
        layout.operator('openxsi.row2_action', text='Selected Parameters', icon='CHECKMARK' if fe.is_isolate_mode(area) else 'BLANK1').code = 'SEL_P'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Align Tracks with Tree View', icon='CHECKMARK' if fe.is_ds_align_tree(area) else 'BLANK1').action = 'TOGGLE_ALIGN_TREE'
        layout.operator('openxsi.dopesheet_action', text='Display Dopesheet Summary Track', icon='CHECKMARK' if fe.is_ds_show_summary(area) else 'BLANK1').action = 'TOGGLE_DS_SUMMARY'
        layout.operator('openxsi.dopesheet_action', text='Display Scene Summary Track', icon='CHECKMARK' if fe.is_ds_show_scene_summary(area) else 'BLANK1').action = 'TOGGLE_SCENE_SUMMARY'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Hide Track                             H').action = 'HIDE_TRACK'
        layout.operator('openxsi.dopesheet_action', text='Unhide All Tracks                Shift+H').action = 'UNHIDE_ALL_TRACKS'
        layout.operator('openxsi.dopesheet_action', text='Clear All Tracks').action = 'CLEAR_ALL_TRACKS'
        layout.separator()
        layout.operator('openxsi.fcurve_view_action', text='Frame Selection                        F').action = 'FRAME_SEL_KEYS'
        layout.operator('openxsi.fcurve_frame_all', text='Frame All                              A')
        layout.operator('openxsi.fcurve_view_action', text='Frame Playback Range                   R').action = 'FRAME_RANGE'

class OPENXSI_MT_dopesheet_context(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_dopesheet_context'
    bl_label = 'DopeSheet Context'

    def draw(self, context):
        fe = __import__('fcurve_editor_ui')
        pm = fe.ds_paste_mode(context.area)
        layout = self.layout
        layout.operator('openxsi.fcurve_delete_keys', text='Delete Keys')
        layout.operator('openxsi.fcurve_edit_action', text='Cut Keys').action = 'CUT'
        layout.operator('openxsi.fcurve_edit_action', text='Copy Keys').action = 'COPY'
        layout.operator('openxsi.fcurve_edit_action', text='Paste Keys').action = 'PASTE'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Merge keys when pasting', icon='RADIOBUT_ON' if pm == 'MERGE' else 'BLANK1').action = 'PASTE_MERGE'
        layout.operator('openxsi.dopesheet_action', text='Replace keys when pasting', icon='RADIOBUT_ON' if pm == 'REPLACE' else 'BLANK1').action = 'PASTE_REPLACE'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Activate Region').action = 'ACTIVATE_REGION'
        layout.operator('openxsi.dopesheet_action', text='Deactivate Region').action = 'DEACTIVATE_REGION'
        layout.separator()
        layout.operator('openxsi.dopesheet_action', text='Deselect Region').action = 'DESELECT_REGION'

def draw_header(header, context):
    import fcurve_editor_ui as fe
    layout = header.layout
    space = context.space_data
    area = context.area
    ptr = area.as_pointer()
    is_float = bool(context.screen and (len(context.screen.areas) == 1 or context.screen.get('openxsi_floating_anim_editor')))
    ed_mode = fe.editor_mode(area)
    if not is_float:
        __import__('xsi_layout').viewport_selector(layout, 'Animation Editor')
        layout.separator()
    layout.menu('OPENXSI_MT_animation_objects', text='Explorer \u25e2')
    layout.operator('openxsi.fcurve_lock', text='', depress=ptr in fe.locked_objects, icon='LOCKED')
    layout.operator('openxsi.fcurve_update', text='', icon='FILE_REFRESH')
    layout.menu('OPENXSI_MT_animation_editor_mode', text='Editor \u25e2')
    if ed_mode != 'DOPESHEET':
        layout.menu('OPENXSI_MT_fcurve_file', text='File')
        layout.menu('OPENXSI_MT_fcurve_edit', text='Edit')
    if ed_mode in {'EXPRESSION', 'SCRIPTED_OP'}:
        layout.menu('OPENXSI_MT_fcurve_view', text='View')
        layout.menu('OPENXSI_MT_fcurve_select', text='Select')
    elif ed_mode == 'DOPESHEET':
        r2_mod = __import__('fcurve_row2')
        cur_tool = r2_mod.ACTIVE_TOOL.get(ptr, 'SEL')
        layout.menu('OPENXSI_MT_dopesheet_edit', text='Edit \u25e2')
        layout.menu('OPENXSI_MT_dopesheet_tools', text='Tools \u25e2')
        layout.menu('OPENXSI_MT_dopesheet_view', text='View \u25e2')
        grp_btns = layout.row(align=True)
        grp_btns.operator('openxsi.dopesheet_action', text='DeselectAll').action = 'DESELECT_ALL'
        grp_btns.operator('openxsi.dopesheet_action', text='Activ').action = 'ACTIVATE'
        grp_btns.operator('openxsi.dopesheet_action', text='Deactiv').action = 'DEACTIVATE'
        grp_ed = layout.row(align=True)
        grp_ed.operator('openxsi.fcurve_delete_keys', text='', icon='X')
        grp_ce = layout.row(align=True)
        grp_ce.operator('openxsi.dopesheet_action', text='Collap').action = 'COLLAPSE'
        grp_ce.operator('openxsi.dopesheet_action', text='Expand').action = 'EXPAND'
        grp_t = layout.row(align=True)
        ic_map = {code: fn for grp in r2_mod.GROUPS for code, _tip, fn in grp}
        grp_t.operator('openxsi.dopesheet_action', text='', icon_value=_row2_icon('SEL', ic_map.get('SEL', '')), depress=(cur_tool == 'SEL')).action = 'TOOL_SEL'
        grp_t.operator('openxsi.dopesheet_action', text='', icon_value=_row2_icon('BOX', ic_map.get('BOX', '')), depress=(cur_tool == 'BOX')).action = 'TOOL_BOX'
        grp_t.operator('openxsi.dopesheet_action', text='', icon_value=_row2_icon('RIPPLE', ic_map.get('RIPPLE', '')), depress=fe.is_ripple_mode(area)).action = 'TOGGLE_RIPPLE'
        layout.operator('openxsi.dopesheet_action', text='', icon='QUESTION').action = 'HELP'
    else:
        layout.menu('OPENXSI_MT_fcurve_view', text='View')
        layout.menu('OPENXSI_MT_fcurve_select', text='Select')
        layout.menu('OPENXSI_MT_animation_curves', text='Curves')
        layout.menu('OPENXSI_MT_fcurve_keys', text='Keys')
        layout.separator(factor=0.5)
        row = layout.row(align=True)
        row.operator('screen.keyframe_jump', text='', icon='PREV_KEYFRAME').next = False
        row.operator('openxsi.fcurve_insert_key', text='', icon='KEY_HLT')
        row.operator('screen.keyframe_jump', text='', icon='NEXT_KEYFRAME').next = True
        layout.separator(factor=0.5)
        r_f = layout.row(align=True)
        r_f.label(text='Frame:')
        rf_box = r_f.row(align=True)
        rf_box.ui_units_x = 3.2
        rf_box.prop(context.scene, 'openxsi_anim_key_frame', text='')
        r_v = layout.row(align=True)
        r_v.label(text='Value:')
        rv_box = r_v.row(align=True)
        rv_box.ui_units_x = 3.2
        rv_box.prop(context.scene, 'openxsi_anim_key_value', text='')
        layout.separator(factor=0.5)
        hle = fe.get_hle(area)
        row_hle = layout.row(align=True)
        row_hle.operator('openxsi.toggle_hle', text='HLE', depress=(hle is not None))
        row_c = row_hle.row(align=True)
        row_c.enabled = (hle is not None)
        row_c.operator('openxsi.toggle_hle_c', text='C', depress=bool(hle and hle.detached))
        row_off = layout.row(align=True)
        row_off.ui_units_x = 5.4
        row_off.prop(context.scene, 'openxsi_anim_offset_mode', text='')
        layout.separator(factor=0.5)
        for ic_key, prop_name, width_u in (
            ('slope_l_angle', 'openxsi_anim_l_angle', 2.6),
            ('slope_l_len', 'openxsi_anim_l_len', 2.2),
            ('slope_r_angle', 'openxsi_anim_r_angle', 2.6),
            ('slope_r_len', 'openxsi_anim_r_len', 2.2),
        ):
            pair = layout.row(align=True)
            ic_id = _slope_icon(ic_key)
            if ic_id:
                pair.label(text='', icon_value=ic_id)
            p_box = pair.row(align=True)
            p_box.ui_units_x = width_u
            p_box.prop(context.scene, prop_name, text='')
        ui_scale = context.preferences.system.ui_scale or 1.0
        if fe.is_single_row_fcurve(area, context.region, ui_scale):
            r2_mod = __import__('fcurve_row2')
            dep_set = r2_mod.active_dep_set(area)
            for grp in r2_mod.GROUPS:
                layout.separator(factor=0.35)
                grow = layout.row(align=True)
                for code, _tip, fname in grp:
                    if code == 'HELP':
                        grow.operator('openxsi.row2_action', text='?', depress=(code in dep_set)).code = code
                    else:
                        ic_id = _row2_icon(code, fname)
                        grow.operator('openxsi.row2_action', text='', icon_value=ic_id, depress=(code in dep_set)).code = code
    layout.separator_spacer()
    if not is_float:
        layout.operator('screen.screen_full_area', text='',
                        icon='FULLSCREEN_EXIT' if context.screen.show_fullscreen else 'FULLSCREEN_ENTER')
def object_key(obj):
    return obj.as_pointer() if obj else None


def object_curves(obj):
    data = obj.animation_data if obj else None
    if not data or not data.action or not data.action_slot:
        return
    for layer in data.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(data.action_slot)
            if bag:
                yield from (curve for curve in bag.fcurves if not curve.is_empty and not curve.hide)


def is_rotation(curve):
    return curve.data_path.rsplit('.', 1)[-1] == 'rotation_euler'


def tick_values(low, high, count):
    raw = (high - low) / count
    unit = 10 ** floor(log10(raw))
    step = next(multiplier * unit for multiplier in (1, 2, 5, 10) if multiplier * unit >= raw)
    return [index * step for index in range(ceil(low / step), floor(high / step) + 1)]


def curve_plot(obj, rotation_only, sample_count, view_bounds=None):
    curves = list(object_curves(obj))
    if rotation_only:
        curves = [curve for curve in curves if is_rotation(curve)]
    if not curves:
        return None
    if view_bounds is not None:
        low, high, v_bot, v_top = view_bounds
    else:
        low = min(curve.range()[0] for curve in curves)
        high = max(curve.range()[1] for curve in curves)
        if high <= low:
            low, high = low - 1, high + 1
    samples = [low + (high - low) * index / sample_count for index in range(sample_count + 1)]
    lines = []
    for curve in curves:
        factor = 180 / pi if is_rotation(curve) else 1
        lines.append((curve, [(frame, curve.evaluate(frame) * factor) for frame in samples]))
    if view_bounds is not None:
        return (low, high, v_bot, v_top), lines
    bottom = min(value for _, points in lines for _, value in points)
    top = max(value for _, points in lines for _, value in points)
    padding = (top - bottom) * .07 or 1
    return (low, high, bottom - padding, top + padding), lines


def channel_rows(obj, rotation_only, height, scale):
    curves = [curve for curve in object_curves(obj) if not rotation_only or is_rotation(curve)]
    channels = []
    for curve in curves:
        path = curve.data_path
        if is_rotation(curve):
            for axis in range(3):
                if (path, axis) not in channels:
                    channels.append((path, axis))
        else:
            channels.append((path, curve.array_index))
    return [(path, axis, height - ((87 if obj and obj.parent else 67) + index * 18) * scale)
            for index, (path, axis) in enumerate(channels)]


def channel_key(obj, path, axis):
    return obj.as_pointer(), path, axis

def bounds_for_curves(curves, scene=None):
    if not curves:
        fs = float(scene.frame_start) if scene else 0.0
        fe_end = float(scene.frame_end) if scene else 100.0
        return [fs, max(fs + 1.0, fe_end), -10.0, 10.0]
    low = min(curve.range()[0] for curve in curves)
    high = max(curve.range()[1] for curve in curves)
    if high <= low:
        low, high = low - 1.0, high + 1.0
    x_pad = max(2.0, (high - low) * 0.04)
    if scene is not None:
        cf = float(scene.frame_current)
        low = min(low, cf)
        high = max(high, cf)
    low -= x_pad
    high += x_pad
    vals = []
    for curve in curves:
        factor = 180.0 / pi if is_rotation(curve) else 1.0
        for kp in curve.keyframe_points:
            vals.append(kp.co.y * factor)
        vals.append(curve.evaluate(low) * factor)
        vals.append(curve.evaluate(high) * factor)
        vals.append(curve.evaluate(0.5 * (low + high)) * factor)
    bottom = min(vals) if vals else -10.0
    top = max(vals) if vals else 10.0
    padding = (top - bottom) * 0.08 or 1.0
    return [low, high, bottom - padding, top + padding]

def draw_plot():
    import workspace_switch
    import fcurve_editor_ui as fe

    context = bpy.context
    area, region = context.area, context.region
    if not area or area.as_pointer() not in plot_panels or not workspace_switch.is_xsi(context):
        return
    scale = context.preferences.system.ui_scale or 1.0
    obj = fe.get_target_object(context, area)
    sel_ch = plot_selection.get(area.as_pointer())
    all_curves = list(object_curves(obj)) if obj else []
    vb = plot_views.get(area.as_pointer())
    if vb is None:
        hle_cur = fe.get_hle(area)
        if hle_cur is not None:
            pts_c = [(c, fe.hle_curve_factor(hle_cur, i)) for i, c in enumerate(hle_cur.curves)]
            pts_c.extend((c, fe.curve_factor(c)) for c in hle_cur.slaves)
            low = min(c.range()[0] for c, _ in pts_c)
            high = max(c.range()[1] for c, _ in pts_c)
            if high <= low:
                low, high = low - 1.0, high + 1.0
            x_pad = max(2.0, (high - low) * 0.04)
            vals = [kp.co.y * fac for c, fac in pts_c for kp in c.keyframe_points]
            bottom = min(vals) if vals else -1.0
            top = max(vals) if vals else 1.0
            yp = (top - bottom) * 0.12 or 1.0
            vb = [low - x_pad, high + x_pad, bottom - yp, top + yp]
        else:
            vis = fe.filtered_curves(area, obj, all_curves, sel_ch, apply_isolate=True)
            vb = bounds_for_curves(vis, context.scene)
        plot_views[area.as_pointer()] = vb
    fe.draw_softimage_editor(context, area, region, scale, obj, all_curves, vb, sel_ch)
def edit_rotation_channels(obj):
    return {curve.array_index: curve for curve in object_curves(obj)
            if curve.data_path == 'rotation_euler'}


def draw_edit_rotation():
    import gpu
    from gpu_extras.batch import batch_for_shader

    context = bpy.context
    area = context.area
    if not area or area.as_pointer() in plot_panels or not __import__('workspace_switch').is_xsi(context):
        return
    obj = __import__('fcurve_editor_ui').get_target_object(context, area)
    curves = edit_rotation_channels(obj)
    if not curves:
        return
    region = context.region
    if context.space_data.use_normalization:
        return
    view = region.view2d
    start, low = view.region_to_view(0, 0)
    end, high = view.region_to_view(region.width, region.height)
    if end <= start or high <= low:
        return
    samples = max(64, min(1200, region.width))
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    for curve in getattr(context, 'visible_fcurves', ()):
        if not curve.select or curve not in curves.values():
            continue
        frames = [start + (end-start)*index/samples for index in range(samples+1)]
        points = [(region.width * (frame-start)/(end-start),
                   region.height * (curve.evaluate(frame)*180/pi-low)/(high-low))
                  for frame in frames]
        shader.bind()
        shader.uniform_float('color', (1, 1, 1, 1))
        batch_for_shader(shader, 'LINE_STRIP', {'pos':points}).draw(shader)

class OPENXSI_OT_animation_plot_input(bpy.types.Operator):
    bl_idname = 'openxsi.animation_plot_input'
    bl_label = 'Curve Overview Input'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        areas = [area for win in context.window_manager.windows for area in win.screen.areas
                 if area.ui_type in {'FCURVES', 'IMAGE_EDITOR', 'DOPESHEET'}]
        if not areas:
            return {'FINISHED', 'PASS_THROUGH'}
        fe = __import__('fcurve_editor_ui')
        r2_mod = __import__('fcurve_row2')
        for area in areas:
            for region in area.regions:
                if (region.type == 'WINDOW'
                        and region.x <= event.mouse_x < region.x + region.width
                        and region.y <= event.mouse_y < region.y + region.height):
                    if area.as_pointer() not in plot_panels:
                        return {'PASS_THROUGH'}
                    scale = context.preferences.system.ui_scale or 1.0
                    x, y = event.mouse_x - region.x, event.mouse_y - region.y
                    ew = fe.explorer_width(area, scale)
                    content_h = fe.content_height(region, scale, area)

                    if event.type == 'MOUSEMOVE':
                        r2_mod.hover_row2(area, region, scale, x, y)
                    if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and r2_mod.click_row2(context, area, region, scale, x, y):
                        return {'RUNNING_MODAL'}

                    if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and y < content_h and (ew - 12.0 * scale) <= x <= ew:
                        fe.explorer_collapsed[area.as_pointer()] = not fe.explorer_collapsed.get(area.as_pointer(), False)
                        area.tag_redraw()
                        return {'RUNNING_MODAL'}

                    if event.type in {'LEFTMOUSE', 'MIDDLEMOUSE'} and event.value == 'PRESS' and x > ew and y < content_h:
                        if fe.editor_mode(area) in {'FCURVES', 'DOPESHEET'}:
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.fcurve_drag('INVOKE_DEFAULT', button=event.type)
                        return {'RUNNING_MODAL'}

                    if event.type == 'RIGHTMOUSE' and event.value == 'PRESS' and x > ew and y < content_h:
                        with context.temp_override(area=area, region=region):
                            menu_id = 'OPENXSI_MT_dopesheet_context' if fe.editor_mode(area) == 'DOPESHEET' else 'OPENXSI_MT_fcurve_context'
                            bpy.ops.wm.call_menu(name=menu_id)
                        return {'RUNNING_MODAL'}

                    if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and y < content_h and x < (ew - 12.0 * scale):
                        obj = fe.get_target_object(context, area)
                        if obj is not None:
                            if fe.editor_mode(area) == 'DOPESHEET':
                                _, _, _, _, root_y1, root_y2 = fe.dopesheet_layout(area, region, scale)
                                if root_y1 <= y <= root_y2 and x <= 22.0 * scale:
                                    fe.node_expanded[area.as_pointer()] = not fe.node_expanded.get(area.as_pointer(), True)
                                else:
                                    filt_c = fe.filtered_curves(area, obj, list(object_curves(obj)), apply_isolate=False)
                                    rows = fe.visible_explorer_rows(area, filt_c)
                                    selection = None
                                    for idx, (p, ax) in enumerate(rows):
                                        ry2 = root_y1 - idx * 18.0 * scale
                                        ry1 = ry2 - 18.0 * scale
                                        if ry1 <= y <= ry2:
                                            selection = (obj.as_pointer(), p, ax)
                                            break
                                    plot_selection[area.as_pointer()] = selection
                                    fe.clear_selection(object_curves(obj))
                            else:
                                row_y = content_h - 18.0 * scale
                                if (row_y - 2.0 * scale) <= y <= (row_y + 14.0 * scale) and x <= 22.0 * scale:
                                    fe.node_expanded[area.as_pointer()] = not fe.node_expanded.get(area.as_pointer(), True)
                                else:
                                    filt_c = fe.filtered_curves(area, obj, list(object_curves(obj)), apply_isolate=False)
                                    rows = fe.visible_explorer_rows(area, filt_c)
                                    selection = None
                                    for idx, (p, ax) in enumerate(rows):
                                        cy = row_y - (20.0 + idx * 18.0) * scale
                                        if (cy - 4.0 * scale) <= y <= (cy + 13.0 * scale):
                                            selection = (obj.as_pointer(), p, ax)
                                            break
                                    plot_selection[area.as_pointer()] = selection
                                    fe.clear_selection(object_curves(obj))
                        area.tag_redraw()
                        return {'RUNNING_MODAL'}

                    if event.value == 'PRESS' and event.ctrl and not (event.alt or event.oskey):
                        with context.temp_override(area=area, region=region):
                            if event.shift and event.type == 'A':
                                bpy.ops.openxsi.fcurve_select_action(action='NONE_KEYS')
                                return {'RUNNING_MODAL'}
                            if not event.shift and event.type == 'A':
                                bpy.ops.openxsi.fcurve_select_action(action='ALL_KEYS')
                                return {'RUNNING_MODAL'}
                            if not event.shift and event.type in {'X', 'C', 'V'}:
                                act = {'X': 'CUT', 'C': 'COPY', 'V': 'PASTE'}[event.type]
                                bpy.ops.openxsi.fcurve_edit_action(action=act)
                                return {'RUNNING_MODAL'}
                            if not event.shift and event.type == 'O':
                                bpy.ops.openxsi.fcurve_fraw2_open('INVOKE_DEFAULT')
                                return {'RUNNING_MODAL'}
                            if not event.shift and event.type == 'S':
                                bpy.ops.openxsi.fcurve_fraw2_save('INVOKE_DEFAULT')
                                return {'RUNNING_MODAL'}
                    if event.value == 'PRESS' and event.shift and not (event.ctrl or event.alt or event.oskey):
                        with context.temp_override(area=area, region=region):
                            if event.type == 'E':
                                r2_mod.ACTIVE_TOOL[area.as_pointer()] = 'MOV'
                                area.tag_redraw()
                                return {'RUNNING_MODAL'}
                            if event.type == 'A':
                                bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='AUTO_CLAMPED')
                                return {'RUNNING_MODAL'}
                            if event.type in {'ZERO', 'NUMPAD_0'}:
                                r2_mod._set_zero_slope(context, area)
                                area.tag_redraw()
                                return {'RUNNING_MODAL'}
                            if event.type in {'MINUS', 'NUMPAD_MINUS'}:
                                bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='AUTO_CLAMPED')
                                return {'RUNNING_MODAL'}
                            if event.type == 'B':
                                r2_mod._set_zero_length(context, area)
                                area.tag_redraw()
                                return {'RUNNING_MODAL'}
                            if event.type == 'H' and fe.editor_mode(area) == 'DOPESHEET':
                                bpy.ops.openxsi.dopesheet_action(action='UNHIDE_ALL_TRACKS')
                                return {'RUNNING_MODAL'}
                    if event.value == 'PRESS' and not (event.shift or event.ctrl or event.oskey):
                        if not event.alt and fe.editor_mode(area) == 'DOPESHEET' and event.type in {'E', 'C', 'H'}:
                            with context.temp_override(area=area, region=region):
                                act = {'E': 'EXPAND', 'C': 'COLLAPSE', 'H': 'HIDE_TRACK'}[event.type]
                                bpy.ops.openxsi.dopesheet_action(action=act)
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'Z':
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.animation_z_nav('INVOKE_DEFAULT')
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'F', 'A'}:
                            plot_views.pop(area.as_pointer(), None)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'R':
                            vb = plot_views.get(area.as_pointer())
                            if vb:
                                fs = float(context.scene.frame_start)
                                fe_end = float(context.scene.frame_end)
                                xp = max(2.0, (fe_end - fs) * 0.04)
                                vb[0], vb[1] = fs - xp, fe_end + xp
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'I', 'INSERT'}:
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.fcurve_insert_key()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'DEL', 'D'}:
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.fcurve_delete_keys()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'Y', 'SPACE', 'T', 'Q', 'B'}:
                            r2_mod.ACTIVE_TOOL[area.as_pointer()] = {'Y': 'SEL', 'SPACE': 'SEL_CRV', 'T': 'SEL_KEY', 'Q': 'BOX', 'B': 'SCL'}[event.type]
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'O', 'L'}:
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.curve_interpolation(mode='BEZIER', handle_mode='ALIGNED')
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type in {'COMMA', 'PERIOD'}:
                            with context.temp_override(area=area, region=region):
                                bpy.ops.screen.keyframe_jump(next=(event.type == 'PERIOD'))
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'SIX':
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.fcurve_view_action(action='PARAM_ALL')
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'P':
                            with context.temp_override(area=area, region=region):
                                bpy.ops.openxsi.fcurve_select_action(action='TOGGLE_PRIORITY')
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'SEVEN':
                            area.id_data['openxsi_anim_only'] = True
                            area.id_data['openxsi_isolate_curve'] = False
                            if area.id_data.get('openxsi_channel_filter', 'ROT') == 'NONE':
                                area.id_data['openxsi_channel_filter'] = 'ALL'
                                area.id_data['openxsi_more_choice'] = ''
                            plot_views.pop(area.as_pointer(), None)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'EIGHT':
                            area.id_data['openxsi_anim_only'] = False
                            area.id_data['openxsi_isolate_curve'] = False
                            area.id_data['openxsi_channel_filter'] = 'ALL'
                            area.id_data['openxsi_more_choice'] = ''
                            area.id_data['openxsi_axis_filter'] = 'ALL'
                            area.id_data['openxsi_rot_only'] = False
                            plot_views.pop(area.as_pointer(), None)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'NINE':
                            area.id_data['openxsi_isolate_curve'] = not bool(area.id_data.get('openxsi_isolate_curve', False))
                            plot_views.pop(area.as_pointer(), None)
                            area.tag_redraw()
                            return {'RUNNING_MODAL'}
                        if not event.alt and event.type == 'ZERO':
                            bpy.ops.openxsi.open_animation_editor()
                            return {'RUNNING_MODAL'}
                        from xsi_layout import VIEWPORT_SHORTCUTS, VIEWPORT_DIGITS
                        shortcut = ('ALT+' if event.alt else '') + VIEWPORT_DIGITS.get(event.type, '')
                        if shortcut in VIEWPORT_SHORTCUTS:
                            return {'PASS_THROUGH'}
                    if event.type in {'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'} or event.value == 'PRESS':
                        return {'RUNNING_MODAL'}
        return {'PASS_THROUGH'}
class OPENXSI_OT_animation_plot(bpy.types.Operator):
    bl_idname = 'openxsi.animation_plot'
    bl_label = 'Switch Curve Display'
    bl_description = 'Switch between the OpenXSI curve overview and full curve editing'

    def execute(self, context):
        area, space = context.area, context.space_data
        pointer = area.as_pointer()
        if pointer in plot_panels:
            space.show_region_channels, space.show_region_ui = plot_panels.pop(pointer)
        else:
            if not bpy.app.background and not any(item.as_pointer() in plot_panels for item in context.screen.areas):
                bpy.ops.openxsi.animation_plot_input('INVOKE_DEFAULT')
            plot_panels[pointer] = (space.show_region_channels, space.show_region_ui)
            space.show_region_channels = space.show_region_ui = False
            if hasattr(space, 'show_cursor'): space.show_cursor = False
        area.tag_redraw()
        return {'FINISHED'}

def focus_open_editors():
    import workspace_switch

    context = bpy.context
    visible_editors = set()
    for window in context.window_manager.windows:
        with context.temp_override(window=window):
            if not workspace_switch.is_xsi(context):
                continue
            active = __import__('fcurve_editor_ui').get_target_object(context)
            for area in window.screen.areas:
                if area.ui_type not in {'FCURVES', 'IMAGE_EDITOR'}:
                    continue
                pointer = area.as_pointer()
                visible_editors.add(pointer)
                key = object_key(active)
                if pointer in focused_objects and focused_objects[pointer] == key:
                    continue
                first_visit = pointer not in focused_objects
                plot_views.pop(pointer, None)
                focused_objects[pointer] = key
                with context.temp_override(area=area):
                    if first_visit:
                        bpy.ops.openxsi.animation_plot()
                    bpy.ops.openxsi.animation_focus(rotation_only=any(map(is_rotation, object_curves(active))))
    for pointer in focused_objects.keys() - visible_editors:
        del focused_objects[pointer]
        plot_panels.pop(pointer, None)
        plot_selection.pop(pointer, None)
    return .3 if visible_editors else 1.0

_NAV_KEYMAPS = []

class OPENXSI_OT_animation_z_nav(bpy.types.Operator):
    bl_idname = 'openxsi.animation_z_nav'
    bl_label = 'Animation Editor Z Pan/Zoom'
    bl_description = 'Softimage Z-key Navigation: Left-drag to Pan, Hold Middle to Zoom In, Hold Right to Zoom Out'

    @classmethod
    def poll(cls, context):
        return bool(context.area and context.area.ui_type in {'FCURVES', 'DOPESHEET', 'IMAGE_EDITOR'})

    def invoke(self, context, event):
        self._last_x = event.mouse_region_x
        self._last_y = event.mouse_region_y
        self._drag = None
        self._timer = context.window_manager.event_timer_add(0.02, window=context.window)
        context.window.cursor_set('SCROLL_XY')
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _finish(self, context, cancelled=False):
        if getattr(self, '_timer', None) is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        context.window.cursor_set('DEFAULT')
        return {'CANCELLED'} if cancelled else {'FINISHED'}

    def _apply_plot_pan_zoom(self, context, dx, dy, zoom_mode):
        area = context.area
        ptr = area.as_pointer()
        vb = plot_views.get(ptr)
        if not vb:
            return
        scale = context.preferences.system.ui_scale or 1.0
        region = next((r for r in area.regions if r.type == 'WINDOW'), area)
        l_p, b_p, r_p, t_p = __import__('fcurve_editor_ui').plot_rect(area, region, scale)
        plot_w = max(40.0, r_p - l_p)
        plot_h = max(40.0, t_p - b_p)
        x_span = max(1.0, vb[1] - vb[0])
        y_span = max(1e-3, vb[3] - vb[2])
        if not zoom_mode:
            shift_x = -(dx / plot_w) * x_span
            shift_y = -(dy / plot_h) * y_span
            vb[0] += shift_x
            vb[1] += shift_x
            vb[2] += shift_y
            vb[3] += shift_y
        else:
            zx = max(0.25, min(4.0, 1.0 - (dx / 180.0)))
            zy = max(0.25, min(4.0, 1.0 - (dy / 180.0)))
            cx = 0.5 * (vb[0] + vb[1])
            cy = 0.5 * (vb[2] + vb[3])
            vb[0] = cx - 0.5 * x_span * zx
            vb[1] = cx + 0.5 * x_span * zx
            vb[2] = cy - 0.5 * y_span * zy
            vb[3] = cy + 0.5 * y_span * zy

    def _do_zoom(self, context, area, region, step):
        if area.as_pointer() in plot_panels:
            self._apply_plot_pan_zoom(context, step, step, True)
        else:
            with context.temp_override(area=area, region=region):
                if bpy.ops.view2d.zoom.poll():
                    bpy.ops.view2d.zoom(deltax=step, deltay=step)
        area.tag_redraw()

    def modal(self, context, event):
        if event.type == 'Z' and event.value == 'RELEASE':
            return self._finish(context)
        if event.type == 'ESC' and event.value == 'PRESS':
            return self._finish(context, cancelled=True)
        if event.type in {'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'}:
            if event.value == 'PRESS':
                self._drag = event.type
                self._last_x = event.mouse_region_x
                self._last_y = event.mouse_region_y
            elif event.value == 'RELEASE' and self._drag == event.type:
                self._drag = None
            return {'RUNNING_MODAL'}
        area = context.area
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region is None:
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER' and self._drag in {'MIDDLEMOUSE', 'RIGHTMOUSE'}:
            step = 7 if self._drag == 'MIDDLEMOUSE' else -7
            self._do_zoom(context, area, region, step)
            return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE' and self._drag == 'LEFTMOUSE':
            dx = event.mouse_region_x - self._last_x
            dy = event.mouse_region_y - self._last_y
            self._last_x = event.mouse_region_x
            self._last_y = event.mouse_region_y
            if area.as_pointer() in plot_panels:
                self._apply_plot_pan_zoom(context, dx, dy, False)
            else:
                with context.temp_override(area=area, region=region):
                    if bpy.ops.view2d.pan.poll():
                        bpy.ops.view2d.pan(deltax=-dx, deltay=-dy)
            area.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            step = 36 if event.type == 'WHEELUPMOUSE' else -36
            self._do_zoom(context, area, region, step)
            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}
class OPENXSI_OT_open_animation_editor(bpy.types.Operator):
    bl_idname = 'openxsi.open_animation_editor'
    bl_label = 'Animation Editor (Floating)'
    bl_description = 'Open a persistent floating Softimage Animation Editor window'

    def execute(self, context):
        global _ANIM_OPENED_AT
        for win in context.window_manager.windows:
            if win.screen.get('openxsi_floating_anim_editor'):
                _ANIM_OPENED_AT = __import__('time').monotonic()
                import ctypes; u = ctypes.WinDLL('user32')
                u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(lambda h, _: (u.ShowWindow(h, 5), u.SetForegroundWindow(h), True)[-1] if u.GetWindowTextLengthW(h) and 'Animation Editor' in (lambda b: (u.GetWindowTextW(h, b, 256), b.value)[1])(ctypes.create_unicode_buffer(256)) else True), 0)
                win.screen.areas[0].tag_redraw()
                return {'FINISHED'}
        from sphere_window import native_windows
        from creation_properties_window import set_caption
        handles = native_windows()
        existing = {w.as_pointer() for w in context.window_manager.windows}
        source = max((a for a in context.screen.areas if a.type == 'VIEW_3D'),
                     key=lambda a: a.width * a.height, default=context.area)
        win_region = next((r for r in source.regions if r.type == 'WINDOW'), None)
        with context.temp_override(area=source, region=win_region):
            res = bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
        new_wins = [w for w in context.window_manager.windows if w.as_pointer() not in existing]
        if res != {'FINISHED'} or len(new_wins) != 1:
            return {'CANCELLED'}
        _ANIM_OPENED_AT = __import__('time').monotonic()
        win = new_wins[0]
        screen = win.screen
        screen['openxsi_floating_anim_editor'] = True
        for k in ('openxsi_left_toolbar', 'openxsi_right_panel', 'openxsi_layout_building'):
            screen.pop(k, None)
        area = screen.areas[0]
        area.ui_type = 'IMAGE_EDITOR'
        area.spaces.active.image = None
        plot_panels[area.as_pointer()] = (False, False)
        fe = __import__('fcurve_editor_ui')
        fe.hide_blender_chrome(area)
        active_obj = context.view_layer.objects.active
        has_rot = bool(active_obj and any(map(is_rotation, object_curves(active_obj))))
        screen['openxsi_anim_editor_mode'] = 'FCURVES'
        screen['openxsi_rot_only'] = has_rot
        screen['openxsi_channel_filter'] = 'ROT' if has_rot else 'ALL'
        screen['openxsi_more_choice'] = 'ROT' if has_rot else ''
        screen['openxsi_axis_filter'] = 'ALL'
        screen['openxsi_anim_only'] = True
        screen['openxsi_isolate_curve'] = False
        def _set_title():
            for h in (native_windows() - handles):
                set_caption(h, 'Animation Editor - FCurve Editor')
                try:
                    import window_geometry as wg
                    wg.apply_and_track('AnimationEditor', h)
                except Exception:
                    pass
                __import__('quit_guard').watch_editor(h)
            r2 = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if r2:
                with context.temp_override(window=win, area=area, region=r2):
                    if bpy.ops.view2d.zoom.poll(): bpy.ops.view2d.zoom(deltax=0, deltay=100000)
                    if bpy.ops.view2d.pan.poll(): bpy.ops.view2d.pan(deltax=-500000, deltay=-500000)
            area.tag_redraw()
            return None
        bpy.app.timers.register(_set_title, first_interval=0.15)
        if active_obj:
            __import__('fcurve_editor_ui').clear_selection(object_curves(active_obj))
        focused_objects[area.as_pointer()] = object_key(active_obj)
        if not bpy.app.background:
            with context.temp_override(window=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
                bpy.ops.openxsi.animation_plot_input('INVOKE_DEFAULT')
        area.tag_redraw()
        return {'FINISHED'}

def _close_floating_on_exit():
    wm = bpy.context.window_manager
    if len(wm.windows) > 1 and wm.windows[0].screen.get('openxsi_floating_anim_editor'):
        with bpy.context.temp_override(window=wm.windows[0]):
            bpy.ops.wm.window_close()
def register():
    __import__('fcurve_editor_ui').register()
    for cls in (OPENXSI_OT_animation_focus, OPENXSI_OT_explorer_action, OPENXSI_MT_explorer_axis_pos, OPENXSI_MT_explorer_axis_rot, OPENXSI_MT_explorer_axis_scl, OPENXSI_MT_explorer_more, OPENXSI_MT_animation_objects, OPENXSI_OT_curve_interpolation, OPENXSI_OT_curve_extrapolation, OPENXSI_MT_animation_extrapolation, OPENXSI_OT_fcurve_fraw2_open, OPENXSI_OT_fcurve_fraw2_save, OPENXSI_OT_fcurve_edit_action, OPENXSI_OT_fcurve_view_action, OPENXSI_OT_fcurve_select_action, OPENXSI_OT_fcurve_curve_action, OPENXSI_OT_fcurve_keys_action, OPENXSI_MT_fcurve_file, OPENXSI_MT_fcurve_xform_tools, OPENXSI_MT_fcurve_edit, OPENXSI_MT_fcurve_navigate, OPENXSI_MT_fcurve_frame, OPENXSI_MT_fcurve_view, OPENXSI_MT_fcurve_select, OPENXSI_MT_animation_curves, OPENXSI_MT_fcurve_keys, OPENXSI_OT_toggle_hle, OPENXSI_OT_toggle_hle_c, OPENXSI_OT_set_anim_editor_mode, OPENXSI_MT_animation_editor_mode, OPENXSI_OT_dopesheet_action, OPENXSI_MT_dopesheet_edit, OPENXSI_MT_dopesheet_tools, OPENXSI_MT_dopesheet_view, OPENXSI_MT_dopesheet_context, OPENXSI_OT_row2_action, OPENXSI_OT_animation_plot, OPENXSI_OT_animation_plot_input, OPENXSI_OT_animation_z_nav, OPENXSI_OT_open_animation_editor):
        bpy.utils.register_class(cls)
    if not bpy.app.background:
        bpy.types.SpaceGraphEditor.draw_handler_add(draw_plot, (), 'WINDOW', 'POST_PIXEL')
        bpy.types.SpaceImageEditor.draw_handler_add(draw_plot, (), 'WINDOW', 'POST_PIXEL')
        bpy.types.SpaceDopeSheetEditor.draw_handler_add(draw_plot, (), 'WINDOW', 'POST_PIXEL')
        cls_tool = getattr(bpy.types, 'IMAGE_PT_active_tool', None)
        if cls_tool and not getattr(cls_tool, '_openxsi_guarded', False):
            _orig_poll = getattr(cls_tool, 'poll', None)
            cls_tool.poll = classmethod(lambda cls, ctx: False if (ctx.screen and ctx.screen.get('openxsi_floating_anim_editor')) else (_orig_poll(ctx) if _orig_poll else True))
            cls_tool._openxsi_guarded = True
        bpy.types.SpaceGraphEditor.draw_handler_add(draw_edit_rotation, (), 'WINDOW', 'POST_PIXEL')
        bpy.app.timers.register(focus_open_editors, persistent=True)
        wm = bpy.context.window_manager
        kc = wm.keyconfigs.addon
        for cfg in (wm.keyconfigs.user, wm.keyconfigs.default):
            if not cfg: continue
            for km_name in ('3D View', 'Graph Editor', 'Dopesheet'):
                km = cfg.keymaps.get(km_name)
                if km:
                    for item in km.keymap_items:
                        if item.type in {'O', 'ZERO'} and not (item.ctrl or item.alt or item.shift or item.oskey): item.active = False
                        if km_name in ('Graph Editor', 'Dopesheet') and item.type == 'Z' and not (item.ctrl or item.alt or item.shift or item.oskey): item.active = False
        if kc:
            for km_name, sp_type in (('Graph Editor', 'GRAPH_EDITOR'), ('Image Generic', 'IMAGE_EDITOR'), ('Dopesheet', 'DOPESHEET_EDITOR')):
                km = kc.keymaps.new(name=km_name, space_type=sp_type)
                kmi = km.keymap_items.new('openxsi.animation_z_nav', 'Z', 'PRESS')
                _NAV_KEYMAPS.append((km, kmi))
            for km_g in (kc.keymaps.new(name='Graph Editor', space_type='GRAPH_EDITOR'), kc.keymaps.new(name='Image Generic', space_type='IMAGE_EDITOR')):
                for btn in ('LEFTMOUSE', 'MIDDLEMOUSE'):
                    for sh in (False, True):
                        for ct in (False, True):
                            kmi = km_g.keymap_items.new('openxsi.fcurve_drag', btn, 'PRESS', shift=sh, ctrl=ct, head=True)
                            kmi.properties.button = btn
                            _NAV_KEYMAPS.append((km_g, kmi))
                _NAV_KEYMAPS.append((km_g, km_g.keymap_items.new('wm.call_menu', 'RIGHTMOUSE', 'PRESS', head=True)))
                _NAV_KEYMAPS[-1][1].properties.name = 'OPENXSI_MT_fcurve_context'
                _NAV_KEYMAPS.append((km_g, km_g.keymap_items.new('openxsi.fcurve_frame_all', 'F', 'PRESS')))
                _NAV_KEYMAPS.append((km_g, km_g.keymap_items.new('openxsi.fcurve_insert_key', 'I', 'PRESS')))
                _NAV_KEYMAPS.append((km_g, km_g.keymap_items.new('openxsi.fcurve_delete_keys', 'DEL', 'PRESS')))
                _NAV_KEYMAPS.append((km_g, km_g.keymap_items.new('openxsi.fcurve_delete_keys', 'X', 'PRESS')))
            for km_name, sp_type in (('3D View', 'VIEW_3D'), ('Graph Editor', 'GRAPH_EDITOR'), ('Image Generic', 'IMAGE_EDITOR'), ('Dopesheet', 'DOPESHEET_EDITOR')):
                km = kc.keymaps.new(name=km_name, space_type=sp_type)
                kmi = km.keymap_items.new('openxsi.open_animation_editor', 'ZERO', 'PRESS')
                _NAV_KEYMAPS.append((km, kmi))


















