@echo off
setlocal
set "OPENXSI_ROOT=%~dp0"
if not exist "%OPENXSI_ROOT%bootstrap.py" goto missing_files

set "BLENDER="
if defined OPENXSI_BLENDER if exist "%OPENXSI_BLENDER%" set "BLENDER=%OPENXSI_BLENDER%"
if not defined BLENDER if exist "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not defined BLENDER if exist "%LOCALAPPDATA%\Programs\Blender Foundation\Blender 5.3\blender.exe" set "BLENDER=%LOCALAPPDATA%\Programs\Blender Foundation\Blender 5.3\blender.exe"
if not defined BLENDER (
    for /f "delims=" %%I in ('where blender.exe 2^>nul') do (
        if not defined BLENDER set "BLENDER=%%I"
    )
)
if not defined BLENDER goto missing_blender

cd /d "%OPENXSI_ROOT%"
if not exist "%OPENXSI_ROOT%profile\config" mkdir "%OPENXSI_ROOT%profile\config"
if not exist "%OPENXSI_ROOT%profile\scripts" mkdir "%OPENXSI_ROOT%profile\scripts"
set "BLENDER_USER_RESOURCES=%OPENXSI_ROOT%profile"
set "BLENDER_USER_CONFIG=%OPENXSI_ROOT%profile\config"
set "BLENDER_USER_SCRIPTS=%OPENXSI_ROOT%profile\scripts"
start "OpenXSI 0.647" "%BLENDER%" --factory-startup --python-expr "import bpy, pathlib; p = pathlib.Path(bpy.utils.user_resource('CONFIG')) / 'userpref.blend'; bpy.ops.wm.read_userpref() if p.is_file() else None" --python "%OPENXSI_ROOT%bootstrap.py" -- %*
exit /b 0

:missing_files
echo OpenXSI startup files (bootstrap.py) were not found in:
echo   %OPENXSI_ROOT%
pause
exit /b 1

:missing_blender
echo Blender 5.3 was not found automatically.
echo Please install Blender 5.3 from https://www.blender.org/download/
echo Or set OPENXSI_BLENDER to your blender.exe path before running this launcher.
pause
exit /b 1
