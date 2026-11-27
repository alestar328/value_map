"""T4 · Accidentes de tráfico de Barcelona (Guardia Urbana) por hexágono.

Uso (desde WSL):
    python scripts/t4_accidentes_bcn.py            # carga y deshace
    python scripts/t4_accidentes_bcn.py --apply    # carga y confirma

Fuente: "Accidents gestionats per la Guàrdia Urbana" (Open Data BCN, CC BY 4.0),
un CSV por año desde 2019. Se descargan a data/raw/bcn_accidents/.

- Coordenadas: se usan Longitud/Latitud (ya en WGS84). Si faltan, se calculan
  desde la UTM ED50 (EPSG:23031), detectando X/Y intercambiadas (2023+).
  Sin coordenadas válidas, el accidente se descarta y se cuenta.
- Un expediente = un accidente. Algunos salen en varias filas (una por causa
  del peatón): se cuentan una vez.
- raw_events guarda solo expediente, tipo por gravedad, fecha y celda H3:
  nunca el punto, la calle ni la hora (RGPD).
- indicators (bloque "trafico", periodo = año) se calculan desde raw_events
  para TODOS los hexágonos de BCN, con 0 donde no hubo accidentes:
      accidentes, accidentes_con_victimas, accidentes_graves_o_mortales
"""

import argparse
import csv
import hashlib
import sys
import urllib.request
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import h3
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "bcn_accidents"
BASE = (
    "https://opendata-ajuntament.barcelona.cat/data/dataset/"
    "e769eb9d-d778-4cd7-9e3a-5858bba49b20/resource/"
)
FILES = {
    2019: "7a376881-0767-4ec2-bb41-12f4b645f1df/download/2019_accidents_gu_bcn.csv",
    2020: "bcfc0866-7e2a-4054-9a93-fb3f371fc5eb/download/2020_accidents_gu_bcn.csv",
    2021: "2b689b1f-5653-4ee8-b378-76ad5a336423/download/2021_accidents_gu_bcn.csv",
    2022: "4d41914e-3121-40ee-9f8a-23c2ffe0d560/download/2022_accidents_gu_bcn.csv",
    2023: "d12c8a6f-feb0-4c3e-bcf1-46b8a8b3d651/download/2023_accidents_gu_bcn.csv",
    2024: "66f5e7e3-045b-4d19-b649-2eaea622ae93/download/2024_accidents_gu_bcn.csv",
    2025: "066d46b1-25be-4f08-b0e0-5a233714bda2/download/2025_accidents_gu_bcn.csv",
}
LICENSE = "CC BY 4.0"
ATTRIBUTION = "Ajuntament de Barcelona, Guàrdia Urbana (Open Data BCN)"
RES = 9

# Caja amplia de Barcelona para descartar coordenadas absurdas (lon, lat).
BBOX = (2.05, 41.31, 2.25, 41.48)
_ED50 = Transformer.from_crs(23031, 4326, always_xy=True)

TIPOS = ("accidente_mortal", "accidente_grave", "accidente_leve", "accidente_sin_victimas")
METRICS = {
    "accidentes": TIPOS,
    "accidentes_con_victimas": TIPOS[:3],
    "accidentes_graves_o_mortales": TIPOS[:2],
}


@dataclass(frozen=True)
class Accidente:
    expediente: str
    tipo: str
    fecha: date
    h3: str


def _num(s: str | None) -> float | None:
    s = (s or "").strip().replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return None if v == -1 else v


def _col(row: dict, prefix: str) -> str | None:
    for k in row:
        if k.strip().lower().startswith(prefix.lower()):
            return row[k]
    return None


def _in_bbox(lon: float | None, lat: float | None) -> bool:
    return (
        lon is not None and lat is not None
        and BBOX[0] < lon < BBOX[2] and BBOX[1] < lat < BBOX[3]
    )


def lonlat(row: dict) -> tuple[float, float] | None:
    lon, lat = _num(_col(row, "Longitud")), _num(_col(row, "Latitud"))
    if _in_bbox(lon, lat):
        return lon, lat
    x, y = _num(_col(row, "Coordenada_UTM_X")), _num(_col(row, "Coordenada_UTM_Y"))
    if x and y:
        if x > y:  # X/Y intercambiadas
            x, y = y, x
        lon, lat = _ED50.transform(x, y)
        if _in_bbox(lon, lat):
            return lon, lat
    return None


def gravedad(row: dict) -> str:
    def n(prefix):
        v = _num(_col(row, prefix))
        return int(v) if v else 0

    if n("Numero_morts") > 0:
        return "accidente_mortal"
    if n("Numero_lesionats_greus") > 0:
        return "accidente_grave"
    if n("Numero_lesionats_lleus") > 0 or n("Numero_victimes") > 0:
        return "accidente_leve"
    return "accidente_sin_victimas"


def parse(path: Path, year: int, zones: set[str]) -> tuple[list[Accidente], Counter]:
    """Lee un CSV anual. Devuelve accidentes únicos y contadores de descartes."""
    stats = Counter()
    seen = set()
    out = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            stats["filas"] += 1
            exp = (_col(row, "Numero_expedient") or "").strip()
            if not exp:
                stats["sin_expediente"] += 1
                continue
            if exp in seen:
                stats["filas_repetidas"] += 1
                continue
            seen.add(exp)
            try:
                d = date(int(_col(row, "NK_Any")), int(_col(row, "Mes_any")), int(_col(row, "Dia_mes")))
            except (TypeError, ValueError):
                stats["sin_fecha"] += 1
                continue
            if d.year != year:
                stats["otro_año"] += 1
                continue
            pt = lonlat(row)
            if pt is None:
                stats["sin_coordenadas"] += 1
                continue
            cell = h3.latlng_to_cell(pt[1], pt[0], RES)
            if cell not in zones:
                stats["fuera_de_zonas"] += 1
                continue
            out.append(Accidente(exp, gravedad(row), d, cell))
    stats["accidentes"] = len(out)
    return out, stats


# Carga en BD ----------------------------------------------------------------

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def upsert_source(con, year: int, path: Path) -> int:
    slug, digest = f"bcn_accidents_gub_{year}", sha256(path)
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=f"Accidents gestionats per la Guàrdia Urbana, {year}",
        url=BASE + FILES[year], lic=LICENSE, attr=ATTRIBUTION, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run(
        "select id from sources where slug = :slug and sha256 = :sha", slug=slug, sha=digest
    )[0][0]


def load_year(con, year: int, path: Path, accidentes: list[Accidente]) -> dict:
    source_id = upsert_source(con, year, path)
    # Si se sustituye el fichero del año (otro sha256), se quitan los sucesos
    # de versiones anteriores para no contarlos dos veces.
    old = con.run(
        "delete from raw_events where source_id in (select id from sources "
        "where slug = :slug and id <> :src) returning id",
        slug=f"bcn_accidents_gub_{year}", src=source_id,
    )
    con.run(
        "insert into raw_events (source_id, external_id, event_type, occurred_on, h3) "
        "select :src, e, t, d, h from unnest(cast(:es as text[]), cast(:ts as text[]), "
        "cast(:ds as date[]), cast(:hs as text[])) as u(e, t, d, h) "
        "on conflict (source_id, external_id) do update set event_type = excluded.event_type, "
        "occurred_on = excluded.occurred_on, h3 = excluded.h3",
        src=source_id,
        es=[a.expediente for a in accidentes], ts=[a.tipo for a in accidentes],
        ds=[a.fecha.isoformat() for a in accidentes], hs=[a.h3 for a in accidentes],
    )
    n_ind = 0
    for metric, tipos in METRICS.items():
        n_ind += len(con.run(
            "insert into indicators (h3, block, metric, period_start, period_end, value, source_id) "
            "select z.h3, 'trafico', :m, cast(:p0 as date), cast(:p1 as date), "
            "count(e.id), :src "
            "from zones z left join raw_events e on e.h3 = z.h3 and e.source_id = :src "
            "and e.event_type = any(cast(:tipos as text[])) "
            "where z.city_code = 'bcn' group by z.h3 "
            "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
            "do update set value = excluded.value, source_id = excluded.source_id "
            "returning 1",
            m=metric, p0=f"{year}-01-01", p1=f"{year}-12-31", src=source_id, tipos=list(tipos),
        ))
    return {"sucesos": len(accidentes), "sucesos_antiguos_borrados": len(old), "indicadores": n_ind}


def ensure_files() -> dict[int, Path]:
    RAW.mkdir(parents=True, exist_ok=True)
    paths = {}
    for year, rel in FILES.items():
        p = RAW / f"{year}.csv"
        if not p.exists():
            print(f"Descargando {year}")
            with urllib.request.urlopen(BASE + rel, timeout=120) as r:
                p.write_bytes(r.read())
        paths[year] = p
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    from db import connect

    paths = ensure_files()
    con = connect()
    try:
        zones = {r[0] for r in con.run("select h3 from zones where city_code = 'bcn'")}
        if not zones:
            raise RuntimeError("No hay zonas de BCN: ejecuta antes T2")
        parsed = {y: parse(p, y, zones) for y, p in paths.items()}
        con.run("begin")
        try:
            for y, (acc, st) in parsed.items():
                res = load_year(con, y, paths[y], acc)
                tipos = Counter(a.tipo for a in acc)
                print(y, dict(st), dict(tipos), res)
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
