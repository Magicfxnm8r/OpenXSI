"""Bounded analytic fillets. No general native NURBS fillet solver is claimed."""
import math,bpy
from mathutils import Vector
from mathutils.geometry import intersect_line_line

def curve_rays(o):
    if o.type!='CURVE' or len(o.data.splines)!=1:raise ValueError('Choose two straight, open single-spline curves')
    s=o.data.splines[0]
    if s.type!='POLY' or s.use_cyclic_u or len(s.points)!=2:raise ValueError('Curve fillet supports two-point open Poly splines')
    return [o.matrix_world@Vector(p.co[:3]) for p in s.points]

def plane(o,tolerance):
    if o.type not in {'MESH','SURFACE'}:raise ValueError('Choose two planar meshes or surfaces')
    ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        points=[o.matrix_world@v.co for v in mesh.vertices]
        if not mesh.polygons:raise ValueError('Surface has no evaluated polygons')
        f=mesh.polygons[0];a,b,c=[points[i] for i in list(f.vertices)[:3]]
        normal=(b-a).cross(c-a).normalized()
        if normal.length<.9 or any(abs((p-a).dot(normal))>tolerance for p in points):raise ValueError('Surface fillet currently requires planar inputs')
        return a,normal,points
    finally:ev.to_mesh_clear()

def arc(p,u,v,radius,segments):
    theta=u.angle(v)
    if theta<1e-5 or abs(math.pi-theta)<1e-5:raise ValueError('Inputs must meet at a nonzero angle')
    distance=radius/math.tan(theta/2)
    center=p+(u+v).normalized()*(radius/math.sin(theta/2))
    x=p+u*distance-center;y=p+v*distance-center
    axis=x.cross(y).normalized();angle=x.angle(y)
    from mathutils import Quaternion
    return [center+Quaternion(axis,angle*i/segments)@x for i in range(segments+1)],distance

class Fillet(bpy.types.Operator):
    bl_idname='openxsi.create_fillet';bl_label='Fillet Intersection';bl_options={'REGISTER','UNDO'}
    surface:bpy.props.BoolProperty(default=False,options={'HIDDEN'})
    radius:bpy.props.FloatProperty(name='Radius',default=.2,min=.00001)
    tolerance:bpy.props.FloatProperty(name='Tolerance',default=.0001,min=.000001)
    segments:bpy.props.IntProperty(name='Arc Segments',default=12,min=2,max=128)
    flip_first:bpy.props.BoolProperty(name='Reverse First Side')
    flip_second:bpy.props.BoolProperty(name='Reverse Second Side')
    @classmethod
    def poll(cls,c):return c.mode=='OBJECT'
    def invoke(self,c,e):return c.window_manager.invoke_props_dialog(self,width=390)
    def draw(self,c):
        for prop in ['radius','tolerance','segments','flip_first','flip_second']:self.layout.prop(self,prop)
        self.layout.label(text='Planar surfaces only' if self.surface else 'Two straight two-point Poly curves only')
        self.layout.label(text='Creates independent geometry; sources are retained')
    def execute(self,c):
        selected=list(c.selected_objects)
        if c.mode!='OBJECT' or len(selected)!=2:self.report({'WARNING'},'Select exactly two inputs in Object mode');return {'CANCELLED'}
        a=c.active_object if c.active_object in selected else selected[0];b=next(o for o in selected if o!=a)
        try:
            if self.surface:
                pa,na,points_a=plane(a,self.tolerance);pb,nb,points_b=plane(b,self.tolerance)
                direction=na.cross(nb)
                if direction.length<1e-6:raise ValueError('Planes must intersect')
                # Solve n1.x=d1,n2.x=d2, with x perpendicular to intersection.
                direction.normalize();cross=na.cross(nb);den=cross.length_squared
                p=(na.dot(pa)*nb.cross(cross)+nb.dot(pb)*cross.cross(na))/den
                u=direction.cross(na).normalized();v=direction.cross(nb).normalized()
                if self.flip_first:u=-u
                if self.flip_second:v=-v
                coords,dist=arc(p,u,v,self.radius,self.segments)
                low=max(min((q-p).dot(direction) for q in points_a),min((q-p).dot(direction) for q in points_b))
                high=min(max((q-p).dot(direction) for q in points_a),max((q-p).dot(direction) for q in points_b))
                if high-low<=self.tolerance:raise ValueError('Inputs have no overlapping span along their intersection')
                for points,ray in [(points_a,u),(points_b,v)]:
                    if min((q-p).dot(ray) for q in points)>self.tolerance or max((q-p).dot(ray) for q in points)<dist-self.tolerance:raise ValueError('Radius exceeds the selected surface side')
                vertices=[q+direction*t for t in (low,high) for q in coords];n=len(coords)
                faces=[(i,i+1,i+1+n,i+n) for i in range(n-1)]
            else:
                aa=curve_rays(a);bb=curve_rays(b);hit=intersect_line_line(*aa,*bb)
                if hit is None or (hit[0]-hit[1]).length>self.tolerance:raise ValueError('Curve lines must intersect in one plane')
                p=(hit[0]+hit[1])/2
                # Native input directions determine the chosen corner; explicit reversals expose it.
                u=(aa[0 if self.flip_first else 1]-p);v=(bb[0 if self.flip_second else 1]-p)
                la=u.length;lb=v.length
                if min(la,lb)<self.tolerance:raise ValueError('Choose an endpoint away from the intersection')
                coords,dist=arc(p,u.normalized(),v.normalized(),self.radius,self.segments)
                if dist>min(la,lb)+self.tolerance:raise ValueError('Radius exceeds the curve lengths on the chosen sides')
        except ValueError as error:self.report({'WARNING'},str(error));return {'CANCELLED'}
        if self.surface:
            data=bpy.data.meshes.new('Fillet Surface');data.from_pydata(vertices,[],faces);data.update()
        else:
            data=bpy.data.curves.new('Fillet Curve','CURVE');data.dimensions='3D';s=data.splines.new('POLY');s.points.add(len(coords)-1)
            for point,co in zip(s.points,coords):point.co=(*co,1)
        result=bpy.data.objects.new(data.name,data);c.collection.objects.link(result)
        for o in selected:o.select_set(False)
        result.select_set(True);c.view_layer.objects.active=result
        result['openxsi_fillet_scope']='planar analytic sampled fillet; independent result'
        return {'FINISHED'}

def register():bpy.utils.register_class(Fillet)
def unregister():bpy.utils.unregister_class(Fillet)
