"""Build a separate Blender scene from the Softimage worker's FBX output."""
import os
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import scn_materials
from math import pi
import re
from xml.etree import ElementTree
from mathutils import Matrix


def camera_interests(camera):
    if camera.parent is None:
        return []
    return [obj for obj in camera.parent.children if obj.type == 'EMPTY'
            and re.fullmatch(r'Camera_Interest\d*(?:\.\d+)?', obj.name)]


def prepare_cameras(scene, source):
    cameras = [obj for obj in scene.objects if obj.type == 'CAMERA']
    try:
        toc = ElementTree.parse(source.with_suffix('.scntoc'))
        current = toc.findtext(".//Param[@name='Passes.current']", '')
        for render_pass in toc.findall('./Passes/Pass'):
            if current == 'Passes.' + render_pass.get('name', ''):
                camera = scene.objects.get(render_pass.findtext('Camera', '').strip())
                if camera in cameras:
                    scene.camera = camera
                break
    except (OSError, ElementTree.ParseError):
        pass
    if scene.camera is None and cameras:
        scene.camera = cameras[0]

    # Keep hidden rig controls out of view without disabling their transforms.
    rig = set(cameras)
    for camera in cameras:
        rig.update(camera_interests(camera))
        parent = camera.parent
        while parent:
            rig.add(parent)
            parent = parent.parent
    hidden = [obj for obj in rig if obj.hide_viewport]
    for obj in hidden:
        obj.hide_viewport = False
    bpy.context.view_layer.update()
    return hidden


def repair_camera_axes(scene):
    """Correct sideways FBX cameras when a Softimage interest verifies the axis."""
    for camera in scene.objects:
        if camera.type != 'CAMERA' or camera.parent is None or camera.animation_data or camera.constraints:
            continue
        interests = camera_interests(camera)
        if len(interests) != 1:
            continue
        direction = interests[0].matrix_world.translation - camera.matrix_world.translation
        if not direction.length_squared:
            continue
        direction.normalize()
        rotation = camera.matrix_world.to_quaternion()
        right, _, backward = rotation.to_matrix().col
        sideways = direction.dot(right)
        if abs(sideways) > .995 and abs(direction.dot(backward)) < .05:
            angle = -pi / 2 if sideways > 0 else pi / 2
            camera.matrix_basis = camera.matrix_basis @ Matrix.Rotation(angle, 4, 'Y')
            print('Corrected Softimage camera axis:', camera.name, flush=True)
    bpy.context.view_layer.update()

bpy.context.preferences.use_preferences_save = False
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for material in list(bpy.data.materials):
    if material.users == 0:
        bpy.data.materials.remove(material)
result = bpy.ops.wm.fbx_import(filepath=os.environ['OPENXSI_SCN_FBX'], global_scale=100.0, anim_offset=0.0)
if result != {'FINISHED'} or not bpy.context.scene.objects:
    raise RuntimeError('FBX import did not produce a scene')
scene = bpy.context.scene
scene.world = None
source = Path(os.environ['OPENXSI_SCN_SOURCE'])
hidden_rig_objects = prepare_cameras(scene, source)
repair_camera_axes(scene)
for obj in hidden_rig_objects:
    for layer in scene.view_layers:
        if obj.name in layer.objects:
            obj.hide_set(True, view_layer=layer)
scn_materials.restore(scene, os.environ['OPENXSI_SCN_FBX'], source)
scene['openxsi_softimage_source'] = str(source)
target = Path(os.environ['OPENXSI_SCN_BLEND'])
if bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False) != {'FINISHED'}:
    raise RuntimeError('Could not save the converted scene')
print('OPENXSI CONVERSION COMPLETE', flush=True)
