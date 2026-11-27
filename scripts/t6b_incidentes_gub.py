"""T6b · Incidentes gestionados por la Guardia Urbana de Barcelona, por barrio.

Uso (desde WSL):
    python scripts/t6b_incidentes_gub.py            # descarga lo que falte, carga y deshace
    python scripts/t6b_incidentes_gub.py --apply    # carga y confirma

Añadido antes de T8 (decisión del usuario): el bloque de seguridad no tenía
ningún dato que variase dentro de la ciudad. Este dataset abierto (CC BY 4.0)
da, por barrio, mes y tipo de incidente, cuántos gestionó la Guardia Urbana.
No trae coordenadas: la unidad más fina es el barrio.

Se agregan por año y barrio en grupos (ver GRUPOS) y se guardan en
`indicators` con `neighbourhood_id`: el recuento (`gub_<grupo>`) y la tasa por
1.000 habitantes (`gub_<grupo>_x1000`), con la población del padrón municipal
a 1 de enero del mismo año. Los grupos de convivencia y civismo van al bloque
"entorno" y las ocupaciones al bloque experimental "ocupaciones".

Ojo: son incidentes que gestiona la policía (avisos, actuaciones), no delitos
denunciados; dependen también de dónde patrulla más la Guardia Urbana.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_GUB = ROOT / "data" / "raw" / "bcn_incidents_gub"
RAW_PAD = ROOT / "data" / "raw" / "bcn_padro"
CKAN = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id="
PKG_GUB = "incidents-gestionats-gub"
PKG_PAD = "pad_mdbas_sexe"
USER_AGENT = "value_map-etl/0.1 (indice urbano, datos abiertos)"
LICENSE = "CC BY 4.0"
ATTR_GUB = "Ajuntament de Barcelona, Guàrdia Urbana (Open Data BCN)"
ATTR_PAD = "Ajuntament de Barcelona, Padró Municipal d'Habitants (Open Data BCN)"
# Desde 2022: en 2021 cambió el registro (agresiones x6, "contra la propietat" de
# 58 a 16.000, libertad sexual x7) y 2020 es el año del confinamiento.
AÑOS = range(2022, 2026)

# Código de incidente → (bloque, grupo). Lo que no está aquí no se usa: tráfico
# (ya está en T4), asistencia a personas, vigilancia policial (es actividad de
# la policía, no un incidente), avisos técnicos, etc. La violencia doméstica
# (660) se deja fuera a propósito: pasa en casa y no mide el riesgo de la calle.
GRUPOS = {
    "610": ("seguridad", "patrimonio"),      # actes contra la propietat privada
    "611": ("seguridad", "patrimonio"),      # actes contra la propietat pública
    "612": ("seguridad", "patrimonio"),      # actes contra la propietat
    "670": ("seguridad", "violencia"),       # agressions
    "671": ("seguridad", "violencia"),       # agressions (código nuevo)
    "510": ("seguridad", "violencia"),       # baralles
    "630": ("seguridad", "violencia"),       # contra la llibertat sexual
    "620": ("seguridad", "drogas"),          # estupefaents / psicotròpics
    "511": ("seguridad", "orden_publico"),   # vandalisme
    "512": ("seguridad", "orden_publico"),   # tribus urbanes
    "530": ("seguridad", "orden_publico"),   # delictes contra l'ordre públic
    "400": ("entorno", "convivencia"),       # convivència veïnal
    "401": ("entorno", "convivencia"),       # molèsties per generadors
    "410": ("entorno", "espacio_publico"),   # activitats molestes en espais públics
    "411": ("entorno", "espacio_publico"),   # venda ambulant
    "420": ("entorno", "locales"),           # incidències de locals
    "421": ("entorno", "locales"),           # infraccions en locals
    "513": ("entorno", "locales"),           # conflictes en locals
    "810": ("entorno", "residuos"),          # abocament de residus
    "520": ("ocupaciones", "ocupaciones"),   # ocupacions il·lícites
}
TOTALES = {"seguridad": "seguridad_total", "entorno": "civismo_total"}


def grupos_por_bloque() -> dict[str, str]:
    """grupo → bloque, incluidos los totales."""
    out = {g: b for b, g in GRUPOS.values()}
    out.update({t: b for b, t in TOTALES.items()})
    return out


# Lectura ---------------------------------------------------------------------

def codigo(s: str | None) -> str:
    """'0' y '000' son el mismo código; quita comillas y espacios."""
    s = (s or "").strip().strip('"').strip()
    return s.zfill(3) if s.isdigit() else s


def barri(s: str | None) -> str | None:
    """'1' (2023) y '01' (2024-) → '01'. Vacío o '-1' → None."""
    s = (s or "").strip()
    if not s.isdigit():
        return None
    return s.zfill(2)


def read_gub(path: Path) -> tuple[dict[tuple[str, str], int], Counter]:
    """(barrio, grupo) → incidentes del año. También devuelve qué se descartó."""
    cuenta: dict[tuple[str, str], int] = defaultdict(int)
    stats = Counter()
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            n = int(float(r["Numero_incidents_GUB"] or 0))
            stats["total"] += n
            g = GRUPOS.get(codigo(r["Codi_Incident"]))
            if g is None:
                continue
            b = barri(r["Codi_barri"])
            if b is None:
                stats["sin_barrio"] += n
                continue
            bloque, grupo = g
            cuenta[(b, grupo)] += n
            if bloque in TOTALES:
                cuenta[(b, TOTALES[bloque])] += n
            stats["usados"] += n
    return dict(cuenta), stats


def read_padro(path: Path) -> dict[str, int]:
    """barrio → habitantes (suma de secciones censales y sexos)."""
    pob: dict[str, int] = defaultdict(int)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            b = barri(r["Codi_Barri"])
            if b is not None:
                pob[b] += int(float(r["Valor"] or 0))
    return dict(pob)


@dataclass(frozen=True)
class Dato:
    barrio: str
    block: str
    metric: str
    year: int
    value: float


def indicadores(year: int, cuenta: dict[tuple[str, str], int], pob: dict[str, int],
                barrios: list[str]) -> list[Dato]:
    """Recuento y tasa por 1.000 habitantes de cada grupo, para todos los barrios (0 si nada)."""
    out = []
    for b in barrios:
        if not pob.get(b):
            raise ValueError(f"Sin población en el padrón para el barrio {b} ({year})")
        for grupo, block in grupos_por_bloque().items():
            n = cuenta.get((b, grupo), 0)
            out.append(Dato(b, block, f"gub_{grupo}", year, float(n)))
            out.append(Dato(b, block, f"gub_{grupo}_x1000", year, 1000.0 * n / pob[b]))
    return out


# Descarga --------------------------------------------------------------------

def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def recursos(pkg: str, patron: str) -> dict[int, str]:
    """Año → URL de los CSV del paquete CKAN cuyo nombre casa con `patron`."""
    d = json.loads(_get(CKAN + pkg))["result"]
    out = {}
    for r in d["resources"]:
        m = re.fullmatch(patron, r.get("name", ""), re.I)
        if m:
            out[int(m.group(1))] = r["url"]
    return out


def ensure(raw: Path, pkg: str, patron: str, años) -> dict[int, Path]:
    raw.mkdir(parents=True, exist_ok=True)
    faltan = [y for y in años if not (raw / f"{y}.csv").exists()]
    urls = recursos(pkg, patron) if faltan else {}
    out = {}
    for y in años:
        p = raw / f"{y}.csv"
        if not p.exists():
            if y not in urls:
                raise FileNotFoundError(f"{pkg}: no hay CSV de {y}")
            print(f"Descargando {pkg} {y}")
            p.write_bytes(_get(urls[y]))
        out[y] = p
    return out


# Carga en BD -----------------------------------------------------------------

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def upsert_source(con, slug: str, title: str, url: str, attr: str, path: Path) -> int:
    digest = sha256(path)
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=title, url=url, lic=LICENSE, attr=attr, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run("select id from sources where slug = :slug and sha256 = :sha", slug=slug, sha=digest)[0][0]


def load_year(con, year: int, gub: Path, pad: Path, datos: list[Dato], ids: dict[str, int]) -> int:
    src = upsert_source(
        con, f"bcn_incidents_gub_{year}", f"Incidents gestionats per la Guàrdia Urbana, {year} "
        f"(taxa amb el padró a 1/1/{year}, font bcn_padro_{year})",
        f"https://opendata-ajuntament.barcelona.cat/data/dataset/{PKG_GUB}", ATTR_GUB, gub,
    )
    upsert_source(con, f"bcn_padro_{year}", f"Padró municipal d'habitants a 1/1/{year} per barri",
                  f"https://opendata-ajuntament.barcelona.cat/data/dataset/{PKG_PAD}", ATTR_PAD, pad)
    con.run(
        "insert into indicators (neighbourhood_id, block, metric, period_start, period_end, value, source_id) "
        "select n, b, m, cast(:p0 as date), cast(:p1 as date), v, :src from unnest("
        "cast(:ns as bigint[]), cast(:bs as text[]), cast(:ms as text[]), cast(:vs as float8[])) "
        "as u(n, b, m, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        src=src, p0=f"{year}-01-01", p1=f"{year}-12-31",
        ns=[ids[d.barrio] for d in datos], bs=[d.block for d in datos],
        ms=[d.metric for d in datos], vs=[d.value for d in datos],
    )
    return len(datos)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    gubs = ensure(RAW_GUB, PKG_GUB, r"(\d{4})_incidents_gestionats_gub\.csv", AÑOS)
    pads = ensure(RAW_PAD, PKG_PAD, r"(\d{4})_pad_mdbas_sexe\.csv", AÑOS)

    from db import connect

    con = connect()
    try:
        ids = {code: nid for code, nid in con.run(
            "select code, id from neighbourhoods where city_code = 'bcn'")}
        barrios = sorted(ids)
        porano = []
        for y in AÑOS:
            cuenta, stats = read_gub(gubs[y])
            pob = read_padro(pads[y])
            raros = sorted({b for b, _ in cuenta} - set(ids))
            if raros:
                raise ValueError(f"{y}: barrios que no están en la BD: {raros}")
            porano.append((y, indicadores(y, cuenta, pob, barrios), stats, sum(pob[b] for b in barrios)))
        con.run("begin")
        try:
            for y, datos, stats, hab in porano:
                n = load_year(con, y, gubs[y], pads[y], datos, ids)
                seg = sum(d.value for d in datos if d.metric == "gub_seguridad_total")
                civ = sum(d.value for d in datos if d.metric == "gub_civismo_total")
                print(f"{y}: {n} indicadores; {stats['total']} incidentes, usados {stats['usados']} "
                      f"(sin barrio {stats['sin_barrio']}); seguridad {seg:.0f}, civismo {civ:.0f}; "
                      f"{hab} habitantes")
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
