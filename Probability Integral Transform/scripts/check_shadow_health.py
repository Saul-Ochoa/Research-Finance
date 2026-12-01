"""Quick health check of the shadow production (D-041). Reads files only (no database).

    python scripts/check_shadow_health.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shadow import META_SHADOW, estado_shadow  # noqa: E402


def main():
    e = estado_shadow(ROOT / "results" / "PROD")
    print(f"Shadow production · {e['hoy']} (hora NY)")
    if e["ultimo"] is None:
        print("  ❌ Todavía no hay ningún pronóstico shadow.")
    else:
        marca = "✅" if e["sesiones_desde_ultimo"] <= 1 else "⚠️ "
        print(f"  {marca} Último pronóstico exitoso: {e['ultimo']} (hace {e['dias_desde_ultimo']} días, "
              f"{e['sesiones_desde_ultimo']} sesiones NYSE)")
    if e["pendientes"]:
        print(f"  ⏳ Pendientes de evaluar: {', '.join(e['pendientes'])}")
    if e["n_errores"]:
        print(f"  {'❌' if e['errores_7d'] else '⚠️ '} {e['n_errores']} errores en shadow_errors.log "
              f"({len(e['errores_7d'])} en los últimos 7 días). Últimos:")
        for linea in e["ultimos_errores"]:
            print(f"     {linea}")
    else:
        print("  ✅ Sin errores en shadow_errors.log")
    print(f"  📈 shadow_log.csv: {e['filas']} de {META_SHADOW} filas"
          + (f"; faltan {e['faltan']} (fecha estimada: {e['fecha_meta']}, si no se pierde ninguna sesión)"
             if e["faltan"] else " (lectura pre-registrada lista, D-041)"))
    if "tasa_fuera95" in e:
        print(f"     fuera del IC 95 %: {100 * e['tasa_fuera95']:.1f} % de las celdas (esperado 5 %)")
    print(f"  🗓  RUN-007 (notebook, walk-forward): {e['sesiones_run007']} de {e['sesiones_run007_meta']} sesiones "
          "desde 2026-10-21 (no es el shadow log)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
