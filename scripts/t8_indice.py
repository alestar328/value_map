"""T8 · Cálculo del índice (0-100) por hexágono y por barrio.

Uso (desde WSL):
    python scripts/t8_indice.py                       # mes actual, calcula y deshace
    python scripts/t8_indice.py --apply               # calcula y confirma
    python scripts/t8_indice.py --periodo 2026-11     # otro mes
    python scripts/t8_indice.py --pesos config/x.json # otros pesos

Fórmula del plan: cada bloque se pasa a percentil (0-100, más alto = mejor)
dentro de su ciudad y la nota total es la media de los bloques ponderada con
los pesos del JSON. Si en una zona falta un bloque, su peso se reparte entre
los demás y baja la confianza.

Señales por bloque (solo datos publicados hasta el final del mes calculado):
- ruido (hexágono): Lden y Ln del ráster de 2022 (media de sus percentiles);
- tráfico (hexágono): accidentes de los últimos `ventana_años` años; con menos
  de `trafico_minimo_sucesos`, la media del hexágono y sus 6 vecinos;
- servicios (hexágono): distancia a pie a los 5 tipos de servicio (media);
- seguridad (barrio): incidentes de seguridad de la Guardia Urbana por 1.000
  hab., media de los últimos años; las noticias entran como mucho con
  `noticias_peso` y solo con `noticias_min_meses` de recogida;
- entorno (barrio): incidentes de civismo de la Guardia Urbana por 1.000 hab.;
- dinámica (barrio, T11): crecimiento del alquiler por m² del Incasòl entre dos
  medias de varios años (ver "dinamica" en el JSON); más crecimiento = mejor.
  Solo Barcelona (Sabadell no tiene alquiler por barrio);
- ocupaciones (barrio, experimental, peso 0): ocupaciones ilícitas por 1.000 hab.
Los datos por barrio pasan a cada hexágono como media ponderada por la
superficie que el hexágono tiene en cada barrio.

Percentiles: la referencia son los hexágonos con al menos
`referencia_min_dentro` de su superficie dentro de la ciudad; los del borde se
puntúan contra esa referencia, con menos confianza.

La nota de un barrio es la media de las notas de los hexágonos que lo tocan,
ponderada por la superficie de cada uno dentro del barrio.

Recalcular un mes borra y rehace las notas de ese mes; los demás meses no se
tocan (el histórico mensual es el activo del plan).
"""

import argparse
import json
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
PESOS = ROOT / "config" / "pesos_v1.json"
TZ = ZoneInfo("Europe/Madrid")

BLOQUES = ["seguridad", "ruido", "trafico", "servicios", "entorno", "dinamica", "ocupaciones"]
NIVELES = ["baja", "media", "alta"]
SERVICIOS = ["dist_metro_tren_m", "dist_bus_m", "dist_colegio_m", "dist_salud_m", "dist_supermercado_m"]


# Configuración -----------------------------------------------------------------

def read_pesos(path: Path = PESOS) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    pesos = cfg["pesos"]
    if set(pesos) != set(BLOQUES):
        raise ValueError(f"El JSON debe dar peso a estos bloques: {BLOQUES}")
    if any(w < 0 for w in pesos.values()):
        raise ValueError("Pesos negativos")
    total = sum(w for b, w in pesos.items() if b != "ocupaciones")
    if abs(total - 1) > 1e-6:
        raise ValueError(f"Los pesos (sin ocupaciones) suman {total}, no 1")
    if not 0 <= cfg["seguridad"]["noticias_peso"] <= 0.2:
        raise ValueError("Las noticias pesan como mucho un 20 % del bloque de seguridad (plan)")
    return cfg


def mes(periodo: str) -> tuple[date, date]:
    """'2026-11' → (2026-11-01, 2026-11-30)."""
    y, m = map(int, periodo.split("-"))
    ini = date(y, m, 1)
    fin = (ini + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return ini, fin


# Cálculo ------------------------------------------------------------------------

def percentiles(valores: dict, referencia: list[float], menor_es_mejor: bool = True) -> dict:
    """Percentil (0-100, más alto = mejor) de cada valor frente a la referencia.

    Empates a medias: P = 100 · (peores + 0,5 · iguales) / N.
    """
    if not referencia:
        return {}
    signo = -1 if menor_es_mejor else 1
    ref = sorted(signo * v for v in referencia)
    n = len(ref)
    out = {}
    for k, v in valores.items():
        g = signo * v
        lo, hi = bisect_left(ref, g), bisect_right(ref, g)
        out[k] = 100.0 * (lo + 0.5 * (hi - lo)) / n
    return out


def suavizar(conteos: dict[str, float], vecinos, minimo: float) -> tuple[dict[str, float], set[str]]:
    """Mínimo estadístico del plan: si un hexágono tiene menos de `minimo`
    sucesos, se usa la media del hexágono y sus vecinos (los que tengan dato).
    Devuelve los valores y qué hexágonos se suavizaron."""
    out, suav = {}, set()
    for h, c in conteos.items():
        if c >= minimo:
            out[h] = c
        else:
            vs = [conteos[v] for v in vecinos(h) if v in conteos]
            out[h] = sum(vs) / len(vs)
            suav.add(h)
    return out, suav


def a_hexagono(por_barrio: dict[int, float], reparto: dict[str, list[tuple[int, float]]]) -> dict[str, float]:
    """Valor por barrio → hexágono, ponderando por la superficie en cada barrio."""
    out = {}
    for h, partes in reparto.items():
        ps = [(por_barrio[n], s) for n, s in partes if n in por_barrio and s > 0]
        if ps:
            out[h] = sum(v * s for v, s in ps) / sum(s for _, s in ps)
    return out


def baja(nivel: str, pasos: int = 1) -> str:
    return NIVELES[max(0, NIVELES.index(nivel) - pasos)]


def confianza_total(bloques: dict[str, float], pesos: dict[str, float], cfg: dict) -> str:
    peso = sum(w for b, w in pesos.items() if b != "ocupaciones")
    con_dato = sum(pesos[b] for b in bloques if b != "ocupaciones")
    f = con_dato / peso
    c = cfg["confianza"]
    return "alta" if f >= c["alta"] - 1e-9 else "media" if f >= c["media"] - 1e-9 else "baja"


def total(bloques: dict[str, float], pesos: dict[str, float]) -> float | None:
    usados = {b: v for b, v in bloques.items() if b != "ocupaciones" and pesos[b] > 0}
    w = sum(pesos[b] for b in usados)
    if not w:
        return None
    return sum(pesos[b] * v for b, v in usados.items()) / w


def ajustar_borde(nivel: str, dentro: float, cfg: dict) -> str:
    if dentro < cfg["confianza"]["baja_si_dentro"]:
        return "baja"
    if dentro < cfg["referencia_min_dentro"]:
        return baja(nivel)
    return nivel


@dataclass
class Hex:
    h3: str
    city: str
    dentro: float                                   # fracción dentro de la ciudad
    barrios: list[tuple[int, float]] = field(default_factory=list)  # (barrio, fracción del hexágono)


@dataclass
class Datos:
    """Lo que el cálculo necesita, ya filtrado al mes."""
    hexes: dict[str, Hex]
    lden: dict[str, float]
    ln: dict[str, float]
    ruido_cob: dict[str, float]
    accidentes: dict[str, float]                    # suma de la ventana
    servicios: dict[str, dict[str, float]]          # métrica → h3 → metros
    seguridad: dict[int, float]                     # barrio → tasa media
    entorno: dict[int, float]
    ocupaciones: dict[int, float]
    noticias: dict[int, float]                      # barrio → sucesos en la ventana
    noticias_meses: int
    dinamica: dict[int, float] = field(default_factory=dict)  # barrio → crecimiento (%)


def calcular(d: Datos, cfg: dict, vecinos) -> dict[str, dict[str, tuple[float, str]]]:
    """h3 → bloque → (nota, confianza), incluido 'total'."""
    pesos = cfg["pesos"]
    notas: dict[str, dict[str, tuple[float, str]]] = defaultdict(dict)
    for city in sorted({h.city for h in d.hexes.values()}):
        hs = {k: h for k, h in d.hexes.items() if h.city == city}
        ref = {k for k, h in hs.items() if h.dentro >= cfg["referencia_min_dentro"]}

        def p(valores: dict[str, float], menor_es_mejor=True) -> dict[str, float]:
            vals = {k: v for k, v in valores.items() if k in hs}
            return percentiles(vals, [v for k, v in vals.items() if k in ref], menor_es_mejor)

        # Ruido
        pl, pn = p(d.lden), p(d.ln)
        for k in hs:
            if k in pl and k in pn:
                cob = d.ruido_cob.get(k, 0)
                conf = "alta" if cob >= cfg["confianza"]["ruido_cobertura_min_pct"] else "media"
                notas[k]["ruido"] = ((pl[k] + pn[k]) / 2, conf)

        # Tráfico
        acc = {k: v for k, v in d.accidentes.items() if k in hs}
        if acc:
            suav, suavizados = suavizar(acc, vecinos, cfg["trafico_minimo_sucesos"])
            pt = p(suav)
            for k, v in pt.items():
                notas[k]["trafico"] = (v, "media" if k in suavizados else "alta")

        # Servicios
        ps = [p(d.servicios.get(m, {})) for m in SERVICIOS]
        for k in hs:
            vs = [x[k] for x in ps if k in x]
            if vs:
                notas[k]["servicios"] = (sum(vs) / len(vs), "alta" if len(vs) == len(SERVICIOS) else "media")

        # Bloques por barrio
        reparto = {k: h.barrios for k, h in hs.items()}
        seg = p(a_hexagono(d.seguridad, reparto))
        nw = cfg["seguridad"]["noticias_peso"]
        pnot = p(a_hexagono(d.noticias, reparto)) if d.noticias_meses >= cfg["seguridad"]["noticias_min_meses"] else {}
        for k, v in seg.items():
            notas[k]["seguridad"] = ((1 - nw) * v + nw * pnot[k] if k in pnot else v, "media")
        for k, v in p(a_hexagono(d.entorno, reparto)).items():
            notas[k]["entorno"] = (v, "media")
        for k, v in p(a_hexagono(d.dinamica, reparto), menor_es_mejor=False).items():
            notas[k]["dinamica"] = (v, "media")
        for k, v in p(a_hexagono(d.ocupaciones, reparto)).items():
            notas[k]["ocupaciones"] = (v, "baja")

        # Total y ajuste por borde
        for k, h in hs.items():
            bl = notas.get(k)
            if not bl:
                continue
            for b, (v, c) in list(bl.items()):
                bl[b] = (v, ajustar_borde(c, h.dentro, cfg))
            t = total({b: v for b, (v, _) in bl.items()}, pesos)
            if t is not None:
                bl["total"] = (t, ajustar_borde(confianza_total(bl, pesos, cfg), h.dentro, cfg))
    return dict(notas)


def por_barrio(notas: dict[str, dict[str, tuple[float, str]]],
               hexes: dict[str, Hex]) -> dict[int, dict[str, tuple[float, str]]]:
    """Media de los hexágonos que tocan cada barrio, ponderada por superficie.
    Confianza: la que cubre más superficie (en empate, la más baja)."""
    acum: dict[tuple[int, str], list[tuple[float, str, float]]] = defaultdict(list)
    for k, bl in notas.items():
        for n, s in hexes[k].barrios:
            if s > 0:
                for b, (v, c) in bl.items():
                    acum[(n, b)].append((v, c, s))
    out: dict[int, dict[str, tuple[float, str]]] = defaultdict(dict)
    for (n, b), xs in acum.items():
        w = sum(s for _, _, s in xs)
        por_nivel = defaultdict(float)
        for _, c, s in xs:
            por_nivel[c] += s
        conf = max(NIVELES, key=lambda c: (por_nivel[c], -NIVELES.index(c)))
        out[n][b] = (sum(v * s for v, _, s in xs) / w, conf)
    return dict(out)


# Lectura de la BD ---------------------------------------------------------------

def leer(con, ini: date, fin: date, cfg: dict) -> tuple[Datos, dict]:
    """Lee de la BD lo publicado hasta `fin`. Devuelve los datos y qué ventanas se usaron."""
    hexes = {h: Hex(h, c, 0.0) for h, c in con.run("select h3, city_code from zones")}
    for h, n, s in con.run(
        "select z.h3, n.id, extensions.st_area(cast(extensions.st_intersection(z.geom, n.geom) "
        "as extensions.geography)) / extensions.st_area(cast(z.geom as extensions.geography)) "
        "from zones z join neighbourhoods n on n.city_code = z.city_code "
        "and extensions.st_intersects(z.geom, n.geom)"
    ):
        hexes[h].barrios.append((n, float(s)))
        hexes[h].dentro += float(s)
    for h in hexes.values():
        # Los barrios provisionales de Sabadell (OSM) se solapan un poco (hasta ~1.100 m²).
        h.dentro = min(h.dentro, 1.0)

    def ultimo_hex(metric: str) -> dict[str, float]:
        return {h: v for h, v in con.run(
            "select distinct on (h3) h3, value from indicators where metric = :m and h3 is not null "
            "and period_end <= :fin order by h3, period_end desc", m=metric, fin=fin)}

    def años(metric: str, nivel: str) -> list[date]:
        rows = con.run(
            f"select distinct period_start from indicators where metric = :m and {nivel} is not null "
            "and period_end <= :fin and period_end - period_start > 360 order by 1 desc", m=metric, fin=fin)
        return [r[0] for r in rows[:cfg["ventana_años"]]]

    acc_años = años("accidentes", "h3")
    accidentes = {h: float(v) for h, v in con.run(
        "select h3, sum(value) from indicators where metric = 'accidentes' and h3 is not null "
        "and period_start = any(cast(:ps as date[])) group by h3",
        ps=[a.isoformat() for a in acc_años])} if acc_años else {}

    def media_barrio(metric: str) -> dict[int, float]:
        ps = años(metric, "neighbourhood_id")
        if not ps:
            return {}
        return {n: float(v) for n, v in con.run(
            "select neighbourhood_id, avg(value) from indicators where metric = :m "
            "and neighbourhood_id is not null and period_start = any(cast(:ps as date[])) group by 1",
            m=metric, ps=[a.isoformat() for a in ps])}

    # Noticias: meses con dato hasta este, como mucho los últimos 12.
    meses_not = [r[0] for r in con.run(
        "select distinct period_start from indicators where metric = 'noticias_sucesos' "
        "and period_end <= :fin order by 1 desc", fin=fin)][:12]
    noticias = {n: float(v) for n, v in con.run(
        "select neighbourhood_id, sum(value) from indicators where metric = 'noticias_sucesos' "
        "and period_start = any(cast(:ps as date[])) group by 1",
        ps=[m.isoformat() for m in meses_not])} if meses_not else {}

    dinamica, din_info = crecimiento_barrio(con, fin, cfg["dinamica"])

    return Datos(
        hexes=hexes,
        lden=ultimo_hex("lden_db"), ln=ultimo_hex("ln_db"), ruido_cob=ultimo_hex("lden_cobertura_pct"),
        accidentes=accidentes,
        servicios={m: ultimo_hex(m) for m in SERVICIOS},
        seguridad=media_barrio("gub_seguridad_total_x1000"),
        entorno=media_barrio("gub_civismo_total_x1000"),
        ocupaciones=media_barrio("gub_ocupaciones_x1000"),
        noticias=noticias, noticias_meses=len(meses_not),
        dinamica=dinamica,
    ), {"accidentes": acc_años, "noticias_meses": len(meses_not), "dinamica": din_info}


def crecimiento(serie: dict[int, float], contratos: dict[int, float], ultimo: int, cfg: dict) -> float | None:
    """Crecimiento (%) entre la media de los `años_media` años que acaban en
    `ultimo - separacion_años` y la de los que acaban en `ultimo`. None si falta
    algún año o alguno tiene menos de `min_contratos` contratos."""
    n, sep, minc = cfg["años_media"], cfg["separacion_años"], cfg["min_contratos"]
    recientes = range(ultimo - n + 1, ultimo + 1)
    base = range(ultimo - sep - n + 1, ultimo - sep + 1)
    años = [*base, *recientes]
    if any(a not in serie or contratos.get(a, 0) < minc for a in años):
        return None
    m0 = sum(serie[a] for a in base) / n
    m1 = sum(serie[a] for a in recientes) / n
    return 100 * (m1 / m0 - 1)


def crecimiento_barrio(con, fin: date, cfg: dict) -> tuple[dict[int, float], dict]:
    """Barrio → crecimiento del alquiler (%) con los años completos publicados hasta `fin`."""
    serie: dict[int, dict[int, float]] = defaultdict(dict)
    contratos: dict[int, dict[int, float]] = defaultdict(dict)
    for n, m, a, v in con.run(
        "select neighbourhood_id, metric, extract(year from period_start)::int, value from indicators "
        "where metric in (:m, 'incasol_contractes') and neighbourhood_id is not null "
        "and period_end <= :fin and period_end - period_start > 360", m=cfg["metrica"], fin=fin):
        (serie if m == cfg["metrica"] else contratos)[n][a] = float(v)
    años = {a for s in serie.values() for a in s}
    if not años:
        return {}, {}
    ultimo = max(años)
    out = {}
    for n, s in serie.items():
        c = crecimiento(s, contratos[n], ultimo, cfg)
        if c is not None:
            out[n] = c
    sep, k = cfg["separacion_años"], cfg["años_media"]
    return out, {"base": f"{ultimo - sep - k + 1}-{ultimo - sep}", "reciente": f"{ultimo - k + 1}-{ultimo}",
                 "barrios": len(out)}


# Escritura -----------------------------------------------------------------------

def guardar(con, ini: date, version: str, notas, barrios) -> tuple[int, int]:
    con.run("delete from scores where period = :p", p=ini)
    con.run("delete from neighbourhood_scores where period = :p", p=ini)
    filas = [(k, b, round(v, 2), c) for k, bl in notas.items() for b, (v, c) in bl.items()]
    if filas:
        con.run(
            "insert into scores (h3, period, block, score, confidence, weights_version) "
            "select h, :p, b, s, c, :w from unnest(cast(:hs as text[]), cast(:bs as text[]), "
            "cast(:ss as numeric[]), cast(:cs as text[])) as u(h, b, s, c)",
            p=ini, w=version, hs=[f[0] for f in filas], bs=[f[1] for f in filas],
            ss=[f[2] for f in filas], cs=[f[3] for f in filas],
        )
    fb = [(n, b, round(v, 2), c) for n, bl in barrios.items() for b, (v, c) in bl.items()]
    if fb:
        con.run(
            "insert into neighbourhood_scores (neighbourhood_id, period, block, score, confidence, "
            "weights_version) select n, :p, b, s, c, :w from unnest(cast(:ns as bigint[]), "
            "cast(:bs as text[]), cast(:ss as numeric[]), cast(:cs as text[])) as u(n, b, s, c)",
            p=ini, w=version, ns=[f[0] for f in fb], bs=[f[1] for f in fb],
            ss=[f[2] for f in fb], cs=[f[3] for f in fb],
        )
    return len(filas), len(fb)


# Programa ----------------------------------------------------------------------------

def vecinos_h3(h: str) -> list[str]:
    import h3

    return list(h3.grid_disk(h, 1))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="confirma la carga")
    parser.add_argument("--periodo", default=datetime.now(TZ).strftime("%Y-%m"), help="mes AAAA-MM")
    parser.add_argument("--pesos", type=Path, default=PESOS, help="JSON de pesos")
    args = parser.parse_args(argv)

    cfg = read_pesos(args.pesos)
    ini, fin = mes(args.periodo)

    from db import connect

    con = connect()
    try:
        datos, info = leer(con, ini, fin, cfg)
        print(f"Periodo {ini:%Y-%m}, pesos {cfg['version']}; accidentes de "
              f"{[a.year for a in info['accidentes']]}; meses de noticias: {info['noticias_meses']} "
              f"(se usan con {cfg['seguridad']['noticias_min_meses']})")
        if info["dinamica"]:
            d = info["dinamica"]
            print(f"Dinámica: alquiler €/m² {d['base']} → {d['reciente']}, {d['barrios']} barrios con dato")
        notas = calcular(datos, cfg, vecinos_h3)
        barrios = por_barrio(notas, datos.hexes)
        nombres = {n: (c, nm) for n, c, nm in con.run("select id, city_code, name from neighbourhoods")}

        for city in ("bcn", "sbd"):
            hs = [k for k, h in datos.hexes.items() if h.city == city]
            con_total = [notas[k]["total"] for k in hs if k in notas and "total" in notas[k]]
            niveles = {c: sum(1 for _, x in con_total if x == c) for c in NIVELES}
            bloques = sorted({b for k in hs for b in notas.get(k, {})} - {"total"})
            print(f"{city}: {len(con_total)}/{len(hs)} hexágonos con nota; confianza {niveles}; bloques {bloques}")
            bt = sorted(((bl["total"][0], nombres[n][1]) for n, bl in barrios.items()
                         if nombres[n][0] == city and "total" in bl), reverse=True)
            if bt:
                print("   mejores: " + "; ".join(f"{nm} {v:.0f}" for v, nm in bt[:5]))
                print("   peores:  " + "; ".join(f"{nm} {v:.0f}" for v, nm in bt[-5:]))

        con.run("begin")
        try:
            nh, nb = guardar(con, ini, cfg["version"], notas, barrios)
            print(f"Notas guardadas: {nh} de hexágono, {nb} de barrio")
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
