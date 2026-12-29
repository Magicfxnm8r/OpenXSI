"""Native-derived regular solids and their spherical triangular tessellation."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
REFERENCE=json.loads(Path(__file__).with_name('reference').joinpath('native-solids-438.json').read_text())
BASE={c['kind']:c for c in REFERENCE['cases'] if c['variant']=='default' and not c.get('error')}
PARAMETRIC={'Tetrahedron','Octahedron','Icosahedron','Dodecahedron'}
PRESETS={'Rhombicosidodecahedron','SoccerBall'}

def slerp(a,b,t,r):
 cosine=max(-1.,min(1.,a.dot(b)/(a.length*b.length)));angle=math.acos(cosine)
 if angle<1e-10:return a.copy()
 return (a*math.sin((1-t)*angle)+b*math.sin(t*angle)).normalized()*r

def geometry(kind,p):
 base=BASE[kind];radius=max(.001,p['radius'])/4;vertices=[Vector(v) for v in base['points']];frequency=int(p.get('freq',1));faces=base['faces']
 if len(faces)*frequency*frequency>262144:raise ValueError('This build supports at most 262144 generated triangles')
 if frequency==1 or kind=='Dodecahedron':points=[v*radius for v in vertices];result=faces
 else:
  result=[];points=[];lookup={};sphere_radius=vertices[0].length
  def index(value,key):
   if key not in lookup:lookup[key]=len(points);points.append(value*radius)
   return lookup[key]
  for face_index,face in enumerate(faces):
   a,b,c=[vertices[i] for i in face];grid={}
   for i in range(frequency+1):
    for j in range(frequency+1-i):
     if p.get('method',False):
      t=(i+j)/frequency
      value=c if i+j==0 else slerp(slerp(c,a,t,sphere_radius),slerp(c,b,t,sphere_radius),j/(i+j),sphere_radius)
     else:value=(a*i+b*j+c*(frequency-i-j)).normalized()*sphere_radius
     weights=[i,j,frequency-i-j];members=[(vertex,weight) for vertex,weight in zip(face,weights) if weight]
     key=tuple(sorted(members)) if len(members)<3 else ('face',face_index,i,j)
     grid[i,j]=index(value,key)
   for i in range(frequency):
    for j in range(frequency-i):
     result.append([grid[i,j],grid[i+1,j],grid[i,j+1]])
     if i+j<frequency-1:result.append([grid[i+1,j],grid[i+1,j+1],grid[i,j+1]])
 from coordinates import to_blender
 if any(not math.isfinite(v) or abs(v)>3.4e38 for point in points for v in point):raise ValueError('Radius exceeds coordinate storage range')
 return [tuple(to_blender(p)) for p in points],result

class OPENXSI_OT_geometry_preset(bpy.types.Operator):
 bl_idname='openxsi.geometry_preset';bl_label='Geometry Preset';bl_options={'REGISTER','UNDO'}
 kind:bpy.props.EnumProperty(items=[(k,k,'Native stored geometry preset') for k in sorted(PRESETS)])
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT'
 def execute(self,c):
  from coordinates import to_blender
  source=BASE[self.kind];mesh=bpy.data.meshes.new(self.kind);mesh.from_pydata([tuple(to_blender(p)) for p in source['points']],[],source['faces']);mesh.update();obj=bpy.data.objects.new(self.kind,mesh);c.collection.objects.link(obj);obj.location=c.scene.cursor.location
  for old in c.selected_objects:old.select_set(False)
  obj.select_set(True);c.view_layer.objects.active=obj;obj['openxsi_geometry_preset']=self.kind;obj['openxsi_primitive_kind']='Geometry';obj['openxsi_primitive']={};return {'FINISHED'}

 def invoke(self,c,event):
  result=self.execute(c)
  if result=={'FINISHED'}:__import__('primitive_canvas').open_editor(c,c.object)
  return result

def register():bpy.utils.register_class(OPENXSI_OT_geometry_preset)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_geometry_preset)
