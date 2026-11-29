"""Tests de T12 (precio de venta de los Registradores). No usan la red ni la BD."""

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import t12_compravenda as t  # noqa: E402

INI, FIN = date(2024, 1, 1), date(2024, 12, 31)

ANTIC = [
    ("Compravendes registrades d'habitatge usat", None, None, None, None, None),
    ("Període: Any 2024", None, None, None, None, None),
    ("Codi", None, "Habitatges", "(m2 construïts)", "(milers d'€)", "mitjà"),
    (None, "Barcelona*", 13969, 79.49, 370.6, 4403.9),
    ("Districtes municipals", None, None, None, None, None),
    (1, "Ciutat Vella", 1349, 65.9, 273.8, 4137.7),
    (None, "Barris", None, None, None, None),
    (1, "el Raval", 637, 60.6, 187.8, 3157.6),
    (12, "la Marina del Prat Vermell", 2, 70.0, 0, 0),  # precio protegido
]

VACIO = [None] * 4
NOU = [
    ("Període: gener 2025 - desembre 2025",),
    (None, None, "Nre. Compravendes", *VACIO, "Superfície mitjana (m2 construïts)", *VACIO,
     "Preu total (milers d'euros)", None, None, None, "Preu / m2 construït", None, None),
    ("Codi", None, "Habitatges nous lliures", "Hab. nous protegits", "Habitatge usat", "Total", None,
     "Habitatges nous lliures", "Hab. nous protegits", "Habitatge usat", "Total", None,
     "Habitatge nou", "Habitatge usat", "Total", None, "Habitatge nou", "Habitatge usat", "Total"),
    (None, "Barris", *[None] * 17),
    (1, "el Raval", 52, 0, 610, 662, None, 53, 0, 61.95, 61.52, None,
     256.5, 219.1, 221.0, None, 4640.9, 3644.9, 3693.2),
]


def test_formato_antiguo_barrios_ciudad_y_precio_protegido():
    filas = t.leer(ANTIC, "bcn", "antic", INI, FIN)
    assert [(x.ciudad, x.barrio) for x in filas] == [("bcn", None), (None, "01"), (None, "12")]
    assert filas[1].eur == pytest.approx(187_800) and filas[1].eur_m2 == 3157.6  # el barrio, no el distrito 1
    assert set(filas[2].metricas()) == {"registradors_usat_vendes", "registradors_usat_m2"}


def test_formato_nuevo_usa_solo_vivienda_usada():
    (x,) = t.leer(NOU, "bcn", "nou", INI, FIN)
    assert (x.barrio, x.vendes, x.m2, x.eur_m2) == ("01", 610, 61.95, 3644.9)
    assert x.eur == pytest.approx(219_100)


def test_formato_nuevo_falla_si_cambian_las_columnas():
    mal = [NOU[0], tuple("Otra cosa" if c and str(c).startswith("Preu total") else c for c in NOU[1]), *NOU[2:]]
    with pytest.raises(ValueError, match="Preu total"):
        t.leer(mal, "bcn", "nou", INI, FIN)


def test_sabadell():
    (x,) = t.leer([("Sabadell", 1761, 85.96, 175.9, 2098.3, 17777.8, 281.7)], "sbd", "antic", INI, FIN)
    assert (x.ciudad, x.vendes, x.eur_m2) == ("sbd", 1761, 2098.3)


def test_periodo_comprueba_el_año():
    assert t.periodo(ANTIC, 2024, "4t24acum_1any") == (INI, FIN)
    with pytest.raises(ValueError, match="menciona"):
        t.periodo(ANTIC, 2023, "4t23acum_1any")
    assert t.periodo([("Juliol 2025- juny 2026",)], 2026, "2t26acum_1any") == (date(2025, 7, 1), date(2026, 6, 30))


def test_elegir_hoja():
    assert t.elegir_hoja(["4t17acum_1any", "3t17acum_1any"], "bcn", 2017, "antic") == "4t17acum_1any"
    assert t.elegir_hoja(["2025", "4t25", "3t25acum_1any"], "bcn", 2025, "nou") == "2025"
    assert t.elegir_hoja(["2t26acum", "2t26acum_1any", "1t26acum_1any"], "sbd", 2026, "nou") == "2t26acum_1any"


def test_comprobar_detecta_cifras_que_no_cuadran():
    with pytest.raises(ValueError, match="cuadran"):
        t.comprobar(t.Fila(INI, FIN, 100, 80, 400_000, 1500))
    with pytest.raises(ValueError, match="rango"):
        t.comprobar(t.Fila(INI, FIN, 100, 80, 400_000, 80))
