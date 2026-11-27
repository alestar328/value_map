"""Tests de T4: lectura de accidentes, coordenadas, gravedad y carga en BD."""

import os
from datetime import date

import h3
import pytest
from pyproj import Transformer

import t4_accidentes_bcn as t

LON, LAT = 2.1686, 41.3874  # plaça de Catalunya
CELL = h3.latlng_to_cell(LAT, LON, 9)
# Mismo punto en UTM ED50 (EPSG:23031), redondeado al centímetro.
X_ED50, Y_ED50 = (round(v, 2) for v in
                  Transformer.from_crs(4326, 23031, always_xy=True).transform(LON, LAT))


def test_num_acepta_coma_decimal_y_trata_menos_uno_como_vacio():
    assert t._num("429482,03") == pytest.approx(429482.03)
    assert t._num(" 4583236.02 ") == pytest.approx(4583236.02)
    assert t._num("-1") is None and t._num("") is None and t._num(None) is None


def test_lonlat_usa_wgs84_si_esta():
    assert t.lonlat({"Longitud_WGS84": str(LON), "Latitud_WGS84": str(LAT)}) == (LON, LAT)


@pytest.mark.parametrize("x,y", [(X_ED50, Y_ED50), (Y_ED50, X_ED50)])
def test_lonlat_cae_a_utm_ed50_aunque_x_y_esten_cambiadas(x, y):
    row = {"Longitud": "", "Latitud": "", "Coordenada_UTM_X_ED50": str(x), "Coordenada_UTM_Y_ED50": str(y)}
    lon, lat = t.lonlat(row)
    assert h3.latlng_to_cell(lat, lon, 9) == CELL


def test_lonlat_descarta_coordenadas_absurdas():
    # Caso real de 2020: lon/lat sin sentido y UTM a -1.
    row = {"Longitud": "-1.4885764", "Latitud": "0.000009019",
           "Coordenada_UTM_X": "-1", "Coordenada_UTM_Y": "-1"}
    assert t.lonlat(row) is None


@pytest.mark.parametrize("morts,greus,lleus,vict,tipo", [
    ("1", "2", "0", "3", "accidente_mortal"),
    ("0", "1", "3", "4", "accidente_grave"),
    ("0", "0", "2", "2", "accidente_leve"),
    ("0", "0", "0", "0", "accidente_sin_victimas"),
    ("-1", "-1", "-1", "-1", "accidente_sin_victimas"),
])
def test_gravedad(morts, greus, lleus, vict, tipo):
    row = {"Numero_morts": morts, "Numero_lesionats_greus": greus,
           "Numero_lesionats_lleus": lleus, "Numero_victimes": vict}
    assert t.gravedad(row) == tipo


HEADER = ("﻿Numero_expedient,NK_Any,Mes_any,Dia_mes,Hora_dia,Numero_morts,"
          "Numero_lesionats_lleus,Numero_lesionats_greus,Numero_victimes,"
          "Coordenada_UTM_Y_ED50,Coordenada_UTM_X_ED50,Longitud_WGS84,Latitud_WGS84\n")


def test_parse_deduplica_y_cuenta_descartes(tmp_path):
    p = tmp_path / "2024.csv"
    p.write_text(
        HEADER
        + f"2024S000001 ,2024,3,15,10,0,1,0,1,{X_ED50},{Y_ED50},{LON},{LAT}\n"
        + f"2024S000001 ,2024,3,15,10,0,1,0,1,{X_ED50},{Y_ED50},{LON},{LAT}\n"  # repetida
        + "2024S000002,2024,3,16,10,0,1,0,1,-1,-1,,\n"  # sin coordenadas
        + f"2024S000003,2023,12,31,23,0,1,0,1,{X_ED50},{Y_ED50},{LON},{LAT}\n"  # otro año
        + "2024S000004,2024,4,1,8,0,0,1,1,0,0,2.4,41.40\n"  # fuera de BBOX
        + "2024S000005,2024,5,2,9,0,0,1,1,0,0,2.1890,41.3980\n",  # fuera de zonas
        encoding="utf-8",
    )
    acc, st = t.parse(p, 2024, zones={CELL})
    assert acc == [t.Accidente("2024S000001", "accidente_leve", date(2024, 3, 15), CELL)]
    assert st["filas"] == 6 and st["filas_repetidas"] == 1 and st["otro_año"] == 1
    assert st["sin_coordenadas"] == 2 and st["fuera_de_zonas"] == 1


def test_metricas_son_subconjuntos_de_los_tipos():
    for tipos in t.METRICS.values():
        assert set(tipos) <= set(t.TIPOS)


# Datos reales -----------------------------------------------------------------

@pytest.fixture(scope="module")
def real_2024():
    p = t.RAW / "2024.csv"
    if not p.exists():
        pytest.skip("Falta data/raw/bcn_accidents/2024.csv")
    return p


def test_real_2024_se_lee_entero(real_2024):
    # Con todas las celdas como válidas, solo se descartan filas sin datos.
    class Todas(set):
        def __contains__(self, x):
            return True

    acc, st = t.parse(real_2024, 2024, Todas())
    assert st["filas"] == 7536 and len(acc) == 7536
    assert all(h3.get_resolution(a.h3) == 9 for a in acc)
    assert sum(a.tipo == "accidente_mortal" for a in acc) > 0


# Carga en BD (con rollback) ---------------------------------------------------

@pytest.fixture(scope="module")
def con():
    from dotenv import load_dotenv

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    c = connect()
    if not c.run("select count(*) from zones where h3 = :h", h=CELL)[0][0]:
        c.close()
        pytest.skip("Las zonas de BCN no están cargadas (T2)")
    c.run("begin")
    try:
        yield c
    finally:
        c.run("rollback")
        c.close()


@pytest.fixture(scope="module")
def loaded(con, tmp_path_factory):
    p = tmp_path_factory.mktemp("acc") / "2025.csv"
    p.write_text("fichero de prueba", encoding="utf-8")  # sha256 propio
    acc = [
        t.Accidente("T1", "accidente_mortal", date(2025, 1, 2), CELL),
        t.Accidente("T2", "accidente_leve", date(2025, 2, 3), CELL),
        t.Accidente("T3", "accidente_sin_victimas", date(2025, 3, 4), CELL),
    ]
    res = t.load_year(con, 2025, p, acc)
    return p, acc, res


def value(con, metric, h=CELL):
    return con.run(
        "select value from indicators where h3 = :h and metric = :m and period_start = '2025-01-01'",
        h=h, m=metric,
    )[0][0]


@pytest.mark.db
def test_carga_cuenta_por_gravedad(con, loaded):
    assert value(con, "accidentes") == 3
    assert value(con, "accidentes_con_victimas") == 2
    assert value(con, "accidentes_graves_o_mortales") == 1


@pytest.mark.db
def test_carga_pone_cero_en_hexagonos_sin_accidentes(con, loaded):
    n_bcn = con.run("select count(*) from zones where city_code = 'bcn'")[0][0]
    rows = con.run(
        "select count(*), count(*) filter (where value = 0) from indicators "
        "where metric = 'accidentes' and period_start = '2025-01-01'"
    )[0]
    assert rows[0] == n_bcn and rows[1] >= n_bcn - 1


@pytest.mark.db
def test_carga_es_idempotente(con, loaded):
    p, acc, _ = loaded
    n = con.run("select count(*) from raw_events")[0][0]
    t.load_year(con, 2025, p, acc)
    assert con.run("select count(*) from raw_events")[0][0] == n
    assert value(con, "accidentes") == 3
