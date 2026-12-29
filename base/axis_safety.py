"""Conservative retained-construction validation and recoverable status (0.443).

These are Blender preservation rules, not claims about native operator history.
"""
import math,json,hashlib
import bpy

LIMIT=65536

def validate_parameters(kind,p):
 import primitive_parameters as pp
 if kind not in __import__('axis_generators').KINDS:raise ValueError('Unknown axis construction kind')
 specs=pp.SCHEMAS[kind];names={s['name'] for s in specs}
 if names-set(p):raise ValueError('Missing construction parameter: '+sorted(names-set(p))[0])
 if set(p)-names:raise ValueError('Unknown construction parameter: '+sorted(set(p)-names)[0])
 for s in specs:
  v=p[s['name']];default=s['value'];label=s['label']
  if isinstance(default,bool):
   if not isinstance(v,bool):raise ValueError(label+' requires a Boolean value')
  else:
   if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise ValueError(label+' requires a finite number')
   if isinstance(default,int) and v!=int(v):raise ValueError(label+' requires a whole number')
   if s.get('choices') and v not in dict(s['choices']):raise ValueError(label+' has an unknown choice')
 pp.validate(kind,p)

def validate_source(source,scene=None):
 if not source or source.type!='CURVE':raise ValueError('The retained input must be a curve object')
 if scene is not None and source.name not in scene.objects:raise ValueError('The input is outside this scene; link it before rebuilding')
 if source.mode!='OBJECT':raise ValueError('Finish editing the input curve to resume updates')
 if source.modifiers:raise ValueError('Freeze input modifiers before retained construction')
 if source.data.shape_keys:raise ValueError('Freeze input shape keys before retained construction')
 if source.data.bevel_depth or source.data.extrude or source.data.bevel_object:raise ValueError('Use an un-beveled, un-extruded input curve')
 matrix=source.matrix_world
 if any(not math.isfinite(v) or abs(v)>1e30 for row in matrix for v in row):raise ValueError('Input transform exceeds finite storage limits')
 if abs(matrix.to_3x3().determinant())<1e-12:raise ValueError('Input transform is collapsed; restore nonzero scale')
 if not source.data.splines:raise ValueError('The input curve is empty')
 for s in source.data.splines:
  pts=s.bezier_points if s.type=='BEZIER' else s.points
  if len(pts)<2:raise ValueError('Each input spline needs at least two points')
  coords=[]
  for v in pts:
   values=list(v.co)
   if s.type=='BEZIER':values+=list(v.handle_left)+list(v.handle_right)
   if any(not math.isfinite(x) or abs(x)>1e30 for x in values):raise ValueError('Input coordinates exceed finite storage limits')
   if s.type=='NURBS' and v.co.w<=0:raise ValueError('NURBS input requires positive rational weights')
   coords.append(tuple(v.co[:3]))
  if len(set(coords))<2:raise ValueError('Input spline has no spatial extent')
  if s.type=='NURBS' and s.use_bezier_u:raise ValueError('Convert Bezier-knot NURBS to Bezier splines before construction')

def budget(source,kind,p):
 """Bound total work across all splines, before allocating control grids."""
 extrusion=kind.startswith('Extrusion');pa='u' if extrusion else 'v';sa='v' if extrusion else 'u';total=0
 for s in source.data.splines:
  count=len(s.bezier_points) if s.type=='BEZIER' else len(s.points)
  degree=3 if s.type=='BEZIER' else 1 if s.type=='POLY' else s.order_u-1
  patches=(count if s.use_cyclic_u else count-1) if s.type=='BEZIER' else 1
  spans=1 if s.type=='BEZIER' else count if s.use_cyclic_u or p['close'+pa] else count-degree
  ns=int(p['subdiv'+pa]) if p['subdivtype'] else spans*int(p['subdiv'+pa+'perspan'])
  nt=int(p['subdiv'+sa]) if p['subdivtype'] else (1 if extrusion else 8)*int(p['subdiv'+sa+'perspan'])
  total+=patches*(ns+4)*(nt+4)
  if total>LIMIT:raise ValueError('All input splines together exceed 65,536 control cells')
 return total

def extra_signature(obj):
 d=obj.data;payload=[dict(d.items())]
 if obj.type=='MESH':
  payload += [[(a.name,a.data_type,a.domain) for a in d.attributes if not a.name.startswith('.') and a.name not in {'position','edge_verts','corner_vert','corner_edge','sharp_face','material_index','uv_seam','sharp_edge'}],[(e.use_edge_sharp,e.use_seam) for e in d.edges]]
 else:payload += [d.resolution_u,d.resolution_v,d.render_resolution_u,d.render_resolution_v,d.bevel_depth,d.extrude,[(s.resolution_u,s.resolution_v,s.use_smooth) for s in d.splines]]
 return hashlib.sha256(repr(payload).encode()).hexdigest()

def output_guard(obj):
 d=obj.data
 if d.override_library or d.animation_data:return False
 if obj.type=='MESH' and (d.has_custom_normals or any(a.name not in {'position','edge_verts','corner_vert','corner_edge','sharp_face','material_index','uv_seam','sharp_edge'} and not a.name.startswith('.') for a in d.attributes)):return False
 saved=obj.get('openxsi_axis_guard')
 return saved==extra_signature(obj) if saved else not bool(d.keys()) and not (obj.type=='MESH' and any(e.use_seam or e.use_edge_sharp for e in d.edges))

def set_error(obj,message):
 if obj.get('openxsi_axis_error')!=message:obj['openxsi_axis_error']=message

def status(obj):
 ag=__import__('axis_generators');source=obj.get('openxsi_axis_source')
 if not source:return 'Input missing; last result preserved'
 if source.name not in bpy.context.scene.objects:return 'Input outside scene; link to resume'
 if source.mode!='OBJECT':return 'Input edit in progress; updates paused'
 if not ag.editable(obj):return 'Authored result protected; updates paused'
 if obj.get('openxsi_axis_error'):return obj['openxsi_axis_error']
 if obj.data.get('openxsi_axis_degenerate'):return 'Zero-area result; adjust profile or axis'
 return 'Live input: '+source.name

def status_lines(obj):
 import textwrap
 return textwrap.wrap(status(obj),width=49,break_long_words=True)[:3] or ['']

def select_input(obj):
 source=obj.get('openxsi_axis_source')
 if not source or source.name not in bpy.context.view_layer.objects:raise ValueError('Input is unavailable in this view layer')
 if source.hide_get() or source.hide_viewport:raise ValueError('Unhide the input before selecting it')
 if source.hide_select:raise ValueError('Input selection is locked')
 for other in bpy.context.selected_objects:other.select_set(False)
 source.select_set(True);bpy.context.view_layer.objects.active=source

def set_visibility(obj,p):
 """Visibility is an object operation and must never regenerate authored data."""
 source=obj.get('openxsi_axis_source')
 if not source:raise ValueError('The input profile is missing')
 validate_parameters(obj['openxsi_primitive_kind'],p)
 before=dict(obj['openxsi_primitive']);changed={k for k in p if before[k]!=p[k]}
 if changed!={'_hide_input'}:return False
 source.hide_set(bool(p['_hide_input']));source.hide_render=bool(p['_hide_input'])
 obj['openxsi_primitive']=p;obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True)
 return True


