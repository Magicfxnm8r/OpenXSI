"""Explorer scope menu based on the supplied Softimage reference."""
import bpy

GROUPS = (
    ('Application', (('Application', 'A', True), ('Preferences', '', True))),
    ('Scene', (('Scene Root', 'S', True), ('Layers', 'L', True), ('Passes', 'P', True),
               ('Environments', '', True), ('Selection', 'E', True), ('Custom', '', True))),
    ('Current', (('Current Layer', 'Y', True), ('Current Pass', 'U', True),
                 ('Curr. Envir.', '', True))),
    ('Sources/Clips', (('Sources/Clips', 'O', True), ('Animation', '', True),
                      ('Audio', '', True), ('Images', '', True), ('Materials', 'M', True))),
)
SCOPES = {label for _, entries in GROUPS for label, _, enabled in entries if enabled}
SHORTCUTS = {key: label for _, entries in GROUPS for label, key, enabled in entries if key and enabled}


def update_selection(context, session):
    from viewport_behavior import selected
    session.scope = [obj.name for obj in selected(context)]
    session.area.tag_redraw()


def activate(context, session, label):
    if label == 'Preferences':
        return bpy.ops.openxsi.preferences_ppg('INVOKE_DEFAULT', category='DISPLAY')
    if label != session.scope_label:
        session.previous_scope = session.scope_label
        session.scope_filters[session.scope_label] = session.filter
        session.filter = session.scope_filters.get(label, 'All Except Params')
        session.scope_label = label
    if label == 'Custom' and not session.custom_scope:
        from viewport_behavior import selected
        session.custom_scope = [obj.name for obj in selected(context)]
    session.expanded.add('ROOT')
    session.cursor = 'ROOT'
    session.offset = 0
    session.find = ''
    session.area.tag_redraw()
    return {'FINISHED'}


def datablocks(context, label):
    """Return the Blender data shown by a scope outside the object tree."""
    if label == 'Sources/Clips':
        return [*bpy.data.images, *bpy.data.sounds, *bpy.data.movieclips, *bpy.data.actions]
    if label == 'Layers':
        return list(context.scene.collection.children_recursive)
    if label == 'Current Layer':
        return [context.view_layer.active_layer_collection.collection]
    if label == 'Passes':
        return list(context.scene.view_layers)
    if label == 'Current Pass':
        return [context.view_layer]
    if label == 'Environments':
        return list(bpy.data.worlds)
    if label == 'Curr. Envir.':
        return [context.scene.world] if context.scene.world else []
    if label == 'Animation':
        return list(bpy.data.actions)
    if label == 'Audio':
        return list(bpy.data.sounds)
    if label == 'Images':
        return list(bpy.data.images)
    if label == 'Materials':
        return list(bpy.data.materials)
    return []


class OPENXSI_OT_explorer_scope(bpy.types.Operator):
    bl_idname = 'openxsi.explorer_scope'
    bl_label = 'Explorer Scope'
    label: bpy.props.StringProperty()
    capture: bpy.props.BoolProperty()

    def execute(self, context):
        from xsi_explorer import state
        session = state(context.area)
        if not session or self.label not in SCOPES:
            return {'CANCELLED'}
        if self.label == 'Custom' and self.capture:
            session.custom_scope = []
        return activate(context, session, self.label)


class OPENXSI_MT_explorer_scope(bpy.types.Menu):
    bl_idname = 'OPENXSI_MT_explorer_scope'
    bl_label = 'Explorer Scope'

    def draw(self, context):
        from xsi_explorer import state
        session = state(context.area)
        if not session:
            return
        for heading, entries in GROUPS:
            self.layout.box().label(text=heading)
            for label, shortcut, enabled in entries:
                row = self.layout.row()
                row.enabled = enabled
                title = label + ('    ' + shortcut if shortcut else '')
                row.operator('openxsi.explorer_scope', text=title,
                             icon='RADIOBUT_ON' if session.scope_label == label else 'BLANK1').label = label

            if heading == 'Scene':
                action = self.layout.operator('openxsi.explorer_scope', text='Set Custom from Selection')
                action.label = 'Custom'
                action.capture = True