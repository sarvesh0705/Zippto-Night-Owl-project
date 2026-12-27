param(
    [string]$Time = "09:00"
)

$TaskName = "Zippto Night Owl Daily PDF Report"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$Script = Join-Path $ProjectDir "email_report.py"

if (-not (Test-Path $Python)) {
    throw "Python environment not found: $Python"
}

foreach ($Name in @(
    "ZIPPTO_REPORT_RECIPIENTS",
    "ZIPPTO_SMTP_HOST",
    "ZIPPTO_SMTP_PORT",
    "ZIPPTO_SMTP_USERNAME",
    "ZIPPTO_SMTP_PASSWORD",
    "ZIPPTO_SMTP_FROM",
    "ZIPPTO_REPORT_SUBJECT",
    "ZIPPTO_SMTP_SSL"
)) {
    $Value = [Environment]::GetEnvironmentVariable($Name, "Process")
    if ($Value) {
        [Environment]::SetEnvironmentVariable($Name, $Value, "User")
    }
}

$Required = @(
    "ZIPPTO_REPORT_RECIPIENTS",
    "ZIPPTO_SMTP_HOST",
    "ZIPPTO_SMTP_USERNAME",
    "ZIPPTO_SMTP_PASSWORD"
)
foreach ($Name in $Required) {
    $Value = [Environment]::GetEnvironmentVariable($Name, "User")
    if (-not $Value) {
        throw "$Name is not configured"
    }
}

$Action = New-ScheduledTaskAction -Execute $Python -Argument "`"$Script`" --send" -WorkingDirectory $ProjectDir
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force |
    Out-Null

Write-Output "Scheduled '$TaskName' daily at $Time."
