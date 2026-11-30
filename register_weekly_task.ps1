# Register a Windows scheduled task that runs train_ticket.py every Monday.
#
# Usage (from this folder):
#   powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1
#   powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1 -Time 21:00
#   powershell -ExecutionPolicy Bypass -File register_weekly_task.ps1 -Remove
#
# The task runs as the signed-in user, so the Chrome window shows up on the
# desktop. If the computer is off at that time, the task runs at the next start.
param(
    [string]$Time = "09:00",
    [string]$TaskName = "get_train_ticket",
    [switch]$Remove
)

$ErrorActionPreference = "Stop"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Output "Removed the scheduled task '$TaskName'."
    exit 0
}

$python = (Get-Command python).Source
$script = Join-Path $PSScriptRoot "train_ticket.py"
if (-not (Test-Path $script)) { throw "Cannot find $script" }

$action = New-ScheduledTaskAction -Execute $python -Argument "`"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Every Monday: look for a Saturday-morning train and open its booking form." -Force | Out-Null

Write-Output "Registered '$TaskName': every Monday at $Time."
Write-Output "Runs: $python `"$script`""
Write-Output "Log file: $(Join-Path $PSScriptRoot 'logs\train_ticket.log')"
