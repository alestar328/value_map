"""T2 · Límites de barrios y cuadrícula H3 (res. 9) de Barcelona y Sabadell.

Uso (desde WSL):
    python scripts/t2_cuadricula.py            # carga en una transacción y deshace
    python scripts/t2_cuadricula.py --apply    # carga y confirma

- Barcelona: 73 barrios oficiales (Open Data BCN, CC BY 4.0). Se descargan a
  data/raw/bcn_barris/ si no están.
- Sabadell: 40 barrios de OpenStreetMap (ODbL), **provisionales** hasta tener
  los 45 oficiales del Ayuntamiento. Fichero en data/raw/sbd_barris_osm/.

Cada hexágono que toca un barrio entra en `zones` y se asigna al barrio con
el que comparte más superficie. Volver a ejecutar actualiza; los barrios que
ya no están en la fuente se borran, pero los hexágonos nunca (los sucesos y
notas cuelgan de ellos).
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import h3
import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import MultiPolygon, Polygon, shape

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RES = 9

BCN = {
    "slug": "bcn_barris",
    "title": "Unitats administratives de la ciutat de Barcelona: BarcelonaCiutat_Barris.csv",
    "url": "https://opendata-ajuntament.barcelona.cat/data/dataset/"
    "808daafa-d9ce-48c0-925a-fa5afdb1ed41/resource/"
    "b21fa550-56ea-4f4c-9adc-b8009381896e/download",
    "license": "CC BY 4.0",
    "attribution": "Ajuntament de Barcelona, Open Data BCN",
    "path": RAW / "bcn_barris" / "BarcelonaCiutat_Barris.csv",
}
SBD = {
    "slug": "sbd_barris_osm",
    "title": "Barris de Sabadell (OpenStreetMap, provisional)",
    "url": "https://www.openstreetmap.org",
    "license": "ODbL 1.0",
    "attribution": "© OpenStreetMap contributors",
    "path": RAW / "sbd_barris_osm" / "barrios.geojson",
}

# Proyección métrica para comparar superficies (ETRS89 / UTM 31N).
_TO_M = Transformer.from_crs(4326, 25831, always_xy=True)


@dataclass(frozen=True)
class Barrio:
    code: str
    name: str
    geom: MultiPolygon  # WGS84 (lon, lat)


@dataclass(frozen=True)
class Celda:
    h3: str
    geom: Polygon  # WGS84 (lon, lat)
    barrio: str  # código del barrio con más superficie compartida


def to_multi(g) -> MultiPolygon:
    if g.geom_type == "Polygon":
        return MultiPolygon([g])
    if g.geom_type == "MultiPolygon":
        return g
    raise ValueError(f"Geometría inesperada: {g.geom_type}")


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def to_m(g, proj: Transformer = _TO_M):
    """WGS84 → metros (por defecto EPSG:25831), para medir superficies."""
    return shapely.transform(g, lambda c: np.column_stack(proj.transform(c[:, 0], c[:, 1])))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Lectura de fuentes ----------------------------------------------------------

def read_bcn(path: Path) -> list[Barrio]:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [
        Barrio(r["codi_barri"], r["nom_barri"], to_multi(wkt.loads(r["geometria_wgs84"])))
        for r in rows
    ]


def read_sbd_osm(path: Path) -> list[Barrio]:
    fc = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for f in fc["features"]:
        name = f["properties"]["name"]
        out.append(Barrio(slugify(name), name, to_multi(shape(f["geometry"]))))
    return out


def check_barrios(barrios: list[Barrio], expected: int) -> None:
    codes = [b.code for b in barrios]
    if len(barrios) != expected:
        raise ValueError(f"Se esperaban {expected} barrios y hay {len(barrios)}")
    if len(set(codes)) != len(codes):
        raise ValueError("Códigos de barrio repetidos")
    bad = [b.name for b in barrios if not b.geom.is_valid]
    if bad:
        raise ValueError(f"Geometrías no válidas: {bad}")


# Cuadrícula -----------------------------------------------------------------

def cell_polygon(cell: str) -> Polygon:
    return Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(cell)])


def cover(barrios: list[Barrio], res: int = RES, proj: Transformer = _TO_M) -> list[Celda]:
    """Hexágonos que tocan algún barrio, asignados al de mayor intersección."""
    cells = set()
    for b in barrios:
        shp = h3.geo_to_h3shape(b.geom.__geo_interface__)
        cells |= set(h3.h3shape_to_cells_experimental(shp, res, contain="overlap"))

    metric = [to_m(b.geom, proj) for b in barrios]
    tree = shapely.STRtree(metric)
    out = []
    for c in sorted(cells):
        poly = cell_polygon(c)
        pm = to_m(poly, proj)
        best, best_area = None, 0.0
        for i in tree.query(pm, predicate="intersects"):
            a = pm.intersection(metric[i]).area
            if a > best_area:
                best, best_area = barrios[i].code, a
        if best is not None:  # descarta los que solo rozan un borde
            out.append(Celda(c, poly, best))
    return out


# Carga en BD ----------------------------------------------------------------

def upsert_source(con, src: dict) -> int:
    digest = sha256(src["path"])
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :license, :attribution, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=src["slug"], title=src["title"], url=src["url"],
        license=src["license"], attribution=src["attribution"], sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run(
        "select id from sources where slug = :slug and sha256 = :sha",
        slug=src["slug"], sha=digest,
    )[0][0]


def load_city(con, city: str, src: dict, barrios: list[Barrio], celdas: list[Celda]) -> dict:
    """Carga una ciudad con dos inserciones en bloque (unnest de arrays)."""
    source_id = upsert_source(con, src)
    rows = con.run(
        "insert into neighbourhoods (city_code, code, name, source_id, geom) "
        "select :city, code, name, :src, extensions.st_geomfromtext(w, 4326) "
        "from unnest(cast(:codes as text[]), cast(:names as text[]), cast(:wkts as text[])) "
        "as u(code, name, w) "
        "on conflict (city_code, code) do update set name = excluded.name, "
        "source_id = excluded.source_id, geom = excluded.geom returning code, id",
        city=city, src=source_id,
        codes=[b.code for b in barrios], names=[b.name for b in barrios],
        wkts=[b.geom.wkt for b in barrios],
    )
    ids = dict(rows)
    removed = con.run(
        "delete from neighbourhoods where city_code = :city "
        "and not (code = any(cast(:codes as text[]))) returning code",
        city=city, codes=list(ids),
    )
    con.run(
        "insert into zones (h3, city_code, neighbourhood_id, geom) "
        "select h, :city, nb, extensions.st_geomfromtext(w, 4326) "
        "from unnest(cast(:hs as text[]), cast(:nbs as bigint[]), cast(:wkts as text[])) "
        "as u(h, nb, w) "
        "on conflict (h3) do update set city_code = excluded.city_code, "
        "neighbourhood_id = excluded.neighbourhood_id, geom = excluded.geom",
        city=city,
        hs=[c.h3 for c in celdas], nbs=[ids[c.barrio] for c in celdas],
        wkts=[c.geom.wkt for c in celdas],
    )
    return {"barrios": len(ids), "barrios_borrados": len(removed), "hexagonos": len(celdas)}


def ensure_bcn_file() -> None:
    if BCN["path"].exists():
        return
    BCN["path"].parent.mkdir(parents=True, exist_ok=True)
    print(f"Descargando {BCN['url']}")
    with urllib.request.urlopen(BCN["url"], timeout=60) as r:
        BCN["path"].write_bytes(r.read())


def prepare() -> dict:
    ensure_bcn_file()
    bcn = read_bcn(BCN["path"])
    check_barrios(bcn, 73)
    sbd = read_sbd_osm(SBD["path"])
    check_barrios(sbd, 40)
    return {
        "bcn": (BCN, bcn, cover(bcn)),
        "sbd": (SBD, sbd, cover(sbd)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    from db import connect

    data = prepare()
    con = connect()
    try:
        con.run("begin")
        try:
            for city, (src, barrios, celdas) in data.items():
                print(city, load_city(con, city, src, barrios, celdas))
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
