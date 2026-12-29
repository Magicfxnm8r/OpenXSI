"""Preserve FBX lights and restore Softimage spotlight interest rigs."""
import re


def restore(scene):
    """Bind only unambiguous sibling interests in the native Spot rig layout."""
    for light in scene.objects:
        parent = light.parent
        if light.type != 'LIGHT' or light.data.type != 'SPOT' or parent is None:
            continue
        if not re.fullmatch(r'Spot_Root\d*', parent.name):
            continue
        interests = [obj for obj in parent.children if obj.type == 'EMPTY'
                     and re.fullmatch(r'Spot_Interest\d*', obj.name)]
        if len(interests) != 1 or light.constraints:
            continue
        aim = light.constraints.new('DAMPED_TRACK')
        aim.name = 'Softimage Spot Interest'
        aim.target = interests[0]
        aim.track_axis = 'TRACK_NEGATIVE_Z'
        print('OPENXSI LIGHT INTEREST: ' + light.name + ' -> ' + aim.target.name, flush=True)
