"""Tests del runner de migraciones (sin base de datos)."""

import pytest

from migrate import Migration, discover, pending


def write(tmp_path, name, sql="select 1;"):
    (tmp_path / name).write_text(sql, encoding="utf-8")


def test_discover_ordena_por_numero(tmp_path):
    write(tmp_path, "0002_b.sql")
    write(tmp_path, "0001_a.sql")
    assert [m.filename for m in discover(tmp_path)] == ["0001_a.sql", "0002_b.sql"]


@pytest.mark.parametrize("name", ["1_a.sql", "0001-a.sql", "0001_A.sql"])
def test_discover_rechaza_nombres_raros(tmp_path, name):
    write(tmp_path, name)
    with pytest.raises(ValueError):
        discover(tmp_path)


def test_discover_rechaza_numero_repetido(tmp_path):
    write(tmp_path, "0001_a.sql")
    write(tmp_path, "0001_b.sql")
    with pytest.raises(ValueError):
        discover(tmp_path)


def test_pending_devuelve_las_no_aplicadas():
    a, b = Migration("0001_a.sql", "select 1;"), Migration("0002_b.sql", "select 2;")
    assert pending([a, b], {a.filename: a.sha256}) == [b]


def test_pending_falla_si_una_aplicada_cambio():
    a = Migration("0001_a.sql", "select 1;")
    with pytest.raises(RuntimeError, match="ha cambiado"):
        pending([a], {a.filename: "0" * 64})


def test_pending_falla_si_falta_un_fichero_aplicado():
    with pytest.raises(RuntimeError, match="sin fichero"):
        pending([], {"0001_a.sql": "0" * 64})


def test_la_migracion_t1_existe_y_se_lee():
    names = [m.filename for m in discover()]
    assert names[0] == "0001_t1_esquema.sql"
