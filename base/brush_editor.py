"""Editor for the actual current Blender paint brush, including its falloff curve."""
import bpy
MAPPINGS={'Property/Map Paint Tools/Brush Properties...':('openxsi.brush_properties',{})}
def settings(c):
 return c.tool_settings.weight_paint if c.mode=='PAINT_WEIGHT' else c.tool_settings.vertex_paint if c.mode=='PAINT_VERTEX' else c.tool_settings.sculpt if c.mode=='SCULPT' else None
class Brush(bpy.types.Operator):
 bl_idname='openxsi.brush_properties';bl_label='Brush Properties'
 def invoke(self,c,event):
  if not c.active_object or c.active_object.type!='MESH' or c.active_object.library or c.active_object.data.library:return {'CANCELLED'}
  if c.mode=='OBJECT':
   if not c.active_object.vertex_groups.active:c.active_object.vertex_groups.new(name='Weight_Map')
   bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
  if c.area and c.area.type=='VIEW_3D':c.space_data.shading.type='SOLID'
  paint=settings(c)
  if not paint:self.report({'WARNING'},'Choose weight paint, vertex paint or sculpt mode');return {'CANCELLED'}
  if not paint.brush:
   mode={'PAINT_WEIGHT':'mesh_weight','PAINT_VERTEX':'mesh_vertex','SCULPT':'mesh_sculpt'}[c.mode]
   name={'mesh_weight':'Paint','mesh_vertex':'Paint Soft','mesh_sculpt':'Draw'}[mode]
   result=bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS',relative_asset_identifier='brushes/essentials_brushes-'+mode+'.blend/Brush/'+name)
   if 'FINISHED' not in result or not paint.brush:self.report({'WARNING'},'Activate a paint brush from the Asset Shelf');return {'CANCELLED'}
  return c.window_manager.invoke_popup(self,width=350)
 def execute(self,c):return {'FINISHED'}
 def draw(self,c):
  p=settings(c);b=p.brush if p else None
  if not b:self.layout.label(text='No active paint brush');return
  l=self.layout;l.prop(b,'name',text='Brush')
  unified=getattr(p,'unified_paint_settings',getattr(c.tool_settings,'unified_paint_settings',None))
  for prop in ['size','strength']+(['weight'] if c.mode=='PAINT_WEIGHT' else []):
   flag='use_unified_'+prop
   target=unified if getattr(unified,flag,False) else b
   if hasattr(target,prop):l.prop(target,prop)
   if hasattr(unified,flag):l.prop(unified,flag,text='Unified '+prop.title())
  for prop in ['blend','use_pressure_size','use_pressure_strength']+(['color'] if c.mode=='PAINT_VERTEX' else []):
   use_unified=getattr(unified,'use_unified_'+prop.removeprefix('use_pressure_'),False) if prop.startswith('use_pressure_') else getattr(unified,'use_unified_color',False) if prop=='color' else False
   target=unified if use_unified and hasattr(unified,prop) else b
   if hasattr(target,prop):l.prop(target,prop)
  if hasattr(b,'curve_distance_falloff_preset'):l.prop(b,'curve_distance_falloff_preset',text='Falloff')
  curve='curve_distance_falloff' if hasattr(b,'curve_distance_falloff') else 'curve'
  if hasattr(b,curve):l.template_curve_mapping(b,curve,brush=True)
def register():bpy.utils.register_class(Brush)
def unregister():bpy.utils.unregister_class(Brush)
