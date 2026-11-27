"""Tests de T8: percentiles, mínimo estadístico, pesos, confianza y notas por barrio."""

import json
import os
from datetime import date

import pytest

import t8_indice as t

CFG = t.read_pesos()


# Configuración -----------------------------------------------------------------

def test_pesos_del_plan():
    p = CFG["pesos"]
    assert (p["seguridad"], p["ruido"], p["trafico"], p["servicios"], p["entorno"], p["dinamica"]) == \
        (0.30, 0.20, 0.15, 0.15, 0.10, 0.10)
    assert p["ocupaciones"] == 0 and CFG["seguridad"]["noticias_peso"] <= 0.2


@pytest.mark.parametrize("cambio,error", [
    ({"pesos": {**CFG["pesos"], "ruido": 0.5}}, "suman"),
    ({"pesos": {k: v for k, v in CFG["pesos"].items() if k != "dinamica"}}, "bloques"),
    ({"seguridad": {**CFG["seguridad"], "noticias_peso": 0.3}}, "20 %"),
])
def test_read_pesos_rechaza_configuraciones_malas(tmp_path, cambio, error):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({**CFG, **cambio}), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        t.read_pesos(p)


def test_mes():
    assert t.mes("2026-11") == (date(2026, 11, 1), date(2026, 11, 30))
    assert t.mes("2028-02") == (date(2028, 2, 1), date(2028, 2, 29))


# Piezas del cálculo ----------------------------------------------------------------

def test_percentiles_menor_es_mejor_y_empates():
    p = t.percentiles({"a": 10, "b": 20, "c": 20, "d": 40}, [10, 20, 20, 40])
    assert p == {"a": 87.5, "b": 50.0, "c": 50.0, "d": 12.5}
    # Mayor es mejor: al revés.
    q = t.percentiles({"a": 10, "d": 40}, [10, 20, 20, 40], menor_es_mejor=False)
    assert q == {"a": 12.5, "d": 87.5}


def test_percentiles_contra_referencia_distinta():
    # Un valor fuera de la referencia (hexágono de borde) se puntúa contra ella.
    p = t.percentiles({"borde": 5, "peor": 100}, [10, 20, 30, 40])
    assert p == {"borde": 100.0, "peor": 0.0}
    assert t.percentiles({"a": 1}, []) == {}


def test_suavizar_minimo_estadistico():
    conteos = {"a": 2, "b": 10, "c": 0, "d": 7}
    vecinos = {"a": ["a", "b", "c", "x"], "c": ["c", "a"], "b": ["b"], "d": ["d"]}
    out, suav = t.suavizar(conteos, lambda h: vecinos[h], 5)
    assert out == {"a": 4.0, "b": 10, "c": 1.0, "d": 7}   # "x" no tiene dato
    assert suav == {"a", "c"}


def test_a_hexagono_pondera_por_superficie():
    reparto = {"h1": [(1, 0.75), (2, 0.25)], "h2": [(3, 1.0)], "h3": [(1, 0.0)]}
    assert t.a_hexagono({1: 100, 2: 200}, reparto) == {"h1": 125.0}


def test_total_reparte_el_peso_de_lo_que_falta():
    pesos = CFG["pesos"]
    assert t.total({"servicios": 80, "ocupaciones": 0}, pesos) == 80
    v = t.total({"seguridad": 100, "ruido": 0}, pesos)
    assert v == pytest.approx(100 * 0.30 / 0.50)
    assert t.total({"ocupaciones": 50}, pesos) is None


@pytest.mark.parametrize("bloques,nivel", [
    ({"seguridad", "ruido", "trafico", "servicios", "entorno"}, "alta"),   # 0,90
    ({"ruido", "trafico", "servicios"}, "media"),                          # 0,50
    ({"servicios", "ocupaciones"}, "baja"),                                # 0,15
])
def test_confianza_total(bloques, nivel):
    assert t.confianza_total({b: 0 for b in bloques}, CFG["pesos"], CFG) == nivel


def test_ajustar_borde():
    assert t.ajustar_borde("alta", 0.9, CFG) == "alta"
    assert t.ajustar_borde("alta", 0.3, CFG) == "media"
    assert t.ajustar_borde("alta", 0.05, CFG) == "baja"
    assert t.ajustar_borde("baja", 0.3, CFG) == "baja"


# Cálculo completo con datos sintéticos -------------------------------------------

def datos(**kw):
    hexes = {
        "a": t.Hex("a", "bcn", 1.0, [(1, 1.0)]),
        "b": t.Hex("b", "bcn", 1.0, [(1, 0.5), (2, 0.5)]),
        "c": t.Hex("c", "bcn", 1.0, [(2, 1.0)]),
        "e": t.Hex("e", "bcn", 0.05, [(2, 0.05)]),        # borde: casi todo fuera
        "s": t.Hex("s", "sbd", 1.0, [(9, 1.0)]),
        "s2": t.Hex("s2", "sbd", 1.0, [(9, 1.0)]),
    }
    base = dict(
        hexes=hexes,
        lden={"a": 50, "b": 60, "c": 70, "e": 80}, ln={"a": 40, "b": 50, "c": 60, "e": 70},
        ruido_cob={"a": 100, "b": 100, "c": 30, "e": 100},
        accidentes={"a": 10, "b": 20, "c": 1, "e": 0},
        servicios={m: {"a": 100, "b": 200, "c": 300, "e": 100, "s": 100, "s2": 500} for m in t.SERVICIOS},
        seguridad={1: 10.0, 2: 50.0}, entorno={1: 5.0, 2: 5.0}, ocupaciones={1: 0.1, 2: 0.2},
        noticias={1: 0.0, 2: 3.0}, noticias_meses=1,
    )
    base.update(kw)
    return t.Datos(**base)


VECINOS = {"a": ["a", "b"], "b": ["b", "a", "c"], "c": ["c", "b"], "e": ["e", "c"]}.get


def test_calcular_bloques_y_total():
    n = t.calcular(datos(), CFG, VECINOS)
    # Percentiles solo entre a, b y c (e es borde): a es el mejor en ruido.
    assert n["a"]["ruido"] == (pytest.approx(500 / 6), "alta")
    assert n["c"]["ruido"][1] == "media"                       # cobertura de ruido 30 %
    # Tráfico: c tiene 1 accidente → media con su vecino b (10,5) y confianza media.
    assert n["c"]["trafico"][1] == "media" and n["a"]["trafico"][1] == "alta"
    # Seguridad: b está mitad en el barrio 1 (10) y mitad en el 2 (50) → 30.
    assert n["a"]["seguridad"][0] > n["b"]["seguridad"][0] > n["c"]["seguridad"][0]
    assert n["a"]["seguridad"][1] == "media"
    # Empate en entorno: todos 50.
    assert {n[k]["entorno"][0] for k in "abc"} == {50.0}
    assert n["a"]["ocupaciones"][1] == "baja"
    # Total con 5 de 6 bloques (sin dinámica) → alta; borde → baja.
    assert n["a"]["total"][1] == "alta" and n["e"]["total"][1] == "baja"
    assert all(c == "baja" for _, c in n["e"].values())
    bl = {b: v for b, (v, _) in n["a"].items() if b != "total"}
    assert n["a"]["total"][0] == pytest.approx(t.total(bl, CFG["pesos"]))


def test_calcular_sabadell_por_separado_y_solo_servicios():
    n = t.calcular(datos(), CFG, VECINOS)
    # Su referencia es Sabadell: con 2 hexágonos, el mejor saca 75 aunque en BCN sería otro.
    assert n["s"]["servicios"][0] == 75.0 and n["s2"]["servicios"][0] == 25.0
    assert set(n["s"]) == {"servicios", "total"}
    assert n["s"]["total"] == (75.0, "baja")


def test_noticias_solo_con_meses_suficientes():
    # Noticias al revés que la parte oficial: el barrio 1 (más seguro) sale peor en prensa.
    noticias = {1: 3.0, 2: 0.0}
    meses = CFG["seguridad"]["noticias_min_meses"]
    sin = t.calcular(datos(noticias=noticias, noticias_meses=meses - 1), CFG, VECINOS)
    con = t.calcular(datos(noticias=noticias, noticias_meses=meses), CFG, VECINOS)
    oficial_a = 100 * (2 + 0.5) / 3          # a es el mejor de a, b, c
    noticias_a = 100 * (0 + 0.5) / 3         # y el peor en noticias
    assert sin["a"]["seguridad"][0] == pytest.approx(oficial_a)
    # Con noticias, el bloque es 80 % oficial + 20 % noticias.
    assert con["a"]["seguridad"][0] == pytest.approx(0.8 * oficial_a + 0.2 * noticias_a)


def test_por_barrio_pondera_por_superficie():
    hexes = {"a": t.Hex("a", "bcn", 1, [(1, 1.0)]), "b": t.Hex("b", "bcn", 1, [(1, 0.25), (2, 0.75)])}
    notas = {"a": {"total": (80.0, "alta")}, "b": {"total": (40.0, "baja"), "ruido": (10.0, "media")}}
    got = t.por_barrio(notas, hexes)
    assert got[1]["total"] == (pytest.approx((80 + 0.25 * 40) / 1.25), "alta")
    assert got[2] == {"total": (40.0, "baja"), "ruido": (10.0, "media")}
    assert got[1]["ruido"] == (10.0, "media")  # solo b tiene ruido


# Datos reales (con rollback) ------------------------------------------------------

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
        if not c.run("select to_regclass('public.neighbourhood_scores')")[0][0]:
            c.execute_simple((t.ROOT / "db/migrations/0003_t8_notas_barrio.sql").read_text(encoding="utf-8"))
        yield c
    finally:
        c.run("rollback")
        c.close()


@pytest.mark.db
def test_real_todo_hexagono_y_barrio_tiene_nota(con):
    ini, fin = t.mes("2026-11")
    d, info = t.leer(con, ini, fin, CFG)
    assert [a.year for a in info["accidentes"]] == [2025, 2024, 2023]
    assert all(0 < h.dentro <= 1.0 for h in d.hexes.values())  # recortado: los barrios OSM de SBD se solapan
    notas = t.calcular(d, CFG, t.vecinos_h3)
    assert all("total" in notas[k] for k in d.hexes)
    barrios = t.por_barrio(notas, d.hexes)
    assert len(barrios) == con.run("select count(*) from neighbourhoods")[0][0]
    # Un mes anterior a los datos de servicios (noviembre de 2026) no los usa.
    d_viejo, _ = t.leer(con, *t.mes("2026-01"), CFG)
    assert d_viejo.servicios[t.SERVICIOS[0]] == {}
    nh, nb = t.guardar(con, date(2099, 1, 1), "test", notas, barrios)
    assert nh == sum(len(b) for b in notas.values()) and nb == sum(len(b) for b in barrios.values())
    assert t.guardar(con, date(2099, 1, 1), "test", notas, barrios) == (nh, nb)  # rehace el mes
    assert con.run("select count(*) from scores where period = '2099-01-01'")[0][0] == nh
