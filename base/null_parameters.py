"""Native Null controls on a non-rendering Blender Empty with wire glyphs.

Parameter definitions/defaults are observed in Softimage 2015 SP2. Glyph paths
are OpenXSI reconstructions, not native display geometry or picking bounds.
"""
import bpy,json,math
from pathlib import Path
from mathutils import Vector,Matrix
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-null-439.json').read_text())
ICONS=['None','Null','Rings','Arrow Rings','Box','Circle','Square','Diamond','Pyramid','Pointed Box','Arrow']
HANDLE=None

def install(pp):
 pp.ORDER['Null']=['size'];pp.OPERATOR_KINDS.add('Null')
 native={p['name']:p for p in REFERENCE['parameters']};specs=[]
 groups=[('Primary Display',[('primary_icon','Icon'),('size','Size'),('usedisplaymode','Use Display Mode')]),('Shadow Display',[('shadow_icon','Icon'),('shadow_usedisplaymode','Use Display Mode')]),('Color',[('shadow_colour_custom','Custom Color'),('R','R'),('G','G'),('B','B')]),('Position',[('shadow_offset'+axis,axis) for axis in 'XYZ']),('Size',[('shadow_scale'+axis,axis) for axis in 'XYZ']+[('lock_scl_display','Lock Shadow Size When Scaling')])]
 for group,fields in groups:
  for key,label in fields:
   spec=dict(native[key],group='Null',subgroup=group,label=label)
   if key.endswith('_icon'):spec.update(choices=list(enumerate(ICONS)),min=0,max=10)
   specs.append(spec)
 pp.SCHEMAS['Null']=specs

def editable(obj):return bool(obj and obj.type=='EMPTY' and obj.get('openxsi_primitive_kind')=='Null' and not obj.library and not obj.override_library)

def validate(p):
 __import__('primitive_parameters').validate('Null',p)
 if any(abs(v)>1e12 for k,v in p.items() if not isinstance(v,bool)):raise ValueError('Null display value exceeds the supported viewport range')
 for k in ['primary_icon','shadow_icon']:
  if p[k] not in range(11):raise ValueError('Choose a supported icon')

def rebuild(obj,p):
 if not editable(obj):raise ValueError('Select an editable local Null')
 validate(p);obj['openxsi_primitive']=p;obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True);obj.update_tag()
 for window in bpy.context.window_manager.windows:
  for area in window.screen.areas:
   if area.type=='VIEW_3D':area.tag_redraw()

def create(c):
 p=__import__('primitive_parameters').defaults('Null');obj=bpy.data.objects.new('null',None);c.collection.objects.link(obj)
 obj.empty_display_type='PLAIN_AXES';obj.empty_display_size=.08;obj.hide_render=True;obj['openxsi_primitive_kind']='Null';rebuild(obj,p)
 for old in c.selected_objects:old.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;return obj

def glyph(icon):
 """Unit local Y-up paths and optional faces for the Display Mode option."""
 paths=[];faces=[]
 def loop(points):paths.append(points+[points[0]]);faces.append(points)
 def circle(axis):
  points=[]
  for i in range(65):
   a=i*math.tau/64;v=[0.,0.,0.];v[(axis+1)%3]=.5*math.cos(a);v[(axis+2)%3]=.5*math.sin(a);points.append(tuple(v))
  paths.append(points);faces.append(points[:-1])
 if icon==0:return paths,faces
 if icon==1:
  for i in range(3):
   a=[0.,0.,0.];b=a.copy();a[i]=-.5;b[i]=.5;paths.append([a,b])
 elif icon in {2,3}:
  for i in range(3):circle(i)
  if icon==3:
   for i in range(3):
    a=[0.,0.,0.];b=a.copy();a[i]=.5;b[i]=.7;paths.append([a,b])
 elif icon in {4,9}:
  for y in [-.5,.5]:loop([(-.5,y,-.5),(.5,y,-.5),(.5,y,.5),(-.5,y,.5)])
  for x in [-.5,.5]:
   for z in [-.5,.5]:paths.append([(x,-.5,z),(x,.5,z)])
  for axis in [0,2]:
   for value in [-.5,.5]:
    faces.append([(value,y,z) for y,z in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]] if axis==0 else [(x,y,value) for x,y in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]])
  if icon==9:
   for x,z in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:paths.append([(x,.5,z),(0,1,0)])
 elif icon==5:circle(2)
 elif icon==6:loop([(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0)])
 elif icon==7:loop([(0,-.7,0),(.5,0,0),(0,.7,0),(-.5,0,0)])
 elif icon==8:
  loop([(-.5,-.5,-.5),(.5,-.5,-.5),(.5,-.5,.5),(-.5,-.5,.5)])
  for x,z in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:paths.append([(x,-.5,z),(0,.5,0)])
 elif icon==10:loop([(-.12,-.5,0),(.12,-.5,0),(.12,.15,0),(.4,.15,0),(0,.65,0),(-.4,.15,0),(-.12,.15,0)])
 return paths,faces

def geometry(obj,p,shadow=False):
 icon=int(p['shadow_icon' if shadow else 'primary_icon']);paths,faces=glyph(icon);world=obj.matrix_world
 offset=Vector((0,0,0));scale=Vector((p['size'],)*3)
 if shadow:
  offset=Vector((p['shadow_offsetX'],-p['shadow_offsetZ'],p['shadow_offsetY']))
  scale=Vector((scale[0]*p['shadow_scaleX'],scale[1]*p['shadow_scaleZ'],scale[2]*p['shadow_scaleY']))
  if p['lock_scl_display']:
   for i in range(3):scale[i]/=max(world.to_3x3().col[i].length,1e-12)
 def point(v):return world@(offset+Vector((v[0],-v[2],v[1]))*scale)
 return [[point(v) for v in path] for path in paths],[[point(v) for v in face] for face in faces]

def draw():
 c=bpy.context
 if not c.area or c.area.type!='VIEW_3D' or not c.space_data.overlay.show_overlays or not c.space_data.overlay.show_extras or c.screen.get('openxsi_primitive_window'):return
 import gpu
 from gpu_extras.batch import batch_for_shader
 shader=gpu.shader.from_builtin('UNIFORM_COLOR');gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL')
 try:
  for obj in c.visible_objects:
   if obj.get('openxsi_primitive_kind')!='Null' or not obj.visible_get(view_layer=c.view_layer,viewport=c.space_data):continue
   source=obj.evaluated_get(c.evaluated_depsgraph_get());p=dict(source['openxsi_primitive']);selected=obj.select_get();wire=(1.,.83,0.,1.) if selected else (.12,.12,.12,1.)
   for shadow in [False,True]:
    color=(*[p[k] for k in 'RGB'],1.) if shadow and p['shadow_colour_custom'] else wire;paths,faces=geometry(source,p,shadow)
    shader.bind();shader.uniform_float('color',color)
    if p['shadow_usedisplaymode' if shadow else 'usedisplaymode'] and c.space_data.shading.type!='WIREFRAME':
     triangles=[v for face in faces for i in range(1,len(face)-1) for v in (face[0],face[i],face[i+1])]
     if triangles:batch_for_shader(shader,'TRIS',{'pos':triangles}).draw(shader)
    lines=[v for path in paths for i in range(len(path)-1) for v in (path[i],path[i+1])]
    if lines:batch_for_shader(shader,'LINES',{'pos':lines}).draw(shader)
 finally:gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')

def register():
 global HANDLE
 HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW')

def unregister():
 global HANDLE
 if HANDLE:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
