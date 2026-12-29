"""Bounded surface construction counterparts; see MODELING-0.235.md."""
import bpy,bmesh,math
from mathutils import Vector

def available(r,c):
    from modeling_completion import profiles,meshes
    if c.mode!='OBJECT':return False
    if r['action']=='FOUR':
        selected=profiles(c)
        return len(selected)==len(c.selected_objects)==4 and c.object in selected and all(not o.data.splines[0].use_cyclic_u for o in selected)
    selected=meshes(c)
    return len(selected)==len(c.selected_objects) and len(selected)>=(2 if r['action']=='BLEND' else 1) and (len(selected)==2 if r['action']=='BLEND' else True)

def evaluated_geometry(c,o):
    e=o.evaluated_get(c.evaluated_depsgraph_get());m=e.to_mesh()
    try:return [o.matrix_world@v.co for v in m.vertices],[tuple(p.vertices) for p in m.polygons]
    finally:e.to_mesh_clear()

def boundary(vertices,faces):
    edges={}
    for f in faces:
        for a,b in zip(f,f[1:]+f[:1]):
            key=tuple(sorted((a,b)));edges[key]=edges.get(key,0)+1
    if any(n>2 for n in edges.values()):raise ValueError('Non-manifold edge detected')
    graph={}
    for (a,b),n in edges.items():
        if n==1:graph.setdefault(a,[]).append(b);graph.setdefault(b,[]).append(a)
    if not graph or any(len(v)!=2 for v in graph.values()):raise ValueError('Each mesh needs exactly one simple closed boundary')
    loop=[min(graph)];previous=None;current=loop[0]
    while True:
        nxt=next(v for v in graph[current] if v!=previous)
        if nxt==loop[0]:break
        if nxt in loop:raise ValueError('Invalid boundary')
        loop.append(nxt);previous,current=current,nxt
    if len(loop)!=len(graph):raise ValueError('Multiple boundary loops are unsupported')
    return loop

def four(c,count):
    from modeling_completion import sample_curve,profiles
    n=max(4,min(count,128));sources=profiles(c);first=c.object
    ordered=[sample_curve(first,n)];remaining=sorted((o for o in sources if o!=first),key=lambda o:o.name)
    scale=max((p-ordered[0][0]).length for o in sources for p in sample_curve(o,4));tol=max(1e-6,scale*1e-5)
    # Endpoint matching avoids dependence on Blender's unordered selection collection.
    while remaining:
        options=[]
        for o in remaining:
            row=sample_curve(o,n)
            for reverse in [False,True]:
                q=row[::-1] if reverse else row
                options.append(((q[0]-ordered[-1][-1]).length,o,q))
        gap,o,row=min(options,key=lambda x:x[0])
        if gap>tol:raise ValueError('Four boundaries must meet at their endpoints')
        ordered.append(row);remaining.remove(o)
    if (ordered[-1][-1]-ordered[0][0]).length>tol:raise ValueError('Four boundaries must form a closed perimeter')
    # Reject collapsed corner spans; do not mutate input geometry.
    corners=[row[0] for row in ordered]
    if any((corners[i]-corners[(i+1)%4]).length<=tol for i in range(4)):raise ValueError('Collapsed patch boundary')
    bottom,right,top,left=ordered[0],ordered[1],ordered[2][::-1],ordered[3][::-1]
    # Tiny mismatches within tolerance are joined at average endpoint positions.
    p00=(bottom[0]+left[0])*.5;p10=(bottom[-1]+right[0])*.5
    p01=(top[0]+left[-1])*.5;p11=(top[-1]+right[-1])*.5
    bottom[0]=left[0]=p00;bottom[-1]=right[0]=p10;top[0]=left[-1]=p01;top[-1]=right[-1]=p11
    vertices=[]
    for j in range(n):
        v=j/(n-1)
        for i in range(n):
            u=i/(n-1)
            bilinear=(1-u)*(1-v)*p00+u*(1-v)*p10+(1-u)*v*p01+u*v*p11
            vertices.append((1-v)*bottom[i]+v*top[i]+(1-u)*left[j]+u*right[j]-bilinear)
    faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(n-1) for i in range(n-1)]
    return vertices,faces

def blend(c,tolerance):
    if tolerance<=0:raise ValueError('Maximum gap must be positive')
    sources=sorted(c.selected_objects,key=lambda o:o.name)
    va,fa=evaluated_geometry(c,sources[0]);vb,fb=evaluated_geometry(c,sources[1])
    a=boundary(va,fa);b=boundary(vb,fb)
    if len(a)!=len(b):raise ValueError('Boundary loops must have matching vertex counts')
    n=len(a)
    if n>512:raise ValueError('Blend supports at most 512 vertices per boundary')
    best=None
    for reverse in [False,True]:
        q=b[::-1] if reverse else b
        for offset in range(n):
            row=q[offset:]+q[:offset];gaps=[(va[x]-vb[y]).length for x,y in zip(a,row)]
            candidate=(sum(x*x for x in gaps),max(gaps),row,min(gaps))
            if best is None or candidate[0]<best[0]:best=candidate
    _,gap,b,minimum=best
    if gap>tolerance:raise ValueError('Boundary gap exceeds maximum; no object was created')
    if minimum<1e-8:raise ValueError('Coincident boundary vertices would create degenerate bridge faces')
    off=len(va);faces=fa+[tuple(i+off for i in f) for f in fb]
    faces += [(a[i],a[(i+1)%n],off+b[(i+1)%n],off+b[i]) for i in range(n)]
    return va+vb,faces

def voxel(c,size):
    if size<=0:raise ValueError('Voxel size must be positive')
    vertices=[];faces=[]
    for source in c.selected_objects:
        v,f=evaluated_geometry(c,source)
        bm=bmesh.new()
        try:
            for p in v:bm.verts.new(p)
            bm.verts.ensure_lookup_table()
            for polygon in f:bm.faces.new([bm.verts[i] for i in polygon])
            if not bm.faces or any(not e.is_manifold for e in bm.edges):raise ValueError('Polygonizer requires closed manifold mesh inputs')
        finally:bm.free()
        offset=len(vertices);vertices+=v;faces.extend(tuple(i+offset for i in p) for p in f)
    extent=[max(p[i] for p in vertices)-min(p[i] for p in vertices) for i in range(3)]
    cells=[math.ceil(x/size)+6 for x in extent]
    if max(cells)>256 or math.prod(cells)>256**3:raise ValueError('Voxel size is too small for the bounded 256-cell grid; increase Distance')
    return vertices,faces

def build(r,c,count=12,distance=2):
    from modeling_completion import new_mesh
    action=r['action']
    if action=='FOUR':v,f=four(c,count)
    elif action=='BLEND':v,f=blend(c,distance)
    else:v,f=voxel(c,distance)
    previous=list(c.selected_objects);active=c.object;o=None
    try:
        o=new_mesh(c,'OpenXSI '+{'FOUR':'Four-Sided','BLEND':'Blend','VOXEL':'Polygonizer'}[action],v,f)
        bm=bmesh.new()
        try:
            bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data)
        finally:bm.free()
        if action=='VOXEL':
            o.data.remesh_voxel_size=distance
            bpy.ops.object.voxel_remesh()
            if not o.data.polygons:raise ValueError('Voxel size produced no surface; use a smaller Distance')
        o['openxsi_counterpart']=action
        __import__('modeling_workbench').record_sources(o,previous)
        return o
    except Exception:
        if o:
            data=o.data;bpy.data.objects.remove(o,do_unlink=True)
            if data.users==0:bpy.data.meshes.remove(data)
        for source in previous:source.select_set(True)
        c.view_layer.objects.active=active
        raise
