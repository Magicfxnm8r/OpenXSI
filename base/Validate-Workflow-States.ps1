param([switch]$Desktop)
$ErrorActionPreference='Stop'
$folder=$PSScriptRoot
$env:BLENDER_USER_CONFIG=Join-Path $folder 'profile\config'
$env:BLENDER_USER_SCRIPTS=Join-Path $folder 'profile\scripts'
$blender='C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$logRoot=Join-Path $folder 'validation'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null
foreach($suite in @('workflow_states','interface_batch30','menu_batch','menu_equivalents','blender','animate','workflows','trial')){
    $log=Join-Path $logRoot "$suite.log"
    & $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'run_validation.py') -- "test_$suite.py" *> $log
    if($LASTEXITCODE -ne 0){throw "Failed $suite; see $log"}
    if((Get-Content $log -Raw) -match 'Traceback|\| ERROR|Error:'){throw "Error in $suite; see $log"}
    Write-Output "Passed $suite"
}
if($Desktop){
    $log=Join-Path $logRoot 'workflow-desktop.log'
    & $blender --factory-startup --enable-event-simulate --window-geometry 20 20 1917 1027 --python-exit-code 1 --python (Join-Path $folder 'test_workflow_desktop.py') *> $log
    if($LASTEXITCODE -ne 0 -or (Get-Content $log -Raw) -match 'Traceback|WORKFLOW_DESKTOP_FAIL|\| ERROR|Error:'){throw "Desktop check failed; see $log"}
    $result=Get-Content (Join-Path $folder 'workflow-desktop-results.json') -Raw | ConvertFrom-Json
    if(-not $result.passed){throw 'Desktop state result failed'}
    Write-Output 'Passed real keyboard and dropdown desktop checks'
}
