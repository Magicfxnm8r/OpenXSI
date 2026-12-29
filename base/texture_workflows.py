"""Bounded image-map lookup graphs and projection creation workflows."""
import bpy,json,uuid,math,hashlib
from mathutils import Vector
import texture_projection as tp
MAP_ROOT='Property/Texture Map/';PROJ_ROOT='Property/Texture Projection/'
MODES={'XY':'Planar XY','YZ':'Planar YZ','XZ':'Planar XZ','Cylindrical':'Cylindrical','Spherical':'Spherical','Spatial':'Spatial','Cubic':'Cubic','UV':'UV','Camera':'Camera Projection'}
MAPPINGS={MAP_ROOT+m:('openxsi.texture_workflow',{'action':'MAP','mode':m}) for m in ['Texture Map']+list(MODES)}
MAPPINGS.update({PROJ_ROOT+'Create New Projection...':('openxsi.texture_workflow',{'action':'PROJECTION'}),PROJ_ROOT+'Unique UVs (polymesh)':('openxsi.texture_workflow',{'action':'UNIQUE'})})
MAPPINGS[PROJ_ROOT+'Camera Projection']=('openxsi.texture_workflow',{'action':'CAMERA'})
LAST_ERROR='';KEY='openxsi_image_maps'

def load(obj):return json.loads(obj.get(KEY,'{}'))
def group_for(key):
 matches=[g for g in bpy.data.node_groups if g.get('openxsi_image_map_id')==key]
 if len(matches)>1:raise ValueError('Duplicate map identifiers found; authored groups are preserved')
 return matches[0] if matches else None
def existing(obj):return [(k,g) for k in load(obj) if (g:=group_for(k)) is not None]
def signature(tree):
 nodes=[]
 for n in tree.nodes:
  values=[]
  for v in n.inputs:
   if hasattr(v,'default_value'):
    x=v.default_value;values.append((v.identifier,list(x) if hasattr(x,'__len__') and not isinstance(x,str) else x))
  nodes.append((n.name,n.bl_idname,getattr(n,'operation',''),getattr(n,'blend_type',''),getattr(n,'use_clamp',False),getattr(n,'uv_map',''),getattr(n,'attribute_name',''),getattr(getattr(n,'image',None),'name',''),getattr(n,'extension',''),getattr(n,'interpolation',''),values))
 return hashlib.sha256(json.dumps([sorted(nodes),sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in tree.links)],sort_keys=True).encode()).hexdigest()

def settings(tree):
 v=json.loads(tree['openxsi_image_map_settings']);image=tree.nodes['Image Clip'].image;v['image']=image.name if image else '';return v
def validate_settings(obj,v):
 result=dict(name=str(v['name']).strip(),uv=str(v['uv']),image=str(v['image']),image_path=str(v.get('image_path','')).strip())
 if not result['name'] or len(result['name'])>128:raise ValueError('Enter a map name of at most 128 characters')
 if result['uv'] and result['uv'] not in obj.data.uv_layers:raise ValueError('Selected UV Property no longer exists')
 projection=json.loads(obj.get('openxsi_texture_projections','{}')).get(result['uv'],{});result['uvw_attribute']=projection.get('uvw_attribute','') if projection.get('homogeneous_camera') else ''
 if result['uvw_attribute'] and result['uvw_attribute'] not in obj.data.attributes:raise ValueError('Camera depth attribute is missing; map is preserved')
 if result['image'] and result['image'] not in bpy.data.images:raise ValueError('Image clip no longer exists')
 for axis in 'uv':
  for prefix in ['repeat_','min_','max_']:
   value=float(v[prefix+axis])
   if not math.isfinite(value) or abs(value)>100000:raise ValueError('Map values must be finite and within 100,000')
   result[prefix+axis]=value
  if result['min_'+axis]>=result['max_'+axis]:raise ValueError('UV Remap Max must exceed Min')
  result['alternate_'+axis]=bool(v['alternate_'+axis])
 return result

def build_graph(tree):
 tree.interface.new_socket(name='Color',in_out='OUTPUT',socket_type='NodeSocketColor');tree.interface.new_socket(name='Alpha',in_out='OUTPUT',socket_type='NodeSocketFloat')
 nodes=tree.nodes;links=tree.links
 uv=nodes.new('ShaderNodeUVMap');uv.name='UV Property';uv.location=(-800,100)
 attribute=nodes.new('ShaderNodeAttribute');attribute.name='Homogeneous UVW';attribute.location=(-1200,-500)
 split=nodes.new('ShaderNodeSeparateXYZ');split.name='Camera Components';split.location=(-1000,-500);links.new(attribute.outputs['Vector'],split.inputs[0])
 camera=nodes.new('ShaderNodeCombineXYZ');camera.name='Camera Divide';camera.location=(-650,-500)
 for axis in [0,1]:
  div=nodes.new('ShaderNodeMath');div.operation='DIVIDE';div.name='Divide Camera '+str(axis);div.location=(-820,-500-axis*160);links.new(split.outputs[axis],div.inputs[0]);links.new(split.outputs[2],div.inputs[1]);links.new(div.outputs[0],camera.inputs[axis])
 source=nodes.new('ShaderNodeMixRGB');source.name='Projection Source';source.use_clamp=False;source.location=(-600,100);source.inputs[0].default_value=0;links.new(uv.outputs[0],source.inputs[1]);links.new(camera.outputs[0],source.inputs[2])
 sep=nodes.new('ShaderNodeSeparateXYZ');sep.name='Coordinates';sep.location=(-430,100);links.new(source.outputs[0],sep.inputs[0])
 combine=nodes.new('ShaderNodeCombineXYZ');combine.name='Remapped UV';combine.location=(200,100)
 for i,axis in enumerate('uv'):
  prev=sep.outputs[i]
  for col,prefix,operation,default in [(0,'Repeat','MULTIPLY',1),(1,'Alternate','FRACT',1),(2,'Range','MULTIPLY',1),(3,'Minimum','ADD',0)]:
   node=nodes.new('ShaderNodeMath');node.name=prefix+' '+axis.upper();node.operation=operation;node.location=(-430+col*150,200-i*250);node.inputs[1].default_value=default;links.new(prev,node.inputs[0]);prev=node.outputs[0]
  links.new(prev,combine.inputs[i])
 image=nodes.new('ShaderNodeTexImage');image.name='Image Clip';image.location=(400,100);image.extension='REPEAT';image.interpolation='Linear';links.new(combine.outputs[0],image.inputs['Vector'])
 out=nodes.new('NodeGroupOutput');out.location=(650,100);links.new(image.outputs['Color'],out.inputs['Color']);links.new(image.outputs['Alpha'],out.inputs['Alpha'])

def apply_settings(tree,v,image):
 tree.nodes['UV Property'].uv_map=v['uv'];tree.nodes['Image Clip'].image=image
 tree.nodes['Homogeneous UVW'].attribute_name=v.get('uvw_attribute','');tree.nodes['Projection Source'].inputs[0].default_value=1 if v.get('uvw_attribute') else 0
 for axis in 'uv':
  a=axis.upper();tree.nodes['Repeat '+a].inputs[1].default_value=v['repeat_'+axis];tree.nodes['Alternate '+a].operation='PINGPONG' if v['alternate_'+axis] else 'FRACT';tree.nodes['Alternate '+a].inputs[1].default_value=1
  tree.nodes['Range '+a].inputs[1].default_value=v['max_'+axis]-v['min_'+axis];tree.nodes['Minimum '+a].inputs[1].default_value=v['min_'+axis]
 tree['openxsi_image_map_settings']=json.dumps(v,sort_keys=True);tree['openxsi_image_map_signature']=signature(tree)

def map_values(obj,uv=''):return dict(name='Texture_Map',uv=uv,image='',image_path='',repeat_u=1,repeat_v=1,alternate_u=False,alternate_v=False,min_u=0,max_u=1,min_v=0,max_v=1)

def create_map(obj,values,key=''):
 if obj.library or not getattr(obj,'is_editable',True):raise ValueError('Map owner is read-only')
 if key and key not in load(obj):raise ValueError('The selected map does not belong to this object')
 values=validate_settings(obj,values);tree=group_for(key) if key else None
 if tree is not None and (tree.library or not getattr(tree,'is_editable',True)):raise ValueError('Map graph is read-only')
 if key and (not tree or signature(tree)!=tree.get('openxsi_image_map_signature')):raise ValueError('Map graph was edited outside this editor; authored nodes are preserved')
 names={settings(g)['name'] for k,g in existing(obj) if k!=key};base=values['name'];i=1
 while values['name'] in names:values['name']=base+str(i);i+=1
 image=bpy.data.images.get(values['image']);loaded=None;new_tree=False;old=None;old_name=None;old_image=None
 try:
  if values['image_path']:
   before={i.as_pointer() for i in bpy.data.images};image=bpy.data.images.load(bpy.path.abspath(values['image_path']),check_existing=True)
   if image.as_pointer() not in before:loaded=image
   if image.source not in {'FILE','GENERATED'}:raise ValueError('This editor supports still images only')
   values['image']=image.name;values['image_path']=''
  if image and image.source not in {'FILE','GENERATED'}:raise ValueError('Sequences, movies and tiled clips are not supported by this editor')
  if tree is None:
   tree=bpy.data.node_groups.new('OpenXSI Map - '+values['name'],'ShaderNodeTree');new_tree=True;tree.use_fake_user=True;tree['openxsi_image_map_id']=uuid.uuid4().hex;build_graph(tree)
  else:old=settings(tree);old_name=tree.name;old_image=tree.nodes['Image Clip'].image
  apply_settings(tree,values,image)
  tree.name='OpenXSI Map - '+values['name'];maps=load(obj);key=tree['openxsi_image_map_id'];maps[key]=tree.name;obj[KEY]=json.dumps(maps,sort_keys=True);obj['openxsi_active_image_map']=key
  return key
 except Exception:
  if new_tree and tree:bpy.data.node_groups.remove(tree)
  elif tree and old:apply_settings(tree,old,old_image);tree.name=old_name
  if loaded and loaded.users==0:bpy.data.images.remove(loaded)
  raise

def mesh_targets(c):return tp.targets(c)
def available(path,c):
 if path==MAP_ROOT+'Texture Map':return c.mode=='OBJECT' and len(mesh_targets(c))==1 and c.object is not None and not c.object.library and c.object.type=='MESH'
 if path in {MAP_ROOT+'Camera',PROJ_ROOT+'Camera Projection'}:return tp.available(c) and c.scene.camera is not None and c.scene.camera.data.type=='PERSP'
 return tp.available(c)

def camera_coordinates(obj,scene):
 from bpy_extras.object_utils import world_to_camera_view
 camera=scene.camera
 if not camera or camera.data.type!='PERSP':raise ValueError('Choose a perspective scene camera before projecting')
 result=[]
 for loop in obj.data.loops:
  p=world_to_camera_view(scene,camera,obj.matrix_world@obj.data.vertices[loop.vertex_index].co)
  if not all(math.isfinite(v) for v in p) or p.z<=1e-6:raise ValueError('Camera projection requires all target vertices in front of the camera')
  result.append((p.x*p.z,p.y*p.z,p.z))
 return result

def unique_coordinates(obj,values):
 low_u,low_v,width,height,gap_u,gap_v=[float(values[k]) for k in ['low_u','low_v','width','height','space_u','space_v']]
 if not all(math.isfinite(x) for x in [low_u,low_v,width,height,gap_u,gap_v]) or width<=0 or height<=0 or gap_u<0 or gap_v<0:raise ValueError('Enter finite positive dimensions and nonnegative spacing')
 if max(abs(x) for x in [low_u,low_v,width,height,gap_u,gap_v])>1000000:raise ValueError('UV layout values must stay within 1,000,000')
 n=len(obj.data.polygons);cols=math.ceil(math.sqrt(n));rows=math.ceil(n/cols);cw=width/cols;ch=height/rows
 if gap_u>=cw or gap_v>=ch:raise ValueError('Spacing is too large for this face count')
 result=[]
 for i,poly in enumerate(obj.data.polygons):
  pts=[obj.data.vertices[j].co.copy() for j in poly.vertices];normal=poly.normal.copy()
  if normal.length<1e-10:raise ValueError('Unique UVs requires nondegenerate planar polygons')
  u=next((p-pts[0] for p in pts[1:] if (p-pts[0]).length>1e-10),None)
  if u is None:raise ValueError('Degenerate polygon')
  u.normalize();v=normal.cross(u);v.normalize();span=max((p-pts[0]).length for p in pts)
  if any(abs((p-pts[0]).dot(normal))>1e-5*max(1,span) for p in pts):raise ValueError('This per-face UV generator requires planar polygons')
  xy=[((p-pts[0]).dot(u),(p-pts[0]).dot(v)) for p in pts];lo=[min(p[k] for p in xy) for k in [0,1]];hi=[max(p[k] for p in xy) for k in [0,1]]
  scale=min((cw-gap_u)/(hi[0]-lo[0]),(ch-gap_v)/(hi[1]-lo[1]));x=low_u+(i%cols)*cw+(cw-(hi[0]-lo[0])*scale)/2;y=low_v+(i//cols)*ch+(ch-(hi[1]-lo[1])*scale)/2
  result.extend((x+(a-lo[0])*scale,y+(b-lo[1])*scale,0) for a,b in xy)
 return result

def project_many(objects,mode,unique=None,maps=False,scene=None):
 created=[];groups=[];before={o.name:(o.get('openxsi_texture_projections'),o.get(KEY),o.get('openxsi_active_image_map'),o.data.uv_layers.active_index) for o in objects}
 try:
  pending=[(o,unique_coordinates(o,unique) if unique else camera_coordinates(o,scene) if mode=='Camera Projection' else tp.project(o,mode)) for o in objects]
  for o,coords in pending:
   name,attr=tp.add_layers(o,'Unique UVs' if unique else mode,coords);created.append((o,name,attr))
   if mode=='Camera Projection':
    for sample,uvw in zip(o.data.uv_layers[name].data,coords):sample.uv=(uvw[0]/uvw[2],uvw[1]/uvw[2])
    records=json.loads(o['openxsi_texture_projections']);records[name].update(homogeneous_camera=True,source='OpenXSI perspective camera snapshot; native homogeneous UVW convention',camera=scene.camera.name);o['openxsi_texture_projections']=json.dumps(records,sort_keys=True)
   if unique:
    records=json.loads(o['openxsi_texture_projections']);records[name]['source']='OpenXSI disjoint per-face planar charts; native nonoverlap goal, not native packing';o['openxsi_texture_projections']=json.dumps(records,sort_keys=True)
   if maps:groups.append(create_map(o,map_values(o,name)))
 except Exception:
  for key in groups:
   tree=group_for(key)
   if tree:bpy.data.node_groups.remove(tree)
  for o,name,attr in reversed(created):
   if attr in o.data.attributes:o.data.attributes.remove(o.data.attributes[attr])
   if name in o.data.uv_layers:o.data.uv_layers.remove(o.data.uv_layers[name])
  for o in objects:
   for key,value in zip(['openxsi_texture_projections',KEY,'openxsi_active_image_map'],before[o.name][:3]):
    if value is None:
     if key in o:del o[key]
    else:o[key]=value
   if o.data.uv_layers:o.data.uv_layers.active_index=min(before[o.name][3],len(o.data.uv_layers)-1)
  raise

def form(obj,action,names=None,map_id=''):
 data=dict(action=action,object_name=obj.name,targets=names or [obj.name]);fields=[];values={}
 def add(key,label,value,kind='text',options=None,group=''):fields.append(dict(key=key,label=label,kind=kind,options=options,group=group));values[key]=value
 if action=='MAP':
  tree=group_for(map_id) if map_id else None;v=settings(tree) if tree else map_values(obj,obj.data.uv_layers.active.name if obj.data.uv_layers.active else '');data['map']=map_id
  choices=[('', '(new map)')]+[(k,settings(g)['name']) for k,g in existing(obj)];add('$map','Texture Map',map_id,'enum',choices)
  add('name','Name',v['name']);add('image','Image Clip Name',v['image'],'enum',[('', '(none)')]+[(i.name,i.name) for i in bpy.data.images if i.source in {'FILE','GENERATED'}],group='Clip');add('image_path','New Image File','',group='Clip')
  add('uv','Projection List',v['uv'],'enum',[('', '(active UV)')]+[(u.name,u.name) for u in obj.data.uv_layers],group='UV Property')
  for a in 'uv':add('repeat_'+a,'Repeats '+a.upper(),v['repeat_'+a],'number',group='Repeats')
  for a in 'uv':add('alternate_'+a,'Alternate '+a.upper(),v['alternate_'+a],'bool',group='Repeats')
  for a in 'uv':
   for p in ['min_','max_']:add(p+a,('Min ' if p=='min_' else 'Max ')+a.upper(),v[p+a],'number',group='UV Remap')
 elif action=='PROJECTION':add('mode','Type','Planar XY','enum',[(m,m) for m in tp.MODES]+[('Camera Projection','Camera Projection')])
 else:
  for key,label,val in [('low_u','Low U',0),('low_v','Low V',0),('width','Width',1),('height','Height',1),('space_u','Space U',0),('space_v','Space V',0)]:add(key,label,val,'number')
 return data,fields,values

class OPENXSI_OT_texture_workflow(bpy.types.Operator):
 bl_idname='openxsi.texture_workflow';bl_label='Texture Map';bl_options={'UNDO'}
 action:bpy.props.EnumProperty(items=[(v,v,'') for v in ['MAP','PROJECTION','UNIQUE','CAMERA']]);mode:bpy.props.StringProperty(default='Texture Map')
 def invoke(self,c,event):
  path=MAP_ROOT+self.mode if self.action=='MAP' else PROJ_ROOT+('Create New Projection...' if self.action=='PROJECTION' else 'Camera Projection' if self.action=='CAMERA' else 'Unique UVs (polymesh)')
  if not available(path,c):return {'CANCELLED'}
  if self.action=='CAMERA' or self.action=='MAP' and self.mode!='Texture Map':return self.execute(c)
  try:
   d,f,v=form(c.object,self.action,[o.name for o in mesh_targets(c)]);__import__('texture_canvas').open_editor(c,d,f,v)
  except (ValueError,KeyError,RuntimeError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
 def execute(self,c):
  if not tp.available(c) or self.action!='CAMERA' and (self.action!='MAP' or self.mode not in MODES):return {'CANCELLED'}
  try:project_many(mesh_targets(c),'Camera Projection' if self.action=='CAMERA' else MODES[self.mode],maps=self.action=='MAP',scene=c.scene)
  except (ValueError,KeyError,RuntimeError,TypeError,OverflowError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

class OPENXSI_OT_texture_workflow_commit(bpy.types.Operator):
 bl_idname='openxsi.texture_workflow_commit';bl_label='Texture Map / Projection';bl_options={'UNDO'}
 payload:bpy.props.StringProperty()
 def execute(self,c):
  global LAST_ERROR
  LAST_ERROR=''
  try:
   p=json.loads(self.payload);d=p['data'];v=p['values'];obj=bpy.data.objects.get(d['object_name'])
   if not obj or c.object!=obj or c.mode!='OBJECT' or obj.library:raise ValueError('Select the original editable owner in Object mode')
   if d['action']=='MAP':create_map(obj,v,d.get('map',''))
   else:
    objects=[bpy.data.objects.get(n) for n in d['targets']]
    if not objects or any(not o or o.type!='MESH' or o.library or o.data.library or o.data.users!=1 or not o.data.polygons or len(o.data.uv_layers)>=8 or tp.animated_primitive(o) for o in objects):raise ValueError('Projection targets changed or cannot receive a UV layer')
    project_many(objects,v['mode'] if d['action']=='PROJECTION' else '',unique=v if d['action']=='UNIQUE' else None,scene=c.scene)
  except (ValueError,KeyError,TypeError,RuntimeError,OverflowError) as e:LAST_ERROR=str(e);self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}

def install(menus):
 for path,op in MAPPINGS.items():
  assert path not in menus.COMMANDS;menus.COMMANDS[path]=op;menus.NOTES[path]='Working image-lookup node group / static UV workflow. Preserves authored materials. Still-image polygon scope; native clip editor, mappable ICE/hair parameters, support history and exact PPG remain incomplete.'
def register():
 for cls in [OPENXSI_OT_texture_workflow,OPENXSI_OT_texture_workflow_commit]:bpy.utils.register_class(cls)
 __import__('texture_canvas').register()
def unregister():
 __import__('texture_canvas').unregister()
 for cls in [OPENXSI_OT_texture_workflow_commit,OPENXSI_OT_texture_workflow]:bpy.utils.unregister_class(cls)
