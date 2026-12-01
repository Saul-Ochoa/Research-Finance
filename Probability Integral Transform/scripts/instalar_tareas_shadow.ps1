<#
  Registers the two shadow-production tasks (D-041) in the Windows Task Scheduler, Monday to Friday:
    "PIT Shadow - Pronostico"  -> scripts\shadow_tarea.bat pronostico   (forecast at 09:35 New York time)
    "PIT Shadow - Evaluacion"  -> scripts\shadow_tarea.bat evaluacion   (scoring at 16:05 New York time)

  The Task Scheduler uses the machine's clock. Each task is triggered at the earlier of the two local times
  that correspond to the New York time (with and without US daylight saving), and the Python script waits
  (--esperar-ny) until the exact New York time. So nothing has to change when New York changes its clock.
  NYSE holidays are handled by the scripts ([INFO] Mercado cerrado).

  Usage (from the project folder):   powershell -ExecutionPolicy Bypass -File scripts\instalar_tareas_shadow.ps1
  Remove:   Unregister-ScheduledTask -TaskName 'PIT Shadow - Pronostico','PIT Shadow - Evaluacion' -Confirm:$false
#>
$ErrorActionPreference = 'Stop'
$Raiz = Split-Path -Parent $PSScriptRoot
$Bat = Join-Path $Raiz 'scripts\shadow_tarea.bat'
$Ny = [TimeZoneInfo]::FindSystemTimeZoneById('Eastern Standard Time')

function Get-HoraLocal([string]$HoraNy) {
    # earliest local time of day that is HH:MM in New York, over a winter and a summer date
    $h, $m = $HoraNy.Split(':')
    $locales = foreach ($dia in @('2027-01-15', '2027-07-15')) {
        $ny = [DateTime]::ParseExact("$dia $h`:$m", 'yyyy-MM-dd HH:mm', $null)
        [TimeZoneInfo]::ConvertTime($ny, $Ny, [TimeZoneInfo]::Local).TimeOfDay
    }
    ($locales | Sort-Object | Select-Object -First 1)
}

$dias = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 4) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew

foreach ($t in @(@{Nombre = 'PIT Shadow - Pronostico'; Arg = 'pronostico'; HoraNy = '09:35'},
                 @{Nombre = 'PIT Shadow - Evaluacion'; Arg = 'evaluacion'; HoraNy = '16:05'})) {
    $local = Get-HoraLocal $t.HoraNy
    $inicio = (Get-Date).Date.Add($local)
    $disparador = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $dias -At $inicio
    $accion = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument "--headless `"$Bat`" $($t.Arg)" `
        -WorkingDirectory $Raiz
    Register-ScheduledTask -TaskName $t.Nombre -Trigger $disparador -Action $accion -Settings $ajustes `
        -Description "PIT shadow production (D-041): $($t.Arg) at $($t.HoraNy) New York time" -Force | Out-Null
    Write-Host ("{0}: lunes a viernes a las {1:hh\:mm} hora local; el script espera hasta las {2} NY" -f `
        $t.Nombre, $local, $t.HoraNy)
}
Write-Host 'Listo. Revise las tareas en el Programador de tareas o con Get-ScheduledTask -TaskName "PIT Shadow*".'
