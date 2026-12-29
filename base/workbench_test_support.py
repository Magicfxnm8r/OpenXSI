import bpy,sys,json,math,bmesh
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
import openxsi_blender as app,modeling_workbench as w,menu_system as menu
c=bpy.context;checks=[];tested=[]
def check(value,label):
 assert value,label
 checks.append(label)
def clear():
 if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
 for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
def select(objects):
 for o in c.selected_objects:o.select_set(False)
 for o in objects:o.select_set(True)
 c.view_layer.objects.active=objects[0];c.view_layer.update()
def curve(name,p,closed=False):return w.newcurve(c,name,[Vector(x) for x in p],closed)
def fixture(s):
 clear();a=s['action'];req=s['require']
 if req=='RAILS':
  p=curve('Profile',[(0,0,0),(1,0,1),(2,0,0)]);x=curve('RailA',[(0,0,0),(0,2,0)]);y=curve('RailB',[(2,0,0),(4,2,0)]);select([p,x,y])
 elif req=='TWO_CURVES':
  p=curve('Profile',[(1,0,0),(1,0,2)]);q=curve('Axis',[(0,0,-1),(0,0,3)]);select([p,q])
 elif req=='SURFACE':bpy.ops.surface.primitive_nurbs_surface_surface_add();c.object.location=(2,3,4);c.view_layer.update()
 elif req in {'MESH','LOCAL_MESH'}:
  if a in {'SELECT_BOUNDARY','SELECT_NONMANIFOLD','SELECT_AREA','SELECT_LOOSE','SELECT_DUPLICATES','SELECT_SKINNY','BOUNDARY_CURVES','BOUNDARY_DISTANCE'}:
   o=w.newmesh(c,'Open',[(0,0,0),(2,0,0),(2,1,0),(0,1,0),(0,0,0),(10,10,10)],faces=[(0,1,2,3)])
   if a=='SELECT_SKINNY':
    bpy.data.objects.remove(o,do_unlink=True);o=w.newmesh(c,'Skinny',[(0,0,0),(10,0,0),(1,.00001,0)],faces=[(0,1,2)])
   select([o])
  elif a=='PLANARITY':select([w.newmesh(c,'Warped',[(0,0,0),(1,0,0),(1,1,.5),(0,1,0)],faces=[(0,1,2,3)])])
  elif a in {'ISLANDS','ISLAND_COPIES'}:select([w.newmesh(c,'Islands',[(0,0,0),(1,0,0),(3,0,0)],edges=[(0,1)])])
  else:bpy.ops.mesh.primitive_cube_add(size=2,location=(2,3,4));c.view_layer.update()
 elif req=='RESULT':
  source=curve('Original',[(0,0,0),(2,0,0)]);result=w.marker(c,'Result',Vector());result['openxsi_workbench_sources']=json.dumps([source.name]);select([result])
 else:
  p=curve('Curve',[(0,0,1),(1,0,1),(2,0,1)])
  if a in {'SMOOTH','CURVATURE','FRAMES'}:
   bpy.data.objects.remove(p,do_unlink=True);p=curve('Bend',[(0,0,1),(1,1,1),(2,0,1)])
  if a=='SPLINES':
   sp=p.data.splines.new('POLY');sp.points.add(1);sp.points[0].co=(0,2,0,1);sp.points[1].co=(2,2,0,1)
  if a=='DIRECTION':q=curve('Reversed',[(2,1,1),(0,1,1)]);select([p,q])
  elif a=='PROJECT':q=w.newmesh(c,'Target',[(-5,-5,0),(5,-5,0),(5,5,0),(-5,5,0)],faces=[(0,1,2,3)]);select([p,q])
  else:select([p])
 return list(c.selected_objects),c.object

def coords(o):
 if o.type=='MESH':return [tuple(v.co) for v in o.data.vertices]
 if o.type in {'CURVE','SURFACE'}:return [[tuple(p.co) for p in sp.points] for sp in o.data.splines]
 return []
