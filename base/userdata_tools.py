"""Typed, sparse point-cluster user data. JSON is an OpenXSI format, not native blobs."""
import bpy,bmesh,json,uuid,re,math,hashlib,copy
ROOT='Property/User Data Map/'
ACTIONS={'New Template':'TEMPLATE','New Template Parameter':'PARAMETER','New Templated Data Map':'MAP','Set User Data Value':'SET','Edit User Data Value':'EDIT'}
MAPPINGS={ROOT+k:('openxsi.user_data',{'action':v}) for k,v in ACTIONS.items()}
TEMPLATES='openxsi_user_templates';MAPS='openxsi_user_maps';TYPES=['Float','Integer','Boolean','String'];LAST_ERROR=''
def load(obj,key):
 value=json.loads(obj.get(key,'{}'))
 if not isinstance(value,dict):raise ValueError('Invalid stored user-data schema')
 return value
def save(obj,key,value):obj[key]=json.dumps(value,ensure_ascii=False,sort_keys=True)
def editable(obj):return bool(obj and not obj.library and getattr(obj,'is_editable',True))
def topology(obj):
 if obj.mode=='EDIT':obj.update_from_editmode()
 mesh=obj.data;return hashlib.sha256(json.dumps([len(mesh.vertices),[list(e.vertices) for e in mesh.edges],[list(f.vertices) for f in mesh.polygons]],separators=(',',':')).encode()).hexdigest()
def members(obj,group_name):
 if obj.mode=='EDIT':obj.update_from_editmode()
 group=obj.vertex_groups.get(group_name)
 if group is None:raise ValueError('Point cluster no longer exists or was renamed')
 return [v.index for v in obj.data.vertices if any(g.group==group.index for g in v.groups)]
def selected(obj):
 if obj.mode!='EDIT':raise ValueError('Select point components in Edit mode')
 bm=bmesh.from_edit_mesh(obj.data);return sorted(v.index for v in bm.verts if v.select)
def all_templates():
 return [(obj,key,t) for obj in bpy.data.objects for key,t in load(obj,TEMPLATES).items()]
def find_template(key):
 return next(((o,t) for o,k,t in all_templates() if k==key),None)
def used(key):return any(m['template']==key for obj in bpy.data.objects for m in load(obj,MAPS).values())
def unique(name,names):
 if len(name)>40 or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name):raise ValueError('Names must start with a letter/underscore and contain letters, numbers or underscores')
 result=name;i=1
 while result in names:result=name+str(i);i+=1
 return result
def coerce(field,value):
 typ=field['type']
 if typ=='String':
  if not isinstance(value,str):raise ValueError('Expected a string for '+field['name'])
  if len(value)>65536:raise ValueError('String exceeds this build\'s 65,536-character limit')
  return value
 if typ=='Boolean':
  if isinstance(value,str):
   if value.casefold() not in {'true','false','1','0'}:raise ValueError('Boolean must be true or false')
   return value.casefold() in {'true','1'}
  if not isinstance(value,bool):raise ValueError('Expected a Boolean')
  return value
 try:val=float(value)
 except (TypeError,ValueError):raise ValueError('Expected a number for '+field['name'])
 if not math.isfinite(val):raise ValueError('Values must be finite')
 if typ=='Integer':
  if val!=int(val):raise ValueError('Integer values must be whole numbers')
  val=int(val)
  if not -(2**31)<=val<2**31:raise ValueError('Integer exceeds 32-bit range')
 if not field['min']<=val<=field['max']:raise ValueError(field['name']+' is outside its Value Range')
 return val
def new_template(obj,name):
 if not editable(obj):raise ValueError('Template owner is not editable')
 templates=load(obj,TEMPLATES);name=unique(name,[t['name'] for t in templates.values()]);key=uuid.uuid4().hex;slot='UDTemplate_'+name
 if slot in obj:raise ValueError('A custom property already uses this template name')
 templates[key]={'name':name,'fields':[],'property_key':slot};obj[slot]={};save(obj,TEMPLATES,templates);obj['openxsi_active_user_template']=key;return key
def parameter(obj,key,name,typ,default,lo=-100,hi=100,ui_min=-1,ui_max=1,ui_enabled=False):
 templates=load(obj,TEMPLATES)
 if key not in templates:raise ValueError('Select a template owned by this object')
 if used(key):raise ValueError('Template is used by a map; its parameter structure is locked')
 if typ not in TYPES:raise ValueError('Unsupported Value Type')
 fields=templates[key]['fields']
 if len(fields)>=24:raise ValueError('This build supports 24 scalar parameters per template')
 name=unique(name,[f['name'] for f in fields]);field={'name':name,'type':typ,'min':float(lo),'max':float(hi),'ui_min':float(ui_min),'ui_max':float(ui_max),'ui_enabled':bool(ui_enabled)}
 if typ in {'Float','Integer'}:
  if not all(math.isfinite(v) for v in [field['min'],field['max'],field['ui_min'],field['ui_max']]) or lo>hi:raise ValueError('Invalid Value Range')
  if ui_enabled and not lo<=ui_min<=ui_max<=hi:raise ValueError('UI Range must fit inside Value Range')
 if typ=='Integer' and (lo!=int(lo) or hi!=int(hi) or lo<-(2**31) or hi>=2**31):raise ValueError('Integer ranges require 32-bit whole-number bounds')
 field['default']=coerce(field,default);fields.append(field);slot=templates[key]['property_key'];obj[slot][name]=field['default'];save(obj,TEMPLATES,templates);return field

def new_map(obj,key,name,group):
 if not editable(obj) or obj.type!='MESH' or obj.mode!='OBJECT':raise ValueError('Select a mesh point cluster in Object mode')
 found=find_template(key)
 if not found or not found[1]['fields']:raise ValueError('Select a template with at least one parameter')
 ids=members(obj,group)
 if not ids:raise ValueError('Point cluster is empty')
 maps=load(obj,MAPS);name=unique(name,[m['name'] for m in maps.values()]);ident=uuid.uuid4().hex
 maps[ident]={'name':name,'template':key,'cluster':group,'members':ids,'topology':topology(obj),'entries':{}};save(obj,MAPS,maps);obj['openxsi_active_user_map']=ident;return ident

def checked_map(obj,key):
 maps=load(obj,MAPS)
 if key not in maps:raise ValueError('User data map no longer exists')
 m=maps[key];found=find_template(m['template'])
 if not found:raise ValueError('Template is missing; stored component data is retained but cannot be edited')
 if obj.type!='MESH' or topology(obj)!=m['topology']:raise ValueError('Topology changed; component indices cannot be safely remapped')
 if members(obj,m['cluster'])!=m['members']:raise ValueError('Point-cluster membership changed; map is preserved but editing is blocked')
 return maps,m,found[1]
def read(obj,key,index):
 maps,m,t=checked_map(obj,key)
 if index not in m['members']:raise ValueError('Component is outside the map cluster')
 return copy.deepcopy(m['entries'].get(str(index),{f['name']:f['default'] for f in t['fields']}))
def write(obj,key,indices,values):
 if not editable(obj):raise ValueError('Map owner is read-only')
 maps,m,t=checked_map(obj,key)
 if not indices or not set(indices)<=set(m['members']):raise ValueError('Select point components within the map cluster')
 if set(values)!={f['name'] for f in t['fields']}:raise ValueError('Data fields no longer match the template')
 data={f['name']:coerce(f,values[f['name']]) for f in t['fields']}
 if len(json.dumps(data,ensure_ascii=False).encode('utf-8'))*len(indices)>16*1024*1024:raise ValueError('This edit exceeds the 16 MiB record-write limit')
 for i in indices:m['entries'][str(i)]=copy.deepcopy(data)
 save(obj,MAPS,maps)
def _available(path,c):
 obj=c.object;action=ACTIONS[path.rsplit('/',1)[-1]]
 if not editable(obj):return False
 if action=='TEMPLATE':return c.mode=='OBJECT'
 if action=='PARAMETER':
  templates=load(obj,TEMPLATES);return c.mode=='OBJECT' and (not templates or any(not used(k) for k in templates))
 if action=='MAP':return c.mode=='OBJECT' and obj.type=='MESH' and obj.vertex_groups.active is not None and bool(all_templates())
 if obj.type!='MESH' or c.mode!='EDIT_MESH':return False
 ids=selected(obj)
 for key,m in load(obj,MAPS).items():
  try:
   if ids and set(ids)<=set(m['members']) and checked_map(obj,key):return True
  except ValueError:pass
 return False
def available(path,c):
 try:return bool(_available(path,c))
 except (ValueError,TypeError,KeyError,AttributeError):return False

# Form definitions use native documented labels. Cluster scope is deliberately points only.
def form(obj,action,map_id=None):
 fields=[];values={};data={'action':action,'object_name':obj.name}
 def add(key,label,value,kind='text',options=None):fields.append(dict(key=key,label=label,kind=kind,options=options));values[key]=value
 if action=='TEMPLATE':add('name','Name','CustomPset')
 elif action=='PARAMETER':
  templates=load(obj,TEMPLATES);options=[(k,t['name']) for k,t in templates.items() if not used(k)];key=obj.get('openxsi_active_user_template')
  if options and key not in dict(options):key=options[0][0]
  add('template','Template',key or '', 'enum',options or [('', 'CustomPset (new)')]);add('name','Parameter Name','Parameter');add('type','Value Type','Float','enum',[(x,x) for x in TYPES]);add('default','Default Value','0');add('min','Minimum','-100','number');add('max','Maximum','100','number');add('ui_enabled','Enable',False,'bool');add('ui_min','UI Minimum','-1','number');add('ui_max','UI Maximum','1','number')
 elif action=='MAP':
  options=[(k,o.name+'.'+t['name']) for o,k,t in all_templates() if t['fields']]
  if not options:raise ValueError('Create a template parameter first')
  add('name','Name','UserData');add('template','Template',options[0][0],'enum',options);add('cluster','Point Cluster',obj.vertex_groups.active.name,'enum',[(g.name,g.name) for g in obj.vertex_groups])
 else:
  ids=selected(obj);candidates=[]
  for key,m in load(obj,MAPS).items():
   try:
    checked_map(obj,key)
    if ids and set(ids)<=set(m['members']):candidates.append(key)
   except ValueError:pass
  if not candidates:raise ValueError('Select point members of a valid user data map')
  key=map_id or obj.get('openxsi_active_user_map')
  if key not in candidates:key=candidates[0]
  data.update(map=key,indices=ids);_,m,t=checked_map(obj,key);initial=read(obj,key,ids[0]);data['template_signature']=json.dumps(t['fields'],sort_keys=True);data['field_definitions']=t['fields']
  for f in t['fields']:add(f['name'],f['name'],initial[f['name']],'bool' if f['type']=='Boolean' else 'text' if f['type']=='String' else 'number')
  data['map_choices']=[(k,load(obj,MAPS)[k]['name']) for k in candidates]
  data['map_name']=m['name']
 return data,fields,values

def commit(data,values):
 obj=bpy.data.objects.get(data['object_name'])
 if not obj or not editable(obj):raise ValueError('Owner no longer exists or is read-only')
 # Snapshot only our storage, including concrete custom-parameter values; leave authored properties alone.
 before={k:(obj[k].to_dict() if hasattr(obj[k],'to_dict') else copy.deepcopy(obj[k])) for k in obj.keys() if k.startswith(('openxsi_user_','openxsi_active_user_','UDTemplate_'))}
 try:
  a=data['action']
  if a=='TEMPLATE':new_template(obj,str(values['name']))
  elif a=='PARAMETER':
   key=values['template'] or new_template(obj,'CustomPset');parameter(obj,key,str(values['name']),values['type'],values['default'],float(values['min']) if values['type'] in {'Float','Integer'} else 0,float(values['max']) if values['type'] in {'Float','Integer'} else 1,float(values['ui_min']) if values['type'] in {'Float','Integer'} else 0,float(values['ui_max']) if values['type'] in {'Float','Integer'} else 1,values['ui_enabled'])
  elif a=='MAP':new_map(obj,values['template'],str(values['name']),values['cluster'])
  else:
   _,m,t=checked_map(obj,data['map'])
   if json.dumps(t['fields'],sort_keys=True)!=data['template_signature']:raise ValueError('Template changed while editing')
   write(obj,data['map'],data['indices'],values)
 except Exception:
  for k in list(obj.keys()):
   if k.startswith(('openxsi_user_','openxsi_active_user_','UDTemplate_')) and k not in before:del obj[k]
  for k,v in before.items():obj[k]=v
  raise
class OPENXSI_OT_user_data(bpy.types.Operator):
 bl_idname='openxsi.user_data';bl_label='User Data Map';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(v,k,'') for k,v in ACTIONS.items()])
 def invoke(self,c,event):
  path=ROOT+next(k for k,v in ACTIONS.items() if v==self.action)
  if not available(path,c):return {'CANCELLED'}
  try:data,fields,values=form(c.object,self.action);__import__('userdata_canvas').open_editor(c,data,fields,values)
  except (ValueError,RuntimeError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
class OPENXSI_OT_user_data_commit(bpy.types.Operator):
 bl_idname='openxsi.user_data_commit';bl_label='User Data';bl_options={'UNDO'}
 payload:bpy.props.StringProperty()
 def execute(self,c):
  global LAST_ERROR
  LAST_ERROR='';payload=json.loads(self.payload)
  if c.object is None or c.object.name!=payload['data']['object_name']:
   LAST_ERROR='Select the original owner before applying this form';self.report({'WARNING'},LAST_ERROR);return {'CANCELLED'}
  was_edit=c.object is not None and c.object.mode=='EDIT'
  if was_edit:bpy.ops.object.mode_set(mode='OBJECT')
  try:commit(payload['data'],payload['values'])
  except (ValueError,KeyError,TypeError) as e:LAST_ERROR=str(e);self.report({'WARNING'},str(e));return {'CANCELLED'}
  # Object custom-property records need Blender's global undo, not mesh-only undo.
  # A successful component write therefore ends in Object mode; Cancel never changes mode.
  finally:
   if was_edit and LAST_ERROR:bpy.ops.object.mode_set(mode='EDIT')
  return {'FINISHED'}
def install(menus):
 for path,pair in MAPPINGS.items():
  assert path not in menus.COMMANDS;menus.COMMANDS[path]=pair;menus.NOTES[path]='Typed sparse per-point data on vertex-group clusters. OpenXSI storage; native binary format, non-point clusters and picking sessions differ.'
def register():
 for cls in [OPENXSI_OT_user_data,OPENXSI_OT_user_data_commit]:bpy.utils.register_class(cls)
 __import__('userdata_canvas').register()
def unregister():
 __import__('userdata_canvas').unregister()
 for cls in [OPENXSI_OT_user_data_commit,OPENXSI_OT_user_data]:bpy.utils.unregister_class(cls)

