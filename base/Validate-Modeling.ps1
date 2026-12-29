param([switch]$Desktop,[string]$NativeEvidence='')
$ErrorActionPreference='Stop'
$folder=$PSScriptRoot
$env:BLENDER_USER_CONFIG=Join-Path $folder 'profile\config'
$env:BLENDER_USER_SCRIPTS=Join-Path $folder 'profile\scripts'
$blender='C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$logRoot=Join-Path $folder 'validation'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
foreach($suite in @('surface_construction','modeling_completion','modeling_behavior','model_references','workflow_states','interface_batch30','menu_batch','menu_equivalents','blender','animate','workflows','trial','component_coordinates','modeling_tools')){
 $log=Join-Path $logRoot "$suite.log"
 & $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'run_validation.py') -- "test_$suite.py" *> $log
 if($LASTEXITCODE -ne 0 -or (Get-Content $log -Raw) -match 'Traceback|\| ERROR|Error:'){throw "Failed $suite; see $log"}
 Write-Output "Passed $suite"
}
if($NativeEvidence){
 $env:OPENXSI_NATIVE_EVIDENCE=$NativeEvidence
 & $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'run_validation.py') -- test_native_model_geometry.py *> (Join-Path $logRoot 'native-model-geometry.log')
 if($LASTEXITCODE -ne 0){throw 'Native geometry comparison failed'}
}
if($Desktop){
 foreach($suite in @('surface_desktop','modeling_interactive','workflow_desktop')){
  $log=Join-Path $logRoot "$suite.log"
  & $blender --factory-startup --enable-event-simulate --window-geometry 20 20 1917 1027 --python-exit-code 1 --python (Join-Path $folder "test_$suite.py") *> $log
  if($LASTEXITCODE -ne 0 -or (Get-Content $log -Raw) -match 'Traceback|_FAIL|\| ERROR|Error:'){throw "Desktop $suite failed"}
  Write-Output "Passed desktop $suite"
 }
 if($NativeEvidence){
  $log=Join-Path $logRoot 'modeling-native-desktop.log'
  & $blender --factory-startup --enable-event-simulate --python-exit-code 1 --python (Join-Path $folder 'test_modeling_native_desktop.py') *> $log
  if($LASTEXITCODE -ne 0 -or (Get-Content $log -Raw) -match 'Traceback|_FAIL|\| ERROR|Error:'){throw 'Native import desktop check failed'}
  Write-Output 'Passed native import desktop check'
 }
}
& $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'audit_current.py') *> (Join-Path $logRoot 'coverage.log')
if($LASTEXITCODE -ne 0){throw 'Coverage audit failed'}


