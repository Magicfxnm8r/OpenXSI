@echo off
setlocal
set "OPENXSI_ROOT=%~dp0"
if not exist "%OPENXSI_ROOT%bootstrap.py" goto missing
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%BLENDER%" goto missing
cd /d "%OPENXSI_ROOT%"
set "BLENDER_USER_RESOURCES=%OPENXSI_ROOT%profile"
set "BLENDER_USER_CONFIG=%OPENXSI_ROOT%profile\config"
set "BLENDER_USER_SCRIPTS=%OPENXSI_ROOT%profile\scripts"
start "OpenXSI 0.649 (Dev)" "%BLENDER%" --factory-startup --python-expr "import bpy, pathlib; p = pathlib.Path(bpy.utils.user_resource('CONFIG')) / 'userpref.blend'; bpy.ops.wm.read_userpref() if p.is_file() else None" --python "%OPENXSI_ROOT%bootstrap.py" -- %*
exit /b 0
:missing
echo OpenXSI 0.647 startup files or Blender 5.3 were not found.
echo Expected Blender at: C:\Program Files\Blender Foundation\Blender 5.3\blender.exe
pause
exit /b 1
