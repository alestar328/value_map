"""T7 · Ingesta de noticias de prensa local (RSS) clasificadas con reglas.

Uso (desde WSL):
    python scripts/t7_noticias.py            # lee los RSS, clasifica, carga y deshace
    python scripts/t7_noticias.py --apply    # carga y confirma
    python scripts/t7_noticias.py --ver      # además lista cada suceso detectado

Cada ejecución lee los RSS de medios locales de Barcelona y Sabadell y
clasifica las noticias nuevas con reglas, sin IA y sin coste:

- tipo de suceso: listas de palabras en castellano y catalán sobre el titular
  (y, si el titular no dice nada, sobre el principio de la entradilla). Un
  titular de juicio, sentencia, estadística o similar es "no_suceso";
- barrio: nombres de barrio (y variantes) en el titular y la entradilla;
- fecha del suceso: "ayer", "anoche", "el sábado"... contando desde la fecha de
  publicación; si no, la de publicación.

Los RSS solo traen las últimas 10-100 noticias, así que el histórico se forma
ejecutando el script a diario. Se guarda solo lo que permite el plan: titular,
enlace, fecha y barrio. El texto de la noticia no se guarda en ningún sitio.

Después se recalculan los indicadores por barrio y mes (`noticias_*`): número
de sucesos distintos, contando una sola vez el mismo suceso aunque lo den
varios medios (mismo barrio y tipo en un margen de 2 días). La okupación va al
bloque experimental "ocupaciones"; el resto, a "seguridad" (en T8 pesan como
máximo un 20 % del bloque).
"""

import argparse
import hashlib
import html
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "value_map-etl/0.1 (indice urbano, datos abiertos)"
TZ = ZoneInfo("Europe/Madrid")

CLASSIFIER = "reglas/v1"
ENTRADILLA_MAX = 600      # caracteres de entradilla que miran las reglas
TIPO_ENTRADILLA = 300     # si el titular no da tipo, se mira este principio de la entradilla
DUPLICADO_DIAS = 2        # mismo barrio y tipo en este margen = mismo suceso


@dataclass(frozen=True)
class Feed:
    slug: str
    city: str
    url: str
    medio: str


FEEDS = [
    Feed("beteve", "bcn", "https://beteve.cat/feed/", "betevé"),
    Feed("lavanguardia_bcn", "bcn", "https://www.lavanguardia.com/rss/local/barcelona.xml", "La Vanguardia"),
    Feed("metropoli_abierta", "bcn", "https://www.metropoliabierta.com/rss", "Metrópoli Abierta"),
    Feed("20minutos_bcn", "bcn", "https://www.20minutos.es/rss/barcelona/", "20minutos"),
    Feed("diari_sabadell", "sbd", "https://www.diaridesabadell.com/feed/", "Diari de Sabadell"),
    Feed("isabadell", "sbd", "https://www.isabadell.cat/feed/", "iSabadell"),
    Feed("radio_sabadell", "sbd", "https://www.radiosabadell.fm/rss.xml", "Ràdio Sabadell"),
]
FEED_BY_SLUG = {f.slug: f for f in FEEDS}
CITY_NAME = {"bcn": "Barcelona", "sbd": "Sabadell"}

# Tipos → métrica agregada por barrio. "noticias_sucesos" suma todos menos la okupación.
GRUPOS = {
    "robo_violencia": "noticias_robos", "robo_fuerza": "noticias_robos", "hurto": "noticias_robos",
    "agresion": "noticias_violencia", "homicidio": "noticias_violencia",
    "agresion_sexual": "noticias_violencia",
    "drogas": "noticias_drogas", "vandalismo": "noticias_vandalismo",
    "otro_suceso": "noticias_otros", "okupacion": "noticias_okupacion",
}
METRICAS = sorted(set(GRUPOS.values()) | {"noticias_sucesos"})


def bloque(metric: str) -> str:
    return "ocupaciones" if metric == "noticias_okupacion" else "seguridad"


# Texto -----------------------------------------------------------------------

def limpiar(texto: str, maximo: int | None = None) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", texto or ""))
    t = re.sub(r"\s+", " ", t).strip()
    if maximo is not None and len(t) > maximo:
        t = t[:maximo].rsplit(" ", 1)[0] + "…"
    return t


def sin_acentos(s: str) -> str:
    """Quita acentos y unifica apóstrofos y guiones; respeta mayúsculas."""
    s = s.replace("’", "'").replace("´", "'").replace("·", ".")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s*[-–]\s*", "-", s)


def minus(s: str) -> str:
    return sin_acentos(s).lower()


# Lectura de los RSS ------------------------------------------------------------

@dataclass(frozen=True)
class Item:
    feed: str
    city: str
    url: str
    title: str
    published: datetime
    entradilla: str  # solo para las reglas; nunca se guarda

    @property
    def dia(self) -> date:
        """Fecha de publicación en hora de Madrid."""
        return self.published.astimezone(TZ).date()


def normaliza_url(url: str) -> str:
    """Quita el fragmento y los parámetros de seguimiento (utm_*, etc.)."""
    p = urllib.parse.urlsplit(url.strip())
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
         if not re.match(r"(utm_|fbclid$|gclid$|ns_|int_source$)", k)]
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, urllib.parse.urlencode(q), ""))


def parse_feed(raw: bytes, feed: Feed) -> list[Item]:
    import feedparser

    out = []
    for e in feedparser.parse(raw).entries:
        link, title = e.get("link"), limpiar(e.get("title", ""))
        when = e.get("published_parsed") or e.get("updated_parsed")
        if not link or not title or not when:
            continue
        out.append(Item(
            feed=feed.slug, city=feed.city, url=normaliza_url(link), title=title,
            published=datetime(*when[:6], tzinfo=timezone.utc),
            entradilla=limpiar(e.get("summary", ""), ENTRADILLA_MAX),
        ))
    return out


def fetch_feed(feed: Feed) -> list[Item]:
    req = urllib.request.Request(feed.url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return parse_feed(r.read(), feed)


# Tipo de suceso ------------------------------------------------------------------
# Patrones sobre texto en minúsculas y sin acentos, castellano y catalán. Se
# prueban en este orden (del más grave al menos) y gana el primero que casa.

TIPOS = [
    ("homicidio", r"asesina\w*|assassina\w*|homicidi\w*|\bcrim(en|s)?\b|muerte violenta|mort violenta"
                  r"|mat(a|an|o|en) (a|al|una|un) \w+|muerto a (tiros|punaladas|golpes)"),
    ("agresion_sexual", r"(agresi\w*|abus\w*|agred\w*) sexual\w*|\bviola(cion|cio|da|dor\w*|ron|r)\b"
                        r"|\bviolad\w*"),
    ("robo_violencia", r"\batrac\w*|\btiron\w*|\bestirada\b|robo\w* con violencia|robatori\w* amb violencia"
                       r"|a punta de (navaja|pistola|cuchillo|ganivet|arma)|robo violento|\bintimidaci\w*"),
    # Sin "dispara" ("la tensión se dispara") ni "tret" ("tret de sortida").
    ("agresion", r"apu[nñ]ala\w*|apunyala\w*|acuchill\w*|navajazo\w*|ganivetad\w*|tirote\w*"
                 r"|\bdisparos?\b|\bdispararon\b|\btrets? (contra|a l|al|a un|a una)\b"
                 r"|reyerta\w*|\bbaralla\w*|\bpelea\w*"
                 r"|\bagresi(on|o|ons|ones)\b|\bagred\w*|\bpallissa|\bpaliza"),
    ("robo_fuerza", r"\brob(o|os|ar|an|a|aron|en|atori|atoris)\b|\brobad\w*|\bbutron\w*|alunizaj\w*"
                    r"|\bladron\w*|\blladre\w*|\bassalt\w*|\basalt\w*|\bforc(en|at)\b"),
    ("drogas", r"\bdrogas?\b|narco\w*|marihuana|cocaina|hachis|haixix|heroina|estupefa\w*"
               r"|plantaci\w* de (marihuana|maria)"),
    ("okupacion", r"\bokup\w*|\bocupa\w* (ilegal\w*|il\.legal\w*|illegal\w*)|antiokup\w*"
                  r"|\b(pis|pisos|edifici|edificio|local|nau|nave) ocupad?t?\w*"),
    ("vandalismo", r"vandal\w*|destroz\w*|destrossa\w*|\bpintad\w*|\bgrafit\w*|disturbi\w*|aldarull\w*"
                   r"|incendi\w* (provocad|intencionad|intencionat)\w*|crem\w* (de )?contenidors?"
                   r"|quem\w* (de )?contenedores?"),
    ("hurto", r"\bhurto\w*|\bfurt\w*|carterist\w*|descuider\w*|\bpispa\w*"),
    ("otro_suceso", r"\bdetenid\w*|\bdetingu\w*|\bdete(n|nen|ne)\b|\barrest\w*|\bsecuestr\w*|\bsegrest\w*"
                    r"|\bestafa\w*|\bextorsi\w*|\bamenaz\w*|\bamenac\w*"),
]
TIPOS_RE = [(t, re.compile(p)) for t, p in TIPOS]
EVENT_TYPES = ["no_suceso"] + [t for t, _ in TIPOS]

# Titulares que hablan de un suceso pero no son un suceso concreto y reciente.
NO_SUCESO_RE = re.compile(
    r"\bjuici\w*|\bjudici\w*|\bjuzga\w*|\bjutja\w*|\bcondena\w*|\bcondemna\w*|\bsentencia\w*"
    r"|\babsuel\w*|\babsol\w*|\bfiscal\w*|\baudiencia\b|\btribunal\w*|estadistic\w*|\bbalan(ce|c)\b"
    r"|\bencuesta\b|\benquesta\b|\bcifras\b|\bxifres\b|\bdatos\b|\bdades\b|aniversari\w*"
    r"|\bpel\.?licula\b|\bpelicula\b|\bserie\b|\bdocumental\b|\bllibre\b|\blibro\b|\bexposici\w*"
    r"|\bsimulacr\w*|\bley\b|\bllei\b|\bpleno\b|\bple\b|\bmocio\b|\bmocion\b"
    r"|%|\bcampa(n|ny)a\b|\belectoral\b"
)


def tipo_suceso(item: Item) -> str:
    titulo = minus(item.title)
    if NO_SUCESO_RE.search(titulo):
        return "no_suceso"
    for texto in (titulo, minus(item.entradilla[:TIPO_ENTRADILLA])):
        for t, rx in TIPOS_RE:
            if rx.search(texto):
                return t
    return "no_suceso"


# Fecha del suceso ----------------------------------------------------------------

DIAS = {  # weekday() de Python
    "lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6,
    "dilluns": 0, "dimarts": 1, "dimecres": 2, "dijous": 3, "divendres": 4, "dissabte": 5, "diumenge": 6,
}
AYER_RE = re.compile(r"\b(ayer|anoche|ahir|anit)\b")
DIA_RE = re.compile(r"\b(el|este|aquest|aquesta|la|del|de la|aquest passat|el pasado|el passat)\s+("
                    + "|".join(DIAS) + r")\b")


def fecha_suceso(item: Item) -> date:
    pub = item.dia
    texto = minus(item.title + " " + item.entradilla)
    if AYER_RE.search(texto):
        return pub - timedelta(days=1)
    m = DIA_RE.search(texto)
    if m:
        atras = (pub.weekday() - DIAS[m.group(2)]) % 7
        return pub - timedelta(days=atras)
    return pub


# Barrio --------------------------------------------------------------------------

ARTICULO_RE = re.compile(r"^(?:(?:els|les|el|la)\s+|l')", re.I)

# Partes de nombres compuestos que son palabras corrientes o lugares de fuera.
NO_ALIAS = {"Parc", "Pau", "Congres", "Maresme", "Besos", "Avinguda", "Sol", "Indians"}

# Nombres que también son palabras corrientes o apellidos: solo cuentan con
# "barri/barrio" delante ("al barri de la Salut").
CON_BARRIO = {"Porta", "Navas", "Salut", "Centre", "Coll", "Concordia"}

# Variantes y nombres en castellano (sin acentos) → nombre oficial del barrio.
EXTRA = {
    "bcn": {
        "Poble Sec": "el Poble-sec", "Poblesec": "el Poble-sec", "Pueblo Seco": "el Poble-sec",
        "Gotic": "el Barri Gòtic", "Barrio Gotico": "el Barri Gòtic", "Gotico": "el Barri Gòtic",
        "Born": "Sant Pere, Santa Caterina i la Ribera",
        "Villa Olimpica": "la Vila Olímpica del Poblenou", "Vila Olimpica": "la Vila Olímpica del Poblenou",
        "Trinidad Nueva": "la Trinitat Nova", "Trinidad Vieja": "la Trinitat Vella",
        "Valle de Hebron": "la Vall d'Hebron", "Buen Pastor": "el Bon Pastor",
        "Antigua Izquierda del Eixample": "l'Antiga Esquerra de l'Eixample",
        "Nueva Izquierda del Eixample": "la Nova Esquerra de l'Eixample",
        "Derecha del Eixample": "la Dreta de l'Eixample",
        "Camp de l'Arpa": "el Camp de l'Arpa del Clot",
        "Sant Marti de Provencals": "Sant Martí de Provençals",
        "Bonanova": "Sant Gervasi - la Bonanova", "Galvany": "Sant Gervasi - Galvany",
        "Zona Franca": "la Marina del Prat Vermell",
    },
    "sbd": {
        "Can Oriac": "Ca n'Oriac", "Torreromeu": "Torre-romeu", "Torre Romeu": "Torre-romeu",
        "Riu-sec": "Sant Pau de Riu-sec", "Riu Sec": "Sant Pau de Riu-sec",
    },
}

# Distritos con guion que contienen el nombre de un barrio: se quitan antes de buscar.
DISTRITOS = ["Horta-Guinardo", "Sarria-Sant Gervasi", "Sants-Montjuic"]

# Otros municipios: si se nombran y no hay barrio, el suceso es de fuera.
MUNICIPIOS = [
    "Barcelona", "Sabadell", "Badalona", "Hospitalet", "Santa Coloma", "Sant Adria", "Cornella",
    "Esplugues", "Sant Just", "Sant Cugat", "Terrassa", "Mataro", "Granollers", "Rubi", "Cerdanyola",
    "Badia", "Barbera", "Castellar", "Sant Quirze", "Ripollet", "Montcada", "Viladecans", "Gava",
    "Castelldefels", "El Prat", "Sant Boi", "Molins de Rei", "Martorell", "Girona", "Tarragona",
    "Lleida", "Madrid", "Polinya", "Sentmenat", "Sant Llorenc Savall", "Mollet",
]


def _alias_re(alias: str, con_barrio: bool) -> re.Pattern:
    a = re.escape(sin_acentos(alias))
    if con_barrio:
        return re.compile(r"(?i:barri|barrio)\s+(?:(?i:dels|del|de)\s+|d')?(?:(?i:els|les|el|la)\s+|(?i:l)')?"
                          + a + r"(?![\w-])")
    return re.compile(r"(?<![\w-])" + a + r"(?![\w-])")


def gazetteer(barrios: dict[str, list[tuple[int, str]]]) -> dict[str, list[tuple[re.Pattern, int]]]:
    """Por ciudad, (patrón, id de barrio). Los alias que señalan a dos barrios se descartan."""
    out = {}
    for city, bs in barrios.items():
        by_name = {n: nid for nid, n in bs}
        completos: dict[str, int] = {}
        partes: dict[str, set[int]] = {}
        for nid, name in bs:
            completos[sin_acentos(ARTICULO_RE.sub("", name))] = nid
            trozos = re.split(r",\s*|\s+i\s+|\s+-\s+", name)
            if len(trozos) > 1:
                for p in trozos:
                    p = sin_acentos(ARTICULO_RE.sub("", p.strip()))
                    if p and p not in NO_ALIAS:
                        partes.setdefault(p, set()).add(nid)
        for alias, name in EXTRA.get(city, {}).items():
            if name in by_name:
                completos.setdefault(sin_acentos(alias), by_name[name])
        alias_ids = dict(completos)
        for p, ids in partes.items():
            if p not in alias_ids and len(ids) == 1:
                alias_ids[p] = next(iter(ids))
        out[city] = [(_alias_re(a, a in CON_BARRIO), nid)
                     for a, nid in sorted(alias_ids.items(), key=lambda x: -len(x[0]))]
    return out


def _barrios(texto: str, pats: list[tuple[re.Pattern, int]]) -> set[int]:
    texto = sin_acentos(texto)
    for d in DISTRITOS:
        texto = texto.replace(d, " ")
    spans = [(m.start(), m.end(), nid) for rx, nid in pats for m in rx.finditer(texto)]
    # Un alias dentro de otro más largo no cuenta ("Poblenou" en "Vila Olimpica del Poblenou").
    spans = [s for s in spans if not any(o[0] <= s[0] and s[1] <= o[1] and o != s for o in spans)]
    return {s[2] for s in spans}


def _fuera(texto: str, city: str) -> bool:
    """Nombra otro municipio y no el propio."""
    texto = sin_acentos(texto)
    propio = sin_acentos(CITY_NAME[city])
    nombra = lambda m: re.search(r"(?<![\w-])" + m + r"(?![\w-])", texto)  # noqa: E731
    return any(nombra(m) for m in MUNICIPIOS if m != propio) and not nombra(propio)


def lugar(item: Item, gaz: dict[str, list[tuple[re.Pattern, int]]]) -> tuple[str, int | None]:
    """('barrio', id) si se nombra un solo barrio de su ciudad; si no, 'ciudad' o 'fuera'.

    Manda el titular: la entradilla solo se mira si el titular no da ni barrio
    ni otro municipio.
    """
    pats = gaz.get(item.city, [])
    for texto in (item.title, item.title + " . " + item.entradilla):
        ids = _barrios(texto, pats)
        if len(ids) == 1:
            return "barrio", ids.pop()
        if ids:
            return "ciudad", None  # varios barrios: no se puede elegir
        if _fuera(texto, item.city):
            return "fuera", None
    return "ciudad", None


@dataclass(frozen=True)
class Clasif:
    tipo: str
    ambito: str
    barrio: int | None  # id de neighbourhoods
    fecha: date


def clasificar(item: Item, gaz) -> Clasif:
    ambito, nid = lugar(item, gaz)
    return Clasif(tipo_suceso(item), ambito, nid, fecha_suceso(item))


# Agregación por barrio y mes -----------------------------------------------------

def mes(d: date) -> tuple[date, date]:
    inicio = d.replace(day=1)
    fin = (inicio + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return inicio, fin


def sucesos(rows) -> dict[tuple[int, str, date], int]:
    """rows: (neighbourhood_id, event_type, occurred_on) de noticias con barrio.

    Agrupa como un mismo suceso las noticias del mismo barrio y tipo separadas
    como mucho DUPLICADO_DIAS desde la primera. Devuelve (barrio, métrica,
    inicio de mes) → número de sucesos.
    """
    por_clave: dict[tuple[int, str], list[date]] = {}
    for nid, tipo, d in rows:
        if tipo in GRUPOS:
            por_clave.setdefault((nid, tipo), []).append(d)
    out: dict[tuple[int, str, date], int] = {}
    for (nid, tipo), fechas in por_clave.items():
        inicio = None
        for d in sorted(fechas):
            if inicio is None or (d - inicio).days > DUPLICADO_DIAS:
                inicio = d
                m = mes(d)[0]
                for metric in {GRUPOS[tipo]} | ({"noticias_sucesos"} if tipo != "okupacion" else set()):
                    out[(nid, metric, m)] = out.get((nid, metric, m), 0) + 1
    return out


def meses(desde: date, hasta: date) -> list[date]:
    out, m = [], desde.replace(day=1)
    while m <= hasta:
        out.append(m)
        m = mes(m)[1] + timedelta(days=1)
    return out


# Carga en BD -----------------------------------------------------------------------

def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def upsert_source(con, slug: str, title: str, url: str, lic: str, attr: str, digest: str) -> int:
    rows = con.run(
        "insert into sources (slug, title, url, license, attribution, sha256) "
        "values (:slug, :title, :url, :lic, :attr, :sha) "
        "on conflict (slug, sha256) do nothing returning id",
        slug=slug, title=title, url=url, lic=lic, attr=attr, sha=digest,
    )
    if rows:
        return rows[0][0]
    return con.run("select id from sources where slug = :slug and sha256 = :sha", slug=slug, sha=digest)[0][0]


def feed_source(con, feed: Feed) -> int:
    # Un RSS es una fuente continua: se identifica por su URL, no por una descarga.
    return upsert_source(
        con, f"rss_{feed.slug}", f"RSS de {feed.medio}", feed.url,
        "Solo metadatos (titular, enlace, fecha); el texto no se almacena",
        feed.medio, sha256_text(feed.url),
    )


def load_news(con, filas: list[tuple[Item, Clasif]]) -> int:
    """Inserta las noticias que no están (la primera clasificación gana)."""
    if not filas:
        return 0
    src = {slug: feed_source(con, FEED_BY_SLUG[slug]) for slug in {it.feed for it, _ in filas}}
    res = con.run(
        "insert into news_items (source_id, city_code, url, title, published_at, event_type, "
        "place_level, neighbourhood_id, occurred_on, classifier) "
        "select * from unnest(cast(:src as bigint[]), cast(:city as text[]), cast(:url as text[]), "
        "cast(:title as text[]), cast(:pub as timestamptz[]), cast(:tipo as text[]), "
        "cast(:amb as text[]), cast(:nid as bigint[]), cast(:fecha as date[]), cast(:cls as text[])) "
        "on conflict (url) do nothing returning id",
        src=[src[it.feed] for it, _ in filas], city=[it.city for it, _ in filas],
        url=[it.url for it, _ in filas], title=[it.title for it, _ in filas],
        pub=[it.published.isoformat() for it, _ in filas], tipo=[c.tipo for _, c in filas],
        amb=[c.ambito for _, c in filas], nid=[c.barrio for _, c in filas],
        fecha=[c.fecha.isoformat() for _, c in filas], cls=[CLASSIFIER] * len(filas),
    )
    return len(res)


def recompute_indicators(con, hoy: date) -> int:
    """Rehace todos los indicadores noticias_* desde news_items.

    Para cada ciudad, desde el mes en que se empezó a recoger (primera
    clasificación, no la noticia más antigua: un RSS puede traer alguna vieja)
    hasta hoy, cada barrio recibe un valor (0 si no hubo sucesos). Antes no se
    sabe, y los sucesos de antes de ese mes no se cuentan.
    """
    src = upsert_source(
        con, "noticias_clasificadas", f"Noticias de prensa local clasificadas ({CLASSIFIER})",
        "scripts/t7_noticias.py", "Elaboración propia a partir de metadatos de prensa",
        "Medios locales de Barcelona y Sabadell (ver fuentes rss_*)", sha256_text(CLASSIFIER),
    )
    con.run("delete from indicators where metric like 'noticias\\_%'")
    rows = con.run(
        "select neighbourhood_id, event_type, occurred_on from news_items "
        "where place_level = 'barrio' and neighbourhood_id is not null"
    )
    cuenta = sucesos((nid, t, d) for nid, t, d in rows)
    inicio = {c: d for c, d in con.run(
        "select city_code, cast(min(classified_at at time zone 'Europe/Madrid') as date) "
        "from news_items group by city_code")}
    datos = []
    for city, desde in inicio.items():
        ids = [r[0] for r in con.run("select id from neighbourhoods where city_code = :c", c=city)]
        for m in meses(desde, hoy):
            fin = mes(m)[1]
            for nid in ids:
                for metric in METRICAS:
                    datos.append((nid, bloque(metric), metric, m, fin, cuenta.get((nid, metric, m), 0)))
    if datos:
        con.run(
            "insert into indicators (neighbourhood_id, block, metric, period_start, period_end, value, source_id) "
            "select nid, b, m, s, e, v, :src from unnest(cast(:nid as bigint[]), cast(:b as text[]), "
            "cast(:m as text[]), cast(:s as date[]), cast(:e as date[]), cast(:v as float8[])) "
            "as u(nid, b, m, s, e, v)",
            src=src, nid=[d[0] for d in datos], b=[d[1] for d in datos], m=[d[2] for d in datos],
            s=[d[3].isoformat() for d in datos], e=[d[4].isoformat() for d in datos],
            v=[float(d[5]) for d in datos],
        )
    return len(datos)


# Programa ----------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    parser.add_argument("--ver", action="store_true", help="lista cada suceso detectado")
    args = parser.parse_args(argv)

    from db import connect

    con = connect()
    try:
        barrios: dict[str, list[tuple[int, str]]] = {}
        for nid, city, name in con.run("select id, city_code, name from neighbourhoods"):
            barrios.setdefault(city, []).append((nid, name))
        nombre = {nid: n for bs in barrios.values() for nid, n in bs}
        gaz = gazetteer(barrios)

        items: dict[str, Item] = {}
        for feed in FEEDS:
            try:
                got = fetch_feed(feed)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                print(f"{feed.slug}: no responde ({e}); se salta")
                continue
            print(f"{feed.slug}: {len(got)} noticias")
            for it in got:
                items.setdefault(it.url, it)  # si dos feeds dan la misma URL, vale la primera

        en_bd = {r[0] for r in con.run("select url from news_items")}
        nuevas = [(it, clasificar(it, gaz)) for u, it in items.items() if u not in en_bd]
        print(f"Nuevas: {len(nuevas)} (ya en BD {len(en_bd)})")
        if args.ver:
            for it, c in sorted(nuevas, key=lambda x: (x[0].city, x[1].tipo)):
                if c.tipo != "no_suceso":
                    sitio = nombre[c.barrio] if c.barrio else c.ambito
                    print(f"   {it.city} {c.tipo:15} {sitio[:28]:28} {c.fecha} | {it.title[:90]}")

        con.run("begin")
        try:
            n = load_news(con, nuevas)
            ni = recompute_indicators(con, datetime.now(TZ).date())
            resumen = con.run(
                "select city_code, event_type, place_level, count(*) from news_items "
                "where event_type <> 'no_suceso' group by 1, 2, 3 order by 1, 2, 3"
            )
            total = con.run("select city_code, count(*) from news_items group by 1 order by 1")
            print(f"Noticias insertadas: {n}; en BD por ciudad: {total}")
            for city, tipo, amb, c in resumen:
                print(f"   {city} {tipo:16} {amb:7} {c}")
            print(f"Indicadores noticias_*: {ni}")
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
