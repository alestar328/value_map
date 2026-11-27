"""Test de integración de T1 contra Supabase.

Abre una transacción, ejecuta la migración 0001 si aún no está aplicada,
inserta datos de prueba y comprueba las restricciones. Al terminar hace
rollback: no deja nada en la base de datos.
"""

import hashlib
import os
from pathlib import Path

import h3
import pg8000.exceptions
import pytest

ROOT = Path(__file__).resolve().parent.parent
MIGRATION = ROOT / "db" / "migrations" / "0001_t1_esquema.sql"

pytestmark = pytest.mark.db

# En el mar, a ~50 km de la costa: nunca coincide con zonas reales cargadas (T2).
CELL = h3.latlng_to_cell(41.0, 2.6, 9)
OTHER = next(c for c in h3.grid_disk(CELL, 1) if c != CELL)  # un vecino


def hex_wkt(cell: str) -> str:
    ring = [(lng, lat) for lat, lng in h3.cell_to_boundary(cell)]
    ring.append(ring[0])
    return "POLYGON((" + ", ".join(f"{x} {y}" for x, y in ring) + "))"


@pytest.fixture(scope="module")
def con():
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    c = connect()
    c.run("begin")
    if not c.run("select to_regclass('public.zones') is not null")[0][0]:
        c.execute_simple(MIGRATION.read_text(encoding="utf-8"))
    try:
        yield c
    finally:
        c.run("rollback")
        c.close()


@pytest.fixture(scope="module")
def ids(con):
    source_id = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values ('test_src', 'Test', 'https://example.org', 'CC BY 4.0', 'Test', :s) "
        "returning id",
        s=hashlib.sha256(b"test").hexdigest(),
    )[0][0]
    nb_id = con.run(
        "insert into neighbourhoods (city_code, code, name, source_id, geom) "
        "values ('bcn', 'T01', 'Barrio test', :src, "
        "extensions.st_multi(extensions.st_buffer(extensions.st_geomfromtext(:w, 4326), 0.01))) "
        "returning id",
        src=source_id,
        w=hex_wkt(CELL),
    )[0][0]
    for cell in (CELL, OTHER):
        con.run(
            "insert into zones (h3, city_code, neighbourhood_id, geom) "
            "values (:h, 'bcn', :nb, extensions.st_geomfromtext(:w, 4326))",
            h=cell,
            nb=nb_id,
            w=hex_wkt(cell),
        )
    return {"source": source_id, "nb": nb_id}


def rejects(con, sql, **params) -> bool:
    """True si la sentencia viola una restricción (se deshace con savepoint)."""
    con.run("savepoint t")
    try:
        con.run(sql, **params)
    except pg8000.exceptions.DatabaseError:
        con.run("rollback to savepoint t")
        return True
    con.run("rollback to savepoint t")
    return False


def test_postgis_activo(con):
    assert con.run("select extensions.postgis_version()")[0][0]


def test_tablas_creadas_con_rls(con):
    rows = con.run(
        "select relname, relrowsecurity from pg_class "
        "where relnamespace = cast('public' as regnamespace) and relkind = 'r'"
    )
    tables = dict(rows)
    for t in ("cities", "sources", "neighbourhoods", "zones",
              "raw_events", "indicators", "scores"):
        assert tables.get(t) is True, f"{t} no existe o no tiene RLS"


def test_ciudades_cargadas(con):
    assert con.run("select code, ine_code from cities order by code") == [
        ["bcn", "08019"],
        ["sbd", "08187"],
    ]


def test_zona_valida_y_su_barrio(con, ids):
    rows = con.run(
        "select z.h3, n.name from zones z join neighbourhoods n on n.id = z.neighbourhood_id "
        "where extensions.st_contains(n.geom, z.geom) and z.h3 = :h",
        h=CELL,
    )
    assert rows == [[CELL, "Barrio test"]]


def test_zona_rechaza_h3_que_no_es_res9(con, ids):
    res8 = h3.cell_to_parent(CELL, 8)
    assert rejects(
        con,
        "insert into zones (h3, city_code, geom) values (:h, 'bcn', "
        "extensions.st_geomfromtext(:w, 4326))",
        h=res8,
        w=hex_wkt(CELL),
    )


def test_evento_guarda_celda_y_fecha_y_no_duplica(con, ids):
    sql = (
        "insert into raw_events (source_id, external_id, event_type, occurred_on, h3) "
        "values (:s, 'A1', 'accidente', '2025-03-01', :h)"
    )
    con.run(sql, s=ids["source"], h=CELL)
    assert rejects(con, sql, s=ids["source"], h=CELL)
    cols = [r[0] for r in con.run(
        "select column_name from information_schema.columns where table_name = 'raw_events'"
    )]
    assert not {"geom", "lat", "lon", "address"} & set(cols)


def test_evento_rechaza_celda_sin_zona(con, ids):
    far = h3.latlng_to_cell(40.4168, -3.7038, 9)  # Madrid
    assert rejects(
        con,
        "insert into raw_events (source_id, event_type, occurred_on, h3) "
        "values (:s, 'accidente', '2025-03-01', :h)",
        s=ids["source"],
        h=far,
    )


def test_indicador_exige_un_solo_nivel_de_zona(con, ids):
    base = (
        "insert into indicators (h3, neighbourhood_id, city_code, block, metric, "
        "period_start, period_end, value, source_id) values "
    )
    con.run(base + "(:h, null, null, 'ruido', 'lden_db', '2022-01-01', '2022-12-31', 62.5, :s)",
            h=CELL, s=ids["source"])
    con.run(base + "(null, null, 'sbd', 'seguridad', 'delitos_1000hab', '2026-01-01', '2026-03-31', 14.2, :s)",
            s=ids["source"])
    assert rejects(con, base + "(:h, null, 'bcn', 'ruido', 'x', '2022-01-01', '2022-12-31', 1, :s)",
                   h=CELL, s=ids["source"])
    assert rejects(con, base + "(null, null, null, 'ruido', 'x', '2022-01-01', '2022-12-31', 1, :s)",
                   s=ids["source"])


def test_indicador_no_duplica_ni_acepta_bloque_inventado(con, ids):
    base = (
        "insert into indicators (city_code, block, metric, period_start, period_end, value, source_id) "
        "values ('bcn', :b, 'delitos_1000hab', '2026-01-01', '2026-03-31', 1, :s)"
    )
    con.run(base, b="seguridad", s=ids["source"])
    assert rejects(con, base, b="seguridad", s=ids["source"])  # nulls not distinct
    assert rejects(con, base.replace("'2026-01-01'", "'2025-01-01'"), b="renta", s=ids["source"])


def test_nota_rangos_y_periodo_mensual(con, ids):
    base = (
        "insert into scores (h3, period, block, score, confidence, weights_version) "
        "values (:h, :p, :b, :sc, :c, 'v1')"
    )
    con.run(base, h=CELL, p="2026-11-01", b="total", sc=71.5, c="media")
    assert rejects(con, base, h=OTHER, p="2026-11-01", b="total", sc=101, c="media")
    assert rejects(con, base, h=OTHER, p="2026-11-15", b="total", sc=50, c="media")
    assert rejects(con, base, h=OTHER, p="2026-11-01", b="total", sc=50, c="altísima")
