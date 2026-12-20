[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonwExe = 'C:\Python311\pythonw.exe'
$runPyw = Join-Path $repoRoot 'run.pyw'
$taskName = 'AdminGate-Tray'

if (-not (Test-Path $pythonwExe)) {
    throw "pythonw.exe not found at $pythonwExe"
}
if (-not (Test-Path $runPyw)) {
    throw "run.pyw not found at $runPyw"
}

$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute $pythonwExe -Argument "`"$runPyw`"" -WorkingDirectory $repoRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description 'Starts AdminGate (AGA) elevated in the user tray session without UAC.' `
    -Force | Out-Null

# Create Start Menu shortcut: AdminGate (AGA).lnk
$programsDir = [Environment]::GetFolderPath('Programs')
$shortcutPath = Join-Path $programsDir 'AdminGate (AGA).lnk'
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($shortcutPath)
$sc.TargetPath = "$env:SystemRoot\System32\schtasks.exe"
$sc.Arguments = "/Run /TN `"$taskName`""
$sc.WorkingDirectory = $repoRoot
$sc.WindowStyle = 7
$sc.Description = 'Startet AdminGate (AGA) im System-Tray als Administrator'
$sc.Save()

# Restart any existing instance and start fresh via Scheduled Task
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*AdminGate*run.pyw*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start-Sleep -Milliseconds 300
Start-ScheduledTask -TaskName $taskName
Write-Host "Scheduled Task '$taskName' registered and started. Shortcut: $shortcutPath"
