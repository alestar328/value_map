"""Tests de T16: precios reales para el comparador."""

from datetime import date

import t16_comparador as t

A24 = (date(2024, 1, 1), date(2024, 12, 31))
A25 = (date(2025, 1, 1), date(2025, 12, 31))
ULT = (date(2025, 7, 1), date(2026, 6, 30))


def filas(ciudad, barrio, periodo, eur, ventas, m2=70.0):
    p = t.PREFIJO
    return [(ciudad, barrio, p + "eur_m2", *periodo, eur), (ciudad, barrio, p + "vendes", *periodo, ventas),
            (ciudad, barrio, p + "m2", *periodo, m2)]


def test_serie_solo_con_años_naturales_y_hoy_con_los_ultimos_12_meses():
    out = t.montar(filas("bcn", 1, A24, 3000, 50) + filas("bcn", 1, A25, 3300, 60) + filas("bcn", 1, ULT, 3500, 40))
    b = out["barrios"]["1"]
    assert b["serie"] == {"2024": 3000, "2025": 3300}
    assert b["hoy"] == {"eur_m2": 3500, "ventas": 40, "m2": 70.0, "desde": "2025-07-01", "hasta": "2026-06-30"}
    assert b["ciudad"] == "bcn"


def test_los_periodos_con_pocas_ventas_no_se_exportan():
    n = t.MIN_VENTAS
    b = t.montar(filas("bcn", 1, A24, 3000, n - 1) + filas("bcn", 1, A25, 3300, n))["barrios"]["1"]
    assert b["serie"] == {"2025": 3300}


def test_un_barrio_sin_ventas_recientes_no_muestra_un_precio_antiguo():
    out = t.montar(filas("bcn", None, ULT, 5000, 9000) + filas("bcn", 1, A25, 3300, 60) + filas("bcn", 1, ULT, 9999, 5))
    assert out["barrios"]["1"]["hoy"] is None
    assert out["barrios"]["1"]["serie"] == {"2025": 3300}
    assert out["ciudades"]["bcn"]["hoy"]["eur_m2"] == 5000


def test_cada_ciudad_tiene_su_ultimo_periodo_y_no_se_inventan_barrios():
    out = t.montar(filas("bcn", None, ULT, 5000, 900) + filas("sbd", None, A25, 2400, 300))
    assert out["ciudades"]["sbd"]["hoy"]["hasta"] == "2025-12-31"
    assert out["barrios"] == {}
