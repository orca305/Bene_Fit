# Registers (or removes) the Windows task that runs scripts/daily_refresh.py once a day.
# The task runs only while this user is signed in, because the database runs in Docker Desktop.
#   .\scripts\register_daily_refresh.ps1 -At 04:00
#   .\scripts\register_daily_refresh.ps1 -Remove
param(
    [string]$At = '04:00',
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
$name = 'Bene_Fit daily refresh'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    "Removed: $name"
    return
}
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv-embedding\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Python not found: $python" }
$action = New-ScheduledTaskAction -Execute $python -Argument 'scripts\daily_refresh.py run' -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# A run missed while the PC was off starts after the next sign-in; a stuck run is stopped after two hours.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings `
    -Description 'Collects public benefit programs and applies changes to Bene_Fit.' -Force | Out-Null
"Registered: $name, daily at $At"
