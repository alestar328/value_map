"""T16 · Exporta los precios de venta reales que usa el comparador de pisos.

Uso (desde WSL):
    python scripts/t16_comparador.py      # lee la BD (no escribe en ella) y guarda el JSON

Escribe web/public/data/comparador.json con el precio medio por m² construido de la
vivienda usada (T12: Registradores, vía Generalitat):
- `hoy`: los últimos 12 meses publicados;
- `serie`: un valor por año natural, para describir lo que ocurrió (no es una predicción).
Solo se exportan periodos con MIN_VENTAS ventas o más (igual que en T13): con pocas
ventas, la media cambia mucho por azar. Sabadell solo tiene dato de toda la ciudad.
No usa nada de la v2 (T14/T15) ni de su reserva de municipios.
"""

import json
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from t12_compravenda import ATTR, PAG
from t13_prueba import MIN_VENTAS

ROOT = Path(__file__).resolve().parent.parent
SALIDA = ROOT / "web" / "public" / "data" / "comparador.json"
TZ = ZoneInfo("Europe/Madrid")
PREFIJO = "registradors_usat_"


def es_año_natural(ini: date, fin: date) -> bool:
    return (ini.month, ini.day, fin.month, fin.day) == (1, 1, 12, 31) and ini.year == fin.year


def montar(filas) -> dict:
    """(ciudad, id de barrio o None, métrica, inicio, fin, valor) → {"ciudades": …, "barrios": …}.

    `hoy` solo se rellena con el periodo más reciente de su ciudad: un barrio sin
    ventas suficientes ahora se queda sin precio, en vez de mostrar uno antiguo.
    """
    datos: dict[tuple, dict] = {}
    for ciudad, barrio, metrica, ini, fin, valor in filas:
        datos.setdefault((ciudad, barrio), {}).setdefault((ini, fin), {})[metrica.removeprefix(PREFIJO)] = float(valor)

    ultimo: dict[str, tuple[date, date]] = {}
    for (ciudad, _), periodos in datos.items():
        for p in periodos:
            if ciudad not in ultimo or p[1] > ultimo[ciudad][1]:
                ultimo[ciudad] = p

    out: dict = {"ciudades": {}, "barrios": {}}
    for (ciudad, barrio), periodos in sorted(datos.items(), key=lambda x: (x[0][0], x[0][1] or 0)):
        bien = {p: v for p, v in periodos.items()
                if v.get("eur_m2") and v.get("vendes", 0) >= MIN_VENTAS}
        serie = {str(ini.year): round(v["eur_m2"], 1)
                 for (ini, fin), v in sorted(bien.items()) if es_año_natural(ini, fin)}
        h = bien.get(ultimo[ciudad])
        hoy = None
        if h:
            ini, fin = ultimo[ciudad]
            hoy = {"eur_m2": round(h["eur_m2"], 1), "ventas": int(h["vendes"]),
                   "m2": round(h["m2"], 1) if h.get("m2") else None,
                   "desde": ini.isoformat(), "hasta": fin.isoformat()}
        x = {"hoy": hoy, "serie": serie}
        if barrio is None:
            out["ciudades"][ciudad] = x
        else:
            out["barrios"][str(barrio)] = {"ciudad": ciudad, **x}
    return out


def main() -> int:
    from db import connect

    con = connect()
    try:
        filas = con.run(
            "select coalesce(n.city_code, i.city_code), n.id, i.metric, i.period_start, i.period_end, i.value "
            "from indicators i left join neighbourhoods n on n.id = i.neighbourhood_id "
            "where i.metric in ('registradors_usat_eur_m2', 'registradors_usat_vendes', 'registradors_usat_m2')")
    finally:
        con.close()
    out = montar(filas)
    if not {"bcn", "sbd"} <= set(out["ciudades"]):
        raise ValueError("Faltan los precios de alguna ciudad: ejecuta antes t12_compravenda.py --apply")
    out = {"generado": datetime.now(TZ).isoformat(timespec="seconds"), "min_ventas": MIN_VENTAS,
           "fuente": ATTR, "url": PAG, **out}
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    con_hoy = sum(1 for b in out["barrios"].values() if b["hoy"])
    print(f"Barrios: {len(out['barrios'])}, con precio actual: {con_hoy}")
    for c, x in out["ciudades"].items():
        print(c, x["hoy"], "años:", min(x["serie"]), "-", max(x["serie"]))
    print(f"Guardado en {SALIDA.relative_to(ROOT)} ({SALIDA.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
