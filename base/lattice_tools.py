"""Fitted, connected lattice primitive with native-axis inspector values."""
import bpy,math,json
from mathutils import Vector,Matrix
from bpy.app.handlers import persistent
PATH='Model/Get/Primitive/Lattice'
AXES={'x':0,'y':2,'z':1} # native Y up -> Blender Z up
SCHEMAS={'Lattice':[]}
for group,prefix,default,lo,hi in [('Subdivision','subdiv',4,1,25),('Interpolation','interp',1,0,1),('Pre-Deformed Size','size',8.,.001,20.)]:
 for axis in 'xyz':SCHEMAS['Lattice'].append(dict(name=prefix+axis,label=axis.upper(),group=group,value=default,min=lo,max=hi,suggested_min=lo,suggested_max=hi))
def defaults():return {s['name']:s['value'] for s in SCHEMAS['Lattice']}
def editable(o):return bool(o and o.type=='LATTICE' and o.get('openxsi_lattice') and not o.library and not o.data.library and o.data.users==1 and not o.data.shape_keys)
def validate(kind,p):
 for s in SCHEMAS['Lattice']:
  v=p[s['name']]
  if not math.isfinite(v) or v<s['min'] or (s['name'].startswith('subdiv') and (v!=int(v) or v>25)) or (s['name'].startswith('interp') and v not in (0,1)):raise ValueError(s['group']+' '+s['label']+' is outside its supported range')
def rebuild(o,p):
 if not editable(o):raise ValueError('Linked, shared or shape-key lattice data is preserved')
 validate('Lattice',p);old=json.loads(o['openxsi_lattice_applied']);lat=o.data
 # Native primitive regeneration resets point edits when pre-deformed size changes.
 changed=any(old['subdiv'+a]!=p['subdiv'+a] for a in 'xyz')
 if changed and (lat.animation_data or any((pt.co_deform-pt.co).length>1e-6 for pt in lat.points)):raise ValueError('Reset or bake cage deformation before changing subdivisions')
 sizechanged=any(old['size'+a]!=p['size'+a] for a in 'xyz')
 if sizechanged and lat.animation_data:raise ValueError('Animated cage-point data is preserved; bake or remove its animation before changing rest size')
 oldsize=[old['size'+a] for a in 'xyz'];newsize=[p['size'+a] for a in 'xyz']
 offsets=[pt.co_deform-pt.co for pt in lat.points]
 for a in 'xyz':
  idx=AXES[a];setattr(lat,'points_'+('uvw'[idx]),int(p['subdiv'+a])+1);setattr(lat,'interpolation_type_'+('uvw'[idx]),'KEY_LINEAR' if p['interp'+a]==0 else 'KEY_BSPLINE')
 # Rest bounds scale with size while existing authored displacement stays in object-parent units.
 if sizechanged:
  for pt in lat.points:pt.co_deform=pt.co
 elif not changed:
  for pt,delta in zip(lat.points,offsets):
   q=pt.co.copy()
   for i,a in enumerate('xyz'):q[AXES[a]]+=delta[AXES[a]]*oldsize[i]/newsize[i]
   pt.co_deform=q
 for a in 'xyz':o.scale[AXES[a]]*=p['size'+a]/old['size'+a]
 o['openxsi_lattice']=p;o['openxsi_lattice_applied']=json.dumps(p,sort_keys=True);o.update_tag();lat.update_tag()
def create(c):
 if c.mode!='OBJECT':raise ValueError('Create a lattice in Object mode')
 targets=[o for o in c.selected_objects if o.type in {'MESH','CURVE','SURFACE','FONT'}]
 if any(o.library or o.data.library or not o.is_editable for o in targets):raise ValueError('Selected linked geometry is read-only')
 parent=c.object if c.object in targets else (targets[0] if targets else None)
 basis=parent.matrix_world.copy() if parent else Matrix.Identity(4);inv=basis.inverted_safe();coords=[]
 dg=c.evaluated_depsgraph_get()
 for o in targets:
  ev=o.evaluated_get(dg);coords.extend(inv@(ev.matrix_world@Vector(v)) for v in ev.bound_box)
 if coords:
  lo=Vector(tuple(min(v[i] for v in coords) for i in range(3)));hi=Vector(tuple(max(v[i] for v in coords) for i in range(3)));center=(lo+hi)*.5;size=hi-lo
  # Flat geometry needs nonzero volume for a usable deformation space.
  minimum=max(max(size)*.01,.001);size=Vector(tuple(max(v,minimum) for v in size))
 else:center=c.scene.cursor.location.copy();size=Vector((8,8,8))
 lat=bpy.data.lattices.new('Lattice');o=bpy.data.objects.new('lattice',lat);c.collection.objects.link(o);o.parent=parent;o.matrix_parent_inverse=Matrix.Identity(4);o.location=center;o.scale=size;o.display_type='WIRE';o.show_in_front=False;o.hide_render=True
 p=defaults()
 for a in 'xyz':p['size'+a]=float(size[AXES[a]]);setattr(lat,'points_'+('uvw'[AXES[a]]),5);setattr(lat,'interpolation_type_'+('uvw'[AXES[a]]),'KEY_BSPLINE')
 lat.use_outside=False;o['openxsi_lattice']=p;o['openxsi_lattice_applied']=json.dumps(p,sort_keys=True)
 for target in targets:m=target.modifiers.new('Lattice','LATTICE');m.object=o
 for obj in c.selected_objects:obj.select_set(False)
 o.select_set(True);c.view_layer.objects.active=o;return o
class OPENXSI_OT_lattice(bpy.types.Operator):
 bl_idname='openxsi.lattice';bl_label='Lattice';bl_options={'REGISTER','UNDO'}
 object_name:bpy.props.StringProperty()
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 def execute(self,c):
  try:create(c)
  except ValueError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  return {'FINISHED'}
 def invoke(self,c,event):
  try:o=c.scene.objects.get(self.object_name) if self.object_name else create(c)
  except ValueError as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
  if not o or not o.get('openxsi_lattice'):return {'CANCELLED'}
  __import__('lattice_canvas').open_editor(c,o);return {'FINISHED'}
BUSY=False
@persistent
def animate(scene,depsgraph=None):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for o in scene.objects:
   if not editable(o) or o.mode=='EDIT':continue
   p=dict(o['openxsi_lattice'])
   if json.dumps(p,sort_keys=True)!=o.get('openxsi_lattice_applied'):
    try:rebuild(o,p)
    except (ValueError,RuntimeError):continue
 finally:BUSY=False
def register():
 bpy.utils.register_class(OPENXSI_OT_lattice);__import__('lattice_canvas').register()
 __import__('lattice_selection').register()
 for h in [bpy.app.handlers.frame_change_post,bpy.app.handlers.depsgraph_update_post]:
  if animate not in h:h.append(animate)
def unregister():
 __import__('lattice_selection').unregister()
 for h in [bpy.app.handlers.frame_change_post,bpy.app.handlers.depsgraph_update_post]:
  if animate in h:h.remove(animate)
 __import__('lattice_canvas').unregister();bpy.utils.unregister_class(OPENXSI_OT_lattice)

