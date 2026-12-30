"""Mesh component transforms supporting Softimage Proportional, COG, Indep Local, Plane, Uni & Vol."""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix
from bpy_extras import view3d_utils as view

FROZEN = {}


def snapshot(c):
    import proportional_preview as preview
    import proportional_profile as profile
    ts = c.scene.tool_settings
    result = []
    normal = c.region_data.view_rotation @ Vector((0, 0, 1)) if c.region_data and ts.use_proportional_projected and not ts.use_proportional_connected else None
    for obj in c.objects_in_mode_unique_data:
        if obj.type != 'MESH':
            continue
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        verts = list(bm.verts)
        points = [obj.matrix_world @ v.co for v in verts]
        selected = {i for i, v in enumerate(verts) if v.select and not v.hide}
        w = preview.weights(
            points, selected, ts.proportional_size, ts.proportional_edit_falloff,
            [(e.verts[0].index, e.verts[1].index) for e in bm.edges if not e.hide],
            ts.use_proportional_connected, normal, profile.sampler(c.scene),
        )
        if not ts.use_proportional_edit:
            w = [float(i in selected) for i in range(len(verts))]
        w = [0.0 if v.hide else w[i] for i, v in enumerate(verts)]
        result.append((obj, points, w, selected))
    return result


def apply(records, matrix):
    for obj, points, weights, _ in records:
        inv = obj.matrix_world.inverted_safe()
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        for i, (p, w) in enumerate(zip(points, weights)):
            if w > 0:
                bm.verts[i].co = inv @ (p + (matrix @ p - p) * w)
        bmesh.update_edit_mesh(obj.data, loop_triangles=True, destructive=False)


def translate(c, delta):
    apply(snapshot(c), Matrix.Translation(delta))


class Transform(bpy.types.Operator):
    bl_idname = 'openxsi.profile_transform'
    bl_label = 'Component Transform'
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}
    tool: bpy.props.StringProperty(default='TRANSLATE')
    mask: bpy.props.BoolVectorProperty(size=3, default=(True, True, True))
    release_confirm: bpy.props.BoolProperty(default=False)

    def invoke(self, c, e):
        if not c.region_data:
            return {'CANCELLED'}
        if c.scene.tool_settings.use_snap:
            self.report(
                {'WARNING'},
                'Turn snapping off for COG-off component transforms' if __import__('component_cog').needed(c)
                else 'Turn snapping off to use an edited proportional profile',
            )
            return {'CANCELLED'}
        self.records = snapshot(c)
        self.cog_frames = __import__('component_cog').frames(c, self.records) if __import__('component_cog').needed(c) else []
        seeds = [p for _, points, _, selected in self.records for i, p in enumerate(points) if i in selected]
        if not seeds:
            return {'CANCELLED'}
        self.pivot = sum(seeds, Vector()) / len(seeds)
        if c.scene.tool_settings.transform_pivot_point == 'CURSOR':
            self.pivot = c.scene.cursor.location.copy()
        if self.cog_frames:
            cog = __import__('component_cog').active_frame(c) if __import__('coordinates').orientation_kind(c) == 'LOCAL' else None
            self.pivot = cog[0] if cog else c.active_object.matrix_world.translation.copy()
        self.axes = __import__('coordinates').basis(c)
        self.orient = __import__('coordinates').orientation_kind(c)
        self.start = Vector((e.mouse_region_x, e.mouse_region_y))
        self.current = self.start.copy()
        self.buffer = ''
        self.shift_held = bool(e.shift)
        self.screen = view.location_3d_to_region_2d(c.region, c.region_data, self.pivot) or self.start.copy()
        for obj, _, weights, _ in self.records:
            FROZEN[obj.data.as_pointer()] = weights
        c.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def update(self, c):
        sc = c.scene
        mask = list(self.mask)
        uni = bool(getattr(sc, 'openxsi_scale_uni', False)) or (self.tool == 'SCALE' and self.shift_held)
        vol = bool(getattr(sc, 'openxsi_scale_vol', False)) and not uni
        if self.tool == 'SCALE' and uni:
            panel_mask = __import__('transform_panel').axes(sc, 'SCALE')
            if any(panel_mask):
                mask = list(panel_mask)
        # Plane mode: Translate drags across X/Z plane (normal = Y); Rotate rotates about plane normal (Y)
        if self.orient == 'PLANE' and self.tool == 'TRANSLATE':
            mask = [True, False, True]
        axes = [self.axes.col[i] for i in range(3) if mask[i]]
        if not axes:
            return
        numeric = None
        try:
            numeric = float(self.buffer) if self.buffer else None
        except ValueError:
            pass

        if self.tool == 'TRANSLATE':
            a = view.region_2d_to_location_3d(c.region, c.region_data, self.start, self.pivot)
            b = view.region_2d_to_location_3d(c.region, c.region_data, self.current, self.pivot)
            delta = b - a
            delta = sum((v * delta.dot(v) for v in axes), Vector())
            if len(axes) == 1 and abs(axes[0].dot(c.region_data.view_rotation @ Vector((0, 0, 1)))) > .95:
                pixel = view.region_2d_to_location_3d(c.region, c.region_data, self.start + Vector((1, 0)), self.pivot) - a
                delta = axes[0] * (self.current.y - self.start.y) * pixel.length
            if numeric is not None:
                delta = axes[0] * numeric if len(axes) == 1 else (delta.normalized() if delta.length else axes[0]) * numeric
            matrix = Matrix.Translation(delta)
            amount = self.axes.transposed() @ delta
        elif self.tool == 'ROTATE':
            a = self.start - self.screen
            b = self.current - self.screen
            angle = math.atan2(b.y, b.x) - math.atan2(a.y, a.x)
            if numeric is not None:
                angle = math.radians(numeric)
            if self.orient == 'PLANE':
                axis = self.axes.col[1].normalized()
            else:
                axis = axes[0] if len(axes) == 1 else c.region_data.view_rotation @ Vector((0, 0, 1))
            matrix = Matrix.Translation(self.pivot) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-self.pivot)
            amount = (angle, self.axes.transposed() @ axis)
        else:
            factor = (self.current - self.screen).length / max(20.0, (self.start - self.screen).length)
            if numeric is not None:
                factor = numeric
            scale_m = __import__('component_cog').scale_matrix(self.axes, mask, factor, uni=uni, vol=vol)
            matrix = Matrix.Translation(self.pivot) @ scale_m.to_4x4() @ Matrix.Translation(-self.pivot)
            amount = factor

        if self.cog_frames:
            __import__('component_cog').apply(self.cog_frames, self.tool, mask, amount, uni=uni, vol=vol)
        else:
            apply(self.records, matrix)
        c.area.tag_redraw()

    def finish(self, c, cancel=False):
        if cancel:
            apply(self.records, Matrix.Identity(4))
        elif bool(getattr(c.scene, 'openxsi_comp_relative_mode', False)):
            for obj, *_ in self.records:
                obj['openxsi_last_comp_relative'] = True
        for obj, *_ in self.records:
            FROZEN.pop(obj.data.as_pointer(), None)
        c.area.header_text_set(None)
        c.area.tag_redraw()
        return {'CANCELLED'} if cancel else {'FINISHED'}

    def modal(self, c, e):
        self.shift_held = bool(e.shift)
        if e.type in {'ESC', 'RIGHTMOUSE'} and e.value == 'PRESS':
            return self.finish(c, True)
        if (e.type in {'RET', 'NUMPAD_ENTER', 'LEFTMOUSE'} and e.value == 'PRESS') or (self.release_confirm and e.type == 'LEFTMOUSE' and e.value == 'RELEASE'):
            return self.finish(c)
        if e.type == 'MOUSEMOVE':
            self.current = Vector((e.mouse_region_x, e.mouse_region_y))
            self.update(c)
        elif e.value == 'PRESS':
            if e.type in {'X', 'Y', 'Z'}:
                self.mask = tuple(i == 'XYZ'.index(e.type) for i in range(3))
            elif e.type == 'BACK_SPACE':
                self.buffer = self.buffer[:-1]
            elif e.unicode and e.unicode in '0123456789.-':
                self.buffer += e.unicode
            self.update(c)
        tag = []
        if c.scene.tool_settings.use_proportional_edit:
            tag.append('Proportional')
        if self.tool == 'SCALE' and (getattr(c.scene, 'openxsi_scale_uni', False) or self.shift_held):
            tag.append('Uni')
        elif self.tool == 'SCALE' and getattr(c.scene, 'openxsi_scale_vol', False):
            tag.append('Vol')
        if getattr(c.scene, 'openxsi_comp_relative_mode', False):
            tag.append('Relative')
        prefix = (' '.join(tag) + ' ') if tag else ''
        c.area.header_text_set(prefix + self.tool.title() + '  ' + self.buffer + '   Enter: accept   Esc: cancel')
        return {'RUNNING_MODAL'}


def register():
    bpy.utils.register_class(Transform)


def unregister():
    FROZEN.clear()
    bpy.utils.unregister_class(Transform)
