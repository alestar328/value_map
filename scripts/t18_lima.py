"""T18 · Lima: mapa de los 43 distritos de la provincia con notas de servicios.

Uso (desde WSL):
    python scripts/t18_lima.py                      # descarga lo que falte y exporta el mes actual
    python scripts/t18_lima.py --periodo 2026-12
    python scripts/t18_lima.py --refresh            # vuelve a descargar de Overpass

No usa la base de datos. Escribe en carpetas propias, que T9 no toca:
    web/public/data/lima/    (mapa)      web/datos/lima/    (API)

- Distritos: OpenStreetMap (ODbL), con su ubigeo oficial. El Callao es otra provincia
  y no entra, pero sus servicios sí cuentan si son los más cercanos.
- Solo hexágonos urbanizados: con alguna calle residencial, o con al menos 4 vecinos
  que la tengan. La provincia incluye cerros y desierto que falsearían los percentiles.
- Notas: las mismas reglas de T8, con percentiles solo entre zonas de Lima. Hoy solo
  hay servicios, así que la confianza de la nota total es siempre baja.
"""

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

import h3
import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Polygon, mapping
from shapely.ops import polygonize, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))

import t2_cuadricula as t2  # noqa: E402
import t5_servicios_osm as t5  # noqa: E402
import t8_indice as t8  # noqa: E402
import t9_exportar as t9  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "osm_lima"
OUT = ROOT / "web" / "public" / "data" / "lima"
PRIVADO = ROOT / "web" / "datos" / "lima"
CIUDAD = "lim"
N_DISTRITOS = 43
PROJ = Transformer.from_crs(4326, 32718, always_xy=True)  # UTM 18S
TESELAS = (3, 2)  # filas y columnas: la red entera es demasiado grande para una consulta
MIN_VECINOS = 4
ATRIBUCIONES = [
    "© OpenStreetMap contributors (ODbL): distritos, red peatonal y servicios de Lima",
    "Mapa base de Lima: OpenFreeMap © OpenMapTiles, datos de OpenStreetMap",
]

Q_DISTRITOS = """
[out:json][timeout:180];
relation["boundary"="administrative"]["admin_level"="8"]["pe:ubigeo"~"^1501[0-9][0-9]$"](-12.55,-77.25,-11.55,-76.60);
out geom;
"""
Q_CALLES = """
[out:json][timeout:300];
way["highway"~"^(residential|living_street)$"]({bbox});
out skel qt;
"""


# Distritos y zonas -------------------------------------------------------------

def poligono(rel: dict):
    """Relación de OSM (out geom) → MultiPolygon, con los huecos restados."""
    def unir(interior: bool):
        lineas = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
                  for m in rel["members"]
                  if m["type"] == "way" and m.get("geometry") and (m.get("role") == "inner") == interior]
        return unary_union(list(polygonize(unary_union(lineas)))) if lineas else Polygon()

    g = unir(False).difference(unir(True))
    if g.is_empty:
        raise ValueError(f"Contorno sin cerrar: {rel['tags'].get('name')}")
    return t2.to_multi(g)


def leer_distritos(path: Path) -> list[t2.Barrio]:
    rels = json.loads(path.read_text(encoding="utf-8"))["elements"]
    out = [t2.Barrio(r["tags"]["pe:ubigeo"], r["tags"]["name"], poligono(r)) for r in rels]
    out.sort(key=lambda b: b.code)
    t2.check_barrios(out, N_DISTRITOS)
    return out


def urbanizadas(celdas: set[str], con_calle: set[str], minimo: int = MIN_VECINOS) -> set[str]:
    """Celdas con calle residencial, más las rodeadas por ellas (parques, avenidas...)."""
    base = celdas & con_calle
    return base | {c for c in celdas - base
                   if sum(v in base for v in h3.grid_disk(c, 1) if v != c) >= minimo}


def reparto(celdas: list[t2.Celda], distritos: list[t2.Barrio]) -> dict[str, t8.Hex]:
    """Parte de cada hexágono que cae en cada distrito (como la consulta PostGIS de T8)."""
    metric = [t2.to_m(b.geom, PROJ) for b in distritos]
    tree = shapely.STRtree(metric)
    out = {}
    for c in celdas:
        pm = t2.to_m(c.geom, PROJ)
        partes = [(int(distritos[i].code), metric[i].intersection(pm).area / pm.area)
                  for i in tree.query(pm, predicate="intersects")]
        partes = [(n, s) for n, s in partes if s > 0]
        out[c.h3] = t8.Hex(c.h3, CIUDAD, min(1.0, sum(s for _, s in partes)), partes)
    return out


# Descarga ----------------------------------------------------------------------

def teselas(s: float, w: float, n: float, e: float, filas: int, cols: int) -> list[str]:
    dy, dx = (n - s) / filas, (e - w) / cols
    return [f"{s + i * dy:.5f},{w + j * dx:.5f},{s + (i + 1) * dy:.5f},{w + (j + 1) * dx:.5f}"
            for i in range(filas) for j in range(cols)]


def descargar(q: str, path: Path, refresh: bool) -> Path:
    if refresh or not path.exists():
        print(f"Overpass: {path.name}", flush=True)
        t5.overpass(q, path)
    return path


def leer_elementos(paths: list[Path]) -> list[dict]:
    """Une las teselas sin repetir elementos (las vías que las cruzan salen en varias)."""
    vistos, out = set(), []
    for p in paths:
        for e in json.loads(p.read_text(encoding="utf-8"))["elements"]:
            k = (e["type"], e["id"])
            if k not in vistos:
                vistos.add(k)
                out.append(e)
    return out


# Cálculo y exportación ----------------------------------------------------------

def preparar(refresh: bool) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    distritos = leer_distritos(descargar(Q_DISTRITOS, RAW / "distritos.json", refresh))
    todas = t2.cover(distritos, proj=PROJ)
    s, w, n, e = map(float, t5.bbox([c.h3 for c in todas]).split(","))
    cajas = teselas(s, w, n, e, *TESELAS)
    f_red = [descargar(t5.Q_RED.format(hw=t5._HW_EXCLUIDAS, bbox=b), RAW / f"red_{i}.json", refresh)
             for i, b in enumerate(cajas)]
    f_calles = [descargar(Q_CALLES.format(bbox=b), RAW / f"calles_{i}.json", refresh)
                for i, b in enumerate(cajas)]
    f_pois = descargar(t5.Q_POIS.format(bbox=f"{s},{w},{n},{e}"), RAW / "pois.json", refresh)

    elementos = leer_elementos(f_red)
    nodos_calle = {x for v in leer_elementos(f_calles) for x in v["nodes"]}
    con_calle = {h3.latlng_to_cell(x["lat"], x["lon"], t2.RES)
                 for x in elementos if x["type"] == "node" and x["id"] in nodos_calle}
    usar = urbanizadas({c.h3 for c in todas}, con_calle)
    celdas = [c for c in todas if c.h3 in usar]

    red = t5.build_red(elementos, PROJ)
    del elementos
    pois = t5.pois_por_categoria(json.loads(f_pois.read_text(encoding="utf-8"))["elements"])
    origen = t5.to_m(np.array([h3.cell_to_latlng(c.h3)[::-1] for c in celdas]), PROJ)
    servicios = {}
    for cat in t5.CATEGORIAS:
        d = t5.distancias(red, origen, t5.to_m(pois[cat], PROJ) if len(pois[cat]) else pois[cat])
        servicios[f"dist_{cat}_m"] = {c.h3: float(x) for c, x in zip(celdas, d) if np.isfinite(x)}
    return {
        "distritos": distritos, "celdas": celdas, "total_celdas": len(todas), "servicios": servicios,
        "n_pois": {c: len(p) for c, p in pois.items()}, "red": (len(red.xy), len(red.tree_idx)),
        # La fecha más antigua: todas las descargas son, como mínimo, de ese día.
        "fecha_osm": min(t5.osm_date(p) for p in [*f_red, *f_calles, f_pois]),
    }


def calcular(d: dict, cfg: dict):
    hexes = reparto(d["celdas"], d["distritos"])
    datos = t8.Datos(hexes=hexes, lden={}, ln={}, ruido_cob={}, accidentes={}, servicios=d["servicios"],
                     seguridad={}, entorno={}, ocupaciones={}, noticias={}, noticias_meses=0)
    notas = t8.calcular(datos, cfg, t8.vecinos_h3)
    return notas, t8.por_barrio(notas, hexes)


def redondear(geom) -> dict:
    return mapping(shapely.set_precision(geom, 10 ** -t9.DECIMALES))


def distancias_de(h: str, servicios: dict[str, dict[str, float]]) -> dict[str, int]:
    """{'dist_bus_m': {h: 234.6}} → {'d_bus': 230}: metros a pie, redondeados a 10 (comparador)."""
    return {f"d_{m.removeprefix('dist_').removesuffix('_m')}": int(round(v[h], -1))
            for m, v in servicios.items() if h in v}


def exportar(d: dict, notas: dict, por_distrito: dict, periodo: str, version: str,
             out: Path = OUT, privado: Path = PRIVADO) -> dict:
    nombres = {b.code: b.name for b in d["distritos"]}
    celdas = [c for c in d["celdas"] if "total" in notas.get(c.h3, {})]
    hexes = [t9.feature(redondear(c.geom), {"id": c.h3, "ciudad": CIUDAD, "barrio": nombres[c.barrio],
                                            "ubigeo": int(c.barrio), **t9.aplanar(notas[c.h3]),
                                            **distancias_de(c.h3, d["servicios"])}) for c in celdas]
    # El contorno es el del distrito entero, pero la nota solo cuenta su parte urbanizada.
    barrios = [t9.feature(redondear(b.geom.simplify(t9.SIMPLIFICAR)),
                          {"id": int(b.code), "ciudad": CIUDAD, "barrio": b.name,
                           **t9.aplanar(por_distrito[int(b.code)])})
               for b in d["distritos"] if int(b.code) in por_distrito]
    meta = {
        "periodo": periodo, "pesos": version,
        "generado": datetime.now(t9.TZ).isoformat(timespec="seconds"),
        "bloques": {CIUDAD: [b for b in t9.BLOQUES if any(f"s_{b}" in f["properties"] for f in hexes)]},
        "contexto_municipal": {}, "atribuciones": ATRIBUCIONES,
        "ventanas": {"servicios": f"{d['fecha_osm']:%m/%Y}"},
    }
    carpeta = out / periodo
    tam = {"hexagonos.geojson": t9.escribir(carpeta / "hexagonos.geojson", t9.coleccion(hexes)),
           "barrios.geojson": t9.escribir(carpeta / "barrios.geojson", t9.coleccion(barrios)),
           "meta.json": t9.escribir(carpeta / "meta.json", meta)}
    t9.escribir(out / "periodos.json", t9.periodos_disponibles(out))
    zonas = {
        "meta": meta,
        "hex": {c.h3: {"ciudad": CIUDAD, "barrio": int(c.barrio), "notas": t9.compactar(notas[c.h3])}
                for c in celdas},
        "barrios": {str(f["properties"]["id"]): {
            "nombre": f["properties"]["barrio"], "ciudad": CIUDAD,
            "notas": t9.compactar(por_distrito[f["properties"]["id"]])} for f in barrios},
    }
    tam["privado/zonas.json"] = t9.escribir(privado / periodo / "zonas.json", zonas)
    t9.escribir(privado / "actual.json", {"periodo": t9.periodos_disponibles(privado)[0]})
    return {"hexagonos": len(hexes), "distritos": len(barrios), "bytes": tam}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--periodo", default=f"{date.today():%Y-%m}", help="mes AAAA-MM")
    parser.add_argument("--refresh", action="store_true", help="vuelve a descargar de Overpass")
    args = parser.parse_args(argv)
    t8.mes(args.periodo)  # valida el formato

    cfg = t8.read_pesos()
    d = preparar(args.refresh)
    notas, por_distrito = calcular(d, cfg)
    print(f"OSM {d['fecha_osm']}; {len(d['celdas'])} hexágonos urbanizados de {d['total_celdas']}; "
          f"nodos de red {d['red']}; servicios {d['n_pois']}")
    for m, v in d["servicios"].items():
        x = list(v.values())
        if x:
            print(f"   {m}: mediana {np.median(x):.0f}, p95 {np.percentile(x, 95):.0f}")
    nombres = {int(b.code): b.name for b in d["distritos"]}
    orden = sorted(((bl["total"][0], nombres[n]) for n, bl in por_distrito.items()), reverse=True)
    print("   " + "; ".join(f"{nm} {v:.0f}" for v, nm in orden))
    r = exportar(d, notas, por_distrito, args.periodo, cfg["version"])
    print(f"{args.periodo}: {r['hexagonos']} hexágonos y {r['distritos']} distritos")
    for f, b in r["bytes"].items():
        print(f"   {f}: {b / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
