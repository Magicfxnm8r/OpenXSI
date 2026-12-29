"""Embedded scene/property hierarchy with a live, area-local 3D viewer.

Native reference: Steve's Explorer capture and Softimage's two-pane Explorer
guide. Blender properties/material shaders remain actual host data, not fake
native property sets. UI layout changes never alter object visibility flags.
"""
import bpy,blf,math,time,json
from mathutils import Vector,Quaternion
import explorer_scopes
LAST_INSPECT=None
STATE={};HANDLE=None;FONT=None;ITALIC=None;FONT_READY=False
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
  self.area=c.area;self.window=c.window;self.space=c.space_data;self.letter='ABCD'[min(3,slot(c.screen,c.area))];self.expanded={'ROOT'};self.offset=0;self.width=.36;self.cursor='ROOT';self.filter='All Except Params';self.scope=[];self.scope_label='Scene Root';self.find='';self.finding=False;self.rename=None;self.menu=None;self.drag=False;self.track=False;self.lock=False;self.focus='';self.last_active='';self.hits=[];self.body=[];self.keyboard=True
  rv=self.space.region_3d
  self.backup=backup or dict(location=list(rv.view_location),rotation=list(rv.view_rotation),distance=rv.view_distance,perspective=rv.view_perspective,shading=self.space.shading.type,color_type=self.space.shading.color_type,light=self.space.shading.light,overlays={k:getattr(self.space.overlay,k) for k in ['show_floor','show_ortho_grid','show_text','show_relationship_lines','show_extras','show_cursor','show_axis_x','show_axis_y','show_axis_z']},gizmo=self.space.show_gizmo,local=[o.name for o in c.scene.objects if self.space.local_view and o.local_view_get(self.space)],was_local=bool(self.space.local_view))
  obj=c.active_object
  if obj:self.expanded.add(identity(obj));self.focus=obj.name;self.cursor=identity(obj)
  self.last_active=obj.name if obj else ''

def rows(c,s):
 if s.scope_label in {'Passes','Current Pass'}:
  result=[row('ROOT','Passes',0,'ROOT',expand=True)]
  if 'ROOT' not in s.expanded:return result
  layers=[c.view_layer] if s.scope_label=='Current Pass' else c.scene.view_layers
  for layer in layers:
   key='PASS:'+layer.name;result.append(row(key,layer.name,1,'Pass',expand=True,data=layer.name))
   if key in s.expanded:
    for suffix,label,kind in [('output','Render Options','Pass Options'),('visibility','Object Visibility','Pass Visibility'),('world','Environment','Pass Environment')]:result.append(row(key+':'+suffix,label,2,kind,data=layer.name))
  result.append(row('PASS:SCENE','Scene Render Options (Passes)',1,'Pass Scene',data=c.view_layer.name))
  return result
 if s.scope_label not in {'Scene Root','Selection'}:
  result=[row('ROOT',s.scope_label,0,'ROOT',expand=True)]
  if 'ROOT' in s.expanded:
   items=sorted(explorer_scopes.datablocks(c,s.scope_label),key=lambda item:item.name.casefold())
   result.extend(row('SCOPE:'+str(item.as_pointer()),item.name,1,'Scope Item') for item in items if s.find.casefold() in item.name.casefold())
  return result
 result=[row('ROOT','Scene_Root',0,'ROOT',expand=True)]
 if 'ROOT' not in s.expanded:return result
 objects=[o for o in c.scene.objects if not o.get('openxsi_bone_shadow') and not o.get('ox_shape_helper')];allowed={o.name for o in objects}
 if s.scope_label=='Selection':
  roots=[c.scene.objects.get(n) for n in s.scope];allowed={o.name for root in roots if root for o in [root]+list(root.children_recursive)}
 if s.filter=='Selected Objects':
  selected={o.name for o in c.selected_objects};allowed&={o.name for o in objects if o.name in selected or any(v.name in selected for v in o.children_recursive)}
 if s.find:
  matches={o.name for o in objects if s.find.casefold() in o.name.casefold()};allowed&={o.name for o in objects if o.name in matches or any(v.name in matches for v in o.children_recursive)}
 def emit(obj,depth,seen):
  key=identity(obj)
  if key in seen or obj.name not in allowed:return
  seen.add(key);result.append(row(key,obj.name,depth,'OBJECT',obj,True))
  opened=key in s.expanded or bool(s.find)
  if not opened:return
  if s.filter!='Objects Only':
   role=obj.get('openxsi_camera_role')
   if obj.get('openxsi_primitive_kind')=='Null':result.append(row(key+':Data','Null',depth+1,'Data',obj))
   if obj.get('openxsi_control'):result.append(row(key+':Data',obj['openxsi_control'],depth+1,'Data',obj))
   if role in {'ROOT','INTEREST'}:result.append(row(key+':Data','Camera Root' if role=='ROOT' else 'Camera Interest',depth+1,'Data',obj))
   if obj.data:
    label={'MESH':'Polygon Mesh','CURVE':'Curve','SURFACE':'Surface','CAMERA':'Camera','LIGHT':'Light','ARMATURE':'Skeleton'}.get(obj.type,obj.type.title());label='Bone' if obj.get('openxsi_implicit_bone') else label;k=key+':Data';result.append(row(k,label,depth+1,'Data',obj,True))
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
     if obj.type=='MESH' and __import__('construction_modes').managed(obj):
      cm=__import__('construction_modes')
      for region in reversed(cm.ORDER):
       rk=key+':Region:'+region;result.append(row(rk,cm.LABELS[region],depth+2,'Region:'+region,obj,True,data=region))
       if rk in s.expanded:
        for modifier in reversed(list(obj.modifiers)):
         if cm.region(obj,modifier)==region:result.append(row(rk+':'+modifier.name,modifier.name,depth+3,'Modifiers',obj,data=modifier.name))
     geometry=key+':Geometry';result.append(row(geometry,'Geometry',depth+2,'Geometry',obj,True,data=obj.data.name))
     if geometry in s.expanded:
      if obj.get('openxsi_sphere') or obj.get('openxsi_primitive'):result.append(row(key+':Generator','Sphere' if obj.get('openxsi_sphere') else obj['openxsi_primitive_kind'],depth+3,'Generator',obj))
     if obj.type=='MESH':
      cluster=key+':Clusters';result.append(row(cluster,'Clusters',depth+2,'Clusters',obj,bool(obj.vertex_groups or __import__('selection_sets').clusters(obj))))
      if cluster in s.expanded:
       for cluster_item in __import__('selection_sets').clusters(obj):result.append(row(key+':Cluster:'+cluster_item['attribute'],cluster_item['name'],depth+3,'Component Cluster',obj,data=cluster_item['attribute']))
       for group in obj.vertex_groups:result.append(row(key+':VG:'+group.name,group.name,depth+3,'Clusters',obj,data=group.name))
      result.append(row(key+':Approx','Geometry Approximation',depth+2,'Approximation',obj))
      if obj.data.shape_keys:
       for shape in obj.data.shape_keys.key_blocks:result.append(row(key+':Shape:'+shape.name,shape.name,depth+2,'Shapes',obj,data=shape.name))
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
   for mod in ([] if __import__('construction_modes').managed(obj) else obj.modifiers):result.append(row(key+':Mod:'+mod.name,mod.name,depth+1,'Modifiers',obj,data=mod.name))
   for mat in dict.fromkeys(slot.material for slot in obj.material_slots if slot.material):
    k=key+':Mat:'+str(mat.as_pointer());result.append(row(k,mat.name,depth+1,'Material',obj,True,mat.users>1,mat.name))
    if k in s.expanded and mat.use_nodes:
     for node in mat.node_tree.nodes:
      if node.type not in {'OUTPUT_MATERIAL','FRAME','REROUTE'}:result.append(row(k+':'+node.name,node.label or node.name,depth+2,'Shader',obj,data=mat.name+'\n'+node.name))
  for child in sorted(obj.children,key=lambda o:o.name.casefold()):emit(child,depth+1,seen)
 seen=set()
 for obj in sorted(objects,key=lambda o:(0 if o.get('openxsi_camera_role')=='ROOT' else {'CAMERA':0,'LIGHT':1}.get(o.type,2),o.name.casefold())):
  if obj.parent is None or obj.parent.name not in allowed:emit(obj,1,seen)
 for g in __import__('selection_sets').groups(c):
  key='G:'+str(g.as_pointer());result.append(row(key,g.name,1,'Object Group',expand=True,data=g.name))
  if key in s.expanded:
   for member in g.objects:result.append(row(key+':'+str(member.as_pointer()),member.name,2,'Group Member',member,data=g.name))
 return result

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
   elif target not in chosen:chosen.append(target)
  vb.select_logical(c,chosen,obj)
  __import__('hierarchy_delete').note_selection(c,obj,branch,shift or ctrl)
  c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False;c.scene.openxsi_active_filter='OBJECT'
  return
 selected=obj.select_get()
 if not shift and not ctrl:
  for old in c.view_layer.objects:old.select_set(False)
 targets=[obj]+list(obj.children_recursive) if branch else [obj]
 for target in targets:
  if target.name in c.view_layer.objects:target.select_set(not selected if ctrl else True)
 c.view_layer.objects.active=obj if obj.select_get() else next(iter(c.selected_objects),None)
 __import__('hierarchy_delete').note_selection(c,obj,branch,shift or ctrl)
 c.scene.openxsi_selection_intent='OBJECT';c.scene.openxsi_selection_pending=False;c.scene.openxsi_active_filter='OBJECT'
 for a in c.screen.areas:a.tag_redraw()

def preview(c,s,obj=None):
 space=s.space;region=next(r for r in s.area.regions if r.type=='WINDOW')
 targets=([obj]+list(obj.children_recursive) if obj and obj.get('openxsi_camera_role')=='ROOT' else __import__('support_display').viewer_targets(obj)) if obj else [o for o in c.scene.objects if o.name in c.view_layer.objects]
 rig_view=bool(obj and obj.get('openxsi_camera_role'))
 space.overlay.show_extras=rig_view;space.overlay.show_relationship_lines=rig_view
 visible=[o for o in targets if not o.hide_get() and not o.hide_viewport]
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
  if space.local_view:
   for old in c.view_layer.objects:old.local_view_set(space,old in visible)
  points=[p for o in visible for p in __import__('support_display').frame_points(o)] or [Vector((0,0,0))]
  lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)));center=(lo+hi)/2;radius=max(.5,(hi-lo).length/2)
  rv=space.region_3d;rv.view_perspective='ORTHO';rv.view_location=center;rv.view_distance=radius*2.8;rv.update()
  from bpy_extras.view3d_utils import region_2d_to_location_3d
  a=region_2d_to_location_3d(region,rv,(region.width/2,region.height/2),center);b=region_2d_to_location_3d(region,rv,(region.width/2+100,region.height/2),center)
  rv.view_location=center-(b-a)*(tree_width(region,s)/200);rv.update()
 elif space.local_view:
  for old in c.view_layer.objects:old.local_view_set(space,False)
 s.focus=obj.name if obj else '';s.area.tag_redraw()

def tree_width(region,s):return max(190,min(region.width*.64,region.width*s.width))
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
 import xsi_layout as ui
 FONT=ui.FONT if ui.FONT is not None and ui.FONT>=0 else 0
 p=Path('C:/Windows/Fonts/ariali.ttf')
 if p.exists():
  try:blf.unload(str(p))
  except RuntimeError:pass
  ITALIC=blf.load(str(p))
 else:ITALIC=FONT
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
  f=ITALIC if italic else FONT;blf.disable(f,blf.CLIPPING);blf.disable(f,blf.ROTATION);blf.size(f,12*scale);blf.color(f,*color);value=str(value)
  if width:
   while value and blf.dimensions(f,value)[0]>max(0,width)*scale:value=value[:-2]+'…' if len(value)>2 else ''
  blf.position(f,x*scale,(h-y-13)*scale,0);blf.draw(f,value)
 def button(x,width,label,action,on=False):
  box(x,1,width-1,23,(.55,.55,.55,1) if on else (.70,.69,.68,1));box(x,1,width-1,1,(.85,.85,.85,1));box(x,23,width-1,1,(.43,.43,.43,1));text(x+5,5,label,width=width-8);s.hits.append((x,0,x+width,25,action))
 box(0,0,w,26,(.66,.65,.64,1));box(0,26,tw,h-26,(.663,.659,.655,1));box(tw-2,25,3,h-25,(.38,.38,.38,1));box(tw+1,25,1,h-25,(.8,.8,.8,1))
 button(1,80,s.scope_label+' ▾','scope');button(81,47,'View ▾','treeview');button(128,max(60,tw-176),s.filter+' ▾','filter');button(tw-48,23,'●' if s.track else '○','track',s.track);button(tw-25,23,'↻','refresh')
 x=tw+3
 for width,label,action in [(58,'Viewer ▾','viewer'),(45,'View ▾','view'),(45,'Show ▾','show'),(23,'X','X'),(23,'Y','Y'),(23,'Z','Z'),(23,'●' if s.lock else '○','lock'),(23,'↻','refresh'),(90,__import__('texture_display').label(s.space)+' ▾','shading')]:
  if x+width<w:button(x,width,label,action,s.lock and action=='lock');x+=width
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
 for i,item in enumerate(items[s.offset:s.offset+visible]):
  y=y0+i*19;depth=item['depth'];x=8+depth*18;obj=c.scene.objects.get(item['obj']);selected=(item['key']==s.cursor) or item['kind']=='OBJECT' and obj and (obj.select_get() or obj in __import__('viewport_behavior').remembered(c))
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
  elif kind=='OBJECT' and obj and obj.get('openxsi_imported_texture_support'):color=(.03,.4,.02,1)
  elif kind=='OBJECT' and obj:color=(.05,.05,.8,1) if obj.type=='CAMERA' or obj.get('openxsi_camera_role') in {'ROOT','INTEREST'} else (.65,.3,0,1) if obj.type=='LIGHT' else color
  from explorer_icons import draw as draw_icon
  def icon_poly(points,color):poly([(px*scale,(h-py)*scale) for px,py in points],color)
  draw_icon(box,icon_poly,text,x+12,y+2,kind,obj,bool(kind in {'OBJECT','Group Member'} and obj and hidden_badge(obj)))
  label=item['label'];label_x=x+27
  if label_x>=tw-8:continue
  if selected:box(label_x-2,y+1,max(0,min(tw-label_x-2,len(label)*7+4)),17,(.96,.96,.96,1))
  text(label_x,y+1,label,color,item['shared'] or kind=='Display',tw-label_x-5);s.body.append((0,y,tw-3,y+19,item,x))
 if len(items)>visible:
  box(tw-7,y0,4,h-y0-3,(.57,.57,.57,1));box(tw-7,y0+(h-y0-3)*s.offset/len(items),4,max(12,(h-y0-3)*visible/len(items)),(.35,.35,.35,1))
 ui.draw_view_frame(c,origin=((tw+23)*scale,45*scale))
 text(tw+8,h-23,'Result',(.95,.95,.95,1))
 if s.focus:
  obj=c.scene.objects.get(s.focus)
  if not obj:text(tw+12,35,'Object no longer exists')
  elif obj.hide_get() or obj.hide_viewport:text(tw+12,35,'Hidden in current view')
 if s.rename:text(5,h-22,'Rename: '+s.rename[1]+'|',width=tw-10)
 if s.menu:
  x,y,options=s.menu
  for i,(label,action) in enumerate(options):box(x,y+i*22,210,22,(.80,.79,.78,1));text(x+7,y+i*22+4,label,width=194)

def inspect(c,item):
 global LAST_INSPECT
 if item['kind'] in {'Pass','Pass Options','Pass Visibility','Pass Environment','Pass Scene'}:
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
 if item['kind'] in {'Data','Geometry','Generator','OBJECT'}:
  if obj.type=='LIGHT' and __import__('light_parameters').editable(obj):
   __import__('light_parameters').adopt(obj);__import__('primitive_canvas').open_editor(c,obj);return
  if obj.type=='CAMERA' and obj.data.type in {'PERSP','ORTHO'} and not obj.library and not obj.data.library and not obj.override_library and not obj.data.override_library:
   __import__('camera_parameters').adopt(obj);__import__('primitive_canvas').open_editor(c,obj);return
  if obj.get('openxsi_geometry_preset'):__import__('primitive_canvas').open_editor(c,obj);return
  if obj.get('openxsi_text_params'):
   if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
   __import__('text_canvas').open_editor(c,obj);return
  if obj.get('openxsi_lattice'):bpy.ops.openxsi.lattice('INVOKE_DEFAULT',object_name=obj.name);return
  if obj.get('openxsi_sphere'):bpy.ops.openxsi.sphere_parameters('INVOKE_DEFAULT',object_name=obj.name);return
  if obj.get('openxsi_primitive'):__import__('primitive_canvas').open_editor(c,obj);return
 if item['kind']=='Component Cluster':
  if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  __import__('viewport_behavior').select_logical(c,[obj],obj);bpy.ops.openxsi.component_cluster(action='SELECT',cluster=item['data']);return
 if item['kind'] in {'Shader','Material'}:
  material,sep,node=item['data'].partition('\n')
  LAST_INSPECT=dict(object=obj.name,material=material,node=node)
  # Open after the tree's mouse handler returns, so the new popup owns its
  # input handler ahead of the existing Explorer modal handler.
  window=c.window;area=c.area;params=dict(object_name=obj.name,section=item['kind'],material_name=material,node_name=node)
  def open_properties():
   try:
    with bpy.context.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',**params)
   except (ReferenceError,RuntimeError):pass
   return None
  bpy.app.timers.register(open_properties,first_interval=.01)
  return
 if item['kind'] in {'Light Shader','Associated Models'}:
  __import__('light_properties').inspect(c,obj,item['kind'],item['data']);return
 if item['kind']=='Light Receiver':
  select(c,obj);return
 section={'Geometry':'Data','Shader':'Materials','Approximation':'Modifiers','Shapes':'Data'}.get(item['kind'],item['kind'])
 if section=='OBJECT':section='Kinematics'
 bpy.ops.openxsi.scene_tree_properties('INVOKE_DEFAULT',object_name=obj.name,section=section)

class OPENXSI_OT_xsi_explorer(bpy.types.Operator):
 bl_idname='openxsi.xsi_explorer';bl_label='XSI Explorer';bl_description='Embedded scene/property tree and live 3D viewer'
 def invoke(self,c,event):
  if c.area.width<260 or c.area.height<150 or c.area.type in {'TOPBAR','STATUSBAR'} or __import__('right_panel').is_right(c):
   import layout_state
   views=[a for a in layout_state.views(c.screen) if a.width>260]
   if not views:return {'CANCELLED'}
   area=max(views,key=lambda a:(-a.y,a.x))
   with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):return bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT')
  if c.area.type!='VIEW_3D':
   # Replacing an existing Explorer/Outliner changes this viewport in place.
   # Narrow MCP/toolbar areas above still dispatch to viewport D.
   area=c.area;area.type='VIEW_3D';space=area.spaces.active
   space.show_region_ui=False;space.show_region_toolbar=False;space.show_region_tool_header=False;space.show_gizmo_navigate=False
   with c.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):return bpy.ops.openxsi.xsi_explorer('INVOKE_DEFAULT')
  if state(c.area):return {'FINISHED'}
  markers=json.loads(c.screen.get(MARKER,'{}'));key=str(slot(c.screen,c.area));s=State(c,markers.get(key));STATE[c.space_data.as_pointer()]=s;self.ptr=c.space_data.as_pointer();self.session=s;markers[key]=s.backup;c.screen[MARKER]=json.dumps(markers);space=s.space;space.shading.type='WIREFRAME';space.show_gizmo=False
  for name in ['show_floor','show_ortho_grid','show_text','show_relationship_lines','show_cursor','show_axis_x','show_axis_y','show_axis_z']:setattr(space.overlay,name,False)
  space.region_3d.view_rotation=Quaternion((1,0,0),math.pi/2);preview(c,s,c.active_object);c.window_manager.modal_handler_add(self);return {'RUNNING_MODAL'}
 def modal(self,c,event):
  if __import__('viewport_divider').owns(c.window,event):return {'PASS_THROUGH'}
  s=STATE.get(self.ptr)
  if not s or s is not self.session:return {'FINISHED'}
  if c.area!=s.area or c.region.type!='WINDOW':return {'PASS_THROUGH'}
  scale=c.preferences.system.ui_scale or 1;x=event.mouse_region_x/scale;y=(c.region.height-event.mouse_region_y)/scale;tw=tree_width(c.region,s)/scale;s.area.tag_redraw()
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
  if s.menu:
   if event.type=='ESC':s.menu=None;return {'RUNNING_MODAL'}
   if event.type=='LEFTMOUSE' and event.value=='PRESS':
    xx,yy,options=s.menu;i=int((y-yy)/22);action=options[i][1] if xx<=x<xx+210 and 0<=i<len(options) else '';s.menu=None
    if action:self.action(c,s,action)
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
    preview(c,s,c.scene.objects.get(s.focus) if s.focus else None)
    return {'RUNNING_MODAL'}
  if event.type=='RIGHTMOUSE' and event.value=='PRESS':
   if any(v[4]=='scope' and v[0]<=x<v[2] and v[1]<=y<v[3] for v in s.hits):
    self.action(c,s,'scope');return {'RUNNING_MODAL'}
  if c.mode=='OBJECT' and event.type=='H' and event.value=='PRESS' and not event.ctrl and not event.shift and 0<=x<c.region.width/scale and 0<=y<c.region.height/scale:
   if event.alt:bpy.ops.openxsi.visibility(action='SHOW')
   else:bpy.ops.openxsi.toggle_visibility()
   return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':
   if abs(x-tw)<5 and y>25:s.drag=True;return {'RUNNING_MODAL'}
   hit=next((v for v in s.hits if v[0]<=x<v[2] and v[1]<=y<v[3]),None)
   if hit:self.action(c,s,hit[4]);return {'RUNNING_MODAL'}
  if x<tw and y>25:
   if event.type in {'WHEELUPMOUSE','WHEELDOWNMOUSE'}:s.offset=max(0,s.offset+(3 if event.type=='WHEELDOWNMOUSE' else -3));return {'RUNNING_MODAL'}
   if event.type in {'LEFTMOUSE','MIDDLEMOUSE','RIGHTMOUSE'} and event.value in {'PRESS','DOUBLE_CLICK'}:
    hit=next((v for v in s.body if v[1]<=y<v[3]),None)
    if hit:
     item=hit[4];s.keyboard=True;s.cursor=item['key']
     if event.type=='RIGHTMOUSE':
      if not s.lock:preview(c,s,c.scene.objects.get(item['obj']))
      options=[('Properties','inspect'),('Rename','rename'),('Frame','frame')]
      if item['kind'] in {'Object Group','Group Member'}:options=[(label,'group:'+action) for label,action in [('Select Members','SELECT'),('Hide Members','HIDE'),('Unhide Members','SHOW'),('Rename Group','RENAME'),('Delete Group','DELETE')]]
      elif item['kind']=='Component Cluster':options=[(label,'cluster:'+action) for label,action in [('Select Members','SELECT'),('Hide Members','HIDE'),('Unhide Members','SHOW'),('Rename Cluster','RENAME'),('Delete Cluster','DELETE')]]
      s.menu=(max(0,min(x,tw-210)),max(26,min(y,c.region.height/scale-len(options)*22)),options);return {'RUNNING_MODAL'}
     if item['expand'] and hit[5]-2<=x<hit[5]+11:
      if item['key'] in s.expanded:s.expanded.remove(item['key'])
      else:s.expanded.add(item['key'])
     else:
      obj=c.scene.objects.get(item['obj'])
      if item['kind']=='Pass':
       __import__('pass_manager').activate(c,item['data'])
       if event.value=='DOUBLE_CLICK':inspect(c,item)
       return {'RUNNING_MODAL'}
      if item['kind'] in {'Pass Options','Pass Visibility','Pass Environment','Pass Scene'}:inspect(c,item);return {'RUNNING_MODAL'}
      if item['kind'] in {'Object Group','Group Member'}:inspect(c,item);return {'RUNNING_MODAL'}
      if item['kind']=='OBJECT' and obj:
       try:select(c,obj,event.shift,event.ctrl,event.type=='MIDDLEMOUSE')
       except ValueError as e:self.report({'WARNING'},str(e))
      if not s.lock:preview(c,s,obj)
      if event.value=='DOUBLE_CLICK':inspect(c,item)
    return {'RUNNING_MODAL'}
  if event.type=='LEFTMOUSE' and event.value=='PRESS':s.keyboard=False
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
   if event.type=='F':preview(c,s,c.scene.objects.get(s.focus) if s.focus else None);return {'RUNNING_MODAL'}
  return {'PASS_THROUGH'}
 def action(self,c,s,action):
  if action=='scope':
   bpy.ops.wm.call_menu(name='OPENXSI_MT_explorer_scope');return
  item=next((r for r in rows(c,s) if r['key']==s.cursor),None)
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
  menus={'treeview':[('Expand All','expand'),('Collapse All','collapse'),('Find...    Ctrl+F','find'),('Track Selection','track'),('Return to 3D View','close')],'filter':[(v,'filter:'+v) for v in ['All Except Params','Objects Only','Selected Objects']],'viewer':[('3D View','refresh'),('Inspect Selected Element','inspect')],'view':[('Frame Element','frame'),('Front','Y'),('Top','Z'),('Right','X')],'show':[('Wireframe','shade:WIREFRAME'),('Shaded','shade:SOLID'),('Textured','shade:TEXTURED')],'shading':[(v,'shade:'+k) for k,v in [('WIREFRAME','Wireframe'),('SOLID','Shaded'),('TEXTURED','Textured')]]}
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
  elif action in {'refresh','frame'}:preview(c,s,c.scene.objects.get(s.focus) if s.focus else None)

def tick():
 live={a.spaces.active.as_pointer():(w,a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type=='VIEW_3D'}
 for key,s in list(STATE.items()):
  if key not in live:STATE.pop(key,None);continue
  w,a=live[key];obj=w.view_layer.objects.active
  if s.track and not s.lock and obj and obj.name!=s.last_active:
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):preview(bpy.context,s,obj)
   s.cursor=identity(obj);s.expanded.add(identity(obj))
  focus=w.scene.objects.get(s.focus) if s.focus else None
  signature=(focus.hide_get(view_layer=w.view_layer),focus.hide_viewport) if focus else None
  if focus and signature!=getattr(s,'visibility_signature',None):
   with bpy.context.temp_override(window=w,area=a,region=next(r for r in a.regions if r.type=='WINDOW')):preview(bpy.context,s,focus)
  s.visibility_signature=signature
  s.last_active=obj.name if obj else '';a.tag_redraw()
 return .3

@bpy.app.handlers.persistent
def before_save(_):
 for s in list(STATE.values()):
  try:
   with bpy.context.temp_override(window=s.window,area=s.area,region=next(r for r in s.area.regions if r.type=='WINDOW')):restore(bpy.context,s,save=False)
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


def register():
 global HANDLE,FONT,ITALIC
 from pathlib import Path
 path=Path('C:/Windows/Fonts/tahoma.ttf');FONT=blf.load(str(path)) if path.exists() else 0;path=Path('C:/Windows/Fonts/ariali.ttf');ITALIC=blf.load(str(path)) if path.exists() else FONT
 bpy.app.handlers.save_pre.append(before_save)
 bpy.app.handlers.save_post.append(after_save)
 bpy.app.handlers.load_pre.append(before_load)
 bpy.app.handlers.load_post.append(after_load)
 bpy.utils.register_class(explorer_scopes.OPENXSI_OT_explorer_scope)
 bpy.utils.register_class(explorer_scopes.OPENXSI_MT_explorer_scope)
 bpy.utils.register_class(OPENXSI_OT_xsi_explorer);HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_PIXEL');bpy.app.timers.register(tick,first_interval=.3,persistent=True)
def unregister():
 global HANDLE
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
 bpy.utils.unregister_class(OPENXSI_OT_xsi_explorer)
 bpy.utils.unregister_class(explorer_scopes.OPENXSI_MT_explorer_scope)
 bpy.utils.unregister_class(explorer_scopes.OPENXSI_OT_explorer_scope)


