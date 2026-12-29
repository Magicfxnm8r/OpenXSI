@echo off
setlocal
set "OPENXSI_ROOT=%~dp0"
if not exist "%OPENXSI_ROOT%project_manager_startup.py" set "OPENXSI_ROOT=G:\Open_XSI_Project\releases\open-xsi-blender-0.483-project-manager-2026-11-12\Open-XSI-Blender-0.483\"
if not exist "%OPENXSI_ROOT%project_manager_startup.py" goto missing
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%BLENDER%" goto missing
cd /d "%OPENXSI_ROOT%"
set "BLENDER_USER_RESOURCES=%OPENXSI_ROOT%profile"
set "BLENDER_USER_CONFIG=%OPENXSI_ROOT%profile\config"
set "BLENDER_USER_SCRIPTS=%OPENXSI_ROOT%profile\scripts"
if /i "%~1"=="--self-check" (
 set "OPENXSI_PROJECT_MANAGER_SELF_CHECK=1"
 "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%project_manager_startup.py"
 exit /b
)
start "OpenXSI Project Manager" "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%project_manager_startup.py"
exit /b 0
:missing
echo OpenXSI 0.483 startup files or Blender 5.3 could not be found.
pause
exit /b 1
