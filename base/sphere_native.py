"""Indexed base-sphere construction measured against Softimage 2015 SP2.

This covers the base generator, not native subdivision or operator history.
"""
import math

def geometry(radius,u,v,start_u=0,end_u=360,start_v=0,end_v=180):
 values=(radius,u,v,start_u,end_u,start_v,end_v)
 if any(not math.isfinite(float(x)) for x in values):raise ValueError('Sphere parameters must be finite')
 if radius<.01:raise ValueError('Native radius minimum is 0.01')
 if not 1<=u<=16384 or not 1<=v<=16384 or int(u)!=u or int(v)!=v:raise ValueError('Sphere subdivisions must be whole numbers in 1..16384')
 if not (0<=start_u<=360 and 0<=end_u<=360 and 0<=start_v<=180 and 0<=end_v<=180):raise ValueError('Sphere angles are outside native ranges')
 u=max(3,int(u));v=max(2,int(v))
 if u*v>262144:raise ValueError('This build supports at most 262,144 sphere cells')
 span=end_u-start_u
 # Measured bisection brackets 0.0057295777798..0.0057295780480
 # degrees for all three boundaries: 1e-4 radians lies inside each bracket.
 closed=abs(abs(math.radians(span))-2*math.pi)<1e-4
 if span<0:span+=360
 meridians=u if closed else u+1
 lo,hi=sorted((start_v,end_v));bottom=math.radians(lo)<1e-4;top=abs(math.radians(hi)-math.pi)<1e-4
 vertices=[];faces=[]
 bottom_id=top_id=None
 if bottom:bottom_id=len(vertices);vertices.append((0.,0.,-radius))
 if top:top_id=len(vertices);vertices.append((0.,0.,radius))
 columns=[]
 for i in range(meridians):
  longitude=math.radians(start_u+span*i/u);column=[]
  for j in range(v+1):
   if j==0 and bottom:column.append(bottom_id);continue
   if j==v and top:column.append(top_id);continue
   latitude=math.radians(lo+(hi-lo)*j/v);column.append(len(vertices))
   vertices.append((-radius*math.sin(latitude)*math.cos(longitude),-radius*math.sin(latitude)*math.sin(longitude),-radius*math.cos(latitude)))
  columns.append(column)
 for i in range(u):
  a=columns[i];b=columns[(i+1)%meridians]
  for j in range(v):
   if j==0 and bottom:face=(b[1],a[1],bottom_id)
   elif j==v-1 and top:face=(a[j],b[j],top_id)
   else:face=(a[j],b[j],b[j+1],a[j+1])
   faces.append(face)
 return vertices,faces

def edges(faces):
 """Native edge indices follow first encounter walking ordered face loops."""
 result=[];seen=set()
 for face in faces:
  for a,b in zip(face,face[1:]+face[:1]):
   key=tuple(sorted((a,b)))
   if key not in seen:seen.add(key);result.append((a,b))
 return result
