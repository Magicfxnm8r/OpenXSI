"""File utilities, force creation and rigid constraints with concrete host backends."""
import bpy,json
from pathlib import Path
MAPPINGS={}
FORCES={'Attractor':('FORCE',-1),'Drag':('DRAG',1),'Eddy':('VORTEX',1),'Fan':('WIND',1),'Gravity':('FORCE',-9.81),'Toric':('TORIC',1),'Turbulence':('TURBULENCE',1),'Vortex':('VORTEX',1),'Wind':('WIND',1)}
for label,(kind,strength) in FORCES.items():MAPPINGS['Hair/Create/Forces/'+label]=('openxsi.batch_force',dict(kind=kind,strength=strength,label=label))
for label,kind in [('Ball and Socket','POINT'),('Fixed','FIXED'),('Hinge','HINGE'),('Slider','SLIDER'),('Spring','GENERIC_SPRING')]:MAPPINGS['Simulate/Create/Rigid Body/Multi Constraint Tool/'+label]=('openxsi.multi_rigid_constraint',dict(kind=kind))
for path,command in [('File/Save Backup','BACKUP'),('File/External Files...','EXTERNAL'),('File/Merge...','MERGE'),('File/Plug-in Manager...','PLUGINS'),('View/Scripting/Plugin Manager','PLUGINS')]:MAPPINGS[path]=('openxsi.batch_file',dict(command=command))
for path in ['Animate/Deform/Deform/Cluster Center','Simulate/Modify/Deform/Cluster Center']:MAPPINGS[path]=('openxsi.bound_cluster_center',{})
def available(path,c):
 op,props=MAPPINGS[path]
 if op=='openxsi.batch_force':return c.mode=='OBJECT'
 if op=='openxsi.multi_rigid_constraint':return c.mode=='OBJECT' and len([o for o in c.selected_objects if o.type=='MESH' and o.rigid_body and not o.library and not o.override_library])>=2
 if op=='openxsi.bound_cluster_center':
  try:__import__('cluster_commands').validate(c,'CENTER');return True
  except ValueError:return False
 if props['command']=='BACKUP':return bool(bpy.data.filepath and c.mode=='OBJECT')
 return c.mode=='OBJECT'
def backup_path(path):
 source=Path(path)
 if source.suffix.lower()!='.blend':raise ValueError('Save the current scene as a .blend first')
 for index in range(1,100000):
  candidate=source.with_name(source.stem+'.backup-'+str(index).zfill(4)+'.blend')
  if not candidate.exists():return candidate
 raise ValueError('No free backup name')
def merge(c,path):
 path=Path(path)
 if path.suffix.lower()!='.blend' or not path.is_file():raise ValueError('Choose an existing Blender .blend library; native .scn merge is unavailable')
 if bpy.data.filepath and path.resolve()==Path(bpy.data.filepath).resolve():raise ValueError('Cannot merge the currently open scene into itself')
 with bpy.data.libraries.load(str(path),link=False) as (source,target):target.objects=list(source.objects)
 created=[]
 try:
  for obj in target.objects:
   if obj:c.collection.objects.link(obj);created.append(obj)
 except Exception:
  for obj in created:bpy.data.objects.remove(obj,do_unlink=True)
  raise
 return created
def external_files():
 return [dict(kind='Image',name=i.name,path=bpy.path.abspath(i.filepath),exists=Path(bpy.path.abspath(i.filepath)).exists(),packed=bool(i.packed_file)) for i in bpy.data.images if i.source=='FILE']+[dict(kind='Library',name=i.name,path=bpy.path.abspath(i.filepath),exists=Path(bpy.path.abspath(i.filepath)).exists(),packed=False) for i in bpy.data.libraries]
class BatchFile(bpy.types.Operator):
 bl_idname='openxsi.batch_file';bl_label='Scene Files'
 command:bpy.props.StringProperty();filepath:bpy.props.StringProperty(subtype='FILE_PATH');filter_glob:bpy.props.StringProperty(default='*.blend',options={'HIDDEN'})
 def invoke(self,c,event):
  if self.command=='MERGE':c.window_manager.fileselect_add(self);return {'RUNNING_MODAL'}
  if self.command=='EXTERNAL':return c.window_manager.invoke_popup(self,width=600)
  return self.execute(c)
 def draw(self,c):
  self.layout.label(text='File images and linked libraries; native clips unavailable')
  for entry in external_files()[:200]:
   box=self.layout.box();box.label(text=entry['name']+(' (packed)' if entry['packed'] else ' (found)' if entry['exists'] else ' (missing)'));box.label(text=entry['path'])
   image=bpy.data.images.get(entry['name']) if entry['kind']=='Image' else None
   if image:box.prop(image,'filepath',text='Path')
 def execute(self,c):
  try:
   if self.command=='BACKUP':
    target=backup_path(bpy.data.filepath);bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True,check_existing=False);self.report({'INFO'},'Backup saved: '+target.name)
   elif self.command=='MERGE':merge(c,self.filepath)
   elif self.command=='EXTERNAL':c.scene['openxsi_external_files']=json.dumps(external_files())
   elif self.command=='PLUGINS':
    c.preferences.active_section='ADDONS';return bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
   else:raise ValueError('Unknown file utility')
  except (ValueError,RuntimeError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
class BatchForce(bpy.types.Operator):
 bl_idname='openxsi.batch_force';bl_label='Force';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.StringProperty();label:bpy.props.StringProperty();strength:bpy.props.FloatProperty(name='Strength',default=1,min=-100000,max=100000)
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=340)
 def draw(self,c):self.layout.label(text=self.label+' — host field counterpart');self.layout.prop(self,'strength')
 def execute(self,c):
  if c.mode!='OBJECT':return {'CANCELLED'}
  if self.kind=='TORIC':
   bpy.ops.mesh.primitive_torus_add(major_radius=2,minor_radius=.25,major_segments=32,minor_segments=8,location=c.scene.cursor.location);obj=c.object;bpy.ops.object.forcefield_toggle();obj.field.type='FORCE';obj.field.shape='SURFACE'
  else:bpy.ops.object.effector_add(type=self.kind,location=c.scene.cursor.location);obj=c.object
  obj.name=self.label or 'Force';obj.field.strength=self.strength
  if self.label=='Gravity':obj.field.shape='PLANE'
  obj['openxsi_force_scope']='Host force field; native falloff, units and simulation behavior differ';return {'FINISHED'}
class MultiRigidConstraint(bpy.types.Operator):
 bl_idname='openxsi.multi_rigid_constraint';bl_label='Multi Rigid Constraint';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.StringProperty(default='FIXED')
 def execute(self,c):
  bodies=[o for o in c.selected_objects if o.type=='MESH' and o.rigid_body]
  if self.kind not in {'POINT','FIXED','HINGE','SLIDER','GENERIC_SPRING'}:return {'CANCELLED'}
  if c.mode!='OBJECT' or len(bodies)<2 or any(o.library or o.override_library for o in bodies):self.report({'WARNING'},'Select two or more editable mesh rigid bodies');return {'CANCELLED'}
  anchor=c.object if c.object in bodies else bodies[0];created=[]
  for other in bodies:
   if other==anchor:continue
   bpy.ops.object.empty_add(type='PLAIN_AXES',location=c.scene.cursor.location);pivot=c.object;bpy.ops.rigidbody.constraint_add();con=pivot.rigid_body_constraint;con.type=self.kind;con.object1=anchor;con.object2=other
   if self.kind=='GENERIC_SPRING':
    for axis in 'xyz':setattr(con,'use_spring_'+axis,True);setattr(con,'spring_stiffness_'+axis,10);setattr(con,'spring_damping_'+axis,.5)
   created.append(pivot)
  for obj in c.selected_objects:obj.select_set(False)
  for obj in created:obj.select_set(True)
  c.view_layer.objects.active=created[-1];return {'FINISHED'}
class BoundClusterCenter(bpy.types.Operator):
 bl_idname='openxsi.bound_cluster_center';bl_label='Cluster Center';bl_options={'REGISTER','UNDO'}
 target:bpy.props.StringProperty(name='Existing Null')
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=350)
 def draw(self,c):self.layout.prop_search(self,'target',bpy.data,'objects');self.layout.label(text='One ordinary mesh; existing editable Empty target')
 def execute(self,c):
  import cluster_commands as cc
  try:
   target=bpy.data.objects.get(self.target)
   if not target or target.type!='EMPTY' or target.library or target.override_library:raise ValueError('Choose an editable existing null')
   cc.create_center(c,cc.unique_name(c),target=target)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]='Working bounded Blender counterpart. Native .scn formats, plug-ins, simulation units/falloff and exact native dialogs remain incomplete. Multi-constraint creates an active-anchor star at the cursor, not native picking sessions.'
CLASSES=[BatchFile,BatchForce,MultiRigidConstraint,BoundClusterCenter]
def register():
 for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
 for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
