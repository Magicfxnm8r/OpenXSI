"""Exact tensor-product isoparametric curves for Blender's uniform NURBS surfaces."""
import bpy,math
from mathutils import Vector
MAPPINGS={'Model/Create/Curve/Extract from Surface':('openxsi.extract_surface_curve',{})}
BUSY=False;CACHE={};ERRORS={}
def changed(self,c):self.id_data.update_tag()
class Link(bpy.types.PropertyGroup):
 source:bpy.props.PointerProperty(type=bpy.types.Object,update=changed)
 patch:bpy.props.IntProperty(default=0,min=0,update=changed)
 axis:bpy.props.EnumProperty(items=[(k,k,'') for k in ['U','V','BOUNDARY','U_KNOTS','V_KNOTS']],update=changed)
 parameter:bpy.props.FloatProperty(default=.5,min=0,max=1,update=changed)
 enabled:bpy.props.BoolProperty(default=True,update=changed)

def knot_info(n,order,endpoint,cyclic):
 degree=order-1
 if order<2 or n<order:raise ValueError('Invalid surface order')
 if cyclic:
  count=n+degree;knots=list(range(count+order));return knots,degree,n+degree,count
 if endpoint:
  end=n-order+1;return [0]*order+list(range(1,end))+[end]*order,0,end,n
 return list(range(n+order)),degree,n,n

def basis(n,order,endpoint,cyclic,parameter):
 knots,start,end,count=knot_info(n,order,endpoint,cyclic);t=start+(end-start)*max(0,min(1,parameter));t=min(t,end-1e-10)
 values=[1. if knots[i]<=t<knots[i+1] else 0. for i in range(len(knots)-1)]
 for degree in range(1,order):
  values=[((t-knots[i])/(knots[i+degree]-knots[i])*values[i] if knots[i+degree]>knots[i] else 0)+((knots[i+degree+1]-t)/(knots[i+degree+1]-knots[i+1])*values[i+1] if knots[i+degree+1]>knots[i+1] else 0) for i in range(len(values)-1)]
 result=[0.]*n
 for i,value in enumerate(values[:count]):result[i%n]+=value
 return result

def controls(surface,axis,parameter):
 if surface.type!='NURBS' or surface.point_count_v<2:raise ValueError('Select a NURBS surface patch')
 if surface.use_bezier_u or surface.use_bezier_v:raise ValueError('Bezier-knot surfaces are not supported by this extractor')
 nu,nv=surface.point_count_u,surface.point_count_v
 fixed='v' if axis=='U' else 'u';n=nv if axis=='U' else nu
 weights=basis(n,getattr(surface,'order_'+fixed),getattr(surface,'use_endpoint_'+fixed),getattr(surface,'use_cyclic_'+fixed),parameter)
 result=[]
 for i in range(nu if axis=='U' else nv):
  point=Vector((0,0,0));weight=0
  for j,b in enumerate(weights):
   v=surface.points[j*nu+i if axis=='U' else i*nu+j].co;point+=Vector(v[:3])*v.w*b;weight+=v.w*b
  if abs(weight)<1e-12:raise ValueError('Surface has zero rational weight')
  result.append((*tuple(point/weight),weight))
 return result

def rebuild(obj):
 link=obj.openxsi_surface_extract;source=link.source
 if not source or not link.enabled:return
 if source.type!='SURFACE' or link.patch>=len(source.data.splines):raise ValueError('Source surface patch was removed')
 patch=source.data.splines[link.patch];signature=(tuple(tuple(p.co) for p in patch.points),patch.order_u,patch.order_v,patch.use_endpoint_u,patch.use_endpoint_v,patch.use_cyclic_u,patch.use_cyclic_v,link.axis,link.parameter,link.patch)
 if CACHE.get(obj.as_pointer())==signature:return
 requests=[]
 if link.axis=='BOUNDARY':
  if not patch.use_cyclic_v:requests.extend([('U',0),('U',1)])
  if not patch.use_cyclic_u:requests.extend([('V',0),('V',1)])
 elif link.axis.endswith('_KNOTS'):
  axis=link.axis[0];fixed='v' if axis=='U' else 'u';knots,start,end,_count=knot_info(getattr(patch,'point_count_'+fixed),getattr(patch,'order_'+fixed),getattr(patch,'use_endpoint_'+fixed),getattr(patch,'use_cyclic_'+fixed));requests=[(axis,(k-start)/(end-start)) for k in sorted(set(knots)) if start<=k<=end]
 else:requests=[(link.axis,link.parameter)]
 if not requests:raise ValueError('Closed surface has no boundary curves')
 pending=[(axis,controls(patch,axis,t)) for axis,t in requests]
 obj.data.splines.clear()
 for axis,points in pending:
  spline=obj.data.splines.new('NURBS');spline.points.add(len(points)-1)
  for p,value in zip(spline.points,points):p.co=value
  suffix=axis.lower();spline.order_u=getattr(patch,'order_'+suffix);spline.use_endpoint_u=getattr(patch,'use_endpoint_'+suffix);spline.use_cyclic_u=getattr(patch,'use_cyclic_'+suffix)
 CACHE[obj.as_pointer()]=signature

class Extract(bpy.types.Operator):
 bl_idname='openxsi.extract_surface_curve';bl_label='Extract from Surface';bl_options={'REGISTER','UNDO'}
 axis:bpy.props.EnumProperty(items=[('U','U Isoline',''),('V','V Isoline',''),('BOUNDARY','Boundary Curves',''),('U_KNOTS','U Knot Curves',''),('V_KNOTS','V Knot Curves','')],default='U')
 parameter:bpy.props.FloatProperty(default=.5,min=0,max=1,name='Parameter')
 patch:bpy.props.IntProperty(default=0,min=0,name='Surface Patch')
 live:bpy.props.BoolProperty(default=True,name='Keep Surface Connection')
 @classmethod
 def poll(cls,c):return c.mode=='OBJECT' and c.active_object is not None and c.active_object.type=='SURFACE'
 def invoke(self,c,event):return c.window_manager.invoke_props_dialog(self,width=340)
 def draw(self,c):
  for p in ['axis','parameter','patch','live']:self.layout.prop(self,p)
 def execute(self,c):
  source=c.active_object;curve=bpy.data.curves.new('ExtractedCurve','CURVE');curve.dimensions='3D';obj=bpy.data.objects.new('ExtractedCurve',curve);c.collection.objects.link(obj);obj.parent=source;link=obj.openxsi_surface_extract;link.source=source;link.axis=self.axis;link.patch=self.patch;link.parameter=self.parameter
  try:rebuild(obj)
  except ValueError as ex:bpy.data.objects.remove(obj,do_unlink=True);bpy.data.curves.remove(curve);self.report({'WARNING'},str(ex));return {'CANCELLED'}
  link.enabled=self.live
  for old in c.selected_objects:old.select_set(False)
  obj.select_set(True);c.view_layer.objects.active=obj;return {'FINISHED'}
@bpy.app.handlers.persistent
def sync(*_):
 global BUSY
 if BUSY:return
 BUSY=True
 try:
  for obj in bpy.data.objects:
   if obj.type=='CURVE' and obj.openxsi_surface_extract.source:
    try:rebuild(obj);ERRORS.pop(obj.name,None)
    except (ValueError,RuntimeError,ReferenceError) as ex:ERRORS[obj.name]=str(ex)
 finally:BUSY=False

class Panel(bpy.types.Panel):
 bl_label='Extracted Curve Connection';bl_idname='OPENXSI_PT_surface_extract';bl_space_type='VIEW_3D';bl_region_type='UI';bl_category='OpenXSI'
 @classmethod
 def poll(cls,c):return c.active_object and c.active_object.type=='CURVE' and c.active_object.openxsi_surface_extract.source
 def draw(self,c):
  link=c.active_object.openxsi_surface_extract;l=self.layout
  for name in ['source','enabled','patch','axis','parameter']:l.prop(link,name)
  if c.active_object.name in ERRORS:l.label(text=ERRORS[c.active_object.name],icon='ERROR')

def register():
 for cls in [Link,Extract,Panel]:bpy.utils.register_class(cls)
 bpy.types.Object.openxsi_surface_extract=bpy.props.PointerProperty(type=Link)
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:h.append(sync)
def unregister():
 for h in [bpy.app.handlers.depsgraph_update_post,bpy.app.handlers.frame_change_post,bpy.app.handlers.load_post]:
  if sync in h:h.remove(sync)
 del bpy.types.Object.openxsi_surface_extract
 for cls in [Panel,Extract,Link]:bpy.utils.unregister_class(cls)
 CACHE.clear()
