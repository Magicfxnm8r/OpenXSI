# Runs inside Softimage 2015 SP2 batch worker (Python 2 compatible).
# Captures exact solved world-space matrices for every Softimage skeleton chain
# (bones + effectors) across PlayControl [In..Out] so IK, up-vectors, constraints,
# expressions, and multi-bone solvers translate to Blender with zero solver drift.
import json
import os


def _mat16(m):
    return [
        float(m.Value(0, 0)), float(m.Value(0, 1)), float(m.Value(0, 2)), float(m.Value(0, 3)),
        float(m.Value(1, 0)), float(m.Value(1, 1)), float(m.Value(1, 2)), float(m.Value(1, 3)),
        float(m.Value(2, 0)), float(m.Value(2, 1)), float(m.Value(2, 2)), float(m.Value(2, 3)),
        float(m.Value(3, 0)), float(m.Value(3, 1)), float(m.Value(3, 2)), float(m.Value(3, 3)),
    ]


def _sample_obj_matrices(obj, frames):
    kine_g = obj.Kinematics.Global
    out = []
    for f in frames:
        m = kine_g.GetTransform2(f).Matrix4
        out.append(_mat16(m))
    return out


def _has_changes(samples, eps=1e-5):
    if len(samples) <= 1:
        return False
    base = samples[0]
    for row in samples[1:]:
        for a, b in zip(base, row):
            if abs(a - b) > eps:
                return True
    return False


def capture_skeletons(application, out_path):
    """Capture solved world matrices per frame for all Softimage chain roots/bones/effectors."""
    f_in = int(round(float(application.GetValue('PlayControl.In'))))
    f_out = int(round(float(application.GetValue('PlayControl.Out'))))
    fps = float(application.GetValue('PlayControl.Rate'))
    if f_out < f_in:
        f_in, f_out = f_out, f_in
    frames = list(range(f_in, f_out + 1))

    root = application.ActiveSceneRoot
    chains = []
    for obj in root.FindChildren('', '', '', True):
        try:
            if str(obj.Type).lower() != 'root':
                continue
            chain_name = str(obj.Name)
            chain_full = str(obj.FullName)
            bones_col = list(obj.Bones)
        except Exception:
            continue
        if not bones_col:
            continue

        nodes = []
        any_animated = False
        for b in bones_col:
            try:
                bf = str(b.FullName)
                bn = str(b.Name)
                samples = _sample_obj_matrices(b, frames)
                if _has_changes(samples):
                    any_animated = True
                nodes.append({
                    'name': bn,
                    'full_name': bf,
                    'role': 'BONE',
                    'samples': samples,
                })
            except Exception:
                continue

        try:
            eff = obj.Effector
            if eff is not None:
                ef = str(eff.FullName)
                en = str(eff.Name)
                samples = _sample_obj_matrices(eff, frames)
                if _has_changes(samples):
                    any_animated = True
                nodes.append({
                    'name': en,
                    'full_name': ef,
                    'role': 'EFF',
                    'samples': samples,
                })
        except Exception:
            pass

        if nodes and any_animated:
            chains.append({
                'name': chain_name,
                'full_name': chain_full,
                'nodes': nodes,
            })

    payload = {
        'matrix_space': 'Softimage world',
        'frame_in': f_in,
        'frame_out': f_out,
        'fps': fps,
        'frames': frames,
        'chains': chains,
    }
    partial = out_path + '.partial'
    with open(partial, 'w') as stream:
        json.dump(payload, stream)
    if os.path.exists(out_path):
        os.remove(out_path)
    os.rename(partial, out_path)
    return len(chains)
