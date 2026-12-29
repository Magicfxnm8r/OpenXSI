"""Bounded component clusters (mesh attributes) and nonexclusive object groups.

Membership survives save/reopen and ordinary mesh edits through real attributes.
Topology replacement by generators and native procedural cluster history differ.
"""
import bpy,bmesh,json,uuid
CHOICE_CACHE={}

def clusters(obj):
 if not obj or obj.type!='MESH':return []
 items=json.loads(obj.data.get('openxsi_clusters','[]'))
 if obj.mode=='EDIT':
  bm=bmesh.from_edit_mesh(obj.data)
  return [x for x in items if elements(bm,x['domain']).layers.int.get(x['attribute']) is not None]
 return [x for x in items if obj.data.attributes.get(x['attribute'])]

def domain(c):return 'FACE' if c.tool_settings.mesh_select_mode[2] else 'EDGE' if c.tool_settings.mesh_select_mode[1] else 'POINT'
def elements(bm,d):return {'POINT':bm.verts,'EDGE':bm.edges,'FACE':bm.faces}[d]

def active_cluster(obj):
 items=clusters(obj);return next((x for x in items if x['attribute']==obj.data.get('openxsi_active_cluster')),None) or (items[-1] if items else None)

def create_clusters(c,name,non_overlapping=False):
 if __import__('construction_modes').draft(c.object):raise ValueError('Finish the regional edit before changing cluster memberships')
 if c.mode!='EDIT_MESH':raise ValueError('Select points, edges or polygons before creating a cluster')
 name=name.strip()
 if not name:raise ValueError('Use a nonempty cluster name')
 d=domain(c);plans=[];seen=set()
 for obj in c.view_layer.objects:
  if obj.type!='MESH' or obj.mode!='EDIT' or obj.data.as_pointer() in seen:continue
  seen.add(obj.data.as_pointer());bm=bmesh.from_edit_mesh(obj.data);seq=elements(bm,d);seq.index_update();chosen=[e.index for e in seq if e.select and not e.hide]
  if not chosen:continue
  if obj.library or obj.override_library or obj.data.library or obj.data.override_library:raise ValueError('Cluster mesh is linked or overridden and read-only')
  if __import__('construction_modes').draft(obj):raise ValueError('Finish the regional edit before changing cluster memberships')
  items=clusters(obj)
  if non_overlapping:
   layers=[seq.layers.int.get(x['attribute']) for x in items if x['domain']==d]
   selected_indices=set(chosen)
   chosen=[e.index for e in seq if e.index in selected_indices and not any(e[layer] for layer in layers)]
   if not chosen:continue
  if any(x['name']==name for x in items):raise ValueError('A cluster named '+name+' already exists on '+obj.name)
  plans.append((obj,bm,chosen,items,obj.data.get('openxsi_clusters'),obj.data.get('openxsi_active_cluster')))
 if not plans:
  if non_overlapping:return 0
  raise ValueError('Select components of the current type first')
 changed=[]
 try:
  for obj,bm,chosen,items,old,active in plans:
   entry=dict(name=name,domain=d,attribute='openxsi_cluster_'+uuid.uuid4().hex);seq=elements(bm,d);layer=seq.layers.int.new(entry['attribute']);changed.append((obj,bm,seq,layer,old,active))
   seq=elements(bm,d);seq.ensure_lookup_table()
   for index in chosen:seq[index][layer]=1
   obj.data['openxsi_clusters']=json.dumps(items+[entry]);obj.data['openxsi_active_cluster']=entry['attribute'];bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
 except Exception:
  for obj,bm,seq,layer,old,active in reversed(changed):
   seq.layers.int.remove(layer)
   for key,value in [('openxsi_clusters',old),('openxsi_active_cluster',active)]:
    if value is None:obj.data.pop(key,None)
    else:obj.data[key]=value
   bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
  raise
 return len(plans)
def groups(c):return [g for g in bpy.data.collections if g.get('openxsi_group') and (g.get('openxsi_group_scene')==c.scene or g.name in c.scene.collection.children)]

def new_group(c,name):
 # A group is a selection set, not a new render/visibility path. Keep its real
 # collection outside the scene's layer hierarchy and retain it on save.
 g=bpy.data.collections.new(name);g.use_fake_user=True;g['openxsi_group']=True;g['openxsi_group_scene']=c.scene
 return g

def record_hidden(c,obj,bm,d):
 items=clusters(obj);entry=next((x for x in items if x.get('automatic') and x['domain']==d),None)
 if not entry:
  entry=dict(name='Hidden '+{'FACE':'Polygons','EDGE':'Edges','POINT':'Points'}[d],domain=d,attribute='openxsi_cluster_'+uuid.uuid4().hex,automatic=True);items.append(entry)
 seq=elements(bm,d);layer=seq.layers.int.get(entry['attribute']) or seq.layers.int.new(entry['attribute'])
 for e in seq:e[layer]=int(e.hide)
 obj.data['openxsi_clusters']=json.dumps(items)
 g=next((g for g in groups(c) if g.get('openxsi_component_object')==obj and g.get('openxsi_component_attribute')==entry['attribute']),None)
 if not g:
  g=new_group(c,'Group');g['openxsi_component_object']=obj;g['openxsi_component_attribute']=entry['attribute'];g.objects.link(obj)

def transfer(old,new):
 """Keep index-based sets on matching generator topology, reject data loss."""
 if not json.loads(old.get('openxsi_clusters','[]')):return
 if any(len(a)!=len(b) for a,b in [(old.vertices,new.vertices),(old.edges,new.edges),(old.polygons,new.polygons)]) or any(tuple(a.vertices)!=tuple(b.vertices) for a,b in zip(old.polygons,new.polygons)):
  bpy.data.meshes.remove(new);raise ValueError('Topology change would discard component clusters; remove clusters first')
 old_edges={tuple(sorted(e.vertices)):e.index for e in old.edges};new_edges=[tuple(sorted(e.vertices)) for e in new.edges]
 if set(old_edges)!=set(new_edges):bpy.data.meshes.remove(new);raise ValueError('Topology change would discard component clusters; remove clusters first')
 for attr in old.attributes:
  if attr.name.startswith(('openxsi_cluster_','openxsi_hide_')):
   dest=new.attributes.new(attr.name,attr.data_type,attr.domain)
   for i,b in enumerate(dest.data):b.value=attr.data[old_edges[new_edges[i]] if attr.domain=='EDGE' else i].value
 new['openxsi_clusters']=old['openxsi_clusters']
 if 'openxsi_active_cluster' in old:new['openxsi_active_cluster']=old['openxsi_active_cluster']
 for a,b in [(old.vertices,new.vertices),(old.polygons,new.polygons)]:
  for source,dest in zip(a,b):dest.hide=source.hide;dest.select=source.select
 for i,e in enumerate(new.edges):source=old.edges[old_edges[new_edges[i]]];e.hide=source.hide;e.select=source.select

def capture_hidden(c):
 seen=set()
 for obj in c.view_layer.objects:
  if obj.type!='MESH' or obj.mode!='EDIT' or obj.data.as_pointer() in seen:continue
  seen.add(obj.data.as_pointer());bm=bmesh.from_edit_mesh(obj.data);d=domain(c);seq=elements(bm,d)
  if not any(e.hide for e in seq):continue
  name='openxsi_hide_'+d.lower()+'_batch';batch=seq.layers.int.get(name) or seq.layers.int.new(name)
  for e in seq:e[batch]=int(e.hide)
  record_hidden(c,obj,bm,d);bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)

class Cluster(bpy.types.Operator):
 bl_idname='openxsi.component_cluster';bl_label='Cluster';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['CREATE','SELECT','ADD','REMOVE','HIDE','SHOW','RENAME','DELETE']])
 cluster:bpy.props.StringProperty();name:bpy.props.StringProperty(name='Name',default='Cluster')
 @classmethod
 def poll(cls,c):return bool(c.object and c.object.type=='MESH' and c.mode in {'OBJECT','EDIT_MESH'} and not c.object.data.library)
 def invoke(self,c,e):
  if self.action=='CREATE':
   names={x['name'] for o in c.view_layer.objects if o.type=='MESH' and o.mode=='EDIT' for x in clusters(o)};self.name='Cluster';index=1
   while self.name in names:self.name='Cluster'+str(index);index+=1
   return self.execute(c)
  if self.action=='RENAME':return __import__('generic_ppg').open_operator_ppg(c,self,title='Rename Cluster',width=360)
  return self.execute(c)
 def draw(self,c):
  self.layout.prop(self,'name')
  if self.action=='CREATE':
   self.layout.label(text={'POINT':'Point','EDGE':'Edge','FACE':'Polygon'}[domain(c)]+' cluster from selected components')
   self.layout.label(text='Each edited mesh keeps its own membership.')
 def execute(self,c):
  if self.action=='CREATE':
   if not self.properties.is_property_set('name'):
    names={x['name'] for o in c.view_layer.objects if o.type=='MESH' and o.mode=='EDIT' for x in clusters(o)};self.name='Cluster';index=1
    while self.name in names:self.name='Cluster'+str(index);index+=1
   try:count=create_clusters(c,self.name)
   except ValueError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
   self.report({'INFO'},'Created '+str(count)+' cluster'+('s' if count!=1 else ''))
   for a in c.screen.areas:a.tag_redraw()
   return {'FINISHED'}
  obj=c.object;items=clusters(obj);entry=next((x for x in items if x['attribute']==self.cluster),None)
  if __import__('construction_modes').draft(obj) and self.action in {'CREATE','ADD','REMOVE','DELETE','RENAME'}:
   self.report({'WARNING'},'Finish the regional edit before changing cluster memberships');return {'CANCELLED'}
  if self.action!='CREATE' and not entry:return {'CANCELLED'}
  if self.action in {'ADD','REMOVE','DELETE'} and any(m.type=='HOOK' and m.object and (m.object.get('openxsi_cluster_attribute')==self.cluster or obj.get('openxsi_cluster_center_bindings',{}).get(self.cluster)==m.name) for m in obj.modifiers):
   self.report({'WARNING'},'Remove the Cluster Center modifier before changing its bound membership');return {'CANCELLED'}
  if self.action in {'CREATE','ADD','REMOVE'} and c.mode!='EDIT_MESH':self.report({'WARNING'},'Select components in Point, Edge or Polygon mode first');return {'CANCELLED'}
  if self.action in {'CREATE','RENAME'} and (not self.name.strip() or any(x['name']==self.name.strip() and x is not entry for x in items)):
   self.report({'WARNING'},'Use a nonempty unique cluster name');return {'CANCELLED'}
  if self.action=='RENAME':entry['name']=self.name.strip()
  elif self.action=='DELETE':
   if obj.mode=='EDIT':bpy.ops.object.mode_set(mode='OBJECT')
   obj.data.attributes.remove(obj.data.attributes[self.cluster]);items.remove(entry)
   for g in list(bpy.data.collections):
    if g.get('openxsi_component_attribute')==self.cluster and g.get('openxsi_component_object')==obj:
     if len(obj.users_collection)==1:c.scene.collection.objects.link(obj)
     bpy.data.collections.remove(g)
  else:
   if obj.mode!='EDIT':bpy.ops.object.mode_set(mode='EDIT')
   bm=bmesh.from_edit_mesh(obj.data);d=domain(c) if self.action=='CREATE' else entry['domain'];seq=elements(bm,d)
   chosen=[e for e in seq if e.select and not e.hide]
   if self.action in {'CREATE','ADD','REMOVE'} and (not chosen or self.action!='CREATE' and domain(c)!=d):
    self.report({'WARNING'},'Select components of the cluster type first');return {'CANCELLED'}
   if self.action=='CREATE':
    entry=dict(name=self.name.strip(),domain=d,attribute='openxsi_cluster_'+uuid.uuid4().hex);items.append(entry)
   layer=seq.layers.int.get(entry['attribute']) or seq.layers.int.new(entry['attribute'])
   chosen=[e for e in seq if e.select and not e.hide]
   if self.action in {'CREATE','ADD','REMOVE'}:
    for e in chosen:e[layer]=int(self.action!='REMOVE')
   else:
    if self.action=='SELECT':
     bpy.context.tool_settings.mesh_select_mode=(d=='POINT',d=='EDGE',d=='FACE');bm.select_mode={{'POINT':'VERT','EDGE':'EDGE','FACE':'FACE'}[d]}
     for es in [bm.faces,bm.edges,bm.verts]:
      for e in es:e.select_set(False)
    batch_name='openxsi_hide_'+d.lower()+'_batch';batch=seq.layers.int.get(batch_name) or seq.layers.int.new(batch_name)
    members=[e for e in seq if e[layer]]
    if self.action in {'SELECT','HIDE'}:
     for e in seq:e[batch]=0
    for e in members:
     if self.action=='HIDE':e.hide_set(True);e[batch]=1
     elif self.action=='SHOW':e.hide_set(False);e.select_set(True)
     elif self.action=='SELECT':
      if e.hide:e[batch]=1
      else:e.select_set(True)
   bm.select_flush_mode();bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
  obj.data['openxsi_clusters']=json.dumps(items)
  if self.action=='DELETE':obj.data['openxsi_active_cluster']=items[-1]['attribute'] if items else ''
  else:obj.data['openxsi_active_cluster']=entry['attribute']
  for a in c.screen.areas:a.tag_redraw()
  return {'FINISHED'}

def cluster_choices(self,c):
 obj=c.object;key=(obj.data.as_pointer(),obj.data.get('openxsi_clusters','')) if obj and obj.type=='MESH' else (0,'')
 if key not in CHOICE_CACHE:CHOICE_CACHE[key]=[(x['attribute'],x['name']+' ('+{'POINT':'Point','EDGE':'Edge','FACE':'Polygon'}[x['domain']]+')','') for x in clusters(obj)] or [('NONE','No clusters','')]
 return CHOICE_CACHE[key]

class ChooseCluster(bpy.types.Operator):
 bl_idname='openxsi.cluster_edit';bl_label='Edit Cluster';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['SELECT','ADD','REMOVE','DELETE']])
 cluster:bpy.props.EnumProperty(name='Cluster',items=cluster_choices)
 @classmethod
 def poll(cls,c):return Cluster.poll(c) and bool(clusters(c.object))
 def invoke(self,c,e):
  item=active_cluster(c.object)
  if item:self.cluster=item['attribute']
  return __import__('generic_ppg').open_operator_ppg(c,self,width=360)
 def draw(self,c):self.layout.prop(self,'cluster');self.layout.label(text=self.action.title()+' on the active mesh')
 def execute(self,c):return bpy.ops.openxsi.component_cluster(action=self.action,cluster=self.cluster)

class Group(bpy.types.Operator):
 bl_idname='openxsi.object_group';bl_label='Group';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['CREATE','SELECT','ADD','REMOVE','HIDE','SHOW','RENAME','DELETE']])
 group:bpy.props.StringProperty();name:bpy.props.StringProperty(name='Name',default='Group')
 @classmethod
 def poll(cls,c):return c.mode in {'OBJECT','EDIT_MESH'}
 def invoke(self,c,e):
  if self.action=='CREATE':
   names={g.name for g in bpy.data.collections};self.name='Group';index=1
   while self.name in names:self.name='Group'+str(index);index+=1
   return self.execute(c)
  if self.action=='RENAME':return __import__('generic_ppg').open_operator_ppg(c,self,title='Rename Group',width=360)
  return self.execute(c)
 def draw(self,c):self.layout.prop(self,'name')
 def execute(self,c):
  import viewport_behavior as vb
  if self.action=='CREATE' and not self.properties.is_property_set('name'):
   names={g.name for g in bpy.data.collections};self.name='Group';index=1
   while self.name in names:self.name='Group'+str(index);index+=1
  g=bpy.data.collections.get(self.group)
  if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  chosen=vb.selected(c)
  if self.action!='CREATE' and (not g or not g.get('openxsi_group')):return {'CANCELLED'}
  if self.action in {'CREATE','RENAME'} and not self.name.strip():return {'CANCELLED'}
  if g and g.get('openxsi_component_object') and self.action in {'SELECT','HIDE','SHOW'}:
   obj=g['openxsi_component_object'];vb.select_logical(c,[obj],obj)
   return bpy.ops.openxsi.component_cluster(action=self.action,cluster=g['openxsi_component_attribute'])
  if self.action=='CREATE':
   if not chosen:self.report({'WARNING'},'Select objects first');return {'CANCELLED'}
   g=new_group(c,self.name.strip())
  if self.action in {'CREATE','ADD','REMOVE'}:
   for o in chosen:
    if self.action=='REMOVE':
     if o.name in g.objects:
      # Removing the final collection link must never remove a scene object.
      if len(o.users_collection)==1:c.scene.collection.objects.link(o)
      g.objects.unlink(o)
    elif o.name not in g.objects:g.objects.link(o)
  elif self.action=='SELECT':vb.select_logical(c,list(g.objects))
  elif self.action in {'HIDE','SHOW'}:
   targets=[o for o in g.objects if o.name in c.view_layer.objects and o.hide_get()!=(self.action=='HIDE')]
   for o in __import__('pass_manager').editable_visibility(c,targets):
    o.hide_set(self.action=='HIDE')
   vb.select_logical(c,list(g.objects))
  elif self.action=='RENAME':g.name=self.name.strip()
  elif self.action=='DELETE':
   for o in list(g.objects):
    if len(o.users_collection)==1:c.scene.collection.objects.link(o)
   bpy.data.collections.remove(g)
  vb.refresh(c);return {'FINISHED'}

def cluster_menu(layout,c):
 row=layout.row();row.enabled=c.mode=='EDIT_MESH';row.operator('openxsi.component_cluster',text='New Cluster').action='CREATE'
 for item in clusters(c.object):
  layout.label(text=item['name']+' ('+{'POINT':'Point','EDGE':'Edge','FACE':'Polygon'}[item['domain']]+')')
  for action in ['SELECT','HIDE','SHOW','ADD','REMOVE','RENAME','DELETE']:
   op=layout.operator('openxsi.component_cluster',text='    '+action.title());op.action=action;op.cluster=item['attribute'];op.name=item['name']

def group_menu(layout,c):
 row=layout.row();row.enabled=c.mode=='OBJECT';row.operator('openxsi.object_group',text='New Group').action='CREATE'
 for g in groups(c):
  layout.label(text=g.name)
  for action in (['SELECT','HIDE','SHOW','RENAME','DELETE'] if g.get('openxsi_component_object') else ['SELECT','HIDE','SHOW','ADD','REMOVE','RENAME','DELETE']):
   op=layout.operator('openxsi.object_group',text='    '+action.title());op.action=action;op.group=g.name;op.name=g.name

def register():
 for cls in [Cluster,Group,ChooseCluster]:bpy.utils.register_class(cls)
def unregister():
 for cls in [ChooseCluster,Group,Cluster]:bpy.utils.unregister_class(cls)
 CHOICE_CACHE.clear()
