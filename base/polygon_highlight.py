"""Transparent selected-polygon fill without opaque wireframe surfaces."""
import bpy,bmesh
from mathutils.geometry import tessellate_polygon
HANDLE=None
COLOR=(1.,0.,0.,.24)

def triangles(c):
    result=[]
    for obj in __import__('front_selection').meshes(c):
        bm=bmesh.from_edit_mesh(obj.data)
        for face in bm.faces:
            if face.select and not face.hide:
                polygon=[obj.matrix_world@v.co for v in face.verts]
                result.extend(polygon[index] for tri in tessellate_polygon([polygon]) for index in tri)
    return result

def draw():
    c=bpy.context
    if not __import__('front_selection').active(c):return
    coords=triangles(c)
    if not coords:return
    import gpu
    from gpu_extras.batch import batch_for_shader
    depth=gpu.state.depth_test_get();blend=gpu.state.blend_get()
    try:
        gpu.state.depth_test_set('NONE');gpu.state.blend_set('ALPHA')
        shader=gpu.shader.from_builtin('UNIFORM_COLOR');shader.bind();shader.uniform_float('color',COLOR)
        batch_for_shader(shader,'TRIS',{'pos':coords}).draw(shader)
    finally:gpu.state.depth_test_set(depth);gpu.state.blend_set(blend)

def register():
    global HANDLE
    if not bpy.app.background:HANDLE=bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW')

def unregister():
    global HANDLE
    if HANDLE is not None:bpy.types.SpaceView3D.draw_handler_remove(HANDLE,'WINDOW');HANDLE=None
