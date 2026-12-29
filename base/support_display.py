"""Viewport-only imported texture support guides; no projection reevaluation."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
HANDLE=None
TAG='openxsi_imported_texture_support'

def supported(obj):return bool(obj and obj.type=='EMPTY' and obj.get(TAG))

def fit_bounds(obj):
 owner=obj.parent
 if not owner or owner.type!='MESH' or not owner.data.vertices:raise ValueError('Support owner has no polygon geometry')
 if abs(obj.matrix_world.determinant())<1e-15:raise ValueError('Singular support transform')
 matrix=obj.matrix_world.inverted()@owner.matrix_world
 points=[matrix@v.co for v in owner.data.vertices]
 return [min(v[i] for v in points) for i in range(3)]+[max(v[i] for v in points) for i in range(3)]

def restore(scene,records):
 changed=[]
 for entry in records:
  o=scene.objects.get(entry['name'])
  if not o or o.type!='EMPTY' or o.library or not o.parent or o.parent.name!=entry['parent'] or o.get(TAG):continue
  kind=int(entry['parameters'].get('projtype',-1));plane=int(entry['parameters'].get('projplane',0))
  if kind not in {0,1} or plane not in {0,1,2}:continue
  # Existing FBX conversion preserves native local axes beneath its converted parent.
  if 'local_srt' in entry:
   p=entry['local_srt'];loc,rot,scale=o.matrix_basis.decompose();angles=rot.to_euler()
   if any(abs(loc[i]-p['pos'+'xyz'[i]])>2e-5 or abs(scale[i]-p['scl'+'xyz'[i]])>2e-5 or abs(math.degrees(angles[i])-p['rot'+'xyz'[i]])>1e-3 for i in range(3)):continue
  try:bounds=fit_bounds(o)
  except ValueError:continue
  if not all(math.isfinite(v) for v in bounds):continue
  o[TAG]=True;o['openxsi_support_type']=kind;o['openxsi_support_plane']=plane;o['openxsi_support_display_bounds']=bounds
  o['openxsi_support_bounds_provenance']='OpenXSI fit to imported owner geometry; native glyph bounds unverified'
  o['openxsi_support_native_parameters']=json.dumps(entry['parameters'],sort_keys=True)
  changed.append(o.name)
 return changed

def migrate(scene):
 source=scene.get('openxsi_softimage_source','')
 if not source or Path(source).stem.lower() not in {'render_6x','render_6x_fixed'}:return []
 fixture=json.loads(Path(__file__).with_name('reference').joinpath('native-texture-supports-479.json').read_text())
 return restore(scene,fixture['supports'])

def local_lines(obj):
 if not supported(obj):return []
 raw=list(obj.get('openxsi_support_display_bounds',[]))
 if len(raw)!=6 or not all(math.isfinite(v) for v in raw) or any(raw[i]>raw[i+3] for i in range(3)):return []
 lo,hi=raw[:3],raw[3:];mid=[(a+b)/2 for a,b in zip(lo,hi)];lines=[]
 def segment(a,b):lines.extend((tuple(a),tuple(b)))
 if obj.get('openxsi_support_type')==0:
  axes={0:(0,1,2),1:(0,2,1),2:(1,2,0)}[int(obj.get('openxsi_support_plane',0))];u,v,w=axes
  corners=[]
  for x,y in [(lo[u],lo[v]),(hi[u],lo[v]),(hi[u],hi[v]),(lo[u],hi[v])]:
   p=mid.copy();p[u]=x;p[v]=y;p[w]=0;corners.append(p)
  for a,b in zip(corners,corners[1:]+corners[:1]):segment(a,b)
 else:
  radius=math.hypot((hi[0]-lo[0])/2,(hi[2]-lo[2])/2)
  if radius<=1e-10:return []
  rings=[]
  for y in [lo[1],hi[1]]:
   ring=[(mid[0]+radius*math.cos(i*math.tau/96),y,mid[2]+radius*math.sin(i*math.tau/96)) for i in range(96)]
   for a,b in zip(ring,ring[1:]+ring[:1]):segment(a,b)
   rings.append(ring)
  segment(rings[0][0],rings[1][0])
 return lines

def world_points(obj):return [obj.matrix_world@Vector(p) for p in local_lines(obj)]

def viewer_targets(obj):
 if supported(obj):return [obj.parent,obj] if obj.parent else [obj]
 return [obj]+[child for child in obj.children if supported(child)]

def frame_points(obj):
 if supported(obj):return world_points(obj)
 return [obj.matrix_world@Vector(p) for p in (obj.bound_box if obj.type not in {'EMPTY','CAMERA','LIGHT'} else [(0,0,0)])]

def draw():
 c=bpy.context
 if not c.area or c.area.type!='VIEW_3D' or c.region.type!='WINDOW' or __import__('layout_state').is_toolbar(c.area) or not c.space_data.overlay.show_overlays:return
 import gpu
 from gpu_extras.batch import batch_for_shader
 shader=None
 old_depth=gpu.state.depth_test_get();old_blend=gpu.state.blend_get();old_width=gpu.state.line_width_get()
 try:
  gpu.state.depth_test_set('NONE');gpu.state.blend_set('ALPHA');gpu.state.line_width_set(1)
  for o in c.scene.objects:
   if not supported(o) or not o.visible_get(view_layer=c.view_layer,viewport=c.space_data):continue
   points=world_points(o)
   if not points:continue
   if shader is None:shader=gpu.shader.from_builtin('UNIFORM_COLOR')
   shader.bind();shader.uniform_float('color',(1,1,1,1) if o.select_get() else (.15,.55,.25,1))
   batch_for_shader(shader,'LINES',{'pos':points}).draw(shader)
 finally:gpu.state.depth_test_set(old_depth);gpu.state.blend_set(old_blend);gpu.state.line_width_set(old_width)

@bpy.app.handlers.persistent
def loaded(_):migrate(bpy.context.scene)

def register():
 global HANDLE
 if loaded not in bpy.app.handlers.load_post:bpy.app.handlers.load_post.append(loaded)
 if not bpy.app.background:HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW')
def unregister():
 global HANDLE
 if loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(loaded)
 if HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
