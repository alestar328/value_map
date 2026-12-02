"""Tests de T18 (Lima). Sin red ni base de datos."""

import json
import sys
from datetime import date
from pathlib import Path

import h3
import pytest
from shapely.geometry import box

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import t18_lima as t18  # noqa: E402
import t2_cuadricula as t2  # noqa: E402
import t8_indice as t8  # noqa: E402

MIRAFLORES = (-12.121, -77.030)


def via(rol, *puntos):
    return {"type": "way", "role": rol, "geometry": [{"lon": x, "lat": y} for x, y in puntos]}


def test_poligono_une_tramos_y_resta_huecos():
    rel = {"tags": {"name": "X"}, "members": [
        via("outer", (0, 0), (4, 0), (4, 4)), via("outer", (4, 4), (0, 4), (0, 0)),
        via("inner", (1, 1), (2, 1), (2, 2), (1, 2), (1, 1)),
        {"type": "node", "role": "admin_centre"},
    ]}
    assert t18.poligono(rel).area == pytest.approx(15)


def test_poligono_abierto_falla():
    with pytest.raises(ValueError, match="sin cerrar"):
        t18.poligono({"tags": {"name": "X"}, "members": [via("outer", (0, 0), (4, 0), (4, 4))]})


def test_urbanizadas_rellena_huecos_pero_no_el_desierto():
    centro = h3.latlng_to_cell(*MIRAFLORES, t2.RES)
    anillo = set(h3.grid_ring(centro, 1))
    celdas = set(h3.grid_disk(centro, 2))
    assert t18.urbanizadas(celdas, anillo) == anillo | {centro}
    assert t18.urbanizadas(celdas, {centro}) == {centro}
    # Una calle fuera de los distritos no añade celdas.
    assert t18.urbanizadas({centro}, anillo) == set()


def test_teselas_cubren_la_caja_sin_huecos():
    cajas = [tuple(map(float, c.split(","))) for c in t18.teselas(-12.6, -77.2, -11.4, -76.6, 3, 2)]
    assert len(cajas) == 6
    assert sum((n - s) * (e - w) for s, w, n, e in cajas) == pytest.approx(1.2 * 0.6)
    assert (min(c[0] for c in cajas), max(c[3] for c in cajas)) == (-12.6, -76.6)


def test_leer_elementos_no_repite(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps({"elements": [{"type": "way", "id": 1}, {"type": "node", "id": 1}]}))
    b.write_text(json.dumps({"elements": [{"type": "way", "id": 1}, {"type": "way", "id": 2}]}))
    assert len(t18.leer_elementos([a, b])) == 3


def test_calculo_y_exportacion(tmp_path):
    lat, lon = MIRAFLORES
    distritos = [t2.Barrio("150122", "Oeste", t2.to_multi(box(lon - 0.01, lat - 0.01, lon, lat + 0.01))),
                 t2.Barrio("150130", "Este", t2.to_multi(box(lon, lat - 0.01, lon + 0.01, lat + 0.01)))]
    celdas = t2.cover(distritos, proj=t18.PROJ)
    hexes = t18.reparto(celdas, distritos)
    assert max(h.dentro for h in hexes.values()) == pytest.approx(1, abs=1e-6)
    # Un hexágono de resolución 9 mide unos 0,1 km²: comprueba que la proyección es la de Lima.
    assert 70_000 < t2.to_m(celdas[0].geom, t18.PROJ).area < 140_000

    # Cuanto más al este, más lejos de todo: el distrito oeste debe tener mejor nota.
    dist = {c.h3: 1000 + 1e5 * (h3.cell_to_latlng(c.h3)[1] - lon + 0.01) for c in celdas}
    d = {"distritos": distritos, "celdas": celdas, "fecha_osm": date(2026, 12, 1),
         "servicios": {m: dict(dist) for m in t8.SERVICIOS}}
    cfg = t8.read_pesos()
    notas, por_distrito = t18.calcular(d, cfg)
    assert por_distrito[150122]["total"][0] > por_distrito[150130]["total"][0]
    assert {c for bl in notas.values() for c in [bl["total"][1]]} == {"baja"}

    out, priv = tmp_path / "out", tmp_path / "priv"
    r = t18.exportar(d, notas, por_distrito, "2026-12", cfg["version"], out, priv)
    assert r["distritos"] == 2
    meta = json.loads((out / "2026-12" / "meta.json").read_text(encoding="utf-8"))
    assert meta["bloques"] == {"lim": ["total", "servicios"]}
    geo = json.loads((out / "2026-12" / "hexagonos.geojson").read_text(encoding="utf-8"))
    assert {f["properties"]["ubigeo"] for f in geo["features"]} == {150122, 150130}
    claves = {f"d_{c}" for c in ("metro_tren", "bus", "colegio", "salud", "supermercado")}
    assert all(claves <= set(f["properties"]) for f in geo["features"])
    assert all(f["properties"]["d_bus"] % 10 == 0 for f in geo["features"])
    zonas = json.loads((priv / "2026-12" / "zonas.json").read_text(encoding="utf-8"))
    assert set(zonas["barrios"]) == {"150122", "150130"} and len(zonas["hex"]) == r["hexagonos"]
    assert json.loads((priv / "actual.json").read_text()) == {"periodo": "2026-12"}


def test_exportacion_real_si_existe():
    actual = t18.PRIVADO / "actual.json"
    if not actual.exists():
        pytest.skip("Lima sin exportar")
    periodo = json.loads(actual.read_text())["periodo"]
    zonas = json.loads((t18.PRIVADO / periodo / "zonas.json").read_text(encoding="utf-8"))
    assert len(zonas["barrios"]) == t18.N_DISTRITOS
    assert all(b.startswith("1501") for b in zonas["barrios"])
    assert all("servicios" in z["notas"] for z in zonas["hex"].values())
