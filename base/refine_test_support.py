import bpy,json,math
from mathutils import Vector
import construction_refine as r,modeling_workbench as w

def clear():
 if bpy.context.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
 for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
def select(objects):
 c=bpy.context
 for o in c.selected_objects:o.select_set(False)
 for o in objects:o.select_set(True)
 c.view_layer.objects.active=objects[0];c.view_layer.update()
def curve(name,points):return w.newcurve(bpy.context,name,[Vector(p) for p in points])
def network(n=2):
 u=[curve('AU'+str(i),[(x,3*i/(n-1),0) for x in [0,1.5,3]]) for i in range(n)]
 v=[curve('BV'+str(i),[(3*i/(n-1),y,0) for y in [0,1.5,3]]) for i in range(n)];select(u+v);return u+v

def surfaces():
 a=r.patch(bpy.context,'Patch A',[Vector((i,j,0)) for j in range(4) for i in range(4)])
 b=r.patch(bpy.context,'Patch B',[Vector((i+6,j,0)) for j in range(4) for i in range(4)]);select([a,b]);return a,b

def heightfield():
 points=[(3*i/8,3*j/8,1+.2*3*i/8+.3*3*j/8) for j in range(9) for i in range(9)];faces=[(j*9+i,j*9+i+1,(j+1)*9+i+1,(j+1)*9+i) for j in range(8) for i in range(8)]
 o=w.newmesh(bpy.context,'Height Field',points,faces=faces);select([o]);return o

def planes():
 a=w.newmesh(bpy.context,'Horizontal',[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],faces=[(0,1,2,3)])
 b=w.newmesh(bpy.context,'Vertical',[(0,-.8,-1),(0,.8,-1),(0,.8,1),(0,-.8,1)],faces=[(0,1,2,3)]);select([a,b]);return a,b

def four():
 objects=[curve(str(i),p) for i,p in enumerate([[(0,0,0),(3,0,0)],[(3,0,0),(3,2,0)],[(3,2,0),(0,2,0)],[(0,2,0),(0,0,0)]])];select(objects);return objects

def boxes():
 va=[(x,y,z) for x in [0,1] for y,z in [(0,0),(1,0),(1,1),(0,1)]];fa=[(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
 a=w.newmesh(bpy.context,'Box A',va,faces=fa);b=w.newmesh(bpy.context,'Box B',[(x+1.2,y,z) for x,y,z in va],faces=[(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]);select([a,b]);return a,b

def cubes():
 bpy.ops.mesh.primitive_cube_add();a=bpy.context.object;bpy.ops.mesh.primitive_cube_add(location=(1,0,0));b=bpy.context.object;select([a,b]);return a,b

def path(action):return next(p for p,a in r.ROUTES.items() if a==action)
def fixture(action):
 clear()
 if action in {'NET','FOUR'}:return network() if action=='NET' else four()
 if action in {'SNAP','SBLEND','STITCH','CONTINUITY'}:return surfaces()
 if action in {'INTERSECT','INTERSECTION_REPORT'}:return planes()
 if action=='FIT':return [heightfield()]
 if action=='MBLEND':return boxes()
 if action=='VOXEL':return cubes()
 if action in {'RESET','PRESET_LOAD'}:return network()
 # Generated result used by inspectors, source tools and rebuild/preset operations.
 if action=='FIT_REPORT':heightfield();result=r.apply(path('FIT'),bpy.context,dict(count=8))[0]
 else:network();result=r.apply(path('NET'),bpy.context,dict(count=6,count_v=6))[0]
 return [result]
