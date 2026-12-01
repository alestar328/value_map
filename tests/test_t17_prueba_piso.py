"""T17: que la prueba haga lo que dice el protocolo, con datos inventados (sin el fichero real)."""

import struct
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import leer_rda  # noqa: E402
import t17_prueba_piso as t17  # noqa: E402


def test_tesis_se_lee_del_comparador_y_da_el_mismo_resultado():
    tesis = t17.leer_tesis()
    assert tesis["superficie"] == -5.024 and t17.SIGMA == 0.136
    assert {k: len(v) for k, v in tesis["opciones"].items()} == {"ascensor": 2, "planta": 5, "estado": 5, "edad": 7}
    # Ejemplo calculado con valorHoy() del comparador: la Vila de Gràcia, 55 m², media de 76,8 m².
    x = {"m2": np.array([55.0]), "ascensor": ["no"], "planta": ["segunda"], "estado": ["normal"], "edad": [""]}
    assert 5664.9 * 55 * np.exp(t17.efecto_tesis(x, 76.8, tesis))[0] == pytest.approx(301503.1195921608)


def test_tramos_de_edad_y_planta():
    assert [t17.tramo_edad(a) for a in (51, 50, 31, 30, 21, 20, 11, 10, 6, 5, 0)] == [
        "50", "31", "31", "21", "21", "11", "11", "6", "6", "1", "1"]
    assert [t17.planta(x) for x in (np.nan, -1, 0, 1, 2, 3, 6)] == ["", "baja", "baja", "primera", "segunda", "alta", "alta"]


def tabla(filas):
    """filas: (id, periodo, precio, m2, lon, obra nueva)"""
    n = len(filas)
    ids, per, pre, m2, lon, nuevo = zip(*filas)
    f = lambda v: np.array(v, float)
    return {"ASSETID": list(ids), "PERIOD": f(per), "PRICE": f(pre), "CONSTRUCTEDAREA": f(m2), "LONGITUDE": f(lon),
            "LATITUDE": np.full(n, 41.4), "BUILTTYPEID_1": f(nuevo), "BUILTTYPEID_2": np.zeros(n),
            "BUILTTYPEID_3": np.ones(n), "HASLIFT": np.ones(n), "FLOORCLEAN": np.full(n, np.nan),
            "CADCONSTRUCTIONYEAR": np.full(n, 1970.0)}


def test_la_prueba_solo_tiene_pisos_nuevos_y_una_vez(monkeypatch):
    monkeypatch.setattr(t17, "MIN_APRENDER", 1)
    cuadro = [[[2.0, 41.0], [2.2, 41.0], [2.2, 42.0], [2.0, 42.0], [2.0, 41.0]]]
    rasgos = [{"properties": {"id": 7}, "geometry": {"type": "Polygon", "coordinates": cuadro}}]
    aprender, prueba, n = t17.preparar(tabla([
        ("a", 201803, 100000, 50, 2.1, 0), ("a", 201809, 120000, 50, 2.1, 0), ("a", 201812, 130000, 50, 2.1, 0),
        ("b", 201812, 200000, 80, 2.1, 0),
        ("c", 201812, 200000, 80, 2.1, 1),    # obra nueva
        ("d", 201812, 200000, 80, 3.0, 0),    # fuera de la ciudad
        ("e", 201812, 200000, 900, 2.1, 0),   # fuera de los límites
        ("f", 201806, 200000, 900, 2.1, 0), ("f", 201812, 200000, 90, 2.1, 0),  # ya visto, aunque no valiera
    ]), rasgos, {})
    assert aprender["precio"].tolist() == [120000]  # el último anuncio antes de diciembre
    assert prueba["precio"].tolist() == [200000] and prueba["m2"].tolist() == [80]
    assert (n["aprender"], n["prueba"], n["registros"]) == (1, 1, 9)


def inventados(n, semilla):
    r = np.random.default_rng(semilla)
    x = {"m2": r.uniform(30, 150, n), "barrio": r.choice(["1", "2", "3"], n).astype(object),
         "ascensor": r.choice(["si", "no"], n), "planta": r.choice(["", "baja", "primera", "alta"], n),
         "estado": r.choice(["malo", "bueno"], n), "edad": r.choice(["50", "31", "1"], n),
         "zona": r.uniform(0, 100, (n, 3))}
    x["zona"][0, 0] = np.nan
    ln = 8 + 0.2 * (x["barrio"] == "2") + 0.1 * (x["ascensor"] == "si") - 0.2 * np.log(x["m2"] / 80)
    x["precio"] = np.exp(ln + r.normal(0, 0.1, n)) * x["m2"]
    return x


def test_la_regresion_recupera_el_patron_y_el_rango_cubre_lo_previsto():
    aprender, prueba = inventados(3000, 1), inventados(2000, 2)
    est, _ = t17.estimar(aprender, prueba, t17.leer_tesis())
    real = np.log(prueba["precio"] / prueba["m2"])
    m = {k: t17.medir(real, *v) for k, v in est.items()}
    assert m["D"]["error_medio"] < min(m[k]["error_medio"] for k in "ABC")
    assert 77 < m["D"]["cobertura"] < 83
    assert not np.isnan(est["E"][0]).any() and "cobertura" not in m["A"]


def test_los_precios_de_prueba_no_influyen_en_la_estimacion():
    aprender, prueba = inventados(500, 1), inventados(100, 2)
    a, _ = t17.estimar(aprender, prueba, t17.leer_tesis())
    b, _ = t17.estimar(aprender, {**prueba, "precio": prueba["precio"] * 9}, t17.leer_tesis())
    for k in t17.METODOS:
        assert np.array_equal(a[k][0], b[k][0])


def test_criterios_tienen_que_cumplirse_todos():
    m = {k: {"error_medio": v, "cobertura": 80} for k, v in {"A": 25, "B": 20, "C": 21, "D": 19}.items()}
    assert t17.decidir(m, [-3, -1], 0.7)["cumple_todo"]
    assert not t17.decidir(m, [-3, 0.1], 0.7)["cumple_todo"]
    assert not t17.decidir(m, [-3, -1], 0.6)["cumple_todo"]
    m["B"]["error_medio"] = 19.5  # mejora menos de un 5 % a la tesis
    assert not t17.decidir(m, [-3, -1], 0.7)["cumple_todo"]


def test_evolucion_formula_y_sin_datos_futuros():
    ciudad = {2015: 1000, 2016: 1100, 2017: 1200, 2018: 1331}
    barrio = {2016: 550, 2017: 600, 2018: 1331}
    sin, como, vm = t17.estimar_evolucion(barrio, ciudad, 2018, 2)
    assert (sin, como) == (1331, pytest.approx(1331 * 1.1**2))
    assert vm == pytest.approx(1331 * (0.5 + 0.5 + 1) / 3 * 1.05**2)
    futuro = {2019: 99999}
    assert t17.estimar_evolucion(barrio | futuro, ciudad | futuro, 2018, 2) == (sin, como, vm)


def test_rda_rechaza_lo_que_no_son_datos_y_los_ficheros_cortados():
    with pytest.raises(ValueError, match="no admitido"):
        leer_rda.Lector(struct.pack(">i", 3)).item()  # 3 = función
    with pytest.raises(ValueError, match="incompleto"):
        leer_rda.Lector(struct.pack(">ii", 14, 10)).item()
    v, _ = leer_rda.Lector(struct.pack(">iiii", 13, 2, 5, -(2**31))).item()
    assert v[0] == 5 and np.isnan(v[1])


def test_rango_del_comparador_sigue_la_regla():
    aprender, prueba = inventados(3000, 1), inventados(2000, 2)
    tesis, reg = t17.leer_tesis(), np.full(2000, np.nan)
    reg[:500] = t17.estimar_c(aprender, prueba, tesis)[:500]
    propio = t17.rango_comparador(aprender, prueba, tesis, (-0.01, 0.01), reg)
    assert propio["elegido"] == "C" and 77 < propio["cobertura_rango_C_con_C"] < 83
    assert t17.rango_comparador(aprender, prueba, tesis, tuple(propio["rango_C_log"]), reg)["elegido"] == "D"
    # Los precios de prueba no influyen en el rango calculado.
    otro = t17.rango_comparador(aprender, {**prueba, "precio": prueba["precio"] * 9}, tesis, (-0.01, 0.01), reg)
    assert otro["rango_C_log"] == propio["rango_C_log"]


def test_el_metodo_c_es_el_mismo_en_la_prueba_y_en_el_rango():
    aprender, prueba, tesis = inventados(500, 1), inventados(100, 2), t17.leer_tesis()
    assert np.allclose(t17.estimar(aprender, prueba, tesis)[0]["C"][0], t17.estimar_c(aprender, prueba, tesis))
