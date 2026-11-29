"""T14 · Datos del modelo v2 (docs/PROTOCOLO_V2.md).

Uso (desde WSL):
    python scripts/t14_datos_v2.py

Descarga las fuentes en data/raw/v2/ y las une en data/interim/panel_v2.json.
Guarda en docs/fuentes_v2.json la URL, la fecha, la licencia y el sha256 de cada fichero.
No escribe en la BD: son variables de prueba y no entran en el producto hasta que
el modelo supere el protocolo.

IMPORTANTE: el panel contiene los precios de la reserva de municipios. Este script
solo imprime recuentos. No mires esos precios: t15_prueba_v2.py los separa.
"""

import csv
import hashlib
import io
import json
import re
import sys
import urllib.parse
from collections import defaultdict
from datetime import date
from pathlib import Path

import t11_mercado as t11
import t12_compravenda as t12

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "v2"
PANEL = ROOT / "data" / "interim" / "panel_v2.json"
FUENTES = ROOT / "docs" / "fuentes_v2.json"
AÑOS = range(2013, 2026)
EXCLUIDOS = {"08019", "08187"}   # Barcelona y Sabadell: su serie ya se había visto

BIS = "https://stats.bis.org/api/v1/data/WS_SPP/Q.ES.R.628/all?format=csv"
CONFIANZA = ("https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/ei_bsco_m/"
             "M.BS-CSMCI.SA.BAL.ES?format=SDMX-CSV&startPeriod=1980-01")
PAQUETES = {   # paquete de Open Data BCN → patrón de los ficheros que se usan
    "est-cadastre-habitatges-superficie": r"\d{4}_Loc_hab_sup\.csv",
    "est-cadastre-habitatges-any-const": r"\d{4}_Loc_hab_any_con\.csv",
    "pad_mdbas_sexe": r"20(0[9]|1\d|2\d)_pad_mdbas_sexe\.csv",
    "cens-locals-planta-baixa-act-economica": r"\d{4}_Cens.*\.csv",
    "habitatges-2na-ma": r"\d{4}_.*\.csv",
    "h2mave-anualt1b": r".*\.csv",
}
manifiesto: dict[str, dict] = {}


# Descarga -----------------------------------------------------------------------

def bajar(nombre: str, url: str, licencia: str) -> Path:
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / re.sub(r"[^\w.-]", "_", nombre)
    if not p.exists():
        p.write_bytes(t11._get(url))
    anotar(p, url, licencia)
    return p


def anotar(p: Path, url: str, licencia: str) -> None:
    manifiesto[str(p.relative_to(ROOT).as_posix())] = {
        "url": url, "licencia": licencia, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        "descargado": date.fromtimestamp(p.stat().st_mtime).isoformat()}


def paquete(pid: str) -> dict[str, Path]:
    info = json.loads(t11._get(t11.CKAN + urllib.parse.quote(pid)))["result"]
    out = {}
    for r in info["resources"]:
        n = r.get("name") or ""
        if re.fullmatch(PAQUETES[pid], n, re.I):
            out[n] = bajar(n, r["url"], info.get("license_title") or "sin indicar")
    if not out:
        raise ValueError(f"{pid}: ningún fichero coincide")
    return out


# Lectura ------------------------------------------------------------------------

def texto(p: Path) -> str:
    b = p.read_bytes()
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("latin-1")


def filas_csv(t: str) -> list[dict]:
    """Filas con los nombres de columna en minúsculas (cambian entre años)."""
    return [{(k or "").strip().lower(): (v or "").strip() if isinstance(v, str) else v for k, v in r.items()}
            for r in csv.DictReader(io.StringIO(t))]


def barrio(v: str) -> str | None:
    v = (v or "").strip()
    return f"{int(v):02d}" if v.isdigit() and 1 <= int(v) <= 73 else None


def año_de(nombre: str) -> int:
    return int(re.search(r"(19|20)\d\d", nombre)[0])


def es_pequeña(etiqueta: str) -> bool:
    """Hasta 60 m². Las etiquetas cambian de formato ('31-60 m2', '31- 60 m2', '31-60 m²')."""
    return bool(re.match(r"(Fins a\s+30|31\s*-\s*60)\b", etiqueta.strip()))


def es_desde_2001(etiqueta: str) -> bool:
    m = re.search(r"\d{4}", etiqueta)
    return bool(m) and not re.match(r"(<|Abans)", etiqueta) and int(m[0]) >= 2001


def cadastre(t: str, prueba) -> dict[str, float]:
    """% de viviendas que cumplen `prueba`, por barrio, sin contar 'No consta'.
    La etiqueta es la penúltima columna y el número, la última. (En los ficheros de
    superficie de 2009-2017 la última puede llamarse 'Superficie_m2', pero es un recuento:
    suma lo mismo que el fichero de años de construcción.)"""
    total: dict[str, float] = defaultdict(float)
    si: dict[str, float] = defaultdict(float)
    r = csv.reader(io.StringIO(t))
    cab = [c.strip().lower() for c in next(r)]
    ib = cab.index("codi_barri")
    for f in r:
        if len(f) < len(cab):
            continue
        b, etiqueta, n = barrio(f[ib]), f[-2].strip(), f[-1].strip()
        if b and n.isdigit() and etiqueta.lower() != "no consta":
            total[b] += int(n)
            si[b] += int(n) * prueba(etiqueta)
    return {b: si[b] / v for b, v in total.items() if v}


def poblacion(t: str) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for r in filas_csv(t):
        b = barrio(r["codi_barri"])
        if b and r["valor"].isdigit():   # ".." = valor protegido
            out[b] += int(r["valor"])
    return dict(out)


ACTIVOS = ("serveis", "comerç al detall", "altres")


def sin_actividad(t: str, año: int) -> dict[str, float]:
    """% de locales sin actividad conocida (vacíos, sin información o en reforma)."""
    total: dict[str, int] = defaultdict(int)
    sin: dict[str, int] = defaultdict(int)
    for r in filas_csv(t):
        b = barrio(r.get("codi_barri") or r.get("cbarri") or "")
        if not b:
            continue
        sector = r["bcn1"] if año == 2014 else r["n_sector"] if año == 2016 else r["nom_sector_activitat"]
        if not sector:
            continue
        total[b] += 1
        sin[b] += not sector.lower().startswith(ACTIVOS)
    return {b: sin[b] / n for b, n in total.items() if n}


def bis(t: str) -> dict[str, float]:
    return {r["time_period"]: float(r["obs_value"]) for r in filas_csv(t) if r["obs_value"] not in ("", "NaN")}


def confianza(t: str) -> dict[str, float]:
    """Media trimestral; solo trimestres con los 3 meses."""
    q: dict[str, list[float]] = defaultdict(list)
    for r in filas_csv(t):
        if r["obs_value"] not in ("", ":"):
            a, m = r["time_period"].split("-")
            q[f"{a}-Q{(int(m) - 1) // 3 + 1}"].append(float(r["obs_value"]))
    return {k: sum(v) / 3 for k, v in q.items() if len(v) == 3}


def oferta(t: str) -> dict[str, float]:
    """Precio de oferta (€/m²) por barrio: '3476' o '3.392' (punto de millares)."""
    out = {}
    for f in csv.reader(io.StringIO(t)):
        m = re.match(r"\s*(\d{1,2})\. ", f[1]) if len(f) > 2 else None
        v = re.sub(r"\D", "", f[2]) if m else ""
        if m and v:
            out[f"{int(m[1]):02d}"] = float(v)
    return out


def indice(t: str) -> dict[str, dict[str, float]]:
    """Índice 2008 = 100 por barrio, 2007-2011."""
    r = list(csv.reader(io.StringIO(t)))
    años = {i: c.strip() for i, c in enumerate(r[0]) if re.fullmatch(r"20\d\d", c.strip())}
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for f in r[1:]:
        m = re.match(r"\s*(\d{1,2})\. ", f[1]) if len(f) > 1 else None
        for i, a in años.items():
            if m and i < len(f) and re.fullmatch(r"\d+(,\d+)?", f[i].strip()):
                out[f"{int(m[1]):02d}"][a] = float(f[i].strip().replace(",", "."))
    return dict(out)


# Municipios ---------------------------------------------------------------------

def clave_nombre(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*()\d]", "", s)).strip().casefold()


def municipios_nuevo(filas) -> dict[str, tuple[str, list]]:
    """2025: código INE → (nombre, [ventas, m², miles de €, €/m²]) de vivienda usada."""
    cols = t12.columnas_nou(filas)
    out = {}
    for f in filas:
        cod = str(f[0]).strip().zfill(5) if f and f[0] is not None else ""
        if re.fullmatch(r"\d{5}", cod) and t12._txt(f[1]):
            out[cod] = (t12._txt(f[1]), [t12._num(f[c]) for c in cols])
    return out


def municipios_antiguo(hojas: dict) -> dict[str, list]:
    """Hasta 2024: nombre → [ventas, m², miles de €, €/m²]. Una hoja por comarca; se
    descartan el total de la comarca (se llama como la hoja) y 'Municipis < 5.000'."""
    out: dict[str, list] = {}
    repetidos = set()
    for hoja, leer in hojas.items():
        if hoja.lower().startswith("portad"):
            continue
        for f in leer():
            cab = [t12._txt(c) for c in f[:2]]
            if not any(cab):
                continue
            k = max(j for j, c in enumerate(cab) if c)
            nombre = clave_nombre(cab[k])
            vals = [t12._num(f[j]) if j < len(f) else None for j in range(k + 1, k + 5)]
            if vals[0] is None or vals[1] is None or nombre.startswith("municipis") \
                    or nombre == clave_nombre(hoja):
                continue
            if nombre in out:
                repetidos.add(nombre)
            out[nombre] = vals
    for n in repetidos:   # nombre ambiguo: mejor sin dato que con el de otro municipio
        del out[n]
    return out


def renta_municipal() -> dict[str, dict[str, float]]:
    filas = t11.leer_xlsx(t11.RAW_INC / "municipis_anual_lloguer.xlsx")
    años: dict[int, int] = {}
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for f in filas:
        if f and str(f[0]).strip() == "Codi":
            años = {i: a for i, c in enumerate(f) if (a := t11._año(c))}
            continue
        cod = str(f[0]).strip().zfill(5) if f and f[0] is not None else ""
        if años and re.fullmatch(r"\d{5}", cod):
            for i, a in años.items():
                if i < len(f) and isinstance(f[i], (int, float)) and f[i] > 0:
                    out[cod][str(a)] = float(f[i])
    return out


def poner(z: dict, año: int, vals: list) -> None:
    for campo, v in zip(("vendes", "m2", "eur", "eur_m2"), vals):
        if v is not None:
            z.setdefault(campo, {})[str(año)] = v * 1000 if campo == "eur" else v


def leer_municipios() -> tuple[dict, dict]:
    rutas = {(amb, a): (t12.descargar(amb, a, url), fmt) for amb, a, fmt, url in t12.ficheros()
             if amb == "sbd" and a in AÑOS}
    p25, _ = rutas[("sbd", 2025)]
    f25 = t12.libro(p25)["2025"]()
    t12.periodo(f25, 2025, "2025")
    nuevos = municipios_nuevo(f25)
    nombres: dict[str, list[str]] = defaultdict(list)
    for cod, (n, _) in nuevos.items():
        nombres[clave_nombre(n)].append(cod)
    por_nombre = {n: c[0] for n, c in nombres.items() if len(c) == 1}
    renta = renta_municipal()
    zonas: dict[str, dict] = {}
    sin_codigo = set()

    def zona(cod: str) -> dict:
        return zonas.setdefault(cod, {"nombre": nuevos[cod][0], "renta": renta.get(cod, {})})

    for a in AÑOS:
        if a == 2025:
            for cod, (_, vals) in nuevos.items():
                if cod not in EXCLUIDOS and vals[0]:
                    poner(zona(cod), a, vals)
            continue
        hojas = t12.libro(rutas[("sbd", a)][0])
        t12.periodo(hojas["Vallès Occidental"](), a, "Vallès Occidental")
        for n, vals in municipios_antiguo(hojas).items():
            cod = por_nombre.get(n)
            if cod is None:
                sin_codigo.add(n)
            elif cod not in EXCLUIDOS:
                poner(zona(cod), a, vals)
    # Solo municipios con serie (los de 2.000-5.000 hab. solo aparecen en 2025).
    zonas = {c: z for c, z in zonas.items() if len(z.get("eur_m2", {})) >= 5}
    return zonas, {"sin_codigo": sorted(sin_codigo)}


# Barcelona ----------------------------------------------------------------------

def leer_bcn() -> tuple[dict, dict]:
    zonas: dict[str, dict] = defaultdict(dict)
    ref = {}
    for amb, a, fmt, url in t12.ficheros():
        if amb != "bcn" or a not in AÑOS:
            continue
        for x in t12.leer_fichero(t12.descargar(amb, a, url), amb, a, fmt):
            if x.ciudad:
                ref[str(a)] = x.eur_m2
            else:
                poner(zonas[x.barrio], a, [x.vendes, x.m2, x.eur / 1000 if x.eur else None, x.eur_m2])
    for d in t11.leer_incasol(t11.leer_xlsx(t11.RAW_INC / "anual_bcn_lloguer.xlsx"),
                              "incasol_lloguer_eur_mes", "barri"):
        zonas[d.barrio].setdefault("renta", {})[str(d.año)] = d.value

    def anual(pid: str, campo: str, leer) -> None:
        for n, p in sorted(paquete(pid).items()):
            a = año_de(n)
            datos = leer(texto(p), a)
            if len(datos) < 70:
                raise ValueError(f"{n}: solo {len(datos)} barrios")
            for b, v in datos.items():
                zonas[b].setdefault(campo, {})[str(a)] = v

    anual("est-cadastre-habitatges-superficie", "peq", lambda t, a: cadastre(t, es_pequeña))
    anual("est-cadastre-habitatges-any-const", "nuevo", lambda t, a: cadastre(t, es_desde_2001))
    anual("pad_mdbas_sexe", "pob", lambda t, a: poblacion(t))
    anual("cens-locals-planta-baixa-act-economica", "sin_act", sin_actividad)
    return dict(zonas), ref


def main() -> int:
    t11.ensure_incasol()
    bcn, ref = leer_bcn()
    mun, info = leer_municipios()
    nacional = {"real": bis(texto(bajar("bis_es_real.csv", BIS, "BIS: ver condiciones de uso de bis.org"))),
                "confianza": confianza(texto(bajar("eurostat_confianza_es.csv", CONFIANZA,
                                                   "Eurostat: reutilización permitida citando la fuente")))}
    historico = {"oferta": {str(año_de(n)): oferta(texto(p)) for n, p in paquete("habitatges-2na-ma").items()},
                 "indice": indice(texto(next(iter(paquete("h2mave-anualt1b").values()))))}
    for amb, a, _, url in t12.ficheros():
        if a in AÑOS:
            anotar(t12.descargar(amb, a, url), url, t11.LIC_GENCAT)
    for f in ("anual_bcn_lloguer.xlsx", "municipis_anual_lloguer.xlsx"):
        anotar(t11.RAW_INC / f, t11.INCASOL[f][0], t11.LIC_GENCAT)

    PANEL.parent.mkdir(parents=True, exist_ok=True)
    PANEL.write_text(json.dumps({"bcn": {"ref": ref, "zonas": bcn}, "mun": {"zonas": mun},
                                 "nacional": nacional, "historico": historico}, ensure_ascii=False),
                     encoding="utf-8")
    FUENTES.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")

    # Solo recuentos: aquí no se muestra ningún precio municipal.
    print(f"Barcelona: {len(bcn)} barrios; referencia {min(ref)}-{max(ref)}")
    for c in ("eur_m2", "renta", "peq", "nuevo", "pob", "sin_act"):
        años = sorted({a for z in bcn.values() for a in z.get(c, {})})
        print(f"  {c}: {años[0]}-{años[-1]} ({len(años)} años), {sum(c in z for z in bcn.values())} barrios")
    pob = {a: round(sum(z["pob"].get(a, 0) for z in bcn.values())) for a in ("2013", "2025")}
    print(f"  población total {pob}")
    completos = sum(len(z["eur_m2"]) == len(AÑOS) for z in mun.values())
    print(f"Municipios: {len(mun)} con serie ({completos} con los {len(AÑOS)} años); "
          f"con alquiler {sum(bool(z['renta']) for z in mun.values())}; sin código INE: {len(info['sin_codigo'])} "
          f"{info['sin_codigo'][:12]}")
    for k, v in nacional.items():
        print(f"España, {k}: {min(v)} → {max(v)} ({len(v)} trimestres)")
    print("Histórico, oferta:", {a: len(v) for a, v in sorted(historico["oferta"].items())},
          "; índice:", len(historico["indice"]), "barrios")
    print(f"{len(manifiesto)} ficheros en {FUENTES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
