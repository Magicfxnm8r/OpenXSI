"""Actual bounded viewport labels/points for the supported display routes."""
import bpy,json,math
from mathutils import Vector
HANDLES=[]
FLAGS={'Display/Attributes/Display/ICE Attributes':'ice','Display/Attributes/Knots':'knots','Display/Attributes/Points':'points','Display/Attributes/Unselected Clusters (except Sample)':'clusters','Display/Attributes/Unselected Tag Points':'tags','Display/Attributes/User Keywords':'keywords','Display/Attributes/Weight Points':'weights'}

def entries(c):
 """Pure scene sampling shared with the draw callback and behavior tests."""
 if not c.screen:return []
 screen=c.screen;obj=c.object;out=[]
 if screen.get('display451_keywords'):
  for item in c.visible_objects:
   text=item.get('openxsi_keywords451')
   if isinstance(text,str) and text:out.append((item.matrix_world.translation.copy(),text[:120],(1,.8,.3,1)))
 if not obj or obj.hide_get():return out
 if obj.get('display_info451'):
  import animate_expansion as a
  for row in json.loads(obj['display_info451']):
   try:out.append((obj.matrix_world.translation.copy(),row['path']+'['+str(row['index'])+'] = '+format(a.read(obj,(row['path'],row['index'])),'.3f'),(1,1,.6,1)))
   except (ValueError,TypeError,KeyError):pass
 if obj.type=='CURVE' and screen.get('display451_knots'):
  for spline in obj.data.splines:
   for i,point in enumerate(spline.bezier_points if spline.type=='BEZIER' else spline.points):out.append((obj.matrix_world@Vector(point.co[:3]),str(i),(1,.5,.1,1)))
 if obj.type!='MESH' or len(obj.data.vertices)>65536:return out
 data=obj.data;showpoints=screen.get('display451_points');showweights=screen.get('display451_weights');showtags=screen.get('display451_tags');showice=screen.get('display451_ice');group=obj.vertex_groups.active;attribute=data.attributes.get(screen.get('display451_attribute','ice_id'));tags=json.loads(obj.get('tag_points451','[]')) if showtags else []
 taggroup=obj.vertex_groups.get(screen.get('display451_tag_group','')) if showtags else None
 if taggroup:
  tags=[]
  for v in data.vertices:
   try:
    if taggroup.weight(v.index)>0:tags.append(v.index)
   except RuntimeError:pass
 clusters=[]
 if screen.get('display451_clusters'):
  for item in json.loads(data.get('openxsi_clusters','[]')):
   attr=data.attributes.get(item.get('attribute',''))
   if not attr or attr.name==data.get('openxsi_active_cluster'):continue
   if attr.domain in {'FACE','EDGE'}:
    elements=data.polygons if attr.domain=='FACE' else data.edges
    for element,value in zip(elements,attr.data):
     if value.value and not element.select:
      point=sum((data.vertices[i].co for i in element.vertices),Vector())/len(element.vertices);out.append((obj.matrix_world@point,item.get('name',attr.name),(.8,.6,1,1)))
    continue
   if attr.domain!='POINT':continue
   clusters.append((item.get('name',attr.name),attr))
 for v in data.vertices:
  point=obj.matrix_world@v.co;labels=[];color=(.5,.8,1,1)
  if showpoints:labels.append(str(v.index))
  if showweights and group:
   try:weight=group.weight(v.index)
   except RuntimeError:weight=0.
   labels.append(format(weight,'.3f'));color=(weight,.2,1-weight,1)
  if showtags and v.index in tags and not v.select:labels.append('tag')
  if showice and attribute and attribute.domain=='POINT':
   value=attribute.data[v.index]
   if attribute.data_type in {'FLOAT','INT','BOOLEAN'}:labels.append(str(value.value))
   elif attribute.data_type=='FLOAT_VECTOR':labels.append(','.join(format(n,'.2f') for n in value.vector))
  for name,attr in clusters:
   if attr.data[v.index].value and not v.select:labels.append(name)
  if labels:out.append((point,' / '.join(labels),color))
 return out[:4096]

def draw():
 try:
  c=bpy.context
  if not c.area or c.area.type!='VIEW_3D' or not c.region_data:return
  from bpy_extras.view3d_utils import location_3d_to_region_2d
  import blf
  blf.size(0,11)
  for point,text,color in entries(c):
   co=location_3d_to_region_2d(c.region,c.region_data,point)
   if co is not None:blf.color(0,*color);blf.position(0,co.x+4,co.y+4,0);blf.draw(0,text)
 except (ValueError,ReferenceError,RuntimeError,KeyError):pass

def operate(c,path,op):
 if not c.screen:raise ValueError('This display command needs a desktop viewport')
 if path in FLAGS:
  key='display451_'+FLAGS[path];c.screen[key]=not c.screen.get(key,False)
  if FLAGS[path]=='tags':c.screen['display451_tag_group']=op.group
  if FLAGS[path]=='ice':c.screen['display451_attribute']=op.attribute_name
  if FLAGS[path]=='keywords' and op.keywords:
   if not c.object or c.object.library or c.object.override_library:raise ValueError('Choose an editable object for keyword text')
   c.object['openxsi_keywords451']=op.keywords
 elif path in {'Display/Hide Texture Supports','Display/Show Texture Supports','Display/Objects/Texture Controls'}:
  supports=[o for o in c.scene.objects if (o.get('openxsi_texture_support') or o.get('openxsi_imported_texture_support')) and not o.library and not o.override_library]
  if not supports:raise ValueError('No managed texture supports in this scene')
  hide=path=='Display/Hide Texture Supports' or path.endswith('Texture Controls') and not all(o.hide_get() for o in supports)
  for obj in supports:obj.hide_set(hide)
 elif path=='Display/Unhide All Polygon Clusters':
  for obj in c.scene.objects:
   if obj.type!='MESH' or obj.library or obj.override_library or obj.data.library or obj.data.users!=1:continue
   if obj.mode!='OBJECT':raise ValueError('Use Object mode to unhide polygon cluster members')
   attrs=[obj.data.attributes.get(row.get('attribute','')) for row in json.loads(obj.data.get('openxsi_clusters','[]')) if row.get('domain')=='FACE']
   for attr in attrs:
    if attr and attr.domain=='FACE':
     for poly,value in zip(obj.data.polygons,attr.data):
      if value.value:poly.hide=False
 else:raise ValueError('Unknown display route')
 for area in c.screen.areas:area.tag_redraw()
 return entries(c)

def register():
 if not HANDLES:HANDLES.append(bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL'))
def unregister():
 for handle in HANDLES:bpy.types.SpaceView3D.draw_handler_remove(handle,'WINDOW')
 HANDLES.clear()

