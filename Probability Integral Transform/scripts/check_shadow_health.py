"""Quick health check of the nightly shadow production (D-042). Reads files only (no database).

    python scripts/check_shadow_health.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shadow import META_SHADOW, SHADOW_INICIO, estado_shadow  # noqa: E402


def main():
    e = estado_shadow(ROOT / "results" / "PROD")
    print(f"Shadow production (nocturno) · hoy {e['hoy']} · última sesión terminada {e['ultima_sesion']}")
    if not e["sesiones_pasadas"]:
        print(f"  ⏳ El shadow empieza con la sesión del {SHADOW_INICIO}; todavía no ha terminado.")
    elif e["faltantes"]:
        for d in e["faltantes"]:
            print(f"  ⚠️  Falta la evaluación del día {d}. Ejecuta: python scripts/eod_shadow.py --ticker NVDA --date {d}")
    else:
        print(f"  ✅ Las {e['sesiones_pasadas']} sesiones desde {SHADOW_INICIO} tienen su fila "
              f"(última: {e['ultima_evaluada']}).")
    print(f"  📈 shadow_log.csv: {e['filas']} de {META_SHADOW} filas"
          + (f"; faltan {e['faltan']} (la sesión 60 es el {e['fecha_meta']})" if e["faltan"]
             else " (lectura pre-registrada lista, D-041)"))
    if "tasa_fuera95" in e:
        print(f"     fuera del IC 95 %: {100 * e['tasa_fuera95']:.1f} % de las celdas (esperado 5 %)")
    if e["ultimo_registro"]:
        print(f"  📝 Último registro: {e['ultimo_registro']}")
    print(f"  🗓  RUN-007 (notebook, walk-forward): {e['sesiones_run007']} de {e['sesiones_run007_meta']} sesiones "
          "desde 2026-10-21 (no es el shadow log)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
