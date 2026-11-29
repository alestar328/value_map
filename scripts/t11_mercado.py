"""T11 · Mercado de la vivienda: alquiler (Incasòl) y compraventas (notarios).

Uso (desde WSL):
    python scripts/t11_mercado.py            # descarga si falta, carga y deshace
    python scripts/t11_mercado.py --apply    # carga y confirma

Fase 1 de la revalorización (decisión del usuario, 2026-11-27): cargar series
oficiales de precio, que además alimentan el bloque de dinámica (T8).

Fuentes (no se usa ningún portal inmobiliario):
- Incasòl, fianzas de alquiler (Generalitat, Secretaria d'Habitatge): contratos
  firmados, no precios de oferta. Anual desde 2000.
    · Barcelona por barrio: alquiler medio (€/mes), €/m² y número de contratos.
    · Por municipio (para Sabadell y el total de Barcelona): €/mes y contratos.
  Licencia: Llicència oberta d'ús d'informació – Catalunya (con atribución).
  "No se publican los ámbitos con menos de seis contratos": esos años no se cargan.
- Notarios (Open Data BCN, CC BY 4.0): compraventas de vivienda por barrio y
  mes desde 2012; se suman por año completo. ".." = valor protegido por secreto
  estadístico: el año se carga igualmente, con el número de meses con dato.

El precio de venta por barrio (Registradores) lo carga T12, no este script. En
las fuentes de T11, Sabadell no tiene datos por barrio.

Métricas (block = 'dinamica', periodo = año natural):
    incasol_lloguer_eur_mes, incasol_lloguer_eur_m2, incasol_contractes
        (barrio de BCN; y por ciudad, city_code, las dos primeras sin m²)
    notaris_compravendes_habitatge, notaris_compravendes_mesos_amb_dada (barrio de BCN)
"""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_INC = ROOT / "data" / "raw" / "incasol"
RAW_NOT = ROOT / "data" / "raw" / "bcn_notaris"
USER_AGENT = "value_map-etl/0.1 (indice urbano, datos abiertos)"

GENCAT = ("https://habitatge.gencat.cat/web/.content/home/dades/estadistiques/"
          "01_Estadistiques_de_construccio_i_mercat_immobiliari/03_Mercat_de_lloguer/")
PAG_BCN = ("https://habitatge.gencat.cat/ca/dades/indicadors_estadistiques/estadistiques_de_construccio_i_"
           "mercat_immobiliari/mercat_de_lloguer/lloguers-barcelona-per-districtes-i-barris/")
PAG_MUN = ("https://habitatge.gencat.cat/ca/dades/indicadors_estadistiques/estadistiques_de_construccio_i_"
           "mercat_immobiliari/mercat_de_lloguer/lloguers-per-ambits-geografics/")
# fichero → (URL, métrica, nivel)
INCASOL = {
    "anual_bcn_lloguer.xlsx": (GENCAT + "03_Lloguers_Barcelona_per_districtes_i_barris/anual_bcn_lloguer.xlsx",
                               "incasol_lloguer_eur_mes", "barri"),
    "anual_bcn_lloguer_m2.xlsx": (GENCAT + "03_Lloguers_Barcelona_per_districtes_i_barris/anual_bcn_lloguer_m2.xlsx",
                                  "incasol_lloguer_eur_m2", "barri"),
    "anual_bcn_contractes.xlsx": (GENCAT + "03_Lloguers_Barcelona_per_districtes_i_barris/anual_bcn_contractes.xlsx",
                                  "incasol_contractes", "barri"),
    "municipis_anual_lloguer.xlsx": (GENCAT + "02_Lloguers_per_ambits_geografics/Lloguer_mitja/municipis_anual_lloguer.xlsx",
                                     "incasol_lloguer_eur_mes", "municipi"),
    "municipis_anual_contractes.xlsx": (GENCAT + "02_Lloguers_per_ambits_geografics/Fitxers_contractes/municipis_anual_contractes.xlsx",
                                        "incasol_contractes", "municipi"),
}
LIC_GENCAT = "Llicència oberta d'ús d'informació – Catalunya"
ATTR_INC = "Generalitat de Catalunya, Secretaria d'Habitatge, a partir de les fiances de lloguer de l'INCASÒL"
MUNICIPIOS = {"08019": "bcn", "08187": "sbd"}   # código INE → ciudad

CKAN = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id="
PKG_NOT = "notaris_compravendes_trans_tip_us"
LIC_BCN = "CC BY 4.0"
ATTR_NOT = "Ajuntament de Barcelona a partir dels registres notarials (Open Data BCN)"


@dataclass(frozen=True)
class Dato:
    metric: str
    año: int
    value: float
    barrio: str | None = None   # código de barrio de BCN ("01".."73")
    ciudad: str | None = None


# Lectura -------------------------------------------------------------------------

def _año(c) -> int | None:
    s = str(c).strip() if c is not None else ""
    return int(s) if re.fullmatch(r"(19|20)\d\d", s) else None


def leer_incasol(filas, metric: str, nivel: str) -> list[Dato]:
    """Filas de una hoja del Incasòl (lista de tuplas) → datos.

    Cabecera: la fila cuya primera celda es 'Codi' y el resto, años. Barrios
    de BCN: código 1-73 en la primera columna tras la fila 'Barris'. Municipios:
    código INE de 5 cifras. 0 o vacío = no publicado (menos de 6 contratos)."""
    años: dict[int, int] = {}
    out: list[Dato] = []
    en_barris = nivel == "municipi"
    for fila in filas:
        if not fila:
            continue
        c0 = fila[0]
        if str(c0).strip() == "Codi":
            años = {i: a for i, c in enumerate(fila) if (a := _año(c))}
            continue
        if not años:
            continue
        if nivel == "barri" and isinstance(fila[1], str) and fila[1].strip().startswith("Barris"):
            en_barris = True
            continue
        clave: dict = {}
        if nivel == "barri":
            if not en_barris or not isinstance(c0, (int, float)):
                continue
            clave = {"barrio": f"{int(c0):02d}"}
        else:
            ciudad = MUNICIPIOS.get(str(c0).strip().zfill(5)) if c0 is not None else None
            if not ciudad:
                continue
            clave = {"ciudad": ciudad}
        for i, a in años.items():
            v = fila[i] if i < len(fila) else None
            if isinstance(v, (int, float)) and v > 0:
                out.append(Dato(metric, a, float(v), **clave))
    return out


def leer_xlsx(path: Path) -> list[tuple]:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return list(wb[wb.sheetnames[0]].iter_rows(values_only=True))


def leer_notaris(texto: str) -> tuple[list[Dato], dict]:
    """CSV mensual de notarios → compraventas de vivienda por barrio y año completo."""
    suma: dict[tuple[str, int], float] = defaultdict(float)
    meses: dict[tuple[str, int], set] = defaultdict(set)
    meses_año: dict[int, set] = defaultdict(set)
    for r in csv.DictReader(io.StringIO(texto.lstrip("﻿"))):
        if r["Tipologia_Us_Desc"].strip() != "Residencial":
            continue
        a, m = int(r["Any"]), int(r["Mes"])
        meses_año[a].add(m)
        b = f"{int(r['Codi_Barri']):02d}"
        n = r["Nombre"].strip()
        meses[(b, a)]  # el barrio existe ese año aunque el dato esté protegido
        if re.fullmatch(r"\d+", n):
            suma[(b, a)] += int(n)
            meses[(b, a)].add(m)
    completos = {a for a, ms in meses_año.items() if len(ms) == 12}
    out = []
    for (b, a), ms in meses.items():
        if a in completos:
            out.append(Dato("notaris_compravendes_habitatge", a, suma[(b, a)], barrio=b))
            out.append(Dato("notaris_compravendes_mesos_amb_dada", a, float(len(ms)), barrio=b))
    return out, {"años_completos": sorted(completos), "años_parciales": sorted(set(meses_año) - completos)}


# Descarga -----------------------------------------------------------------------

def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


REFRESCO_DIAS = 25  # el Incasòl actualiza los ficheros cada trimestre: se vuelven a bajar si son viejos


def ensure_incasol() -> dict[str, Path]:
    RAW_INC.mkdir(parents=True, exist_ok=True)
    out = {}
    for f, (url, _, _) in INCASOL.items():
        p = RAW_INC / f
        if not p.exists() or time.time() - p.stat().st_mtime > REFRESCO_DIAS * 86400:
            print(f"Descargando {f}")
            p.write_bytes(_get(url))
        out[f] = p
    return out


def ensure_notaris() -> dict[int, Path]:
    RAW_NOT.mkdir(parents=True, exist_ok=True)
    res = json.loads(_get(CKAN + PKG_NOT))["result"]["resources"]
    out = {}
    for r in res:
        m = re.fullmatch(r"(\d{4})_notaris_compravendes_trans_tip_us\.csv", r.get("name", ""))
        if not m:
            continue
        a = int(m.group(1))
        p = RAW_NOT / f"{a}.csv"
        # El año en curso se vuelve a bajar (se completa mes a mes).
        if not p.exists() or a >= date.today().year - 1:
            p.write_bytes(_get(r["url"]))
        out[a] = p
    return out


# Carga en BD ---------------------------------------------------------------------

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def upsert_source(con, slug, title, url, lic, attr, path: Path) -> int:
    digest = sha256(path)
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=title, url=url, lic=lic, attr=attr, sha=digest)
    if rows:
        return rows[0][0]
    return con.run("select id from sources where slug = :s and sha256 = :h", s=slug, h=digest)[0][0]


def cargar(con, datos: list[Dato], src: int, ids: dict[str, int]) -> int:
    if not datos:
        return 0
    raros = sorted({d.barrio for d in datos if d.barrio and d.barrio not in ids})
    if raros:
        raise ValueError(f"Barrios que no están en la BD: {raros}")
    con.run(
        "insert into indicators (neighbourhood_id, city_code, block, metric, period_start, period_end, value, source_id) "
        "select n, c, 'dinamica', m, make_date(a, 1, 1), make_date(a, 12, 31), v, :src from unnest("
        "cast(:ns as bigint[]), cast(:cs as text[]), cast(:ms as text[]), cast(:as_ as int[]), cast(:vs as float8[])) "
        "as u(n, c, m, a, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        src=src,
        ns=[ids[d.barrio] if d.barrio else None for d in datos],
        cs=[d.ciudad for d in datos],
        ms=[d.metric for d in datos], as_=[d.año for d in datos], vs=[d.value for d in datos],
    )
    return len(datos)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    inc = ensure_incasol()
    notaris = ensure_notaris()
    por_fichero = {f: leer_incasol(leer_xlsx(p), INCASOL[f][1], INCASOL[f][2]) for f, p in inc.items()}
    not_datos, not_info = [], {"años_completos": [], "años_parciales": []}
    not_por_año = {}
    for a, p in sorted(notaris.items()):
        ds, info = leer_notaris(p.read_text(encoding="utf-8-sig"))
        not_por_año[a] = ds
        not_info["años_completos"] += info["años_completos"]
        not_info["años_parciales"] += info["años_parciales"]

    from db import connect

    con = connect()
    try:
        ids = {code: nid for code, nid in con.run("select code, id from neighbourhoods where city_code = 'bcn'")}
        con.run("begin")
        try:
            for f, ds in por_fichero.items():
                pag = PAG_BCN if INCASOL[f][2] == "barri" else PAG_MUN
                src = upsert_source(con, f"incasol_{f.removesuffix('.xlsx')}",
                                    f"Incasòl, fiances de lloguer: {f}", pag, LIC_GENCAT, ATTR_INC, inc[f])
                n = cargar(con, ds, src, ids)
                años = sorted({d.año for d in ds})
                print(f"{f}: {n} datos; años {años[0]}-{años[-1]}; "
                      f"{len({d.barrio or d.ciudad for d in ds})} ámbitos")
            for a, ds in not_por_año.items():
                src = upsert_source(con, f"bcn_notaris_compravendes_{a}", f"Compravendes per tipologia d'ús, {a}",
                                    f"https://opendata-ajuntament.barcelona.cat/data/dataset/{PKG_NOT}",
                                    LIC_BCN, ATTR_NOT, notaris[a])
                not_datos += ds
                cargar(con, ds, src, ids)
            tot = {a: sum(d.value for d in ds if d.metric == "notaris_compravendes_habitatge")
                   for a, ds in not_por_año.items() if ds}
            print(f"notarios: {len(not_datos)} datos; años completos {not_info['años_completos']}; "
                  f"parciales (no se cargan) {not_info['años_parciales']}")
            print("   compraventas de vivienda en BCN por año (con dato publicado): "
                  + ", ".join(f"{a}: {v:.0f}" for a, v in tot.items()))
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
