@echo off
setlocal
set "OPENXSI_ROOT=%~dp0"
if not exist "%OPENXSI_ROOT%review_render_passes.py" set "OPENXSI_ROOT=G:\Open_XSI_Project\releases\open-xsi-blender-0.483-project-manager-2026-11-12\Open-XSI-Blender-0.483\"
if not exist "%OPENXSI_ROOT%Render6x-Passes-Review.blend" goto missing
cd /d "%OPENXSI_ROOT%"
set "BLENDER_USER_RESOURCES=%OPENXSI_ROOT%profile"
set "BLENDER_USER_CONFIG=%OPENXSI_ROOT%profile\config"
set "BLENDER_USER_SCRIPTS=%OPENXSI_ROOT%profile\scripts"
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%BLENDER%" goto missing
if /i "%~1"=="--self-check" (
 set "OPENXSI_REVIEW_SELF_CHECK=1"
 "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%review_render_passes.py"
 exit /b
)
start "OpenXSI Render6x Passes" "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%review_render_passes.py"
exit /b 0
:missing
echo OpenXSI 0.483 review scene or Blender 5.3 could not be found.
pause
exit /b 1
