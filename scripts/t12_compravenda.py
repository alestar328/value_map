"""T12 · Precio de venta de la vivienda usada (Registradores, vía Generalitat).

Uso (desde WSL):
    python scripts/t12_compravenda.py            # descarga si falta, carga y deshace
    python scripts/t12_compravenda.py --apply    # carga y confirma

Paso 1 del comparador (decisión del usuario, 2026-11-29): series para probar con
datos pasados (scripts/t13_prueba.py) si se puede estimar el precio futuro.

Fuente: Generalitat de Catalunya, Servei d'Estudis i Documentació d'Habitatge, con
datos del Col·legi de Registradors. Escrituras inscritas, por fecha de inscripción
(no de firma) y m² CONSTRUIDOS. Solo vivienda usada: la nueva cambia mucho según
la promoción que se entregue cada año.
- Barcelona: 73 barrios y ciudad, 2013 → hoy. Sabadell: solo ciudad, 2013 → hoy.
- El precio no se publica si hay pocas ventas: esa celda no se carga.
Licencia: condiciones generales de reutilización de gencat.cat (también para uso
comercial): citar la fuente y la fecha de actualización, sin desvirtuar los datos.

Métricas (block = 'dinamica'; año natural, más los últimos 12 meses publicados):
    registradors_usat_vendes, registradors_usat_m2 (superficie media),
    registradors_usat_eur (precio medio), registradors_usat_eur_m2
"""

import argparse
import calendar
import re
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from t11_mercado import LIC_GENCAT, _get, upsert_source

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "registradors"
REFRESCO_DIAS = 25
_B = ("https://habitatge.gencat.cat/web/.content/home/dades/estadistiques/"
      "01_Estadistiques_de_construccio_i_mercat_immobiliari/02_Compravenda_i_preu_de_venda/")
_C = _B + "02_Compravendes_d_habitatges_registrades_i_el_preu_de_venda/"
PAG = ("https://habitatge.gencat.cat/ca/dades/indicadors_estadistiques/estadistiques_de_construccio_i_"
       "mercat_immobiliari/estadistica-de-les-compravendes/")
ATTR = ("Generalitat de Catalunya, Servei d'Estudis i Documentació d'Habitatge, a partir de dades "
        "del Col·legi de Registradors de la Propietat")

_BCN = {a: f"BCN_usat_{'anual' if a <= 2016 else 'acum1any'}_{a}.{'xls' if a <= 2017 or a == 2020 else 'xlsx'}"
        for a in range(2013, 2025)}
_SBD = {2013: "4t13acum.xls", 2014: "4t14acum.xls", 2015: "4t15acum.xls", 2016: "4t16acum.xls",
        2017: "4t17acumulat.xls", 2018: "4t18acumulat.xls", 2019: "4t19acumulat.xls", 2020: "2020.xls",
        2021: "2021.xls", 2022: "2022.xls", 2023: "4t23_acum.xls", 2024: "4t24_acum.xlsx"}


def ficheros() -> list[tuple[str, int, str, str]]:
    """(ámbito, año, formato, URL). Formato 'antic' (hasta 2024) o 'nou' (desde 2025)."""
    out = [("bcn", a, "antic", f"{_C}{a}/{f}") for a, f in _BCN.items()]
    for a, f in _SBD.items():
        # El fichero municipal de 2015 está colgado en otra carpeta.
        out.append(("sbd", a, "antic", f"{_B if a == 2015 else _C}{a}/MUN_COM_usat_{f}"))
    for a in (2025, 2026):
        out.append(("bcn", a, "nou", f"{_C}{a}/Trimestrals_Barcelona_{a}.xlsx"))
        out.append(("sbd", a, "nou", f"{_C}{a}/Trimestrals_per_municipis_{a}.xlsx"))
    return out


@dataclass(frozen=True)
class Fila:
    ini: date
    fin: date
    vendes: float
    m2: float | None
    eur: float | None
    eur_m2: float | None
    barrio: str | None = None
    ciudad: str | None = None

    def metricas(self) -> dict[str, float]:
        d = {"vendes": self.vendes, "m2": self.m2, "eur": self.eur, "eur_m2": self.eur_m2}
        return {f"registradors_usat_{k}": v for k, v in d.items() if v is not None}


# Lectura -------------------------------------------------------------------------

def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def _txt(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def periodo(filas, año: int, hoja: str) -> tuple[date, date]:
    """Periodo de la hoja. Falla si la cabecera no menciona el año esperado: así no se carga otro por error."""
    m = re.fullmatch(r"(\d)t(\d\d)acum_1any", hoja)
    if m and int(m[1]) != 4:
        fin_a, mes = 2000 + int(m[2]), int(m[1]) * 3
        ini, fin = date(fin_a - 1, mes + 1, 1), date(fin_a, mes, calendar.monthrange(fin_a, mes)[1])
    else:
        ini, fin = date(año, 1, 1), date(año, 12, 31)
    cab = " ".join(_txt(c) for f in filas[:6] for c in f)
    vistos = {int(x) for x in re.findall(r"(?<!\d)20[12]\d(?!\d)", cab)}
    if vistos != {ini.year, fin.year}:
        raise ValueError(f"Hoja {hoja!r}: esperaba {ini}..{fin} y la cabecera menciona {sorted(vistos)}")
    return ini, fin


def columnas_nou(filas) -> list[int]:
    """Formato 2025+: columnas 'Habitatge usat' de ventas, superficie, precio y €/m² (en ese orden)."""
    for i, f in enumerate(filas):
        cols = [j for j, c in enumerate(f) if _txt(c) == "Habitatge usat"]
        if i and len(cols) >= 4:
            grupos = [(j, _txt(c)) for j, c in enumerate(filas[i - 1]) if _txt(c)]
            for col, q in zip(cols, ["Nre. Compravendes", "Superfície mitjana", "Preu total", "Preu / m2"]):
                g = ([t for j, t in grupos if j <= col] or [""])[-1]
                if not g.startswith(q):
                    raise ValueError(f"Columna {col}: esperaba {q!r} y el grupo es {g!r}")
            return cols[:4]
    raise ValueError("No encuentro las columnas 'Habitatge usat'")


def leer(filas, ambito: str, formato: str, ini: date, fin: date) -> list[Fila]:
    cols = columnas_nou(filas) if formato == "nou" else None
    out, en_barris = [], False
    for f in filas:
        cab = [_txt(c) for c in f[:2]]
        if any(c.startswith("Barris") for c in cab):
            en_barris = True
            continue
        clave: dict = {}
        if ambito == "bcn":
            if any(c.rstrip("*").strip() == "Barcelona" for c in cab):
                clave = {"ciudad": "bcn"}
            elif en_barris and len(f) > 1 and _num(f[0]) and cab[1]:
                clave = {"barrio": f"{int(f[0]):02d}"}
        elif "Sabadell" in cab:
            clave = {"ciudad": "sbd"}
        if not clave:
            continue
        if cols is None:
            # Formato antiguo: las cuatro columnas van justo después del nombre.
            k = max(j for j, c in enumerate(cab) if c) + 1
            idx = [k, k + 1, k + 2, k + 3]
        else:
            idx = cols
        n, m2, miles, eur_m2 = (_num(f[j]) if j < len(f) else None for j in idx)
        if n is None:
            continue
        x = Fila(ini, fin, n, m2, miles * 1000 if miles else None, eur_m2, **clave)
        comprobar(x)
        out.append(x)
    return out


def comprobar(x: Fila) -> None:
    """Detecta columnas cambiadas. (La media de €/m² no es exactamente precio medio / m² medios.)"""
    if x.vendes != int(x.vendes):
        raise ValueError(f"Las ventas no son un entero: {x}")
    if x.eur_m2 and not 300 <= x.eur_m2 <= 20000:
        raise ValueError(f"€/m² fuera de rango: {x}")
    if x.eur and x.m2 and x.eur_m2 and x.vendes >= 30 and not 0.6 <= (x.eur / x.m2) / x.eur_m2 <= 1.7:
        raise ValueError(f"Precio, superficie y €/m² no cuadran: {x}")


def libro(path: Path) -> dict:
    """Nombre de hoja → función que devuelve sus filas."""
    if path.suffix == ".xls":
        import xlrd

        wb = xlrd.open_workbook(str(path))
        return {s.name: (lambda s=s: [tuple(None if c == "" else c for c in s.row_values(i))
                                      for i in range(s.nrows)]) for s in wb.sheets()}
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return {s.title: (lambda s=s: list(s.iter_rows(values_only=True))) for s in wb.worksheets}


def elegir_hoja(nombres: list[str], ambito: str, año: int, formato: str) -> str:
    if formato == "nou":
        if str(año) in nombres:
            return str(año)
        # Año en curso: los últimos 12 meses más recientes.
        return max(n for n in nombres if re.fullmatch(r"\dt\d\dacum_1any", n))
    if ambito == "sbd":
        return "Vallès Occidental"
    yy = año % 100
    return next(n for n in nombres if n in (str(año), f"4t{yy}_acum", f"4t{yy}acum_1any"))


def leer_fichero(path: Path, ambito: str, año: int, formato: str) -> list[Fila]:
    hojas = libro(path)
    hoja = elegir_hoja(list(hojas), ambito, año, formato)
    filas = hojas[hoja]()
    out = leer(filas, ambito, formato, *periodo(filas, año, hoja))
    ciudades = [x for x in out if x.ciudad]
    barrios = {x.barrio for x in out if x.barrio}
    if len(ciudades) != 1 or (ambito == "bcn" and len(barrios) < 65):
        raise ValueError(f"{path.name}: {len(ciudades)} filas de ciudad y {len(barrios)} barrios")
    return out


# Descarga y carga -----------------------------------------------------------------

def descargar(ambito: str, año: int, url: str) -> Path:
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / f"{ambito}_{año}{Path(url).suffix}"
    viejo = p.exists() and año >= 2025 and time.time() - p.stat().st_mtime > REFRESCO_DIAS * 86400
    if not p.exists() or viejo:
        p.write_bytes(_get(url))
    return p


def leer_todo() -> list[tuple[str, int, Path, list[Fila]]]:
    out = []
    for ambito, año, formato, url in ficheros():
        p = descargar(ambito, año, url)
        out.append((ambito, año, p, leer_fichero(p, ambito, año, formato)))
    return out


def cargar(con, filas: list[Fila], src: int, ids: dict[str, int]) -> int:
    raros = sorted({x.barrio for x in filas if x.barrio and x.barrio not in ids})
    if raros:
        raise ValueError(f"Barrios que no están en la BD: {raros}")
    t = [(ids[x.barrio] if x.barrio else None, x.ciudad, m, x.ini, x.fin, v)
         for x in filas for m, v in x.metricas().items()]
    con.run(
        "insert into indicators (neighbourhood_id, city_code, block, metric, period_start, period_end, value, source_id) "
        "select n, c, 'dinamica', m, i, f, v, :src from unnest(cast(:ns as bigint[]), cast(:cs as text[]), "
        "cast(:ms as text[]), cast(:ini as date[]), cast(:fin as date[]), cast(:vs as float8[])) as u(n, c, m, i, f, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        src=src, ns=[x[0] for x in t], cs=[x[1] for x in t], ms=[x[2] for x in t],
        ini=[x[3] for x in t], fin=[x[4] for x in t], vs=[x[5] for x in t])
    return len(t)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)
    todo = leer_todo()

    from db import connect

    con = connect()
    try:
        ids = {c: i for c, i in con.run("select code, id from neighbourhoods where city_code = 'bcn'")}
        con.run("begin")
        try:
            total = 0
            for ambito, año, p, filas in todo:
                src = upsert_source(con, f"registradors_{ambito}_{año}",
                                    f"Compravendes d'habitatge usat registrades, {ambito} {año}",
                                    PAG, LIC_GENCAT, ATTR, p)
                total += cargar(con, filas, src, ids)
                c = next(x for x in filas if x.ciudad)
                bs = [x for x in filas if x.barrio]
                linea = f"{ambito} {c.ini}..{c.fin}: {c.vendes:.0f} ventas, {c.eur_m2:.0f} €/m², {c.eur:.0f} €"
                if bs:
                    linea += (f"; barrios {len(bs)}, con precio {sum(x.eur_m2 is not None for x in bs)}, "
                              f"con 30+ ventas {sum(x.vendes >= 30 for x in bs)}")
                print(linea)
            print(f"{total} datos")
        except Exception:
            con.run("rollback")
            raise
        con.run("commit" if args.apply else "rollback")
        print("Confirmado." if args.apply else "Deshecho (usa --apply para confirmar).")
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
