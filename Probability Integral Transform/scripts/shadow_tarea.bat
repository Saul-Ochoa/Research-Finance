@echo off
REM Shadow production (D-041): one scheduled task. Usage: shadow_tarea.bat pronostico ^| evaluacion
REM stdout and stderr go to results\PROD\logs\cron_YYYY-MM-DD.log. Python: %PIT_PYTHON% if set.
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
if defined PIT_PYTHON (set "PY=%PIT_PYTHON%") else (set "PY=C:\Users\User\AppData\Local\Programs\Python\Python313\python.exe")
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set HOY=%%i
if not exist results\PROD\logs mkdir results\PROD\logs
set "LOG=results\PROD\logs\cron_%HOY%.log"
echo ===== %HOY% %TIME% shadow_tarea %1 ===== >> "%LOG%"
if /i "%~1"=="pronostico" (
  "%PY%" scripts\run_production.py --ticker NVDA --date latest --shadow --esperar-ny 09:35 >> "%LOG%" 2>&1
) else if /i "%~1"=="evaluacion" (
  "%PY%" scripts\update_logs.py --ticker NVDA --esperar-ny 16:05 >> "%LOG%" 2>&1
) else (
  echo uso: shadow_tarea.bat pronostico^|evaluacion
  exit /b 2
)
set CODIGO=%ERRORLEVEL%
echo ----- fin, codigo %CODIGO% ----- >> "%LOG%"
exit /b %CODIGO%
