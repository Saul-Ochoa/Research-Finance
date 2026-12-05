# Nightly shadow run (D-042): forecast + scoring of the last NVDA session, then the health check.
# Run after the night's Yahoo Finance ingestion into PostgreSQL has finished:
#   right-click > "Run with PowerShell", or
#   powershell -ExecutionPolicy Bypass -File .\Ejecutar_Shadow.ps1
# ASCII only: Windows PowerShell 5.1 misreads UTF-8 files without a BOM.

$Proyecto = 'D:\Proyectos Quants\Research-Finance\Probability Integral Transform'
$Fallos = 0

function Wait-Cierre {
    Write-Host ''
    Read-Host 'Presiona Enter para cerrar' | Out-Null
}

try {
    Set-Location -LiteralPath $Proyecto -ErrorAction Stop
} catch {
    Write-Host "[ERROR] No se encontro la carpeta del proyecto: $Proyecto" -ForegroundColor Red
    Wait-Cierre
    exit 1
}

# Virtual environment (Python 3.13). Create it with:
#   py -3.13 -m venv .venv
#   .venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath '.\.venv\Scripts\Activate.ps1')) {
    Write-Host '[ERROR] No se encontro el entorno virtual .venv en la carpeta del proyecto.' -ForegroundColor Red
    Write-Host '        Crealo con: py -3.13 -m venv .venv' -ForegroundColor Red
    Write-Host '        y luego:    .venv\Scripts\python.exe -m pip install -r requirements.txt' -ForegroundColor Red
    Wait-Cierre
    exit 1
}
& .\.venv\Scripts\Activate.ps1
# UTF-8 output so the scripts' accents and symbols never crash on cp1252.
$env:PYTHONUTF8 = '1'

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host '[ERROR] No se encontro "python" en el PATH (venv sin activar?).' -ForegroundColor Red
    Wait-Cierre
    exit 1
}

Write-Host '============================================================' -ForegroundColor Cyan
Write-Host (" PIT - Shadow nocturno (D-042)   {0:yyyy-MM-dd HH:mm}" -f (Get-Date)) -ForegroundColor Cyan
Write-Host ' 1) eod_shadow.py --ticker NVDA --date latest' -ForegroundColor Cyan
Write-Host ' 2) check_shadow_health.py' -ForegroundColor Cyan
Write-Host '============================================================' -ForegroundColor Cyan
Write-Host ''

& python scripts\eod_shadow.py --ticker NVDA --date latest
if ($LASTEXITCODE -ne 0) {
    $Fallos++
    Write-Host ''
    Write-Host "[ERROR] eod_shadow.py termino con codigo $LASTEXITCODE (p. ej. faltan barras en la base de datos)." -ForegroundColor Red
    Write-Host '        Revisa results\PROD\logs\eod_shadow.log' -ForegroundColor Red
}

Write-Host ''
Write-Host '------------------------------------------------------------'
& python scripts\check_shadow_health.py
if ($LASTEXITCODE -ne 0) {
    $Fallos++
    Write-Host "[ERROR] check_shadow_health.py termino con codigo $LASTEXITCODE." -ForegroundColor Red
}

Write-Host ''
if ($Fallos -eq 0) {
    Write-Host '[OK] Rutina nocturna terminada.' -ForegroundColor Green
} else {
    Write-Host "[ERROR] Rutina nocturna terminada con $Fallos error(es)." -ForegroundColor Red
}
Wait-Cierre
exit $Fallos
