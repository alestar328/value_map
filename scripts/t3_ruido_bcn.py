"""T3 · Ruido de Barcelona por hexágono, a partir del Mapa Estratègic de Soroll 2022.

Uso (desde WSL):
    python scripts/t3_ruido_bcn.py            # calcula, carga y deshace
    python scripts/t3_ruido_bcn.py --apply    # calcula, carga y confirma

Fuente: rásters "Total" Lden y Nit (Ln) del MER 2022 (Open Data BCN, CC BY 4.0),
2 m de resolución, en dB(A), EPSG:25831. Por tramo de calle solo existe el MER
2017, en franjas de 5 dB; se eligió el ráster 2022 por ser más reciente y exacto.

Para cada hexágono de BCN se usan los píxeles cuyo centro cae dentro y que
tienen valor real (> 0: los ceros son bordes de edificio, no niveles de ruido).
Métricas (bloque "ruido", periodo 2022):
    <ind>_db            media energética: 10·log10(mean(10^(L/10)))
    <ind>_pct_sup_<u>   % de superficie por encima del objetivo de calidad
                        acústica para zonas residenciales (RD 1367/2007):
                        65 dB para Lden (el de día) y 55 dB para Ln
    <ind>_cobertura_pct % del hexágono con dato (para la confianza en T8)
"""

import argparse
import hashlib
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import h3
import numpy as np
import rasterio
import rasterio.features
import rasterio.windows
import shapely
from pyproj import Transformer
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "bcn_soroll"
BASE = (
    "https://opendata-ajuntament.barcelona.cat/data/dataset/"
    "f145d533-7e97-454c-813c-ebba0ebd6727/resource/"
)
PERIOD = ("2022-01-01", "2022-12-31")
_TO_M = Transformer.from_crs(4326, 25831, always_xy=True)


@dataclass(frozen=True)
class Raster:
    ind: str  # prefijo de la métrica
    umbral: int  # dB, objetivo de calidad acústica
    slug: str
    title: str
    url: str
    path: Path


RASTERS = [
    Raster(
        "lden", 65, "bcn_soroll_2022_lden",
        "MER Barcelona 2022, ràster Total Lden",
        BASE + "d2f7a1bd-72eb-4330-b118-a8a9b8afab9c/download/"
        "2022_raster_total_lden_mapa_estrategic_soroll_bcn.gpkg",
        RAW / "2022_raster_total_lden.gpkg",
    ),
    Raster(
        "ln", 55, "bcn_soroll_2022_ln",
        "MER Barcelona 2022, ràster Total Nit (Ln)",
        BASE + "994e7648-1d5c-4b1e-8188-6ad2dfae3e12/download/"
        "2022_raster_total_nit_mapa_estrategic_soroll_bcn.gpkg",
        RAW / "2022_raster_total_nit.gpkg",
    ),
]
LICENSE = "CC BY 4.0"
ATTRIBUTION = "Ajuntament de Barcelona, Mapa Estratègic de Soroll 2022 (Open Data BCN)"


@dataclass(frozen=True)
class Stats:
    db: float
    pct_sup: float
    cobertura_pct: float


def energetic_mean(levels: np.ndarray) -> float:
    """Media energética en dB: así se promedia el ruido (no la media simple)."""
    levels = np.asarray(levels, dtype=np.float64)
    return float(10 * np.log10(np.mean(10 ** (levels / 10))))


def cell_polygon_m(cell: str) -> Polygon:
    pts = [_TO_M.transform(lng, lat) for lat, lng in h3.cell_to_boundary(cell)]
    return Polygon(pts)


def zone_stats(ds, cells: list[str], umbral: float) -> dict[str, Stats]:
    """Estadísticas por hexágono sobre un ráster abierto en EPSG:25831."""
    nodata = ds.nodata
    full = rasterio.windows.Window(0, 0, ds.width, ds.height)
    out = {}
    for cell in cells:
        poly = cell_polygon_m(cell)
        try:
            win = rasterio.windows.from_bounds(*poly.bounds, transform=ds.transform)
            win = win.round_offsets().round_lengths().intersection(full)
        except rasterio.errors.WindowError:
            continue  # el hexágono cae fuera del ráster
        data = ds.read(1, window=win)
        inside = rasterio.features.geometry_mask(
            [poly], out_shape=data.shape, transform=ds.window_transform(win), invert=True
        )
        n_inside = int(inside.sum())
        if n_inside == 0:
            continue
        valid = inside & (data > 0)
        if nodata is not None:
            valid &= data != nodata
        vals = data[valid]
        if vals.size == 0:
            continue
        # La cobertura se mide sobre el hexágono entero, aunque salga del ráster.
        px_area = abs(ds.transform.a * ds.transform.e)
        out[cell] = Stats(
            db=round(energetic_mean(vals), 2),
            pct_sup=round(float(np.mean(vals > umbral)) * 100, 2),
            cobertura_pct=round(min(100.0, vals.size * px_area / poly.area * 100), 2),
        )
    return out


def metrics(r: Raster, st: Stats) -> dict[str, float]:
    return {
        f"{r.ind}_db": st.db,
        f"{r.ind}_pct_sup_{r.umbral}": st.pct_sup,
        f"{r.ind}_cobertura_pct": st.cobertura_pct,
    }


# Carga en BD ----------------------------------------------------------------

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def upsert_source(con, r: Raster) -> int:
    digest = sha256(r.path)
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=r.slug, title=r.title, url=r.url, lic=LICENSE, attr=ATTRIBUTION, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run(
        "select id from sources where slug = :slug and sha256 = :sha", slug=r.slug, sha=digest
    )[0][0]


def load(con, r: Raster, stats: dict[str, Stats]) -> int:
    source_id = upsert_source(con, r)
    hs, ms, vs = [], [], []
    for cell, st in stats.items():
        for m, v in metrics(r, st).items():
            hs.append(cell)
            ms.append(m)
            vs.append(v)
    con.run(
        "insert into indicators (h3, block, metric, period_start, period_end, value, source_id) "
        "select h, 'ruido', m, cast(:p0 as date), cast(:p1 as date), v, :src "
        "from unnest(cast(:hs as text[]), cast(:ms as text[]), cast(:vs as float8[])) "
        "as u(h, m, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        p0=PERIOD[0], p1=PERIOD[1], src=source_id, hs=hs, ms=ms, vs=vs,
    )
    return len(hs)


def ensure_files() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for r in RASTERS:
        if not r.path.exists():
            print(f"Descargando {r.url}")
            tmp = r.path.with_suffix(".part")
            with urllib.request.urlopen(r.url, timeout=600) as resp, tmp.open("wb") as f:
                while chunk := resp.read(1 << 20):
                    f.write(chunk)
            tmp.rename(r.path)


def compute(cells: list[str]) -> dict[str, dict[str, Stats]]:
    ensure_files()
    out = {}
    for r in RASTERS:
        with rasterio.open(r.path) as ds:
            if ds.crs.to_epsg() != 25831:
                raise ValueError(f"{r.path.name}: CRS inesperado {ds.crs}")
            out[r.ind] = zone_stats(ds, cells, r.umbral)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    from db import connect

    con = connect()
    try:
        cells = [r[0] for r in con.run("select h3 from zones where city_code = 'bcn' order by h3")]
        if not cells:
            raise RuntimeError("No hay zonas de BCN: ejecuta antes T2")
        stats = compute(cells)
        con.run("begin")
        try:
            for r in RASTERS:
                st = stats[r.ind]
                n = load(con, r, st)
                dbs = [s.db for s in st.values()]
                print(f"{r.ind}: {len(st)}/{len(cells)} hexágonos con dato, {n} indicadores, "
                      f"dB p5/p50/p95 = {np.percentile(dbs, [5, 50, 95]).round(1).tolist()}")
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
