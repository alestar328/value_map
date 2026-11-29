"""Tests de T9: exportación de notas a ficheros estáticos para el mapa."""

import json
import os
from datetime import date

import pytest

import t9_exportar as t


def test_aplanar_redondea_y_omite_lo_que_falta():
    out = t.aplanar({"total": (61.2345, "alta"), "ruido": (10.05, "media")})
    assert out == {"s_total": 61.2, "c_total": "alta", "s_ruido": 10.1, "c_ruido": "media"} or \
        out == {"s_total": 61.2, "c_total": "alta", "s_ruido": 10.0, "c_ruido": "media"}
    assert "s_dinamica" not in out


def test_contexto_municipal_solo_años_completos():
    filas = [
        ("bcn", date(2024, 1, 1), date(2024, 12, 31), 100.0),
        ("bcn", date(2025, 1, 1), date(2025, 12, 31), 90.0),
        ("bcn", date(2026, 1, 1), date(2026, 6, 30), 50.0),     # semestre: no cuenta
        ("sbd", date(2025, 1, 1), date(2025, 12, 31), 10.0),
    ]
    assert t.contexto_municipal(filas) == {
        "bcn": {"año": 2025, "delitos": 90, "variacion_pct": -10.0},
        "sbd": {"año": 2025, "delitos": 10},
    }


def test_periodos_disponibles(tmp_path):
    for p in ["2026-11", "2026-12", "2027-01", "otra"]:
        (tmp_path / p).mkdir()
    (tmp_path / "periodos.json").write_text("[]")
    assert t.periodos_disponibles(tmp_path) == ["2027-01", "2026-12", "2026-11"]


@pytest.mark.db
def test_real_exporta_noviembre(tmp_path):
    from dotenv import load_dotenv

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    con = connect()
    try:
        if not con.run("select count(*) from scores where period = '2026-11-01'")[0][0]:
            pytest.skip("Sin notas de 2026-11")
        r = t.exportar(con, date(2026, 11, 1), tmp_path, tmp_path / "priv")
        n_hex = con.run("select count(distinct h3) from scores where period = '2026-11-01'")[0][0]
        assert r["hexagonos"] == n_hex
        assert r["barrios"] == con.run("select count(*) from neighbourhoods")[0][0]
        hexes = json.loads((tmp_path / "2026-11/hexagonos.geojson").read_text(encoding="utf-8"))
        props = hexes["features"][0]["properties"]
        assert {"id", "ciudad", "s_total", "c_total"} <= set(props)
        assert all(0 <= f["properties"]["s_total"] <= 100 for f in hexes["features"])
        meta = json.loads((tmp_path / "2026-11/meta.json").read_text(encoding="utf-8"))
        assert meta["bloques"]["sbd"] == ["total", "servicios"]
        v = meta["ventanas"]  # años por bloque para la leyenda "¿Qué mide?"
        assert v["trafico"] == "2023-2025" and v["ruido"] == "2022" and v["dinamica"]["reciente"] == "2023-2025"
        assert not any("rss" in a.lower() or "vanguardia" in a.lower() for a in meta["atribuciones"])
        assert json.loads((tmp_path / "periodos.json").read_text()) == ["2026-11"]
        # Copia privada para la API: un registro por hexágono y por barrio, con barrio asignado.
        z = json.loads((tmp_path / "priv/2026-11/zonas.json").read_text(encoding="utf-8"))
        assert len(z["hex"]) == n_hex and len(z["barrios"]) == r["barrios"]
        h = next(iter(z["hex"].values()))
        assert h["barrio"] is not None and h["notas"]["total"][1] in {"alta", "media", "baja"}
        assert json.loads((tmp_path / "priv/actual.json").read_text()) == {"periodo": "2026-11"}
    finally:
        con.close()


def test_contexto_alquiler():
    filas = [
        ("sbd", date(2024, 1, 1), date(2024, 12, 31), 794.78),
        ("sbd", date(2025, 1, 1), date(2025, 12, 31), 820.9),
        ("bcn", date(2025, 1, 1), date(2025, 12, 31), 1134.6),
    ]
    assert t.contexto_alquiler(filas) == {
        "sbd": {"año": 2025, "eur_mes": 821, "variacion_pct": 3.3},
        "bcn": {"año": 2025, "eur_mes": 1135},
    }
