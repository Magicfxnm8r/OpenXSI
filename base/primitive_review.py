"""Reviewed polygon, curve and surface primitive inspector path; other editor families unchanged."""
import bpy,math
KINDS={'Cube','Grid','Cylinder','Cone','Torus','Disc','Icosahedron','Circle','Arc','Spiral','Square'}|{'Surface '+name for name in ['Cube','Grid','Cylinder','Cone','Torus','Disc','Sphere']}
def enabled(op):return getattr(op,'kind','') in KINDS and not getattr(op,'operation_id','')
def preflight():__import__('sphere_global_history').preflight(bpy.context)
def commit(label):__import__('sphere_global_history').commit(bpy.context,label)
def rows(op):
 import primitive_parameters as pp
 r=[('toolbar','',0,24),('tabs','',31,18),('name','',55,19)];y=90
 for section in ([op.kind,'Geometry'] if op.kind in pp.CURVE_KINDS|pp.SURFACE_KINDS else [op.kind,'Polygon Mesh','Geometry']):
  r.append(('section',section,y,16))
  if section in op.collapsed:y+=22;continue
  if section==op.kind:
   specs=[s for s in pp.SCHEMAS[op.kind] if s['group']==op.kind]
   for i,s in enumerate(specs):r.append(('number',s['name'],y+16+i*22,18))
   y+=31+22*len(specs)
  elif section=='Polygon Mesh':r.extend([('rule_label','',y+21,15),('rule','',y+33,18)]);y+=76
  else:
   yy=y+22;group=None
   for s in pp.SCHEMAS[op.kind]:
    if s['group']==op.kind:continue
    if op.kind not in pp.CURVE_KINDS and group!=s['group']:
     if group is not None:yy+=12
     group=s['group'];r.append(('group',group,yy,15));yy+=9
    r.append(('method' if s['name']=='method' else 'bool' if isinstance(s['value'],bool) else 'number',s['name'],yy,18));yy+=22
 return r

def mapped_kind(kind,key,op):return 'number_nested' if kind=='number' and next(s for s in __import__('primitive_parameters').SCHEMAS[op.kind] if s['name']==key)['group']!=op.kind else kind

def numeric(op,key,y,hx,rect,polygon,text,scale,height,colors):
 import primitive_parameters as pp,primitive_canvas as pc
 spec=next(s for s in pp.SCHEMAS[op.kind] if s['name']==key);value=pc.values(op)[key]
 lo,hi=float(spec['suggested_min']),float(spec['suggested_max']);fraction=max(0,min(1,(value-lo)/(hi-lo))) if hi>lo else 0
 left,right=hx(pc.field_start(op,key)),hx(319)
 def capsule(l,t,r,b,rad):
  pts=[]
  for cx,cy,start in [(r-rad,t+rad,-90),(r-rad,b-rad,0),(l+rad,b-rad,90),(l+rad,t+rad,180)]:
   for a in range(start,start+91,15):aa=math.radians(a);pts.append((cx+rad*math.cos(aa),cy+rad*math.sin(aa)))
  return pts
 def poly(points,c):polygon([(x*scale,height-yy*scale) for x,yy in points],c)
 poly(capsule(left,y,right,y+18,8),(64/255,)*3+(1,));inner=capsule(left+2,y+2,right-2,y+16,6);poly(inner,colors['slider'])
 edge=hx(pc.field_start(op,key)+59+fraction*(314-pc.field_start(op,key)-59));clipped=[]
 for a,b in zip(inner,inner[1:]+inner[:1]):
  ai,bi=a[0]<=edge,b[0]<=edge
  if ai:clipped.append(a)
  if ai!=bi:t=(edge-a[0])/(b[0]-a[0]);clipped.append((edge,a[1]+t*(b[1]-a[1])))
 if clipped:poly(clipped,colors['entry'])
 xx=hx(pc.field_start(op,key)+56);rect(xx*scale,height-(y+16)*scale,(xx+3)*scale,height-(y+2)*scale,(0,0,0,1))
 text(pc.field_start(op,key)+10,y+2,op.buffer if op.edit==key else format(value,'.7g'),12)

def load_preset(op,parameters):
 import primitive_canvas as pc
 preflight();before=pc.snapshot(op);pc.restore(op,(pc.object_for(op).name,parameters,pc.object_for(op).get('openxsi_primitive_rule','CATMULL_CLARK')))
 if pc.snapshot(op)!=before:commit(op.kind+' load preset')
