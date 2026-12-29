"""Editable polygon-curve hair guides, with owned viewport/render companions.
This is a bounded grooming counterpart, not the native hair solver/interpolator.
"""
import bpy,json,math,hashlib
from mathutils import Vector,Matrix
MAPPINGS={}
def route(tail,command,**props):MAPPINGS['Hair/'+tail]=('openxsi.hair_workflow',dict(command=command,**props))
route('Create/Hair/From Selection','CREATE_MESH');route('Create/Hair/From Curves','CREATE_CURVES')
for label,mode in [('Fix','FIX'),('Stretchy','STRETCHY'),('Style','STYLE')]:route('Display/'+label,'MODE',kind=mode)
for n in [5,10,25,50,75,80,90,100]:route('Display/Render Hairs/'+('100% (Show All)' if n==100 else str(n)+'%'),'PERCENT',amount=n/100)
route('Display/Render Hairs/Show Render Hairs','SHOW')
for axis in 'XYZ':
 for negative in [False,True]:route('Modify/Comb/Along '+('Negative ' if negative else '')+axis+' Axis','COMB',kind=('-' if negative else '')+axis)
route('Modify/Comb/Along Normals','COMB',kind='NORMAL');route('Modify/Comb/Recomb','COMB',kind='TANGENT')
for letter in 'ABCD':route('Modify/Comb/Away from Camera View '+letter,'COMB',kind='VIEW_'+letter)
for tail,cmd in [('Clump','CLUMP'),('Copy Style','COPY'),('Cut','CUT'),('Length/Attenuate','ATTENUATE'),('Length/Pop Selected Hairs','POP'),('Length/Pop Zero Hairs','POP_ZERO'),('Puff/Puff Roots','PUFF_ROOT'),('Puff/Stand On End','PUFF_TIP'),('Scale','SCALE'),('Shader','SHADER')]:route('Modify/'+tail,cmd)
for pivot in ['Cursor','Root','Tip']:route('Modify/Rotate/Around '+pivot,'ROTATE',kind=pivot.upper())
for label,enabled in [('Lock',True),('Unlock',False)]:route('Modify/Surf Lock/'+label,'LOCK',enabled=enabled)

def owner(obj):return obj.get('openxsi_hair_owner') if obj and obj.get('openxsi_hair_owner') else obj if obj and obj.get('openxsi_hair_guides') else None
def points(obj):return [[Vector(p.co[:3]) for p in s.points] for s in obj.data.splines]
def length(ps):return sum((b-a).length for a,b in zip(ps,ps[1:]))
def sample(ps,t):
 if len(ps)<2:return ps[0].copy()
 lengths=[0.]
 for a,b in zip(ps,ps[1:]):lengths.append(lengths[-1]+(b-a).length)
 total=lengths[-1]
 if total<1e-12:return ps[0].copy()
 target=max(0,min(1,t))*total
 for i in range(1,len(ps)):
  if lengths[i]>=target:return ps[i-1].lerp(ps[i],(target-lengths[i-1])/max(1e-20,lengths[i]-lengths[i-1]))
 return ps[-1].copy()
def geometry(data,strands,width=0):
 data.splines.clear();data.dimensions='3D';data.resolution_u=1;data.bevel_depth=width;data.bevel_resolution=0
 for ps in strands:
  spline=data.splines.new('POLY');spline.points.add(len(ps)-1)
  for p,v in zip(spline.points,ps):p.co=(*v,1)
def selected(obj):
 return [i for i,s in enumerate(obj.data.splines) if obj.mode!='EDIT' or any(p.select for p in s.points)]
def validate(c,command):
 if command not in {props['command'] for _,props in MAPPINGS.values()}:raise ValueError('Unknown hair command')
 if command.startswith('CREATE'):
  if c.mode!='OBJECT':raise ValueError('Use Object mode to create hair guides')
  objs=list(c.selected_objects)
  if command=='CREATE_MESH' and (not c.object or c.object.type!='MESH'):raise ValueError('Select a mesh emitter')
  if command=='CREATE_CURVES' and (not objs or any(o.type!='CURVE' or any(s.type!='POLY' or s.use_cyclic_u or len(s.points)<2 for s in o.data.splines) for o in objs)):raise ValueError('Select open polygon curves with at least two points; Bezier/NURBS conversion is not implemented')
  if command=='CREATE_CURVES' and (sum(len(o.data.splines) for o in objs)>2048 or sum(len(s.points) for o in objs for s in o.data.splines)>65536):raise ValueError('Curve input exceeds 2048 strands or 65536 points')
  return c.object
 obj=owner(c.object)
 if not obj or obj.type!='CURVE' or c.mode not in {'OBJECT','EDIT_CURVE'}:raise ValueError('Select OpenXSI hair guides')
 if obj.library or obj.override_library or obj.data.library or obj.data.override_library or obj.data.users!=1:raise ValueError('Linked, overridden and shared guide data are preserved')
 if obj.data.shape_keys or obj.modifiers or any(s.type!='POLY' or s.use_cyclic_u for s in obj.data.splines):raise ValueError('Guide shape keys, modifiers and non-polygon/cyclic splines are unsupported')
 if len(obj.data.splines)>2048 or sum(len(s.points) for s in obj.data.splines)>65536:raise ValueError('Guide size exceeds the supported allocation bound')
 if not all(math.isfinite(v) for strand in points(obj) for p in strand for v in p):raise ValueError('Nonfinite hair coordinates are preserved')
 return obj
def available(path,c):
 try:
  props=MAPPINGS[path][1];obj=validate(c,props['command'])
  return not (props['command']=='ROTATE' and props.get('kind') in {'CURSOR','TIP'} and obj.get('openxsi_hair_surface_lock'))
 except (ValueError,ReferenceError,RuntimeError):return False

def create(c,command,segments,hair_length,width):
 if not isinstance(segments,int) or not 1<=segments<=32 or not all(math.isfinite(v) and v>0 for v in [hair_length,width]):raise ValueError('Use finite positive length/radius and one to 32 segments')
 validate(c,command);strands=[];normals=[];areas=[];faces=[];emitter=None
 if command=='CREATE_MESH':
  emitter=c.object;chosen=[]
  for p in emitter.data.polygons:
   if p.select:chosen.append(p)
   if len(chosen)>2048:raise ValueError('Use at most 2048 emitter polygons')
  if not chosen:
   if len(emitter.data.polygons)>2048:raise ValueError('Select at most 2048 emitter polygons')
   chosen=list(emitter.data.polygons)
  if len(chosen)>2048 or len(chosen)*(segments+1)>65536:raise ValueError('Use at most 2048 emitter polygons and 65536 guide points')
  for p in chosen:
   n=p.normal.normalized();strands.append([p.center+n*hair_length*i/segments for i in range(segments+1)]);normals.append(list(n));areas.append(p.area);faces.append(dict(index=p.index,vertices=list(p.vertices)))
 else:
  for src in c.selected_objects:
   for s in src.data.splines:
    ps=[src.matrix_world@Vector(p.co[:3]) for p in s.points];strands.append(ps);normals.append(list((ps[1]-ps[0]).normalized()));areas.append(1.)
 if not strands or len(strands)>2048 or sum(map(len,strands))>65536:raise ValueError('Empty or oversized hair input')
 if not all(math.isfinite(v) for ps in strands for p in ps for v in p):raise ValueError('Nonfinite source geometry is preserved')
 data=bpy.data.curves.new('Hair Guides','CURVE');geometry(data,strands);obj=bpy.data.objects.new('Hair',data);c.collection.objects.link(obj)
 if emitter:obj.parent=emitter;obj.matrix_parent_inverse=Matrix.Identity(4)
 obj.hide_render=True;obj['openxsi_hair_guides']=True;obj['openxsi_hair_rest']=json.dumps([[list(p) for p in ps] for ps in strands]);obj['openxsi_hair_normals']=json.dumps(normals);obj['openxsi_hair_areas']=json.dumps(areas);obj['openxsi_hair_faces']=json.dumps(faces);obj['openxsi_hair_width']=width;obj['openxsi_hair_percent']=1.;obj['openxsi_hair_show']=True;obj['openxsi_hair_mode']='FIX';obj['openxsi_hair_surface_lock']=True
 for role in ['preview','render']:
  child_data=bpy.data.curves.new('Hair '+role,'CURVE');child=bpy.data.objects.new('Hair '+role,child_data);c.collection.objects.link(child);child.parent=obj;child.matrix_parent_inverse=Matrix.Identity(4);child['openxsi_hair_owner']=obj;child['openxsi_hair_role']=role;obj['openxsi_hair_'+role]=child
  child.hide_render=role=='preview';child.hide_set(role=='render');child.hide_select=True
 for other in c.selected_objects:other.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;refresh(obj);return obj

SIGNATURES={}
def refresh(obj):
 ps=points(obj);width=obj.get('openxsi_hair_width',.01);fraction=obj.get('openxsi_hair_percent',1.)
 for role in ['preview','render']:
  child=obj.get('openxsi_hair_'+role)
  if not child or child.get('openxsi_hair_owner')!=obj:continue
  strands=ps if role=='render' else [s for i,s in enumerate(ps) if (i+.5)/max(1,len(ps))<=fraction]
  geometry(child.data,strands,width)
  child.hide_set(role=='render' or not obj.get('openxsi_hair_show',True) or obj.get('openxsi_hair_mode')=='STYLE')
  child.hide_render=role=='preview'
 SIGNATURES[obj.as_pointer()]=signature(obj)
 if obj.get('hair_groups'):
  __import__('extension450').refresh_interpolation(obj)
def signature(obj):return hashlib.sha256(repr([[tuple(p.co) for p in s.points] for s in obj.data.splines]).encode()).hexdigest()
def synchronize():
 for obj in list(bpy.data.objects):
  if not obj.get('openxsi_hair_guides') or obj.type!='CURVE' or obj.mode!='OBJECT':continue
  try:
   emitter=obj.parent;ps=points(obj);faces=json.loads(obj.get('openxsi_hair_faces','[]'))
   if emitter and emitter.type=='MESH' and obj.get('openxsi_hair_surface_lock') and faces:
    evaluated=emitter.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.data
    if len(faces)!=len(ps) or any(f['index']>=len(mesh.polygons) or list(mesh.polygons[f['index']].vertices)!=f['vertices'] for f in faces):obj['openxsi_hair_error']='Emitter topology changed; surface following paused'
    else:
     changed=False
     for strand,f in zip(ps,faces):
      delta=mesh.polygons[f['index']].center-strand[0]
      if delta.length>1e-6:
       for i in range(len(strand)):strand[i]+=delta*(1-i/max(1,len(strand)-1) if obj.get('openxsi_hair_mode')=='STRETCHY' else 1)
       changed=True
     if changed:write(obj,ps)
     obj.pop('openxsi_hair_error',None)
   if SIGNATURES.get(obj.as_pointer())!=signature(obj):refresh(obj)
  except (ReferenceError,ValueError,RuntimeError):pass
 return .25
def write(obj,strands):
 for spline,ps in zip(obj.data.splines,strands):
  for p,v in zip(spline.points,ps):p.co=(*v,1)
 obj.data.update_tag()

def groom(c,op):
 obj=validate(c,op.command);ps=points(obj);chosen=selected(obj);normals=[Vector(n) for n in json.loads(obj['openxsi_hair_normals'])];cmd=op.command
 if len(normals)!=len(ps):raise ValueError('Guide topology no longer matches its recorded surface binding')
 if not all(math.isfinite(v) for v in [op.amount,op.factor,op.angle,op.threshold]):raise ValueError('Use finite grooming values')
 if cmd=='MODE' and op.kind not in {'FIX','STRETCHY','STYLE'}:raise ValueError('Unknown guide mode')
 if cmd=='COMB' and op.kind not in {'X','Y','Z','-X','-Y','-Z','NORMAL','TANGENT','VIEW_A','VIEW_B','VIEW_C','VIEW_D'}:raise ValueError('Unknown comb direction')
 if cmd=='ROTATE' and op.kind not in {'ROOT','TIP','CURSOR'}:raise ValueError('Unknown rotation pivot')
 if cmd in {'COMB','PUFF_ROOT','PUFF_TIP','PERCENT'} and not 0<=op.amount<=1:raise ValueError('Use an amount between zero and one')
 if cmd=='ROTATE' and op.kind in {'CURSOR','TIP'} and obj.get('openxsi_hair_surface_lock'):raise ValueError('Unlock surface roots before rotating around the cursor or tip')
 if cmd=='MODE':obj['openxsi_hair_mode']=op.kind
 elif cmd=='PERCENT':obj['openxsi_hair_percent']=op.amount
 elif cmd=='SHOW':obj['openxsi_hair_show']=not obj.get('openxsi_hair_show',True)
 elif cmd=='LOCK':obj['openxsi_hair_surface_lock']=op.enabled
 elif cmd=='SHADER':
  render=obj.get('openxsi_hair_render');mat=render.data.materials[0] if render and render.data.materials else obj.data.materials[0] if obj.data.materials else None
  if mat is None:
   mat=bpy.data.materials.new('Hair Shader');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');hair=nodes.new('ShaderNodeBsdfHairPrincipled');mat.node_tree.links.new(hair.outputs[0],out.inputs['Surface'])
  if not obj.data.materials:obj.data.materials.append(mat)
  for role in ['preview','render']:
   child=obj.get('openxsi_hair_'+role)
   if child and not child.data.materials:child.data.materials.append(mat)
 elif cmd=='COPY':
  source=bpy.data.objects.get(op.source);source=owner(source)
  if not source or source==obj:raise ValueError('Choose a different managed source hair object')
  validate_source=points(source)
  if len(validate_source)!=len(ps):raise ValueError('Copy Style currently requires equal strand counts')
  for i in chosen:
   src=validate_source[i];ps[i]=[ps[i][0]+(src[j] if len(src)==len(ps[i]) else sample(src,j/max(1,len(ps[i])-1)))-src[0] for j in range(len(ps[i]))]
 else:
  mean_tip=sum((ps[i][-1] for i in chosen),Vector())/max(1,len(chosen));areas=json.loads(obj['openxsi_hair_areas']);mean_area=sum(areas)/max(1,len(areas))
  for i in chosen:
   strand=ps[i];root=strand[0].copy();total=length(strand);n=normals[i].normalized();count=len(strand)
   if cmd in {'POP','POP_ZERO'}:
    if cmd=='POP_ZERO' and total>op.threshold:continue
    rest=json.loads(obj['openxsi_hair_rest'])[i];total=length([Vector(v) for v in rest]);ps[i]=[root+n*total*j/max(1,count-1) for j in range(count)];continue
   if cmd in {'CUT','SCALE','ATTENUATE'}:
    factor=op.factor if cmd=='SCALE' else math.sqrt(areas[i]/max(1e-20,mean_area)) if cmd=='ATTENUATE' else (max([j for j,p in enumerate(obj.data.splines[i].points) if p.select],default=count-2) if obj.mode=='EDIT' else count-2)/max(1,count-1)
    ps[i]=[root+(sample(strand,j/max(1,count-1)*factor)-root) if cmd=='CUT' else root+(p-root)*factor for j,p in enumerate(strand)];continue
   if cmd=='COMB':
    if op.kind=='NORMAL':direction=n
    elif op.kind=='TANGENT':
     direction=strand[-1]-root;direction-=n*direction.dot(n)
     if direction.length<1e-9:continue
    elif op.kind.startswith('VIEW_'):
     import layout_state
     views=sorted(layout_state.views(c.screen),key=lambda a:(-a.y,a.x));index='ABCD'.index(op.kind[-1])
     if index>=len(views):raise ValueError('This camera viewport is unavailable')
     direction=obj.matrix_world.inverted().to_3x3()@(views[index].spaces.active.region_3d.view_rotation@Vector((0,0,-1)))
    else:
     v={'X':(1,0,0),'Y':(0,0,1),'Z':(0,-1,0)}[op.kind[-1]];direction=obj.matrix_world.inverted().to_3x3()@Vector(v)*(-1 if op.kind.startswith('-') else 1)
    direction.normalize();ps[i]=[p.lerp(root+direction*total*j/max(1,count-1),op.amount) for j,p in enumerate(strand)]
   elif cmd in {'PUFF_ROOT','PUFF_TIP'}:
    for j in range(1,count):
     t=j/(count-1);weight=max(0,min(1,2*op.amount-(t if cmd=='PUFF_ROOT' else 1-t)));ps[i][j]=strand[j].lerp(root+n*total*t,weight)
   elif cmd=='CLUMP':
    for j in range(1,count):ps[i][j]+= (mean_tip-strand[-1])*op.amount*j/(count-1)
   elif cmd=='ROTATE':
    pivot=root if op.kind=='ROOT' else strand[-1] if op.kind=='TIP' else obj.matrix_world.inverted()@c.scene.cursor.location
    rot=Matrix.Rotation(math.radians(op.angle),3,'Z');ps[i]=[pivot+rot@(p-pivot) for p in strand]
 write(obj,ps);refresh(obj)

class HairWorkflow(bpy.types.Operator):
 bl_idname='openxsi.hair_workflow';bl_label='Hair Guides';bl_options={'REGISTER','UNDO'}
 command:bpy.props.StringProperty();kind:bpy.props.StringProperty();enabled:bpy.props.BoolProperty(default=True)
 amount:bpy.props.FloatProperty(name='Amount',default=1,min=-1,max=1);factor:bpy.props.FloatProperty(name='Scale Factor',default=1.2,min=0,max=20)
 angle:bpy.props.FloatProperty(name='Angle (degrees)',default=15,min=-360,max=360);threshold:bpy.props.FloatProperty(name='Zero Threshold',default=.001,min=0,max=100)
 hair_length:bpy.props.FloatProperty(name='Length',default=2,min=.001,max=1000);segments:bpy.props.IntProperty(name='Segments',default=8,min=1,max=32);width:bpy.props.FloatProperty(name='Radius',default=.01,min=.0001,max=10)
 source:bpy.props.StringProperty(name='Source Hair Object')
 def invoke(self,c,event):
  try:validate(c,self.command)
  except ValueError as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  if self.command=='SHADER':
   result=self.execute(c)
   if result=={'FINISHED'}:return c.window_manager.invoke_popup(self,width=400)
   return result
  if self.command in {'COMB','CLUMP','SCALE','ROTATE','PUFF_ROOT','PUFF_TIP','COPY','CREATE_MESH','CREATE_CURVES','POP_ZERO'}:return c.window_manager.invoke_props_dialog(self,width=360)
  return self.execute(c)
 def draw(self,c):
  self.layout.label(text='Editable guide curves; native hair solver unavailable')
  if self.command=='SHADER':
   obj=owner(c.object);render=obj.get('openxsi_hair_render') if obj else None;mat=render.data.materials[0] if render and render.data.materials else None
   if not mat:return
   self.layout.prop(mat,'name',text='Material')
   hair=next((n for n in mat.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED'),None) if mat.node_tree else None
   if hair:
    if hasattr(hair,'parametrization'):self.layout.prop(hair,'parametrization')
    for socket in hair.inputs:
     if socket.enabled and not socket.hide_value and hasattr(socket,'default_value') and socket.name in {'Color','Melanin','Melanin Redness','Roughness','Radial Roughness','IOR','Offset','Random Roughness'}:self.layout.prop(socket,'default_value',text=socket.name)
   else:self.layout.label(text='Custom shader retained; edit it in the host material graph')
   return
  for prop in (['hair_length','segments','width'] if self.command=='CREATE_MESH' else ['width'] if self.command=='CREATE_CURVES' else ['source'] if self.command=='COPY' else ['factor'] if self.command=='SCALE' else ['angle'] if self.command=='ROTATE' else ['threshold'] if self.command=='POP_ZERO' else ['amount']):self.layout.prop(self,prop)
 def execute(self,c):
  try:
   if self.command.startswith('CREATE'):create(c,self.command,self.segments,self.hair_length,self.width)
   else:groom(c,self)
  except (ValueError,RuntimeError,ReferenceError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
def install(menus):
 for path,entry in MAPPINGS.items():menus.COMMANDS[path]=entry;menus.NOTES[path]='Bounded editable polygon-curve hair guides. Native interpolation, dynamics, maps, history and full hair rendering are incomplete. Display percentages affect preview only; complete render strands remain intact. See HAIR-CONTRACTS-0.449.csv.'
def register():
 bpy.utils.register_class(HairWorkflow)
 if not bpy.app.timers.is_registered(synchronize):bpy.app.timers.register(synchronize,first_interval=.25,persistent=True)
def unregister():
 if bpy.app.timers.is_registered(synchronize):bpy.app.timers.unregister(synchronize)
 SIGNATURES.clear();bpy.utils.unregister_class(HairWorkflow)
