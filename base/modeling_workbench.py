"""OpenXSI modeling workbench; supplemental tools are explicitly labeled."""
import bpy,bmesh,json,math,heapq
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from pathlib import Path
SPECS=json.loads(Path(__file__).with_name('modeling-workbench.json').read_text())
BASE='Model/Create/Model/OpenXSI Modeling Tools'
RECIPES={s['native'] or BASE+'/'+s['group']+'/'+s['label']:s for s in SPECS}

def ui_note(s):
 return {
  'RESAMPLE':'Create a curve copy with evenly spaced points. The original curve is kept.',
  'SIMPLIFY':'Create a simpler curve copy within the chosen deviation tolerance. The original curve is kept.',
  'SMOOTH':'Smooth a curve copy while keeping its open ends fixed. Amount controls the strength (0 to 1).',
  'FRAMES':'Display three perpendicular axes along an open curve. Amount sets their length.',
  'CENTROID':'Create a marker at the volume center of a closed mesh with consistent face direction.',
 }.get(s['action'],s['note'])

def record_sources(o,sources):
 o['openxsi_workbench_sources']=json.dumps([source.name for source in sources])
 for i,source in enumerate(sources):o['openxsi_source_ref_%04d'%i]=source
 return o

def profile(o):
 return bool(o and o.type=='CURVE' and len(o.data.splines)==1 and o.data.dimensions=='3D' and o.data.bevel_depth==0 and o.data.extrude==0)
def available(s,c):
 if c.mode!='OBJECT':return False
 o=c.object;selected=list(c.selected_objects);req=s['require']
 if req=='RESULT':return bool(o and o.get('openxsi_workbench_sources'))
 if req=='SURFACE':return bool(o and o.type=='SURFACE' and o.data.splines and all(p.type=='NURBS' and p.point_count_u>=2 and p.point_count_v>=2 for p in o.data.splines))
 if req=='MULTI_CURVE':return bool(o and o.type=='CURVE' and o.data.splines)
 if req in {'MESH','LOCAL_MESH'}:return bool(o and o.type=='MESH' and (req!='LOCAL_MESH' or (o.library is None and o.data.library is None and o.override_library is None)))
 if req=='CURVE_MESH':return profile(o) and len(selected)==2 and sum(x.type=='MESH' for x in selected)==1
 if req in {'RAILS','TWO_CURVES','CURVES'}:
  n={'RAILS':3,'TWO_CURVES':2}.get(req)
  return bool(o in selected and profile(o) and all(profile(x) for x in selected) and (len(selected)==n if n else len(selected)>=2) and (req!='RAILS' or all(not x.data.splines[0].use_cyclic_u for x in selected)))
 return profile(o) and (req!='OPEN_CURVE' or not o.data.splines[0].use_cyclic_u)

def install(menus):
 groups={}
 for path,s in RECIPES.items():
  if not s['native']:groups.setdefault(s['group'],[]).append(s['label'])
  menus.COMMANDS[path]=('openxsi.modeling_workbench',{'command':path});menus.NOTES[path]=s['note']
 if groups:
  # Keep the native Create > Model popup limited to its three model commands.
  # Supplemental recipes remain callable but are not appended to this popup.
  menus.CATALOG[BASE]=[g+'>' for g in groups]
  for g,labels in groups.items():menus.CATALOG[BASE+'/'+g]=labels

def sample(o,n):
 from modeling_completion import sample_curve
 return sample_curve(o,max(4,min(128,n)))
def cyclic(o):return o.data.splines[0].use_cyclic_u

def newmesh(c,name,vertices,edges=(),faces=()):
 data=bpy.data.meshes.new(name);data.from_pydata(vertices,edges,faces);data.update()
 o=bpy.data.objects.new(name,data);c.collection.objects.link(o);return o

def newcurve(c,name,points,closed=False):
 d=bpy.data.curves.new(name,'CURVE');d.dimensions='3D';sp=d.splines.new('POLY');sp.points.add(len(points)-1)
 for p,co in zip(sp.points,points):p.co=(*co,1)
 sp.use_cyclic_u=closed;o=bpy.data.objects.new(name,d);c.collection.objects.link(o);return o

def marker(c,name,p):
 o=bpy.data.objects.new(name,None);c.collection.objects.link(o);o.location=p;o.empty_display_type='PLAIN_AXES';o.empty_display_size=.1;return o

def attr(o,name,domain,values,integer=False):
 data=o.data;a=data.attributes.get(name)
 if a and (a.domain!=domain or a.data_type!=('INT' if integer else 'FLOAT')):raise ValueError('Existing attribute has incompatible domain or type: '+name)
 if a is None:a=data.attributes.new(name,'INT' if integer else 'FLOAT',domain)
 a.data.foreach_set('value',values);data.update();return a

def tangent(points,i,closed=False):
 before=points[(i-1)%len(points)] if closed else points[max(i-1,0)]
 after=points[(i+1)%len(points)] if closed else points[min(i+1,len(points)-1)]
 v=after-before
 if v.length<1e-9:raise ValueError('Curve has a collapsed tangent; simplify or repair the source')
 return v.normalized()

def grid(c,name,rows,close_rows=False,close_cols=False):
 n=len(rows[0]);m=len(rows);faces=[]
 for j in range(m if close_rows else m-1):
  for i in range(n if close_cols else n-1):faces.append((j*n+i,j*n+(i+1)%n,((j+1)%m)*n+(i+1)%n,((j+1)%m)*n+i))
 return newmesh(c,name,[p for row in rows for p in row],faces=faces)

def rails(c,n):
 o=c.object;p=sample(o,n);others=sorted((x for x in c.selected_objects if x!=o),key=lambda x:x.name)
 a,b=[sample(x,n) for x in others]
 options=[]
 for swap in [False,True]:
  aa,bb=(b,a) if swap else (a,b)
  for ra in [False,True]:
   for rb in [False,True]:
    x=aa[::-1] if ra else aa;y=bb[::-1] if rb else bb
    options.append(((x[0]-p[0]).length_squared+(y[0]-p[-1]).length_squared,x,y))
 _,a,b=min(options,key=lambda x:x[0]);base=p[-1]-p[0]
 if base.length<1e-8:raise ValueError('Profile endpoints must differ')
 tol=max(1e-5,base.length*1e-4)
 if (a[0]-p[0]).length>tol or (b[0]-p[-1]).length>tol:raise ValueError('Profile endpoints must meet the two rail starts')
 rows=[]
 for x,y in zip(a,b):
  width=y-x
  if width.length<1e-8:raise ValueError('Rails meet or collapse')
  rot=base.rotation_difference(width)
  rows.append([x+rot@(q-p[0])*(width.length/base.length) for q in p])
 return grid(c,'Birail',rows)

def revolve(c,n):
 o=c.object;p=sample(o,n);axis=sample(next(x for x in c.selected_objects if x!=o),n);anchors=[]
 for q in p:
  candidates=[]
  for a,b in zip(axis,axis[1:]):
   d=b-a
   if d.length_squared<1e-16:continue
   t=max(0,min(1,(q-a).dot(d)/d.length_squared));center=a+t*d
   candidates.append(((q-center).length_squared,center,d.normalized()))
  if not candidates:raise ValueError('Axis curve has no usable segments')
  _,a,d=min(candidates,key=lambda x:x[0]);anchors.append((a,d))
 if cyclic(o):p=p[:-1];anchors=anchors[:-1]
 epsilon=max(1e-7,max((q-axis[0]).length for q in axis)*1e-6)
 if any((q-a).length<epsilon for q,(a,d) in zip(p,anchors)):raise ValueError('Profile touches revolution axis and would create degenerate faces')
 rows=[[a+Matrix.Rotation(i*math.tau/n,3,d)@(q-a) for q,(a,d) in zip(p,anchors)] for i in range(n)]
 return grid(c,'Revolution Around Curve',rows,True,cyclic(o))

def simplify(points,tol):
 if len(points)<3:return points
 a,b=points[0],points[-1];d=b-a
 distances=[]
 for p in points[1:-1]:
  t=max(0,min(1,(p-a).dot(d)/d.length_squared)) if d.length_squared else 0
  distances.append((p-a-t*d).length)
 value=max(distances);i=distances.index(value)+1
 if value<=tol:return [a,b]
 return simplify(points[:i+1],tol)[:-1]+simplify(points[i:],tol)

def wire_vectors(c,name,origins,directions,amount):
 vertices=[];edges=[]
 for p,d in zip(origins,directions):
  i=len(vertices);vertices.extend([p,p+d*amount]);edges.append((i,i+1))
 return newmesh(c,name,vertices,edges)

def curve_tools(s,c,n,amount,tol,axis,iterations):
 action=s['action'];o=c.object
 if action=='SPLINES':
  result=[]
  for i in range(len(o.data.splines)):
   d=o.data.copy()
   for j in range(len(d.splines)-1,-1,-1):
    if j!=i:d.splines.remove(d.splines[j])
   obj=bpy.data.objects.new(o.name+' Spline '+str(i+1),d);obj.matrix_world=o.matrix_world;c.collection.objects.link(obj);result.append(obj)
  return result
 p=sample(o,n);closed=cyclic(o)
 if action=='LENGTH':
  length=sum((b-a).length for a,b in zip(p,p[1:]));return dict(length=length,samples=len(p),units='scene world units',approximation=True)
 if action=='DIRECTION':
  ref=tangent(p,0);out=[]
  for source in c.selected_objects:
   q=sample(source,n)
   if tangent(q,0).dot(ref)<0:q.reverse()
   out.append(newcurve(c,source.name+' Aligned',q[:-1] if cyclic(source) else q,cyclic(source)))
  return out
 if action=='ENDPOINTS':return [marker(c,'Start',p[0]),marker(c,'End',p[-1])]
 if action=='EXTEND':
  if amount<=0:raise ValueError('Extension length must be positive')
  p=[p[0]-tangent(p,0)*amount]+p+[p[-1]+tangent(p,len(p)-1)*amount]
 if action=='SIMPLIFY':
  if tol<=0:raise ValueError('Deviation tolerance must be positive')
  p=simplify(p,tol)
  if closed and len(p)<4:raise ValueError('Tolerance collapses the closed curve; use a smaller value')
 if closed:p=p[:-1]
 if action=='SMOOTH':
  if not 0<=amount<=1:raise ValueError('Smooth Amount must be between zero and one')
  for _ in range(iterations):
   old=p;p=[q.lerp((old[(i-1)%len(old)]+old[(i+1)%len(old)])*.5,amount) if closed or 0<i<len(old)-1 else q for i,q in enumerate(old)]
 if action=='PROJECT':
  target=next(x for x in c.selected_objects if x.type=='MESH');bm=world_bmesh(c,target,True)
  try:
   bvh=BVHTree.FromBMesh(bm);projected=[]
   for q in p:
    hit=bvh.find_nearest(q)
    if not hit or hit[0] is None:raise ValueError('Target mesh has no projectable faces')
    projected.append(hit[0])
   p=projected
  finally:bm.free()
 if action in {'OFFSET','RIBBON'}:
  up=Vector(tuple(1 if i=='XYZ'.index(axis) else 0 for i in range(3)))
  if action=='OFFSET' and max(q['XYZ'.index(axis)] for q in p)-min(q['XYZ'.index(axis)] for q in p)>tol:raise ValueError('Curve must lie in the selected axis plane within Tolerance')
  sides=[up.cross(tangent(p,i,closed)) for i in range(len(p))]
  if any(v.length<1e-8 for v in sides):raise ValueError('Up axis is parallel to the curve tangent')
  sides=[v.normalized() for v in sides]
  if action=='OFFSET':p=[q+v*amount for q,v in zip(p,sides)]
  else:
   if amount<=0:raise ValueError('Ribbon width must be positive')
   return [grid(c,'Curve Ribbon',[[q-v*amount*.5,q+v*amount*.5] for q,v in zip(p,sides)],closed)]
 if action in {'TANGENTS','FRAMES'}:
  directions=[tangent(p,i,closed) for i in range(len(p))]
  if action=='TANGENTS':return [wire_vectors(c,'Curve Tangents',p,directions,amount)]
  initial=Vector((0,0,1));initial=Vector((0,1,0)) if abs(initial.dot(directions[0]))>.95 else initial
  normal=(initial-initial.dot(directions[0])*directions[0]).normalized();origins=[];vectors=[];previous=directions[0]
  for q,t in zip(p,directions):
   normal=previous.rotation_difference(t)@normal;normal=(normal-normal.dot(t)*t).normalized();binormal=t.cross(normal)
   origins.extend([q,q,q]);vectors.extend([t,normal,binormal]);previous=t
  return [wire_vectors(c,'Transport Frames',origins,vectors,amount)]
 if action in {'ARCLENGTH','CURVATURE','POINTS'}:
  edges=[(i,i+1) for i in range(len(p)-1)]+([(len(p)-1,0)] if closed else [])
  obj=newmesh(c,s['label'],p,edges if action!='POINTS' else [])
  if action=='ARCLENGTH':
   values=[0.]
   for a,b in zip(p,p[1:]):values.append(values[-1]+(b-a).length)
   attr(obj,'openxsi_arc_length','POINT',values)
  if action=='CURVATURE':
   values=[]
   for i,q in enumerate(p):
    if not closed and i in {0,len(p)-1}:values.append(0);continue
    a=q-p[(i-1)%len(p)];b=p[(i+1)%len(p)]-q
    values.append(a.angle(b,0)/max(1e-12,(a.length+b.length)*.5))
   attr(obj,'openxsi_curvature','POINT',values)
  return [obj]
 return [newcurve(c,s['label'],p,closed)]

def world_bmesh(c,o,evaluated):
 bm=bmesh.new()
 if evaluated:
  e=o.evaluated_get(c.evaluated_depsgraph_get());data=e.to_mesh()
  try:bm.from_mesh(data)
  finally:e.to_mesh_clear()
 else:bm.from_mesh(o.data)
 bm.transform(o.matrix_world);bm.normal_update()
 bm.verts.ensure_lookup_table();bm.edges.ensure_lookup_table();bm.faces.ensure_lookup_table();return bm

def components(bm):
 groups=[];seen=set()
 for v in bm.verts:
  if v in seen:continue
  group=[];todo=[v];seen.add(v)
  while todo:
   q=todo.pop();group.append(q)
   for e in q.link_edges:
    other=e.other_vert(q)
    if other not in seen:seen.add(other);todo.append(other)
  groups.append(group)
 return groups

def bounds(c,name,points):
 if not points:raise ValueError('No points to bound')
 low=Vector(tuple(min(p[i] for p in points) for i in range(3)));high=Vector(tuple(max(p[i] for p in points) for i in range(3)))
 v=[Vector((x,y,z)) for x in [low.x,high.x] for y in [low.y,high.y] for z in [low.z,high.z]]
 edges=[(i,j) for i in range(8) for j in range(i+1,8) if (i^j) in {1,2,4}]
 return newmesh(c,name,v,edges)

def mesh_tools(s,c,amount,tol,angle):
 action=s['action'];o=c.object;local=s['require']=='LOCAL_MESH';bm=world_bmesh(c,o,not local)
 try:
  if action=='QUALITY':return dict(vertices=len(bm.verts),edges=len(bm.edges),faces=len(bm.faces),boundary_edges=sum(e.is_boundary for e in bm.edges),nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),islands=len(components(bm)),area=sum(f.calc_area() for f in bm.faces))
  if action=='BOUNDS':return [bounds(c,'Evaluated Bounds',[v.co for v in bm.verts])]
  if action=='CENTROID':
   if not bm.faces or any(not e.is_manifold or not e.is_contiguous for e in bm.edges):raise ValueError('Centroid requires a consistently oriented closed manifold mesh')
   origin=sum((v.co for v in bm.verts),Vector())/len(bm.verts);volume=0.;weighted=Vector()
   for face in bm.faces:
    a=face.verts[0].co-origin
    for i in range(1,len(face.verts)-1):
     b=face.verts[i].co-origin;d=face.verts[i+1].co-origin;v=a.dot(b.cross(d))/6;volume+=v;weighted+=v*(a+b+d)/4
   if abs(volume)<1e-12:raise ValueError('Mesh has zero or inconsistent signed volume')
   return [marker(c,'Volume Centroid',origin+weighted/volume)]
  if action in {'FACE_CENTERS','FACE_NORMALS','VERTEX_NORMALS'}:
   points=[f.calc_center_median() for f in bm.faces] if action!='VERTEX_NORMALS' else [v.co.copy() for v in bm.verts]
   if action=='FACE_CENTERS':return [newmesh(c,'Face Centers',points)]
   return [wire_vectors(c,s['label'],points,[f.normal.copy() for f in bm.faces] if action=='FACE_NORMALS' else [v.normal.copy() for v in bm.verts],amount)]
  if action=='SHARP_CURVES':
   selected=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>=angle];verts=[];edges=[]
   for e in selected:
    i=len(verts);verts.extend(v.co.copy() for v in e.verts);edges.append((i,i+1))
   if not edges:raise ValueError('No edges exceed the angle threshold')
   return [newmesh(c,'Sharp Edge Wires',verts,edges)]
  if action=='BOUNDARY_CURVES':
   edges={e for e in bm.edges if e.is_boundary};graph={}
   for e in edges:
    for v in e.verts:graph.setdefault(v,[]).append(e)
   if not edges:raise ValueError('Mesh has no boundary edges')
   if any(len(es)>2 for es in graph.values()):raise ValueError('Boundary branches cannot be represented as simple curves')
   chains=[]
   while edges:
    edge=next(iter(edges));start=next((v for v in graph if len(graph[v])==1 and any(e in edges for e in graph[v])),edge.verts[0]);current=start;points=[start.co.copy()];closed=False
    while True:
     candidates=[e for e in graph[current] if e in edges]
     if not candidates:break
     e=candidates[0];edges.remove(e);current=e.other_vert(current)
     if current==start:closed=True;break
     points.append(current.co.copy())
    chains.append((points,closed))
   return [newcurve(c,'Boundary '+str(i+1),p,closed) for i,(p,closed) in enumerate(chains)]
  if action=='ISLAND_COPIES':
   result=[]
   for i,group in enumerate(components(bm)):
    index={v:j for j,v in enumerate(group)};members=set(group)
    faces=[tuple(index[v] for v in f.verts) for f in bm.faces if all(v in members for v in f.verts)]
    edges=[tuple(index[v] for v in e.verts) for e in bm.edges if e.verts[0] in members and e.verts[1] in members and not e.link_faces]
    result.append(newmesh(c,'Island '+str(i+1),[v.co for v in group],edges,faces))
   return result
  if action.startswith('SELECT_'):
   if action in {'SELECT_AREA','SELECT_DUPLICATES','SELECT_SKINNY'} and tol<0:raise ValueError('Tolerance must be nonnegative')
   if action=='SELECT_SKINNY' and tol>1:raise ValueError('Triangle quality threshold must be between zero and one')
   verts=set();edges=set();faces=set()
   if action=='SELECT_BOUNDARY':edges={e.index for e in bm.edges if e.is_boundary}
   elif action=='SELECT_NONMANIFOLD':edges={e.index for e in bm.edges if not e.is_manifold}
   elif action=='SELECT_AREA':faces={f.index for f in bm.faces if f.calc_area()<=tol}
   elif action=='SELECT_LOOSE':verts={v.index for v in bm.verts if not v.link_edges}
   elif action=='SELECT_SHARP':edges={e.index for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>=angle}
   elif action=='SELECT_SKINNY':
    faces={f.index for f in bm.faces if len(f.verts)==3 and 4*math.sqrt(3)*f.calc_area()/max(1e-20,sum(e.calc_length()**2 for e in f.edges))<=tol}
   elif action=='SELECT_DUPLICATES':
    tree=KDTree(len(bm.verts))
    for v in bm.verts:tree.insert(v.co,v.index)
    tree.balance();verts={v.index for v in bm.verts if any(i!=v.index for co,i,d in tree.find_range(v.co,tol))}
   mode='FACE' if action in {'SELECT_AREA','SELECT_SKINNY'} else 'VERT' if action in {'SELECT_LOOSE','SELECT_DUPLICATES'} else 'EDGE'
   c.tool_settings.mesh_select_mode=tuple(x==mode for x in ['VERT','EDGE','FACE'])
   # Enter Edit mode before changing selection so its Undo baseline retains the
   # artist's previous selection rather than the diagnostic result.
   bpy.ops.object.mode_set(mode='EDIT')
   edit=bmesh.from_edit_mesh(o.data);edit.verts.ensure_lookup_table();edit.edges.ensure_lookup_table();edit.faces.ensure_lookup_table()
   for face in edit.faces:face.select_set(False)
   for edge in edit.edges:edge.select_set(False)
   for vertex in edit.verts:vertex.select_set(False)
   for index in verts:edit.verts[index].select_set(True)
   for index in edges:edit.edges[index].select_set(True)
   for index in faces:edit.faces[index].select_set(True)
   edit.select_flush_mode();bmesh.update_edit_mesh(o.data,loop_triangles=False,destructive=False)
   return dict(selected=len(verts)+len(edges)+len(faces),selection_mode=mode)
  if action=='ISLANDS':
   values=[0]*len(bm.verts)
   for i,group in enumerate(components(bm)):
    for v in group:values[v.index]=i
   attr(o,'openxsi_island_id','POINT',values,True)
  elif action=='EDGE_LENGTH':attr(o,'openxsi_edge_length','EDGE',[e.calc_length() for e in bm.edges])
  elif action=='FACE_AREA':attr(o,'openxsi_face_area','FACE',[f.calc_area() for f in bm.faces])
  elif action=='VALENCE':attr(o,'openxsi_valence','POINT',[len(v.link_edges) for v in bm.verts],True)
  elif action=='PLANARITY':attr(o,'openxsi_planarity','FACE',[max((abs((v.co-f.verts[0].co).dot(f.normal)) for v in f.verts),default=0) for f in bm.faces])
  elif action=='CORNER_ANGLE':
   values=[]
   # BMesh loop order is preserved from original mesh; calculate by polygon order explicitly.
   for f in o.data.polygons:
    ids=list(f.vertices)
    for i,idx in enumerate(ids):
     q=bm.verts[idx].co;a=bm.verts[ids[i-1]].co-q;b=bm.verts[ids[(i+1)%len(ids)]].co-q
     theta=a.angle(b,0)
     values.append(math.tau-theta if a.cross(b).dot(bm.faces[f.index].normal)>0 else theta)
   attr(o,'openxsi_corner_angle','CORNER',values)
  elif action=='BOUNDARY_DISTANCE':
   values=[math.inf]*len(bm.verts);heap=[]
   for v in bm.verts:
    if any(e.is_boundary for e in v.link_edges):values[v.index]=0;heapq.heappush(heap,(0,v.index))
   while heap:
    distance,index=heapq.heappop(heap)
    if distance>values[index]:continue
    for e in bm.verts[index].link_edges:
     other=e.other_vert(bm.verts[index]).index;new=distance+e.calc_length()
     if new<values[other]:values[other]=new;heapq.heappush(heap,(new,other))
   attr(o,'openxsi_boundary_distance','POINT',[x if math.isfinite(x) else -1 for x in values])
  else:raise ValueError('Unknown mesh action')
  return dict(attribute_action=action)
 finally:bm.free()

def surface_tools(s,c):
 o=c.object;action=s['action'];patches=[]
 for sp in o.data.splines:
  u,v=sp.point_count_u,sp.point_count_v;points=[o.matrix_world@p.co.xyz for p in sp.points]
  if len(points)!=u*v:raise ValueError('Surface grid dimensions do not match control points')
  patches.append((sp,u,v,points))
 if action=='SURFACE_REPORT':return dict(patches=[dict(u=u,v=v,degree_u=sp.order_u-1,degree_v=sp.order_v-1,cyclic_u=sp.use_cyclic_u,cyclic_v=sp.use_cyclic_v) for sp,u,v,p in patches])
 result=[]
 for i,(sp,u,v,p) in enumerate(patches):
  name='Patch '+str(i+1)
  if action=='SURFACE_U':result.extend(newcurve(c,name+' U '+str(j),p[j*u:(j+1)*u],sp.use_cyclic_u) for j in range(v))
  elif action=='SURFACE_V':result.extend(newcurve(c,name+' V '+str(j),[p[k*u+j] for k in range(v)],sp.use_cyclic_v) for j in range(u))
  elif action=='SURFACE_CORNERS':result.extend(marker(c,name+' Corner '+str(j),p[k]) for j,k in enumerate([0,u-1,(v-1)*u,u*v-1]))
  elif action=='SURFACE_BOUNDS':result.append(bounds(c,name+' Bounds',p))
  elif action=='SURFACE_CAGE':
   edges=[(j*u+k,j*u+k+1) for j in range(v) for k in range(u-1)]+[(j*u+k,(j+1)*u+k) for j in range(v-1) for k in range(u)]
   if sp.use_cyclic_u:edges.extend((j*u+u-1,j*u) for j in range(v))
   if sp.use_cyclic_v:edges.extend(((v-1)*u+k,k) for k in range(u))
   result.append(newmesh(c,name+' Cage',p,edges))
 return result

def apply(s,c,count=16,amount=.1,tolerance=.001,axis='Z',iterations=1,angle=math.pi/4):
 if not available(s,c):raise ValueError('Select the required editable modeling inputs in Object mode')
 if not all(math.isfinite(v) for v in [amount,tolerance,angle]):raise ValueError('Parameters must be finite')
 sources=list(c.selected_objects);active=c.object;before=set(bpy.data.objects);data_before={name:set(getattr(bpy.data,name)) for name in ['meshes','curves']}
 try:
  action=s['action']
  if action=='SOURCES':
   identifiers=json.loads(active['openxsi_workbench_sources'])
   links=[active.get(key) for key in sorted(active.keys()) if key.startswith('openxsi_source_ref_')]
   objects=links if links else [bpy.data.objects.get(name) for name in identifiers]
   objects=[o for o in objects if o and o.name in c.view_layer.objects]
   if not objects:raise ValueError('Recorded sources are missing from this view layer')
   for o in c.selected_objects:o.select_set(False)
   for o in objects:o.select_set(True)
   c.view_layer.objects.active=objects[0];return dict(selected_sources=len(objects))
  if action=='BIRAIL':result=[rails(c,max(4,min(count,128)))]
  elif action=='REV_CURVE':result=[revolve(c,max(4,min(count,128)))]
  elif s['require']=='SURFACE':result=surface_tools(s,c)
  elif s['require'] in {'MESH','LOCAL_MESH'}:result=mesh_tools(s,c,amount,tolerance,angle)
  else:result=curve_tools(s,c,count,amount,tolerance,axis,max(1,min(iterations,20)))
  if isinstance(result,list):
   if not result:raise ValueError('Operation produced no output')
   for o in c.selected_objects:o.select_set(False)
   for o in result:
    record_sources(o,sources);o['openxsi_workbench_action']=action
    o.select_set(True)
   c.view_layer.objects.active=result[0]
  else:
   c.window_manager['openxsi_modeling_report']=json.dumps(result)
  return result
 except Exception:
  if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  for o in set(bpy.data.objects)-before:bpy.data.objects.remove(o,do_unlink=True)
  for name,existing in data_before.items():
   for d in set(getattr(bpy.data,name))-existing:
    if d.users==0:getattr(bpy.data,name).remove(d)
  for o in c.selected_objects:o.select_set(False)
  for o in sources:o.select_set(True)
  c.view_layer.objects.active=active;raise

class OPENXSI_OT_modeling_workbench(bpy.types.Operator):
 bl_idname='openxsi.modeling_workbench';bl_label='OpenXSI Modeling Tool';bl_options={'REGISTER','UNDO'}
 command:bpy.props.StringProperty()
 count:bpy.props.IntProperty(name='Samples',default=16,min=4,max=128)
 amount:bpy.props.FloatProperty(name='Amount',default=.1,precision=5)
 tolerance:bpy.props.FloatProperty(name='Tolerance',default=.001,min=0,precision=5)
 axis:bpy.props.EnumProperty(name='Up / plane axis',items=[(a,a,'') for a in 'XYZ'],default='Z')
 iterations:bpy.props.IntProperty(name='Smooth iterations',default=1,min=1,max=20)
 angle:bpy.props.FloatProperty(name='Dihedral angle',subtype='ANGLE',default=math.pi/4,min=0,max=math.pi)
 @classmethod
 def description(cls,c,p):return ui_note(RECIPES[p.command]) if p.command in RECIPES else 'OpenXSI modeling tool'
 def invoke(self,c,event):
  s=RECIPES.get(self.command)
  if not s or not available(s,c):return {'CANCELLED'}
  return c.window_manager.invoke_props_dialog(self,width=500,title=s['label'])
 def draw(self,c):
  import textwrap
  s=RECIPES[self.command];a=s['action']
  for line in textwrap.wrap(ui_note(s),74):self.layout.label(text=line)
  if s['require'] in {'CURVE','OPEN_CURVE','RAILS','TWO_CURVES','CURVES','CURVE_MESH'}:self.layout.prop(self,'count')
  if a in {'SMOOTH','EXTEND','OFFSET','RIBBON','TANGENTS','FRAMES','FACE_NORMALS','VERTEX_NORMALS'}:self.layout.prop(self,'amount')
  if a in {'SIMPLIFY','OFFSET','SELECT_AREA','SELECT_DUPLICATES','SELECT_SKINNY'}:self.layout.prop(self,'tolerance')
  if a in {'SHARP_CURVES','SELECT_SHARP'}:self.layout.prop(self,'angle')
  if a in {'OFFSET','RIBBON'}:self.layout.prop(self,'axis',expand=True)
  if a=='SMOOTH':self.layout.prop(self,'iterations')
 def execute(self,c):
  s=RECIPES.get(self.command)
  if not s or not available(s,c):return {'CANCELLED'}
  try:
   result=apply(s,c,self.count,self.amount,self.tolerance,self.axis,self.iterations,self.angle)
   if isinstance(result,dict):self.report({'INFO'},json.dumps(result)[:900])
   else:self.report({'INFO'},str(len(result))+' output object(s); sources retained')
   return {'FINISHED'}
  except (ValueError,RuntimeError,TypeError,AttributeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():bpy.utils.register_class(OPENXSI_OT_modeling_workbench)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_modeling_workbench)


