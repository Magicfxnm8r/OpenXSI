"""Live hierarchy overrides with nearest-owner precedence and reversible bindings."""
import bpy,json
ROOT='Property/Store in Override/'
MAPPINGS={ROOT+k:('openxsi.store_override',{'kind':v}) for k,v in [('Geometry Approximation','GEOMETRY'),('Materials','MATERIAL'),('Selected Properties','PARAMETER'),('Visibility','VISIBILITY')]}
BUSY=False;ERRORS={}
def changed(self,c):self.id_data.update_tag()
class Variant(bpy.types.PropertyGroup):
 original:bpy.props.PointerProperty(type=bpy.types.Material)
 value:bpy.props.PointerProperty(type=bpy.types.Material,update=changed)
class Parameter(bpy.types.PropertyGroup):
 path:bpy.props.StringProperty(default='location')
 component:bpy.props.IntProperty(default=0,min=0,max=3)
 value:bpy.props.FloatProperty(update=changed)
 enabled:bpy.props.BoolProperty(default=True,update=changed)
class Settings(bpy.types.PropertyGroup):
 visibility:bpy.props.BoolProperty(default=False,update=changed)
 hidden:bpy.props.BoolProperty(default=False,update=changed)
 hide_render:bpy.props.BoolProperty(default=False,update=changed)
 geometry:bpy.props.BoolProperty(default=False,update=changed)
 levels:bpy.props.IntProperty(default=1,min=0,max=6,update=changed)
 render_levels:bpy.props.IntProperty(default=2,min=0,max=6,update=changed)
 materials:bpy.props.BoolProperty(default=False,update=changed)
 variants:bpy.props.CollectionProperty(type=Variant)
 parameters:bpy.props.CollectionProperty(type=Parameter)
class Slot(bpy.types.PropertyGroup):
 index:bpy.props.IntProperty()
 link:bpy.props.StringProperty(default='DATA')
 original:bpy.props.PointerProperty(type=bpy.types.Material)
 applied:bpy.props.PointerProperty(type=bpy.types.Material)

def ancestors(obj):
 result=[]
 while obj:result.append(obj);obj=obj.parent
 return result[::-1]
def driver(obj,path,index):
 return next((d for d in (obj.animation_data.drivers if obj.animation_data else []) if d.data_path==path and d.array_index==index),None)
def ours(f):return f and any(v.name=='OPENXSI_OVERRIDE' for v in f.driver.variables)
def scalar(obj,path,index):
 value=obj.path_resolve(path)
 if hasattr(value,'__len__') and not isinstance(value,str):value=value[index]
 if not isinstance(value,(int,float,bool)):raise ValueError('Choose a numeric Object property')
 return value

def drive(obj,path,index,owner,source):
 existing=driver(obj,path,index)
 if existing and not ours(existing):raise ValueError('Existing driver is preserved: '+obj.name+' '+path)
 keys=json.loads(obj.get('openxsi_override_rest','{}'));key=path+'\n'+str(index)
 if key not in keys:keys[key]=scalar(obj,path,index);obj['openxsi_override_rest']=json.dumps(keys)
 value=obj.path_resolve(path);array=hasattr(value,'__len__') and not isinstance(value,str)
 f=existing or (obj.driver_add(path,index) if array else obj.driver_add(path))
 d=f.driver
 if existing and any(v.name=='OPENXSI_OVERRIDE' and v.targets[0].id==owner and v.targets[0].data_path==source for v in d.variables):return key
 var=next((v for v in d.variables if v.name=='OPENXSI_OVERRIDE'),None) or d.variables.new();var.name='OPENXSI_OVERRIDE';var.type='SINGLE_PROP';var.targets[0].id=owner;var.targets[0].data_path=source;d.type='SCRIPTED';d.expression='OPENXSI_OVERRIDE'
 return key

def restore_driver(obj,path,index,value):
 f=driver(obj,path,index)
 if not ours(f):return
 array=hasattr(obj.path_resolve(path),'__len__') and not isinstance(obj.path_resolve(path),str)
 if array:
  obj.driver_remove(path,index)
  target=obj[path[2:-2]] if path.startswith('["') else getattr(obj,path);target[index]=value
 else:
  obj.driver_remove(path)
  if path.startswith('["'):obj[path[2:-2]]=value
  else:setattr(obj,path,value)

def sync_object(obj):
 chain=ancestors(obj);required=set()
 visible=next((o for o in reversed(chain) if o.openxsi_overrides.visibility),None)
 if visible:
  required.add(drive(obj,'hide_viewport',0,visible,'openxsi_overrides.hidden'));required.add(drive(obj,'hide_render',0,visible,'openxsi_overrides.hide_render'))
 parameters={}
 for owner in chain:
  for i,p in enumerate(owner.openxsi_overrides.parameters):
   if p.enabled:parameters[(p.path,p.component)]=(owner,i)
 for (path,index),(owner,i) in parameters.items():
  try:scalar(obj,path,index)
  except (ValueError,AttributeError,IndexError):continue
  required.add(drive(obj,path,index,owner,'openxsi_overrides.parameters['+str(i)+'].value'))
 rest=json.loads(obj.get('openxsi_override_rest','{}'))
 for key,value in list(rest.items()):
  if key not in required:
   path,index=key.split('\n');restore_driver(obj,path,int(index),value);del rest[key]
 if json.loads(obj.get('openxsi_override_rest','{}'))!=rest:obj['openxsi_override_rest']=json.dumps(rest)
 if obj.type=='MESH':
  owner=next((o for o in reversed(chain) if o.openxsi_overrides.geometry),None)
  record=json.loads(obj.get('openxsi_approx_backup','null'))
  mod=obj.modifiers.get(record['name']) if record else None
  if owner:
   if record and not mod:raise ValueError('Overridden subdivision modifier was renamed or removed')
   if not record:
    mod=next((m for m in reversed(obj.modifiers) if m.type=='SUBSURF'),None)
    created=mod is None
    if created:mod=obj.modifiers.new('OpenXSI Override Subdivision','SUBSURF')
    record=dict(name=mod.name,created=created,levels=mod.levels,render_levels=mod.render_levels);obj['openxsi_approx_backup']=json.dumps(record)
   if mod.levels!=owner.openxsi_overrides.levels:mod.levels=owner.openxsi_overrides.levels
   if mod.render_levels!=owner.openxsi_overrides.render_levels:mod.render_levels=owner.openxsi_overrides.render_levels
  elif record:
   if mod:
    if record['created']:obj.modifiers.remove(mod)
    else:mod.levels=record['levels'];mod.render_levels=record['render_levels']
   del obj['openxsi_approx_backup']
 if hasattr(obj.data,'materials'):
  variants={}
  for owner in chain:
   if owner.openxsi_overrides.materials:
    for v in owner.openxsi_overrides.variants:
     if v.original and v.value:variants[v.original]=v.value
  existing={s.index:s for s in obj.openxsi_override_slots}
  for i,slot in enumerate(obj.material_slots):
   saved=existing.get(i);original=saved.original if saved else slot.material;desired=variants.get(original,original)
   if desired!=original and not saved:
    saved=obj.openxsi_override_slots.add();saved.index=i;saved.original=original;saved.link=slot.link
   if saved:
    # Do not overwrite an independent external assignment.
    if slot.material not in {saved.original,saved.applied} and saved.applied:continue
    if slot.link!='OBJECT':
     # Object-linked assignments preserve shared mesh material data.
     slot.link='OBJECT'
    if slot.material!=desired:slot.material=desired
    saved.applied=desired
  for i in reversed(range(len(obj.openxsi_override_slots))):
   saved=obj.openxsi_override_slots[i]
   if saved.index>=len(obj.material_slots):obj.openxsi_override_slots.remove(i)
   elif saved.original not in variants:
    slot=obj.material_slots[saved.index]
    if slot.material==saved.applied:slot.material=saved.original;slot.link=saved.link
    obj.openxsi_override_slots.remove(i)

class Store(bpy.types.Operator):
 bl_idname='openxsi.store_override';bl_label='Store in Override';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[(k,k,'') for k in ['VISIBILITY','GEOMETRY','MATERIAL','PARAMETER']])
 path:bpy.props.StringProperty(default='location',name='Object Property')
 component:bpy.props.IntProperty(default=0,min=0,max=2,name='Component')
 value:bpy.props.FloatProperty(name='Override Value')
 hidden:bpy.props.BoolProperty(name='Hide in Viewports')
 hide_render:bpy.props.BoolProperty(name='Hide in Render')
 levels:bpy.props.IntProperty(default=1,min=0,max=6,name='Viewport Subdivision')
 render_levels:bpy.props.IntProperty(default=2,min=0,max=6,name='Render Subdivision')
 def invoke(self,c,event):
  obj=c.active_object
  if obj and self.kind=='PARAMETER':
   try:self.value=scalar(obj,self.path,self.component)
   except (ValueError,AttributeError,IndexError):pass
  if obj and self.kind=='VISIBILITY':self.hidden=obj.hide_viewport;self.hide_render=obj.hide_render
  return c.window_manager.invoke_props_dialog(self,width=380)
 def draw(self,c):
  l=self.layout;l.label(text='Active object and descendants; nearest override wins')
  if self.kind=='PARAMETER':l.prop(self,'path');l.prop(self,'component');l.prop(self,'value')
  elif self.kind=='VISIBILITY':l.prop(self,'hidden');l.prop(self,'hide_render')
  elif self.kind=='GEOMETRY':l.prop(self,'levels');l.prop(self,'render_levels')
  else:l.label(text='Store editable local copies of all scoped materials')
 def execute(self,c):
  owner=c.active_object
  if not owner or owner.library:return {'CANCELLED'}
  targets=[owner]+list(owner.children_recursive)
  if any(o.library for o in targets):self.report({'WARNING'},'Linked hierarchy is preserved');return {'CANCELLED'}
  settings=owner.openxsi_overrides
  if self.kind=='PARAMETER':
   try:
    resolved=owner.path_resolve(self.path)
    if not hasattr(resolved,'__len__') or isinstance(resolved,str):self.component=0
   except (ValueError,AttributeError):self.report({'WARNING'},'Object property does not exist');return {'CANCELLED'}
   if self.path not in {'location','rotation_euler','scale','hide_render','hide_viewport'} and not (self.path.startswith('["') and self.path.endswith('"]')):self.report({'WARNING'},'Use an Object transform, visibility or numeric custom property path');return {'CANCELLED'}
   try:
    for o in targets:
     scalar(o,self.path,self.component);f=driver(o,self.path,self.component)
     if f and not ours(f):raise ValueError('Existing driver is preserved')
   except (ValueError,AttributeError,IndexError) as ex:self.report({'WARNING'},str(ex));return {'CANCELLED'}
   item=next((p for p in settings.parameters if p.path==self.path and p.component==self.component),None) or settings.parameters.add();item.path=self.path;item.component=self.component;item.value=self.value;item.enabled=True
  elif self.kind=='VISIBILITY':
   if any(driver(o,p,0) and not ours(driver(o,p,0)) for o in targets for p in ['hide_viewport','hide_render']):self.report({'WARNING'},'Existing visibility drivers are preserved');return {'CANCELLED'}
   settings.hidden=self.hidden;settings.hide_render=self.hide_render;settings.visibility=True
  elif self.kind=='GEOMETRY':settings.levels=self.levels;settings.render_levels=self.render_levels;settings.geometry=True
  else:
   originals={}
   for o in targets:
    for slot in o.material_slots:
     if slot.material:
      saved=next((v for v in o.openxsi_override_slots if v.index==slot.slot_index),None);originals[saved.original if saved else slot.material]=slot.material
   if not originals:self.report({'WARNING'},'No local materials to store');return {'CANCELLED'}
   for original,current in originals.items():
    if not any(v.original==original for v in settings.variants):
     v=settings.variants.add();v.original=original;v.value=current.copy();v.value.name=original.name+'_Override'
   settings.materials=True
  sync();c.view_layer.update();return {'FINISHED'}
class Panel(bpy.types.Panel):
 bl_label='Hierarchy Overrides';bl_idname='OPENXSI_PT_hierarchy_overrides';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object is not None
 def draw(self,c):
  s=c.active_object.openxsi_overrides;l=self.layout
  l.prop(s,'visibility',text='Visibility Override')
  if s.visibility:l.prop(s,'hidden');l.prop(s,'hide_render')
  l.prop(s,'geometry',text='Geometry Approximation Override')
  if s.geometry:l.prop(s,'levels');l.prop(s,'render_levels')
  l.prop(s,'materials',text='Material Overrides')
  if s.materials:
   for v in s.variants:
    if v.original:l.label(text=v.original.name);l.prop(v,'value',text='Override')
  if c.active_object.name in ERRORS:l.label(text=ERRORS[c.active_object.name],icon='ERROR')
  for p in s.parameters:
   row=l.row();row.prop(p,'enabled',text=p.path+'['+str(p.component)+']');row.prop(p,'value',text='')
@bpy.app.handlers.persistent
def sync(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for obj in list(bpy.context.scene.objects):
   if obj.library:continue
   try:sync_object(obj);ERRORS.pop(obj.name,None)
   except (ValueError,TypeError,RuntimeError,AttributeError,IndexError) as ex:ERRORS[obj.name]=str(ex)
 finally:BUSY=False

def register():
 for cls in [Variant,Parameter,Settings,Slot,Store,Panel]:bpy.utils.register_class(cls)
 bpy.types.Object.openxsi_overrides=bpy.props.PointerProperty(type=Settings);bpy.types.Object.openxsi_override_slots=bpy.props.CollectionProperty(type=Slot)
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:h.append(sync)
def unregister():
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:
  if sync in h:h.remove(sync)
 del bpy.types.Object.openxsi_overrides;del bpy.types.Object.openxsi_override_slots
 for cls in [Panel,Store,Slot,Settings,Parameter,Variant]:bpy.utils.unregister_class(cls)
