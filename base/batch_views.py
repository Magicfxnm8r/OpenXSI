"""Bounded view, optional-panel and local document counterparts for batch 0.449."""
import bpy,json,math
from pathlib import Path
R=Path(__file__).resolve().parent
MAPPINGS={}
PANELS={'MCP':'mcp','Main Shelf':'shelf','Module Menu':'module','Panel Switcher':'switcher','Playback':'playback','Send To':'send','Timeline':'timeline','Timerange':'range'}
for label,key in PANELS.items():MAPPINGS['View/Optional Panels/'+label]=('openxsi.optional_panels',dict(action=key))
for label,key in [('Hide All','HIDE'),('Show All','SHOW'),('Restore Default','DEFAULT')]:MAPPINGS['View/Optional Panels/'+label]=('openxsi.optional_panels',dict(action=key))
MAPPINGS['View/Toolbars/Main Shelf']=('openxsi.optional_panels',dict(action='shelf'))
VIEW_RECIPES={'View/General/Object View':'OBJECT','View/Animation/Weight Paint Panel':'WEIGHTS','View/Rendering/Texturing/Shader Code Editor':'CODE','View/Rendering/Texturing/Render Preview':'PREVIEW','View/ICE/ICE Attribute Editor':'ATTRIBUTES','View/General/Scene Debugger':'DEBUG','View/Layouts/Save Layouts':'SAVE_LAYOUT'}
for path,command in VIEW_RECIPES.items():MAPPINGS[path]=('openxsi.batch_view',dict(command=command))
HELP={'Help/1-Minute Startup Movies':'MOVIES','Help/About Autodesk Softimage...':'ABOUT','Help/Learning Path':'LEARN','Help/Resources and Tools/Mental Ray Help':'MENTAL','Help/Resources and Tools/Syflex Help':'SYFLEX','Help/Softimage Help':'HELP','Help/Softimage SDK Help':'SDK','Help/What\'s New':'NEW'}
for path,kind in HELP.items():MAPPINGS[path]=('openxsi.local_help',dict(kind=kind))
HELP_ROOT=Path('D:/My Documents/Softimage_Docs/softimage_2015_offline_help_enu')
MOVIES=Path('C:/Program Files/Autodesk/Softimage 2015 SP2/Data/NetView_Database/Movies')
def resource(kind):
 return {'HELP':HELP_ROOT/'userguide/index.html','SDK':HELP_ROOT/'sdkguide/index.html','MENTAL':HELP_ROOT/'userguide/files/renderoptions_mr_ActivatingthementalrayRenderer.htm','SYFLEX':HELP_ROOT/'userguide/files/cloth_AboutClothSimulations.htm','MOVIES':R/'reference/batch-449/startup-movies.html','LEARN':R/'reference/batch-449/learning-path.html','NEW':R/'NATIVE-PARITY-0.449.md'}.get(kind)
def script_text(c):
 mat=c.object.active_material if c.object else None
 return next((n.script for n in mat.node_tree.nodes if n.type=='SCRIPT' and n.mode=='INTERNAL' and n.script),None) if mat and mat.node_tree else None
def available(path,c):
 if path in HELP:return HELP[path]=='ABOUT' or bool(resource(HELP[path]) and resource(HELP[path]).exists())
 if path not in VIEW_RECIPES:return bool(c.screen)
 cmd=VIEW_RECIPES[path]
 if cmd=='WEIGHTS':return bool(c.object and c.object.type=='MESH' and c.mode in {'OBJECT','PAINT_WEIGHT'} and not c.object.library and not c.object.data.library)
 if cmd=='PREVIEW':
  import render_preview
  return bool(render_preview.target(c) and (render_preview.active(c) or c.scene.render.engine in render_preview.ENGINES))
 if cmd=='CODE':return script_text(c) is not None
 if cmd=='OBJECT':return bool(c.selected_objects and c.mode=='OBJECT')
 if cmd=='ATTRIBUTES':return bool(c.object and c.object.type in {'MESH','POINTCLOUD','CURVES'})
 return bool(c.screen)
def new_editor(c,kind):
 before={w.as_pointer() for w in c.window_manager.windows};bpy.ops.screen.area_dupli('INVOKE_DEFAULT')
 window=next((w for w in c.window_manager.windows if w.as_pointer() not in before),None)
 if not window:raise ValueError('The editor window could not be created')
 area=window.screen.areas[0];area.type=kind;window.screen['openxsi_batch_view']=True
 return window,area
def layout_data(c):
 import layout_state
 return dict(schema=1,views=[dict(rotation=list(a.spaces.active.region_3d.view_rotation),location=list(a.spaces.active.region_3d.view_location),distance=a.spaces.active.region_3d.view_distance,perspective=a.spaces.active.region_3d.view_perspective,camera=a.spaces.active.camera.name if a.spaces.active.camera else None) for a in sorted(layout_state.views(c.screen),key=lambda a:(-a.y,a.x))],areas=[dict(type=a.type,x=a.x,y=a.y,width=a.width,height=a.height) for a in c.screen.areas],panels={key:bool(c.screen.get('openxsi_optional_'+key,True)) for key in PANELS.values()})
def apply_layout(c,data):
 import layout_state
 if data.get('schema')!=1:raise ValueError('Unsupported view-layout preset')
 views=sorted(layout_state.views(c.screen),key=lambda a:(-a.y,a.x));records=data['views']
 if len(views)!=len(records):raise ValueError('Preset viewport count differs; editor splits are not rebuilt')
 for rec in records:
  if len(rec['rotation'])!=4 or len(rec['location'])!=3 or not all(math.isfinite(v) for v in rec['rotation']+rec['location']+[rec['distance']]) or rec['distance']<=0 or rec['perspective'] not in {'PERSP','ORTHO','CAMERA'}:raise ValueError('Invalid viewport preset')
 for area,rec in zip(views,records):
  rv=area.spaces.active.region_3d;rv.view_rotation=rec['rotation'];rv.view_location=rec['location'];rv.view_distance=rec['distance'];rv.view_perspective=rec['perspective'];area.spaces.active.camera=bpy.data.objects.get(rec.get('camera','')) if rec.get('camera') else None
 for key,value in data.get('panels',{}).items():
  if key in PANELS.values():c.screen['openxsi_optional_'+key]=bool(value)
def debug_scene(scene):
 result=[]
 for obj in scene.objects:
  if not all(math.isfinite(v) for row in obj.matrix_world for v in row):result.append(obj.name+': nonfinite transform')
  if obj.type=='MESH':
   if not all(math.isfinite(v) for p in obj.data.vertices for v in p.co):result.append(obj.name+': nonfinite mesh point')
   if any(m.type=='HOOK' and not m.object for m in obj.modifiers):result.append(obj.name+': Hook without target')
  if obj.get('openxsi_hair_error'):result.append(obj.name+': '+obj['openxsi_hair_error'])
 return result or ['No supported integrity problems found']
class BatchView(bpy.types.Operator):
 bl_idname='openxsi.batch_view';bl_label='OpenXSI View'
 command:bpy.props.StringProperty();filepath:bpy.props.StringProperty(subtype='FILE_PATH');load:bpy.props.BoolProperty(name='Load existing view preset',default=False)
 def invoke(self,c,event):
  if self.command=='DEBUG':return c.window_manager.invoke_popup(self,width=480)
  if self.command=='SAVE_LAYOUT':self.filepath=str(R/'profile/view-layout.json');c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  return self.execute(c)
 def draw(self,c):
  if self.command=='DEBUG':
   self.layout.label(text=str(len(c.scene.objects))+' objects; '+str(len(bpy.data.meshes))+' mesh data blocks')
   for line in debug_scene(c.scene)[:100]:self.layout.label(text=line)
  elif self.command=='SAVE_LAYOUT':self.layout.prop(self,'load');self.layout.label(text='View poses and panel visibility; editor splits not rebuilt')
 def execute(self,c):
  try:
   cmd=self.command
   if cmd=='SAVE_LAYOUT':
    path=Path(self.filepath)
    if path.suffix.lower()!='.json':raise ValueError('Choose a .json view preset')
    if self.load:apply_layout(c,json.loads(path.read_text()))
    else:
     if path.exists():raise ValueError('Choose a new preset name; existing layouts are preserved')
     path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(layout_data(c),indent=2))
   elif cmd=='WEIGHTS':
    if not available('View/Animation/Weight Paint Panel',c):raise ValueError('Select an editable mesh in Object or Weight Paint mode')
    if c.mode!='PAINT_WEIGHT':bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    return bpy.ops.openxsi.weight_settings('INVOKE_DEFAULT')
   elif cmd=='PREVIEW':
    __import__('render_preview').apply(c,'TOGGLE')
   elif cmd=='DEBUG':
    c.scene['openxsi_debug_report']=json.dumps(debug_scene(c.scene));return {'FINISHED'}
   elif cmd=='CODE':
    text=script_text(c)
    if not text:raise ValueError('Select a material containing an internal OSL Script node')
    window,area=new_editor(c,'TEXT_EDITOR');area.spaces.active.text=text
   elif cmd=='ATTRIBUTES':
    if not available('View/ICE/ICE Attribute Editor',c):raise ValueError('Select mesh, point-cloud or curve geometry')
    new_editor(c,'SPREADSHEET')
   elif cmd=='OBJECT':
    if not c.selected_objects or c.mode!='OBJECT':raise ValueError('Select objects in Object mode')
    window,area=new_editor(c,'VIEW_3D')
    with c.temp_override(window=window,area=area,region=next(r for r in area.regions if r.type=='WINDOW')):bpy.ops.view3d.localview(frame_selected=False)
   else:raise ValueError('Unknown view command')
  except (ValueError,RuntimeError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
class OptionalPanels(bpy.types.Operator):
 bl_idname='openxsi.optional_panels';bl_label='Optional Panels'
 action:bpy.props.StringProperty()
 def execute(self,c):
  if self.action in {'HIDE','SHOW','DEFAULT'}:
   for key in PANELS.values():c.screen['openxsi_optional_'+key]=self.action!='HIDE' and (self.action=='SHOW' or key not in {'shelf','send'})
   if self.action!='HIDE':c.window_manager.openxsi_bar_toolbars=True
  elif self.action in PANELS.values():
   key='openxsi_optional_'+self.action;c.screen[key]=not c.screen.get(key,True)
  else:return {'CANCELLED'}
  for area in c.screen.areas:area.tag_redraw()
  return {'FINISHED'}
 def invoke(self,c,event):
  result=self.execute(c)
  if result=={'FINISHED'}:bpy.ops.wm.call_panel('INVOKE_DEFAULT',name='OPENXSI_PT_optional_449',keep_open=True)
  return result
class OptionalPanel(bpy.types.Panel):
 bl_idname='OPENXSI_PT_optional_449';bl_label='Optional Panels';bl_space_type='VIEW_3D';bl_region_type='HEADER'
 def draw(self,c):
  layout=self.layout
  for label,key in PANELS.items():
   enabled=c.screen.get('openxsi_optional_'+key,True);row=layout.row();row.operator('openxsi.optional_panels',text=label,icon='CHECKBOX_HLT' if enabled else 'CHECKBOX_DEHLT').action=key
   if not enabled:continue
   box=layout.box()
   if key=='mcp' and c.object:
    for prop in ['openxsi_position','openxsi_rotation','scale']:box.prop(c.object,prop)
   elif key=='shelf':
    for name in ['Cube','Sphere','Cylinder']:
     box.operator('openxsi.toolbar_command',text=name).path='Model/Get/Primitive/Polygon Mesh/'+name
   elif key=='module':
    for name in ['Model','Animate','Render','ICE','Simulate','Hair']:box.operator('openxsi.workflow',text=name).name=name
   elif key=='switcher':
    for name,cmd in [('Object View','OBJECT'),('Attributes','ATTRIBUTES'),('Scene Debugger','DEBUG')]:box.operator('openxsi.batch_view',text=name).command=cmd
   elif key=='playback':
    row=box.row();row.operator('screen.frame_jump',text='Start').end=False;row.operator('screen.animation_play',text='Play/Stop');row.operator('screen.frame_jump',text='End').end=True
   elif key=='send':
    for label,path in [('FBX Export','File/Export/Export FBX...'),('OBJ Export','File/Export/Obj File...')]:box.operator('openxsi.toolbar_command',text=label).path=path
    box.label(text='File exchange; external application sync unavailable')
   elif key=='timeline':box.prop(c.scene,'frame_current');box.operator('openxsi.transform_key',text='Set Transform Key')
   elif key=='range':box.prop(c.scene,'frame_start');box.prop(c.scene,'frame_end');box.prop(c.scene,'use_preview_range')
class LocalHelp(bpy.types.Operator):
 bl_idname='openxsi.local_help';bl_label='Open XSI Help'
 kind:bpy.props.StringProperty()
 def invoke(self,c,event):
  if self.kind=='ABOUT':return c.window_manager.invoke_popup(self,width=450)
  return self.execute(c)
 def draw(self,c):
  self.layout.label(text='Open XSI compatibility project 0.449');self.layout.label(text='Blender '+bpy.app.version_string+' backend; Softimage reference 2015 SP2');self.layout.label(text='Not Autodesk Softimage; native parity remains unfinished')
 def execute(self,c):
  if self.kind=='ABOUT':return {'FINISHED'}
  path=resource(self.kind)
  if not path or not path.exists():self.report({'WARNING'},'Local documentation is unavailable');return {'CANCELLED'}
  return bpy.ops.wm.url_open(url=path.as_uri())
def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]='Bounded host view/local-document counterpart. Optional controls use a compact popup, not native embedded panel placement. Native UI, ICE evaluation, layout splits and renderer equivalence are incomplete. Missing resources disable help routes.'
CLASSES=[BatchView,OptionalPanels,OptionalPanel,LocalHelp]
def register():
 for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
