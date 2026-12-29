"""Cycles look for the Fabric Shaver reference scene."""
import bpy


def surface(name, color, roughness, metallic=0, transmission=0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    for key, value in {
        'Base Color': (*color, 1), 'Roughness': roughness,
        'Metallic': metallic, 'Transmission Weight': transmission,
    }.items():
        shader.inputs[key].default_value = value
    return material, shader


def restore(scene, pictures):
    texture = pictures / 'Fabric 09 seamless.jpg'
    if not texture.is_file() or scene.get('openxsi_fabric_shaver_look'):
        return
    shell, shell_shader = surface('Fabric Shaver | Glossy white shell', (.62, .62, .62), .10, metallic=.4)
    shell_shader.inputs['Coat Weight'].default_value = 1
    shell_shader.inputs['Coat Roughness'].default_value = .065
    handle, _ = surface('Fabric Shaver | Satin handle', (.54, .55, .56), .32)
    glass, shader = surface('Fabric Shaver | Clear plastic', (.94, .96, 1), .055, transmission=1)
    shader.inputs['IOR'].default_value = 1.49
    shader.inputs['Coat Weight'].default_value = .65
    shader.inputs['Coat Roughness'].default_value = .055
    metal, _ = surface('Fabric Shaver | Polished cutter', (.84, .85, .87), .08, metallic=1)
    trim, _ = surface('Fabric Shaver | Dark trim', (.055, .058, .064), .25, metallic=.35)
    fabric, shader = surface('Fabric Shaver | Blue woven fabric', (.18, .25, .35), .82)
    tree = fabric.node_tree
    image = tree.nodes.new('ShaderNodeTexImage')
    image.image = bpy.data.images.load(str(texture), check_existing=True)
    geometry = tree.nodes.new('ShaderNodeNewGeometry')
    scale = tree.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = .014
    tree.links.new(geometry.outputs['Position'], scale.inputs[0])
    tree.links.new(scale.outputs['Vector'], image.inputs['Vector'])
    tree.links.new(image.outputs['Color'], shader.inputs['Base Color'])
    bump = tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .22
    bump.inputs['Distance'].default_value = .045
    tree.links.new(image.outputs['Color'], bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    bindings = {
        'handle_top': handle, 'white_shiny_plastic_cutaway': shell,
        'clear_plastic_cutaway': glass, 'grid': metal, 'button': trim,
        'fabric_clean': fabric, 'fabric_pilling': fabric,
    }
    for obj in scene.objects:
        material = bindings.get(obj.name)
        if obj.type == 'MESH' and obj.name.startswith('spinning_blades:'):
            material = metal if obj.name.split(':', 1)[1].startswith(('blade', 'cyl', 'wheel')) else trim
        if material and obj.type == 'MESH' and obj.material_slots:
            obj.material_slots[0].link = 'OBJECT'
            obj.material_slots[0].material = material

    # The Fabric Shaver FBX stores both source spots as 1 W with a 180-degree cone.
    # Use a bounded Cycles approximation on those fallback values only.
    for name, energy in (('Spot', 5), ('Spot1', 3)):
        obj = scene.objects.get(name)
        if obj and obj.type == 'LIGHT' and obj.data.type == 'SPOT':
            light = obj.data
            if light.energy == 1 and light.spot_size > 3.13:
                light.energy = energy
                light.spot_size = 1.05
                light.spot_blend = .42
                light.shadow_soft_size = 13
            light.use_shadow = True

    scene.view_settings.view_transform = 'AgX'
    scene['openxsi_fabric_shaver_look'] = True








