"""Tests de T6b: incidentes de la Guardia Urbana por barrio y tasa con el padrón."""

import os

import pytest

import t6b_incidentes_gub as t

GUB = '''﻿Codi_Incident,Descripcio_Incident,Codi_districte,Nom_districte,Codi_barri,Nom_barri,NK_Any,Mes_any,Nom_mes,Numero_incidents_GUB
610,ACTES CONTRA LA PROPIETAT PRIVADA,01,Ciutat Vella,01,el Raval,2025,1,gener,10
"670","AGRESSIONS      ",1,Ciutat Vella,1,el Raval,2025,2,febrer,5
400,CONVIVÈNCIA VEINAL,01,Ciutat Vella,02,el Barri Gòtic,2025,1,gener,7
520,OCUPACIONS IL·LÍCITES,01,Ciutat Vella,02,el Barri Gòtic,2025,3,març,2
610,ACTES CONTRA LA PROPIETAT PRIVADA,,,,,2025,1,gener,4
660,VIOLÈNCIA DOMÈSTICA,01,Ciutat Vella,01,el Raval,2025,1,gener,9
211,ACCIDENTS DE TRÀNSIT AMB FERITS,01,Ciutat Vella,01,el Raval,2025,1,gener,3
,,03,Sants-Montjuïc,11,El Poble Sec,2025,4,abril,1
'''

PADRO = '''Data_Referencia,Codi_Districte,Nom_Districte,Codi_Barri,Nom_Barri,AEB,Seccio_Censal,Valor,SEXE
2025-01-01,1,Ciutat Vella,1,el Raval,1,1001,600,1
2025-01-01,1,Ciutat Vella,1,el Raval,1,1001,400,2
2025-01-01,1,Ciutat Vella,2,el Barri Gòtic,3,1020,2000,1
'''


@pytest.fixture
def ficheros(tmp_path):
    g, p = tmp_path / "gub.csv", tmp_path / "pad.csv"
    g.write_text(GUB, encoding="utf-8")
    p.write_text(PADRO, encoding="utf-8")
    return g, p


def test_codigo_y_barri_normalizan_formatos():
    assert t.codigo('"0"') == t.codigo("000") == "000"
    assert t.codigo(" 670 ") == "670" and t.codigo("21M") == "21M"
    assert t.barri("1") == t.barri("01") == "01"
    assert t.barri("") is None and t.barri("-1") is None


def test_read_gub_agrupa_y_descarta(ficheros):
    cuenta, stats = t.read_gub(ficheros[0])
    assert cuenta[("01", "patrimonio")] == 10
    assert cuenta[("01", "violencia")] == 5            # código entre comillas y barrio "1"
    assert cuenta[("01", "seguridad_total")] == 15
    assert cuenta[("02", "convivencia")] == 7 and cuenta[("02", "civismo_total")] == 7
    assert cuenta[("02", "ocupaciones")] == 2
    assert ("02", "seguridad_total") not in cuenta     # la okupación no suma a seguridad
    assert stats["sin_barrio"] == 4                    # 610 sin barrio
    assert stats["usados"] == 24 and stats["total"] == 41
    # Violencia doméstica (660), tráfico (211) y filas sin código no se usan.


def test_read_padro_suma_secciones_y_sexos(ficheros):
    assert t.read_padro(ficheros[1]) == {"01": 1000, "02": 2000}


def test_indicadores_recuento_y_tasa_con_ceros(ficheros):
    cuenta, _ = t.read_gub(ficheros[0])
    datos = t.indicadores(2025, cuenta, t.read_padro(ficheros[1]), ["01", "02"])
    got = {(d.barrio, d.metric): (d.block, d.value) for d in datos}
    assert got[("01", "gub_seguridad_total")] == ("seguridad", 15.0)
    assert got[("01", "gub_seguridad_total_x1000")] == ("seguridad", 15.0)    # 15 / 1.000 hab
    assert got[("02", "gub_civismo_total_x1000")] == ("entorno", 3.5)         # 7 / 2.000 hab
    assert got[("02", "gub_ocupaciones")] == ("ocupaciones", 2.0)
    assert got[("02", "gub_drogas")] == ("seguridad", 0.0)                    # 0 explícito
    n_metricas = 2 * len(t.grupos_por_bloque())
    assert len(datos) == 2 * n_metricas


def test_indicadores_falla_sin_poblacion(ficheros):
    cuenta, _ = t.read_gub(ficheros[0])
    with pytest.raises(ValueError, match="03"):
        t.indicadores(2025, cuenta, t.read_padro(ficheros[1]), ["01", "02", "03"])


def test_grupos_validos():
    for bloque, grupo in t.GRUPOS.values():
        assert bloque in ("seguridad", "entorno", "ocupaciones")
        assert grupo.replace("_", "").isalnum()
    assert "660" not in t.GRUPOS  # violencia doméstica fuera a propósito
    assert min(t.AÑOS) == 2022    # serie homogénea


# Datos reales ------------------------------------------------------------------

def real(y):
    g, p = t.RAW_GUB / f"{y}.csv", t.RAW_PAD / f"{y}.csv"
    if not (g.exists() and p.exists()):
        pytest.skip(f"Faltan los CSV de {y}")
    return g, p


def test_real_2025_73_barrios_y_totales():
    g, p = real(2025)
    cuenta, stats = t.read_gub(g)
    pob = t.read_padro(p)
    assert len(pob) == 73 and 1_650_000 < sum(pob.values()) < 1_800_000
    assert {b for b, _ in cuenta} <= set(pob)
    assert stats["total"] == 585_395
    seg = sum(v for (b, gr), v in cuenta.items() if gr == "seguridad_total")
    assert 120_000 < seg < 130_000


# Carga en BD (con rollback) ------------------------------------------------------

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
def test_carga_idempotente(con, ficheros):
    ids = {code: nid for code, nid in con.run(
        "select code, id from neighbourhoods where city_code = 'bcn' and code in ('01', '02')")}
    cuenta, _ = t.read_gub(ficheros[0])
    datos = t.indicadores(2099, cuenta, t.read_padro(ficheros[1]), ["01", "02"])
    for _ in range(2):
        assert t.load_year(con, 2099, ficheros[0], ficheros[1], datos, ids) == len(datos)
    rows = con.run(
        "select i.metric, i.block, i.value from indicators i where i.period_start = '2099-01-01' "
        "and i.neighbourhood_id = :n and i.metric like 'gub_seguridad_total%' order by 1", n=ids["01"])
    assert rows == [["gub_seguridad_total", "seguridad", 15.0], ["gub_seguridad_total_x1000", "seguridad", 15.0]]
    assert con.run("select count(*) from indicators where period_start = '2099-01-01'")[0][0] == len(datos)
