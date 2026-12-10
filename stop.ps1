# Stop only the verified Windows job owned by this PnJ checkout.
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Project Python missing. Follow README setup first.' }
& $python (Join-Path $PSScriptRoot '_020_dev_servers.py') stop
if ($LASTEXITCODE -ne 0) { throw 'PnJ shutdown failed. See the message above.' }
