"""Embedded scene/property hierarchy with a live, area-local 3D viewer.

Native reference: Steve's Explorer capture and Softimage's two-pane Explorer
guide. Blender properties/material shaders remain actual host data, not fake
native property sets. UI layout changes never alter object visibility flags.
"""
import bpy,blf,math,time,json
from mathutils import Vector,Quaternion
import explorer_scopes
LAST_INSPECT=None
STATE={};HANDLE=None;WIRE_HANDLE=None;FONT=None;ITALIC=None;FONT_READY=False
MARKER='openxsi_explorer_views'

def state(area):return STATE.get(area.spaces.active.as_pointer()) if area and area.type=='VIEW_3D' else None
def slot(screen,area):
 import layout_state
 views=sorted([a for a in layout_state.views(screen) if a.width>260],key=lambda a:(-a.y,a.x))
 return views.index(area) if area in views else 0
def identity(obj):return 'O:'+str(obj.as_pointer())

def hidden_badge(obj):
 if obj.hide_get():return True
 if obj.type!='MESH':return False
 if obj.mode=='EDIT':
  import bmesh
  bm=bmesh.from_edit_mesh(obj.data)
  return any(e.hide for elements in [bm.verts,bm.edges,bm.faces] for e in elements)
 return any(p.hide for p in obj.data.polygons) or any(v.hide for v in obj.data.vertices)
def row(key,label,depth,kind,obj=None,expand=False,shared=False,data=''):
 return dict(key=key,label=label,depth=depth,kind=kind,obj=obj.name if obj else '',expand=expand,shared=shared,data=data)

class State:
 def __init__(self,c,backup=None):
  self.last_row_click=None
  self.revealed_particle_trees=set()
  self.tree_only=False;self.area=c.area;self.window=c.window;self.space=c.space_data;self.letter='ABCD'[min(3,slot(c.screen,c.area))];self.expanded={'ROOT'};self.offset=0;self.width=.36;self.cursor='ROOT';self.filter='All Except Params';self.scope=[];self.custom_scope=[];self.scope_label='Scene Root';self.previous_scope='Scene Root';self.scope_filters={};self.scope_locked=False;self.find='';self.finding=False;self.rename=None;self.menu=None;self.scope_menu=False;self.drag=False;self.track=False;self.lock=False;self.focus='';self.last_active='';self.hits=[];self.body=[];self.keyboard=True
  rv=self.space.region_3d
  self.backup=backup or dict(location=list(rv.view_location),rotation=list(rv.view_rotation),distance=rv.view_distance,perspective=rv.view_perspective,shading=self.space.shading.type,color_type=self.space.shading.color_type,light=self.space.shading.light,overlays={k:getattr(self.space.overlay,k) for k in ['show_floor','show_ortho_grid','show_text','show_relationship_lines','show_extras','show_cursor','show_axis_x','show_axis_y','show_axis_z']},gizmo=self.space.show_gizmo,local=[o.name for o in c.scene.objects if self.space.local_view and o.local_view_get(self.space)],was_local=bool(self.space.local_view))
  obj=c.active_object
  if obj:self.expanded.add(identity(obj));self.focus=obj.name;self.cursor=identity(obj)
  self.last_active=obj.name if obj else ''

REGION_COLORS={
 'MODELING':(.39,.27,.49,1), 'SHAPE':(.16,.37,.57,1),
 'ANIMATION':(.12,.39,.24,1), 'SECONDARY':(.53,.20,.19,1),
}


def object_category(obj):
 if obj.get('openxsi_imported_texture_support'):return 'Support'
 if obj.type=='CAMERA' or obj.get('openxsi_camera_role') in {'ROOT','INTEREST'}:return 'Camera'
 if obj.type=='LIGHT':return 'Light'
 if obj.type=='EMPTY':
  child_types={child.type for child in obj.children}
  if 'CAMERA' in child_types:return 'Camera'
  if 'LIGHT' in child_types:return 'Light'
 return ''


def history_options(obj,item):
 options=[('Properties…','inspect')]
 if not obj or obj.type!='MESH' or obj.library or obj.override_library or obj.data.library or obj.data.shape_keys:
  return options
 import construction_modes as cm
 if item['kind']=='Modifiers':
  modifier=obj.modifiers.get(item['data'])
  if not modifier:return options
  from history_tools import batches
  disabled=batches(obj)
  if disabled:
   if disabled[-1]['uid']==modifier.persistent_uid:options.append(('Enable from Here','history:ENABLE'))
   options.append(('Enable All History','history:ENABLE_ALL'))
  else:
   options.extend([('Disable from Here','history:DISABLE'),
                   ('Move Earlier…','history:EARLIER'),('Move Later…','history:LATER'),
                   ('Delete Operator…','history:DELETE')])
  if cm.region(obj,modifier)=='MODELING' and not disabled:
   options.append(('Freeze Modeling…','history:FREEZE'))
 elif item['kind']=='Region:MODELING':
  options.append(('Freeze Modeling…','history:FREEZE'))
 return options


def pass_object_visibility(scene,layer,obj,saved):
 if obj.name not in layer.objects:
  return False,False
 active=scene.openxsi_pass_active==layer.name
 stored=saved.get(obj)
 viewport=not obj.hide_get(view_layer=layer) if active or stored is None else stored.viewport
 render=not obj.hide_render if active or stored is None else stored.render
 return viewport,render


def pass_visibility_rows(c,s,layer,key,p,record):
 scene=c.scene
 saved={entry.object:entry for entry in p.visibility if entry.object} if p else {}
 remaining={obj.name:obj for obj in scene.objects
            if not obj.get('openxsi_bone_shadow') and not obj.get('ox_shape_helper')}

 def object_rows(objects,depth,branch):
  for obj in sorted(objects,key=lambda obj:obj.name.casefold()):
   viewport,render=pass_object_visibility(scene,layer,obj,saved)
   label=obj.name
   if not viewport and not render:label+=' (Hidden)'
   elif not viewport:label+=' (View off)'
   elif not render:label+=' (Render off)'
   okey=branch+':'+identity(obj)
   has_matte=bool(obj.get('openxsi_rs_matte') or obj.get('openxsi_shadow_catcher'))
   has_mesh_rs=bool(obj.type=='MESH' and (obj.get('openxsi_rs_mesh') or any('redshift_mesh_parameters' in str(k).lower() for k in obj.keys())))
   has_props=has_matte or has_mesh_rs or obj.type=='MESH'
   item=row(okey,label,depth,'Pass Object',obj,expand=has_props)
   item['pass_name']=layer.name
   item['members']=(obj.name,)
   item['viewport_hidden']=not viewport
   yield item
   if has_props and okey in s.expanded:
    yield row(okey+':Kinematics','Kinematics',depth+1,'Kinematics',obj)
    yield row(okey+':Visibility','Visibility',depth+1,'Visibility',obj)
    if has_matte:
     yield row(okey+':RSMatte','Redshift_Matte_Parameters',depth+1,'Redshift_Matte_Parameters',obj)
    if has_mesh_rs:
     yield row(okey+':RSMesh','Redshift_Mesh_Parameters',depth+1,'Redshift_Mesh_Parameters',obj)
    for slot_i,slot in enumerate(getattr(obj,'material_slots',()) or ()):
     if slot.material:
      yield row(f'{okey}:Mat:{slot_i}',slot.material.name,depth+1,'Material',obj,slot.material.name)

 partitions=record.get('partitions',())
 camera=p.camera if p else scene.camera
 if camera and not any(entry.get('name','').casefold()=='camera' for entry in partitions):
  branch=key+':camera'
  item=row(branch,camera.name,1,'Pass Object',camera)
  item['pass_name']=layer.name
  item['members']=(camera.name,)
  item['viewport_hidden']=not pass_object_visibility(scene,layer,camera,saved)[0]
  yield item
  remaining.pop(camera.name,None)
 order={'camera':0,'full':1,'half':2,'hidden':3,'background_lights_partition':4}
 for index,partition in sorted(enumerate(partitions),key=lambda pair:order.get(pair[1].get('name','').casefold(),5)):
  members=[]
  for raw_m in partition.get('members',()):
   hit_key=None
   if raw_m in remaining:hit_key=raw_m
   elif '.' in raw_m and raw_m.replace('.',':') in remaining:hit_key=raw_m.replace('.',':')
   else:
    cands=sorted(k for k in remaining if k.rsplit(':',1)[-1]==raw_m)
    if cands:hit_key=cands[0]
   if hit_key is not None:
    members.append(remaining.pop(hit_key))
  branch=key+':partition:'+str(index)
  item=row(branch,partition.get('name') or 'Partition',1,'Pass Partition',expand=bool(members))
  item['pass_name']=layer.name
  item['members']=tuple(obj.name for obj in members)
  item['viewport_hidden']=bool(members) and all(not pass_object_visibility(scene,layer,obj,saved)[0] for obj in members)
  yield item
  if branch in s.expanded:
   yield from object_rows(members,2,branch)

 branch=key+':objects'
 if remaining:
  yield row(branch,'Objects' if len(remaining)==len(scene.objects) or not record.get('partitions') else 'Other Objects',1,'Pass Partition',expand=True)
  if branch in s.expanded:
   yield from object_rows(remaining.values(),2,branch)


def mixer_rows(scene,state):
 import ice_imported_topology as topology

 record=scene.get('openxsi_source_mixer')
 if record:
  mixer=topology.decode(record)
  tracks=mixer.get('tracks',[])
  lists=[('Tracks',[(track['name'],track['clips']) for track in tracks]),
         ('Sources',[(name,[]) for name in mixer.get('sources',[])])]
 else:
  actions={obj.animation_data.action.name for obj in scene.objects
           if obj.animation_data and obj.animation_data.action}
  if not actions:return []
  lists=[('Imported Actions',[(name,[]) for name in sorted(actions,key=str.casefold)])]
 entries=[row('MIXER','Mixer',1,'Mixer',expand=bool(lists))]
 if 'MIXER' in state.expanded:
  for title,items in lists:
   key='MIXER:'+title
   entries.append(row(key,title,2,'Mixer Folder',expand=bool(items)))
   if key in state.expanded:
    for index,(name,clips) in enumerate(items):
     item_key=key+':'+str(index)
     entries.append(row(item_key,name,3,'Mixer Track' if title=='Tracks' else 'Mixer Clip',expand=bool(clips)))
     if item_key in state.expanded:
      entries.extend(row(item_key+':'+str(i),clip,4,'Mixer Clip') for i,clip in enumerate(clips))
 return entries


def rows(c,s):
 if s.scope_label in {'Passes','Current Pass'}:
  result=[]
  renderers={}
  layers=[c.view_layer] if s.scope_label=='Current Pass' else sorted(c.scene.view_layers,key=lambda layer:layer.name.casefold())
  for layer in layers:
   p=c.scene.openxsi_passes.get(layer.name)
   record=json.loads(p.get('native_record','{}')) if p else {}
   key='PASS:'+layer.name
   names=[]
   for name in record.get('properties',{}):
    if any(token in name.casefold() for token in ('fury','hardware','mental','redshift')):
     names.append(name)
     renderers.setdefault(name,None)
   result.append(row(key,layer.name,0,'Pass',expand=True,data=layer.name))
   if key not in s.expanded:continue
   for index,name in enumerate(names or ['Renderer Options']):
    result.append(row(key+':renderer:'+str(index),name,1,'Pass Renderer' if names else 'Pass Options',shared=True,data=layer.name))
   result.extend(pass_visibility_rows(c,s,layer,key,p,record))
   branch=key+':framebuffers'
   result.append(row(branch,'Framebuffers',1,'Pass Framebuffers',expand=True,data=layer.name))
   if branch in s.expanded:
    buffers=record.get('framebuffers') or [{'name':'Main'}]
    for index,buffer in enumerate(buffers):
     result.append(row(branch+':'+str(index),buffer['name'],2,'Pass Options',data=layer.name))
   result.append(row(key+':world','Environment',1,'Pass Environment',data=layer.name))
  result.append(row('PASS:SCENE','Scene Render Options (Passes)',0,'Pass Scene',data=c.view_layer.name))
  for index,name in enumerate(renderers):
   result.append(row('PASS:RENDERER:'+str(index),name+' (Passes)',0,'Pass Renderer',data=c.view_layer.name))
  return result
 if s.scope_label=='Application':
  result=[row('ROOT','Application',0,'ROOT',expand=True)]
  if 'ROOT' in s.expanded:
   for label,items in [('Scenes',bpy.data.scenes),('Workspaces',bpy.data.workspaces),('Linked Libraries',bpy.data.libraries)]:
    key='APP:'+label
    matches=sorted((item for item in items if s.find.casefold() in item.name.casefold()),key=lambda item:item.name.casefold())
    result.append(row(key,label,1,'Scope Item',expand=bool(matches)))
    if key in s.expanded or s.find:
     result.extend(row(key+':'+str(item.as_pointer()),item.name,2,'Scope Item') for item in matches)
  return result
 if s.scope_label not in {'Scene Root','Selection','Custom','Layers','Current Layer'}:
  result=[row('ROOT',s.scope_label,0,'ROOT',expand=True)]
  if 'ROOT' in s.expanded:
   items=sorted(explorer_scopes.datablocks(c,s.scope_label),key=lambda item:item.name.casefold())
   result.extend(row('SCOPE:'+str(item.as_pointer()),item.name,1,'Scope Item') for item in items if s.find.casefold() in item.name.casefold())
  return result
 layer_scope=s.scope_label in {'Layers','Current Layer'}
 result=[] if layer_scope else [row('ROOT','Scene_Root' if s.scope_label=='Scene Root' else s.scope_label,0,'ROOT',expand=True)]
 if not layer_scope and 'ROOT' not in s.expanded:return result
 if (s.scope_label=='Scene Root' and c.scene.get('openxsi_softimage_source')
     and s.filter not in {'Objects Only','Selected Objects'} and not s.find):
  result.extend(mixer_rows(c.scene,s))
 objects=[o for o in c.scene.objects if not o.get('openxsi_bone_shadow') and not o.get('ox_shape_helper')];allowed={o.name for o in objects}
 if s.scope_label in {'Selection','Custom'}:
  if s.scope_label=='Custom':
   names=s.custom_scope
  elif s.scope_locked:
   names=s.scope
  else:
   names=[obj.name for obj in __import__('viewport_behavior').selected(c)]
  roots=[c.scene.objects.get(n) for n in names];allowed={o.name for root in roots if root for o in [root]+list(root.children_recursive)}
 if s.filter=='Selected Objects':
  selected={o.name for o in c.selected_objects};allowed&={o.name for o in objects if o.name in selected or any(v.name in selected for v in o.children_recursive)}
 if s.find:
  matches={o.name for o in objects if s.find.casefold() in o.name.casefold()};allowed&={o.name for o in objects if o.name in matches or any(v.name in matches for v in o.children_recursive)}
 source_scope=s.scope_label=='Scene Root' and bool(c.scene.get('openxsi_softimage_source'))
 source_rows={}
 source_order={}
 imported_graphs={}
 generated={}
 if source_scope:
  import ice_imported_topology as topology
  source_rows={item['name']:item for item in topology.decode(c.scene.get('openxsi_source_hierarchy','[]'))}
  source_order={name:index for index,name in enumerate(source_rows)}
  imported_graphs={item['object']:item for item in topology.decode(c.scene.get(topology.GRAPH_KEY,'[]'))}
  for obj in objects:
   owner=topology.source_name(obj)
   if owner!=obj.name and owner in imported_graphs and c.scene.objects.get(owner):
    generated[obj.name]=owner
    if obj.name in allowed:allowed.add(owner)
    allowed.discard(obj.name)
  if not source_rows:
   # Older imports have no native order. Group the camera rig and structural
   # objects ahead of geometry, while keeping new objects in the hierarchy.
   for obj in objects:
    if obj.type=='CAMERA' and obj.parent is None:
     rig=c.scene.objects.get(obj.name+'_Root')
     if rig and rig.type=='EMPTY' and rig != obj:
      source_rows[obj.name]={'parent':rig.name}
 def parent_name(obj):
  if obj.name in source_rows:
   name=source_rows[obj.name]['parent']
   if name=='Scene_Root' or c.scene.objects.get(name):
    return name
  return obj.parent.name if obj.parent else None
 def scene_sort(obj):
  if obj.name in source_order:return (0,source_order[obj.name])
  category=object_category(obj)
  priority=0 if category=='Camera' else 1 if category=='Light' else 2 if obj.type in {'EMPTY','ARMATURE'} and obj.name not in imported_graphs else 3
  return (1,priority,obj.name.casefold())
 display_children={}
 if source_scope:
  for obj in objects:
   display_children.setdefault(parent_name(obj),[]).append(obj)
 def emit_material(obj, mat, key, depth, label):
  result.append(row(key,label,depth,'Material',obj,True,mat.users>1,mat.name))
  if key in s.expanded and mat.use_nodes:
   for node in mat.node_tree.nodes:
    if node.type not in {'OUTPUT_MATERIAL','FRAME','REROUTE'}:
     result.append(row(key+':'+node.name,node.label or node.name,depth+1,'Shader',obj,data=mat.name+'\n'+node.name))

 def emit(obj,depth,seen,*,layer_member=False):
  key=identity(obj)
  if key in seen or obj.name not in allowed:return
  seen.add(key)
  label=obj.name.rsplit(':',1)[-1] if source_scope else obj.name
  result.append(row(key,label,depth,'OBJECT',obj,True,shared=layer_member))
  if obj == c.active_object:
   reveal_particle_tree(s,obj)
  opened=key in s.expanded or bool(s.find)
  if not opened:return
  if s.filter!='Objects Only':
   role=obj.get('openxsi_camera_role')
   if obj.get('openxsi_primitive_kind')=='Null' or (source_scope and obj.type=='EMPTY' and not object_category(obj) and obj.name not in imported_graphs and not obj.get('openxsi_control')):result.append(row(key+':Data','Null',depth+1,'Data',obj))
   if obj.get('openxsi_control'):result.append(row(key+':Data',obj['openxsi_control'],depth+1,'Data',obj))
   if object_category(obj)=='Support':
    result.append(row(key+':Support','Texture Support',depth+1,'Data',obj))
   if role in {'ROOT','INTEREST'}:result.append(row(key+':Data','Camera Root' if role=='ROOT' else 'Camera Interest',depth+1,'Data',obj))
   imported=list(__import__('material_manager').imported_clusters(obj))
   import emission_tree_view
   emission = emission_tree_view.applies(obj)
   if emission:
    data_key=key+':Data';tree_key=key+':ICE';nodes_key=tree_key+':Nodes'
    result.append(row(data_key,'Point Cloud',depth+1,'Data',obj,True))
    if data_key in s.expanded:
     for index,stage in enumerate(emission_tree_view.STAGES):
      result.append(row(key+':Stage:'+stage,stage,depth+2,'Particle Stage',obj))
      if index==2:
       result.append(row(tree_key,'ICE Tree',depth+2,'Particle Tree',obj,True))
       if tree_key in s.expanded:
        result.append(row(nodes_key,'Descendant Nodes',depth+3,'Particle Tree',obj,True))
        if nodes_key in s.expanded:
         for node_index in (1,0,2):
          node,title,*_=emission_tree_view.NODES[node_index]
          node_key=nodes_key+':'+node
          result.append(row(node_key,title,depth+4,'Particle Node',obj,node=='root',data=node))
          if node=='root' and node_key in s.expanded:
           folder=node_key+':Contained'
           result.append(row(folder,'Contained Nodes',depth+5,'Particle Tree',obj,True))
           if folder in s.expanded:
            state_key=folder+':SimpleState'
            result.append(row(state_key,'Simple State',depth+6,'Particle Node',obj,True,data='simple_state'))
            if state_key in s.expanded:
             reference=state_key+':Contained'
             result.append(row(reference,'Contained Nodes (Softimage reference)',depth+7,'Particle Tree',obj,True))
             if reference in s.expanded:
              for index,label in enumerate(emission_tree_view.SIMPLE_STATE_REFERENCE):
               result.append(row(reference+':'+str(index),label,depth+8,'Particle Reference',obj))
    result.append(row(key+':ParticleDisplay','Particle Display',depth+1,'Display',obj))
    result.append(row(key+':SimulationSettings','Simulation Settings',depth+1,'Particle Node',obj,data='simulate'))
   native=imported_graphs.get(obj.name)
   if native and not emission:
    data_key=key+':Data';tree_key=key+':ICE';nodes_key=tree_key+':Nodes'
    result.append(row(data_key,'Point Cloud',depth+1,'Data',obj,True))
    if data_key in s.expanded:
     for index,stage in enumerate(emission_tree_view.STAGES):
      result.append(row(key+':Stage:'+stage,stage,depth+2,'Particle Stage',obj))
      if index==2:
       result.append(row(tree_key,native['tree'],depth+2,'Particle Tree',obj,True))
       if tree_key in s.expanded:
        result.append(row(nodes_key,'Descendant Nodes',depth+3,'Particle Tree',obj,True))
        if nodes_key in s.expanded:
         for entry in native['nodes']:
          result.append(row(nodes_key+':'+entry['id'],entry['name'],depth+4,'Particle Reference',obj))
    result.append(row(key+':ParticleDisplay','Particle Display',depth+1,'Display',obj))
    result.append(row(key+':SimulationSettings','Simulation Settings',depth+1,'Particle Reference',obj))
   if obj.data and not (emission or native):
    label={'MESH':'Polygon Mesh','CURVE':'NURBS Curve List' if obj.type=='CURVE' and any(spline.type=='NURBS' for spline in obj.data.splines) else 'Curve List','SURFACE':'NURBS Surface','CAMERA':'Camera','LIGHT':'Light','ARMATURE':'Skeleton'}.get(obj.type,obj.type.title());label='Bone' if obj.get('openxsi_implicit_bone') else label;k=key+':Data';result.append(row(k,label,depth+1,'Data',obj,True))
    if k in s.expanded and obj.type=='LIGHT':
     lk=key+':LightLinks';result.append(row(lk,'Associated Models',depth+2,'Associated Models',obj,True))
     if lk in s.expanded:
      for model in __import__('light_properties').receivers(obj,c.scene):result.append(row(lk+':'+str(model.as_pointer()),model.name,depth+3,'Light Receiver',model))
     if obj.data.use_nodes and obj.data.node_tree:
      for node in obj.data.node_tree.nodes:
       if node.type not in {'OUTPUT_LIGHT','FRAME','REROUTE'}:result.append(row(key+':LightShader:'+node.name,node.label or node.name,depth+2,'Light Shader',obj,data=node.name))
     else:result.append(row(key+':LightShader','Light Shader',depth+2,'Light Shader',obj))
    if k in s.expanded and obj.type=='CAMERA':
     for section in ['Camera Display','Camera Rotoscopy','Camera Visibility']:result.append(row(key+':'+section,section,depth+2,section,obj))
    if k in s.expanded and obj.type in {'MESH','CURVE','SURFACE'} and not obj.get('openxsi_implicit_bone'):
     cm=__import__('construction_modes')
     if obj.type=='MESH' or obj.modifiers:
      for region in reversed(cm.ORDER):
       rk=key+':Region:'+region
       operators=[modifier for modifier in reversed(list(obj.modifiers)) if cm.region(obj,modifier)==region]
       result.append(row(rk,cm.LABELS[region],depth+2,'Region:'+region,obj,bool(operators),data=region))
       if rk in s.expanded:
        for modifier in operators:
         label=modifier.name if modifier.show_viewport else modifier.name+' (disabled)'
         result.append(row(rk+':'+str(modifier.persistent_uid),label,depth+3,'Modifiers',obj,data=modifier.name))
     if obj.get('openxsi_sphere') or obj.get('openxsi_primitive'):
      result.append(row(key+':Generator','Sphere' if obj.get('openxsi_sphere') else obj['openxsi_primitive_kind'],depth+2,'Generator',obj))
     if obj.get('openxsi_rs_matte') or obj.get('openxsi_shadow_catcher'):
      result.append(row(key+':RSMatte','Redshift_Matte_Parameters',depth+2,'Redshift_Matte_Parameters',obj))
     if obj.type=='MESH' and (obj.get('openxsi_rs_mesh') or any('redshift_mesh_parameters' in str(k).lower() for k in obj.keys())):
      result.append(row(key+':RSMesh','Redshift_Mesh_Parameters',depth+2,'Redshift_Mesh_Parameters',obj))
     if obj.type=='MESH':
      component_clusters=__import__('selection_sets').clusters(obj)
      cluster=key+':Clusters'
      result.append(row(cluster,'Clusters',depth+2,'Clusters',obj,bool(obj.vertex_groups or component_clusters or imported or obj.data.uv_layers)))
      if cluster in s.expanded:
       for cluster_item in component_clusters:result.append(row(key+':Cluster:'+cluster_item['attribute'],cluster_item['name'],depth+3,'Component Cluster',obj,data=cluster_item['attribute']))
       for name,material in imported:
        ck=key+':ImportedCluster:'+material.name
        result.append(row(ck,name,depth+3,'Imported Polygon Cluster',obj,True,data=material.name))
        if ck in s.expanded:
         binding=material.get('openxsi_native_texture_binding','')
         emit_material(obj,material,ck+':Mat',depth+4,binding.rsplit('.',1)[-1] or material.name)
       if obj.data.uv_layers:
        uv=cluster+':UV';result.append(row(uv,'Texture Coordinates',depth+3,'UV Cluster',obj,True))
        if uv in s.expanded:
         for layer in sorted(obj.data.uv_layers,key=lambda layer:layer.name.casefold()):
          result.append(row(uv+':'+layer.name,layer.name,depth+4,'UV Map',obj,data=layer.name))
       for group in obj.vertex_groups:result.append(row(key+':VG:'+group.name,group.name,depth+3,'Clusters',obj,data=group.name))
      if obj.data.shape_keys:
       for shape in obj.data.shape_keys.key_blocks:result.append(row(key+':Shape:'+shape.name,shape.name,depth+2,'Shapes',obj,data=shape.name))
   imported_materials={material for _,material in imported}
   k=key+':Kinematics';result.append(row(k,'Kinematics',depth+1,'Kinematics',obj,True))
   if k in s.expanded:
    result.extend([row(key+':Global','Global Transform',depth+2,'Global Transform',obj),row(key+':Local','Local Transform',depth+2,'Local Transform',obj)])
    if obj.constraints:
     ck=key+':Constraints';result.append(row(ck,'Constraints',depth+2,'Constraints',obj,True))
     if ck in s.expanded:
      for con in obj.constraints:result.append(row(key+':Con:'+con.name,con.name,depth+3,'Constraints',obj,data=con.name))
   result.append(row(key+':Visibility','Visibility',depth+1,'Visibility',obj))
   if c.scene.world and obj.type not in {'CAMERA','EMPTY','LIGHT'}:result.append(row(key+':Ambient','Ambient Lighting',depth+1,'World',obj,shared=True))
   result.append(row(key+':Display','Display',depth+1,'Display',obj))
   if obj.type in {'MESH','CURVE','SURFACE'}:
    result.append(row(key+':Approx','Geometry Approximation',depth+1,'Approximation',obj,shared=True))
   for mod in ([] if obj.type in {'MESH','CURVE','SURFACE'} and not obj.get('openxsi_implicit_bone') else obj.modifiers):result.append(row(key+':Mod:'+mod.name,mod.name,depth+1,'Modifiers',obj,data=mod.name))
   for mat in dict.fromkeys(slot.material for slot in obj.material_slots if slot.material):
    if mat not in imported_materials:
     emit_material(obj,mat,key+':Mat:'+str(mat.as_pointer()),depth+1,mat.name)
  if not layer_member:
   children=display_children.get(obj.name,()) if source_scope else obj.children
   for child in sorted(children,key=scene_sort if source_scope else lambda o:o.name.casefold()):
    emit(child,depth+1,seen)
 if layer_scope:
  root=c.scene.collection
  children=list(root.children_recursive)
  # Imported scenes may put their entire default layer in Blender's starter collection.
  default=children[0] if not root.objects and len(children)==1 and children[0].name=='Collection' else root
  current=c.view_layer.active_layer_collection.collection
  if s.scope_label=='Current Layer':
   collections=[default if current==root else current]
  else:
   collections=[default] if default!=root else [root,*children]
  for collection in collections:
   key='ROOT' if collection==root or len(collections)==1 else 'LAYER:'+str(collection.as_pointer())
   members=[obj for obj in collection.objects if obj.name in allowed]
   if s.find and not members and s.find.casefold() not in collection.name.casefold():
    continue
   name='Layer_Default' if collection==default else collection.name
   result.append(row(key,name,0,'Layer',expand=bool(members)))
   if key in s.expanded:
    seen=set()
    for obj in sorted(members,key=lambda obj:obj.name.casefold()):
     emit(obj,1,seen,layer_member=True)
  return result
 seen=set()
 for obj in sorted(objects,key=scene_sort if source_scope else lambda o:({'Camera':0,'Light':1}.get(object_category(o),2),o.name.casefold())):
  if parent_name(obj) not in allowed:emit(obj,1,seen)
 for g in __import__('selection_sets').groups(c):
  key='G:'+str(g.as_pointer());result.append(row(key,g.name,1,'Object Group',expand=True,data=g.name))
  if key in s.expanded:
   for member in g.objects:result.append(row(key+':'+str(member.as_pointer()),member.name,2,'Group Member',member,data=g.name))
 return result

def reveal_particle_tree(s,obj):
 import emission_tree_view
 key=identity(obj)
 if key in s.revealed_particle_trees or not emission_tree_view.applies(obj):
  return
 s.revealed_particle_trees.add(key)
 tree=key+':ICE'
 nodes=tree+':Nodes'
 root=nodes+':root'
 folder=root+':Contained'
 s.expanded.update((key,key+':Data',tree,nodes,root,folder,folder+':SimpleState'))


def select(c,obj,shift=False,ctrl=False,branch=False):
 if obj.name not in c.view_layer.objects:raise ValueError('Object is outside the active view layer')
 if c.mode!='OBJECT':raise ValueError('Switch to Object mode to select objects in Explorer')
 import viewport_behavior as vb
 if obj.hide_get() or any(o.hide_get() for o in vb.selected(c)):
  prior=vb.selected(c) if shift or ctrl else []
  targets=[obj]+list(obj.children_recursive) if branch else [obj]
  chosen=list(prior)
  for target in targets:
   if ctrl and target in chosen:chosen.remove(target)
   elif not ctrl and target not in chosen:chosen.append(target)
  vb.select_logical(c,chosen,obj if obj in chosen else next(iter(chosen),None))
  __import__('hierarchy_delete').note_selection(c,obj,branch,shift or ctrl)
  c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False;c.scene.openxsi_active_filter='OBJECT'
  for w_i in c.window_manager.windows:
   if w_i.scene==c.scene:
    for a_i in w_i.screen.areas:a_i.tag_redraw()
  try:__import__('material_manager').sync_selection_change(c.scene)
  except Exception:pass
  return
 if not shift and not ctrl:
  for old in c.view_layer.objects:old.select_set(False)
 targets=[obj]+list(obj.children_recursive) if branch else [obj]
 for target in targets:
  if target.name in c.view_layer.objects:target.select_set(not ctrl)
 c.view_layer.objects.active=obj if obj.select_get() else next(iter(c.selected_objects),None)
 __import__('hierarchy_delete').note_selection(c,obj,branch,shift or ctrl)
 c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False;c.scene.openxsi_active_filter='OBJECT'
 for w_i in c.window_manager.windows:
  if w_i.scene==c.scene:
   for a_i in w_i.screen.areas:a_i.tag_redraw()
 try:__import__('material_manager').sync_selection_change(c.scene)
 except Exception:pass

def preview_targets(c,obj=None):
 layer=c.view_layer
 if obj is None:
  return tuple(layer.objects)
 selected=__import__('viewport_behavior').selected(c)
 roots=selected if obj in selected else [obj]
 support=__import__('support_display')
 targets={}
 for root in roots:
  branch=([root]+list(root.children_recursive) if root.get('openxsi_camera_role')=='ROOT'
          else support.viewer_targets(root))
  for target in branch:
   if target.name in layer.objects:targets[target.name]=target
 if targets:
  from ice_imported_topology import source_name
  for candidate in layer.objects:
   owner=source_name(candidate)
   if owner!=candidate.name and owner in targets:
    targets[candidate.name]=candidate
 return tuple(targets.values())


def visible_preview_targets(c,targets):
 layer=c.view_layer
 # Object and collection flags describe scene visibility independently of
 # the local view we are about to replace.
 allowed=set()
 def visit(branch):
  if branch.exclude or branch.hide_viewport or branch.collection.hide_viewport:return
  allowed.update(obj.name for obj in branch.collection.objects)
  for child in branch.children:visit(child)
 visit(layer.layer_collection)
 return [target for target in targets if target.name in allowed
         and not target.hide_viewport and not target.hide_get(view_layer=layer)]


def sync_preview_members(c,space,visible):
 if space.local_view:
  members=set(visible)
  for obj in c.view_layer.objects:
   obj.local_view_set(space,obj in members)
  c.view_layer.update()


def preview_frame_points(visible):
 geometry=[obj for obj in visible if obj.type in {'MESH','CURVE','SURFACE','META','FONT','CURVES','POINTCLOUD','VOLUME'}]
 support=__import__('support_display')
 return [point for obj in (geometry or visible) for point in support.frame_points(obj)]


def cluster_frame_points(c,s,obj):
 manager=__import__('material_manager')
 selection=manager.CLUSTER_SELECTION
 if not obj or obj.type!='MESH':
  return []
 evaluated=obj.evaluated_get(c.evaluated_depsgraph_get())
 if selection and selection[:2]==(c.scene,obj):
  return [point for triangle in manager.cluster_triangles(evaluated,selection[2]) for point in triangle]
 prefix=identity(obj)+':Cluster:'
 if s is None or not s.cursor.startswith(prefix):
  return []
 mesh=evaluated.data
 attribute=mesh.attributes.get(s.cursor[len(prefix):])
 if not attribute:
  return []
 if attribute.domain=='POINT':
  indices=[i for i,value in enumerate(attribute.data) if value.value]
 else:
  elements={'EDGE':mesh.edges,'FACE':mesh.polygons}.get(attribute.domain,())
  indices={i for element,value in zip(elements,attribute.data) if value.value for i in element.vertices}
 return [evaluated.matrix_world @ mesh.vertices[i].co for i in indices]


def frame_selection(c,s):
 preview(c,s,c.scene.objects.get(s.focus),frame_cluster=True)


def preview(c,s,obj=None,*,frame_cluster=False):
 if s.tree_only:
  s.focus=obj.name if obj else ''
  s.visible_preview=()
  s.area.tag_redraw()
  return
 space=s.space;region=next(r for r in s.area.regions if r.type=='WINDOW')
 targets=preview_targets(c,obj)
 visible=visible_preview_targets(c,targets)
 rig_view=bool(obj and any(target.get('openxsi_camera_role') for target in visible))
 space.overlay.show_extras=rig_view;space.overlay.show_relationship_lines=rig_view
 s.visible_preview=tuple(target.name for target in visible)
 if visible:
  if not space.local_view and c.mode=='OBJECT':
   # localview initially uses selection. Restore scene selection immediately.
   selected=list(c.selected_objects);active=c.view_layer.objects.active
   for old in c.view_layer.objects:old.select_set(False)
   visible[0].select_set(True);c.view_layer.objects.active=visible[0];bpy.ops.view3d.localview(frame_selected=False)
   for old in c.view_layer.objects:old.select_set(False)
   for old in selected:
    if old.name in c.view_layer.objects:old.select_set(True)
   c.view_layer.objects.active=active
  sync_preview_members(c,space,visible)
  points=cluster_frame_points(c,s,obj) if frame_cluster and obj in visible else []
  points=points or preview_frame_points(visible) or [Vector((0,0,0))]
  lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)));center=(lo+hi)/2;radius=max(.5,(hi-lo).length/2)
  rv=space.region_3d;rv.view_perspective='ORTHO';rv.view_location=center;rv.view_distance=radius*2.8;rv.update()
  from bpy_extras.view3d_utils import region_2d_to_location_3d
  a=region_2d_to_location_3d(region,rv,(region.width/2,region.height/2),center);b=region_2d_to_location_3d(region,rv,(region.width/2+100,region.height/2),center)
  rv.view_location=center-(b-a)*(tree_width(region,s)/200);rv.update()
 else:sync_preview_members(c,space,())
 s.focus=obj.name if obj else '';s.area.tag_redraw()

def preview_wire_indices(mesh, include_surface=True):
 import numpy as np
 edge_count=len(mesh.edges)
 loop_edges=np.empty(len(mesh.loops),dtype=np.int32)
 mesh.loops.foreach_get('edge_index',loop_edges)
 boundary=np.bincount(loop_edges,minlength=edge_count)==1
 endpoints=np.empty(edge_count*2,dtype=np.int32)
 mesh.edges.foreach_get('vertices',endpoints)
 endpoints=endpoints.reshape(-1,2)
 return endpoints[~boundary].ravel() if include_surface else endpoints[:0].ravel(), endpoints[boundary].ravel()

def shaded_selection_wire_color(c,s,obj):
 key=identity(obj)
 cluster=__import__('material_manager').CLUSTER_SELECTION
 cluster_selected=bool(cluster and cluster[:2]==(c.scene,obj))
 component_row=(s.cursor==key+':Data' or s.cursor.startswith(
  tuple(key+suffix for suffix in (':Clusters',':Cluster:',':ImportedCluster:',':VG:'))))
 if obj.mode=='EDIT' or cluster_selected or component_row:
  return (.56,.75,.76,1)
 if obj.select_get(view_layer=c.view_layer):
  return (1,1,1,1)
 return None


def draw_preview_wire():
 import gpu
 from gpu_extras.batch import batch_for_shader
 import texture_display

 c=bpy.context
 import layout_state

 if not c.area or layout_state.is_toolbar(c.area):
  return
 if c.screen.as_pointer() in __import__('footer_controls').LAYOUT_TRANSITIONS:
  return
 import numpy as np
 s=state(c.area)
 mode=texture_display.label(c.space_data)
 if mode not in ('Wireframe','Shaded','Textured'):
  return
 if s:
  if s.tree_only:return
  objects=[c.scene.objects.get(name) for name in getattr(s,'visible_preview',())]
 else:
  if not c.screen.get('openxsi_left_toolbar',False):
   return
  objects=c.visible_objects
 objects=[obj for obj in objects if obj and obj.type=='MESH'
          and obj.visible_get(view_layer=c.view_layer,viewport=c.space_data)]
 if not objects:return
 from ice_imported_topology import source_name
 selected_names={obj.name for obj in __import__('viewport_behavior').selected(c)}
 depsgraph=c.evaluated_depsgraph_get()
 depth=gpu.state.depth_test_get()
 projection=gpu.matrix.get_projection_matrix()
 biased=projection.copy()
 biased[2]=projection[2]-projection[3]*.00015
 shaded_bias=projection.copy()
 shaded_bias[2]=projection[2]-projection[3]*.00001
 try:
  gpu.matrix.load_projection_matrix(biased)
  gpu.state.depth_test_set('LESS_EQUAL')
  shader=gpu.shader.from_builtin('UNIFORM_COLOR')
  shader.bind()
  for obj in objects:
   surface_color=None
   owner_name=source_name(obj)
   is_selected=(obj.name in selected_names) or (owner_name!=obj.name and owner_name in selected_names) or obj.select_get(view_layer=c.view_layer)
   if owner_name!=obj.name and owner_name in selected_names:
    surface_color=(1,1,1,1)
   elif s and mode=='Textured':
    surface_color=(1,1,1,1)
   elif s and mode=='Shaded':
    surface_color=shaded_selection_wire_color(c,s,obj)
   show_boundary=is_selected
   if surface_color is None and not show_boundary:continue
   evaluated=obj.evaluated_get(depsgraph)
   mesh=evaluated.data
   vertices=mesh.vertices
   surface,boundary=preview_wire_indices(mesh,include_surface=surface_color is not None)
   lines=[(surface,surface_color)]+([(boundary,(.04,.72,.74,1))] if show_boundary else [])
   if not any(idx.size for idx,_col in lines):continue
   coordinates=np.empty(len(vertices)*3,dtype=np.float32)
   vertices.foreach_get('co',coordinates)
   coordinates=coordinates.reshape(-1,3)
   matrix=np.asarray(evaluated.matrix_world,dtype=np.float32)
   for indices,color in lines:
    if indices.size:
     gpu.matrix.load_projection_matrix(shaded_bias if mode=='Shaded' and indices is surface else biased)
     shader.uniform_float('color',color)
     batch_for_shader(shader,'LINES',{'pos':coordinates[indices] @ matrix[:3,:3].T + matrix[:3,3]}).draw(shader)
 finally:
  gpu.matrix.load_projection_matrix(projection)
  gpu.state.depth_test_set(depth)


def scope_menu_rows():
 return [(label,shortcut,action) for heading,entries in explorer_scopes.GROUPS
         for label,shortcut,action in [(heading,'',None)]+[(name,key,name) for name,key,enabled in entries if enabled]]


def scope_menu_pitch(height):
 return min(20,max(12,(height-29)/len(scope_menu_rows())))


def tree_width(region,s):return region.width if s.tree_only else max(190,min(region.width*.64,region.width*s.width))
def restore(c,s,save=True):
 b=s.backup;space=s.space
 if space.local_view and not b['was_local']:bpy.ops.view3d.localview(frame_selected=False)
 elif space.local_view:
  for o in c.view_layer.objects:o.local_view_set(space,o.name in b['local'])
 rv=space.region_3d;rv.view_location=b['location'];rv.view_rotation=b['rotation'];rv.view_distance=b['distance'];rv.view_perspective=b['perspective'];space.shading.type=b['shading'];space.show_gizmo=b['gizmo']
 if 'color_type' in b:space.shading.color_type=b['color_type']
 if 'light' in b:space.shading.light=b['light']
 for k,v in b['overlays'].items():setattr(space.overlay,k,v)
 STATE.pop(space.as_pointer(),None)
 if save:
  markers=json.loads(c.screen.get(MARKER,'{}'));markers.pop(str(slot(c.screen,c.area)),None);c.screen[MARKER]=json.dumps(markers)
 s.area.tag_redraw()

def ensure_fonts():
 global FONT,ITALIC,FONT_READY
 from pathlib import Path
 # The viewport theme can unload and replace its own BLF font IDs.
 # Keep the Explorer regular face independent of that lifecycle.
 FONT=0
 italic=Path('C:/Windows/Fonts/ariali.ttf')
 ITALIC=blf.load(str(italic)) if italic.is_file() else FONT
 if ITALIC<0:ITALIC=FONT
 FONT_READY=True

def draw():
 c=bpy.context;s=state(c.area)
 if not s or c.region.type!='WINDOW':return
 # Theme/font repairs can recycle BLF IDs after this module registers.
 if not FONT_READY:ensure_fonts()
 import xsi_layout as ui
 rect,rounded,poly=ui.gpu_shapes();scale=c.preferences.system.ui_scale or 1;w=c.region.width/scale;h=c.region.height/scale;tw=tree_width(c.region,s)/scale;s.hits=[];s.body=[]
 def box(x,y,width,height,color):rect(x*scale,(h-y-height)*scale,(x+width)*scale,(h-y)*scale,color)
 def text(x,y,value,color=(.05,.05,.05,1),italic=False,width=None):
  f=ITALIC if italic else FONT
  blf.size(f,12*scale)
  if f!=FONT and blf.dimensions(f,'M')[0]<=0:
   f=FONT;blf.size(f,12*scale)
  blf.disable(f,blf.CLIPPING);blf.disable(f,blf.ROTATION);blf.color(f,*color);value=str(value)
  if width:
   while value and blf.dimensions(f,value)[0]>max(0,width)*scale:value=value[:-2]+'…' if len(value)>2 else ''
  blf.position(f,x*scale,(h-y-13)*scale,0);blf.draw(f,value)
 def button(x,width,label,action,on=False):
  box(x,1,width-1,23,(.55,.55,.55,1) if on else (.70,.69,.68,1));box(x,1,width-1,1,(.85,.85,.85,1));box(x,23,width-1,1,(.43,.43,.43,1));text(x+5,5,label,width=width-8);s.hits.append((x,0,x+width,25,action))
 box(0,0,w,26,(.66,.65,.64,1));box(0,26,tw,h-26,(.663,.659,.655,1));box(tw-2,25,3,h-25,(.38,.38,.38,1));box(tw+1,25,1,h-25,(.8,.8,.8,1))
 button(1,80,s.scope_label+' ▾','scope');button(81,47,'View ▾','treeview');button(128,max(60,tw-176),s.filter+' ▾','filter');button(tw-48,23,'L','scope_lock',s.scope_locked);button(tw-25,23,'U','scope_update')
 x=tw+3
 viewer_end=w-86 if c.screen.show_fullscreen else w
 for width,label,action in [(58,'Viewer ▾','viewer'),(45,'View ▾','view'),(45,'Show ▾','show'),(23,'X','X'),(23,'Y','Y'),(23,'Z','Z'),(23,'●' if s.lock else '○','lock'),(23,'↻','refresh'),(90,__import__('texture_display').label(s.space)+' ▾','shading'),(22,'?','help')]:
  if x+width<viewer_end:button(x,width,label,action,s.lock and action=='lock');x+=width
 if c.screen.show_fullscreen:button(w-82,80,'Restore','restore_layout')
 y0=30
 if s.finding or s.find:text(5,29,'Find: '+s.find+('|' if s.finding else ''),width=tw-10);y0+=23
 items=rows(c,s);visible=max(1,int((h-y0-3)/19));s.offset=max(0,min(s.offset,max(0,len(items)-visible)))
 future={};siblings={}
 for j in range(len(items)-1,-1,-1):
  d=items[j]['depth'];siblings[j]=d in future
  for k in [k for k in future if k>d]:future.pop(k)
  future[d]=j
 ancestors={}
 for j in range(s.offset):ancestors[items[j]['depth']]=j
 cluster_selection=__import__('material_manager').CLUSTER_SELECTION
 cluster_owner=cluster_selection[1] if cluster_selection and cluster_selection[0]==c.scene else None
 for i,item in enumerate(items[s.offset:s.offset+visible]):
  y=y0+i*19;depth=item['depth'];x=8+depth*18;obj=c.scene.objects.get(item['obj'])
  owner_row=item['kind']=='OBJECT' and obj is not None and obj==cluster_owner
  if item['kind']=='Imported Polygon Cluster':
   selected=cluster_selection==(c.scene,obj,bpy.data.materials.get(item['data']))
  else:
   selected=(item['key']==s.cursor) or item['kind']=='OBJECT' and obj and (obj.select_get() or obj in __import__('viewport_behavior').remembered(c))
  ancestors[depth]=s.offset+i
  for level in range(depth):
   has_next=siblings.get(ancestors.get(level+1,-1),False)
   if level+1<depth and not has_next:continue
   xx=8+level*18;end=y+19 if has_next else y+10
   for yy in range(int(y),int(end),3):box(xx+3,yy,1,1,(.28,.28,.28,1))
  if depth:
   for xx in range(int(x-15),int(x),3):box(xx,y+9,1,1,(.30,.30,.30,1))
  if item['expand']:
   box(x,y+5,8,8,(.72,.71,.70,1));box(x,y+5,8,1,(.22,.22,.22,1));box(x,y+12,8,1,(.22,.22,.22,1));box(x,y+5,1,8,(.22,.22,.22,1));box(x+7,y+5,1,8,(.22,.22,.22,1));box(x+2,y+8,4,1,(.06,.06,.06,1))
   if item['key'] not in s.expanded:box(x+4,y+6,1,5,(.06,.06,.06,1))
  kind=item['kind'];color=(.1,.1,.1,1)
  if kind=='ROOT':color=(.03,.4,.02,1)
  elif kind.startswith('Region:'):color=REGION_COLORS[kind.split(':',1)[1]]
  elif kind=='OBJECT' and obj:
   color={'Camera':(.09,.20,.63,1),'Light':(.63,.27,.04,1),
          'Support':(.03,.4,.02,1)}.get(object_category(obj),color)
  elif kind=='Modifiers' and item['label'].endswith(' (disabled)'):color=(.38,.38,.38,1)
  from explorer_icons import draw as draw_icon
  def icon_poly(points,color):poly([(px*scale,(h-py)*scale) for px,py in points],color)
  draw_icon(box,icon_poly,text,x+12,y+2,'OBJECT' if kind=='Pass Object' else kind,obj,
            item.get('viewport_hidden',False) or bool(kind in {'OBJECT','Group Member'} and obj and hidden_badge(obj)))
  label=item['label'];label_x=x+27
  if label_x>=tw-8:continue
  if owner_row or selected:
   fill=(.49,.72,.81,1) if owner_row else (.96,.96,.96,1)
   box(label_x-2,y+1,max(0,min(tw-label_x-2,len(label)*7+4)),17,fill)
  text(label_x,y+1,label,color,item['shared'] or kind=='Display',tw-label_x-5);s.body.append((0,y,tw-3,y+19,item,x))
 if len(items)>visible:
  box(tw-7,y0,4,h-y0-3,(.57,.57,.57,1));box(tw-7,y0+(h-y0-3)*s.offset/len(items),4,max(12,(h-y0-3)*visible/len(items)),(.35,.35,.35,1))
 if not s.tree_only:
  ui.draw_view_frame(c,origin=((tw+23)*scale,45*scale))
  text(tw+8,h-23,'Result',(.95,.95,.95,1))
  if s.focus:
   obj=c.scene.objects.get(s.focus)
   if not obj:text(tw+12,35,'Object no longer exists')
   elif not getattr(s,'visible_preview',()):text(tw+12,35,'Hidden in current view')
 if s.rename:text(5,h-22,'Rename: '+s.rename[1]+'|',width=tw-10)
 if s.scope_menu:
  pitch=scope_menu_pitch(h)
  for index,(label,shortcut,action) in enumerate(scope_menu_rows()):
   y=26+index*pitch
   active=action==s.scope_label
   box(1,y,164,pitch,(.55,.61,.67,1) if not action else ((.79,.86,.92,1) if active else (.88,.89,.90,1)))
   text(10,y+(pitch-15)/2,label,italic=action==s.previous_scope and not active)
   if shortcut:text(144,y+(pitch-15)/2,shortcut)
 if s.menu:
  x,y,options=s.menu
  for i,(label,action) in enumerate(options):box(x,y+i*22,210,22,(.80,.79,.78,1));text(x+7,y+i*22+4,label,width=194)

def inspect(c,item):
 global LAST_INSPECT
 if item['kind'] in {'Pass','Pass Options','Pass Framebuffers','Pass Visibility','Pass Environment','Pass Scene'}:
  name=item['data'];tab={'Pass Visibility':'VISIBILITY','Pass Environment':'SHADERS','Pass Scene':'SCENE'}.get(item['kind'],'OUTPUT');window=c.window;area=c.area
  def open_pass():
   with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
    __import__('pass_manager').activate(bpy.context,name);bpy.ops.openxsi.pass_settings('INVOKE_DEFAULT',tab=tab)
  bpy.app.timers.register(open_pass,first_interval=.01);return
 if item['kind'] in {'Object Group','Group Member'}:
  group=bpy.data.collections.get(item['data'])
  if group:
   obj=group.get('openxsi_component_object') or next(iter(group.objects),None);session=state(c.area)
   if session and obj:
    if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
    preview(c,session,obj)
   bpy.ops.openxsi.object_group(action='SELECT',group=group.name)
  return
 obj=c.scene.objects.get(item['obj'])
 if not obj:return
 if item['kind']=='Modifiers':
  modifier=obj.modifiers.get(item['data'])
  if modifier:
   for identifier,record in obj.get('openxsi_operators',{}).items():
    if record['uid']==modifier.persistent_uid:
     bpy.ops.openxsi.inspect_model_operator('INVOKE_DEFAULT',object_name=obj.name,identifier=identifier);return
 if item['kind'].startswith('Region:'):
  bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',object_name=obj.name,section='Construction Regions');return
 if item['kind']=='Particle Node':
  __import__('emission_tree_view').inspect(c,obj,item['data']);return
 if item['kind'] in {'Particle Stage','Particle Tree','Particle Reference','Mixer','Mixer Folder','Mixer Track','Mixer Clip'}:return
 if item['kind'] in {'Data','Geometry','Generator','OBJECT'}:
  if __import__('null_parameters').editable(obj):
   __import__('primitive_canvas').open_editor(c,obj);return
  if __import__('emission_tree_view').applies(obj):
   __import__('object_settings').open_point_cloud_general(c,obj);return
  import ice_workflows
  if obj.get('openxsi_fk_control') or ice_workflows.bend_modifier(obj):
   ice_workflows.show_properties(c,obj);return
  if obj.type=='POINTCLOUD' and obj.get('openxsi_pointcloud_shape'):
   import point_cloud_options
   if obj['openxsi_pointcloud_shape'] in point_cloud_options.SCHEMAS:point_cloud_options.open_editor(c,obj);return
  route=obj.get('openxsi_live_primitive_route')
  if route:
   import live_primitive_properties
   if route in live_primitive_properties.ROUTES:live_primitive_properties.open_editor(c,obj,route);return
  if obj.type=='LIGHT':
   if __import__('redshift_light_ppg').is_redshift_light(obj):
    win_ptr=c.window.as_pointer() if c.window else 0;obj_name=obj.name
    def open_rs_light():
     try:
      wm=bpy.context.window_manager
      win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
      if win is None or not win.screen:return None
      tgt=(win.scene or bpy.context.scene).objects.get(obj_name)
      src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
      reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
      if tgt and reg:
       with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
        __import__('redshift_light_ppg').open_rs_light_ppg(bpy.context,tgt)
     except Exception:
      import traceback;traceback.print_exc()
     return None
    bpy.app.timers.register(open_rs_light,first_interval=.05);return
   if __import__('light_parameters').editable(obj):
    __import__('light_parameters').adopt(obj);__import__('primitive_canvas').open_editor(c,obj);return
  if obj.type=='CAMERA' and obj.data.type in {'PERSP','ORTHO'} and not obj.library and not obj.data.library and not obj.override_library and not obj.data.override_library:
   __import__('camera_parameters').adopt(obj);__import__('primitive_canvas').open_editor(c,obj);return
  if obj.get('openxsi_geometry_preset'):__import__('primitive_canvas').open_editor(c,obj);return
  if obj.get('openxsi_text_params'):
   if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
   __import__('text_canvas').open_editor(c,obj);return
  if obj.get('openxsi_lattice'):bpy.ops.openxsi.lattice('INVOKE_DEFAULT',object_name=obj.name);return
  if obj.get('openxsi_sphere'):bpy.ops.openxsi.sphere_parameters('INVOKE_DEFAULT',object_name=obj.name);return
  if obj.get('openxsi_primitive') or __import__('object_settings').adopt_blender_cube(obj):
   __import__('primitive_canvas').open_editor(c,obj);return
  if item['kind']=='OBJECT':__import__('object_settings').open_general(c,obj);return
 if item['kind']=='Component Cluster':
  if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  __import__('viewport_behavior').select_logical(c,[obj],obj);bpy.ops.openxsi.component_cluster(action='SELECT',cluster=item['data']);return
 if item['kind'] in {'Shader','Material'}:
  material,sep,node=item['data'].partition('\n')
  LAST_INSPECT=dict(object=obj.name,material=material,node=node)
  # Open our authentic Softimage Shader/Material PPG directly instead of Blender's invoke_popup!
  win_ptr=c.window.as_pointer() if c.window else 0
  mat_nm=material;nd_nm=node
  def open_mat_ppg():
   try:
    wm=bpy.context.window_manager
    win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
    mat_obj=bpy.data.materials.get(mat_nm)
    if win is None or not win.screen or mat_obj is None:return None
    src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
    reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
    if reg:
     nt=mat_obj.node_tree if mat_obj.use_nodes else None
     nd_obj=nt.nodes.get(nd_nm) if (nt and nd_nm) else None
     with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
      __import__('shader_node_ppg').open_node_ppg(bpy.context,mat_obj,nd_obj)
   except (ReferenceError,RuntimeError):pass
   return None
  bpy.app.timers.register(open_mat_ppg,first_interval=.03)
  return
 if item['kind']=='Light Shader' and obj.type=='LIGHT' and __import__('redshift_light_ppg').is_redshift_light(obj):
  win_ptr=c.window.as_pointer() if c.window else 0;obj_name=obj.name
  def open_rs_light_sh():
   try:
    wm=bpy.context.window_manager
    win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
    if win is None or not win.screen:return None
    tgt=(win.scene or bpy.context.scene).objects.get(obj_name)
    src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
    reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
    if tgt and reg:
     with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
      __import__('redshift_light_ppg').open_rs_light_ppg(bpy.context,tgt)
   except Exception:
    import traceback;traceback.print_exc()
   return None
  bpy.app.timers.register(open_rs_light_sh,first_interval=.05);return
 if item['kind'] in {'Light Shader','Associated Models'}:
  __import__('light_properties').inspect(c,obj,item['kind'],item['data']);return
 if item['kind']=='Light Receiver':
  select(c,obj);return
 if item['kind'] in {'Redshift_Matte_Parameters','Redshift_Mesh_Parameters'} and obj is not None:
  now_t=time.monotonic()
  last_t=getattr(inspect,'_last_rs_open',0.0)
  if now_t-last_t<0.18:return
  inspect._last_rs_open=now_t
  win_ptr=c.window.as_pointer() if c.window else 0
  obj_name=obj.name;is_matte=(item['kind']=='Redshift_Matte_Parameters')
  def open_rs_obj_ppg():
   try:
    wm=bpy.context.window_manager
    win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
    if win is None or not win.screen:return None
    sc_now=win.scene or bpy.context.scene
    tgt=sc_now.objects.get(obj_name) if sc_now else None
    src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
    if src_area is None:
     for w2 in wm.windows:
      if w2.screen:
       src_area=max((a for a in w2.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
       if src_area is not None:win=w2;break
    reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
    if tgt and reg:
     with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
      if is_matte:__import__('redshift_matte_ppg').open_matte_ppg(bpy.context,tgt)
      else:__import__('redshift_mesh_ppg').open_mesh_ppg(bpy.context,tgt)
   except Exception:
    import traceback;traceback.print_exc()
   return None
  bpy.app.timers.register(open_rs_obj_ppg,first_interval=.06)
  return
 if item['kind'] in {'Camera Display','Camera Rotoscopy'}:
  op_name='display_options_dialog' if item['kind']=='Camera Display' else 'rotoscopy_options_dialog'
  window=c.window;src_area=c.area;cam_name=obj.name if obj and obj.type=='CAMERA' else ''
  def open_cam_ppg():
   try:
    views=[a for a in window.screen.areas if a.type=='VIEW_3D' and not __import__('layout_state').is_toolbar(a)]
    target=next((a for a in views if a.spaces.active.region_3d and a.spaces.active.region_3d.view_perspective=='CAMERA' and (not cam_name or (a.spaces.active.camera or window.scene.camera) and ((a.spaces.active.camera if a.spaces.active.use_local_camera else window.scene.camera).name==cam_name))),None) or next((a for a in views if a.spaces.active.region_3d and a.spaces.active.region_3d.view_perspective=='CAMERA'),src_area)
    reg=next((r for r in target.regions if r.type=='WINDOW'),None)
    if reg:
     with bpy.context.temp_override(window=window,area=target,region=reg,space_data=target.spaces.active):
      getattr(bpy.ops.openxsi,op_name)('INVOKE_DEFAULT')
   except (ReferenceError,RuntimeError):pass
   return None
  bpy.app.timers.register(open_cam_ppg,first_interval=.01)
  return
 section={'UV Map':'Data','UV Cluster':'Data','Geometry':'Data','Shader':'Materials','Approximation':'Modifiers','Shapes':'Data'}.get(item['kind'],item['kind'])
 if section=='OBJECT':section='Kinematics'
 if not bpy.app.background and section in {'Constraint','Constraints'}:
  win_ptr=c.window.as_pointer() if c.window else 0
  obj_name=obj.name
  def _open_con_ppg():
   try:
    wm=bpy.context.window_manager
    win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
    if win is None or not win.screen:return None
    tgt=(win.scene or bpy.context.scene).objects.get(obj_name)
    src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
    reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
    if tgt and reg:
     win.view_layer.objects.active=tgt
     with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
      __import__('rigging_ppg').open_constraint_ppg(bpy.context,tab='ACTIVE')
   except Exception:pass
   return None
  bpy.app.timers.register(_open_con_ppg,first_interval=.03)
  return
 if not bpy.app.background and section in {'Kinematics','Local Transform','Global Transform','Visibility','Camera Visibility','Display','Modifiers'}:
  win_ptr=c.window.as_pointer() if c.window else 0
  obj_name=obj.name;sec_tab=section
  def _open_obj_ppg():
   try:
    wm=bpy.context.window_manager
    win=next((w for w in wm.windows if w.as_pointer()==win_ptr),None) or (wm.windows[0] if wm.windows else None)
    if win is None or not win.screen:return None
    tgt=(win.scene or bpy.context.scene).objects.get(obj_name)
    src_area=max((a for a in win.screen.areas if a.type=='VIEW_3D'),key=lambda a:a.width*a.height,default=None)
    reg=next((r for r in src_area.regions if r.type=='WINDOW'),None) if src_area else None
    if tgt and reg:
     with bpy.context.temp_override(window=win,screen=win.screen,area=src_area,region=reg):
      if tgt.type=='ARMATURE' and sec_tab=='Kinematics':
       __import__('rigging_ppg').open_chain_ppg(bpy.context,tgt)
      else:
       __import__('softimage_submenus').open_object_ppg(bpy.context,tgt,sec_tab)
   except Exception:pass
   return None
  bpy.app.timers.register(_open_obj_ppg,first_interval=.03)
  return
 if not bpy.app.background and section=='World':
  try:
   if __import__('redshift_environment_ppg').open_rs_env_ppg(c)=={'FINISHED'}:return
  except Exception:pass
 bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',object_name=obj.name,section=section)

class OPENXSI_OT_xsi_explorer(bpy.types.Operator):
 tree_only:bpy.props.BoolProperty(options={'SKIP_SAVE'})
 bl_idname='openxsi.xsi_explorer';bl_label='XSI Explorer';bl_description='Embedded scene/property tree and live 3D viewer'
 def invoke(self,c,event):
  if c.area.width<260 or c.area.height<150 or c.area.type in {'TOPBAR','STATUSBAR'} or __import__('right_panel').is_right(c):
   import layout_state
   views=[a for a in layout_state.views(c.screen) if a.width>260]
   if not views:return {'CANCELLED'}
   area=max(views,key=lambda a:(-a.y,a.x))
   with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):return bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT',tree_only=self.tree_only)
  if c.area.type!='VIEW_3D':
   # Replacing an existing Explorer/Outliner changes this viewport in place.
   # Narrow MCP/toolbar areas above still dispatch to viewport D.
   area=c.area;area.type='VIEW_3D';space=area.spaces.active
   space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_tool_header=False;space.show_gizmo_navigate=False
   with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):return bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT',tree_only=self.tree_only)
  if state(c.area):return {'FINISHED'}
  markers=json.loads(c.screen.get(MARKER,'{}'));key=str(slot(c.screen,c.area));s=State(c,markers.get(key));s.tree_only=self.tree_only;STATE[c.space_data.as_pointer()]=s;self.ptr=c.space_data.as_pointer();self.session=s;markers[key]=s.backup;c.screen[MARKER]=json.dumps(markers);space=s.space;space.shading.type='WIREFRAME';space.show_gizmo=False
  for name in ['show_floor','show_ortho_grid','show_text','show_relationship_lines','show_cursor','show_axis_x','show_axis_y','show_axis_z']:setattr(space.overlay,name,False)
  space.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2);preview(c,s,c.active_object);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,event):
  if __import__('viewport_divider').owns(c.window,event):return {'PASS_THROUGH'}
  s=STATE.get(self.ptr)
  if not s or s is not self.session:return {'FINISHED'}
  if state(c.area) is not s or not c.region or c.region.type!='WINDOW':return {'PASS_THROUGH'}
  # A modal handler can keep its original region in context when the pointer
  # moves over another editor. Use window coordinates for input ownership.
  region=c.region
  inside=(region.x<=event.mouse_x<region.x+region.width
          and region.y<=event.mouse_y<region.y+region.height)
  if not inside and not s.drag:
   return {'PASS_THROUGH'}
  s.area=c.area
  scale=c.preferences.system.ui_scale or 1;x=(event.mouse_x-region.x)/scale;y=(region.y+region.height-event.mouse_y)/scale;tw=tree_width(region,s)/scale;s.area.tag_redraw()
  if s.drag:
   if event.type=='MOUSEMOVE':s.width=max(.20,min(.64,event.mouse_region_x/c.region.width));return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='RELEASE':s.drag=False;preview(c,s,c.scene.objects.get(s.focus) if s.focus else None);return {'RUNNING_MODAL'}
  if s.rename and event.value=='PRESS':
   if event.type=='ESC':s.rename=None
   elif event.type in {'RET','NUMPAD_ENTER'}:
    obj=c.scene.objects.get(s.rename[0]);value=s.rename[1].strip()
    if obj and value and not obj.library:obj.name=value;s.focus=obj.name
    s.rename=None
   elif event.type=='BACK_SPACE':s.rename[1]=s.rename[1][:-1]
   elif event.unicode:s.rename[1]+=event.unicode
   return {'RUNNING_MODAL'}
  if s.finding and event.value=='PRESS':
   if event.type=='ESC':s.find='';s.finding=False
   elif event.type in {'RET','NUMPAD_ENTER'}:s.finding=False
   elif event.type=='BACK_SPACE':s.find=s.find[:-1]
   elif event.unicode:s.find+=event.unicode
   s.offset=0;return {'RUNNING_MODAL'}
  if s.scope_menu:
   if event.type=='ESC' and event.value=='PRESS':
    s.scope_menu=False
    return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='PRESS':
    index=int((y-26)//scope_menu_pitch(c.region.height/scale))
    entries=scope_menu_rows()
    s.scope_menu=False
    if 1<=x<165 and 0<=index<len(entries):
     label=entries[index][2]
     if label:explorer_scopes.activate(c,s,label)
    return {'RUNNING_MODAL'}
   return {'RUNNING_MODAL'}
  if s.menu:
   if event.type=='ESC':s.menu=None;return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='PRESS':
    xx,yy,options=s.menu;i=int((y-yy)/22);action=options[i][1] if xx<=x<xx+210 and 0<=i<len(options) else '';s.menu=None
    if action:self.action(c,s,action)
    return {'RUNNING_MODAL'}
  if not s.tree_only and event.type=='MOUSEMOVE':
   __import__('navigation_widget').update_hover(c,event)
  if not s.tree_only and event.type=='LEFTMOUSE' and event.value=='PRESS':
   nav=__import__('navigation_widget')
   if nav.available(c.area,c.region,scale) and nav.hit(c.area,c.region,event.mouse_region_x,event.mouse_region_y,scale):
    nav.update_hover(c,event)
    bpy.ops.openxsi.navigation_widget('INVOKE_DEFAULT')
    return {'RUNNING_MODAL'}
  if __import__('support_pick').click(c,event):return {'RUNNING_MODAL'}
  # Viewer navigation owns these keys only over the right-hand image pane.
  if x>tw+5 and y>26 and not (event.ctrl or event.alt or event.shift):
   if event.type in {'O','Z'} and event.value=='PRESS' and not event.is_repeat:
    s.keyboard=False
    bpy.ops.openxsi.navigate('INVOKE_DEFAULT',mode='ORBIT' if event.type=='O' else 'PAN')
    return {'RUNNING_MODAL'}
   if event.type=='C' and event.value=='PRESS' and not event.is_repeat:
    s.keyboard=False
    if c.active_object:
     __import__('coordinates').invoke_transform(c,'ROTATE',__import__('transform_panel').axes(c.scene,'ROTATE'))
    return {'RUNNING_MODAL'}
   if event.type=='F' and event.value=='PRESS':
    frame_selection(c,s)
    return {'RUNNING_MODAL'}
  if event.type=='RIGHTMOUSE' and event.value=='PRESS':
   if any(v[4]=='scope' and v[0]<=x<v[2] and v[1]<=y<v[3] for v in s.hits):
    self.action(c,s,'scope');return {'RUNNING_MODAL'}
  if c.mode=='OBJECT' and event.type=='H' and event.value=='PRESS' and not event.ctrl and not event.shift and 0<=x<c.region.width/scale and 0<=y<c.region.height/scale:
   if event.alt:bpy.ops.openxsi.visibility(action='SHOW')
   else:bpy.ops.openxsi.toggle_visibility()
   return {'RUNNING_MODAL'}
  if event.type=='MIDDLEMOUSE' and event.value=='PRESS' and 1<=x<81 and 0<=y<25:
   explorer_scopes.activate(c,s,s.previous_scope)
   return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if not s.tree_only and abs(x-tw)<5 and y>25:s.drag=True;return {'RUNNING_MODAL'}
   hit=next((v for v in s.hits if v[0]<=x<v[2] and v[1]<=y<v[3]),None)
   if hit:s.last_row_click=None;self.action(c,s,hit[4]);return {'RUNNING_MODAL'}
  if x<tw and y>25:
   if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:s.offset=max(0,s.offset+(3 if event.type=='WHEELDOWNMOUSE' else -3));return {'RUNNING_MODAL'}
   if event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'} and event.value in {'PRESS','DOUBLE_CLICK'}:
    previous=s.last_row_click;s.last_row_click=None
    hit=next((v for v in s.body if v[1]<=y<v[3]),None)
    if hit:
     item=hit[4];s.keyboard=True;s.cursor=item['key']
     if item['kind']!='Imported Polygon Cluster':__import__('material_manager').clear_cluster_selection(c)
     if event.type=='RIGHTMOUSE':
      if not s.lock:preview(c,s,c.scene.objects.get(item['obj']))
      options=[('Properties','inspect'),('Rename','rename'),('Frame','frame')]
      if item.get('members'):
       options=[('Show in Viewport','pass_visibility:viewport:1'),('Hide in Viewport','pass_visibility:viewport:0'),
                ('Enable in Render','pass_visibility:render:1'),('Hide in Render','pass_visibility:render:0')]
      elif item['kind'] in {'Object Group','Group Member'}:options=[(label,'group:'+action) for label,action in [('Select Members','SELECT'),('Hide Members','HIDE'),('Unhide Members','SHOW'),('Rename Group','RENAME'),('Delete Group','DELETE')]]
      elif item['kind']=='Modifiers' or item['kind'].startswith('Region:'):options=history_options(c.scene.objects.get(item['obj']),item)
      elif item['kind']=='Component Cluster':options=[(label,'cluster:'+action) for label,action in [('Select Members','SELECT'),('Hide Members','HIDE'),('Unhide Members','SHOW'),('Rename Cluster','RENAME'),('Delete Cluster','DELETE')]]
      s.menu=(max(0,min(x,tw-210)),max(26,min(y,c.region.height/scale-len(options)*22)),options);return {'RUNNING_MODAL'}
     if item['expand'] and hit[5]-2<=x<hit[5]+11:
      if item['key'] in s.expanded:s.expanded.remove(item['key'])
      else:s.expanded.add(item['key'])
     else:
      obj=c.scene.objects.get(item['obj'])
      double_click=event.value=='DOUBLE_CLICK'
      if event.type=='LEFTMOUSE' and not (event.shift or event.ctrl or event.alt or event.oskey):
       now=time.monotonic()
       interval=max(c.preferences.inputs.mouse_double_click_time/1000,0.55)
       double_click=double_click or bool(previous and previous[0]==item['key']
           and now-previous[1]<=interval and math.hypot(x-previous[2],y-previous[3])<=10)
       if not double_click:s.last_row_click=(item['key'],now,x,y)
      if item['kind']=='Pass Renderer':
       if 'redshift' in str(item.get('label','')).lower():
        window=c.window;area=c.area
        def open_rs_opts():
         try:
          reg=next((r for r in area.regions if r.type=='WINDOW'),None)
          if reg:
           with bpy.context.temp_override(window=window,area=area,region=reg):
            __import__('redshift_options_ppg').open_rs_options(bpy.context)
         except (ReferenceError,RuntimeError):pass
         return None
        bpy.app.timers.register(open_rs_opts,first_interval=.01)
       return {'RUNNING_MODAL'}
      if item['kind']=='Pass':
       __import__('pass_manager').activate(c,item['data'])
       if double_click:inspect(c,item)
       return {'RUNNING_MODAL'}
      if item['kind'] in {'Pass Options','Pass Framebuffers','Pass Visibility','Pass Environment','Pass Scene'}:inspect(c,item);return {'RUNNING_MODAL'}
      if item['kind'] in {'Redshift_Matte_Parameters','Redshift_Mesh_Parameters'}:
       if event.type=='LEFTMOUSE':
        inspect(c,item)
       return {'RUNNING_MODAL'}
      if item['kind'] in {'Object Group','Group Member'}:inspect(c,item);return {'RUNNING_MODAL'}
      if item['kind']=='Imported Polygon Cluster' and obj:
       material=bpy.data.materials.get(item['data'])
       if material:__import__('material_manager').select_usage(c,obj,material)
       if not s.lock:preview(c,s,obj)
       return {'RUNNING_MODAL'}
      if item['kind']=='OBJECT' and obj:
       try:select(c,obj,event.shift,event.ctrl,event.type=='MIDDLEMOUSE')
       except ValueError as e:self.report({'WARNING'},str(e))
       if event.ctrl and obj not in __import__('viewport_behavior').selected(c):
        obj=c.view_layer.objects.active
      if not s.lock:preview(c,s,obj)
      if double_click:inspect(c,item)
      elif item['kind']=='OBJECT' and event.type=='LEFTMOUSE':
       if not (event.shift or event.ctrl or event.alt or event.oskey) and __import__('emission_tree_view').applies(obj):
        reveal_particle_tree(s,obj)
       else:
        __import__('object_settings').follow(c,c.view_layer.objects.active)
    return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':s.keyboard=False;s.last_row_click=None
  if event.value=='PRESS' and (s.keyboard or event.ctrl and event.type=='F'):
   items=rows(c,s);index=next((i for i,v in enumerate(items) if v['key']==s.cursor),0)
   if not (event.ctrl or event.shift or event.alt) and event.type in explorer_scopes.SHORTCUTS:
    explorer_scopes.activate(c,s,explorer_scopes.SHORTCUTS[event.type]);return {'RUNNING_MODAL'}
   if event.ctrl and event.type=='F':s.finding=True;return {'RUNNING_MODAL'}
   if event.type in {'UP_ARROW','DOWN_ARROW','HOME','END'}:
    index=0 if event.type=='HOME' else len(items)-1 if event.type=='END' else max(0,min(len(items)-1,index+(1 if event.type=='DOWN_ARROW' else -1)));item=items[index];s.cursor=item['key'];s.offset=max(0,index-8)
    obj=c.scene.objects.get(item['obj'])
    if item['kind']=='OBJECT' and obj and c.mode=='OBJECT':select(c,obj)
    if not s.lock:preview(c,s,obj)
    if item['kind']=='OBJECT':__import__('object_settings').follow(c,c.view_layer.objects.active)
    return {'RUNNING_MODAL'}
   if event.type in {'RIGHT_ARROW','LEFT_ARROW'}:
    item=items[index]
    if event.type=='RIGHT_ARROW' and item['expand']:s.expanded.add(item['key'])
    elif item['key'] in s.expanded:s.expanded.discard(item['key'])
    elif index:
     parent=next((v for v in reversed(items[:index]) if v['depth']<item['depth']),items[0]);s.cursor=parent['key']
    return {'RUNNING_MODAL'}
   if event.type in {'RET','NUMPAD_ENTER'}:inspect(c,items[index]);return {'RUNNING_MODAL'}
   if event.type=='F2':s.rename=[items[index]['obj'],items[index]['label']];return {'RUNNING_MODAL'}
   if event.type=='F':frame_selection(c,s);return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}
 def action(self,c,s,action):
  if action=='help':
   __import__('openxsi_docs').open_help('xsi-explorer',context=c);return
  if action=='restore_layout':
   if c.screen.show_fullscreen:bpy.ops.screen.screen_full_area()
   return
  if action=='scope_lock':
   if s.scope_label=='Selection':
    s.scope_locked=not s.scope_locked
    if s.scope_locked:explorer_scopes.update_selection(c,s)
   return
  if action=='scope_update':
   if s.scope_label=='Selection' and s.scope_locked:explorer_scopes.update_selection(c,s)
   return
  if action=='capture_custom':
   s.custom_scope=[];explorer_scopes.activate(c,s,'Custom');return
  if action=='scope':
   s.scope_menu=True;return
  item=next((r for r in rows(c,s) if r['key']==s.cursor),None)
  if item and action.startswith('pass_visibility:') and item.get('members'):
   _,channel,visible=action.split(':')
   try:
    __import__('pass_manager').set_pass_visibility(c,item['pass_name'],item['members'],channel,visible=='1')
   except ValueError as exc:
    __import__('footer_controls').notice(c,str(exc))
   return
  if item and action.startswith('history:'):
   obj=c.scene.objects.get(item['obj'])
   if obj:
    name=action.split(':',1)[1]
    with c.temp_override(object=obj,active_object=obj,selected_objects=[obj]):
     if name=='FREEZE':
      bpy.ops.openxsi.explorer_freeze_modeling('INVOKE_DEFAULT',object_name=obj.name)
     elif name=='ENABLE_ALL':
      bpy.ops.openxsi.history(action=name)
     elif name=='DELETE':
      bpy.ops.openxsi.explorer_delete_operator('INVOKE_DEFAULT',object_name=obj.name,modifier_name=item['data'])
     else:
      bpy.ops.openxsi.history(action=name,modifier=item['data'])
   return
  if item and action.startswith('group:'):
   g=bpy.data.collections.get(item['data'])
   if g:bpy.ops.openxsi.object_group('INVOKE_DEFAULT',action=action.split(':')[1],group=g.name,name=g.name)
   return
  if item and action.startswith('cluster:'):
   obj=c.scene.objects.get(item['obj'])
   if obj:
    if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
    __import__('viewport_behavior').select_logical(c,[obj],obj);bpy.ops.openxsi.component_cluster('INVOKE_DEFAULT',action=action.split(':')[1],cluster=item['data'],name=item['label'])
   return
  menus={'treeview':[('Expand All','expand'),('Collapse All','collapse'),('Find...    Ctrl+F','find'),('Track Selection','track'),('Set Custom from Selection','capture_custom'),('Return to 3D View','close')],'filter':[(v,'filter:'+v) for v in ['All Except Params','Objects Only','Selected Objects']],'viewer':[('3D View','refresh'),('Inspect Selected Element','inspect')],'view':[('Frame Element','frame'),('Front','Y'),('Top','Z'),('Right','X')],'show':[('Wireframe','shade:WIREFRAME'),('Shaded','shade:SOLID'),('Textured','shade:TEXTURED')],'shading':[(v,'shade:'+k) for k,v in [('WIREFRAME','Wireframe'),('SOLID','Shaded'),('TEXTURED','Textured')]]}
  if action in menus:
   hit=next(v for v in s.hits if v[4]==action);s.menu=(min(hit[0],c.region.width/(c.preferences.system.ui_scale or 1)-212),26,menus[action]);return
  if action=='close':restore(c,s);return
  if action=='track':s.track=not s.track
  elif action=='lock':s.lock=not s.lock
  elif action=='find':s.finding=True
  elif action.startswith('filter:'):s.filter=action[7:];s.offset=0
  elif action=='expand':
   # Rebuild until all newly visible branches have been visited.
   for _ in range(64):
    previous=len(s.expanded);s.expanded.update(v['key'] for v in rows(c,s) if v['expand'])
    if len(s.expanded)==previous:break
  elif action=='collapse':s.expanded={'ROOT'};s.offset=0
  elif action=='inspect' and item:inspect(c,item)
  elif action=='rename' and item and item['kind']=='OBJECT':s.rename=[item['obj'],item['label']]
  elif action.startswith('shade:'):bpy.ops.openxsi.viewport_shading(shade=action[6:])
  elif action in {'X','Y','Z'}:
   bpy.ops.view3d.view_axis(type={'X':'RIGHT','Y':'FRONT','Z':'TOP'}[action]);preview(c,s,c.scene.objects.get(s.focus) if s.focus else None)
  elif action=='frame':frame_selection(c,s)
  elif action=='refresh':preview(c,s,c.scene.objects.get(s.focus) if s.focus else None)

def tick():
 live={a.spaces.active.as_pointer():(w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type=='VIEW_3D'}
 for key,s in list(STATE.items()):
  if key not in live:STATE.pop(key,None);continue
  w,a=live[key];s.window=w;s.area=a;obj=w.view_layer.objects.active
  tracking=s.track and not s.lock and obj and obj.name!=s.last_active
  focus=obj if tracking else (w.scene.objects.get(s.focus) if s.focus else None)
  if not s.lock and (focus or tracking):
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
    c=bpy.context
    names=tuple(target.name for target in visible_preview_targets(c,preview_targets(c,focus)))
    if tracking or names!=getattr(s,'visible_preview',()):preview(c,s,focus)
   if tracking:
    s.cursor=identity(obj);s.expanded.add(identity(obj))
  s.last_active=obj.name if obj else '';a.tag_redraw()
 return .3

@bpy.app.handlers.persistent
def before_save(_):
 live_wins=set(bpy.context.window_manager.windows)
 for s in list(STATE.values()):
  try:
   if s.window not in live_wins or not getattr(s.window,'workspace',None) or not s.window.screen or s.area not in set(s.window.screen.areas):
    continue
   reg=next((r for r in s.area.regions if r.type=='WINDOW'),None)
   if reg is None:
    continue
   with bpy.context.temp_override(window=s.window,area=s.area,region=reg):restore(bpy.context,s,save=False)
  except (ReferenceError,RuntimeError):pass


def reopen_saved():
 if bpy.app.background:return None
 for w in list(bpy.context.window_manager.windows):
  if w.screen.get('openxsi_scene_search') or w.screen.get('openxsi_floating_menu'):continue
  try:markers=json.loads(w.screen.get(MARKER,'{}'))
  except (ValueError,TypeError):continue
  import layout_state
  views=sorted([a for a in layout_state.views(w.screen) if a.width>260],key=lambda a:(-a.y,a.x))
  for key in markers:
   if not key.isdigit() or int(key)>=len(views):continue
   a=views[int(key)]
   if state(a):continue
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
    bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT')
 return None

@bpy.app.handlers.persistent
def after_save(_):
 if not bpy.app.timers.is_registered(reopen_saved):bpy.app.timers.register(reopen_saved,first_interval=.1)

@bpy.app.handlers.persistent
def before_load(_):
 # Loaded areas have new RNA identities; never reuse modal state from another file.
 STATE.clear()
 import layout_state,openxsi_blender
 layout_state.TOOLBAR_SPACES.clear();openxsi_blender.LABELS.clear()
 if bpy.app.timers.is_registered(reopen_saved):bpy.app.timers.unregister(reopen_saved)

@bpy.app.handlers.persistent
def after_load(_):
 if not bpy.app.timers.is_registered(reopen_saved):bpy.app.timers.register(reopen_saved,first_interval=.8)


class OPENXSI_OT_explorer_freeze_modeling(bpy.types.Operator):
 bl_idname='openxsi.explorer_freeze_modeling'
 bl_label='Freeze Modeling'
 object_name:bpy.props.StringProperty()
 def invoke(self,c,event):
  return c.window_manager.invoke_confirm(self,event)
 def execute(self,c):
  obj=c.scene.objects.get(self.object_name)
  if obj is None:return {'CANCELLED'}
  with c.temp_override(object=obj,active_object=obj,selected_objects=[obj]):
   return bpy.ops.openxsi.freeze_modeling()


class OPENXSI_OT_explorer_delete_operator(bpy.types.Operator):
 bl_idname='openxsi.explorer_delete_operator'
 bl_label='Delete Construction Operator'
 object_name:bpy.props.StringProperty()
 modifier_name:bpy.props.StringProperty()
 def invoke(self,c,event):
  return c.window_manager.invoke_confirm(self,event)
 def execute(self,c):
  obj=c.scene.objects.get(self.object_name)
  if obj is None or obj.modifiers.get(self.modifier_name) is None:return {'CANCELLED'}
  with c.temp_override(object=obj,active_object=obj):
   return bpy.ops.openxsi.history(action='DELETE',modifier=self.modifier_name)


def register():
 bpy.utils.register_class(OPENXSI_OT_explorer_freeze_modeling)
 bpy.utils.register_class(OPENXSI_OT_explorer_delete_operator)
 global HANDLE,WIRE_HANDLE,FONT,ITALIC
 from pathlib import Path
 path=Path('C:/Windows/Fonts/tahoma.ttf');FONT=blf.load(str(path)) if path.exists() else 0;path=Path('C:/Windows/Fonts/ariali.ttf');ITALIC=blf.load(str(path)) if path.exists() else FONT
 bpy.app.handlers.save_pre.append(before_save)
 bpy.app.handlers.save_post.append(after_save)
 bpy.app.handlers.load_pre.append(before_load)
 bpy.app.handlers.load_post.append(after_load)
 bpy.utils.register_class(explorer_scopes.OPENXSI_OT_explorer_scope)
 bpy.utils.register_class(explorer_scopes.OPENXSI_MT_explorer_scope)
 bpy.utils.register_class(OPENXSI_OT_xsi_explorer);HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(tick,first_interval=.3,persistent=True)
 WIRE_HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw_preview_wire,(),'WINDOW','POST_VIEW')

def unregister():
 bpy.utils.unregister_class(OPENXSI_OT_explorer_delete_operator)
 bpy.utils.unregister_class(OPENXSI_OT_explorer_freeze_modeling)
 global HANDLE,WIRE_HANDLE
 for group,handler in [(bpy.app.handlers.save_post,after_save),(bpy.app.handlers.load_pre,before_load),(bpy.app.handlers.load_post,after_load)]:
  if handler in group:group.remove(handler)
 if bpy.app.timers.is_registered(reopen_saved):bpy.app.timers.unregister(reopen_saved)
 if before_save in bpy.app.handlers.save_pre:bpy.app.handlers.save_pre.remove(before_save)
 for s in list(STATE.values()):
  try:
   with bpy.context.temp_override(window=s.window,area=s.area,region=next(r for r in s.area.regions if r.type=='WINDOW')):restore(bpy.context,s)
  except (ReferenceError,RuntimeError):pass
 STATE.clear()
 if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
 if WIRE_HANDLE:bpy.types.SpaceView3D.draw_handler_remove(WIRE_HANDLE,'WINDOW');WIRE_HANDLE=None
 bpy.utils.unregister_class(OPENXSI_OT_xsi_explorer)
 bpy.utils.unregister_class(explorer_scopes.OPENXSI_MT_explorer_scope)
 bpy.utils.unregister_class(explorer_scopes.OPENXSI_OT_explorer_scope)









