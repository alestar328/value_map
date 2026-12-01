"""T5 · Distancia a pie a los servicios más cercanos (OpenStreetMap), BCN y Sabadell.

Uso (desde WSL):
    python scripts/t5_servicios_osm.py              # calcula, carga y deshace
    python scripts/t5_servicios_osm.py --apply      # calcula, carga y confirma
    python scripts/t5_servicios_osm.py --refresh    # vuelve a descargar de Overpass

Para cada ciudad se descargan de Overpass (con 1 km de margen alrededor de sus
hexágonos, para contar servicios al otro lado del límite municipal):
  - la red peatonal (calles y caminos; sin autopistas ni vías privadas),
  - los servicios: metro/tren/tranvía, bus, colegios, salud y supermercados.
Las respuestas se guardan en data/raw/osm/ y se reutilizan.

Distancia a pie = del centro del hexágono al nodo de la red más cercano
+ camino más corto por la red + del nodo al servicio. Se calcula con un
Dijkstra multiorigen por tipo de servicio (scipy).

Métricas (bloque "servicios", periodo = fecha de los datos OSM), en metros:
    dist_metro_tren_m, dist_bus_m, dist_colegio_m, dist_salud_m, dist_supermercado_m

Licencia: ODbL. Los indicadores son una base de datos derivada de OSM.
"""

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import h3
import numpy as np
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "osm"
OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "value_map-etl/0.1 (indice urbano, datos abiertos)"
MARGEN_GRADOS = 0.012  # ~1 km
LICENSE = "ODbL 1.0"
ATTRIBUTION = "© OpenStreetMap contributors"
CATEGORIAS = ("metro_tren", "bus", "colegio", "salud", "supermercado")

_TO_M = Transformer.from_crs(4326, 25831, always_xy=True)

_HW_EXCLUIDAS = (
    "motorway|motorway_link|trunk|trunk_link|construction|proposed|raceway|"
    "bus_guideway|abandoned|platform|elevator|escape|razed|disused"
)
Q_RED = """
[out:json][timeout:300][maxsize:536870912];
(
  way["highway"]["highway"!~"^({hw})$"]["access"!~"^(no|private)$"]["foot"!~"^(no|private)$"]({bbox});
  way["highway"]["highway"!~"^({hw})$"]["foot"~"^(yes|designated|permissive)$"]({bbox});
  way["highway"~"^trunk(_link)?$"]["sidewalk"~"^(both|left|right|yes)$"]({bbox});
)->.w;
.w out skel qt;
node(w.w);
out skel qt;
"""
Q_POIS = """
[out:json][timeout:300];
(
  nwr["railway"~"^(station|halt|tram_stop)$"]({bbox});
  nwr["public_transport"="station"]({bbox});
  node["highway"="bus_stop"]({bbox});
  nwr["amenity"="school"]({bbox});
  nwr["amenity"~"^(hospital|clinic)$"]({bbox});
  nwr["healthcare"~"^(centre|hospital|clinic)$"]({bbox});
  nwr["shop"="supermarket"]({bbox});
);
out center tags qt;
"""


# Clasificación de servicios -------------------------------------------------

_MODOS_TREN = ("train", "subway", "light_rail", "tram", "monorail", "funicular")


def categorias(tags: dict) -> set[str]:
    out = set()
    rw = tags.get("railway")
    pt = tags.get("public_transport")
    if rw in ("station", "halt", "tram_stop") and "disused" not in tags.get("railway:status", ""):
        out.add("metro_tren")
    if pt == "station":
        if any(tags.get(m) == "yes" for m in _MODOS_TREN) or tags.get("station") in _MODOS_TREN:
            out.add("metro_tren")
        if tags.get("bus") == "yes" or tags.get("amenity") == "bus_station":
            out.add("bus")
    if tags.get("highway") == "bus_stop":
        out.add("bus")
    if tags.get("amenity") == "school":
        out.add("colegio")
    if tags.get("amenity") in ("hospital", "clinic") or tags.get("healthcare") in (
        "centre", "hospital", "clinic"
    ):
        out.add("salud")
    if tags.get("shop") == "supermarket":
        out.add("supermercado")
    return out


def pois_por_categoria(elements: list[dict]) -> dict[str, np.ndarray]:
    """Coordenadas (lon, lat) de los servicios de cada categoría."""
    pts = {c: [] for c in CATEGORIAS}
    for e in elements:
        if e["type"] == "node":
            lon, lat = e.get("lon"), e.get("lat")
        else:
            c = e.get("center") or {}
            lon, lat = c.get("lon"), c.get("lat")
        if lon is None:
            continue
        for cat in categorias(e.get("tags", {})):
            pts[cat].append((lon, lat))
    return {c: np.array(v, dtype=float).reshape(-1, 2) for c, v in pts.items()}


# Red peatonal ---------------------------------------------------------------

@dataclass
class Red:
    xy: np.ndarray  # coordenadas en metros, una fila por nodo
    rows: np.ndarray  # aristas (índices de nodo)
    cols: np.ndarray
    w: np.ndarray  # longitud de cada arista en metros
    tree: cKDTree  # solo nodos del componente conexo mayor
    tree_idx: np.ndarray  # índice de nodo de cada punto del árbol


def to_m(lonlat: np.ndarray, proj: Transformer = _TO_M) -> np.ndarray:
    x, y = proj.transform(lonlat[:, 0], lonlat[:, 1])
    return np.column_stack([x, y])


def build_red(elements: list[dict], proj: Transformer = _TO_M) -> Red:
    ids, coords = [], []
    ways = []
    for e in elements:
        if e["type"] == "node":
            ids.append(e["id"])
            coords.append((e["lon"], e["lat"]))
        elif e["type"] == "way":
            ways.append(e["nodes"])
    index = {nid: i for i, nid in enumerate(ids)}
    xy = to_m(np.array(coords, dtype=float), proj)
    a, b = [], []
    for nodes in ways:
        idx = [index[n] for n in nodes if n in index]
        a.extend(idx[:-1])
        b.extend(idx[1:])
    a, b = np.array(a, dtype=np.int64), np.array(b, dtype=np.int64)
    keep = a != b
    a, b = a[keep], b[keep]
    w = np.hypot(*(xy[a] - xy[b]).T)
    n = len(xy)
    g = coo_matrix((w, (a, b)), shape=(n, n)).tocsr()
    _, labels = connected_components(g, directed=False)
    mayor = np.bincount(labels).argmax()
    tree_idx = np.flatnonzero(labels == mayor)
    return Red(xy, a, b, w, cKDTree(xy[tree_idx]), tree_idx)


def snap(red: Red, pts_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nodo más cercano del componente mayor y distancia en línea recta."""
    d, i = red.tree.query(pts_m)
    return red.tree_idx[i], d


def distancias(red: Red, origen_m: np.ndarray, pois_m: np.ndarray) -> np.ndarray:
    """Distancia a pie desde cada origen al servicio más cercano (metros)."""
    if len(pois_m) == 0:
        return np.full(len(origen_m), np.inf)
    n = len(red.xy)
    sup = n  # nodo ficticio unido a cada servicio con su distancia de acceso
    p_nodo, p_d = snap(red, pois_m)
    rows = np.concatenate([red.rows, red.cols, np.full(len(p_nodo), sup)])
    cols = np.concatenate([red.cols, red.rows, p_nodo])
    w = np.concatenate([red.w, red.w, p_d + 1e-6])  # 0 se interpretaría como sin arista
    g = coo_matrix((w, (rows, cols)), shape=(n + 1, n + 1)).tocsr()
    dist = dijkstra(g, directed=True, indices=sup)
    o_nodo, o_d = snap(red, origen_m)
    return dist[o_nodo] + o_d


# Descarga -------------------------------------------------------------------

def bbox(cells: list[str]) -> str:
    lats, lngs = zip(*(h3.cell_to_latlng(c) for c in cells))
    s, n = min(lats) - MARGEN_GRADOS, max(lats) + MARGEN_GRADOS
    w, e = min(lngs) - MARGEN_GRADOS, max(lngs) + MARGEN_GRADOS
    return f"{s:.5f},{w:.5f},{n:.5f},{e:.5f}"


def overpass(query: str, path: Path, intentos: int = 4) -> None:
    """Descarga una consulta a `path`. Reintenta con espera si el servidor está ocupado."""
    data = urllib.parse.urlencode({"data": query}).encode()
    tmp = path.with_suffix(".part")
    for i in range(intentos):
        req = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or i == intentos - 1:
                raise
            espera = 60 * (i + 1)
            print(f"   Overpass respondió {e.code}; reintento en {espera} s")
            time.sleep(espera)
    doc = json.loads(tmp.read_text(encoding="utf-8"))
    if "remark" in doc and "error" in doc["remark"].lower():
        raise RuntimeError(f"Overpass: {doc['remark']}")  # p. ej. timeout o memoria
    tmp.replace(path)


def files(city: str) -> dict[str, Path]:
    return {"red": RAW / f"{city}_red.json", "pois": RAW / f"{city}_pois.json"}


def ensure_files(city: str, cells: list[str], refresh: bool = False) -> dict[str, Path]:
    RAW.mkdir(parents=True, exist_ok=True)
    fs = files(city)
    bb = bbox(cells)
    for kind, q in (("red", Q_RED.format(hw=_HW_EXCLUIDAS, bbox=bb)),
                    ("pois", Q_POIS.format(bbox=bb))):
        if refresh or not fs[kind].exists():
            print(f"Overpass: {city} {kind} (bbox {bb})")
            overpass(q, fs[kind])
    return fs


def osm_date(path: Path) -> date:
    head = path.read_text(encoding="utf-8")[:2000]
    ts = head.split('"timestamp_osm_base"')[1].split('"')[1]
    return date.fromisoformat(ts[:10])


# Cálculo y carga ------------------------------------------------------------

def compute(cells: list[str], fs: dict[str, Path]) -> dict[str, np.ndarray]:
    red = build_red(json.loads(fs["red"].read_text(encoding="utf-8"))["elements"])
    pois = pois_por_categoria(json.loads(fs["pois"].read_text(encoding="utf-8"))["elements"])
    origen = to_m(np.array([h3.cell_to_latlng(c)[::-1] for c in cells]))
    out = {}
    for cat in CATEGORIAS:
        out[cat] = distancias(red, origen, to_m(pois[cat]) if len(pois[cat]) else pois[cat])
    out["_n_pois"] = {c: len(p) for c, p in pois.items()}
    out["_red"] = (len(red.xy), len(red.tree_idx))
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def upsert_source(con, city: str, fs: dict[str, Path]) -> int:
    # Una fuente por descarga: el hash combina red y servicios.
    digest = hashlib.sha256((sha256(fs["red"]) + sha256(fs["pois"])).encode()).hexdigest()
    slug = f"osm_servicios_{city}"
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=f"OpenStreetMap: red peatonal y servicios ({city}, {osm_date(fs['red'])})",
        url=OVERPASS, lic=LICENSE, attr=ATTRIBUTION, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run(
        "select id from sources where slug = :slug and sha256 = :sha", slug=slug, sha=digest
    )[0][0]


def load(con, city: str, fs: dict[str, Path], cells: list[str], res: dict) -> int:
    source_id = upsert_source(con, city, fs)
    day = osm_date(fs["red"]).isoformat()
    hs, ms, vs = [], [], []
    for cat in CATEGORIAS:
        for c, d in zip(cells, res[cat]):
            if np.isfinite(d):
                hs.append(c)
                ms.append(f"dist_{cat}_m")
                vs.append(round(float(d), 1))
    con.run(
        "insert into indicators (h3, block, metric, period_start, period_end, value, source_id) "
        "select h, 'servicios', m, cast(:d as date), cast(:d as date), v, :src "
        "from unnest(cast(:hs as text[]), cast(:ms as text[]), cast(:vs as float8[])) "
        "as u(h, m, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        d=day, src=source_id, hs=hs, ms=ms, vs=vs,
    )
    return len(hs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    parser.add_argument("--refresh", action="store_true", help="vuelve a descargar de Overpass")
    args = parser.parse_args(argv)

    from db import connect

    con = connect()
    try:
        results = {}
        for city in ("bcn", "sbd"):
            cells = [r[0] for r in con.run(
                "select h3 from zones where city_code = :c order by h3", c=city)]
            if not cells:
                raise RuntimeError(f"No hay zonas de {city}: ejecuta antes T2")
            fs = ensure_files(city, cells, args.refresh)
            results[city] = (cells, fs, compute(cells, fs))
        con.run("begin")
        try:
            for city, (cells, fs, res) in results.items():
                n = load(con, city, fs, cells, res)
                med = {c: int(np.median(res[c])) for c in CATEGORIAS}
                p95 = {c: int(np.percentile(res[c], 95)) for c in CATEGORIAS}
                print(f"{city}: OSM {osm_date(fs['red'])}, nodos red {res['_red']}, "
                      f"servicios {res['_n_pois']}\n   mediana m {med}\n   p95 m {p95}\n"
                      f"   {n} indicadores")
        except Exception:
            con.run("rollback")
            raise
        con.run("commit" if args.apply else "rollback")
        print("Confirmado." if args.apply else "Deshecho (usa --apply para confirmar).")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
