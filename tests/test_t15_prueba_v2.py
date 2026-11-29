"""Tests de T15 (prueba del modelo v2). Datos inventados: no leen el panel real."""

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import t15_prueba_v2 as t  # noqa: E402


def nac_inventado(semilla=2) -> dict:
    rng = np.random.default_rng(semilla)
    qs = range(1971 * 4, 2026 * 4 + 2)
    nivel = np.cumsum(rng.normal(0.004, 0.01, len(qs)))
    return {"real": {q: float(100 * np.exp(v)) for q, v in zip(qs, nivel)},
            "confianza": {q: float(rng.normal(-10, 5)) for q in qs if q >= 1986 * 4 + 2}}


def zonas_inventadas(n=25, semilla=1, ruido=0.03) -> dict:
    rng = np.random.default_rng(semilla)
    out = {}
    for i in range(n):
        z = {c: {} for c in ("eur_m2", "vendes", "m2", "eur", "renta", "peq", "nuevo", "pob", "sin_act")}
        for a in range(2013, 2026):
            p = 2000 * 1.04 ** (a - 2013) * (0.6 + 0.04 * i) * float(np.exp(rng.normal(0, ruido)))
            m2 = 75 + float(rng.normal(0, 3))
            z["eur_m2"][a], z["m2"][a], z["eur"][a] = p, m2, p * m2
            z["vendes"][a], z["renta"][a] = 100 + i, 600 + 10 * i
            z["pob"][a], z["peq"][a], z["nuevo"][a] = 10000 + i * a, 0.3 + 0.01 * i, 0.1
        for a in (2014, 2016, 2019, 2022, 2024):
            z["sin_act"][a] = 0.1 + 0.002 * i
        out[f"{i + 1:02d}"] = z
    return out


REF = {a: 2000 * 1.04 ** (a - 2013) for a in range(2013, 2026)}
NAC = nac_inventado()


@pytest.mark.parametrize("h", t.HORIZONTES)
@pytest.mark.parametrize("ref", [None, REF])
def test_no_ve_el_futuro(h, ref):
    """Cambiar todo lo posterior a la partida (zonas, referencia y España) no cambia nada."""
    partida, zonas = 2020, zonas_inventadas()
    reserva = zonas_inventadas(n=8, semilla=9)
    z2, r2, n2, res2 = (copy.deepcopy(x) for x in (zonas, ref, NAC, reserva))
    rng = np.random.default_rng(5)
    for d in (z2, res2):
        for z in d.values():
            for s in z.values():
                for a in s:
                    if a > partida:
                        s[a] *= float(rng.uniform(2, 9))
    for a in (r2 or {}):
        if a > partida:
            r2[a] *= 7
    for s in n2.values():
        for q in s:
            if q > partida * 4 + 3:
                s[q] *= float(rng.uniform(2, 9))
    metodos = t.BASE + t.EXTRA
    antes = t.estimar(zonas, ref, NAC, partida, h, metodos)
    assert set(antes) == set(metodos)
    assert antes == t.estimar(z2, r2, n2, partida, h, metodos)
    assert t.estimar(zonas, ref, NAC, partida, h, metodos, reserva) == \
        t.estimar(z2, r2, n2, partida, h, metodos, res2)


def test_la_reserva_no_cambia_lo_aprendido():
    """La estimación de una zona de la reserva no depende de las demás zonas de la reserva."""
    zonas, reserva = zonas_inventadas(), zonas_inventadas(n=8, semilla=9)
    todas = t.estimar(zonas, None, NAC, 2020, 1, t.BASE, reserva)
    una = t.estimar(zonas, None, NAC, 2020, 1, t.BASE, {"03": reserva["03"]})
    for m in t.BASE:
        assert una[m]["03"] == pytest.approx(todas[m]["03"])


def test_años_de_partida_del_protocolo():
    zonas = zonas_inventadas(n=6)
    assert t.probar(zonas, REF, NAC, 1, t.BASE)["partidas"] == list(range(2015, 2025))
    assert t.probar(zonas, REF, NAC, 3, t.BASE)["partidas"] == list(range(2017, 2023))
    r5 = t.probar(zonas, REF, NAC, 5, t.BASE)
    assert r5["partidas"] == [2019, 2020]
    assert r5["criterios"]["resultado"] == "evidencia insuficiente"


def test_regresion_por_cuantiles():
    x = np.ones((101, 1))
    y = np.arange(101, dtype=float)
    assert t.cuantil(x, y, 0.5)[0] == pytest.approx(50)
    assert t.cuantil(x, y, 0.1)[0] == pytest.approx(10, abs=1)
    rng = np.random.default_rng(0)
    v = rng.normal(size=200)
    b = t.cuantil(np.column_stack([np.ones(200), v]), 1 + 2 * v, 0.9)
    assert b == pytest.approx([1, 2])


def test_periodos_de_españa_y_regla_de_5_años():
    r = t.probar_n(NAC, 20)
    assert (r["desde"], r["hasta"], r["periodos_sin_solape"]) == ("2001-T2", "2021-T2", 5)
    assert r["resultado"] == "evidencia insuficiente"


def test_cadena_ponderada():
    z = {"a": {"eur_m2": {2013: 100.0, 2014: 110.0}, "vendes": {2013: 10, 2014: 30}},
         "b": {"eur_m2": {2013: 100.0, 2014: 100.0}, "vendes": {2013: 30, 2014: 50}},
         "c": {"eur_m2": {2014: 999.0}, "vendes": {2014: 500}}}   # sin 2013: no cuenta
    assert t.cadena(z)[2014] == pytest.approx(np.exp(10 * np.log(1.1) / 40))


def test_precio_suavizado():
    z = {"eur_m2": {2014: 100.0, 2015: 100.0, 2016: 200.0}, "vendes": {2014: 40, 2015: 40, 2016: 40}}
    ref = {a: 100.0 for a in (2014, 2015, 2016)}
    assert t.suave(z, ref, 2016) == pytest.approx(np.log(2) / 1.75)
    assert np.isnan(t.suave(z, ref, 2017))


def test_penalizacion_reduce_a_la_mitad(monkeypatch):
    """Con una sola variable tipificada, la penalización deja el coeficiente en la mitad."""
    monkeypatch.setattr(t, "variables", lambda z, ref, a, g: [z["x"][a]])
    ref = {a: 1.0 for a in range(2013, 2017)}
    zonas = {}
    for i in range(10):
        x = float(i)
        zonas[str(i)] = {"vendes": {a: 50 for a in ref}, "x": {a: x for a in ref},
                         "eur_m2": {a: (float(np.exp(0.1 * x)) if a >= 2015 else 1.0) for a in ref}}
    desv, coef = t.entrenar(t.hasta(zonas, 2015), {a: 1.0 for a in (2013, 2014, 2015)}, 2015, 1, 1)
    assert coef[0] / desv[0] == pytest.approx(0.05)


def test_censo_anterior_y_datos_que_faltan():
    zonas = zonas_inventadas(n=6)
    zonas["01"]["sin_act"] = {2016: 0.5, 2019: 0.9}
    assert t.variables(zonas["01"], REF, 2019, 3)[-1] == 0.5   # el de 2019 no es anterior a 2019
    assert np.isnan(t.variables(zonas["01"], REF, 2016, 3)[-1])
    del zonas["02"]["renta"][2020]
    e = t.estimar(zonas, REF, NAC, 2020, 1, t.BASE + t.EXTRA)
    assert all(np.isfinite(e[m]["02"]) for m in e)


def test_inercia_de_ls():
    e = t.estimar(zonas_inventadas(), REF, NAC, 2020, 3, t.BASE)
    g = np.log(1.04)
    total = 3 * 0.02 + (0.67 + 0.26 - 0.10) * (g - 0.02)
    assert e["Ls"]["05"] / e["As"]["05"] == pytest.approx(np.exp(total))


def test_veredicto_exige_todo():
    def caso(n=6, **cambios):
        v = {"error_pct": 8.0, "parejas_pct": 62.0, "años_parejas_sobre_50": 5, "cobertura_pct": 80.0, **cambios}
        return {"partidas": list(range(n)), "metodos": {
            "A": {"error_pct": 12.0}, "B": {"error_pct": 10.0}, "V2": v,
            "As": {"error_pct": 9.5, "parejas_pct": 56.0}}}

    assert t.veredicto(caso())["resultado"] == "se da por bueno"
    for cambio in ({"error_pct": 8.6}, {"parejas_pct": 60.5}, {"años_parejas_sobre_50": 3}, {"cobertura_pct": 95.0}):
        assert t.veredicto(caso(**cambio))["resultado"] == "no se da por bueno"
    assert t.veredicto(caso(n=4))["resultado"] == "evidencia insuficiente"


def test_la_reserva_no_se_abre_dos_veces(tmp_path, monkeypatch):
    salida = tmp_path / "r.json"
    salida.write_text(json.dumps({"reserva": []}), encoding="utf-8")
    monkeypatch.setattr(t, "SALIDA", salida)
    monkeypatch.setattr(t, "PANEL", tmp_path / "no_existe.json")   # ni siquiera llega a leer el panel
    assert t.main() == 1
