"""Actual Blender receiver linking and light shader data behind Explorer rows."""
import bpy
GEOMETRY={'MESH','CURVE','SURFACE','FONT','META','VOLUME','POINTCLOUD'}
def initialize_default(obj):
    light=obj.data;light.use_nodes=True
    for n in light.node_tree.nodes:
        if n.type=='EMISSION':n.name='soft_light';n.label='soft_light'
def receivers(obj,scene):
    col=obj.light_linking.receiver_collection
    return list(col.all_objects) if col else [o for o in scene.objects if o.type in GEOMETRY]
def inspect(c,obj,section,node_name=''):
    if section!='Associated Models' and __import__('light_parameters').editable(obj):
        import primitive_canvas as ui
        __import__('light_parameters').adopt(obj);w=ui.open_editor(c,obj);ui.ACTIVE[w.as_pointer()].tab='Shader General';ui.resize(ui.ACTIVE[w.as_pointer()]);return
    window=c.window;area=c.area;name=obj.name
    def open_properties():
        try:
            with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',object_name=name,section=section,node_name=node_name)
        except (ReferenceError,RuntimeError):pass
        return None
    bpy.app.timers.register(open_properties,first_interval=.01)
class SetReceivers(bpy.types.Operator):
    bl_idname='openxsi.light_receivers';bl_label='Associated Models';bl_options={'REGISTER','UNDO'}
    object_name:bpy.props.StringProperty()
    clear:bpy.props.BoolProperty(default=False)
    def execute(self,c):
        obj=c.scene.objects.get(self.object_name)
        if not obj or obj.type!='LIGHT' or obj.library:self.report({'WARNING'},'Choose an editable local light');return {'CANCELLED'}
        if self.clear:obj.light_linking.receiver_collection=None;return {'FINISHED'}
        selected=[o for o in c.selected_objects if o.type in GEOMETRY]
        if not selected:self.report({'WARNING'},'Select geometry to receive this light');return {'CANCELLED'}
        col=bpy.data.collections.new(obj.name+'_Receivers')
        for o in selected:col.objects.link(o)
        obj.light_linking.receiver_collection=col
        return {'FINISHED'}
def draw(c,op,layout,obj):
    layout.enabled=not bool(obj.library or obj.data.library)
    if op.section=='Associated Models':
        layout.prop(obj.light_linking,'receiver_collection',text='Receiver Collection')
        if obj.light_linking.receiver_collection is None:layout.label(text='All scene geometry (default)')
        for model in receivers(obj,c.scene):layout.label(text=model.name,icon='OBJECT_DATA')
        layout.operator('openxsi.light_receivers',text='Use Selected Geometry').object_name=obj.name
        button=layout.operator('openxsi.light_receivers',text='Affect All Geometry');button.object_name=obj.name;button.clear=True
    else:
        light=obj.data;layout.prop(light,'use_nodes',text='Use Light Nodes')
        for key in ['type','color','energy']:
            layout.prop(light,key)
        if light.use_nodes and light.node_tree:
            node=light.node_tree.nodes.get(op.node_name)
            nodes=[node] if node else [n for n in light.node_tree.nodes if n.type not in {'OUTPUT_LIGHT','FRAME','REROUTE'}]
            for n in nodes:
                box=layout.box();box.prop(n,'name',text='Shader')
                for inp in n.inputs:
                    if hasattr(inp,'default_value') and inp.enabled:
                        row=box.row();row.enabled=not inp.is_linked;row.prop(inp,'default_value',text=inp.name)
def register():bpy.utils.register_class(SetReceivers)
def unregister():bpy.utils.unregister_class(SetReceivers)
