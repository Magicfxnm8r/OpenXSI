"""Declarative synoptic controls and guarded single-model library commit."""
import bpy,json,math,hashlib,os,tempfile,shutil,uuid
from pathlib import Path
def validate_synoptic(path):
 path=Path(bpy.path.abspath(str(path))).resolve()
 if path.suffix.lower()!='.json' or not path.is_file():raise ValueError('Choose an OpenXSI synoptic JSON file; native HTML scripts are not executed')
 if path.stat().st_size>1024*1024:raise ValueError('Synoptic definition exceeds 1 MB')
 data=json.loads(path.read_text(encoding='utf-8'));buttons=data.get('buttons') if isinstance(data,dict) else None
 if not isinstance(buttons,list) or not 1<=len(buttons)<=200:raise ValueError('Synoptic needs 1-200 declarative buttons')
 if 'title' in data and (not isinstance(data['title'],str) or len(data['title'])>128):raise ValueError('Synoptic title must be short text')
 for b in buttons:
  if not isinstance(b,dict) or not isinstance(b.get('label'),str) or not b['label'] or len(b['label'])>128:raise ValueError('Each control needs a short label')
  if b.get('action','SELECT') not in {'SELECT','KEY_TRANSFORM','SET_PROPERTY'}:raise ValueError('Unsupported synoptic action; scripts are not allowed')
  names=b.get('objects',[])
  if not isinstance(names,list) or not names or len(names)>512 or any(not isinstance(n,str) or not n or len(n)>256 for n in names):raise ValueError('Each control needs object names')
  if b.get('action')=='SET_PROPERTY':
   key=b.get('key');value=b.get('value')
   if not isinstance(key,str) or not key or len(key)>128 or type(value) not in {bool,int,float,str} or (type(value) is float and not math.isfinite(value)):raise ValueError('Use a scalar custom-property name and value')
 return data,path
def attach(c,path):
 o=c.object
 if not o or o.library or o.override_library:raise ValueError('Select a local object or model root')
 data,path=validate_synoptic(path);o['openxsi_synoptic']=json.dumps(data);o['openxsi_synoptic_file']=str(path);return o
def activate(c,owner,index):
 data=json.loads(owner['openxsi_synoptic']);button=data['buttons'][index];targets=[c.scene.objects.get(name) for name in button['objects']]
 if any(o is None for o in targets):raise ValueError('One or more synoptic targets are unavailable')
 action=button.get('action','SELECT')
 if action=='SELECT':__import__('viewport_behavior').select_logical(c,targets,targets[0])
 elif action=='KEY_TRANSFORM':
  if any(o.library or o.override_library for o in targets):raise ValueError('Linked targets are preserved')
  for o in targets:
   for path in ['location',__import__('animate_tools').rotation_path(o),'scale']:o.keyframe_insert(data_path=path,frame=c.scene.frame_current)
 else:
  if any(o.library or o.override_library for o in targets):raise ValueError('Linked targets are preserved')
  for o in targets:o[button['key']]=button['value']
class SynopticAttach(bpy.types.Operator):
 bl_idname='openxsi.synoptic_attach';bl_label='Synoptic Property - OpenXSI Controls';bl_options={'REGISTER','UNDO'}
 filepath:bpy.props.StringProperty(subtype='FILE_PATH');filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
 source:bpy.props.EnumProperty(items=[('AUTO','Create Selection Controls','Create controls for this object and its descendants'),('FILE','Load OpenXSI JSON','Load declarative controls; native HTML scripts are not executed')])
 def invoke(self,c,e):return c.window_manager.invoke_props_dialog(self,width=460)
 def draw(self,c):
  self.layout.prop(self,'source',text='Controls')
  if self.source=='FILE':self.layout.prop(self,'filepath');self.layout.label(text='OpenXSI declarative JSON; native HTML scripts are not imported.')
  else:self.layout.label(text='Creates selection controls for the root and up to 127 descendants.')
 def execute(self,c):
  try:
   if self.source=='FILE' or self.filepath:owner=attach(c,self.filepath)
   else:
    owner=c.object
    if not owner or owner.library or owner.override_library:raise ValueError('Choose a local object or model root')
    objects=[owner]+list(owner.children_recursive)[:127]
    owner['openxsi_synoptic']=json.dumps({'title':'Selection Controls','buttons':[{'label':o.name,'objects':[o.name]} for o in objects]});owner['openxsi_synoptic_file']=''
  except (ValueError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  if not bpy.app.background:bpy.ops.openxsi.synoptic_view('INVOKE_DEFAULT',owner=owner.name)
  return {'FINISHED'}
class SynopticAction(bpy.types.Operator):
 bl_idname='openxsi.synoptic_action';bl_label='Synoptic Control';bl_options={'REGISTER','UNDO'}
 owner:bpy.props.StringProperty();index:bpy.props.IntProperty(min=0)
 def execute(self,c):
  try:activate(c,c.scene.objects[self.owner],self.index)
  except (ValueError,KeyError,IndexError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
class SynopticView(bpy.types.Operator):
 bl_idname='openxsi.synoptic_view';bl_label='Synoptic Controls'
 owner:bpy.props.StringProperty()
 def invoke(self,c,e):
  if not self.owner and c.object:self.owner=c.object.name
  if not c.scene.objects.get(self.owner) or not c.scene.objects[self.owner].get('openxsi_synoptic'):return {'CANCELLED'}
  return c.window_manager.invoke_popup(self,width=420)
 def draw(self,c):
  o=c.scene.objects.get(self.owner)
  if not o:return
  data=json.loads(o['openxsi_synoptic']);self.layout.label(text=data.get('title','Synoptic')+' - '+o.name)
  for i,b in enumerate(data['buttons']):op=self.layout.operator(SynopticAction.bl_idname,text=b['label']);op.owner=o.name;op.index=i
 def execute(self,c):return {'FINISHED'}
def commit_info(c,filepath=''):
 o=c.object;collection=o.instance_collection if o and o.type=='EMPTY' else None
 if not collection or collection.library or o.library or o.override_library:raise ValueError('Make the referenced collection local before committing it')
 if collection.children or o.name in collection.all_objects:raise ValueError('Commit currently requires a flat, nonrecursive single-model collection')
 path=Path(bpy.path.abspath(filepath or o.get('openxsi_library_path',''))).resolve();name=o.get('openxsi_collection_name',collection.name)
 if path.suffix.lower()!='.blend' or not path.is_file():raise ValueError('Choose an existing single-model .blend collection library')
 if bpy.data.filepath and path==Path(bpy.data.filepath).resolve():raise ValueError('The current scene file cannot be overwritten as a model reference')
 if collection.name!=name:raise ValueError('Local collection name must match the source reference name: '+name)
 with bpy.data.libraries.load(str(path),link=False) as (source,target):
  if source.scenes or source.collections!=[name]:raise ValueError('Commit currently supports standalone single-collection model libraries only; scene and multi-model files are preserved')
 return o,collection,path,hashlib.sha256(path.read_bytes()).hexdigest()
def commit(c,filepath='',expected=''):
 o,collection,path,digest=commit_info(c,filepath)
 if expected and digest!=expected:raise ValueError('The reference changed after confirmation; inspect it before trying again')
 fd,temporary=tempfile.mkstemp(prefix='openxsi-commit-',suffix='.blend',dir=path.parent);os.close(fd);temporary=Path(temporary)
 backup=path.with_name(path.name+'.OpenXSI-'+uuid.uuid4().hex[:8]+'.bak')
 try:
  bpy.data.libraries.write(str(temporary),{collection},compress=True)
  if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('The source reference changed during export')
  shutil.copy2(path,backup);os.replace(temporary,path);o['openxsi_last_reference_backup']=str(backup);return backup
 finally:
  if temporary.exists():temporary.unlink()
class Commit(bpy.types.Operator):
 bl_idname='openxsi.commit_reference';bl_label='Commit to Reference'
 filepath:bpy.props.StringProperty(subtype='FILE_PATH');expected:bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})
 def invoke(self,c,e):
  try:o,collection,path,digest=commit_info(c,self.filepath);self.filepath=str(path);self.expected=digest
  except (ValueError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return c.window_manager.invoke_confirm(self,e,title='Commit to Reference',message='Replace '+str(path)+' with this local model? A backup will be kept.')
 def execute(self,c):
  try:backup=commit(c,self.filepath,self.expected)
  except (ValueError,OSError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  self.report({'INFO'},'Reference committed. Backup: '+str(backup));return {'FINISHED'}
MAP={'Property/Synoptic':('openxsi.synoptic_attach',{}),'Model/Modify/Model/Advanced/Commit To Reference':('openxsi.commit_reference',{}),'View/Synoptic Controls...':('openxsi.synoptic_view',{})}
def register():
 for cls in [SynopticAttach,SynopticAction,SynopticView,Commit]:bpy.utils.register_class(cls)
 m=__import__('menu_system')
 for path,entry in MAP.items():m.COMMANDS[path]=entry
 m.CATALOG['View'].append('Synoptic Controls...');m.NOTES['Property/Synoptic']='OpenXSI declarative selection/key/property controls; native HTML/VBScript/JScript synoptics are not executed.';m.NOTES['Model/Modify/Model/Advanced/Commit To Reference']='Confirmed single-collection .blend library commit with backup and change checks; native .emdl/delta commits are not implemented.'
def unregister():
 m=__import__('menu_system')
 for path in MAP:m.COMMANDS.pop(path,None)
 if 'Synoptic Controls...' in m.CATALOG['View']:m.CATALOG['View'].remove('Synoptic Controls...')
 for cls in [Commit,SynopticView,SynopticAction,SynopticAttach]:bpy.utils.unregister_class(cls)
