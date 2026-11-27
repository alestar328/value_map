"""Tests de T6: lector PC-Axis, tipologías, municipios, periodos y carga en BD."""

import os
from datetime import date

import pytest

import t6_criminalidad as t

CITIES = {"bcn": ("08019", "Barcelona"), "sbd": ("08187", "Sabadell")}

PX = '''AXIS-VERSION="2006";
SUBJECT-AREA="Balance de criminalidad. 2025 - 4º Trimestre";
NOTE="Nota con ; punto y coma";
STUB="Geografía","Tipología penal";
HEADING="Periodos:";
VALUES("Geografía")="Provincia de BARCELONA","08019 Barcelona","- Municipio de Sabadell";
VALUES("Tipología penal")="III. TOTAL INFRACCIONES PENALES","8. Hurtos";
VALUES("Periodos:")="enero-diciembre 2024","enero-diciembre 2025","Variación % 2025/2024";
PRECISION("Periodos:","Variación % 2025/2024")=1;
DATA=
1 2 100.0 3 4 33.3
10 20 100.0 30 ".." 0.0
5 6 20.0 7 8 14.3;
'''


def test_parse_px_respeta_comillas_y_claves_con_varios_argumentos():
    px = t.parse_px(PX)
    assert px["stub"] == ["Geografía", "Tipología penal"]
    assert px["values"]["Geografía"][2] == "- Municipio de Sabadell"
    assert px["values"]["Periodos:"][2] == "Variación % 2025/2024"
    assert px["data"][:3] == [1.0, 2.0, 100.0] and px["data"][10] is None


def test_cells_recorre_en_orden_de_data():
    got = list(t.cells(t.parse_px(PX)))
    assert got[0] == (("Provincia de BARCELONA", "III. TOTAL INFRACCIONES PENALES", "enero-diciembre 2024"), 1.0)
    assert got[9] == (("08019 Barcelona", "8. Hurtos", "enero-diciembre 2024"), 30.0)


def test_cells_falla_si_data_no_cuadra():
    px = t.parse_px(PX)
    px["data"] = px["data"][:-1]
    with pytest.raises(ValueError):
        list(t.cells(px))


@pytest.mark.parametrize("label,metric", [
    ("III. TOTAL CRIMINALIDAD", "delitos_total"),
    ("TOTAL INFRACCIONES PENALES", "delitos_total"),
    ("7.- Robos con fuerza en domicilios, establecimientos y otras instalaciones", "delitos_robos_fuerza"),
    ("7.1.-Robos con fuerza en domicilios", "delitos_robos_fuerza_domicilios"),
    ("5.-Delitos contra la libertad e indemnidad sexual", "delitos_libertad_sexual"),
    ("5. Delitos contra la libertad sexual", "delitos_libertad_sexual"),
    ("II. CIBERCRIMINALIDAD (infracciones penales cometidas en/por medio ciber)", "delitos_cibercriminalidad"),
    ("Resto de infracciones penales", "delitos_resto_infracciones"),
])
def test_metrica_unifica_las_dos_metodologias(label, metric):
    assert t.metrica(label) == metric


def test_metrica_desconocida_falla():
    with pytest.raises(KeyError):
        t.metrica("14. Delitos inventados")


def test_periodo():
    assert t.periodo("enero-septiembre 2019") == (date(2019, 1, 1), date(2019, 9, 30))
    assert t.periodo("Enero-diciembre 2024") == (date(2024, 1, 1), date(2024, 12, 31))
    assert t.periodo("enero--diciembre 2023") == (date(2023, 1, 1), date(2023, 12, 31))  # errata 2024 T4
    assert t.periodo("Variación % 2025/2024") is None


def test_es_municipio_admite_los_dos_formatos_y_no_la_provincia():
    assert t.es_municipio("08187 Sabadell", "08187", "Sabadell")
    assert t.es_municipio("- Municipio de Sabadell", "08187", "Sabadell")
    assert t.es_municipio("-Municipio de Sabadell", "08187", "Sabadell")  # 2021-2023
    assert not t.es_municipio("Provincia de BARCELONA", "08019", "Barcelona")
    assert not t.es_municipio("08015 Badalona", "08019", "Barcelona")


def test_extract_solo_municipios_y_sin_variacion_ni_vacios():
    datos = t.extract(t.parse_px(PX), CITIES)
    got = {(d.city, d.metric, d.end.year): d.value for d in datos}
    assert got == {
        ("bcn", "delitos_total", 2024): 10, ("bcn", "delitos_total", 2025): 20,
        ("bcn", "delitos_hurtos", 2024): 30,  # 2025 es ".." y se omite
        ("sbd", "delitos_total", 2024): 5, ("sbd", "delitos_total", 2025): 6,
        ("sbd", "delitos_hurtos", 2024): 7, ("sbd", "delitos_hurtos", 2025): 8,
    }


def test_extract_falla_si_falta_una_ciudad():
    with pytest.raises(ValueError, match="no_existe"):
        t.extract(t.parse_px(PX), {**CITIES, "no_existe": ("99999", "Ninguna")})


def test_quarters_solo_trimestres_ya_terminados():
    qs = t.quarters(date(2026, 11, 27))
    assert qs[0] == "20191" and qs[-1] == "20263" and len(qs) == 31
    assert t.quarters(date(2026, 10, 1))[-1] == "20263"
    assert t.quarters(date(2026, 9, 30))[-1] == "20262"


# Datos reales -----------------------------------------------------------------

def tabla(q):
    ps = sorted(t.RAW.glob(f"{q}_*.px"))
    if not ps:
        pytest.skip(f"Falta la tabla {q} en data/raw/balance_criminalidad")
    return t.extract(t.read_px(ps[0]), CITIES)


def test_real_2026t1_coincide_con_el_pdf():
    # Cifras del PDF "Balance de Criminalidad Primer Trimestre 2026", págs. 231 y 258.
    got = {(d.city, d.end.year): d.value for d in tabla("20261") if d.metric == "delitos_total"}
    assert got == {("bcn", 2025): 41263, ("bcn", 2026): 37913, ("sbd", 2025): 2526, ("sbd", 2026): 2657}
    hurtos = {(d.city, d.end.year): d.value for d in tabla("20261") if d.metric == "delitos_hurtos"}
    assert hurtos[("bcn", 2026)] == 15562 and hurtos[("sbd", 2026)] == 774


def test_real_2019_metodologia_antigua_se_lee():
    datos = tabla("20193")
    metrics = {d.metric for d in datos}
    assert "delitos_total" in metrics and "delitos_resto_infracciones" in metrics
    assert "delitos_cibercriminalidad" not in metrics
    assert {d.end for d in datos} == {date(2018, 9, 30), date(2019, 9, 30)}


# Carga en BD (con rollback) ---------------------------------------------------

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
def test_carga_por_ciudad_y_la_tabla_mas_reciente_gana(con, tmp_path):
    p1, p2 = tmp_path / "20991_1.px", tmp_path / "21001_2.px"
    p1.write_text("uno")
    p2.write_text("dos")
    s, e = date(2099, 1, 1), date(2099, 3, 31)
    t.load(con, "20991", p1, [t.Dato("sbd", "delitos_total", s, e, 100.0)], "prueba 1")
    t.load(con, "21001", p2, [t.Dato("sbd", "delitos_total", s, e, 105.0)], "prueba 2")
    rows = con.run(
        "select i.value, i.h3, i.neighbourhood_id, s.slug from indicators i "
        "join sources s on s.id = i.source_id "
        "where i.city_code = 'sbd' and i.period_start = '2099-01-01'"
    )
    assert rows == [[105.0, None, None, "mir_balance_21001"]]
