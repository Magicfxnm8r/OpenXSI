"""Authentic Softimage Apple-shaped material preview icon renderer (raytraced Cycles + 360° Softimage studio grid dome)."""
import math
import tempfile
from pathlib import Path

import bpy
import bmesh
import gpu

APPLE_CACHE = {}   # mat_ptr -> (rev_key, width, height, gpu_texture)
_RENDERING = False


def _material_rev_key(mat):
    nt = mat.node_tree if mat.use_nodes else None
    if not nt:
        return (mat.as_pointer(), tuple(round(c, 3) for c in mat.diffuse_color))
    sig = []
    for n in nt.nodes:
        im_k = n.image.name if (n.type == 'TEX_IMAGE' and n.image) else ''
        vals = []
        for inp in n.inputs:
            if not inp.is_linked and hasattr(inp, 'default_value'):
                dv = inp.default_value
                if isinstance(dv, (int, float)):
                    vals.append(round(float(dv), 3))
                elif hasattr(dv, '__len__'):
                    vals.append(tuple(round(float(x), 3) for x in dv[:3]))
        sig.append((n.name, n.type, im_k, tuple(vals)))
    links = tuple(sorted((l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in nt.links))
    return (mat.as_pointer(), hash((tuple(sig), links)))


def _build_apple_mesh(name='_OpenXSI_ApplePreviewMesh'):
    """Create the iconic Softimage dimpled-apple shaderball mesh with clean spherical UVs."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    uv_layer = bm.loops.layers.uv.new('Texture_Projection')
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        r_xy = math.hypot(x, y)
        theta = math.atan2(r_xy, z)
        dimple = 0.42 * math.exp(-((theta / 0.52) ** 2))
        bottom_dimple = 0.14 * math.exp(-(((math.pi - theta) / 0.45) ** 2))
        shoulder = 1.0 + 0.08 * math.sin(theta * 1.4) - 0.06 * max(0.0, -z)
        scale_r = max(0.25, shoulder - dimple - bottom_dimple)
        v.co.x = x * scale_r
        v.co.y = y * scale_r
        v.co.z = z * (scale_r * 0.94) - (0.32 * math.exp(-((theta / 0.46) ** 2)))
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co
            u = 0.5 + math.atan2(co.y, co.x) / (2.0 * math.pi)
            v_coord = 0.5 + math.asin(max(-1.0, min(1.0, co.z / max(1e-5, co.length)))) / math.pi
            loop[uv_layer].uv = (u, v_coord)
    bm.to_mesh(me)
    bm.free()
    if 'UVMap' not in me.uv_layers:
        uv2 = me.uv_layers.new(name='UVMap')
        src_uv = me.uv_layers['Texture_Projection']
        for i in range(len(uv2.data)):
            uv2.data[i].uv = src_uv.data[i].uv
    return me


def _build_studio_dome_material():
    """Softimage 360-degree curved gridded studio dome (reflects & refracts crisply on chrome & glass)."""
    mat = bpy.data.materials.new('_OpenXSI_AppleBackdropMat')
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs['Vector'])

    def uv_grid_line(sock, freq, thickness):
        sc = nt.nodes.new('ShaderNodeMath')
        sc.operation = 'MULTIPLY'
        sc.inputs[1].default_value = freq
        nt.links.new(sock, sc.inputs[0])
        fr = nt.nodes.new('ShaderNodeMath')
        fr.operation = 'FRACT'
        nt.links.new(sc.outputs[0], fr.inputs[0])
        d0 = nt.nodes.new('ShaderNodeMath')
        d0.operation = 'SUBTRACT'
        d0.inputs[0].default_value = 1.0
        nt.links.new(fr.outputs[0], d0.inputs[1])
        mn = nt.nodes.new('ShaderNodeMath')
        mn.operation = 'MINIMUM'
        nt.links.new(fr.outputs[0], mn.inputs[0])
        nt.links.new(d0.outputs[0], mn.inputs[1])
        ln = nt.nodes.new('ShaderNodeMath')
        ln.operation = 'LESS_THAN'
        ln.inputs[1].default_value = thickness
        nt.links.new(mn.outputs[0], ln.inputs[0])
        return ln.outputs[0]

    lu = uv_grid_line(sep.outputs['X'], 18.0, 0.042)
    lv = uv_grid_line(sep.outputs['Y'], 10.0, 0.042)
    mx = nt.nodes.new('ShaderNodeMath')
    mx.operation = 'MAXIMUM'
    nt.links.new(lu, mx.inputs[0])
    nt.links.new(lv, mx.inputs[1])

    mix_c = nt.nodes.new('ShaderNodeMix')
    mix_c.data_type = 'RGBA'
    # Authentic Softimage studio light-gray background with crisp medium-dark curved grid lines
    mix_c.inputs['A'].default_value = (0.87, 0.87, 0.86, 1.0)
    mix_c.inputs['B'].default_value = (0.26, 0.27, 0.28, 1.0)
    nt.links.new(mx.outputs[0], mix_c.inputs['Factor'])
    nt.links.new(mix_c.outputs['Result'], em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.0
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return mat


def _build_studio_dome_mesh():
    """Closed 360-degree UV sphere enclosing the apple so chrome & glass reflect/refract the grid from every direction."""
    me = bpy.data.meshes.new('_OpenXSI_AppleStudioDome')
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=5.2)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co
            u = 0.5 + math.atan2(co.y, co.x) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, co.z / max(1e-5, co.length)))) / math.pi
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()
    return me


def render_apple_previews(materials_list, size=112):
    """Render one or more materials as Softimage Apple icons using raytraced Cycles + 360° curved studio grid."""
    global _RENDERING
    if _RENDERING or not materials_list:
        return {}
    _RENDERING = True
    results = {}
    prefs_view = bpy.context.preferences.view
    prev_disp = prefs_view.render_display_type
    prefs_view.render_display_type = 'NONE'
    tmp_scene = None
    tmp_meshes = []
    tmp_mats = []
    tmp_lights = []
    tmp_cam = None
    tmp_world = None
    tmp_dir = Path(tempfile.mkdtemp(prefix='openxsi_apple_'))
    try:
        tmp_scene = bpy.data.scenes.new('_OpenXSI_ApplePreviewScene')
        tmp_scene.render.engine = 'CYCLES'
        tmp_scene.render.resolution_x = size
        tmp_scene.render.resolution_y = size
        tmp_scene.render.resolution_percentage = 100
        tmp_scene.render.film_transparent = False
        tmp_scene.render.image_settings.file_format = 'PNG'
        tmp_scene.render.image_settings.color_mode = 'RGBA'
        try:
            tmp_scene.view_settings.view_transform = 'Standard'
            tmp_scene.view_settings.look = 'None'
            tmp_scene.view_settings.exposure = 0.0
            tmp_scene.view_settings.gamma = 1.0
        except (TypeError, ValueError):
            pass

        # Fast raytraced Cycles GPU settings (OptiX/CUDA if available, CPU fallback)
        use_gpu = False
        try:
            import render_preview as _rp
            _, gpus = _rp.ensure_cycles_gpu()
            use_gpu = bool(gpus)
        except Exception:
            pass
        cyc = tmp_scene.cycles
        cyc.device = 'GPU' if use_gpu else 'CPU'
        cyc.samples = 20 if use_gpu else 12
        cyc.use_adaptive_sampling = True
        cyc.adaptive_threshold = 0.04
        cyc.use_denoising = True
        try:
            cyc.denoiser = 'OPENIMAGEDENOISE'
        except Exception:
            pass
        cyc.max_bounces = 8
        cyc.diffuse_bounces = 2
        cyc.glossy_bounces = 4
        cyc.transmission_bounces = 8
        cyc.transparent_max_bounces = 8
        cyc.volume_bounces = 0
        cyc.caustics_reflective = False
        cyc.caustics_refractive = False

        # Neutral studio world (dome provides visible & reflection/refraction grid)
        tmp_world = bpy.data.worlds.new('_OpenXSI_AppleWorld')
        tmp_world.use_nodes = True
        wbg = next((n for n in tmp_world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if wbg:
            wbg.inputs['Color'].default_value = (0.92, 0.92, 0.92, 1.0)
            wbg.inputs['Strength'].default_value = 0.35
        tmp_scene.world = tmp_world

        # Apple mesh
        apple_me = _build_apple_mesh()
        tmp_meshes.append(apple_me)
        apple_obj = bpy.data.objects.new('_OpenXSI_AppleObj', apple_me)
        tmp_scene.collection.objects.link(apple_obj)
        apple_obj.location = (0.0, 0.0, 0.0)
        apple_obj.rotation_euler = (math.radians(15.0), 0.0, math.radians(-22.0))

        # 360-degree closed Softimage curved studio grid dome (visible to camera, glossy & transmission; no diffuse washout!)
        dome_me = _build_studio_dome_mesh()
        tmp_meshes.append(dome_me)
        dome_mat = _build_studio_dome_material()
        tmp_mats.append(dome_mat)
        dome_me.materials.append(dome_mat)
        dome_obj = bpy.data.objects.new('_OpenXSI_AppleStudio', dome_me)
        tmp_scene.collection.objects.link(dome_obj)
        dome_obj.location = (0.0, 0.0, 0.0)
        dome_obj.rotation_euler = (math.radians(12.0), math.radians(-8.0), 0.0)
        # Keep dome out of shadow & diffuse GI so directional studio lights carve clean 3D shading on matte apples,
        # while Camera + Glossy + Transmission rays see the crisp Softimage curved grid!
        dome_obj.visible_shadow = False
        dome_obj.visible_diffuse = False
        dome_obj.visible_camera = True
        dome_obj.visible_glossy = True
        dome_obj.visible_transmission = True

        # Camera tilted slightly down at the dimpled top of the Softimage Apple
        tmp_cam = bpy.data.cameras.new('_OpenXSI_AppleCam')
        tmp_cam.lens = 68.0
        cam_obj = bpy.data.objects.new('_OpenXSI_AppleCamObj', tmp_cam)
        tmp_scene.collection.objects.link(cam_obj)
        cam_obj.location = (0.0, -3.75, 1.25)
        cam_obj.rotation_euler = (math.radians(72.0), 0.0, 0.0)
        tmp_scene.camera = cam_obj

        # 3-point Softimage studio lights (clean Softimage contrast without blowing out white diffuse or chrome)
        for lname, loc, energy, radius in (
            ('_Key', (-2.4, -2.6, 3.0), 96.0, 1.6),
            ('_Fill', (2.6, -2.2, 1.6), 38.0, 2.0),
            ('_Rim', (0.6, 2.5, 2.8), 36.0, 1.6),
        ):
            ld = bpy.data.lights.new(lname, type='AREA')
            ld.energy = energy
            ld.size = radius
            tmp_lights.append(ld)
            lo = bpy.data.objects.new(lname, ld)
            tmp_scene.collection.objects.link(lo)
            lo.location = loc
            direction = (-lo.location).normalized()
            lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

        for mat in materials_list:
            if mat is None:
                continue
            if apple_me.materials:
                apple_me.materials[0] = mat
            else:
                apple_me.materials.append(mat)
            out_png = tmp_dir / f'apple_{mat.as_pointer()}.png'
            tmp_scene.render.filepath = str(out_png)
            with bpy.context.temp_override(scene=tmp_scene):
                bpy.ops.render.render(write_still=True, scene=tmp_scene.name)
            if out_png.is_file():
                im = bpy.data.images.load(str(out_png), check_existing=False)
                im.colorspace_settings.name = 'Non-Color'
                w, h = im.size[0], im.size[1]
                px = list(im.pixels[:])
                bpy.data.images.remove(im)
                tex = gpu.types.GPUTexture((w, h), format='RGBA32F', data=gpu.types.Buffer('FLOAT', len(px), px))
                rev = _material_rev_key(mat)
                APPLE_CACHE[mat.as_pointer()] = (rev, w, h, tex)
                results[mat.as_pointer()] = tex
                try:
                    out_png.unlink()
                except OSError:
                    pass
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        if tmp_scene is not None:
            for obj in list(tmp_scene.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.scenes.remove(tmp_scene)
        for me in tmp_meshes:
            if me.users == 0:
                bpy.data.meshes.remove(me)
        for m in tmp_mats:
            if m.users == 0:
                bpy.data.materials.remove(m)
        for ld in tmp_lights:
            if ld.users == 0:
                bpy.data.lights.remove(ld)
        if tmp_cam is not None and tmp_cam.users == 0:
            bpy.data.cameras.remove(tmp_cam)
        if tmp_world is not None and tmp_world.users == 0:
            bpy.data.worlds.remove(tmp_world)
        try:
            tmp_dir.rmdir()
        except OSError:
            pass
        prefs_view.render_display_type = prev_disp
        _RENDERING = False
    return results


def get_cached_apple(mat):
    if mat is None:
        return None
    item = APPLE_CACHE.get(mat.as_pointer())
    if not item:
        return None
    rev, _w, _h, tex = item
    if rev != _material_rev_key(mat):
        return None
    return tex


def invalidate(mat):
    if mat is not None:
        APPLE_CACHE.pop(mat.as_pointer(), None)


def clear_cache():
    APPLE_CACHE.clear()
