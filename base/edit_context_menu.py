"""Screenshot-derived MCP Edit menu shared by Group/Cluster button states."""
import bpy
import menu_system as menus,selection_sets as sets
GROUPS={'Create Group','Add to Group','Remove from Group','Remove Group'}
CLUSTERS={'Create Cluster','Create Cluster with Center','Create Non-Overlapping Cluster','Add to Cluster','Remove Cluster','Remove from Cluster'}
ROWS=[
 ('branch','Duplicate/Instantiate','Edit/Duplicate/Instantiate',''),
 ('command','Duplicate/Instantiate Options...','Edit/Duplicate/Instantiate Options...',''),
 ('separator','','',''),
 ('command','Create Transform Group','Edit/Create Transform Group','Shift+/'),
 ('command','Remove Transform Group','Edit/Remove Transform Group','Ctrl+Shift+/'),
 ('separator','','',''),
 ('command','Create Group','Edit/Create Group','Ctrl+G'),
 ('command','Add to Group','Edit/Add to Group',''),
 ('command','Remove from Group','Edit/Remove from Group',''),
 ('command','Remove Group','Edit/Remove Group','Ctrl+Shift+G'),
 ('separator','','',''),
 ('command','Create Cluster','Edit/Create Cluster','Ctrl+L'),
 ('command','Create Cluster with Center','Edit/Create Cluster with Center',''),
 ('command','Create Non-Overlapping Cluster','Edit/Create Non-Overlapping Cluster',''),
 ('command','Add to Cluster','Edit/Add to Cluster',''),
 ('command','Remove Cluster','Edit/Remove Cluster','Ctrl+Shift+L'),
 ('command','Remove from Cluster','Edit/Remove from Cluster',''),
 ('separator','','',''),
 ('branch','Model','Edit/Model',''),('branch','Operator','Edit/Operator',''),
 ('separator','','',''),
 ('command','Delete All','Edit/Delete All',''),('command','Delete Selected','Edit/Delete Selected',''),('command','Delete Selected Permanent','Edit/Delete Selected Permanent','Shift+Delete'),
 ('separator','','',''),
 ('command','Info Scene...','Edit/Info Scene...','Ctrl+Enter'),('command','Info Selection...','Edit/Info Selection...','Shift+Enter'),('command','Info Geometry...','Edit/Info Geometry...',''),
 ('separator','','',''),('pending','Properties','','')]
CACHE={};PREVIOUS={}
def component(c):return c.mode in {'EDIT_MESH','EDIT_CURVE','EDIT_SURFACE','EDIT_LATTICE','EDIT_CURVES'}
def button_label(c):return 'Cluster' if component(c) else 'Group'
def shortcut(label,default):
 import keyboard_mapping as keys
 if keys.ACTIVE==keys.FACTORY:return default
 native={'Create Group':'Create Group from Objects','Delete Selected Permanent':'Delete Selected Permanently','Info Scene...':'Info Scene','Info Selection...':'Info Selection'}.get(label,label)
 entry=next((r for r in keys.ROWS if r['group']=='XSI' and r['name']==native),None)
 if not entry:return default
 value=keys.effective(keys.ACTIVE,entry)
 return keys.label(value) if value else ''
def object_groups(c):return [g for g in sets.groups(c) if not g.get('openxsi_component_object') and not g.library]
def group_choices(self,c):
 data=tuple((g.name,g.as_pointer()) for g in object_groups(c))
 if data not in CACHE:CACHE[data]=[(g.name,g.name,'') for g in object_groups(c)] or [('NONE','No groups','')]
 return CACHE[data]
def enabled(c,label,path):
 if label in GROUPS:
  if c.mode!='OBJECT':return False
  chosen=__import__('viewport_behavior').selected(c)
  if label=='Create Group':return bool(chosen)
  return bool(object_groups(c)) and (bool(chosen) if label!='Remove Group' else True)
 if label in CLUSTERS:
  if c.mode!='EDIT_MESH' or not c.object or c.object.type!='MESH':return False
  if label in {'Create Cluster with Center','Create Non-Overlapping Cluster'}:return False
  if label=='Create Cluster':
   import bmesh
   return any(e.select and not e.hide for o in c.view_layer.objects if o.type=='MESH' and o.mode=='EDIT' for e in sets.elements(bmesh.from_edit_mesh(o.data),sets.domain(c)))
  return bool(sets.clusters(c.object))
 return path in menus.COMMANDS and menus.allowed(path,c)
class GroupChooser(bpy.types.Operator):
 bl_idname='openxsi.edit_group';bl_label='Edit Group';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(s,s.title(),'') for s in ['ADD','REMOVE','DELETE']])
 group:bpy.props.EnumProperty(name='Group',items=group_choices)
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT' and bool(object_groups(c))
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=300)
 def draw(self,c):self.layout.prop(self,'group')
 def execute(self,c):return bpy.ops.openxsi.object_group(action=self.action,group=self.group)
class Action(bpy.types.Operator):
 bl_idname='openxsi.edit_context_action';bl_label='Edit Command'
 path:bpy.props.StringProperty()
 @classmethod
 def description(cls,c,p):return menus.NOTES.get(p.path,'Run the selected Edit command')
 def invoke(self,c,event):
  import xsi_layout
  a=xsi_layout.target_view(c)
  if not a:return {'CANCELLED'}
  label=next((label for kind,label,path,key in ROWS if path==self.path),'')
  with c.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
   if not enabled(bpy.context,label,self.path):return {'CANCELLED'}
   if label=='Create Group':bpy.ops.openxsi.object_group('INVOKE_DEFAULT',True,action='CREATE')
   elif label in GROUPS:bpy.ops.openxsi.edit_group('INVOKE_DEFAULT',action={'Add to Group':'ADD','Remove from Group':'REMOVE','Remove Group':'DELETE'}[label])
   else:bpy.ops.openxsi.toolbar_command('INVOKE_DEFAULT',path=self.path)
  return {'FINISHED'}
class PendingProperties(bpy.types.Menu):
 bl_idname='OPENXSI_MT_edit_pending_properties';bl_label='Properties'
 def draw(self,c):self.layout.label(text='Native submenu contents pending')
class EditContext(bpy.types.Menu):
 bl_idname='OPENXSI_MT_edit_context';bl_label='Edit'
 def draw(self,c):
  import xsi_layout
  a=xsi_layout.target_view(c);self.layout.operator_context='INVOKE_DEFAULT';self.layout.ui_units_x=19;layout=self.layout.column(align=True)
  layout.label(text='················································')
  for kind,label,path,key in ROWS:
   if kind=='separator':layout.separator();continue
   row=layout.row()
   if kind=='branch':row.enabled=path in menus.MENU_IDS;row.menu(menus.MENU_IDS.get(path,'OPENXSI_MT_edit_pending_properties'),text=label);continue
   if kind=='pending':row.enabled=False;row.menu('OPENXSI_MT_edit_pending_properties',text=label);continue
   ok=False
   if a:
    with c.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):ok=enabled(bpy.context,label,path)
   hint=shortcut(label,key)
   row.enabled=ok;row.operator('openxsi.edit_context_action',text=label+('    '+hint if hint else '')).path=path
CLASSES=[GroupChooser,Action,PendingProperties,EditContext]
def register():
 for cls in CLASSES:bpy.utils.register_class(cls)
 routes={'Edit/Create Group':('openxsi.object_group',{'action':'CREATE'}),'Edit/Add to Group':('openxsi.edit_group',{'action':'ADD'}),'Edit/Remove from Group':('openxsi.edit_group',{'action':'REMOVE'}),'Edit/Remove Group':('openxsi.edit_group',{'action':'DELETE'})}
 for path,route in routes.items():PREVIOUS[path]=menus.COMMANDS.get(path);menus.COMMANDS[path]=route
def unregister():
 for path,route in PREVIOUS.items():
  if route is None:menus.COMMANDS.pop(path,None)
  else:menus.COMMANDS[path]=route
 PREVIOUS.clear()
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
 CACHE.clear()
