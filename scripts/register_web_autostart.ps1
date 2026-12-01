# Registers (or removes) the Windows task that starts the local web server when this user signs in.
#   .\scripts\register_web_autostart.ps1
#   .\scripts\register_web_autostart.ps1 -Remove
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'Bene_Fit web server'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    "Removed: $name"
    return
}
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv-embedding\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Python not found: $python" }
$action = New-ScheduledTaskAction -Execute $python -Argument 'scripts\serve_catalog.py --wait-database 900' -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
# The server runs until sign-out: no time limit, and a crash is retried a few times.
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Seconds 0) `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Local Bene_Fit web server on 127.0.0.1:8765.' -Force | Out-Null
"Registered: $name, at sign-in"
