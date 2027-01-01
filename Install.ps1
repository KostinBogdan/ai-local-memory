param([Parameter(Mandatory)][string]$Destination, [string]$Python='python')
$ErrorActionPreference='Stop'
if ($Destination -notmatch '^[A-Za-z]:[\\/]') { throw 'Absolute destination required' }
$dir=New-Item -ItemType Directory -Path $Destination
foreach ($file in 'store.py','server.py','memory_cli.py','folder_sync.py','requirements.txt','README.md','LICENSE','Register-Codex.ps1','Register-Backup.ps1') {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $dir.FullName
}
& $Python -m venv (Join-Path $dir.FullName '.venv')
if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
