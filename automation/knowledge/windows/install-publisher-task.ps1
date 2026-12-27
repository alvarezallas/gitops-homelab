$ErrorActionPreference='Stop'
$runtime='C:\Users\aalva\Documents\Codex\ia-workspace-runtime\knowledge-stack'
$python='C:\Users\aalva\Documents\Codex\ia-workspace-runtime\speakr-pc\venv\Scripts\pythonw.exe'
$action=New-ScheduledTaskAction -Execute $python -Argument ('-X utf8 "'+$runtime+'\publisher.py"') -WorkingDirectory $runtime
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'BearsFamily Knowledge Publish' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Publica solo los Markdown del homelab cada 5 minutos sin modificarlos; token protegido con DPAPI.' -Force | Select-Object TaskName,State
