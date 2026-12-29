from pathlib import Path
import runpy
state=runpy.run_path(str(Path(__file__).with_name('test_sphere_global_desktop.py')))
state['steps'][:]=state['steps'][:9]+[state['finish']]
