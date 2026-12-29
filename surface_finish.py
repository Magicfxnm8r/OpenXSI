"""Bounded native cubic-patch operations and reversible polygon trim copies."""
import bpy,bmesh,math
from mathutils import Vector
import construction_refine as cr
def patch_points(o):
 if not cr.patch_ok(o) or o.library or o.data.library or o.override_library:raise ValueError('Choose a local open clamped cubic 4 by 4 NURBS patch')
 if any(abs(p.co.w-1)>1e-6 for p in o.data.splines[0].points):raise ValueError('This patch operation currently requires unit rational weights')
 return [o.matrix_world@p.co.xyz for p in o.data.splines[0].points]
def split4(p,t):
 a,b,c=[p[i].lerp(p[i+1],t) for i in range(3)];d=a.lerp(b,t);e=b.lerp(c,t);f=d.lerp(e,t)
 return [p[0],a,d,f],[f,e,c,p[3]]
def copy_materials(source,target):
 for mat in source.data.materials:target.data.materials.append(mat)
def snip(c,o,axis,t):
 p=patch_points(o)
 if axis not in {'U','V'} or not math.isfinite(t) or not 0<t<1:raise ValueError('Choose U or V and an interior cut parameter')
 left=list(p);right=list(p)
 for j in range(4):
  ids=[j*4+i if axis=='U' else i*4+j for i in range(4)];a,b=split4([p[i] for i in ids],t)
  for i,x,y in zip(ids,a,b):left[i]=x;right[i]=y
 a=cr.patch(c,o.name+' Snip A',left);b=cr.patch(c,o.name+' Snip B',right)
 for obj in [a,b]:copy_materials(o,obj);obj['openxsi_surface_source']=o
 o.hide_set(True);a['ox_source_render']=o.hide_render;b['ox_source_render']=o.hide_render;o.hide_render=True
 return a,b
def cubic_curve(o):
 if not o or o.type!='CURVE' or len(o.data.splines)!=1:raise ValueError('Choose one open cubic target curve')
 sp=o.data.splines[0]
 if sp.use_cyclic_u:raise ValueError('The extension target must be open')
 if sp.type=='BEZIER' and len(sp.bezier_points)==2:
  a,b=sp.bezier_points;p=[a.co,a.handle_right,b.handle_left,b.co]
 elif sp.type=='NURBS' and len(sp.points)==4 and sp.order_u==4 and sp.use_endpoint_u and all(abs(p.co.w-1)<1e-6 for p in sp.points):p=[p.co.xyz for p in sp.points]
 else:raise ValueError('Target requires two Bezier anchors or four clamped unit-weight NURBS controls')
 return [o.matrix_world@x for x in p]
def extend(c,o,curve,edge):
 patch_points(o);target=cubic_curve(curve);ids,inner,boundary,adjacent=cr.boundary(o,edge)
 if sum((a-b).length for a,b in zip(boundary,target))>sum((a-b).length for a,b in zip(boundary,reversed(target))):target.reverse()
 if edge in {'U0','V1'}:boundary.reverse();adjacent.reverse();target.reverse()
 points=[]
 for a,b,t in zip(boundary,adjacent,target):points.extend([a,a+(a-b),a.lerp(t,2/3),t])
 part=cr.patch(c,o.name+' Extension',points);copy_materials(o,part)
 result=o.copy();result.data=o.data.copy();result.name=o.name+' Extended';c.collection.objects.link(result)
 for key in __import__('freeze_modeling').generator_keys(result):result.pop(key,None)
 for x in c.selected_objects:x.select_set(False)
 part.select_set(True);result.select_set(True);c.view_layer.objects.active=result;bpy.ops.object.join()
 result['openxsi_surface_source']=o;result['openxsi_extension_curve']=curve;result['ox_source_render']=o.hide_render;o.hide_set(True);o.hide_render=True
 return result
def polygon_frame(curve):
 from modeling_completion import sample_curve
 if not curve or curve.type!='CURVE' or len(curve.data.splines)!=1:raise ValueError('Choose one projection curve')
 points=[curve.matrix_world@p.co.xyz for p in curve.data.splines[0].points] if curve.data.splines[0].type=='POLY' else sample_curve(curve,48)
 if (points[0]-points[-1]).length<1e-7:points.pop()
 if len(points)<3:raise ValueError('Projection requires a nondegenerate curve boundary')
 origin=points[0];normal=Vector((0,0,0))
 for a,b in zip(points,points[1:]+points[:1]):normal+=(a-origin).cross(b-origin)
 if normal.length<1e-8:raise ValueError('Projection curve has no usable plane')
 normal.normalize();u=(points[1]-origin).normalized();v=normal.cross(u).normalized()
 if max(abs((p-origin).dot(normal)) for p in points)>1e-4:raise ValueError('This trim counterpart requires a planar curve')
 polygon=[Vector(((p-origin).dot(u),(p-origin).dot(v))) for p in points]
 signs=[(b-a).cross(d-a) for a,b in zip(polygon,polygon[1:]+polygon[:1]) for d in polygon]
 if any(x< -1e-7 for x in signs):raise ValueError('This trim counterpart requires a convex boundary without self-intersections')
 return origin,u,v,polygon
def clip(poly,a,b,origin,u,v,inside):
 def side(p):q=p-origin;point=Vector((q.dot(u),q.dot(v)));return (b-a).cross(point-a)
 out=[]
 for first,second in zip(poly,poly[1:]+poly[:1]):
  d1=side(first[0]);d2=side(second[0]);ok1=d1>=-1e-8 if inside else d1<=1e-8;ok2=d2>=-1e-8 if inside else d2<=1e-8
  if ok1:out.append(first)
  if ok1!=ok2:
   t=d1/(d1-d2);out.append((first[0].lerp(second[0],t),first[1].lerp(second[1],t)))
 return out
def trim(c,o,curve,keep_inside):
 if not o or o.type not in {'MESH','SURFACE'} or o.library or o.override_library:raise ValueError('Choose a local mesh or surface and a projection curve')
 origin,u,v,polygon=polygon_frame(curve);dg=c.evaluated_depsgraph_get();data=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
 vertices=[];faces=[];uvs=[];materials=[];smooth=[]
 try:
  data.calc_loop_triangles();uv=data.uv_layers.active
  for tri in data.loop_triangles:
   poly=[(o.matrix_world@data.vertices[vi].co,Vector(uv.data[li].uv) if uv else Vector((0,0))) for vi,li in zip(tri.vertices,tri.loops)];pieces=[]
   for a,b in zip(polygon,polygon[1:]+polygon[:1]):
    if not keep_inside:
     outside=clip(poly,a,b,origin,u,v,False)
     if len(outside)>=3:pieces.append(outside)
    poly=clip(poly,a,b,origin,u,v,True)
    if len(poly)<3:break
   if keep_inside and len(poly)>=3:pieces=[poly]
   for piece in pieces:
    unique=[]
    for p in piece:
     if not unique or (p[0]-unique[-1][0]).length>1e-8:unique.append(p)
    if len(unique)>1 and (unique[0][0]-unique[-1][0]).length<1e-8:unique.pop()
    piece=unique
    if len(piece)<3:continue
    if sum((piece[i][0]-piece[0][0]).cross(piece[i+1][0]-piece[0][0]).length for i in range(1,len(piece)-1))<1e-9:continue
    start=len(vertices);vertices.extend(p for p,_ in piece);faces.append(tuple(range(start,start+len(piece))));uvs.extend(tuple(tex) for _,tex in piece);materials.append(data.polygons[tri.polygon_index].material_index);smooth.append(data.polygons[tri.polygon_index].use_smooth)
  if not faces:raise ValueError('The projected boundary removes the entire evaluated surface')
  mesh=bpy.data.meshes.new(o.name+' Trimmed');mesh.from_pydata(vertices,[],faces);layer=mesh.uv_layers.new(name=uv.name if uv else 'UVMap')
  for loop,tex in zip(layer.data,uvs):loop.uv=tex
  result=bpy.data.objects.new(o.name+' Trimmed',mesh);c.collection.objects.link(result);copy_materials(o,result)
  for poly,mat,s in zip(mesh.polygons,materials,smooth):poly.material_index=mat;poly.use_smooth=s
  result['ox_trim_source']=o;result['ox_trim_curve']=curve;result['ox_trim_restore_render']=o.hide_render;result['ox_trim_restore_hide']=o.hide_get();o.hide_set(True);o.hide_render=True
  for x in c.selected_objects:x.select_set(False)
  result.select_set(True);c.view_layer.objects.active=result;return result
 finally:bpy.data.meshes.remove(data)
def delete_trim(c,o):
 source=o.get('ox_trim_source') if o else None
 if not source or source.name not in c.scene.objects:raise ValueError('Select a trimmed output with its retained source')
 source.hide_render=o['ox_trim_restore_render'];source.hide_set(o['ox_trim_restore_hide']);mesh=o.data;bpy.data.objects.remove(o,do_unlink=True)
 if not mesh.users:bpy.data.meshes.remove(mesh)
 source.select_set(True);c.view_layer.objects.active=source;return source
def clean(c,o,distance):
 if not o or o.type not in {'SURFACE','MESH'} or o.library or o.override_library:raise ValueError('Choose a local surface or mesh')
 if not math.isfinite(distance) or distance<=0:raise ValueError('Use a positive finite merge tolerance')
 dg=c.evaluated_depsgraph_get();mesh=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg);bm=bmesh.new()
 try:
  bm.from_mesh(mesh);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=distance);bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=distance);bm.to_mesh(mesh)
 finally:bm.free()
 result=bpy.data.objects.new(o.name+' Clean',mesh);c.collection.objects.link(result);result.matrix_world=o.matrix_world;result['openxsi_surface_source']=o;result['ox_source_render']=o.hide_render;o.hide_set(True);o.hide_render=True
 for x in c.selected_objects:x.select_set(False)
 result.select_set(True);c.view_layer.objects.active=result;return result
class Surface(bpy.types.Operator):
 bl_idname='openxsi.surface_finish';bl_label='Surface Operation';bl_options={'REGISTER','UNDO'}
 action:bpy.props.EnumProperty(items=[(k,v,'') for k,v in [('CLEAN','Clean'),('SNIP','Snip'),('EXTEND','Extend to Curve'),('TRIM','Trim by Projection'),('DELETE','Delete Trim')]])
 curve:bpy.props.StringProperty(name='Curve')
 axis:bpy.props.EnumProperty(items=[('U','U',''),('V','V','')])
 parameter:bpy.props.FloatProperty(name='Cut parameter',default=.5,min=.001,max=.999)
 edge:bpy.props.EnumProperty(items=[(v,v,'') for v in ['U0','U1','V0','V1']],default='U1')
 tolerance:bpy.props.FloatProperty(name='Merge tolerance',default=.0001,min=.000001)
 inside:bpy.props.BoolProperty(name='Is Boundary - keep interior',default=False)
 def invoke(self,c,e):return self.execute(c) if self.action=='DELETE' else __import__('generic_ppg').open_operator_ppg(c,self,width=470)
 def draw(self,c):
  if self.action=='CLEAN':self.layout.prop(self,'tolerance');self.layout.label(text='Creates a cleaned polygon copy; the original surface is retained.')
  elif self.action=='SNIP':self.layout.prop(self,'axis');self.layout.prop(self,'parameter');self.layout.label(text='Open unit-weight cubic 4 by 4 patches.')
  elif self.action=='EXTEND':self.layout.prop_search(self,'curve',c.scene,'objects');self.layout.prop(self,'edge');self.layout.label(text='Open cubic boundary and target curve required.')
  elif self.action=='TRIM':self.layout.prop_search(self,'curve',c.scene,'objects');self.layout.prop(self,'inside');self.layout.label(text='Convex planar curve; polygon output with retained source and UVs.')
 def execute(self,c):
  try:
   o=c.object
   if c.mode!='OBJECT':raise ValueError('Use Object mode')
   if self.action=='CLEAN':clean(c,o,self.tolerance)
   elif self.action=='SNIP':snip(c,o,self.axis,self.parameter)
   elif self.action=='EXTEND':extend(c,o,c.scene.objects.get(self.curve),self.edge)
   elif self.action=='TRIM':trim(c,o,c.scene.objects.get(self.curve),self.inside)
   else:delete_trim(c,o)
  except (ValueError,RuntimeError) as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
  return {'FINISHED'}
MAP={'Clean':'CLEAN','Extend to Curve':'EXTEND','Snip':'SNIP','Trim by Projection':'TRIM','Delete Trim':'DELETE'}
def register():
 bpy.utils.register_class(Surface);m=__import__('menu_system')
 for label,action in MAP.items():
  path='Model/Modify/Surf. Mesh/'+label;m.COMMANDS[path]=(Surface.bl_idname,{'action':action});m.NOTES[path]='Bounded cubic patch or polygon-copy operation; rational/general NURBS trimming and native history are not reproduced.'
def unregister():
 for label in MAP:__import__('menu_system').COMMANDS.pop('Model/Modify/Surf. Mesh/'+label,None)
 bpy.utils.unregister_class(Surface)
