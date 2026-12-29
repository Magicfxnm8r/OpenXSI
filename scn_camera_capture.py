# Runs inside Softimage 2015 SP2 batch worker (Python 2 compatible).
import json
import os


def _world_matrix(obj, frame):
    mat = obj.Kinematics.Global.GetTransform2(float(frame)).Matrix4
    return [float(mat.Value(r, c)) for r in range(4) for c in range(4)]


def _matrices_close(a, b, tol=1e-5):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _capture_rotoscope(application, cam):
    try:
        roto = None
        for prop in cam.Properties:
            if str(prop.Type) == 'rotoscope':
                roto = prop
                break
        if roto is None:
            return None
        clip_name = str(roto.Parameters('imagename').Value or '').strip()
        if not clip_name:
            return None
        file_path = ''
        frame_start = 0
        frame_end = 0
        try:
            file_path = str(application.GetValue(clip_name + '.Source.FileName') or '')
        except Exception:
            pass
        try:
            clip = application.Dictionary.GetObject(clip_name, False)
            src = clip.Source if clip is not None else None
            if src is not None:
                if not file_path:
                    fn = src.FileName
                    file_path = str(fn.Value if hasattr(fn, 'Value') else fn)
                try:
                    frame_start = int(round(float(src.Parameters('FrameStart').Value)))
                    frame_end = int(round(float(src.Parameters('FrameEnd').Value)))
                except Exception:
                    pass
        except Exception:
            pass
        if not file_path:
            return None
        enabled = True
        try:
            enabled = bool(application.GetValue(str(cam.FullName) + '.camdisp.rotoenable'))
        except Exception:
            pass
        scale = 1.0
        placement = 0
        try:
            scale = float(roto.Parameters('scale').Value)
        except Exception:
            pass
        try:
            placement = int(roto.Parameters('placement').Value)
        except Exception:
            pass
        return {
            'clip_name': clip_name,
            'file_path': file_path,
            'enabled': enabled,
            'scale': scale,
            'placement': placement,
            'frame_start': frame_start,
            'frame_end': frame_end,
        }
    except Exception:
        return None


def capture_cameras(application, out_path, max_frames=2000):
    f_in = int(round(float(application.GetValue('PlayControl.In'))))
    f_out = int(round(float(application.GetValue('PlayControl.Out'))))
    if f_out < f_in:
        f_in, f_out = f_out, f_in
    span = f_out - f_in
    if span > max_frames:
        f_out = f_in + max_frames

    # Probe 5 frames to detect animated, parented, constrained, or expression-driven cameras.
    probes = sorted(set([
        f_in,
        f_in + (f_out - f_in) // 4,
        f_in + (f_out - f_in) // 2,
        f_in + 3 * (f_out - f_in) // 4,
        f_out,
    ]))

    root = application.ActiveSceneRoot
    cams = root.FindChildren('', 'camera')
    entries = []
    for cam in cams:
        name = str(cam.Name)
        full = str(cam.FullName)
        m0 = _world_matrix(cam, probes[0])
        is_anim = False
        for pf in probes[1:]:
            if not _matrices_close(m0, _world_matrix(cam, pf)):
                is_anim = True
                break
        if is_anim:
            samples = [{'frame': f, 'matrix': _world_matrix(cam, f)} for f in range(f_in, f_out + 1)]
        else:
            samples = [{'frame': f_in, 'matrix': m0}]
        entry = {
            'name': name,
            'full_name': full,
            'animated': is_anim,
            'samples': samples,
        }
        roto = _capture_rotoscope(application, cam)
        if roto is not None:
            entry['rotoscope'] = roto
        entries.append(entry)

    payload = {
        'matrix_space': 'Softimage world',
        'frame_in': f_in,
        'frame_out': f_out,
        'cameras': entries,
    }
    partial = out_path + '.partial'
    with open(partial, 'w') as stream:
        json.dump(payload, stream)
    if os.path.exists(out_path):
        os.remove(out_path)
    os.rename(partial, out_path)
    return len(entries)
