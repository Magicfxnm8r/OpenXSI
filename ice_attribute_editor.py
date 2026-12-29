"""ICE attribute browser and scene-data editing commands."""
import bpy

SYSTEM = {
    'position': 'System Writable', 'id': 'System Writable',
    'sharp_edge': 'System Writable', 'sharp_face': 'System Writable',
    'material_index': 'System Writable',
    '.edge_verts': 'System Readonly', '.corner_vert': 'System Readonly',
    '.corner_edge': 'System Readonly',
}
TYPES = (
    ('FLOAT', 'Scalar', ''), ('INT', 'Integer', ''), ('BOOLEAN', 'Boolean', ''),
    ('FLOAT_VECTOR', '3D Vector', ''), ('FLOAT_COLOR', 'Color', ''),
    ('QUATERNION', 'Rotation', ''),
)
DOMAINS = (('POINT', 'Per Point', ''), ('EDGE', 'Per Edge', ''), ('FACE', 'Per Polygon', ''),
           ('CORNER', 'Per Polygon Node', ''), ('CURVE', 'Per Curve', ''))


def owner(context):
    objects = context.selected_objects
    return objects[0] if len(objects) == 1 else None


def catalog(context, obj):
    if not hasattr(obj.data, 'attributes'):
        obj = next((candidate for candidate in context.scene.objects
                    if candidate.get('openxsi_native_ice_owner') == obj.name
                    and hasattr(candidate.data, 'attributes')), obj)
    original = getattr(obj.data, 'attributes', None)
    evaluated = getattr(obj.evaluated_get(context.evaluated_depsgraph_get()).data, 'attributes', None)
    rows = {}
    for collection, static in ((evaluated, False), (original, True)):
        if collection is None:
            continue
        for attr in collection:
            category = SYSTEM.get(attr.name)
            if category is None:
                category = ('System Readonly' if attr.is_required or attr.name.startswith('.') else
                            'Custom Static' if static else 'Custom Dynamic')
            rows[attr.name] = (category, attr.data_type, attr.domain)
    return sorted(rows.items(), key=lambda row: row[0].casefold())


class ICEAttributeRow(bpy.types.PropertyGroup):
    category: bpy.props.StringProperty()
    data_type: bpy.props.StringProperty()
    domain: bpy.props.StringProperty()


class ICEAttributeState(bpy.types.PropertyGroup):
    rows: bpy.props.CollectionProperty(type=ICEAttributeRow)
    index: bpy.props.IntProperty()
    owner_id: bpy.props.StringProperty(options={'SKIP_SAVE'})
    filter: bpy.props.EnumProperty(items=(
        ('ALL', 'All Attributes', ''), ('HIDDEN', 'Hidden Attributes', ''),
        ('SYSTEM', 'System Attributes', ''), ('CUSTOM', 'Custom Attributes', ''),
    ), default='ALL')


def refresh(context):
    state = context.window_manager.openxsi_ice_attributes
    current = state.rows[state.index].name if 0 <= state.index < len(state.rows) else ''
    state.rows.clear()
    obj = owner(context)
    state.owner_id = str(obj.session_uid) if obj else ''
    if obj:
        for name, (category, data_type, domain) in catalog(context, obj):
            row = state.rows.add()
            row.name, row.category, row.data_type, row.domain = name, category, data_type, domain
    state.index = max(0, state.rows.find(current))
    return state


class OPENXSI_UL_ice_attributes(bpy.types.UIList):
    def filter_items(self, context, data, property_name):
        flag = self.bitflag_filter_item
        mode = data.filter
        flags = []
        for item in getattr(data, property_name):
            visible = (mode == 'ALL' or (mode == 'HIDDEN' and item.name.startswith('__'))
                       or item.category.upper().startswith(mode))
            flags.append(flag if visible else 0)
        return flags, []

    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        row = layout.row(align=True)
        row.label(text=item.name)
        row.label(text=item.category)
        row.label(text=dict((value, label) for value, label, _ in TYPES).get(item.data_type, item.data_type))
        row.label(text=dict((value, label) for value, label, _ in DOMAINS).get(item.domain, item.domain))
        row.label(text='Single')


def known_reference(obj, name):
    pending = [modifier.node_group for modifier in obj.modifiers if modifier.type == 'NODES' and modifier.node_group]
    checked = set()
    while pending:
        tree = pending.pop()
        if tree in checked:
            continue
        checked.add(tree)
        for node in tree.nodes:
            socket = node.inputs.get('Name')
            if socket and socket.type == 'STRING' and not socket.is_linked and socket.default_value == name:
                return True
            if node.type == 'GROUP' and node.node_tree:
                pending.append(node.node_tree)
    return False


class OPENXSI_OT_ice_attribute_update(bpy.types.Operator):
    bl_idname = 'openxsi.ice_attribute_update'
    bl_label = 'Update Attributes'

    def execute(self, context):
        refresh(context)
        return {'FINISHED'}


class OPENXSI_OT_ice_attribute_change(bpy.types.Operator):
    bl_idname = 'openxsi.ice_attribute_change'
    bl_label = 'Edit ICE Attribute'

    action: bpy.props.EnumProperty(items=tuple((name, name.title(), '') for name in ('ADD', 'RENAME', 'DELETE', 'CONVERT')))
    attribute: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    attribute_name: bpy.props.StringProperty(name='Name', default='Attribute')
    data_type: bpy.props.EnumProperty(name='Data Type', items=TYPES)
    domain: bpy.props.EnumProperty(name='Context', items=DOMAINS)

    def invoke(self, context, event):
        if self.action == 'RENAME':
            self.attribute_name = self.attribute
        if self.action == 'CONVERT':
            obj = owner(context)
            attr = obj.data.attributes.get(self.attribute) if obj and obj.type == 'MESH' else None
            if attr is None:
                return {'CANCELLED'}
            if attr.data_type in {item[0] for item in TYPES}:
                self.data_type = attr.data_type
            if attr.domain in {item[0] for item in DOMAINS}:
                self.domain = attr.domain
        if self.action == 'DELETE':
            return context.window_manager.invoke_confirm(self, event, title=f'Delete {self.attribute}?')
        return __import__('generic_ppg').open_operator_ppg(context, self, width=380)

    def draw(self, context):
        if self.action != 'CONVERT':
            self.layout.prop(self, 'attribute_name')
        if self.action in {'ADD', 'CONVERT'}:
            self.layout.prop(self, 'data_type')
            self.layout.prop(self, 'domain')

    def execute(self, context):
        obj = owner(context)
        data = obj.data if obj else None
        attributes = getattr(data, 'attributes', None)
        if attributes is None or not obj.is_editable or not data.is_editable:
            self.report({'WARNING'}, 'Select one object with editable geometry')
            return {'CANCELLED'}
        copied = None
        try:
            attr = None
            if self.action != 'ADD':
                attr = attributes.get(self.attribute)
                if attr is None or attr.is_required or attr.name in SYSTEM or attr.name.startswith('.'):
                    raise ValueError('Choose a custom static attribute')
                if known_reference(obj, attr.name):
                    raise ValueError('This attribute is referenced by a Geometry Nodes tree')
            name = self.attribute_name.strip()
            if self.action in {'ADD', 'RENAME'}:
                if self.action == 'RENAME' and name == self.attribute:
                    return {'CANCELLED'}
                if not name or name in attributes or name in SYSTEM:
                    raise ValueError('Enter a new, unique attribute name')
            if self.action == 'CONVERT' and (obj.type != 'MESH' or obj.mode != 'OBJECT'):
                raise ValueError('Changing type or context requires a mesh in Object mode')
            if data.users > 1:
                copied = data.copy()
                obj.data = copied
                attributes = copied.attributes
                attr = attributes.get(self.attribute)
            if self.action == 'DELETE':
                attributes.remove(attr)
            elif self.action == 'RENAME':
                attr.name = name
            elif self.action == 'CONVERT':
                attributes.active = attr
                if bpy.ops.geometry.attribute_convert('EXEC_DEFAULT', False, mode='GENERIC',
                                                      data_type=self.data_type, domain=self.domain) != {'FINISHED'}:
                    raise ValueError('Blender could not convert the attribute')
            else:
                attributes.new(name, self.data_type, self.domain)
        except (RuntimeError, TypeError, ValueError) as error:
            if copied is not None:
                obj.data = data
                bpy.data.batch_remove(ids=(copied,))
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        from ice_native_canvas import push_canvas_undo

        push_canvas_undo(f'{self.action.title()} ICE Attribute')
        refresh(context)
        return {'FINISHED'}


class OPENXSI_OT_ice_attributes(bpy.types.Operator):
    bl_idname = 'openxsi.ice_attributes'
    bl_label = 'ICE Attribute Editor'

    def invoke(self, context, _event):
        refresh(context)
        return context.window_manager.invoke_popup(self, width=660)

    def execute(self, _context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        state = context.window_manager.openxsi_ice_attributes
        obj = owner(context)
        toolbar = layout.row(align=True)
        toolbar.prop(state, 'filter', text='')
        toolbar.operator('openxsi.ice_attribute_update', text='Update', icon='FILE_REFRESH')
        toolbar.operator('openxsi.ice_attribute_show_tree', text='Show ICE Tree', icon='NODETREE')
        if obj is None or str(obj.session_uid) != state.owner_id:
            layout.label(text='Select one object and click Update', icon='INFO')
            return
        layout.label(text=obj.name)
        actions = layout.row(align=True)
        actions.operator_context = 'INVOKE_DEFAULT'
        actions.enabled = getattr(obj.data, 'attributes', None) is not None
        actions.operator('openxsi.ice_attribute_change', text='Add', icon='ADD').action = 'ADD'
        item = state.rows[state.index] if 0 <= state.index < len(state.rows) else None
        editing = actions.row(align=True)
        editing.enabled = bool(item and item.category == 'Custom Static')
        for action, icon in (('RENAME', 'GREASEPENCIL'), ('DELETE', 'REMOVE')):
            button = editing.operator('openxsi.ice_attribute_change', text=action.title(), icon=icon)
            button.action, button.attribute = action, item.name if item else ''
        convert = editing.row(align=True)
        convert.enabled = obj.type == 'MESH' and obj.mode == 'OBJECT'
        button = convert.operator('openxsi.ice_attribute_change', text='Type / Context')
        button.action, button.attribute = 'CONVERT', item.name if item else ''
        header = layout.row(align=True)
        for title in ('Name', 'Category', 'Data Type', 'Context', 'Structure'):
            header.label(text=title)
        layout.template_list('OPENXSI_UL_ice_attributes', '', state, 'rows', state, 'index', rows=12)


class OPENXSI_OT_ice_attribute_show_tree(bpy.types.Operator):
    bl_idname = 'openxsi.ice_attribute_show_tree'
    bl_label = 'Show ICE Tree for Selected Object'

    def execute(self, context):
        import ice_tree

        if owner(context) is None:
            return {'CANCELLED'}
        if ice_tree.active(context):
            context.area.tag_redraw()
            return {'FINISHED'}
        return ice_tree.open_floating(context)


def register():
    for cls in (ICEAttributeRow, ICEAttributeState, OPENXSI_UL_ice_attributes, OPENXSI_OT_ice_attributes,
                OPENXSI_OT_ice_attribute_update, OPENXSI_OT_ice_attribute_change,
                OPENXSI_OT_ice_attribute_show_tree):
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.openxsi_ice_attributes = bpy.props.PointerProperty(type=ICEAttributeState, options={'SKIP_SAVE'})
    from menu_system import COMMANDS

    COMMANDS['View/ICE/ICE Attribute Editor'] = ('openxsi.ice_attributes', {})
