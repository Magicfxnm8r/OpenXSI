# Runs inside Softimage 2015 SP2 batch worker (Python 2 compatible).
import json
import os

_ROT_PARAMS = (
    ('rotx', 0),
    ('roty', 1),
    ('rotz', 2),
)

_EXTRAP_MAP = {
    1: 'CONSTANT',
    2: 'LINEAR',
}

_INTERP_MAP = {
    0: 'CONSTANT',
    1: 'LINEAR',
    2: 'BEZIER',
    3: 'BEZIER',
}


def capture_rotations(application, out_path):
    """Capture exact Softimage local rotation FCurves (unwrapped degrees + extrapolation)."""
    f_in = int(round(float(application.GetValue('PlayControl.In'))))
    f_out = int(round(float(application.GetValue('PlayControl.Out'))))
    fps = float(application.GetValue('PlayControl.Rate'))
    if f_out < f_in:
        f_in, f_out = f_out, f_in

    root = application.ActiveSceneRoot
    entries = []
    for obj in root.FindChildren('', '', '', True):
        try:
            obj_type = str(obj.Type).lower()
            if obj_type == 'camera':
                continue
            full_name = str(obj.FullName)
            name = str(obj.Name)
        except Exception:
            continue

        curves = []
        for pname, axis in _ROT_PARAMS:
            try:
                par = application.Dictionary.GetObject(full_name + '.kine.local.' + pname, False)
                if par is None:
                    continue
                src = par.Source
                if src is None:
                    continue
                if str(getattr(src, 'Name', '')).lower() != 'fcurve' and str(getattr(src, 'Type', '')) != '20':
                    continue
                raw_keys = list(src.Keys)
                if not raw_keys:
                    continue
                extrap_code = int(src.Extrapolation)
                extrap = _EXTRAP_MAP.get(extrap_code, 'CONSTANT')
                keys = []
                for k in raw_keys:
                    interp = 'BEZIER'
                    try:
                        interp = _INTERP_MAP.get(int(k.Interpolation), 'BEZIER')
                    except Exception:
                        pass
                    entry_k = {
                        'frame': float(k.Time),
                        'value_deg': float(k.Value),
                        'interpolation': interp,
                    }
                    try:
                        entry_k['ltan'] = [float(k.LeftTanX), float(k.LeftTanY)]
                        entry_k['rtan'] = [float(k.RightTanX), float(k.RightTanY)]
                    except Exception:
                        pass
                    keys.append(entry_k)
                curves.append({
                    'param': pname,
                    'axis': axis,
                    'extrapolation': extrap,
                    'keys': keys,
                })
            except Exception:
                continue

        if curves:
            entries.append({
                'name': name,
                'full_name': full_name,
                'curves': curves,
            })

    payload = {
        'frame_in': f_in,
        'frame_out': f_out,
        'fps': fps,
        'objects': entries,
    }
    partial = out_path + '.partial'
    with open(partial, 'w') as stream:
        json.dump(payload, stream)
    if os.path.exists(out_path):
        os.remove(out_path)
    os.rename(partial, out_path)
    return len(entries)
