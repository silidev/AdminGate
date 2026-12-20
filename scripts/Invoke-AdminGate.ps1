[CmdletBinding(DefaultParameterSetName = 'Command')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Command', Position = 0)]
    [string]$Command,

    [Parameter(Mandatory = $true, ParameterSetName = 'File')]
    [string]$File,

    [string]$WorkingDirectory = (Get-Location).Path,
    [string]$Title,
    [switch]$UseWindowsPowerShell,
    [switch]$Cmd,
    [int]$TimeoutSeconds = 600
)

$pythonExe = 'C:\Python311\python.exe'
$cliPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'cli.py'

$shellName = 'pwsh'
if ($Cmd) {
    $shellName = 'cmd'
} elseif ($UseWindowsPowerShell) {
    $shellName = 'powershell'
}

$cliArgs = @(
    $cliPath,
    '--shell', $shellName,
    '--cwd', $WorkingDirectory,
    '--timeout', "$TimeoutSeconds"
)

if ($Title) {
    $cliArgs += @('--title', $Title)
}

if ($PSCmdlet.ParameterSetName -eq 'File') {
    $cliArgs += @('--file', $File)
} else {
    $cliArgs += @('--command', $Command)
}

& $pythonExe @cliArgs
exit $LASTEXITCODE
