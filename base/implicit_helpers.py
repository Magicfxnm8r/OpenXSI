"""Non-rendering creation snapshots from native implicit conversions.

These are editable Blender Curve wire helpers, not native implicit operator stacks.
Curve presets use sampled native NURBS curves. Other presets use the edges of
native factory polygon conversions; those edges are not native viewport glyphs.
"""
from pathlib import Path
import bpy,json,math
ROOT='Model/Get/Primitive/Implicit/'
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-implicit-geometry-393.json').read_text())
assert REFERENCE['passed']
CASES=REFERENCE['cases']
KINDS=['Arc','Circle','Cone','Cube','Cylinder','Disc','Grid','Sphere','Spiral','Square','Torus']
MAPPINGS={ROOT+k:('openxsi.implicit_helper',{'shape':k}) for k in KINDS}
NOTE='Editable non-rendering wire helper using native primitive parameters and conversion-derived geometry. Native implicit viewport glyphs, constraints and operator history differ.'

def paths(shape):
 case=CASES[shape]
 result=case.get('paths') or [[case['points'][i] for i in edge] for edge in case['edges']]
 if not result or any(len(p)<2 for p in result):raise ValueError('Empty native helper reference')
 if any(len(v)!=3 or any(not math.isfinite(float(x)) for x in v) for p in result for v in p):raise ValueError('Invalid native helper reference')
 return [[(float(x),-float(z),float(y)) for x,y,z in p] for p in result]

def available(path,c):return c.mode=='OBJECT'

class OPENXSI_OT_implicit_helper(bpy.types.Operator):
 bl_idname='openxsi.implicit_helper';bl_label='Implicit Wire Helper';bl_options={'REGISTER','UNDO'}
 shape:bpy.props.EnumProperty(items=[(k,k,NOTE) for k in KINDS])
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 @classmethod
 def description(cls,c,p):return NOTE
 def execute(self,c):
  try:create(c,self.shape);return {'FINISHED'}
  except (ValueError,RuntimeError,TypeError,KeyError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}
 def invoke(self,c,event):
  try:obj=create(c,self.shape);__import__('primitive_canvas').open_editor(c,obj);return {'FINISHED'}
  except (ValueError,RuntimeError,TypeError,KeyError) as e:self.report({'WARNING'},str(e));return {'CANCELLED'}

PARAMETERS=json.loads(Path(__file__).with_name('reference').joinpath('native-implicit-properties-393.json').read_text())['cases']

def sample_clamped(points,count=257):
 # Cubic, clamped uniform knots used by the native Arc and Spiral converters.
 from mathutils import Vector
 n=len(points)-3;knots=[0.]*4+list(range(1,n))+[float(n)]*4;result=[]
 for sample in range(count):
  t=n*sample/(count-1);span=min(len(points)-1,max(3,int(t)+3));d=[Vector(points[j]) for j in range(span-3,span+1)]
  for level in range(1,4):
   for j in range(3,level-1,-1):
    index=span-3+j;den=knots[index+4-level]-knots[index];alpha=(t-knots[index])/den if den else 0.;d[j]=d[j-1].lerp(d[j],alpha)
  result.append(tuple(d[3]))
 return result

def live_paths(shape,p):
 import primitive_parameters as pp
 from mathutils import Vector
 source=CASES[shape];original=source.get('paths') or [[source['points'][i] for i in edge] for edge in source['edges']]
 if not original or any(len(path)<2 or any(len(v)!=3 or any(not math.isfinite(float(x)) for x in v) for v in path) for path in original):raise ValueError('Invalid native helper reference')
 pp.validate('Implicit '+shape,p);defaults={q['name']:q['value'] for q in PARAMETERS[shape]['parameters']}
 if shape in {'Arc','Spiral'}:
  if shape=='Arc':
   from curve_primitives import interpolate_arc
   if abs((p['endangle']-p['startangle'])/16)>=360:raise ValueError('Arc angular span per subdivision must remain below 360 degrees')
   controls=interpolate_arc(p['radius'],90-p['endangle'],90-p['startangle'],16)
  else:
   controls=[]
   for i in range(19):
    t=i/16;angle=math.radians(p['startangle']+(p['endangle']-p['startangle'])*t);r=p['startradius']+(p['endradius']-p['startradius'])*t;controls.append((r*math.cos(angle),r*math.sin(angle),p['height']*t))
  original=[sample_clamped(controls)]
 else:
  def transform(co):
   x,y,z=co
   if shape in {'Circle','Sphere'}:return x*p['radius']/defaults['radius'],y*p['radius']/defaults['radius'],z*p['radius']/defaults['radius']
   if shape in {'Cube','Square'}:return tuple(v*p['length']/defaults['length'] for v in co)
   if shape=='Grid':return x*p['ulength']/defaults['ulength'],y,z*p['vlength']/defaults['vlength']
   if shape in {'Cone','Cylinder'}:return x*p['radius']/defaults['radius'],y*p['height']/defaults['height'],z*p['radius']/defaults['radius']
   radial=math.hypot(x,z)
   if shape=='Disc':
    if p['innerradius']>=p['outerradius']:raise ValueError('Outer Radius must exceed Inner Radius')
    radius=p['innerradius']+(radial-defaults['innerradius'])/(defaults['outerradius']-defaults['innerradius'])*(p['outerradius']-p['innerradius']);return (x*radius/radial,y,z*radius/radial) if radial else (x,y,z)
   if shape=='Torus':
    scale=p['sectionradius']/defaults['sectionradius'];radius=p['radius']+(radial-defaults['radius'])*scale;return x*radius/radial,y*scale,z*radius/radial
   raise ValueError('Unsupported helper')
  original=[[transform(v) for v in path] for path in original]
 result=[[(x,-z,y) for x,y,z in path] for path in original]
 if any(not math.isfinite(v) or abs(v)>3.4e38 for path in result for point in path for v in point):raise ValueError('Helper exceeds coordinate storage range')
 return result

def data(shape,p):
 samples=live_paths(shape,p);curve=bpy.data.curves.new(shape+'ImplicitWire','CURVE');curve.dimensions='3D';curve.resolution_u=1;curve.use_path=False
 for path in samples:
  spline=curve.splines.new('POLY');spline.points.add(len(path)-1);spline.points.foreach_set('co',[v for point in path for v in (*point,1.)])
 return curve

def store(obj,shape,p):
 import circle_geometry
 obj['openxsi_primitive_kind']='Implicit '+shape;obj['openxsi_primitive']=p;obj['openxsi_primitive_applied']=json.dumps(p,sort_keys=True);obj['openxsi_primitive_signature']=circle_geometry.signature(obj)
 obj['openxsi_implicit_helper']=shape;obj['openxsi_implicit_source']='Softimage 2015 SP2 '+REFERENCE['version']+' / '+CASES[shape]['representation'];obj['openxsi_implicit_scope']='Editable conversion-derived non-rendering wire helper; native implicit glyph and history differ'

def create(c,shape):
 import primitive_parameters as pp
 p=pp.defaults('Implicit '+shape);curve=data(shape,p);obj=bpy.data.objects.new(shape.lower(),curve);c.collection.objects.link(obj);obj.hide_render=True;obj.display_type='WIRE'
 for old in c.selected_objects:old.select_set(False)
 obj.select_set(True);c.view_layer.objects.active=obj;store(obj,shape,p);return obj

def rebuild(obj,p):
 if not __import__('circle_geometry').editable(obj):raise ValueError('Authored helper control points, shapes and weights are preserved')
 shape=obj['openxsi_implicit_helper'];new=data(shape,p);old=obj.data
 for material in old.materials:new.materials.append(material)
 obj.data=new
 if not old.users:bpy.data.curves.remove(old)
 store(obj,shape,p)


def install(menus):
 for path,dispatch in MAPPINGS.items():
  assert path not in menus.COMMANDS,path
  menus.COMMANDS[path]=dispatch;menus.NOTES[path]=NOTE

def register():bpy.utils.register_class(OPENXSI_OT_implicit_helper)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_implicit_helper)
