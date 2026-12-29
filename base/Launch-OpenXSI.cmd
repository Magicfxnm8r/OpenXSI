@echo off
setlocal
set "OPENXSI_ROOT=%~dp0"
if not exist "%OPENXSI_ROOT%bootstrap.py" set "OPENXSI_ROOT=G:\Open_XSI_Project\releases\open-xsi-blender-0.483-project-manager-2026-11-12\Open-XSI-Blender-0.483\"
if not exist "%OPENXSI_ROOT%bootstrap.py" goto missing
if not exist "%OPENXSI_ROOT%openxsi_blender.py" goto missing
cd /d "%OPENXSI_ROOT%"
set "BLENDER_USER_RESOURCES=%OPENXSI_ROOT%profile"
set "BLENDER_USER_CONFIG=%OPENXSI_ROOT%profile\config"
set "BLENDER_USER_SCRIPTS=%OPENXSI_ROOT%profile\scripts"
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%BLENDER%" (
 echo Blender 5.3 was not found. Edit the BLENDER path in this file.
 pause
 exit /b 1
)
if /i "%~1"=="--self-check" (
 "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%launcher_check483.py"
 exit /b
)
start "Open XSI - Blender" "%BLENDER%" --factory-startup --python "%OPENXSI_ROOT%bootstrap.py"
exit /b 0
:missing
echo OpenXSI startup files were not found beside this launcher or in the G: project folder.
echo Restore the complete Open-XSI-Blender-0.483 folder before launching.
pause
exit /b 1
