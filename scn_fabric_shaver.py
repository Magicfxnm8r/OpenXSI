"""Restore the Fabric Shaver camera and shaver from the native review capture."""
import json
from pathlib import Path

from mathutils import Matrix

from scn_ice_cache import REVIEW_SOURCE


def restore(scene, source):
    if source.resolve() != REVIEW_SOURCE.resolve():
        return False
    rel = Path('analysis') / 'fabric-shaver-review' / 'fabric_shaver_native_transforms.json'
    here = Path(__file__).resolve()
    path = next((p for p in (here.parent / rel, here.parents[3] / rel) if p.is_file()), None)
    if path is None:
        return False
    export = json.loads(path.read_text(encoding='utf-8'))
    samples = export['samples']
    if export['matrix_space'] != 'Softimage world' or [row['frame'] for row in samples] != list(range(1, 601)):
        raise ValueError('Invalid Fabric Shaver transform export')
    objects = [scene.objects.get(name) for name in ('Camera', 'shaver')]
    if any(obj is None for obj in objects):
        return False
    axis = Matrix.Rotation(1.5707963267948966, 4, 'X')
    for obj in objects:
        obj.animation_data_clear()
        obj.parent = None
        obj.rotation_mode = 'QUATERNION'
        for row in samples:
            raw = row[obj.name]
            matrix = axis @ Matrix([raw[i:i + 4] for i in range(0, 16, 4)]).transposed()
            location, rotation, scale = matrix.decompose()
            rotation.make_compatible(obj.rotation_quaternion)
            obj.location, obj.rotation_quaternion, obj.scale = location, rotation, scale
            for channel in ('location', 'rotation_quaternion', 'scale'):
                obj.keyframe_insert(channel, frame=row['frame'])
    scene.camera = objects[0]
    scene.sync_mode = 'FRAME_DROP'
    scene['openxsi_fabric_shaver_review'] = True
    scene.frame_set(250)
    return True
