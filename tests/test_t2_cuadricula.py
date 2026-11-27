"""Tests de T2: lectura de barrios, cuadrícula H3 y carga en BD."""

import h3
import pytest
from shapely.geometry import LineString, box
from shapely.ops import unary_union

import t2_cuadricula as t

# Sintéticos -------------------------------------------------------------------

# Dos rectángulos contiguos en el Eixample (lon, lat): A es el doble de ancho que B.
A = t.Barrio("A", "Barrio A", t.to_multi(box(2.150, 41.385, 2.170, 41.395)))
B = t.Barrio("B", "Barrio B", t.to_multi(box(2.170, 41.385, 2.180, 41.395)))


def test_slugify():
    assert t.slugify("la Serra d'en Camaró") == "la-serra-d-en-camaro"
    assert t.slugify("Avinguda - Eixample") == "avinguda-eixample"


def test_to_multi_rechaza_lineas():
    with pytest.raises(ValueError):
        t.to_multi(LineString([(0, 0), (1, 1)]))


def test_check_barrios_cuenta_y_duplicados():
    t.check_barrios([A, B], 2)
    with pytest.raises(ValueError, match="esperaban"):
        t.check_barrios([A], 2)
    with pytest.raises(ValueError, match="repetidos"):
        t.check_barrios([A, A], 2)


def test_cover_cubre_todo_sin_huecos():
    celdas = t.cover([A, B])
    union_c = unary_union([c.geom for c in celdas])
    assert union_c.buffer(1e-9).contains(unary_union([A.geom, B.geom]))
    assert len({c.h3 for c in celdas}) == len(celdas)
    assert all(h3.get_resolution(c.h3) == 9 for c in celdas)


def test_cover_asigna_al_barrio_con_mas_superficie():
    for c in t.cover([A, B]):
        a = t.to_m(c.geom).intersection(t.to_m(A.geom)).area
        b = t.to_m(c.geom).intersection(t.to_m(B.geom)).area
        assert c.barrio == ("A" if a >= b else "B")


def test_cover_poligono_del_hexagono_coincide_con_h3():
    c = t.cover([B])[0]
    assert c.geom.contains(t.cell_polygon(c.h3).centroid)
    lat, lng = h3.cell_to_latlng(c.h3)
    assert c.geom.contains(t.cell_polygon(c.h3)) or c.geom.equals(t.cell_polygon(c.h3))
    assert abs(c.geom.centroid.x - lng) < 1e-4 and abs(c.geom.centroid.y - lat) < 1e-4


# Datos reales -----------------------------------------------------------------

@pytest.fixture(scope="module")
def real():
    if not (t.BCN["path"].exists() and t.SBD["path"].exists()):
        pytest.skip("Faltan los ficheros de data/raw")
    return t.prepare()


@pytest.mark.parametrize("city,n", [("bcn", 73), ("sbd", 40)])
def test_datos_reales_cubren_cada_ciudad(real, city, n):
    _, barrios, celdas = real[city]
    assert len(barrios) == n
    union_b = unary_union([b.geom for b in barrios])
    union_c = unary_union([c.geom for c in celdas])
    assert union_c.buffer(1e-9).contains(union_b)
    codes = {b.code for b in barrios}
    assert {c.barrio for c in celdas} <= codes
    # Todo barrio toca al menos un hexágono (aunque no sea su barrio principal).
    for b in barrios:
        assert any(c.geom.intersects(b.geom) for c in celdas), b.name


def test_bcn_y_sbd_no_comparten_hexagonos(real):
    assert not {c.h3 for c in real["bcn"][2]} & {c.h3 for c in real["sbd"][2]}


# Carga en BD (con rollback) ---------------------------------------------------

@pytest.fixture(scope="module")
def loaded(real):
    from dotenv import load_dotenv
    import os

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    con = connect()
    con.run("begin")
    try:
        stats = {city: t.load_city(con, city, *real[city]) for city in real}
        yield con, stats
    finally:
        con.run("rollback")
        con.close()


@pytest.mark.db
def test_carga_cuenta_barrios_y_hexagonos(loaded, real):
    con, stats = loaded
    for city in ("bcn", "sbd"):
        n_b = con.run("select count(*) from neighbourhoods where city_code = :c", c=city)[0][0]
        n_z = con.run("select count(*) from zones where city_code = :c", c=city)[0][0]
        assert n_b == len(real[city][1])
        assert n_z == len(real[city][2]) == stats[city]["hexagonos"]


@pytest.mark.db
def test_carga_cada_hexagono_toca_su_barrio(loaded):
    con, _ = loaded
    bad = con.run(
        "select count(*) from zones z join neighbourhoods n on n.id = z.neighbourhood_id "
        "where not extensions.st_intersects(z.geom, n.geom) or n.city_code <> z.city_code"
    )[0][0]
    orphans = con.run("select count(*) from zones where neighbourhood_id is null")[0][0]
    assert bad == 0 and orphans == 0


@pytest.mark.db
def test_carga_registra_fuente_con_licencia(loaded):
    con, _ = loaded
    rows = dict(con.run(
        "select slug, license from sources where slug in ('bcn_barris', 'sbd_barris_osm')"
    ))
    assert rows == {"bcn_barris": "CC BY 4.0", "sbd_barris_osm": "ODbL 1.0"}


@pytest.mark.db
def test_carga_es_idempotente(loaded, real):
    con, _ = loaded
    before = con.run("select (select count(*) from neighbourhoods), (select count(*) from zones), "
                     "(select count(*) from sources)")[0]
    again = t.load_city(con, "sbd", *real["sbd"])
    after = con.run("select (select count(*) from neighbourhoods), (select count(*) from zones), "
                    "(select count(*) from sources)")[0]
    assert before == after and again["barrios_borrados"] == 0
