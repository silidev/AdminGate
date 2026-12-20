[CmdletBinding()]
param(
    [int]$DelayMs = 0
)

$ErrorActionPreference = 'Stop'

if ($DelayMs -gt 0) {
    Start-Sleep -Milliseconds $DelayMs
}

Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*AdminGate*run.pyw*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start-Sleep -Milliseconds 400
Start-ScheduledTask -TaskName 'AdminGate-Tray'

$serverJson = Join-Path $env:LOCALAPPDATA 'AdminGate\server.json'
for ($i = 0; $i -lt 25; $i++) {
    if (Test-Path $serverJson) {
        try {
            $info = Get-Content $serverJson -Raw | ConvertFrom-Json
            Write-Host "AdminGate restarted (PID $($info.pid), port $($info.port))"
            exit 0
        } catch {
        }
    }
    Start-Sleep -Milliseconds 200
}

Write-Error "AdminGate-Tray started, but server.json did not appear within 5s."
exit 1
