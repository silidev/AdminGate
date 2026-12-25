[CmdletBinding()]
param(
    [int]$DelayMs = 0
)

$ErrorActionPreference = 'Stop'

if ($DelayMs -gt 0) {
    Start-Sleep -Milliseconds $DelayMs
}

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class AdminGateWin32 {
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr FindWindowW(string lpClassName, string lpWindowName);
    [DllImport("user32.dll")]
    public static extern bool PostMessageW(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
}
"@ -ErrorAction SilentlyContinue

function Get-AdminGateProcs {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -like '*AdminGate*run.pyw*' }
}

$trayHwnd = [AdminGateWin32]::FindWindowW('AdminGateTrayWindow', $null)
if ($trayHwnd -ne [IntPtr]::Zero) {
    [void][AdminGateWin32]::PostMessageW($trayHwnd, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
    for ($i = 0; $i -lt 14; $i++) {
        if (-not (Get-AdminGateProcs)) {
            break
        }
        Start-Sleep -Milliseconds 150
    }
}

Get-AdminGateProcs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Start-Sleep -Milliseconds 400
Start-ScheduledTask -TaskName 'AdminGate-Tray'

$serverJson = Join-Path $env:LOCALAPPDATA 'AdminGate\server.json'
for ($i = 0; $i -lt 25; $i++) {
    if (Test-Path $serverJson) {
        try {
            $info = Get-Content $serverJson -Raw | ConvertFrom-Json
            $proc = Get-Process -Id $info.pid -ErrorAction SilentlyContinue
            $hwnd = [AdminGateWin32]::FindWindowW('AdminGateTrayWindow', $null)
            if ($proc -and $hwnd -ne [IntPtr]::Zero) {
                Write-Host "AdminGate restarted (PID $($info.pid), port $($info.port), hwnd $hwnd)"
                exit 0
            }
        } catch {
        }
    }
    Start-Sleep -Milliseconds 200
}

Write-Error "AdminGate-Tray started, but server.json or tray window did not appear within 5s."
exit 1
