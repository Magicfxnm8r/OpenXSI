"""Read-only live blue-to-red influence preview for mesh proportional editing."""
import math,heapq
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
import layout_state
HANDLE=None

def influence_color(weight,selected=False):
    # Selected points are red, per Steve's corrected reference.
    if selected:return (1.,.015,.015,1.)
    weight=max(0.,min(1.,weight))
    return (weight,.015,1.-weight,1.)

def refresh():
    if not bpy.app.background:
        for window in bpy.context.window_manager.windows:
            if window.scene.tool_settings.use_proportional_edit:
                for area in window.screen.areas:
                    if area.type=='VIEW_3D':area.tag_redraw()
    return .1

def falloff(distance,radius,kind):
    if radius<=0 or distance>=radius:return 0.0
    t=max(0.,1-distance/radius)
    if kind=='SMOOTH':return t*t*(3-2*t)
    if kind=='SPHERE':return math.sqrt(max(0.,2*t-t*t))
    if kind=='ROOT':return math.sqrt(t)
    if kind=='INVERSE_SQUARE':return t*(2-t)
    if kind=='SHARP':return t*t
    if kind=='CONSTANT':return 1.
    return t  # Random is shown as its linear envelope, not a false exact seed.

def weights(points,selected,radius,kind,edges=(),connected=False,normal=None,profile=None):
    if not selected:return [0.]*len(points)
    distances=[math.inf]*len(points)
    if connected:
        graph=[[] for _ in points]
        for a,b in edges:
            length=(points[a]-points[b]).length
            graph[a].append((b,length));graph[b].append((a,length))
        queue=[]
        for i in selected:distances[i]=0.;heapq.heappush(queue,(0.,i))
        while queue:
            distance,i=heapq.heappop(queue)
            if distance!=distances[i] or distance>radius:continue
            for j,length in graph[i]:
                candidate=distance+length
                if candidate<distances[j]:distances[j]=candidate;heapq.heappush(queue,(candidate,j))
    else:
        positions=[p-normal*p.dot(normal) for p in points] if normal is not None else points
        tree=KDTree(len(selected))
        for i in selected:tree.insert(positions[i],i)
        tree.balance()
        distances=[tree.find(p)[2] for p in positions]
    return [1. if i in selected else (profile or falloff)(distance,radius,kind) for i,distance in enumerate(distances)]

def visible(context):
    obj=context.active_object
    return bool(context.area and context.area.type=='VIEW_3D' and not context.screen.get('openxsi_proportional_window') and not layout_state.is_toolbar(context.area) and not __import__('xsi_explorer').state(context.area) and context.scene.tool_settings.use_proportional_edit and obj and obj.type=='MESH' and obj.mode=='EDIT')

def draw():
    context=bpy.context
    if not visible(context):return
    ts=context.scene.tool_settings;obj=context.active_object
    import bmesh,gpu
    from gpu_extras.batch import batch_for_shader
    bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table();bm.verts.index_update()
    vertices=list(bm.verts)
    points=[obj.matrix_world @ v.co for v in vertices]
    selected={i for i,v in enumerate(vertices) if v.select and not v.hide}
    normal=context.region_data.view_rotation @ Vector((0,0,1)) if ts.use_proportional_projected and not ts.use_proportional_connected else None
    influence=weights(points,selected,ts.proportional_size,ts.proportional_edit_falloff,
        [(e.verts[0].index,e.verts[1].index) for e in bm.edges if not e.hide],ts.use_proportional_connected,normal,__import__('proportional_profile').sampler(context.scene))
    influence=__import__('proportional_transform').FROZEN.get(obj.data.as_pointer(),influence)
    positions=[];colors=[]
    for i,weight in enumerate(influence):
        if vertices[i].hide:continue
        positions.append(points[i]);colors.append(influence_color(weight,i in selected))
    if not positions:return
    shader=gpu.shader.from_builtin('SMOOTH_COLOR')
    depth=gpu.state.depth_test_get();blend=gpu.state.blend_get()
    try:
        gpu.state.depth_test_set('NONE' if context.space_data.shading.type=='WIREFRAME' else 'LESS_EQUAL')
        gpu.state.blend_set('ALPHA');gpu.state.point_size_set(5*(context.preferences.system.ui_scale or 1))
        shader.bind();batch_for_shader(shader,'POINTS',{'pos':positions,'color':colors}).draw(shader)
    finally:
        gpu.state.point_size_set(1);gpu.state.depth_test_set(depth);gpu.state.blend_set(blend)

def register():
    global HANDLE
    if not bpy.app.background:
        HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW')
        if not bpy.app.timers.is_registered(refresh):bpy.app.timers.register(refresh,persistent=True)

def unregister():
    global HANDLE
    if HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
    if bpy.app.timers.is_registered(refresh):bpy.app.timers.unregister(refresh)
