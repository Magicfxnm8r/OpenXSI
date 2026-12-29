"""Isolate validation preferences and suppress machine-wide thumbnail writes."""
import bpy,runpy,sys
from pathlib import Path
root=Path(__file__).resolve().parent
name=sys.argv[sys.argv.index('--')+1]
assert name.startswith('test_') and name.endswith('.py') and '/' not in name and '\\' not in name
bpy.context.preferences.filepaths.file_preview_type='NONE'
bpy.context.preferences.use_preferences_save=False
scratch=root/'profile'/'validation-temp';scratch.mkdir(parents=True,exist_ok=True)
bpy.context.preferences.filepaths.temporary_directory=str(scratch)
runpy.run_path(str(root/name),run_name='__main__')
