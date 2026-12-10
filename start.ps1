# Start the PnJ development servers with the project Python. Windows tooling, outside the course material.
[CmdletBinding()]
param(
    [ValidateRange(1,65535)][int]$BackendPort = 8010,
    [ValidateRange(1,65535)][int]$FrontendPort = 5173,
    [switch]$NoBrowser
)
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Project Python missing. Follow README setup first.' }
& $python (Join-Path $PSScriptRoot '_020_dev_servers.py') start $BackendPort $FrontendPort
if ($LASTEXITCODE -ne 0) { throw 'PnJ startup failed. See the message above.' }
if (!$NoBrowser) { Start-Process "http://127.0.0.1:$FrontendPort/" }
