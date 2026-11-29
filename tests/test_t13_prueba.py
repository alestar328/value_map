"""Tests de T13 (prueba con datos pasados). No usan la BD."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import t13_prueba as t  # noqa: E402


def serie(años=range(2013, 2026), n=20, semilla=1, ruido=0.02) -> t.Series:
    rng = np.random.default_rng(semilla)
    s = t.Series()
    for a in años:
        s.ciudad[a] = 2000 * 1.04 ** (a - 2013)
        s.ciudad_ventas[a] = 5000
        for i in range(n):
            b = f"{i + 1:02d}"
            s.precio[(b, a)] = s.ciudad[a] * (0.6 + 0.05 * i) * float(np.exp(rng.normal(0, ruido)))
            s.ventas[(b, a)] = 100
            s.alquiler[(b, a)] = 10 + 0.2 * i
    return s


@pytest.mark.parametrize("h", t.HORIZONTES)
def test_no_ve_el_futuro(h):
    """Cambiar todo lo posterior a la partida no puede cambiar ninguna estimación."""
    s, partida = serie(), 2020
    antes = t.estimar(s, partida, h)
    for d in (s.precio, s.ventas, s.alquiler):
        for k in d:
            if k[1] > partida:
                d[k] *= 7
    for d in (s.ciudad, s.ciudad_ventas):
        for a in d:
            if a > partida:
                d[a] *= 7
    despues = t.estimar(s, partida, h)
    assert set(antes) == set(t.METODOS)
    assert antes == despues


def test_lineas_base():
    s = serie(ruido=0)
    e = t.estimar(s, 2018, 3)
    assert e["A"]["01"] == s.precio[("01", 2018)]
    assert e["B"]["01"] == pytest.approx(s.precio[("01", 2021)])  # la ciudad sube siempre un 4 %
    assert e["C"]["01"] == pytest.approx(e["B"]["01"])            # sin diferencia de ritmo, C = B


def test_primer_año_evaluable():
    """D necesita un año previo para el ritmo; D-bis, otro más por el retraso."""
    s = serie()
    assert "D" not in t.estimar(s, 2014, 1) and "D" in t.estimar(s, 2015, 1)
    assert "Dbis" not in t.estimar(s, 2015, 1) and "Dbis" in t.estimar(s, 2016, 1)
    assert t.probar(s, 1)["partidas"] == list(range(2016, 2025))
    assert t.probar(s, 3)["partidas"] == list(range(2018, 2023))
    r5 = t.probar(s, 5)
    assert r5["partidas"] == [2020]
    assert r5["criterios"]["resultado"] == "evidencia insuficiente"


def test_parejas():
    base = {"a": 1.0, "b": 1.0, "c": 1.0}
    real = {"a": 1.1, "b": 1.2, "c": 1.3}
    assert t.parejas(real, real, base) == 100
    assert t.parejas({"a": 1.3, "b": 1.2, "c": 1.1}, real, base) == 0
    assert t.parejas({"a": 1.1, "b": 1.1, "c": 1.1}, real, base) is None  # no ordena


def test_minimo_de_ventas_y_variables_que_faltan():
    s = serie()
    s.ventas[("01", 2020)] = 29
    del s.alquiler[("02", 2020)]
    e = t.estimar(s, 2020, 1)
    assert "01" not in e["A"]
    assert np.isfinite(e["D"]["02"])


def test_el_rebote_por_ruido_lo_detecta_el_control():
    """Con barrios idénticos y solo ruido, D 'acierta' por el rebote y D-bis no: por eso está el control."""
    s = serie(n=60, ruido=0.10, semilla=3)
    m = t.probar(s, 1)["metodos"]
    assert m["D"]["parejas_pct"] > 60
    assert m["Dbis"]["parejas_pct"] < m["D"]["parejas_pct"] - 5


def test_veredicto_exige_todos_los_criterios():
    def caso(**cambios):
        d = {"error_pct": 8.0, "parejas_pct": 62.0, "años_parejas_sobre_50": 5, "cobertura_pct": 80.0}
        d.update(cambios)
        return {"partidas": [1, 2, 3, 4, 5], "metodos": {
            "A": {"error_pct": 12.0}, "B": {"error_pct": 10.0}, "D": d, "Dbis": {"parejas_pct": 57.0}}}

    assert t.veredicto(caso())["resultado"] == "se da por bueno"
    for cambio in ({"error_pct": 9.5}, {"parejas_pct": 59.0}, {"años_parejas_sobre_50": 3}, {"cobertura_pct": 95.0}):
        assert t.veredicto(caso(**cambio))["resultado"] == "no se da por bueno"
