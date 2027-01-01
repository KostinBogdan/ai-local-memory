param([string]$At='19:00')
$ErrorActionPreference='Stop'
$Name='Local Memory Snapshot'
if (Get-ScheduledTask -ErrorAction Stop | Where-Object TaskName -eq $Name) { throw 'Already registered' }
$py=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $py) -or $env:AI_MEMORY_HOME -notmatch '^[A-Za-z]:[\\/]') { throw 'Check venv and AI_MEMORY_HOME' }
$cli=Join-Path $PSScriptRoot 'memory_cli.py'
$action=New-ScheduledTaskAction -Execute $py -Argument ('"'+$cli+'" --home "'+$env:AI_MEMORY_HOME.TrimEnd('\')+'\." backup')
$trigger=New-ScheduledTaskTrigger -Daily -At ([datetime]::ParseExact($At,'HH:mm',[Globalization.CultureInfo]::InvariantCulture))
$principal=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Principal $principal
