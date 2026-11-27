"""Tests de T3: estadísticas de ruido por hexágono y carga en BD."""

import os
import re

import h3
import numpy as np
import pytest
import rasterio
from rasterio.io import MemoryFile
from rasterio.transform import from_origin

import t3_ruido_bcn as t

CELL = h3.latlng_to_cell(41.3874, 2.1686, 9)  # plaça de Catalunya
NODATA = -3.4028234663852886e38


def synthetic(fill, cell=CELL, margin=200.0):
    """Ráster 2 m en EPSG:25831 que cubre el hexágono; `fill(x, y)` da los dB."""
    poly = t.cell_polygon_m(cell)
    minx, miny, maxx, maxy = poly.bounds
    minx, miny, maxx, maxy = minx - margin, miny - margin, maxx + margin, maxy + margin
    w, h = int((maxx - minx) / 2), int((maxy - miny) / 2)
    xs = minx + 1 + 2 * np.arange(w)
    ys = maxy - 1 - 2 * np.arange(h)
    X, Y = np.meshgrid(xs, ys)
    data = fill(X, Y).astype("float32")
    mem = MemoryFile()
    with mem.open(driver="GTiff", width=w, height=h, count=1, dtype="float32",
                  crs="EPSG:25831", transform=from_origin(minx, maxy, 2, 2), nodata=NODATA) as ds:
        ds.write(data, 1)
    return mem, poly


def test_media_energetica():
    assert t.energetic_mean([60, 60]) == pytest.approx(60)
    assert t.energetic_mean([60, 70]) == pytest.approx(67.4, abs=0.05)
    assert t.energetic_mean(np.array([50], dtype="float32")) == pytest.approx(50)


def test_nivel_constante():
    mem, _ = synthetic(lambda X, Y: np.full(X.shape, 70.0))
    with mem.open() as ds:
        st = t.zone_stats(ds, [CELL], 65)[CELL]
    assert st.db == pytest.approx(70, abs=0.01)
    assert st.pct_sup == 100
    assert st.cobertura_pct == pytest.approx(100, abs=2)


def test_ceros_y_nodata_no_cuentan_pero_bajan_la_cobertura():
    cx = t.cell_polygon_m(CELL).centroid.x

    def fill(X, Y):
        a = np.where(X < cx, 60.0, 0.0)  # mitad oeste 60 dB, mitad este ceros
        a[:5, :] = NODATA
        return a

    mem, _ = synthetic(fill)
    with mem.open() as ds:
        st = t.zone_stats(ds, [CELL], 55)[CELL]
    assert st.db == pytest.approx(60, abs=0.01)  # los ceros no arrastran la media
    assert st.pct_sup == 100
    assert 45 < st.cobertura_pct < 55


def test_mitad_y_mitad_media_energetica_y_superficie_sobre_umbral():
    cx = t.cell_polygon_m(CELL).centroid.x
    mem, _ = synthetic(lambda X, Y: np.where(X < cx, 60.0, 70.0))
    with mem.open() as ds:
        st = t.zone_stats(ds, [CELL], 65)[CELL]
    assert st.db == pytest.approx(67.4, abs=0.1)
    assert 45 < st.pct_sup < 55


def test_hexagono_fuera_del_raster_se_omite():
    lejos = h3.latlng_to_cell(41.45, 2.25, 9)  # a ~10 km del ráster sintético
    mem, _ = synthetic(lambda X, Y: np.full(X.shape, 70.0))
    with mem.open() as ds:
        assert lejos not in t.zone_stats(ds, [CELL, lejos], 65)


def test_nombres_de_metrica_validos_para_la_bd():
    st = t.Stats(60.0, 10.0, 90.0)
    for r in t.RASTERS:
        for m in t.metrics(r, st):
            assert re.fullmatch(r"[a-z0-9_]+", m)


# Datos reales -----------------------------------------------------------------

SAMPLE = sorted(h3.grid_disk(CELL, 3))  # 37 hexágonos del centro


@pytest.fixture(scope="module")
def real():
    if not all(r.path.exists() for r in t.RASTERS):
        pytest.skip("Faltan los rásters de data/raw/bcn_soroll")
    return t.compute(SAMPLE)


def test_raster_real_valores_plausibles(real):
    for ind in ("lden", "ln"):
        assert len(real[ind]) == len(SAMPLE)
        for st in real[ind].values():
            assert 30 < st.db < 90
            assert 0 <= st.pct_sup <= 100 and 0 < st.cobertura_pct <= 100


def test_raster_real_noche_mas_tranquila_que_lden(real):
    for c in SAMPLE:
        assert real["ln"][c].db < real["lden"][c].db


# Carga en BD (con rollback) ---------------------------------------------------

@pytest.fixture(scope="module")
def con(real):
    from dotenv import load_dotenv

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    c = connect()
    have = {r[0] for r in c.run("select h3 from zones where h3 = any(cast(:hs as text[]))", hs=SAMPLE)}
    if have != set(SAMPLE):
        c.close()
        pytest.skip("Las zonas de BCN no están cargadas (T2)")
    c.run("begin")
    try:
        yield c
    finally:
        c.run("rollback")
        c.close()


def count(con):
    return con.run(
        "select count(*) from indicators where block = 'ruido' and h3 = any(cast(:hs as text[]))",
        hs=SAMPLE,
    )[0][0]


@pytest.mark.db
def test_carga_e_idempotencia(con, real):
    before = count(con)
    n = sum(t.load(con, r, real[r.ind]) for r in t.RASTERS)
    assert n == len(SAMPLE) * 6
    after = count(con)
    assert after - before <= n
    sum(t.load(con, r, real[r.ind]) for r in t.RASTERS)
    assert count(con) == after


@pytest.mark.db
def test_carga_guarda_valor_y_periodo(con, real):
    for r in t.RASTERS:
        t.load(con, r, real[r.ind])
    row = con.run(
        "select value, cast(period_start as text), cast(period_end as text) from indicators "
        "where h3 = :h and metric = 'lden_db'",
        h=CELL,
    )
    assert row == [[pytest.approx(real["lden"][CELL].db), "2022-01-01", "2022-12-31"]]
