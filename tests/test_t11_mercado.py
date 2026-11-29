"""Tests de T11: lectura del Incasòl y de los notarios, y crecimiento para la dinámica (T8)."""

import os

import pytest

import t11_mercado as m
import t8_indice as t8

# Hoja del Incasòl por barrios, con la forma real (cabecera 'Codi', años como texto o número).
HOJA_BCN = [
    ("Evolució anual del mercat de lloguer a Barcelona", None, None, None),
    ("NOTA: no es publica la informació dels àmbits que hi ha menys de sis contractes registrats.",),
    (None, None, None, None),
    ("Codi", None, "2025", 2024, 2023),
    (None, "Barcelona", 1134.6, 1147.2, 1136.4),
    (None, "Districtes municipals(1)", None, None, None),
    (1, "Ciutat Vella", 1018.8, 1063.5, 1079.0),       # distrito: no se carga
    (None, "Barris (1)", None, None, None),
    (1, "el Raval  ", 900.0, 880.0, 0),                 # 0 = no publicado
    (73, "la Verneda i la Pau  ", 924.0, None, 1064.2),
    ("(1) La informació està elaborada a partir d'aquells contractes...", None, None, None),
]

HOJA_MUN = [
    ("Codi", "Municipi", 2025, 2024),
    ("08001", "Abrera", 792.5, 756.2),
    ("08187", "Sabadell", 820.9, 794.8),
    ("08019", "Barcelona", 1134.6, 1147.2),
]


def test_leer_incasol_barrios_solo_publicados():
    ds = m.leer_incasol(HOJA_BCN, "incasol_lloguer_eur_mes", "barri")
    got = {(d.barrio, d.año): d.value for d in ds}
    assert got == {("01", 2025): 900.0, ("01", 2024): 880.0, ("73", 2025): 924.0, ("73", 2023): 1064.2}
    assert all(d.ciudad is None and d.metric == "incasol_lloguer_eur_mes" for d in ds)


def test_leer_incasol_municipios_barcelona_y_sabadell():
    ds = m.leer_incasol(HOJA_MUN, "incasol_lloguer_eur_mes", "municipi")
    got = {(d.ciudad, d.año): d.value for d in ds}
    assert {c for c, _ in got} == {"bcn", "sbd"}
    assert got[("sbd", 2025)] == 820.9 and got[("sbd", 2024)] == 794.8


NOTARIS = """﻿"Any","Mes","Codi_Districte","Nom_Districte","Codi_Barri","Nom_Barri","Tipologia_Us_Codi","Tipologia_Us_Desc","Nombre"
""" + "\n".join(
    f'2024,{mes},1,"Ciutat Vella",1,"el Raval",1,"Residencial","{"..." if mes == 3 else 10}"' for mes in range(1, 13)
) + "\n" + "\n".join(
    f'2024,{mes},1,"Ciutat Vella",1,"el Raval",3,"Comercial","5"' for mes in range(1, 13)
) + "\n" + "\n".join(
    f'2025,{mes},1,"Ciutat Vella",2,"el Barri Gòtic",1,"Residencial","7"' for mes in range(1, 6)
) + "\n"


def test_leer_notaris_suma_vivienda_por_año_completo():
    ds, info = m.leer_notaris(NOTARIS.replace('"...', '"..'))
    got = {(d.metric, d.barrio, d.año): d.value for d in ds}
    assert got == {
        ("notaris_compravendes_habitatge", "01", 2024): 110.0,          # 11 meses × 10; marzo protegido
        ("notaris_compravendes_mesos_amb_dada", "01", 2024): 11.0,
    }
    assert info == {"años_completos": [2024], "años_parciales": [2025]}


def test_crecimiento_medias_de_tres_años():
    cfg = {"años_media": 3, "separacion_años": 6, "min_contratos": 30}
    serie = {a: 10.0 for a in range(2017, 2020)} | {a: 12.0 for a in range(2023, 2026)}
    contratos = {a: 100 for a in range(2014, 2026)}
    assert t8.crecimiento(serie, contratos, 2025, cfg) == pytest.approx(20.0)
    # Un año con pocos contratos o sin dato → sin crecimiento.
    assert t8.crecimiento(serie, contratos | {2018: 29}, 2025, cfg) is None
    assert t8.crecimiento({k: v for k, v in serie.items() if k != 2024}, contratos, 2025, cfg) is None


def test_dinamica_mas_crecimiento_es_mejor():
    from test_t8_indice import CFG, VECINOS, datos

    n = t8.calcular(datos(dinamica={1: 5.0, 2: 30.0}), CFG, VECINOS)
    assert n["c"]["dinamica"][0] > n["b"]["dinamica"][0] > n["a"]["dinamica"][0]
    assert n["a"]["dinamica"][1] == "media"
    assert "dinamica" not in n["s"]                                # Sabadell: sin datos por barrio
    sin = t8.calcular(datos(), CFG, VECINOS)
    assert "dinamica" not in sin["a"]


@pytest.mark.db
def test_real_carga_y_dinamica():
    from dotenv import load_dotenv

    load_dotenv(m.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    if not all((m.RAW_INC / f).exists() for f in m.INCASOL):
        pytest.skip("Faltan los ficheros del Incasòl")
    from db import connect

    con = connect()
    con.run("begin")
    try:
        ids = {c: n for c, n in con.run("select code, id from neighbourhoods where city_code = 'bcn'")}
        for f, (_, metric, nivel) in m.INCASOL.items():
            p = m.RAW_INC / f
            src = m.upsert_source(con, "test_" + f.removesuffix(".xlsx"), f, "x", "x", "x", p)
            m.cargar(con, m.leer_incasol(m.leer_xlsx(p), metric, nivel), src, ids)
        cfg = t8.read_pesos()
        din, info = t8.crecimiento_barrio(con, t8.mes("2026-11")[1], cfg["dinamica"])
        assert info["reciente"] == "2023-2025" and info["base"] == "2017-2019"
        assert len(din) >= 60
        # El alquiler de Barcelona ha subido en casi todos los barrios.
        assert sum(v > 0 for v in din.values()) >= len(din) - 2
        # Antes de que se publique 2025 (p. ej., en 2025), la ventana es otra.
        _, info24 = t8.crecimiento_barrio(con, t8.mes("2025-06")[1], cfg["dinamica"])
        assert info24["reciente"] == "2022-2024"
        sbd = con.run("select value from indicators where city_code = 'sbd' and metric = 'incasol_lloguer_eur_mes' "
                      "and period_start = '2025-01-01'")
        assert 700 < sbd[0][0] < 1000
    finally:
        con.run("rollback")
        con.close()
