"""Tests de T7: lectura de RSS, reglas de clasificación, deduplicado y carga."""

import os
import re
from datetime import date, datetime, timezone

import pytest

import t7_noticias as t

BARRIOS = {
    "bcn": [(1, "el Raval"), (2, "la Vila de Gràcia"), (3, "el Poblenou"),
            (4, "la Vila Olímpica del Poblenou"), (5, "Sant Pere, Santa Caterina i la Ribera"),
            (6, "la Salut"), (7, "Horta"), (8, "el Poble-sec"), (9, "Sant Gervasi - Galvany"),
            (10, "Sant Gervasi - la Bonanova"), (11, "el Parc i la Llacuna del Poblenou"), (12, "Sants")],
    "sbd": [(20, "Can Llong"), (21, "el Centre"), (22, "Ca n'Oriac"), (23, "el Poblenou")],
}
GAZ = t.gazetteer(BARRIOS)
FEED = t.Feed("prueba", "bcn", "https://example.org/rss", "Medio de prueba")
# Jueves 26/11/2026 a las 19:04 en Madrid.
PUB = datetime(2026, 11, 26, 18, 4, tzinfo=timezone.utc)

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>x</title>
<item><title>Atraco en el &lt;b&gt;Raval&lt;/b&gt;</title>
<link>https://example.org/a?utm_source=rss&amp;id=7#top</link>
<pubDate>Thu, 26 Nov 2026 18:04:14 +0000</pubDate>
<description>&lt;p&gt;Dos hombres   asaltan una tienda&lt;/p&gt;</description></item>
<item><title>Sin fecha</title><link>https://example.org/b</link></item>
<item><title></title><link>https://example.org/c</link><pubDate>Thu, 26 Nov 2026 18:04:14 +0000</pubDate></item>
</channel></rss>"""


def item(title, entradilla="", city="bcn", pub=PUB):
    return t.Item("prueba", city, "https://example.org/x", title, pub, entradilla)


# RSS ---------------------------------------------------------------------------

def test_parse_feed_limpia_y_descarta_entradas_incompletas():
    got = t.parse_feed(RSS, FEED)
    assert len(got) == 1
    it = got[0]
    assert it.title == "Atraco en el Raval"
    assert it.url == "https://example.org/a?id=7"
    assert it.published == datetime(2026, 11, 26, 18, 4, 14, tzinfo=timezone.utc)
    assert it.entradilla == "Dos hombres asaltan una tienda"
    assert it.city == "bcn" and it.feed == "prueba"


def test_limpiar_recorta_por_palabra():
    assert t.limpiar("uno dos tres cuatro", 9) == "uno dos…"
    assert t.limpiar("<p>a&amp;b</p>") == "a&b"


def test_normaliza_url_quita_seguimiento_y_fragmento():
    assert t.normaliza_url("https://x.es/n?fbclid=1&p=2&utm_medium=x#c") == "https://x.es/n?p=2"


def test_dia_en_hora_de_madrid():
    assert item("x", pub=datetime(2026, 11, 26, 23, 30, tzinfo=timezone.utc)).dia == date(2026, 11, 27)


# Tipo de suceso ----------------------------------------------------------------

@pytest.mark.parametrize("titulo,tipo", [
    ("Detenido un hombre por asesinar a su pareja en Sants", "homicidio"),
    ("Mor un home apunyalat en una baralla al Raval", "agresion"),
    ("Investigan una agresión sexual en el Poble-sec", "agresion_sexual"),
    ("Atracan a punta de navaja una farmacia", "robo_violencia"),
    ("Tirón a una turista en la Rambla", "robo_violencia"),
    ("Roben en tres pisos de la Salut", "robo_fuerza"),
    ("Los Mossos desmantelan un narcopiso en el Raval", "drogas"),
    ("Desallotgen els okupes d'un edifici de Can Llong", "okupacion"),
    ("Cremen contenidors a la Creu Alta", "vandalismo"),
    ("Detenidos dos carteristas en el metro", "hurto"),
    ("Detingut un home per amenaçar els veïns", "otro_suceso"),
    ("La Fira de Santa Llúcia obre les parades", "no_suceso"),
    ("Juicio por el asesinato de 2024 en el Raval", "no_suceso"),
    ("Las cifras de robos bajan un 10 %", "no_suceso"),
    ("Condemnat a 5 anys per l'atracament d'una joieria", "no_suceso"),
    # Falsos positivos vistos en los RSS reales (27/11/2026):
    ("Destrozos en varios coches: la tensión se dispara en un edificio", "vandalismo"),
    ("Disparen, disparen. Total, solo somos usuarios", "no_suceso"),
    ("Comença el Nadal: tret de sortida a la triple encesa de llums", "no_suceso"),
    ("Los delitos bajan un 14% pese al repunte de los robos", "no_suceso"),
    ("La violència masclista, absent de la campanya electoral", "no_suceso"),
    ("Empecé a drogarme para tapar la violencia", "no_suceso"),
    ("Simulan una emergencia para robar gafas", "robo_fuerza"),
    ("Los Mossos buscan a los autores de unos disparos al aire", "agresion"),
])
def test_tipo_suceso(titulo, tipo):
    assert t.tipo_suceso(item(titulo)) == tipo


def test_tipo_suceso_mira_la_entradilla_si_el_titular_no_dice_nada():
    assert t.tipo_suceso(item("Susto en la calle Sant Pau", "Dos jóvenes apuñalados tras una discusión")) == "agresion"
    # La entradilla solo cuenta al principio.
    larga = "Texto neutro " * 40 + "apuñalado"
    assert t.tipo_suceso(item("Susto en la calle", larga)) == "no_suceso"


def test_tipos_coinciden_con_la_migracion():
    sql = (t.ROOT / "db" / "migrations" / "0002_t7_noticias.sql").read_text(encoding="utf-8")
    lista = re.search(r"event_type in \((.*?)\)\)", sql, re.S).group(1)
    assert set(re.findall(r"'(\w+)'", lista)) == set(t.EVENT_TYPES)


# Fecha ---------------------------------------------------------------------------

@pytest.mark.parametrize("texto,fecha", [
    ("Atraco ayer en una tienda", date(2026, 11, 25)),
    ("Robatori aquesta nit... ahir a la nit", date(2026, 11, 25)),
    ("Pelea el sábado en un bar", date(2026, 11, 21)),
    ("Baralla aquest dijous", date(2026, 11, 26)),   # mismo día de la semana: hoy
    ("Atraco en una tienda", date(2026, 11, 26)),
])
def test_fecha_suceso(texto, fecha):
    assert t.fecha_suceso(item(texto)) == fecha


# Barrio --------------------------------------------------------------------------

@pytest.mark.parametrize("titulo,entradilla,esperado", [
    ("Atraco en el Raval", "", ("barrio", 1)),
    ("Robatori a la Vila de Gràcia", "", ("barrio", 2)),
    ("Pelea en la Vila Olímpica", "", ("barrio", 4)),               # variante sin acento
    ("Pelea en la Vila Olímpica del Poblenou", "", ("barrio", 4)),  # no cuenta también el Poblenou
    ("Robo en el Born", "", ("barrio", 5)),                         # alias manual
    ("Incendio en Santa Caterina", "", ("barrio", 5)),              # parte de un nombre compuesto
    ("Robo en Poble Sec", "", ("barrio", 8)),
    ("Robo en Galvany", "", ("barrio", 9)),
    ("Robo en Sant Gervasi", "", ("ciudad", None)),                 # parte compartida por dos barrios
    ("Robo en el Parc Güell", "", ("ciudad", None)),                # "Parc" no es alias
    ("Robo en el distrito de Horta-Guinardó", "", ("ciudad", None)),  # distrito, no barrio
    ("Robo en Horta", "", ("barrio", 7)),
    ("Robo en Sants-Montjuïc", "", ("ciudad", None)),
    ("Robatori a Sants i al Raval", "", ("ciudad", None)),          # dos barrios: no se elige
    ("Campaña de salud en la Salut", "", ("ciudad", None)),         # palabra corriente sin "barri"
    ("Robatoris al barri de la Salut", "", ("barrio", 6)),
    ("Atraco en una joyería", "Ocurrió en la calle Joaquín Costa del Raval", ("barrio", 1)),
    ("Atraco en Badalona", "", ("fuera", None)),
    ("Atraco en Barcelona y Badalona", "", ("ciudad", None)),
    ("Atraco en el centro", "", ("ciudad", None)),
    ("Robo en un centro comercial de Cornellà", "Cerca de la estación de Sants", ("fuera", None)),  # manda el titular
    ("Robo en un centro comercial", "Cerca de la estación de Sants", ("barrio", 12)),
])
def test_lugar_bcn(titulo, entradilla, esperado):
    assert t.lugar(item(titulo, entradilla), GAZ) == esperado


@pytest.mark.parametrize("titulo,esperado", [
    ("Detingut un home a Can Llong", ("barrio", 20)),
    ("Robatori a Can Oriac", ("barrio", 22)),
    ("Robatori al Poblenou", ("barrio", 23)),          # el de Sabadell, no el de Barcelona
    ("Robatori al centre de la ciutat", ("ciudad", None)),
    ("Robatori al barri del Centre", ("barrio", 21)),
    ("Robatori a Terrassa", ("fuera", None)),
])
def test_lugar_sbd(titulo, esperado):
    assert t.lugar(item(titulo, city="sbd"), GAZ) == esperado


def test_clasificar_junta_todo():
    c = t.clasificar(item("Apuñalado ayer un joven en el Raval"), GAZ)
    assert c == t.Clasif("agresion", "barrio", 1, date(2026, 11, 25))


# Agregación --------------------------------------------------------------------

def test_sucesos_agrupa_duplicados_de_varios_medios():
    d = date
    rows = [
        (1, "hurto", d(2026, 11, 1)), (1, "hurto", d(2026, 11, 2)),   # mismo suceso
        (1, "hurto", d(2026, 11, 3)),                                 # 2 días desde el primero: mismo
        (1, "hurto", d(2026, 11, 4)),                                 # 3 días: otro
        (1, "robo_violencia", d(2026, 11, 1)),                        # otro tipo: otro suceso
        (2, "okupacion", d(2026, 10, 31)),
        (2, "no_suceso", d(2026, 11, 1)),
    ]
    got = t.sucesos(rows)
    nov, oct_ = d(2026, 11, 1), d(2026, 10, 1)
    assert got[(1, "noticias_robos", nov)] == 3
    assert got[(1, "noticias_sucesos", nov)] == 3
    assert got[(2, "noticias_okupacion", oct_)] == 1
    assert (2, "noticias_sucesos", oct_) not in got  # la okupación no suma a seguridad


def test_meses_y_bloques():
    assert t.meses(date(2026, 11, 20), date(2027, 1, 3)) == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)]
    assert t.mes(date(2028, 2, 10)) == (date(2028, 2, 1), date(2028, 2, 29))
    assert t.bloque("noticias_okupacion") == "ocupaciones" and t.bloque("noticias_robos") == "seguridad"
    assert "noticias_sucesos" in t.METRICAS


def test_feeds_bien_definidos():
    assert len({f.slug for f in t.FEEDS}) == len(t.FEEDS)
    assert {f.city for f in t.FEEDS} == {"bcn", "sbd"}


# Datos reales: todos los barrios de la BD tienen al menos un alias ----------------

@pytest.fixture(scope="module")
def con():
    from dotenv import load_dotenv

    load_dotenv(t.ROOT / ".env")
    if not os.environ.get("SUPABASE_DB_URL"):
        pytest.skip("Sin SUPABASE_DB_URL")
    from db import connect

    c = connect()
    c.run("begin")
    try:
        if not c.run("select to_regclass('public.news_items')")[0][0]:
            c.execute_simple((t.ROOT / "db" / "migrations" / "0002_t7_noticias.sql").read_text(encoding="utf-8"))
        yield c
    finally:
        c.run("rollback")
        c.close()


@pytest.mark.db
def test_cada_barrio_real_se_encuentra_por_su_nombre(con):
    barrios = {}
    for nid, city, name in con.run("select id, city_code, name from neighbourhoods"):
        barrios.setdefault(city, []).append((nid, name))
    gaz = t.gazetteer(barrios)
    fallan = []
    for city, bs in barrios.items():
        for nid, name in bs:
            got = t.lugar(item(f"Robatori al barri de {name}", city=city), gaz)
            if got != ("barrio", nid):
                fallan.append((city, name, got))
    assert fallan == []


@pytest.mark.db
def test_carga_noticias_e_indicadores(con):
    (nid,), = con.run("select id from neighbourhoods where city_code = 'bcn' order by id limit 1")
    pub = datetime(2099, 3, 5, 10, tzinfo=timezone.utc)

    def fila(url, tipo, dia, barrio=nid, ambito="barrio"):
        it = t.Item("beteve", "bcn", url, "T", pub, "no se guarda")
        return it, t.Clasif(tipo, ambito, barrio, date(2099, 3, dia))

    con.run("delete from news_items")  # dentro de la transacción de prueba
    filas = [fila("https://p/1", "hurto", 4), fila("https://p/2", "hurto", 5),
             fila("https://p/3", "okupacion", 5), fila("https://p/4", "no_suceso", 5, None, "ciudad")]
    assert t.load_news(con, filas) == 4
    assert t.load_news(con, filas) == 0  # idempotente
    assert con.run("select count(*) from news_items where title = 'T' and classifier = :c",
                   c=t.CLASSIFIER)[0][0] == 4
    # La recogida "empezó" el 5/3/2099; una noticia antigua del RSS no adelanta el inicio.
    con.run("update news_items set classified_at = '2099-03-05T12:00:00+00:00'")
    con.run("update news_items set published_at = '2098-06-01T10:00:00+00:00' where url = 'https://p/4'")
    n = t.recompute_indicators(con, date(2099, 4, 2))
    nb = con.run("select count(*) from neighbourhoods where city_code = 'bcn'")[0][0]
    assert n == nb * len(t.METRICAS) * 2  # marzo y abril
    got = dict(con.run(
        "select metric || ':' || block, value from indicators where neighbourhood_id = :n "
        "and period_start = '2099-03-01'", n=nid))
    assert got["noticias_robos:seguridad"] == 1  # dos medios, un suceso
    assert got["noticias_sucesos:seguridad"] == 1
    assert got["noticias_okupacion:ocupaciones"] == 1
    assert got["noticias_drogas:seguridad"] == 0
    con.run("savepoint s")
    with pytest.raises(Exception):
        con.run("insert into news_items (source_id, city_code, url, title, published_at, event_type, "
                "place_level, neighbourhood_id, occurred_on, classifier) select source_id, city_code, "
                "'https://p/x', title, published_at, event_type, 'ciudad', :n, occurred_on, classifier "
                "from news_items limit 1", n=nid)  # barrio con place_level 'ciudad'
    con.run("rollback to savepoint s")
