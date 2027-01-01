param([string]$CodexExe='codex')
$ErrorActionPreference='Stop'
$py=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py) -or $env:AI_MEMORY_HOME -notmatch '^[A-Za-z]:[\\/]') { throw 'Check venv and AI_MEMORY_HOME' }
$raw=& $CodexExe mcp list --json
if ($LASTEXITCODE -ne 0 -or ($raw -join '') -notmatch '^\s*\[') { throw 'Registry lookup failed' }
$entries=ConvertFrom-Json -InputObject ($raw -join " ")
foreach ($entry in $entries) {
    if (!$entry.name) { throw 'Unknown registry format' }
    if ($entry.name -eq 'ai_local_memory') { throw 'Already registered' }
}
& $CodexExe mcp add ai_local_memory --env "AI_MEMORY_HOME=$env:AI_MEMORY_HOME" -- $py (Join-Path $PSScriptRoot 'server.py')
if ($LASTEXITCODE -ne 0) { throw 'Registration failed' }
