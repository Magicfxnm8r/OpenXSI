"""Live texture support/projection relationships and four-corner contour maps."""
import bpy,json,math
from mathutils import Vector,Matrix
import texture_projection as tp
ROOT='Property/Texture Projection/'
MAPPINGS={ROOT+k:('openxsi.projection_link',{'action':v}) for k,v in [('Connect to Projection','PROJECTION'),('Connect to Support','SUPPORT'),('Constrain Support to Bounding Box','BOUNDS')]}
MAPPINGS[ROOT+'Contour Stretch UVs']=('openxsi.contour_stretch',{})
BUSY=False;ERRORS={};CONTOUR_CACHE={}

def editable(o):return o and o.type=='MESH' and o.mode!='EDIT' and not o.library and not o.data.library and o.data.users==1
class Link(bpy.types.PropertyGroup):
 source:bpy.props.PointerProperty(type=bpy.types.Object)
 source_layer:bpy.props.StringProperty()
 support:bpy.props.PointerProperty(type=bpy.types.Object)
 layer:bpy.props.StringProperty()
 mode:bpy.props.EnumProperty(items=[(m,m,'') for m in tp.MODES],default='Planar XY')
 offset:bpy.props.FloatVectorProperty(size=2,default=(0,0))
 scale:bpy.props.FloatVectorProperty(size=2,default=(1,1))
 rotation:bpy.props.FloatProperty(subtype='ANGLE')
 enabled:bpy.props.BoolProperty(default=True)

def fit(support,target):
 parent= support.parent.matrix_world@support.matrix_parent_inverse if support.parent else Matrix.Identity(4)
 if abs(parent.determinant())<1e-12:raise ValueError('Support parent has zero scale')
 inv=parent.inverted()
 vertices=__import__('control_objects').output_positions(target) if target.type=='MESH' else [Vector(v) for v in target.bound_box]
 points=[inv@target.matrix_world@Vector(v) for v in vertices]
 if not points:raise ValueError('Bounding-box target is empty')
 lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
 location=(lo+hi)*.5;span=Vector(tuple(max(1e-4,hi[i]-lo[i]) for i in range(3)));scale=span.copy()
 if 'openxsi_projection_native_bounds' in support:
  scale=Vector((1,1,1));bounds=(-span.x/2,-span.z/2,-span.y/2,span.x/2,span.z/2,span.y/2)
  if tuple(support['openxsi_projection_native_bounds'])!=bounds:support['openxsi_projection_native_bounds']=bounds
  support.empty_display_size=max(span)/2
 if (support.location-location).length>1e-7:support.location=location
 if Vector(support.rotation_euler).length>1e-7:support.rotation_euler=(0,0,0)
 if (support.scale-scale).length>1e-7:support.scale=scale

def support_for(c,obj,local=False):
 support=bpy.data.objects.new('Texture_Support',None);c.scene.collection.objects.link(support);support.empty_display_type='CUBE';support.empty_display_size=.5;support['openxsi_texture_support']=True;support['openxsi_projection_mode']='Planar XY';
 if local:support.parent=obj;support.matrix_parent_inverse.identity();support['openxsi_projection_native_bounds']=(-.5,-.5,-.5,.5,.5,.5)
 fit(support,obj);c.view_layer.update();return support

def resolve(link,seen=None):
 seen=set() if seen is None else seen
 key=(link.id_data.as_pointer(),link.layer)
 if key in seen:raise ValueError('Projection dependency cycle')
 seen.add(key)
 transform=Matrix.Translation((link.offset[0],link.offset[1],0))@Matrix.Rotation(link.rotation,4,'Z')@Matrix.Diagonal((link.scale[0],link.scale[1],1,1))
 if link.source:
  parent=next((v for v in link.source.openxsi_projection_links if v.layer==link.source_layer),None)
  if not parent:raise ValueError('Source projection was removed')
  support,mode,prior=resolve(parent,seen);return support,mode,transform@prior
 if not link.support:raise ValueError('Texture support was removed')
 mode=link.support.get('openxsi_projection_mode',link.mode)
 if mode not in tp.MODES:raise ValueError('Unsupported support projection type')
 return link.support,mode,transform

def update_link(obj,link):
 if not editable(obj) or not link.enabled:return
 if link.layer not in obj.data.uv_layers:raise ValueError('Connected UV layer was removed')
 support,mode,transform=resolve(link)
 if abs(support.matrix_world.determinant())<1e-12:raise ValueError('Support has a zero scale')
 inv=support.matrix_world.inverted()@obj.matrix_world
 points=[]
 for co in __import__('control_objects').output_positions(obj):
  p=inv@co;points.append((p.x,p.z,-p.y))
 faces=[list(p.vertices) for p in obj.data.polygons]
 raw=support.get('openxsi_projection_native_bounds',(-.5,-.5,-.5,.5,.5,.5));coords=tp.coordinates(points,faces,mode,bounds=(raw[:3],raw[3:]))
 values=[transform@Vector((co[0],co[1],co[2],1)) for co in coords]
 layer=obj.data.uv_layers[link.layer]
 for item,value in zip(layer.data,values):
  if (item.uv-Vector(value[:2])).length>1e-7:item.uv=value[:2]

class Connect(bpy.types.Operator):
 bl_idname='openxsi.projection_link';bl_label='Texture Projection Connection';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(x,x,'') for x in ['SUPPORT','PROJECTION','BOUNDS']])
 source:bpy.props.StringProperty(name='Support / Source Object')
 source_layer:bpy.props.StringProperty(name='Source Projection')
 name:bpy.props.StringProperty(default='Texture_Projection',name='Projection Name')
 def invoke(self,c,event):
  if c.active_object:self.source=c.active_object.name
  return c.window_manager.invoke_props_dialog(self,width=380)
 def draw(self,c):
  l=self.layout;l.prop_search(self,'source',c.scene,'objects')
  obj=c.scene.objects.get(self.source)
  if self.action=='PROJECTION' and obj and obj.type=='MESH':l.prop_search(self,'source_layer',obj.data,'uv_layers')
  if self.action!='BOUNDS':l.prop(self,'name')
  l.label(text='Other selected meshes receive the connection')
 def execute(self,c):
  source=c.scene.objects.get(self.source);targets=[o for o in c.selected_objects if o!=source and editable(o)]
  if not source or not targets:self.report({'WARNING'},'Choose a source and select other single-user editable meshes');return {'CANCELLED'}
  if self.action=='BOUNDS':
   if source.type!='EMPTY' or source.get('openxsi_camera_role') or source.get('openxsi_control') or len(targets)!=1:self.report({'WARNING'},'Choose a support Empty and one target mesh');return {'CANCELLED'}
   source.openxsi_bbox_target=targets[0];source['openxsi_texture_support']=True;fit(source,targets[0]);return {'FINISHED'}
  if any(len(o.data.uv_layers)>=8 for o in targets):self.report({'WARNING'},'UV layer limit reached');return {'CANCELLED'}
  support=source;parent=None
  if self.action=='PROJECTION':
   if not editable(source) or not source.data.uv_layers:self.report({'WARNING'},'Choose an editable mesh with a projection');return {'CANCELLED'}
   name=self.source_layer or source.data.uv_layers.active.name
   parent=next((v for v in source.openxsi_projection_links if v.layer==name),None)
   if not parent:
    records=json.loads(source.get('openxsi_texture_projections','{}'));mode=records.get(name,{}).get('mode','')
    if mode not in tp.MODES:self.report({'WARNING'},'Choose a native-derived supported projection');return {'CANCELLED'}
    support=support_for(c,source,local=True);support['openxsi_projection_mode']=mode;support.openxsi_support_mode=mode
    parent=source.openxsi_projection_links.add();parent.layer=name;parent.support=support;parent.mode=mode
   resolve(parent)
  elif source.type!='EMPTY' or source.get('openxsi_camera_role') or source.get('openxsi_control'):self.report({'WARNING'},'Choose a texture-support Empty');return {'CANCELLED'}
  try:
   resolved,mode,transform=resolve(parent) if parent else (support,support.get('openxsi_projection_mode','Planar XY'),Matrix.Identity(4))
   if mode not in tp.MODES or abs(resolved.matrix_world.determinant())<1e-12:raise ValueError('Support projection or transform is invalid')
   if any(not math.isfinite(x) for o in targets for v in o.data.vertices for x in v.co):raise ValueError('Target geometry must be finite')
  except ValueError as ex:self.report({'WARNING'},str(ex));return {'CANCELLED'}
  support['openxsi_texture_support']=True
  for obj in targets:
   layer=obj.data.uv_layers.new(name=self.name);link=obj.openxsi_projection_links.add();link.layer=layer.name;obj.data.uv_layers.active_index=next(i for i,v in enumerate(obj.data.uv_layers) if v.name==layer.name)
   if parent:link.source=source;link.source_layer=parent.layer
   else:link.support=support;link.mode=support.get('openxsi_projection_mode','Planar XY')
   update_link(obj,link)
  return {'FINISHED'}

def contour(mesh,faces,corners=None,positions=None):
 positions=positions if positions is not None else [v.co for v in mesh.vertices]
 faces=[mesh.polygons[i] for i in faces];edges={};neighbors={}
 for face in faces:
  ids=list(face.vertices)
  for a,b in zip(ids,ids[1:]+ids[:1]):
   key=tuple(sorted((a,b)));edges[key]=edges.get(key,0)+1;neighbors.setdefault(a,set()).add(b);neighbors.setdefault(b,set()).add(a)
 boundary={}
 for (a,b),count in edges.items():
  if count==1:boundary.setdefault(a,[]).append(b);boundary.setdefault(b,[]).append(a)
 if not boundary or any(len(v)!=2 for v in boundary.values()):raise ValueError('Contour must be one manifold boundary')
 order=[min(boundary)];prev=None
 while True:
  cur=order[-1];nxt=next(v for v in boundary[cur] if v!=prev)
  if nxt==order[0]:break
  if nxt in order:raise ValueError('Invalid boundary')
  order.append(nxt);prev=cur
 if len(order)!=len(boundary):raise ValueError('Holes and multiple islands are not supported')
 if corners is None:
  scores=[]
  for i,v in enumerate(order):
   a=(positions[order[i-1]]-positions[v]).normalized();b=(positions[order[(i+1)%len(order)]]-positions[v]).normalized();scores.append((a.dot(b),v))
  corners=sorted([v for _,v in sorted(scores,reverse=True)[:4]],key=order.index)
 if len(set(corners))!=4 or any(v not in boundary for v in corners):raise ValueError('Pick four distinct boundary corners')
 start=order.index(corners[0]);order=order[start:]+order[:start]
 if order.index(corners[1])>order.index(corners[3]):order=[order[0]]+list(reversed(order[1:]))
 indices=[order.index(v) for v in corners]
 if indices!=sorted(indices):raise ValueError('List corners in boundary order')
 uv={};square=[Vector((0,0)),Vector((1,0)),Vector((1,1)),Vector((0,1)),Vector((0,0))]
 for side in range(4):
  start=indices[side];end=indices[side+1] if side<3 else len(order);chain=order[start:end+1] if side<3 else order[start:]+[order[0]]
  lengths=[0.]
  for a,b in zip(chain,chain[1:]):lengths.append(lengths[-1]+(positions[a]-positions[b]).length)
  if lengths[-1]<1e-10:raise ValueError('Contour side has zero length')
  for v,d in zip(chain,lengths):uv[v]=square[side].lerp(square[side+1],d/lengths[-1])
 inside=[i for i in neighbors if i not in uv]
 if len(inside)>2500:raise ValueError('Contour patch exceeds 2500 interior vertices')
 if inside:
  import numpy as np
  lookup={v:i for i,v in enumerate(inside)};A=np.eye(len(inside));b=np.zeros((len(inside),2))
  for v,i in lookup.items():
   weight=1/len(neighbors[v])
   for n in neighbors[v]:
    if n in lookup:A[i,lookup[n]]-=weight
    else:b[i]+=np.array(uv[n])*weight
  solution=np.linalg.solve(A,b)
  for v,i in lookup.items():uv[v]=Vector(solution[i])
 return uv,[order[i] for i in indices]

class Contour(bpy.types.Operator):
 bl_idname='openxsi.contour_stretch';bl_label='Contour Stretch UVs';bl_options={'REGISTER','UNDO'}
 corners:bpy.props.StringProperty(name='Boundary Corner Indices',description='Four comma-separated vertex indices; blank detects corners')
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=380)
 def draw(self,c):self.layout.prop(self,'corners');self.layout.label(text='Selected polygon patch → four-sided UV square')
 def execute(self,c):
  editing=c.mode=='EDIT_MESH'
  if editing:bpy.ops.object.mode_set(mode='OBJECT')
  try:return self.apply(c)
  finally:
   if editing and c.active_object and c.active_object.type=='MESH':bpy.ops.object.mode_set(mode='EDIT')
 def apply(self,c):
  obj=c.active_object
  if c.mode!='OBJECT' or not editable(obj) or len(obj.data.uv_layers)>=8:self.report({'WARNING'},'Select a single-user mesh in Object mode with room for a UV layer');return {'CANCELLED'}
  faces=[p.index for p in obj.data.polygons if p.select] or list(range(len(obj.data.polygons)))
  try:values,corners=contour(obj.data,faces,[int(x.strip()) for x in self.corners.split(',')] if self.corners.strip() else None,__import__('control_objects').output_positions(obj))
  except (ValueError,KeyError,RuntimeError) as ex:self.report({'WARNING'},str(ex));return {'CANCELLED'}
  old=obj.data.uv_layers.active;prior=[tuple(x.uv) for x in old.data] if old else None;layer=obj.data.uv_layers.new(name='Contour_Stretch')
  if prior:
   for v,p in zip(layer.data,prior):v.uv=p
  for index in faces:
   for i in obj.data.polygons[index].loop_indices:layer.data[i].uv=values[obj.data.loops[i].vertex_index]
  obj.data.uv_layers.active_index=next(i for i,v in enumerate(obj.data.uv_layers) if v.name==layer.name)
  obj['openxsi_contour']=json.dumps(dict(layer=layer.name,faces=faces,corners=corners,topology=[list(p.vertices) for p in obj.data.polygons]))
  obj['openxsi_contour_live']=True
  return {'FINISHED'}

@bpy.app.handlers.persistent
def sync(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for obj in list(bpy.data.objects):
   try:
    if obj.openxsi_bbox_target:
     fit(obj,obj.openxsi_bbox_target)
    for link in obj.openxsi_projection_links:update_link(obj,link)
    if obj.get('openxsi_contour') and obj.get('openxsi_contour_live',True) and editable(obj):
     record=json.loads(obj['openxsi_contour'])
     if record['topology']!=[list(p.vertices) for p in obj.data.polygons]:raise ValueError('Contour topology changed; last UV values preserved')
     if record['layer'] not in obj.data.uv_layers:continue
     positions=__import__('control_objects').output_positions(obj);signature=(obj['openxsi_contour'],tuple(tuple(v) for v in positions))
     if CONTOUR_CACHE.get(obj.as_pointer())==signature:continue
     values,_corners=contour(obj.data,record['faces'],record['corners'],positions);layer=obj.data.uv_layers[record['layer']]
     for index in record['faces']:
      for i in obj.data.polygons[index].loop_indices:
       value=values[obj.data.loops[i].vertex_index]
       if (layer.data[i].uv-value).length>1e-7:layer.data[i].uv=value
     CONTOUR_CACHE[obj.as_pointer()]=signature
    ERRORS.pop(obj.name,None)
   except (ValueError,RuntimeError,ReferenceError,KeyError) as ex:ERRORS[obj.name]=str(ex)
 finally:BUSY=False

def mode_changed(self,c):
 self['openxsi_projection_mode']=self.openxsi_support_mode;self.update_tag()
class Panel(bpy.types.Panel):
 bl_label='Texture Projection Connections';bl_idname='OPENXSI_PT_projection_connections';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object is not None and (c.active_object.type=='MESH' or c.active_object.get('openxsi_texture_support'))
 def draw(self,c):
  obj=c.active_object;l=self.layout
  if obj.get('openxsi_texture_support'):
   l.prop(obj,'openxsi_support_mode',text='Projection Type');l.prop(obj,'openxsi_bbox_target',text='Bounding Box Target')
  for link in obj.openxsi_projection_links:
   box=l.box();box.prop(link,'enabled',text=link.layer);box.prop(link,'source' if link.source else 'support',text='Source');box.prop(link,'offset',text='Offset');box.prop(link,'scale',text='Scale');box.prop(link,'rotation',text='Rotation')
  if obj.get('openxsi_contour'):
   l.prop(obj,'["openxsi_contour_live"]',text='Live Contour Stretch')
  if obj.name in ERRORS:l.label(text=ERRORS[obj.name],icon='ERROR')

def register():
 for cls in [Link,Connect,Contour,Panel]:bpy.utils.register_class(cls)
 bpy.types.Object.openxsi_projection_links=bpy.props.CollectionProperty(type=Link);bpy.types.Object.openxsi_bbox_target=bpy.props.PointerProperty(type=bpy.types.Object)
 bpy.types.Object.openxsi_support_mode=bpy.props.EnumProperty(items=[(m,m,'') for m in tp.MODES],update=mode_changed)
 for handlers in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:handlers.append(sync)
def unregister():
 for handlers in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:
  if sync in handlers:handlers.remove(sync)
 del bpy.types.Object.openxsi_projection_links;del bpy.types.Object.openxsi_bbox_target;del bpy.types.Object.openxsi_support_mode
 for cls in [Panel,Contour,Connect,Link]:bpy.utils.unregister_class(cls)
