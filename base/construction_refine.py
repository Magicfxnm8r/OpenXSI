"""Bounded surface construction and review controls. Native parity is not implied."""
import bpy,bmesh,json,math,itertools
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
import modeling_workbench as w
SPECS=json.loads(Path(__file__).with_name('construction-refinement.json').read_text())
F={s['id'] for s in SPECS};BASE=w.BASE+'/Construction Options'
NATIVE={s['native']:s['action'] for s in SPECS if s['native']}
EXTRAS={'settings':('Inspect Construction Settings','SETTINGS'),'rebuild':('Rebuild from Sources','REBUILD'),'source_report':('Validate Construction Sources','SOURCE_REPORT'),'intersection_report':('Surface Intersection Report','INTERSECTION_REPORT'),'fit_report':('Surface Fit Quality Report','FIT_REPORT'),'reset':('Reset Construction Defaults','RESET'),'preset_save':('Save Construction Preset','PRESET_SAVE'),'preset_load':('Load Construction Preset','PRESET_LOAD'),'rebuild_graph':('Rebuild Dependencies','REBUILD_GRAPH')}
ROUTES=dict(NATIVE)
for key,(label,action) in EXTRAS.items():
 if key in F:ROUTES[BASE+'/'+label]=action
if 'four_resolution' in F:
 for family in ['Poly. Mesh','Surf. Mesh']:ROUTES['Model/Create/'+family+'/Four-Sided']='FOUR'
if 'blend_rows' in F:ROUTES['Model/Create/Poly. Mesh/Blend']='MBLEND'
if 'voxel_resolution' in F:ROUTES['Model/Create/Poly. Mesh/Polygonizer']='VOXEL'
SOURCE_PATH=w.BASE+'/Construction/Select Construction Sources'
if 'reveal_sources' in F:ROUTES[SOURCE_PATH]='REVEAL'
DEFAULTS=dict(count=16,count_v=16,u_count=2,tolerance=.0001,axis='Z',boundary_a='U1',boundary_b='U0',reverse=False,auto_boundary=True,match_tangents=False,modify_copy=False,tension=1.,bridge_rows=1,twist=0,bulge=0.,voxel_size=.2,auto_voxel=False,voxel_resolution=32,smooth_iterations=0,min_island=0,transfer_material=False,make_uv=True,max_gap=1.,min_length=0.,auto_direction=False,auto_order=False,auto_group=False,output_name='',hide_sources=False,frame_output=False,keep_selection=False,source_origin=False,keep_materials=True,apply_continuity=False)
META='openxsi_construction_settings';SCENE_DEFAULTS='openxsi_construction_defaults'
GENERATORS={'NET','FIT','SBLEND','STITCH','FOUR','MBLEND','VOXEL','INTERSECT'}

def install(m):
 for path,action in ROUTES.items():
  m.COMMANDS[path]=('openxsi.construction_refine',{'command':path})
  item=next((s for s in SPECS if s['native']==path),None)
  m.NOTES[path]=item['note'] if item else 'OpenXSI construction refinement; see CONSTRUCTION-REFINEMENTS.md for scope and limits.'
 labels=[label for key,(label,action) in EXTRAS.items() if key in F]
 if labels:
  m.CATALOG[w.BASE]=list(m.CATALOG[w.BASE])+['Construction Options>'];m.CATALOG[BASE]=labels

def settings(value=None):
 p=dict(DEFAULTS)
 if value:
  for key,val in value.items():
   if key not in p:raise ValueError('Unknown preset setting: '+key)
   default=p[key]
   if isinstance(default,bool):
    if not isinstance(val,bool):raise ValueError('Invalid boolean setting: '+key)
   elif isinstance(default,int):
    if isinstance(val,bool) or not isinstance(val,int):raise ValueError('Invalid integer setting: '+key)
   elif isinstance(default,float):
    try:finite=math.isfinite(val)
    except (OverflowError,TypeError):finite=False
    if isinstance(val,bool) or not isinstance(val,(int,float)) or not finite:raise ValueError('Invalid numeric setting: '+key)
   elif not isinstance(val,str):raise ValueError('Invalid text setting: '+key)
   p[key]=val
 if not 4<=p['count']<=64 or not 4<=p['count_v']<=64 or not 2<=p['u_count']<=8:raise ValueError('Samples must be 4–64; U family size must be 2–8')
 if p['tolerance']<=0 or p['voxel_size']<=0 or p['max_gap']<0 or p['min_length']<0:raise ValueError('Tolerance and voxel size must be positive; gap and minimum length must be nonnegative')
 if not 1<=p['bridge_rows']<=32 or not 8<=p['voxel_resolution']<=128 or not 0<=p['smooth_iterations']<=10 or p['min_island']<0:raise ValueError('Construction count outside supported bounds')
 if not 0<=p['tension']<=4:raise ValueError('Surface tension must be 0–4')
 if p['axis'] not in {'X','Y','Z'} or p['boundary_a'] not in {'U0','U1','V0','V1'} or p['boundary_b'] not in {'U0','U1','V0','V1'}:raise ValueError('Invalid axis or boundary setting')
 return p

def editable(o):return o and not o.library and not o.data.library and not o.override_library

def patch_ok(o):
 return bool(o and o.type=='SURFACE' and len(o.data.splines)==1 and o.data.splines[0].point_count_u==o.data.splines[0].point_count_v==4 and o.data.splines[0].order_u==o.data.splines[0].order_v==4 and not o.modifiers and not o.data.shape_keys and not o.data.splines[0].use_cyclic_u and not o.data.splines[0].use_cyclic_v and o.data.splines[0].use_endpoint_u and o.data.splines[0].use_endpoint_v)

def available(action,c):
 if c.mode!='OBJECT':return False
 o=c.object;selected=list(c.selected_objects)
 if action in {'SETTINGS','REBUILD','REBUILD_GRAPH','PRESET_SAVE'}:return bool(o and o.get(META) and (action not in {'REBUILD','REBUILD_GRAPH'} or editable(o)))
 if action in {'REVEAL','SOURCE_REPORT'}:return bool(o and o.get('openxsi_workbench_sources'))
 if action=='FIT_REPORT':return bool(o and o.get('openxsi_fit_quality'))
 if action in {'RESET','PRESET_LOAD'}:return True
 if action=='NET':return 4<=len(selected)<=16 and o in selected and all(w.profile(x) and not w.cyclic(x) for x in selected)
 if action in {'SNAP','SBLEND','STITCH','CONTINUITY'}:return len(selected)==2 and o in selected and all(patch_ok(x) for x in selected) and (action=='SBLEND' or all(editable(x) for x in selected))
 if action in {'INTERSECT','INTERSECTION_REPORT'}:return len(selected)==2 and all(x.type in {'MESH','SURFACE'} for x in selected)
 if action=='FIT':return bool(o and o.type in {'MESH','SURFACE'})
 if action=='FOUR':return len(selected)==4 and o in selected and all(w.profile(x) and not w.cyclic(x) for x in selected)
 if action=='MBLEND':return len(selected)==2 and all(x.type=='MESH' for x in selected)
 if action=='VOXEL':return bool(selected) and all(x.type=='MESH' for x in selected)
 return False

def interpolate(points,t):
 t=max(0.,min(1.,t))*(len(points)-1);i=min(int(t),len(points)-2);return points[i].lerp(points[i+1],t-i)
def lagrange(n,t):return [math.prod((t-j/(n-1))/(i/(n-1)-j/(n-1)) for j in range(n) if i!=j) for i in range(n)]
def segment_parameter(points,q):
 choices=[];total=sum((b-a).length for a,b in zip(points,points[1:]));before=0
 for a,b in zip(points,points[1:]):
  d=b-a;fraction=max(0,min(1,(q-a).dot(d)/max(1e-20,d.length_squared)));choices.append(((q-a-fraction*d).length_squared,(before+fraction*d.length)/max(1e-20,total)));before+=d.length
 return min(choices)[1]
def nearest_distance(points,q):return min((q-interpolate(points,i/120)).length for i in range(121))

def network(c,p):
 objects=sorted(c.selected_objects,key=lambda x:x.name)
 if 'net_group' in F and p['auto_group']:
  direction=w.tangent(w.sample(c.object,16),0);u=[o for o in objects if abs(w.tangent(w.sample(o,16),0).dot(direction))>=math.sqrt(.5)];v=[o for o in objects if o not in u]
 else:u,v=objects[:p['u_count']],objects[p['u_count']:]
 if not 2<=len(u)<=8 or not 2<=len(v)<=8:raise ValueError('Curve Net requires 2–8 curves in each family')
 us=[w.sample(o,121) for o in u];vs=[w.sample(o,121) for o in v]
 if 'net_order' in F and p['auto_order']:
  uorder=sorted(range(len(u)),key=lambda i:segment_parameter(vs[0],sum(us[i],Vector())/len(us[i])));vorder=sorted(range(len(v)),key=lambda i:segment_parameter(us[0],sum(vs[i],Vector())/len(vs[i])))
  us=[us[i] for i in uorder];vs=[vs[i] for i in vorder]
 if 'net_direction' in F and p['auto_direction']:
  us=[points[::-1] if nearest_distance(vs[0],points[-1])<nearest_distance(vs[0],points[0]) else points for points in us]
  vs=[points[::-1] if nearest_distance(us[0],points[-1])<nearest_distance(us[0],points[0]) else points for points in vs]
 points=[]
 for i,row in enumerate(us):
  crossings=[]
  for j,column in enumerate(vs):
   a=interpolate(row,j/(len(vs)-1));b=interpolate(column,i/(len(us)-1))
   if (a-b).length>p['tolerance']:raise ValueError('Curve crossings must match at regular arc-length intervals; check family order/direction or Tolerance')
   crossings.append((a+b)*.5)
  points.append(crossings)
 nu=p['count'];nv=p['count_v'] if 'net_resolution' in F else nu;rows=[]
 for j in range(nv):
  t=j/(nv-1);lv=lagrange(len(us),t);row=[]
  for i in range(nu):
   s=i/(nu-1);lu=lagrange(len(vs),s)
   a=sum((interpolate(us[k],s)*lv[k] for k in range(len(us))),Vector());b=sum((interpolate(vs[k],t)*lu[k] for k in range(len(vs))),Vector())
   correction=sum((points[k][l]*lv[k]*lu[l] for k in range(len(us)) for l in range(len(vs))),Vector());row.append(a+b-correction)
  rows.append(row)
 return w.grid(c,'Curve Net',rows)

def patch(c,name,points):
 bpy.ops.surface.primitive_nurbs_surface_surface_add(align='WORLD',location=(0,0,0));o=c.object;o.name=name;o.matrix_world=Matrix.Identity(4)
 sp=o.data.splines[0];sp.use_cyclic_u=False;sp.use_cyclic_v=False;sp.use_endpoint_u=True;sp.use_endpoint_v=True;sp.order_u=4;sp.order_v=4
 for control,co in zip(sp.points,points):control.co=(*co,1.)
 o.data.resolution_u=16;o.data.resolution_v=16;return o

def boundary(o,edge):
 sp=o.data.splines[0]
 if any(abs(p.co.w-1)>1e-6 for p in sp.points):raise ValueError('Boundary operations currently require unit control-point weights')
 if edge=='U0':ids=[j*4 for j in range(4)];inner=[j*4+1 for j in range(4)]
 elif edge=='U1':ids=[j*4+3 for j in range(4)];inner=[j*4+2 for j in range(4)]
 elif edge=='V0':ids=list(range(4));inner=list(range(4,8))
 else:ids=list(range(12,16));inner=list(range(8,12))
 return ids,inner,[o.matrix_world@sp.points[i].co.xyz for i in ids],[o.matrix_world@sp.points[i].co.xyz for i in inner]

def boundary_pair(c,p):
 a=c.object;b=next(x for x in c.selected_objects if x!=a);ia,ina,pa,qa=boundary(a,p['boundary_a']);ib,inb,pb,qb=boundary(b,p['boundary_b'])
 reverse=p['reverse']
 if 'boundary_auto' in F and p['auto_boundary']:reverse=sum((x-y).length_squared for x,y in zip(pa,pb[::-1]))<sum((x-y).length_squared for x,y in zip(pa,pb))
 if reverse:ib=ib[::-1];inb=inb[::-1];pb=pb[::-1];qb=qb[::-1]
 return a,b,ia,ina,pa,qa,ib,inb,pb,qb

def set_world_points(o,ids,points):
 if abs(o.matrix_world.determinant())<1e-12:raise ValueError('Source transform is singular')
 inverse=o.matrix_world.inverted()
 for i,co in zip(ids,points):
  old=o.data.splines[0].points[i];weight=old.co.w;old.co=(*(inverse@co),weight)
 o.data.update_tag()

def surface_action(action,c,p):
 a,b,ia,ina,pa,qa,ib,inb,pb,qb=boundary_pair(c,p)
 if action=='SBLEND':
  tension=p['tension'] if 'surface_tension' in F else 1.;points=[]
  for x,xi,y,yi in zip(pa,qa,pb,qb):points.extend([x,x+(x-xi)*tension,y-(yi-y)*tension,y])
  return [patch(c,'Surface Blend',points)]
 gaps=[(x-y).length for x,y in zip(pa,pb)];angles=[(x-xi).angle(yi-y,0) for x,xi,y,yi in zip(pa,qa,pb,qb)]
 report=dict(maximum_gap=max(gaps),maximum_tangent_angle_degrees=math.degrees(max(angles)),point_pairs=4)
 if action=='CONTINUITY' and not p['apply_continuity']:return report
 if action=='STITCH' and 'stitch_gap' in F and max(gaps)>p['max_gap']:raise ValueError('Surface boundary gap exceeds Maximum gap')
 copy=action=='STITCH' or ('surface_copy' in F and p['modify_copy'])
 target=a
 if copy:
  target=a.copy();target.data=a.data.copy();target.animation_data_clear();c.collection.objects.link(target);target.name=a.name+' Snapped'
 set_world_points(target,ia,pb)
 if action=='CONTINUITY' or ('snap_tangents' in F and p['match_tangents']):set_world_points(target,ina,[y-(yi-y) for y,yi in zip(pb,qb)])
 if action=='STITCH':
  other=b.copy();other.data=b.data.copy();other.animation_data_clear();c.collection.objects.link(other)
  for x in c.selected_objects:x.select_set(False)
  target.select_set(True);other.select_set(True);c.view_layer.objects.active=target;bpy.ops.object.join();target.name='Stitched Surface Copies'
 if copy:return [target]
 _,_,updated,inside=boundary(a,p['boundary_a'])
 angles=[(x-xi).angle(yi-y,0) for x,xi,y,yi in zip(updated,inside,pb,qb)]
 return dict(before_maximum_gap=report['maximum_gap'],maximum_gap=0.,maximum_tangent_angle_degrees=math.degrees(max(angles)),modified=a.name)

def triangles(c,o):
 bm=w.world_bmesh(c,o,True)
 try:
  bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.verts.index_update();v=[x.co.copy() for x in bm.verts];t=[tuple(x.index for x in f.verts) for f in bm.faces]
  if not t:raise ValueError('Input has no surface faces')
  if len(t)>2000:raise ValueError('Intersection supports at most 2000 evaluated triangles per input; reduce surface resolution first')
  return v,t
 finally:bm.free()

def triangle_segment(tri,normal,origin,tol):
 distances=[normal.dot(p-origin) for p in tri]
 if min(distances)>tol or max(distances)<-tol:return None
 points=[]
 for i,(a,da) in enumerate(zip(tri,distances)):
  b=tri[(i+1)%3];db=distances[(i+1)%3]
  if abs(da)<=tol:points.append(a)
  if da*db<0:points.append(a+(b-a)*da/(da-db))
 unique=[]
 for point in points:
  if not any((point-q).length<=tol for q in unique):unique.append(point)
 return max(itertools.combinations(unique,2),key=lambda pair:(pair[0]-pair[1]).length_squared) if len(unique)>=2 else None

def intersection(c,p):
 sources=list(c.selected_objects);va,ta=triangles(c,sources[0]);vb,tb=triangles(c,sources[1]);a=BVHTree.FromPolygons(va,ta,all_triangles=True);b=BVHTree.FromPolygons(vb,tb,all_triangles=True);pairs=a.overlap(b)
 if len(pairs)>100000:raise ValueError('Too many overlapping triangle pairs; simplify inputs')
 segments=[];seen=set();coplanar=touching=0;tol=p['tolerance']
 for ia,ib in pairs:
  x=[va[i] for i in ta[ia]];y=[vb[i] for i in tb[ib]];nx=(x[1]-x[0]).cross(x[2]-x[0]);ny=(y[1]-y[0]).cross(y[2]-y[0])
  if nx.length<1e-12 or ny.length<1e-12:continue
  nx.normalize();ny.normalize();direction=nx.cross(ny)
  if direction.length<1e-7:
   if max(abs(nx.dot(q-x[0])) for q in y)<=tol:coplanar+=1
   continue
  direction.normalize();sa=triangle_segment(x,ny,y[0],tol);sb=triangle_segment(y,nx,x[0],tol)
  if sa is None or sb is None:touching+=1;continue
  lo=max(min(q.dot(direction) for q in sa),min(q.dot(direction) for q in sb));hi=min(max(q.dot(direction) for q in sa),max(q.dot(direction) for q in sb))
  if hi-lo<=tol:touching+=1;continue
  first=sa[0]+direction*(lo-sa[0].dot(direction));last=sa[0]+direction*(hi-sa[0].dot(direction));key=tuple(sorted(tuple(round(x/tol) for x in point) for point in [first,last]))
  if key not in seen:segments.append((first,last));seen.add(key)
 return segments,dict(segments=len(segments),coplanar_pairs=coplanar,touching_pairs=touching,tested_pairs=len(pairs))

def chains(segments,tol):
 points=[];buckets={};edges=set()
 def vertex(p):
  key=tuple(math.floor(x/tol) for x in p)
  for d in itertools.product([-1,0,1],repeat=3):
   for i in buckets.get(tuple(x+y for x,y in zip(key,d)),[]):
    if (points[i]-p).length<=tol:return i
  i=len(points);points.append(p);buckets.setdefault(key,[]).append(i);return i
 for a,b in segments:
  i,j=vertex(a),vertex(b)
  if i!=j:edges.add(tuple(sorted((i,j))))
 graph={}
 for i,j in edges:graph.setdefault(i,set()).add(j);graph.setdefault(j,set()).add(i)
 output=[]
 while edges:
  first=next((i for i in sorted(graph) if len(graph[i])!=2 and any(tuple(sorted((i,j))) in edges for j in graph[i])),next(iter(edges))[0]);ids=[first];current=first;closed=False
  while True:
   options=[j for j in sorted(graph[current]) if tuple(sorted((current,j))) in edges]
   if not options:break
   nxt=options[0];edges.remove(tuple(sorted((current,nxt))))
   if nxt==first:closed=True;break
   ids.append(nxt);current=nxt
   if len(graph[current])!=2:break
  output.append(([points[i] for i in ids],closed))
 return output

def intersect_output(c,p):
 segments,report=intersection(c,p)
 if not segments:raise ValueError('No non-coplanar intersection curves were found')
 paths=chains(segments,p['tolerance']) if 'intersection_join' in F else [(list(s),False) for s in segments]
 if 'intersection_min' in F:paths=[(q,closed) for q,closed in paths if sum((b-a).length for a,b in zip(q,q[1:]))+((q[0]-q[-1]).length if closed else 0)>=p['min_length']]
 if not paths:raise ValueError('No intersection pieces exceed Minimum length')
 o=w.newcurve(c,'Surface Intersection',paths[0][0],paths[0][1])
 for q,closed in paths[1:]:
  sp=o.data.splines.new('POLY');sp.points.add(len(q)-1)
  for point,co in zip(sp.points,q):point.co=(*co,1.)
  sp.use_cyclic_u=closed
 o['openxsi_intersection_report']=json.dumps(report);return [o]

def fit(c,p):
 import numpy as np
 o=c.object;bm=w.world_bmesh(c,o,True)
 try:
  bvh=BVHTree.FromBMesh(bm);vertices=[v.co.copy() for v in bm.verts]
  if not vertices or not bm.faces:raise ValueError('Fit requires nonempty surface geometry')
  axis='XYZ'.index(p['axis']);others=[i for i in range(3) if i!=axis];low=[min(v[i] for v in vertices) for i in range(3)];high=[max(v[i] for v in vertices) for i in range(3)]
  if any(high[i]-low[i]<1e-7 for i in others):raise ValueError('Fit has a collapsed rectangular domain; choose another projection axis')
  pad=max(1.,high[axis]-low[axis]);direction=Vector(tuple(-1 if i==axis else 0 for i in range(3)));matrix=[];targets=[];samples=[]
  n=p['count']
  for j in range(n):
   v=1e-5+(1-2e-5)*j/(n-1);bv=[(1-v)**3,3*v*(1-v)**2,3*v*v*(1-v),v**3]
   for i in range(n):
    u=1e-5+(1-2e-5)*i/(n-1);bu=[(1-u)**3,3*u*(1-u)**2,3*u*u*(1-u),u**3];origin=Vector(low);origin[axis]=high[axis]+pad;origin[others[0]]=low[others[0]]+u*(high[others[0]]-low[others[0]]);origin[others[1]]=low[others[1]]+v*(high[others[1]]-low[others[1]])
    hit=bvh.ray_cast(origin,direction,pad*2+high[axis]-low[axis])
    if not hit or hit[0] is None:raise ValueError('Fit needs a filled rectangular single-valued height field; a sample ray missed the surface')
    second=bvh.ray_cast(hit[0]+direction*p['tolerance']*4,direction,pad*2+high[axis]-low[axis])
    if second and second[0] is not None and (second[0]-hit[0]).length>p['tolerance']*8:raise ValueError('Fit found more than one height; choose a single-valued open surface')
    matrix.append([bu[a]*bv[b] for b in range(4) for a in range(4)]);targets.append(hit[0][axis]);samples.append(hit[0])
  coeff,residual,rank,singular=np.linalg.lstsq(np.array(matrix),np.array(targets),rcond=None)
  if rank<16:raise ValueError('Surface fit is underdetermined')
  points=[]
  for j in range(4):
   for i in range(4):
    q=Vector(low);q[others[0]]=low[others[0]]+i*(high[others[0]]-low[others[0]])/3;q[others[1]]=low[others[1]]+j*(high[others[1]]-low[others[1]])/3;q[axis]=float(coeff[j*4+i]);points.append(q)
  output=patch(c,'Fitted NURBS Surface',points);error=np.abs(np.array(matrix)@coeff-np.array(targets));output['openxsi_fit_quality']=json.dumps(dict(sample_count=len(samples),rms=float(np.sqrt(np.mean(error**2))),maximum=float(np.max(error)),projection_axis=p['axis'],scope='Sampled height error only; overhangs and unsampled error are not established'))
  return output
 finally:bm.free()

def four(c,p):
 sources=sorted(c.selected_objects,key=lambda x:x.name);first=c.object;ordered=[w.sample(first,121)];remaining=[x for x in sources if x!=first]
 scale=max((q-ordered[0][0]).length for o in sources for q in w.sample(o,4));tol=p['tolerance'] if 'four_tolerance' in F else max(1e-6,scale*1e-5)
 while remaining:
  options=[]
  for o in remaining:
   points=w.sample(o,121)
   for q in [points,points[::-1]]:options.append(((q[0]-ordered[-1][-1]).length,o,q))
  gap,o,q=min(options,key=lambda x:x[0])
  if gap>tol:raise ValueError('Four-Sided boundaries do not meet within Tolerance')
  ordered.append(q);remaining.remove(o)
 if (ordered[-1][-1]-ordered[0][0]).length>tol:raise ValueError('Four-Sided perimeter is not closed')
 if any((q[0]-q[-1]).length<=tol for q in ordered):raise ValueError('Collapsed Four-Sided boundary')
 bottom,right,top,left=ordered[0],ordered[1],ordered[2][::-1],ordered[3][::-1]
 p00=(bottom[0]+left[0])*.5;p10=(bottom[-1]+right[0])*.5;p01=(top[0]+left[-1])*.5;p11=(top[-1]+right[-1])*.5
 bottom[0]=left[0]=p00;bottom[-1]=right[0]=p10;top[0]=left[-1]=p01;top[-1]=right[-1]=p11
 nu,nv=p['count'],p['count_v'];rows=[]
 for j in range(nv):
  v=j/(nv-1);row=[]
  for i in range(nu):
   u=i/(nu-1);bilinear=(1-u)*(1-v)*p00+u*(1-v)*p10+(1-u)*v*p01+u*v*p11
   row.append((1-v)*interpolate(bottom,u)+v*interpolate(top,u)+(1-u)*interpolate(left,v)+u*interpolate(right,v)-bilinear)
  rows.append(row)
 o=w.grid(c,'Four-Sided',rows)
 if 'four_uv' in F and p['make_uv']:
  layer=o.data.uv_layers.new(name='UVMap')
  for loop in o.data.loops:
   i=loop.vertex_index;layer.data[loop.index].uv=(i%nu/(nu-1),i//nu/(nv-1))
 return o

def mesh_blend(c,p):
 import modeling_surfaces as old
 sources=sorted(c.selected_objects,key=lambda o:o.name);va,fa=old.evaluated_geometry(c,sources[0]);vb,fb=old.evaluated_geometry(c,sources[1]);a=old.boundary(va,fa);b=old.boundary(vb,fb)
 if len(a)!=len(b) or len(a)>512:raise ValueError('Blend requires equally sized boundary loops of at most 512 points')
 n=len(a);best=None
 for q in [b,b[::-1]]:
  for i in range(n):
   row=q[i:]+q[:i];cost=sum((va[x]-vb[y]).length_squared for x,y in zip(a,row))
   if best is None or cost<best[0]:best=(cost,row)
 b=best[1]
 if 'blend_twist' in F:
  shift=p['twist']%n;b=b[shift:]+b[:shift]
 gaps=[(va[x]-vb[y]).length for x,y in zip(a,b)]
 if max(gaps)>p['max_gap'] or min(gaps)<1e-8:raise ValueError('Blend gap exceeds Maximum gap or contains coincident pairs')
 off=len(va);vertices=va+vb;faces=fa+[tuple(i+off for i in f) for f in fb];rings=[a];steps=p['bridge_rows']
 for j in range(1,steps):
  t=j/steps;row=[va[x].lerp(vb[y],t) for x,y in zip(a,b)];center=sum(row,Vector())/n
  if 'blend_bulge' in F and p['bulge']:
   row=[q+(q-center).normalized()*p['bulge']*math.sin(math.pi*t) for q in row]
  rings.append(list(range(len(vertices),len(vertices)+n)));vertices+=row
 rings.append([off+i for i in b])
 for first,last in zip(rings,rings[1:]):
  for i in range(n):faces.append((first[i],first[(i+1)%n],last[(i+1)%n],last[i]))
 o=w.newmesh(c,'Mesh Blend',vertices,faces=faces);bm=bmesh.new()
 try:
  bm.from_mesh(o.data)
  if 'blend_validate' in F and (any(not e.is_manifold for e in bm.edges) or any(not v.is_manifold for v in bm.verts) or any(f.calc_area()<1e-12 for f in bm.faces)):raise ValueError('Blend did not produce a closed nondegenerate manifold mesh')
  bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data)
 finally:bm.free()
 return o

def polygonizer(c,p):
 import modeling_surfaces as old
 size=p['voxel_size']
 if 'voxel_volume' in F:
  for source in c.selected_objects:
   bm=w.world_bmesh(c,source,True)
   try:
    if not bm.faces or abs(bm.calc_volume(signed=True))<1e-10:raise ValueError('Polygonizer input has zero signed volume; repair its geometry or normals')
   finally:bm.free()
 if 'voxel_resolution' in F and p['auto_voxel']:
  points=[q for o in c.selected_objects for q in old.evaluated_geometry(c,o)[0]]
  if not points:raise ValueError('Polygonizer needs nonempty geometry')
  extent=max(max(q[i] for q in points)-min(q[i] for q in points) for i in range(3));size=extent/p['voxel_resolution']
 active=c.object;o=old.build(dict(action='VOXEL'),c,distance=size)
 bm=bmesh.new()
 try:
  bm.from_mesh(o.data)
  if 'voxel_smooth' in F:
   for _ in range(p['smooth_iterations']):bmesh.ops.smooth_vert(bm,verts=list(bm.verts),factor=.3,use_axis_x=True,use_axis_y=True,use_axis_z=True)
  if 'voxel_islands' in F and p['min_island']:
   remove=[v for group in w.components(bm) if len(group)<p['min_island'] for v in group]
   bmesh.ops.delete(bm,geom=remove,context='VERTS')
   if not bm.faces:raise ValueError('Island filtering removed the complete result; lower Minimum island size')
  bm.to_mesh(o.data)
 finally:bm.free()
 if 'voxel_material' in F and p['transfer_material'] and active.active_material:o.data.materials.append(active.active_material)
 o['openxsi_voxel_size']=size;return o

def source_objects(o):
 keys=sorted(k for k in o.keys() if k.startswith('openxsi_source_ref_'))
 if keys:return [o.get(k) for k in keys]
 return [bpy.data.objects.get(name) for name in json.loads(o.get('openxsi_workbench_sources','[]'))]

def source_report(c,o):
 sources=source_objects(o)
 return dict(recorded=len(sources),missing=sum(x is None for x in sources),excluded=sum(x is not None and x.name not in c.view_layer.objects for x in sources),locally_hidden=sum(x is not None and x.name in c.view_layer.objects and x.hide_get() for x in sources),names=[x.name if x else '<missing>' for x in sources])

def reveal(c,o):
 sources=[x for x in source_objects(o) if x is not None and x.name in c.view_layer.objects]
 visible=[]
 for x in sources:
  x.hide_set(False)
  if x.visible_get():visible.append(x)
 if not visible:raise ValueError('No recorded sources are visible in this view layer; check excluded or hidden collections')
 for x in c.selected_objects:x.select_set(False)
 for x in visible:x.select_set(True)
 c.view_layer.objects.active=visible[0];return dict(selected_sources=len(visible),unavailable_sources=len(source_objects(o))-len(visible))

def output_transform(o,matrix):
 if abs(matrix.determinant())<1e-12:raise ValueError('Source transform is singular')
 inverse=matrix.inverted()@o.matrix_world
 if o.type=='MESH':o.data.transform(inverse)
 elif o.type in {'SURFACE','CURVE'}:
  for spline in o.data.splines:
   for point in spline.points:point.co=(*(inverse@point.co.xyz),point.co.w)
 o.matrix_world=matrix.copy()

def remember(c,command,p):
 raw=c.scene.get(SCENE_DEFAULTS,'{}')
 try:
  saved=json.loads(raw)
  if not isinstance(saved,dict):raise ValueError('Invalid saved settings')
 except (ValueError,TypeError):
  c.scene['openxsi_construction_defaults_invalid_backup']=raw;saved={}
 saved[command]=p;c.scene[SCENE_DEFAULTS]=json.dumps(saved)

def generate(action,c,p):
 if action=='NET':return [network(c,p)]
 if action=='FIT':return [fit(c,p)]
 if action in {'SNAP','SBLEND','STITCH','CONTINUITY'}:return surface_action(action,c,p)
 if action=='INTERSECT':return intersect_output(c,p)
 if action=='FOUR':return [four(c,p)]
 if action=='MBLEND':return [mesh_blend(c,p)]
 if action=='VOXEL':return [polygonizer(c,p)]
 raise ValueError('Unsupported construction action')

META_SCHEMA='openxsi-construction-1'
def validate_meta(o):
 data=json.loads(o.get(META,'{}'))
 if data.get('schema')!=META_SCHEMA or data.get('action') not in GENERATORS|{'SNAP','CONTINUITY'}:raise ValueError('No supported construction settings on this object')
 settings(data.get('settings',{}));return data

def rebuild_one(c,o,keep_materials=True):
 data=validate_meta(o);sources=source_objects(o)
 if not sources or any(x is None or x.name not in c.view_layer.objects for x in sources):raise ValueError('A construction source is missing or excluded')
 for x in c.selected_objects:x.select_set(False)
 for x in sources:x.hide_set(False);x.select_set(True)
 active=o.get('openxsi_active_source') or sources[0]
 if active not in sources:raise ValueError('Active source is no longer recorded')
 c.view_layer.objects.active=active;p=settings(data['settings'])
 if not available(data['action'],c):raise ValueError('Recorded inputs are no longer compatible with this construction')
 result=generate(data['action'],c,p)
 if not isinstance(result,list) or len(result)!=1 or result[0] in sources:raise ValueError('This stored construction cannot be rebuilt as a single generated object')
 new=result[0]
 if new.type!=o.type:raise ValueError('Rebuild output type differs from the existing object')
 # Generation is in world coordinates unless the stored source-origin option was active.
 output_transform(new,Matrix(data.get('reference_transform',list(Matrix.Identity(4)))))
 materials=list(o.data.materials) if keep_materials else None
 old=o.data;o.data=new.data
 if materials is not None:
  o.data.materials.clear()
  for material in materials:o.data.materials.append(material)
 for key in ['openxsi_fit_quality','openxsi_voxel_size','openxsi_intersection_report']:
  if key in new:o[key]=new[key]
 bpy.data.objects.remove(new,do_unlink=True);return old

def rebuild(c,root,graph,keep_materials):
 ordered=[];visiting=set();visited=set()
 def visit(o):
  if o in visiting:raise ValueError('Construction source cycle detected')
  if o in visited:return
  if len(visited)+len(visiting)>100:raise ValueError('Construction graph exceeds 100 objects')
  visiting.add(o)
  if graph:
   for source in source_objects(o):
    if source and source.get(META):visit(source)
  visiting.remove(o);visited.add(o);ordered.append(o)
 visit(root)
 if any(not editable(o) for o in ordered):raise ValueError('A construction result is linked or read-only')
 changed=[]
 affected=set(ordered)|{source for o in ordered for source in source_objects(o) if source is not None and source.name in c.view_layer.objects}
 visibility={o:o.hide_get() for o in affected}
 quality={o:{key:o.get(key) for key in ['openxsi_fit_quality','openxsi_voxel_size','openxsi_intersection_report']} for o in ordered}
 try:
  for o in ordered:
   changed.append((o,o.data))
   rebuild_one(c,o,keep_materials);c.view_layer.update()
 except Exception:
  for o,old in reversed(changed):
   o.data=old
   for key,value in quality[o].items():
    if value is None:
     if key in o:del o[key]
    else:o[key]=value
  for o,hidden in visibility.items():o.hide_set(hidden)
  raise
 for o,hidden in visibility.items():o.hide_set(hidden)
 for x in c.selected_objects:x.select_set(False)
 root.select_set(True);c.view_layer.objects.active=root;return dict(rebuilt=len(changed))

def preset_save(o,path):
 path=Path(bpy.path.abspath(path))
 if path.suffix.lower()!='.json' or path.exists():raise ValueError('Choose a new .json preset filename; existing files are preserved')
 data=validate_meta(o);payload=dict(schema=META_SCHEMA,action=data['action'],command=data['command'],settings=data['settings'])
 with path.open('x',encoding='utf-8') as stream:json.dump(payload,stream,indent=2)
 return dict(saved=str(path))

def preset_load(c,path):
 path=Path(bpy.path.abspath(path))
 if not path.is_file() or path.suffix.lower()!='.json' or path.stat().st_size>65536:raise ValueError('Choose a construction JSON preset smaller than 64 KB')
 data=json.loads(path.read_text(encoding='utf-8'))
 if data.get('schema')!=META_SCHEMA or data.get('command') not in ROUTES or ROUTES[data['command']]!=data.get('action'):raise ValueError('Preset command is unavailable or the preset schema is invalid')
 p=settings(data['settings']);remember(c,data['command'],p);return dict(loaded=data['command'])

def apply(command,c,options=None,collection=None,filepath=''):
 action=ROUTES.get(command)
 if not action or not available(action,c):raise ValueError('Select compatible inputs in Object mode')
 p=settings(options);active=c.object;selected=list(c.selected_objects);before=set(bpy.data.objects);data_before={name:set(getattr(bpy.data,name)) for name in ['meshes','curves']};hidden={x:x.hide_get() for x in selected}
 # Surface boundary edits are transactional even when a later output step fails.
 originals={x:[point.co.copy() for point in x.data.splines[0].points] for x in selected if x.type=='SURFACE' and editable(x) and len(x.data.splines)==1}
 try:
  if action=='RESET':c.scene[SCENE_DEFAULTS]='{}';return dict(reset=True)
  if action=='PRESET_SAVE':return preset_save(active,filepath)
  if action=='PRESET_LOAD':return preset_load(c,filepath)
  if action=='REVEAL':return reveal(c,active)
  if action=='SOURCE_REPORT':return source_report(c,active)
  if action=='SETTINGS':return validate_meta(active)
  if action=='FIT_REPORT':return json.loads(active['openxsi_fit_quality'])
  if action=='INTERSECTION_REPORT':return intersection(c,p)[1]
  if action in {'REBUILD','REBUILD_GRAPH'}:return rebuild(c,active,action=='REBUILD_GRAPH','rebuild_materials' in F and p['keep_materials'])
  result=generate(action,c,p)
  if isinstance(result,list):
   actual=[active] if 'source_scope' in F and action=='FIT' else selected
   for o in result:
    if o in selected:continue
    w.record_sources(o,actual);o['openxsi_active_source']=active;o[META]=json.dumps(dict(schema=META_SCHEMA,command=command,action=action,settings=p,reference_transform=[list(row) for row in (active.matrix_world if 'source_origin' in F and p['source_origin'] else Matrix.Identity(4))]))
    if 'output_name' in F and p['output_name']:o.name=p['output_name']
    if 'output_collection' in F and collection:
     if collection.library:raise ValueError('Choose an editable output collection')
     if collection not in o.users_collection:collection.objects.link(o)
     for old in list(o.users_collection):
      if old!=collection:old.objects.unlink(o)
    output_transform(o,Matrix.Identity(4))
    if 'source_origin' in F and p['source_origin']:output_transform(o,active.matrix_world)
   for x in c.selected_objects:x.select_set(False)
   for x in result:x.select_set(True)
   c.view_layer.objects.active=result[0]
   if 'frame_output' in F and p['frame_output']:
    try:bpy.ops.openxsi.frame_all_views(selection=True)
    except RuntimeError:pass
   if 'hide_sources' in F and p['hide_sources']:
    for x in selected:
     if x not in result:x.hide_set(True)
   if 'keep_selection' in F and p['keep_selection']:
    for x in selected:
     if not x.hide_get():x.select_set(True)
  if 'remember' in F:remember(c,command,p)
  for name,old in data_before.items():
   for data in set(getattr(bpy.data,name))-old:
    if data.users==0:getattr(bpy.data,name).remove(data)
  return result
 except Exception:
  if c.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
  for x,points in originals.items():
   if x.name in bpy.data.objects:
    for point,co in zip(x.data.splines[0].points,points):point.co=co
  for x in set(bpy.data.objects)-before:bpy.data.objects.remove(x,do_unlink=True)
  for name,old in data_before.items():
   for data in set(getattr(bpy.data,name))-old:
    if data.users==0:getattr(bpy.data,name).remove(data)
  for x in c.selected_objects:x.select_set(False)
  for x in selected:x.hide_set(hidden[x]);x.select_set(True)
  c.view_layer.objects.active=active;raise

def report_text(result):
 values=[]
 for key,value in result.items():
  if key in {'schema','settings'}:continue
  if isinstance(value,float):value=f'{value:.6g}'
  values.append(key.replace('_',' ').capitalize()+': '+str(value))
 return ' | '.join(values)[:900]

class OPENXSI_OT_construction_refine(bpy.types.Operator):
 bl_idname='openxsi.construction_refine';bl_label='Construction';bl_options={'REGISTER','UNDO'}
 command:bpy.props.StringProperty()
 count:bpy.props.IntProperty(name='Samples U',default=16,min=4,max=64)
 count_v:bpy.props.IntProperty(name='Samples V',default=16,min=4,max=64)
 u_count:bpy.props.IntProperty(name='Curves in U family',default=2,min=2,max=8)
 tolerance:bpy.props.FloatProperty(name='Tolerance',default=.0001,min=.0000001,precision=6)
 axis:bpy.props.EnumProperty(name='Projection axis',items=[(a,a,'') for a in 'XYZ'],default='Z')
 boundary_a:bpy.props.EnumProperty(name='Active boundary',items=[(a,a,'') for a in ['U0','U1','V0','V1']],default='U1')
 boundary_b:bpy.props.EnumProperty(name='Target boundary',items=[(a,a,'') for a in ['U0','U1','V0','V1']],default='U0')
 reverse:bpy.props.BoolProperty(name='Reverse target boundary',default=False)
 auto_boundary:bpy.props.BoolProperty(name='Match boundary direction automatically',default=True)
 match_tangents:bpy.props.BoolProperty(name='Match boundary tangents',default=False)
 modify_copy:bpy.props.BoolProperty(name='Modify a copy',default=False)
 tension:bpy.props.FloatProperty(name='Blend tension',default=1.,min=0,max=4,precision=4)
 bridge_rows:bpy.props.IntProperty(name='Bridge segments',default=1,min=1,max=32)
 twist:bpy.props.IntProperty(name='Target point offset',default=0,min=-512,max=512)
 bulge:bpy.props.FloatProperty(name='Bridge bulge',default=0.,precision=4)
 voxel_size:bpy.props.FloatProperty(name='Voxel size',default=.2,min=.000001,precision=6)
 auto_voxel:bpy.props.BoolProperty(name='Choose voxel size from resolution',default=False)
 voxel_resolution:bpy.props.IntProperty(name='Cells on longest side',default=32,min=8,max=128)
 smooth_iterations:bpy.props.IntProperty(name='Smoothing iterations',default=0,min=0,max=10)
 min_island:bpy.props.IntProperty(name='Minimum island vertices',default=0,min=0)
 transfer_material:bpy.props.BoolProperty(name='Use active source material',default=False)
 make_uv:bpy.props.BoolProperty(name='Create UV coordinates',default=True)
 max_gap:bpy.props.FloatProperty(name='Maximum gap',default=1.,min=0,precision=6)
 min_length:bpy.props.FloatProperty(name='Minimum piece length',default=0.,min=0,precision=6)
 auto_direction:bpy.props.BoolProperty(name='Match curve directions',default=False)
 auto_order:bpy.props.BoolProperty(name='Order each family spatially',default=False)
 auto_group:bpy.props.BoolProperty(name='Group curve families automatically',default=False)
 output_name:bpy.props.StringProperty(name='Output name',default='')
 output_collection:bpy.props.StringProperty(name='Output collection',default='')
 hide_sources:bpy.props.BoolProperty(name='Hide source objects',default=False)
 frame_output:bpy.props.BoolProperty(name='Frame result in all views',default=False)
 keep_selection:bpy.props.BoolProperty(name='Keep sources selected',default=False)
 source_origin:bpy.props.BoolProperty(name='Use active source transform',default=False)
 keep_materials:bpy.props.BoolProperty(name='Preserve output material slots',default=True)
 apply_continuity:bpy.props.BoolProperty(name='Align boundary and tangent row',default=False)
 filepath:bpy.props.StringProperty(name='Preset file',subtype='FILE_PATH')
 @classmethod
 def description(cls,c,props):
  item=next((s for s in SPECS if s['native']==props.command),None)
  return item['note'] if item else 'OpenXSI construction options; inspect limits before applying.'
 def invoke(self,c,event):
  if not available(ROUTES.get(self.command),c):return {'CANCELLED'}
  if 'remember' in F:
   try:
    saved=json.loads(c.scene.get(SCENE_DEFAULTS,'{}')).get(self.command,{})
    values=settings(saved)
   except (ValueError,TypeError,AttributeError):
    values=settings();self.report({'WARNING'},'Saved settings are invalid; defaults are shown. Reset saved settings if needed.')
   for key,value in values.items():
    if not self.properties.is_property_set(key):setattr(self,key,value)
  label=self.command.rsplit('/',1)[-1]
  return c.window_manager.invoke_props_dialog(self,width=560,title=label)
 def draw(self,c):
  import textwrap
  action=ROUTES[self.command];item=next((s for s in SPECS if s['native']==self.command),None)
  note=item['note'] if item else 'OpenXSI construction refinement. See the build notes for supported inputs and limits.'
  for line in textwrap.wrap(note,78):self.layout.label(text=line)
  def prop(key):
   if key=='output_collection':self.layout.prop_search(self,key,bpy.data,'collections')
   else:self.layout.prop(self,key)
  if action=='NET':
   prop('count')
   if 'net_resolution' in F:prop('count_v')
   prop('u_count');prop('tolerance')
   for key,flag in [('auto_direction','net_direction'),('auto_order','net_order'),('auto_group','net_group')]:
    if flag in F:prop(key)
   names=sorted(o.name for o in c.selected_objects)
   for line in textwrap.wrap('Selected by name: '+', '.join(names),78):self.layout.label(text=line)
  elif action=='FOUR':
   prop('count');prop('count_v')
   if 'four_tolerance' in F:prop('tolerance')
   if 'four_uv' in F:prop('make_uv')
  elif action=='MBLEND':
   prop('max_gap');prop('bridge_rows')
   if 'blend_twist' in F:prop('twist')
   if 'blend_bulge' in F:prop('bulge')
  elif action=='VOXEL':
   prop('auto_voxel');prop('voxel_resolution' if self.auto_voxel else 'voxel_size')
   for flag,key in [('voxel_smooth','smooth_iterations'),('voxel_islands','min_island'),('voxel_material','transfer_material')]:
    if flag in F:prop(key)
  elif action in {'SNAP','SBLEND','STITCH','CONTINUITY'}:
   prop('boundary_a');prop('boundary_b');prop('reverse')
   if 'boundary_auto' in F:prop('auto_boundary')
   if action=='CONTINUITY':prop('apply_continuity')
   if action=='SNAP' and 'snap_tangents' in F:prop('match_tangents')
   if action in {'SNAP','CONTINUITY'} and 'surface_copy' in F:prop('modify_copy')
   if action=='SBLEND' and 'surface_tension' in F:prop('tension')
   if action=='STITCH' and 'stitch_gap' in F:prop('max_gap')
  elif action=='FIT':prop('count');prop('axis')
  elif action in {'INTERSECT','INTERSECTION_REPORT'}:
   prop('tolerance')
   if action=='INTERSECT' and 'intersection_min' in F:prop('min_length')
  elif action in {'PRESET_SAVE','PRESET_LOAD'}:prop('filepath')
  elif action in {'REBUILD','REBUILD_GRAPH'}:
   self.layout.label(text='Rebuilding replaces manual edits to generated geometry.')
   if 'rebuild_materials' in F:prop('keep_materials')
  elif action=='SETTINGS':
   data=validate_meta(c.object);self.layout.label(text='Tool: '+data['command'])
   for key in ['count','count_v','tolerance','axis']:self.layout.label(text=key.replace('_',' ').capitalize()+': '+str(data['settings'].get(key,DEFAULTS[key])))
  elif action=='FIT_REPORT':
   data=json.loads(c.object['openxsi_fit_quality'])
   for key in ['rms','maximum','sample_count']:self.layout.label(text=key.replace('_',' ').capitalize()+': '+str(data[key]))
  elif action=='SOURCE_REPORT':
   data=source_report(c,c.object)
   for key in ['recorded','missing','excluded','locally_hidden']:self.layout.label(text=key.replace('_',' ').capitalize()+': '+str(data[key]))
  if action in GENERATORS:
   for flag,key in [('output_collection','output_collection'),('output_name','output_name'),('hide_sources','hide_sources'),('frame_output','frame_output'),('keep_selection','keep_selection'),('source_origin','source_origin')]:
    if flag in F:prop(key)
 def execute(self,c):
  try:
   collection=bpy.data.collections.get(self.output_collection) if self.output_collection else None
   if self.output_collection and collection is None:raise ValueError('Output collection was not found')
   result=apply(self.command,c,{key:getattr(self,key) for key in DEFAULTS},collection,self.filepath)
   if isinstance(result,dict):
    c.window_manager['openxsi_construction_report']=json.dumps(result);self.report({'INFO'},report_text(result))
   else:self.report({'INFO'},str(len(result))+' construction output(s)')
   return {'FINISHED'}
  except (ValueError,RuntimeError,TypeError,AttributeError,OSError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}

def register():bpy.utils.register_class(OPENXSI_OT_construction_refine)
def unregister():bpy.utils.unregister_class(OPENXSI_OT_construction_refine)


