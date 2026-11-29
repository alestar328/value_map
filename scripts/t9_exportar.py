"""T9 · Exporta las notas a ficheros estáticos para el mapa (web/public/data).

Uso (desde WSL):
    python scripts/t9_exportar.py                    # último mes con notas
    python scripts/t9_exportar.py --periodo 2026-11

Decisión del usuario: el mapa no consulta Supabase; lee estos ficheros, así la
BD sigue cerrada (RLS sin políticas) y no hay claves en el navegador. Escribe:

    web/public/data/periodos.json              meses disponibles (el último primero)
    web/public/data/<AAAA-MM>/barrios.geojson  nota por barrio
    web/public/data/<AAAA-MM>/hexagonos.geojson nota por hexágono
    web/public/data/<AAAA-MM>/meta.json        pesos, bloques, contexto municipal y atribuciones

Cada polígono lleva las notas aplanadas para que MapLibre las lea con
expresiones: `s_<bloque>` (0-100, con un decimal) y `c_<bloque>` (alta, media
o baja). Solo se exporta lo calculado por T8; nunca datos personales ni texto
de noticias.
"""

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "public" / "data"
PRIVADO = ROOT / "web" / "datos"   # solo para la API (T10); no se sirve
TZ = ZoneInfo("Europe/Madrid")
BLOQUES = ["total", "seguridad", "ruido", "trafico", "servicios", "entorno", "dinamica", "ocupaciones"]
DECIMALES = 6          # ~10 cm: de sobra para hexágonos de 175 m
SIMPLIFICAR = 0.00002  # grados (~2 m) para los contornos de barrio

# El mapa base no está en `sources` (no es un dato del índice).
ATRIBUCION_MAPA_BASE = "Mapa base: Institut Cartogràfic i Geològic de Catalunya (ICGC), CC BY 4.0"


def aplanar(notas: dict[str, tuple[float, str]]) -> dict:
    """{'ruido': (61.234, 'alta')} → {'s_ruido': 61.2, 'c_ruido': 'alta'}."""
    out = {}
    for b in BLOQUES:
        if b in notas:
            v, c = notas[b]
            out[f"s_{b}"] = round(float(v), 1)
            out[f"c_{b}"] = c
    return out


def feature(geom: dict, props: dict) -> dict:
    return {"type": "Feature", "geometry": geom, "properties": props}


def coleccion(features: list[dict]) -> dict:
    return {"type": "FeatureCollection", "features": features}


def agrupar(filas) -> dict:
    """(clave, bloque, nota, confianza) → clave → bloque → (nota, confianza)."""
    out: dict = {}
    for k, b, v, c in filas:
        out.setdefault(k, {})[b] = (float(v), c)
    return out


def contexto_municipal(filas) -> dict:
    """Delitos de Interior (T6) por ciudad: último año completo y variación.

    filas: (ciudad, periodo_inicio, periodo_fin, valor) de `delitos_total`.
    Solo cuentan los acumulados de año completo (enero-diciembre).
    """
    anual: dict[str, dict[int, float]] = {}
    for city, ini, fin, v in filas:
        if ini.month == 1 and ini.day == 1 and fin.month == 12 and fin.day == 31 and ini.year == fin.year:
            anual.setdefault(city, {})[ini.year] = float(v)
    out = {}
    for city, por_año in anual.items():
        ult = max(por_año)
        d = {"año": ult, "delitos": int(por_año[ult])}
        if ult - 1 in por_año and por_año[ult - 1]:
            d["variacion_pct"] = round(100 * (por_año[ult] / por_año[ult - 1] - 1), 1)
        out[city] = d
    return out


def rango(años: list[int]) -> str | None:
    if not años:
        return None
    return str(años[0]) if len(años) == 1 else f"{min(años)}-{max(años)}"


def ventanas(con, fin_mes: date) -> dict:
    """Años de datos que usó T8 en cada bloque, para la leyenda del mapa ("¿Qué mide?").
    Repite las reglas de T8 (últimos `ventana_años` años anuales; dinámica según su config)."""
    import t8_indice as t8

    cfg = t8.read_pesos()
    n = cfg["ventana_años"]

    def ultimos(metric: str) -> list[int]:
        rows = con.run(
            "select distinct extract(year from period_start)::int from indicators where metric = :m "
            "and period_end < :f and period_end - period_start > 360 order by 1 desc", m=metric, f=fin_mes)
        return sorted(r[0] for r in rows[:n])

    def fecha(metric: str) -> str | None:
        r = con.run("select max(period_end) from indicators where metric = :m and period_end < :f",
                    m=metric, f=fin_mes)[0][0]
        return f"{r:%m/%Y}" if r else None

    _, din = t8.crecimiento_barrio(con, fin_mes - timedelta(days=1), cfg["dinamica"])
    ruido = con.run("select max(extract(year from period_start))::int from indicators "
                    "where metric = 'lden_db' and period_end < :f", f=fin_mes)[0][0]
    return {
        "seguridad": rango(ultimos("gub_seguridad_total_x1000")),
        "entorno": rango(ultimos("gub_civismo_total_x1000")),
        "ocupaciones": rango(ultimos("gub_ocupaciones_x1000")),
        "trafico": rango(ultimos("accidentes")),
        "ruido": str(ruido) if ruido else None,
        "servicios": fecha("dist_bus_m"),
        "dinamica": din or None,
        "noticias_min_meses": cfg["seguridad"]["noticias_min_meses"],
        "noticias_peso": cfg["seguridad"]["noticias_peso"],
        "ventana_años": n,
        "trafico_minimo_sucesos": cfg["trafico_minimo_sucesos"],
        "dinamica_min_contratos": cfg["dinamica"]["min_contratos"],
    }


def contexto_alquiler(filas) -> dict:
    """Alquiler medio anual (€/mes) por ciudad: último año y variación sobre el anterior."""
    anual: dict[str, dict[int, float]] = {}
    for city, ini, fin, v in filas:
        if ini.month == 1 and ini.day == 1 and fin.month == 12 and fin.day == 31:
            anual.setdefault(city, {})[ini.year] = float(v)
    out = {}
    for city, por_año in anual.items():
        ult = max(por_año)
        d = {"año": ult, "eur_mes": round(por_año[ult])}
        if por_año.get(ult - 1):
            d["variacion_pct"] = round(100 * (por_año[ult] / por_año[ult - 1] - 1), 1)
        out[city] = d
    return out


def periodos_disponibles(carpeta: Path) -> list[str]:
    return sorted((p.name for p in carpeta.iterdir() if p.is_dir() and len(p.name) == 7), reverse=True)


def escribir(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    path.write_text(txt, encoding="utf-8")
    return len(txt.encode())


def exportar(con, periodo: date, out: Path = OUT, privado: Path | None = PRIVADO) -> dict:
    p = periodo.isoformat()
    hex_notas = agrupar(con.run(
        "select h3, block, score, confidence from scores where period = :p", p=p))
    if not hex_notas:
        raise ValueError(f"No hay notas para {periodo:%Y-%m}: ejecuta antes t8_indice.py --apply")
    bar_notas = agrupar(con.run(
        "select neighbourhood_id, block, score, confidence from neighbourhood_scores where period = :p", p=p))
    version = con.run("select distinct weights_version from scores where period = :p", p=p)

    hexes = []
    hex_barrio = {}
    for h, city, nid, nombre, geo in con.run(
        "select z.h3, z.city_code, z.neighbourhood_id, n.name, extensions.st_asgeojson(z.geom, :d) "
        "from zones z left join neighbourhoods n on n.id = z.neighbourhood_id order by z.h3", d=DECIMALES
    ):
        hex_barrio[h] = nid
        if h in hex_notas:
            hexes.append(feature(json.loads(geo), {"id": h, "ciudad": city, "barrio": nombre,
                                                   **aplanar(hex_notas[h])}))
    barrios = []
    for nid, city, nombre, geo in con.run(
        "select id, city_code, name, extensions.st_asgeojson("
        "extensions.st_simplifypreservetopology(geom, :tol), :d) from neighbourhoods order by id",
        tol=SIMPLIFICAR, d=DECIMALES,
    ):
        if nid in bar_notas:
            barrios.append(feature(json.loads(geo), {"id": nid, "ciudad": city, "barrio": nombre,
                                                     **aplanar(bar_notas[nid])}))

    bloques = {}
    for city in sorted({f["properties"]["ciudad"] for f in hexes}):
        bloques[city] = [b for b in BLOQUES if any(
            f"s_{b}" in f["properties"] for f in hexes if f["properties"]["ciudad"] == city)]
    # Las noticias (T7) aún no entran en la nota y de ellas solo se guardan metadatos.
    atribuciones = sorted({a for (a,) in con.run(
        "select distinct attribution from sources "
        "where slug not like 'rss\\_%' and slug <> 'noticias_clasificadas'")} | {ATRIBUCION_MAPA_BASE})
    meta = {
        "periodo": f"{periodo:%Y-%m}",
        "pesos": version[0][0] if len(version) == 1 else [v for (v,) in version],
        "generado": datetime.now(TZ).isoformat(timespec="seconds"),
        "bloques": bloques,
        "contexto_municipal": contexto_municipal(con.run(
            "select city_code, period_start, period_end, value from indicators "
            "where metric = 'delitos_total' and city_code is not null")),
        "atribuciones": atribuciones,
    }
    # Alquiler medio de la ciudad (T11, Incasòl): último año publicado hasta el mes calculado.
    fin_mes = date(periodo.year + periodo.month // 12, periodo.month % 12 + 1, 1)
    meta["ventanas"] = ventanas(con, fin_mes)
    for city, d in contexto_alquiler(con.run(
        "select city_code, period_start, period_end, value from indicators "
        "where metric = 'incasol_lloguer_eur_mes' and city_code is not null and period_end < :f",
        f=fin_mes,
    )).items():
        meta["contexto_municipal"].setdefault(city, {})["alquiler"] = d

    d = out / f"{periodo:%Y-%m}"
    tam = {
        "hexagonos.geojson": escribir(d / "hexagonos.geojson", coleccion(hexes)),
        "barrios.geojson": escribir(d / "barrios.geojson", coleccion(barrios)),
        "meta.json": escribir(d / "meta.json", meta),
    }
    escribir(out / "periodos.json", periodos_disponibles(out))

    # T10 · Copia privada para la API (/api/score y /api/ficha): no se sirve como
    # fichero estático; solo la leen las funciones del servidor.
    if privado is not None:
        zonas = {
            "meta": meta,
            "hex": {f["properties"]["id"]: {"ciudad": f["properties"]["ciudad"],
                                            "barrio": hex_barrio.get(f["properties"]["id"]),
                                            "notas": compactar(hex_notas[f["properties"]["id"]])}
                    for f in hexes},
            "barrios": {str(f["properties"]["id"]): {"nombre": f["properties"]["barrio"],
                                                     "ciudad": f["properties"]["ciudad"],
                                                     "notas": compactar(bar_notas[f["properties"]["id"]])}
                        for f in barrios},
        }
        tam["privado/zonas.json"] = escribir(privado / f"{periodo:%Y-%m}" / "zonas.json", zonas)
        escribir(privado / "actual.json", {"periodo": periodos_disponibles(privado)[0]})
    return {"hexagonos": len(hexes), "barrios": len(barrios), "bytes": tam, "bloques": bloques}


def compactar(notas: dict[str, tuple[float, str]]) -> dict:
    """{'ruido': (61.234, 'alta')} → {'ruido': [61.2, 'alta']} en el orden de BLOQUES."""
    return {b: [round(float(notas[b][0]), 1), notas[b][1]] for b in BLOQUES if b in notas}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--periodo", help="mes AAAA-MM (por defecto, el último con notas)")
    args = parser.parse_args(argv)

    from db import connect

    con = connect()
    try:
        if args.periodo:
            y, m = map(int, args.periodo.split("-"))
            periodo = date(y, m, 1)
        else:
            periodo = con.run("select max(period) from scores")[0][0]
            if periodo is None:
                print("No hay notas en la BD: ejecuta antes t8_indice.py --apply")
                return 1
        r = exportar(con, periodo)
        print(f"{periodo:%Y-%m}: {r['hexagonos']} hexágonos, {r['barrios']} barrios; bloques {r['bloques']}")
        for f, b in r["bytes"].items():
            print(f"   {f}: {b / 1024:.0f} KB")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
