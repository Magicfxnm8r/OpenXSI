"""Background worker for non-blocking Redshift Matte Composite previews in OpenXSI 0.647."""
import json
import sys
import traceback
from pathlib import Path


def _write_text_atomic(path, text):
    p = Path(path)
    tmp = p.with_suffix(p.suffix + '.tmp')
    try:
        tmp.write_text(text, encoding='utf-8')
        tmp.replace(p)
    except OSError:
        try:
            p.write_text(text, encoding='utf-8')
        except OSError:
            pass


def _pct_for_stage(msg):
    low = (msg or '').lower()
    if 'beauty' in low:
        return 0.22
    if 'raytraced shadow' in low:
        return 0.50
    if 'contact' in low:
        return 0.64
    if 'matte reflection' in low:
        return 0.76
    if 'coverage mask' in low:
        return 0.88
    if 'compositing' in low:
        return 0.95
    return 0.15


def main():
    if '--' not in sys.argv:
        return
    idx = sys.argv.index('--')
    if idx + 1 >= len(sys.argv):
        return
    job_path = Path(sys.argv[idx + 1])
    job = json.loads(job_path.read_text(encoding='utf-8'))

    root = Path(job['root'])
    if str(root / 'base') not in sys.path:
        sys.path.insert(0, str(root / 'base'))
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    status_path = Path(job['status_path'])
    result_path = Path(job['result_path'])

    def progress(msg):
        _write_text_atomic(status_path, json.dumps({
            'stage': str(msg),
            'pct': _pct_for_stage(msg),
        }))

    try:
        import bpy
        import redshift_matte_ppg as rmp
        import render_preview as rp

        sc = bpy.context.scene
        backend, gpus = rp.ensure_cycles_gpu(sc)
        if gpus:
            print(f'OpenXSI Preview Worker: Cycles {backend} GPU ({len(gpus)}x {gpus[0]})', flush=True)
        if job.get('frame') is not None:
            sc.frame_set(int(job['frame']))
        pass_name = job.get('pass_name') or ''
        if pass_name and pass_name in sc.view_layers:
            try:
                bpy.context.window.view_layer = sc.view_layers[pass_name]
            except Exception:
                pass
        sc.render.resolution_x = max(4, int(job['width']))
        sc.render.resolution_y = max(4, int(job['height']))
        sc.render.resolution_percentage = 100

        progress(f"Pass 1/4: Beauty ({sc.render.resolution_x} x {sc.render.resolution_y})...")
        out_p, rw, rh, refl_max, n_sh = rmp.render_matte_composite(
            bpy.context,
            output_path=job['output_path'],
            use_roto_bg=bool(job.get('use_roto_bg', True)),
            samples=int(job.get('samples', 12)),
            progress_cb=progress,
            stage_preview_path=job.get('stage_preview_path'),
        )
        _write_text_atomic(result_path, json.dumps({
            'ok': True,
            'output': str(out_p),
            'width': int(rw),
            'height': int(rh),
            'refl_max': float(refl_max),
            'shadows': int(n_sh),
        }))
    except Exception as err:
        _write_text_atomic(result_path, json.dumps({
            'ok': False,
            'error': f'{err}',
            'traceback': traceback.format_exc(),
        }))


if __name__ == '__main__':
    main()
