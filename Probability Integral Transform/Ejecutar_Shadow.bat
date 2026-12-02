@echo off
REM Nightly shadow run (D-042): forecast + scoring of the last NVDA session, then the health check.
REM Double-click after the night's Yahoo Finance ingestion into PostgreSQL has finished.
REM ASCII only: cmd.exe reads .bat files in the OEM code page.

cd /d "D:\Proyectos Quants\Research-Finance\Probability Integral Transform"
if errorlevel 1 (
    echo [ERROR] No se encontro la carpeta del proyecto.
    pause
    exit /b 1
)

REM Virtual environment: uncomment the next line if you use one.
REM call .venv\Scripts\activate.bat

echo ============================================================
echo  PIT - Shadow nocturno (D-042)   %date% %time%
echo  1) eod_shadow.py --ticker NVDA --date latest
echo  2) check_shadow_health.py
echo ============================================================
echo.

python scripts\eod_shadow.py --ticker NVDA --date latest
if errorlevel 1 (
    echo.
    echo [ERROR] eod_shadow.py termino con error. Revisa results\PROD\logs\eod_shadow.log
)

echo.
echo ------------------------------------------------------------
python scripts\check_shadow_health.py
if errorlevel 1 echo [ERROR] check_shadow_health.py termino con error.

echo.
pause
