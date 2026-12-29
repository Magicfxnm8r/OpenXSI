"""Time navigation shared by the Animation Editor and sphere PPG."""
import math

ANIMATION = {
    'FIT_TIME': 'Frame Visible Key Times',
    'FIT_VALUE': 'Frame Visible Values',
    'FIRST': 'First Visible Key',
    'PREVIOUS': 'Previous Visible Key',
    'NEXT': 'Next Visible Key',
    'LAST': 'Last Visible Key',
    'PREVIEW': 'Preview Selected Key Range',
    'CLEAR': 'Clear Preview Range',
}
SPHERE = {
    'PREVIOUS_FRAME': 'Previous Frame',
    'NEXT_FRAME': 'Next Frame',
    'FIRST_PLAYBACK': 'Playback Start',
    'LAST_PLAYBACK': 'Playback End',
    'PREVIEW': 'Preview Sphere Key Range',
    'CLEAR': 'Clear Preview Range',
}

def set_time(scene, time):
    frame = math.floor(time)
    scene.frame_set(frame, subframe=time-frame)

def preview(scene, times):
    if not times:
        return False
    first, last = math.floor(min(times)), math.ceil(max(times))
    # Blender clamps each endpoint against the other. Move the end first
    # when the new range lies to the right of the existing start.
    scene.use_preview_range = True
    if first > scene.frame_preview_end:
        scene.frame_preview_end = last
    scene.frame_preview_start = first
    scene.frame_preview_end = last
    return True

def frame_axis(low, high, minimum_padding):
    padding = max(minimum_padding, (high-low)*.06)
    return low-padding, high+padding

def animation(session, scene, action):
    if action == 'CLEAR':
        scene.use_preview_range = False
        return True
    visible = [(index, curve) for index, curve in enumerate(session.channels) if index not in session.hidden]
    if action == 'PREVIEW':
        return preview(scene, [key.co.x for _, curve in visible for key in curve.keyframe_points if key.select_control_point])
    points = [point.co for _, curve in visible for collection in (curve.keyframe_points, curve.sampled_points) for point in collection]
    if not points:
        return False
    if action == 'FIT_TIME':
        times = [point.x for point in points]
        session.xmin, session.xmax = frame_axis(min(times), max(times), 1.0)
    elif action == 'FIT_VALUE':
        values = [point.y for point in points]
        session.ymin, session.ymax = frame_axis(min(values), max(values), .1)
    else:
        now = scene.frame_current + scene.frame_subframe
        times = [point.x for point in points]
        if action == 'PREVIOUS':
            times = [time for time in times if time < now-1e-4]
        elif action == 'NEXT':
            times = [time for time in times if time > now+1e-4]
        if not times:
            return False
        set_time(scene, min(times) if action in {'FIRST', 'NEXT'} else max(times))
    return True

def sphere(scene, curves, action):
    if action == 'CLEAR':
        scene.use_preview_range = False
    elif action == 'PREVIEW':
        return preview(scene, [key.co.x for curve in curves if curve.data_path.startswith('["openxsi_sphere"]["') for key in curve.keyframe_points])
    elif action == 'FIRST_PLAYBACK':
        scene.frame_set(scene.frame_preview_start if scene.use_preview_range else scene.frame_start)
    elif action == 'LAST_PLAYBACK':
        scene.frame_set(scene.frame_preview_end if scene.use_preview_range else scene.frame_end)
    else:
        set_time(scene, scene.frame_current + scene.frame_subframe + (-1 if action == 'PREVIOUS_FRAME' else 1))
    return True
