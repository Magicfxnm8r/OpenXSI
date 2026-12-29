"""The original OpenXSI curved-arrow geometry, drawn through Blender's GPU API."""
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

ARROW = [(3,16),(3,6),(7,9),(10,5),(15,3),(21,3),(26,7),(29,13),
         (23,15),(21,11),(18,9),(15,9),(12,11),(11,13),(15,16)]

def polygons(x, y, scale=1.):
    return [[(x+(px-16)*scale, y+(16-py)*scale) for px,py in points]
            for points in [ARROW, [(31-px,31-py) for px,py in ARROW]]]

def draw(x, y, scale=1.):
    import gpu
    from gpu_extras.batch import batch_for_shader
    fill = gpu.shader.from_builtin('UNIFORM_COLOR')
    outline = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    for points in polygons(x, y, scale):
        polygon = [Vector((px,py,0)) for px,py in points]
        triangles = tessellate_polygon([polygon])
        verts = [tuple(polygon[v] if isinstance(v,int) else v) for tri in triangles for v in tri]
        fill.bind(); fill.uniform_float('color',(1,1,1,1))
        batch_for_shader(fill,'TRIS',{'pos':verts}).draw(fill)
        outline.bind()
        outline.uniform_float('viewportSize',gpu.state.viewport_get()[2:])
        outline.uniform_float('lineWidth',max(1.5,1.5*scale))
        outline.uniform_float('color',(0,0,0,1))
        batch_for_shader(outline,'LINE_STRIP',{'pos':points+[points[0]]}).draw(outline)
