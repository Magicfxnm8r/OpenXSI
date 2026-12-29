param([switch]$Desktop)
$ErrorActionPreference='Stop'
$folder=$PSScriptRoot
$blender='C:\Program Files\Blender Foundation\Blender 5.3\blender.exe'
$env:BLENDER_USER_CONFIG=Join-Path $folder 'profile/config'
$env:BLENDER_USER_SCRIPTS=Join-Path $folder 'profile/scripts'
New-Item -ItemType Directory -Force -Path (Join-Path $folder 'validation') | Out-Null
foreach($test in @('modeling_workbench','workbench_behavior','native_construction','workflow_states')){
 $log=Join-Path $folder "validation/recheck-$test.log"
 & $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'run_validation.py') -- "test_$test.py" *> $log
 if($LASTEXITCODE -ne 0 -or (Get-Content $log -Raw) -match 'Traceback|\| ERROR|_FAIL'){throw "Failed $test; see $log"}
 Write-Output "Passed $test"
}
& $blender --background --factory-startup --python-exit-code 1 --python (Join-Path $folder 'audit_workbench.py') *> (Join-Path $folder 'validation/recheck-coverage.log')
if($LASTEXITCODE -ne 0){throw 'Coverage audit failed'}
if($Desktop){
 $log=Join-Path $folder 'validation/recheck-desktop.log'
 & $blender --factory-startup --enable-event-simulate --python-exit-code 1 --python (Join-Path $folder 'test_workbench_desktop.py') *> $log
 if($LASTEXITCODE -ne 0 -or -not (Get-Content (Join-Path $folder 'validation/workbench-desktop-results.json') -Raw | ConvertFrom-Json).passed){throw 'Desktop check failed'}
 Write-Output 'Passed self-closing desktop check'
}
