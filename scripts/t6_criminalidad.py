"""T6 · Criminalidad municipal de Barcelona y Sabadell (Balance de Criminalidad).

Uso (desde WSL):
    python scripts/t6_criminalidad.py            # descarga lo que falte, carga y deshace
    python scripts/t6_criminalidad.py --apply    # carga y confirma

Fuente: Balance de Criminalidad del Ministerio del Interior, tabla "Municipios
mayores de 20.000 habitantes" de cada trimestre desde 2019, en formato PC-Axis
(los mismos datos que los PDF, pero estructurados). Portal estadístico de
criminalidad: https://estadisticasdecriminalidad.ses.mir.es

Cada tabla trimestral da, por municipio y tipología penal, el acumulado de
enero hasta el fin del trimestre del año en curso y del anterior. Se guarda
ese acumulado tal cual en `indicators` (bloque "seguridad", city_code = ciudad,
periodo = 1 de enero → fin del trimestre). Si dos tablas dan el mismo periodo
(el año anterior vuelve a salir al año siguiente, ya consolidado), gana la
más reciente.
"""

import argparse
import hashlib
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "balance_criminalidad"
PORTAL = "https://estadisticasdecriminalidad.ses.mir.es"
INDEX = PORTAL + "/sec/dynPx/inebase/index.htm?type=pcaxis&path=/DatosBalanceAnt/{q}/&file=pcaxis"
PX_URL = PORTAL + "/sec/jaxiPx/files/_px/es/px/{path}/{file}"
USER_AGENT = "value_map-etl/0.1 (indice urbano, datos abiertos)"
LICENSE = "Datos públicos (reutilización conforme a la Ley 37/2007)"
ATTRIBUTION = "Ministerio del Interior, Balance de Criminalidad"
PRIMER_AÑO = 2019

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


# PC-Axis --------------------------------------------------------------------

def _strings(s: str) -> list[str]:
    return re.findall(r'"((?:[^"]|"")*)"', s)


def _statements(text: str):
    """Parte el texto en sentencias 'CLAVE=valor;' respetando las comillas."""
    buf, inq = [], False
    for ch in text:
        if ch == '"':
            inq = not inq
        if ch == ";" and not inq:
            yield "".join(buf).strip()
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        yield "".join(buf).strip()


def parse_px(text: str) -> dict:
    """Lector mínimo de PC-Axis: VALUES, STUB, HEADING y DATA."""
    out = {"values": {}}
    data = None
    for st in _statements(text):
        key, _, val = st.partition("=")
        m = re.fullmatch(r'([A-Z\-]+)(?:\((.*)\))?', key.strip())
        if not m:
            continue
        name, args = m.group(1), _strings(m.group(2) or "")
        if name == "DATA":
            data = val
        elif name == "VALUES" and len(args) == 1:
            out["values"][args[0]] = _strings(val)
        elif name in ("STUB", "HEADING"):
            out[name.lower()] = _strings(val)
        elif name in ("SUBJECT-AREA", "TITLE", "CREATION-DATE") and not args:
            out[name.lower()] = (_strings(val) or [val])[0]
    if data is None:
        raise ValueError("Fichero PC-Axis sin DATA")
    tokens = data.split()
    nums = []
    for t in tokens:
        t = t.strip('"')
        try:
            nums.append(float(t))
        except ValueError:
            nums.append(None)  # "..", "." o vacío
    out["data"] = nums
    return out


def cells(px: dict):
    """Itera (valores de STUB..., valor de HEADING, dato) en el orden de DATA."""
    dims = px["stub"] + px["heading"]
    sizes = [len(px["values"][d]) for d in dims]
    total = 1
    for s in sizes:
        total *= s
    if total != len(px["data"]):
        raise ValueError(f"DATA tiene {len(px['data'])} valores y se esperaban {total}")
    idx = [0] * len(dims)
    for v in px["data"]:
        yield tuple(px["values"][d][i] for d, i in zip(dims, idx)), v
        for k in range(len(dims) - 1, -1, -1):
            idx[k] += 1
            if idx[k] < sizes[k]:
                break
            idx[k] = 0


# Normalización --------------------------------------------------------------

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^\s*(?:[ivx]+\.|\d+(?:\.\d+)*\.?-?)\s*", "", s)  # numeración
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# Tipologías: texto normalizado → métrica. Cubre las dos metodologías (antes y
# después de separar la cibercriminalidad). Una etiqueta nueva hace fallar el
# script a propósito, para revisarla antes de cargar.
TIPOLOGIAS = {
    "total infracciones penales": "total",
    "total criminalidad": "total",
    "criminalidad convencional": "criminalidad_convencional",
    "homicidios dolosos y asesinatos consumados": "homicidios_consumados",
    "homicidios dolosos y asesinatos en grado tentativa": "homicidios_tentativa",
    "delitos graves y menos graves de lesiones y rina tumultuaria": "lesiones_rina",
    "secuestro": "secuestro",
    "delitos contra la libertad sexual": "libertad_sexual",
    "delitos contra la libertad e indemnidad sexual": "libertad_sexual",
    "agresion sexual con penetracion": "agresion_sexual_penetracion",
    "resto de delitos contra la libertad sexual": "resto_libertad_sexual",
    "resto de delitos contra la libertad e indemnidad sexual": "resto_libertad_sexual",
    "robos con violencia e intimidacion": "robos_violencia",
    "robos con fuerza en domicilios establecimientos y otras instalaciones": "robos_fuerza",
    "robos con fuerza en domicilios": "robos_fuerza_domicilios",
    "hurtos": "hurtos",
    "sustracciones de vehiculos": "sustraccion_vehiculos",
    "trafico de drogas": "trafico_drogas",
    "resto de criminalidad convencional": "resto_convencional",
    "resto de infracciones penales": "resto_infracciones",
    "cibercriminalidad infracciones penales cometidas en por medio ciber": "cibercriminalidad",
    "estafas informaticas": "estafas_informaticas",
    "otros ciberdelitos": "otros_ciberdelitos",
}


def metrica(label: str) -> str:
    k = norm(label)
    if k not in TIPOLOGIAS:
        raise KeyError(f"Tipología penal desconocida: {label!r} ({k!r})")
    return "delitos_" + TIPOLOGIAS[k]


def periodo(label: str) -> tuple[date, date] | None:
    """'enero-septiembre 2019' → (2019-01-01, 2019-09-30). La variación → None.

    Admite guiones repetidos: la tabla de 2024 T4 trae 'enero--diciembre 2023'.
    """
    m = re.fullmatch(r"\s*enero\s*-+\s*([a-z]+)\s+(\d{4})\s*", norm_lower(label))
    if not m:
        return None
    mes, año = MESES[m.group(1)], int(m.group(2))
    return date(año, 1, 1), date(año, mes, monthrange(año, mes)[1])


def norm_lower(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def es_municipio(label: str, ine: str, nombre: str) -> bool:
    """Admite '08187 Sabadell' (desde ~2020) y '- Municipio de Sabadell' (antes)."""
    s = label.strip()
    if s.startswith(ine + " "):
        return True
    return norm(s.lstrip("- ")) == norm("Municipio de " + nombre)


@dataclass(frozen=True)
class Dato:
    city: str
    metric: str
    start: date
    end: date
    value: float


def extract(px: dict, cities: dict[str, tuple[str, str]]) -> list[Dato]:
    """cities: code → (ine, nombre). Devuelve los datos de esas ciudades."""
    geo, tip = px["stub"]
    per = px["heading"][0]
    found = set()
    out = []
    for (g, t, p), v in cells(px):
        city = next((c for c, (ine, nom) in cities.items() if es_municipio(g, ine, nom)), None)
        if city is None:
            continue
        found.add(city)
        rango = periodo(p)
        if rango is None or v is None:
            continue
        out.append(Dato(city, metrica(t), rango[0], rango[1], v))
    missing = set(cities) - found
    if missing:
        raise ValueError(f"No aparecen en la tabla: {sorted(missing)}")
    return out


# Descarga -------------------------------------------------------------------

PAUSA_S = 2  # el servidor corta la conexión si se le piden muchas cosas seguidas


def _get(url: str, intentos: int = 4) -> bytes:
    for i in range(intentos):
        time.sleep(PAUSA_S)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if i == intentos - 1:
                raise
            espera = 30 * (i + 1)
            print(f"   {e}; reintento en {espera} s")
            time.sleep(espera)
    raise AssertionError("inalcanzable")


def px_files(q: str) -> list[tuple[str, str]]:
    """(path, fichero .px) de las tablas del índice de un trimestre, en orden."""
    html = _get(INDEX.format(q=q)).decode("utf-8", "replace")
    out = []
    for path, f in re.findall(r"Tabla\.htm\?path=/([^&]+?)/l0/&(?:amp;)?file=([\w]+\.px)", html):
        if (path + "/l0", f) not in out:
            out.append((path + "/l0", f))
    return out


def ensure_quarter(q: str) -> Path | None:
    """Descarga la tabla de municipios del trimestre `q` (p. ej. '20254')."""
    RAW.mkdir(parents=True, exist_ok=True)
    have = sorted(RAW.glob(f"{q}_*.px"))
    if have:
        return have[0]
    files = px_files(q)
    # La de municipios suele ser la tercera: se prueba primero.
    for path, f in files[2:3] + files[:2] + files[3:]:
        raw = _get(PX_URL.format(path=path, file=f))
        text = raw.decode("iso-8859-15", "replace")
        # Sabadell sale como "08187 Sabadell", "- Municipio de Sabadell" o "-Municipio de Sabadell".
        if "AXIS-VERSION" in text[:200] and re.search(r'"(08187 Sabadell|-\s*Municipio de Sabadell)"', text):
            p = RAW / f"{q}_{f}"
            p.write_bytes(raw)
            return p
    return None  # trimestre anunciado sin tabla de municipios todavía


def quarters(hoy: date) -> list[str]:
    """Trimestres ya terminados desde PRIMER_AÑO (p. ej. '20263')."""
    return [f"{y}{t}" for y in range(PRIMER_AÑO, hoy.year + 1) for t in range(1, 5)
            if date(y, 3 * t, monthrange(y, 3 * t)[1]) < hoy]


def read_px(path: Path) -> dict:
    return parse_px(path.read_bytes().decode("iso-8859-15", "replace"))


# Carga en BD ----------------------------------------------------------------

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def upsert_source(con, q: str, path: Path, title: str) -> int:
    slug, digest = f"mir_balance_{q}", sha256(path)
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=title, url=PX_URL.format(path="DatosBalanceAnt/l0", file=path.name.split("_", 1)[1]),
        lic=LICENSE, attr=ATTRIBUTION, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run(
        "select id from sources where slug = :slug and sha256 = :sha", slug=slug, sha=digest
    )[0][0]


def load(con, q: str, path: Path, datos: list[Dato], title: str) -> int:
    source_id = upsert_source(con, q, path, title)
    con.run(
        "insert into indicators (city_code, block, metric, period_start, period_end, value, source_id) "
        "select c, 'seguridad', m, s, e, v, :src from unnest(cast(:cs as text[]), "
        "cast(:ms as text[]), cast(:ss as date[]), cast(:es as date[]), cast(:vs as float8[])) "
        "as u(c, m, s, e, v) "
        "on conflict (h3, neighbourhood_id, city_code, metric, period_start, period_end) "
        "do update set value = excluded.value, source_id = excluded.source_id",
        src=source_id,
        cs=[d.city for d in datos], ms=[d.metric for d in datos],
        ss=[d.start.isoformat() for d in datos], es=[d.end.isoformat() for d in datos],
        vs=[d.value for d in datos],
    )
    return len(datos)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    args = parser.parse_args(argv)

    from db import connect

    con = connect()
    try:
        cities = {c: (ine, n) for c, ine, n in con.run("select code, ine_code, name from cities")}
        tablas = []
        for q in quarters(date.today()):
            p = ensure_quarter(q)
            if p is None:
                print(f"{q}: sin tabla de municipios publicada")
                continue
            px = read_px(p)
            tablas.append((q, p, px, extract(px, cities)))
        con.run("begin")
        try:
            # Orden cronológico: la tabla más reciente sobrescribe (datos consolidados).
            for q, p, px, datos in tablas:
                n = load(con, q, p, datos, px.get("subject-area", q))
                tot = {d.city: int(d.value) for d in datos
                       if d.metric == "delitos_total" and d.end.year == int(q[:4])}
                print(f"{q}: {n} datos, total acumulado {tot}")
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
