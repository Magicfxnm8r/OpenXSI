"""Indexed polygon subdivision derived from native MeshSubdivide fixtures.
No host modifier is substituted for native topology. Unsupported data is rejected.
"""
import math
MAX_CORNERS=1048576

def topology(vertices,faces):
 p=[tuple(map(float,v)) for v in vertices];fs=[tuple(f) for f in faces]
 if not p or not fs:raise ValueError('Subdivision needs polygon faces')
 if any(len(v)!=3 or any(not math.isfinite(x) for x in v) for v in p):raise ValueError('Invalid coordinates')
 edges=[];lookup={};vf=[[] for v in p];ve=[[] for v in p];ef=[]
 for fi,f in enumerate(fs):
  if len(f)<3 or len(set(f))!=len(f) or any(type(v)!=int or not 0<=v<len(p) for v in f):raise ValueError('Invalid polygon')
  for v in f:vf[v].append(fi)
  for a,b in zip(f,f[1:]+f[:1]):
   key=tuple(sorted((a,b)))
   if key not in lookup:
    lookup[key]=len(edges);edges.append((a,b));ef.append([]);ve[a].append(len(edges)-1);ve[b].append(len(edges)-1)
   ei=lookup[key];ef[ei].append(fi)
   if len(ef[ei])>2:raise ValueError('Non-manifold edge subdivision is unavailable')
 for i,incident in enumerate(vf):
  if not incident:raise ValueError('Isolated-point subdivision remains unverified')
  remaining=set(incident);todo=[remaining.pop()]
  while todo:
   face=todo.pop()
   for e in ve[i]:
    if face not in ef[e]:continue
    for other in ef[e]:
     if other in remaining:remaining.remove(other);todo.append(other)
  if remaining:raise ValueError('Non-manifold vertex subdivision remains unavailable')
 if sum(map(len,fs))*4>MAX_CORNERS:raise ValueError('Subdivision exceeds the supported corner allocation')
 return p,fs,edges,lookup,vf,ve,ef

def avg(values):
 values=list(values);return tuple(sum(v[a] for v in values)/len(values) for a in range(3))

def step(vertices,faces,rule='CATMULL_CLARK',loop=False):
 if rule not in {'CATMULL_CLARK','SIMPLE'}:raise ValueError('Unverified native subdivision rule')
 if loop and rule=='CATMULL_CLARK' and any(len(f)==3 for f in faces) and any(len(f)!=3 for f in faces):raise ValueError('Mixed triangle/quad Loop smoothing remains unverified')
 p,fs,edges,lookup,vf,ve,ef=topology(vertices,faces)
 centers=[avg(p[v] for v in f) for f in fs];mid=[avg((p[a],p[b])) for a,b in edges];out=[]
 for i,v in enumerate(p):
  boundary=[e for e in ve[i] if len(ef[e])==1]
  if rule=='SIMPLE' or not ve[i] or len(vf[i])==1:out.append(v);continue
  if boundary:
   if len(boundary)!=2:raise ValueError('Unsupported boundary vertex')
   neighbors=[b if a==i else a for e in boundary for a,b in [edges[e]]]
   out.append(tuple(.75*v[a]+.125*sum(p[j][a] for j in neighbors) for a in range(3)));continue
  if loop and all(len(fs[j])==3 for j in vf[i]):
   neighbors=[b if a==i else a for e in ve[i] for a,b in [edges[e]]];n=len(neighbors)
   beta=(.625-(.375+.25*math.cos(2*math.pi/n))**2)/n
   out.append(tuple((1-n*beta)*v[a]+beta*sum(p[j][a] for j in neighbors) for a in range(3)));continue
  n=len(vf[i]);f=avg(centers[j] for j in vf[i]);r=avg(mid[e] for e in ve[i])
  out.append(tuple((f[a]+2*r[a]+(n-3)*v[a])/n for a in range(3)))
 for ei,(a,b) in enumerate(edges):
  if loop and rule=='CATMULL_CLARK' and len(ef[ei])==2 and all(len(fs[j])==3 for j in ef[ei]):
   opposite=[v for j in ef[ei] for v in fs[j] if v not in {a,b}]
   out.append(tuple(.375*(p[a][k]+p[b][k])+.125*sum(p[j][k] for j in opposite) for k in range(3)))
  else:out.append(avg([p[a],p[b]]+[centers[f] for f in ef[ei]]) if rule=='CATMULL_CLARK' and len(ef[ei])==2 else mid[ei])
 offset=len(p)+len(edges);center_ids={};result=[]
 for fi,f in enumerate(fs):
  if not (loop and len(f)==3):center_ids[fi]=len(out);out.append(centers[fi])
 for fi,f in enumerate(fs):
  if loop and len(f)==3:
   a,b,c=f;ab=len(p)+lookup[tuple(sorted((a,b)))];bc=len(p)+lookup[tuple(sorted((b,c)))];ca=len(p)+lookup[tuple(sorted((c,a)))];
   for q in [(ca,ab,bc),(ca,a,ab),(ab,b,bc),(bc,c,ca)]:
    i=q.index(max(q));result.append(q[i:]+q[:i])
   continue
  for j in range(len(f)):
   a=f[j];b=f[(j+1)%len(f)];c=f[(j+2)%len(f)]
   result.append((center_ids[fi],len(p)+lookup[tuple(sorted((a,b)))],b,len(p)+lookup[tuple(sorted((b,c)))]))
 return out,result

def ring_positions(n,radius):
 result=[]
 for j in range(n):
  result.extend((j,radius,v) for v in range(radius+1));result.extend((j,u,radius) for u in range(radius-1,0,-1))
 return result[-(radius-1):]+result[:-(radius-1)] if radius>1 else result

def layout(base,nv,edges,lookup,m):
 chains=[[a]+list(range(nv+i*(2*m-1),nv+(i+1)*(2*m-1)))+[b] for i,(a,b) in enumerate(edges)]
 grids=[];cursor=nv+len(edges)*(2*m-1)
 for face in base:
  sector=[{(0,0):cursor} for v in face];cursor+=1;n=len(face)
  for radius in range(1,m):
   for j,u,v in ring_positions(n,radius):
    sector[j][u,v]=cursor
    if v==0:sector[j-1][0,u]=cursor
    cursor+=1
  for j in range(n):
   a,b,c=face[j],face[(j+1)%n],face[(j+2)%n]
   chain=chains[lookup[tuple(sorted((a,b)))]]
   if chain[0]!=a:chain=list(reversed(chain))
   for v in range(m+1):sector[j][m,v]=chain[m+v]
   chain=chains[lookup[tuple(sorted((b,c)))]]
   if chain[0]!=b:chain=list(reversed(chain))
   for u in range(m+1):sector[j][u,m]=chain[m-u]
  grids.append(sector)
 return grids,chains,cursor

def layout_faces(grids,m):
 result=[]
 for sector in grids:
  for radius in range(1,m+1):
   cells=[]
   for j in range(len(sector)):
    cells.extend((j,radius,v) for v in range(1,radius+1));cells.extend((j,u,radius) for u in range(radius-1,0,-1))
   if radius>1:cells=cells[-(radius-1):]+cells[:-(radius-1)]
   for j,u,v in cells:
    g=sector[j];q=(g[u-1,v-1],g[u,v-1],g[u,v],g[u-1,v]);i=q.index(max(q));result.append(q[i:]+q[:i])
 return result

def refine_indexed(points,faces,base_points,base_faces,current_level,rule):
 _,base,edges,lookup,_,_,_=topology(base_points,base_faces);m=2**(current_level-1)
 grids,chains,count=layout(base,len(base_points),edges,lookup,m)
 if count!=len(points):raise ValueError('Unsupported indexed refinement layout')
 _,_,old_edges,old_lookup,_,_,_=topology(points,faces)
 raw,raw_faces=step(points,faces,rule,False);offset=len(points);face_offset=offset+len(old_edges);face_lookup={tuple(sorted(f)):i for i,f in enumerate(faces)}
 def midpoint(a,b):return offset+old_lookup[tuple(sorted((a,b)))]
 refined=[]
 for sector in grids:
  new_sector=[]
  for g in sector:
   q={(2*u,2*v):index for (u,v),index in g.items()}
   for u in range(m+1):
    for v in range(m):q[2*u,2*v+1]=midpoint(g[u,v],g[u,v+1])
   for u in range(m):
    for v in range(m+1):q[2*u+1,2*v]=midpoint(g[u,v],g[u+1,v])
   for u in range(m):
    for v in range(m):q[2*u+1,2*v+1]=face_offset+face_lookup[tuple(sorted((g[u,v],g[u+1,v],g[u+1,v+1],g[u,v+1])))]
   new_sector.append(q)
  refined.append(new_sector)
 order=list(range(len(base_points)))
 for chain in chains:
  for a,b in zip(chain,chain[1:]):order.append(midpoint(a,b));order.append(b)
  order.pop()
 for sector in refined:
  order.append(sector[0][0,0])
  for radius in range(1,2*m):
   order.extend(sector[j][u,v] for j,u,v in ring_positions(len(sector),radius))
 if len(order)!=len(raw) or len(set(order))!=len(raw):raise ValueError('Invalid indexed refinement')
 canonical,_,_=layout(base,len(base_points),edges,lookup,2*m)
 return [raw[i] for i in order],layout_faces(canonical,2*m)

def evaluate(vertices,faces,levels=1,rule='CATMULL_CLARK',loop=False):
 if rule=='DOO_SABIN':return doo_sabin(vertices,faces,levels)
 if type(levels)!=int or not 1<=levels<=4:raise ValueError('Supported subdivision levels are 1 to 4')
 if loop and levels!=1:raise ValueError('Indexed repeated triangle subdivision remains unverified')
 base_points,base_faces=vertices,faces
 points,result=step(vertices,faces,rule,loop)
 for level in range(1,levels):points,result=refine_indexed(points,result,base_points,base_faces,level,rule)
 return points,result


def doo_sabin(vertices,faces,levels=1):
 """XSI corner-cutting refinement; verified level 1 only."""
 if levels!=1:raise ValueError('Repeated XSI-Doo-Sabin remains unverified')
 p,fs,edges,lookup,vf,ve,ef=topology(vertices,faces)
 centers=[avg(p[v] for v in f) for f in fs];cuts=[]
 for fi,f in enumerate(fs):
  cuts.append([tuple(.5*p[v][a]+.125*(p[f[j-1]][a]+p[f[(j+1)%len(f)]][a])+.25*centers[fi][a] for a in range(3)) for j,v in enumerate(f)])
 def cut(fi,v):return cuts[fi][fs[fi].index(v)]
 out=[]
 for i,v in enumerate(p):
  boundary=[e for e in ve[i] if len(ef[e])==1]
  if not vf[i]:out.append(v)
  elif boundary:
   if len(vf[i])==1:out.append(v)
   else:
    neighbors=[b if a==i else a for e in boundary for a,b in [edges[e]]]
    out.append(tuple(.75*v[a]+.125*sum(p[j][a] for j in neighbors) for a in range(3)))
  else:out.append(avg(cut(fi,i) for fi in vf[i]))
 for ei,(a,b) in enumerate(edges):
  if len(ef[ei])==1:
   out.extend([tuple(.75*p[a][k]+.25*p[b][k] for k in range(3)),avg((p[a],p[b])),tuple(.25*p[a][k]+.75*p[b][k] for k in range(3))])
  else:
   near_a=avg(cut(fi,a) for fi in ef[ei]);near_b=avg(cut(fi,b) for fi in ef[ei]);out.extend([near_a,avg((near_a,near_b)),near_b])
 for fi,f in enumerate(fs):
  out.append(avg(cuts[fi]))
  for j in range(len(f)):out.extend([avg((cuts[fi][j],cuts[fi][(j+1)%len(f)])),cuts[fi][(j+1)%len(f)]])
 _,topology_faces=evaluate(p,fs,2,'SIMPLE',False)
 return out,topology_faces
