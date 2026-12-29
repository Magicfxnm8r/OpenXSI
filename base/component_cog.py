"""COG off: Local selected islands; other component modes use object origin."""
import bmesh
from mathutils import Vector,Matrix

def needed(c):
    o=c.active_object
    return bool(o and o.type=='MESH' and o.mode=='EDIT' and c.scene.tool_settings.transform_pivot_point=='INDIVIDUAL_ORIGINS')

def islands(bm,selected):
    graph={i:set() for i in selected}
    for edge in bm.edges:
        if 'VERT' not in bm.select_mode and not edge.select:continue
        a,b=(v.index for v in edge.verts)
        if not edge.hide and a in graph and b in graph:graph[a].add(b);graph[b].add(a)
    result=[];remaining=set(selected)
    while remaining:
        group={remaining.pop()};pending=list(group)
        while pending:
            for i in graph[pending.pop()]&remaining:remaining.remove(i);group.add(i);pending.append(i)
        result.append(group)
    return result

def active_frame(c):
    obj=c.active_object
    if not obj or obj.type!='MESH' or obj.mode!='EDIT':return None
    bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table();bm.verts.index_update()
    selected={v.index for v in bm.verts if v.select and not v.hide}
    groups=islands(bm,selected)
    if not groups:return None
    face=bm.faces.active
    seed=face.verts[0].index if face and face.select and not face.hide else min(selected)
    group=next((g for g in groups if seed in g),groups[0])
    pivot=sum((obj.matrix_world@bm.verts[i].co for i in group),Vector())/len(group)
    return pivot,__import__('coordinates').component_basis(c,group)

def frames(c,records):
    import coordinates as co
    local=co.orientation_kind(c)=='LOCAL';result=[]
    for record in records:
        obj,points,weights,selected=record
        if not selected:continue
        bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table();bm.verts.index_update()
        groups=islands(bm,selected) if local else [selected]
        # Nearest selected island owns each influenced vertex, avoiding overlapping writes.
        from mathutils.kdtree import KDTree
        tree=KDTree(len(selected))
        for j,group in enumerate(groups):
            for k in group:tree.insert(points[k],j)
        tree.balance();owners=[tree.find(point)[1] for point in points]
        previous=c.view_layer.objects.active
        try:
            c.view_layer.objects.active=obj
            for j,group in enumerate(groups):
                pivot=sum((points[k] for k in group),Vector())/len(group) if local else obj.matrix_world.translation.copy()
                axes=co.component_basis(c,group) if local else co.basis(c)
                if axes is None:axes=obj.matrix_world.to_3x3().normalized()@co.C
                scoped=(obj,points,[w if owners[i]==j else 0. for i,w in enumerate(weights)],group)
                result.append((scoped,pivot,axes))
        finally:c.view_layer.objects.active=previous
    return result

def matrix(tool,pivot,axes,mask,amount):
    active=[axes.col[i] for i in range(3) if mask[i]]
    if tool=='TRANSLATE':return Matrix.Translation(axes@amount)
    if tool=='ROTATE':
        if isinstance(amount,tuple):angle,relative_axis=amount;axis=axes@relative_axis
        else:angle=amount;axis=active[0] if len(active)==1 else axes.col[1]
        value=Matrix.Rotation(angle,4,axis)
    else:
        value=Matrix.Identity(3)
        for v in active:
            for i in range(3):
                for j in range(3):value[i][j]+=(amount-1)*v[i]*v[j]
        value=value.to_4x4()
    return Matrix.Translation(pivot)@value@Matrix.Translation(-pivot)

def apply(frames,tool,mask,amount):
    from proportional_transform import apply as deform
    for record,pivot,axes in frames:deform([record],matrix(tool,pivot,axes,mask,amount))
