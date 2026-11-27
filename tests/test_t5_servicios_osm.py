"""Tests de T5: clasificación de servicios, red peatonal, distancias y carga en BD."""

import json
import os

import h3
import numpy as np
import pytest

import t5_servicios_osm as t

# Punto base en Barcelona; la red sintética se construye en metros a partir de él.
LON0, LAT0 = 2.1686, 41.3874
X0, Y0 = t._TO_M.transform(LON0, LAT0)
_FROM_M = t.Transformer.from_crs(25831, 4326, always_xy=True)


def node(i, dx, dy):
    lon, lat = _FROM_M.transform(X0 + dx, Y0 + dy)
    return {"type": "node", "id": i, "lon": lon, "lat": lat}


def way(*ids):
    return {"type": "way", "nodes": list(ids)}


def lonlat(dx, dy):
    return np.array([_FROM_M.transform(X0 + dx, Y0 + dy)])


# Clasificación ------------------------------------------------------------------

@pytest.mark.parametrize("tags,cats", [
    ({"railway": "station", "station": "subway"}, {"metro_tren"}),
    ({"railway": "tram_stop"}, {"metro_tren"}),
    ({"public_transport": "station", "train": "yes"}, {"metro_tren"}),
    ({"public_transport": "station", "bus": "yes"}, {"bus"}),
    ({"highway": "bus_stop"}, {"bus"}),
    ({"amenity": "school"}, {"colegio"}),
    ({"amenity": "clinic"}, {"salud"}),
    ({"healthcare": "centre"}, {"salud"}),
    ({"shop": "supermarket"}, {"supermercado"}),
    ({"shop": "bakery"}, set()),
    ({"railway": "station", "railway:status": "disused"}, set()),
])
def test_categorias(tags, cats):
    assert t.categorias(tags) == cats


def test_pois_usa_center_de_ways_y_salta_sin_coordenadas():
    els = [
        {"type": "node", "lon": 2.1, "lat": 41.4, "tags": {"shop": "supermarket"}},
        {"type": "way", "center": {"lon": 2.2, "lat": 41.5}, "tags": {"amenity": "school"}},
        {"type": "relation", "tags": {"amenity": "school"}},  # sin center
    ]
    p = t.pois_por_categoria(els)
    assert p["supermercado"].tolist() == [[2.1, 41.4]]
    assert p["colegio"].tolist() == [[2.2, 41.5]]
    assert p["bus"].shape == (0, 2)


# Red y distancias ---------------------------------------------------------------

def red_en_L():
    """Camino en L: (0,0) → (500,0) → (500,500). Más una isla suelta lejos."""
    els = [node(1, 0, 0), node(2, 500, 0), node(3, 500, 500),
           node(8, 2000, 2000), node(9, 2010, 2000),
           way(1, 2, 3), way(8, 9)]
    return t.build_red(els)


def test_distancia_va_por_la_red_y_no_en_linea_recta():
    red = red_en_L()
    d = t.distancias(red, t.to_m(lonlat(0, 0)), t.to_m(lonlat(500, 500)))
    assert d[0] == pytest.approx(1000, abs=1)  # en línea recta serían 707 m


def test_distancia_suma_los_tramos_de_acceso_a_la_red():
    red = red_en_L()
    # Origen 30 m al sur del nodo 1; servicio 20 m al este del nodo 3.
    d = t.distancias(red, t.to_m(lonlat(0, -30)), t.to_m(lonlat(520, 500)))
    assert d[0] == pytest.approx(30 + 1000 + 20, abs=1)


def test_multiorigen_elige_el_servicio_mas_cercano():
    red = red_en_L()
    pois = t.to_m(np.vstack([lonlat(500, 500), lonlat(500, 0)]))
    origenes = t.to_m(np.vstack([lonlat(0, 0), lonlat(500, 400)]))
    d = t.distancias(red, origenes, pois)
    assert d == pytest.approx([500, 100], abs=1)


def test_isla_desconectada_no_se_usa_para_enganchar():
    red = red_en_L()
    assert len(red.tree_idx) == 3  # solo el componente mayor
    # Servicio junto a la isla: se engancha a la red principal (nodo 3) en línea recta.
    d = t.distancias(red, t.to_m(lonlat(0, 0)), t.to_m(lonlat(2005, 2000)))
    acceso = np.hypot(2005 - 500, 2000 - 500)
    assert d[0] == pytest.approx(1000 + acceso, abs=1)


def test_sin_servicios_da_infinito():
    red = red_en_L()
    assert np.isinf(t.distancias(red, t.to_m(lonlat(0, 0)), np.empty((0, 2))))[0]


def test_bbox_tiene_margen():
    cell = h3.latlng_to_cell(LAT0, LON0, 9)
    s, w, n, e = map(float, t.bbox([cell]).split(","))
    lat, lng = h3.cell_to_latlng(cell)
    assert s < lat - 0.01 and n > lat + 0.01 and w < lng - 0.01 and e > lng + 0.01


def test_osm_date(tmp_path):
    p = tmp_path / "x.json"
    p.write_text('{"version":0.6,"osm3s":{"timestamp_osm_base":"2026-11-27T00:12:03Z"},"elements":[]}')
    assert str(t.osm_date(p)) == "2026-11-27"


# Datos reales -------------------------------------------------------------------

@pytest.fixture(scope="module", params=["bcn", "sbd"])
def real(request):
    fs = t.files(request.param)
    if not all(p.exists() for p in fs.values()):
        pytest.skip("Faltan los ficheros de data/raw/osm")
    centro = {"bcn": (41.3874, 2.1686), "sbd": (41.5463, 2.1086)}[request.param]
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(*centro, 9), 4))  # 61 hexágonos del centro
    return request.param, cells, t.compute(cells, fs)


def test_real_hay_servicios_de_todos_los_tipos(real):
    city, _, res = real
    minimo = {"bcn": 50, "sbd": 10}[city]
    for cat in t.CATEGORIAS:
        assert res["_n_pois"][cat] >= minimo, (city, cat)


def test_real_centro_tiene_todo_cerca(real):
    city, cells, res = real
    for cat in t.CATEGORIAS:
        d = res[cat]
        assert np.all(np.isfinite(d))
        assert np.median(d) < 1000, (city, cat, np.median(d))


# Carga en BD (con rollback) -----------------------------------------------------

@pytest.fixture(scope="module")
def con():
    from dotenv import load_dotenv

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    c = connect()
    c.run("begin")
    try:
        yield c
    finally:
        c.run("rollback")
        c.close()


@pytest.mark.db
def test_carga_guarda_distancias_finitas_e_idempotente(con, tmp_path):
    cells = [r[0] for r in con.run("select h3 from zones where city_code = 'sbd' order by h3 limit 3")]
    if len(cells) < 3:
        pytest.skip("Las zonas de Sabadell no están cargadas (T2)")
    fs = {"red": tmp_path / "red.json", "pois": tmp_path / "pois.json"}
    meta = '{"osm3s":{"timestamp_osm_base":"2099-01-15T00:00:00Z"},"elements":[]}'
    fs["red"].write_text(meta)
    fs["pois"].write_text(meta + " ")
    res = {cat: np.array([100.0, 250.5, np.inf]) for cat in t.CATEGORIAS}
    n = t.load(con, "sbd", fs, cells, res)
    assert n == 2 * len(t.CATEGORIAS)  # el infinito no se guarda
    t.load(con, "sbd", fs, cells, res)
    rows = con.run(
        "select metric, value from indicators where period_start = '2099-01-15' and h3 = :h "
        "order by metric", h=cells[1],
    )
    assert rows == [[f"dist_{c}_m", 250.5] for c in sorted(t.CATEGORIAS)]
    assert con.run("select count(*) from indicators where period_start = '2099-01-15'")[0][0] == n
