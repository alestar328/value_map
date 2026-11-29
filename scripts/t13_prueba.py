"""T13 · Prueba con datos pasados: ¿se puede estimar el precio futuro por barrio?

Uso (desde WSL):
    python scripts/t13_prueba.py            # lee la BD, no escribe en ella; guarda docs/resultados_prueba.json

Las reglas (métodos, medidas y criterios) están en docs/PROTOCOLO_PRUEBA.md, escrito
antes de ver los resultados. Este script solo las aplica: no cambies aquí los
parámetros para mejorar el resultado.
"""

import json
import sys
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SALIDA = ROOT / "docs" / "resultados_prueba.json"
HORIZONTES = (1, 3, 5)
MIN_VENTAS = 30
AÑOS_RITMO = 3
ALFA = 10.0
METODOS = ("A", "B", "C", "D", "Dbis")


@dataclass
class Series:
    """Todo por año natural: precio €/m², ventas y alquiler €/m² por barrio; precio y ventas de la ciudad."""
    precio: dict[tuple[str, int], float] = field(default_factory=dict)
    ventas: dict[tuple[str, int], float] = field(default_factory=dict)
    alquiler: dict[tuple[str, int], float] = field(default_factory=dict)
    ciudad: dict[int, float] = field(default_factory=dict)
    ciudad_ventas: dict[int, float] = field(default_factory=dict)

    @property
    def barrios(self) -> list[str]:
        return sorted({b for b, _ in self.precio})

    def hasta(self, t: int) -> "Series":
        """Copia con lo que se sabía al cerrar el año t."""
        corta = lambda d: {k: v for k, v in d.items() if (k[1] if isinstance(k, tuple) else k) <= t}
        return Series(corta(self.precio), corta(self.ventas), corta(self.alquiler),
                      corta(self.ciudad), corta(self.ciudad_ventas))


# Métodos (solo reciben series ya cortadas en el año de partida) --------------------

def ritmo(serie: dict[int, float], t: int) -> float | None:
    """Subida anual (log) en los últimos AÑOS_RITMO años, o los que haya desde el primero."""
    if not serie:
        return None
    k = min(AÑOS_RITMO, t - min(serie))
    if k < 1 or t not in serie or t - k not in serie:
        return None
    return float(np.log(serie[t] / serie[t - k]) / k)


def de_barrio(d: dict[tuple[str, int], float], b: str) -> dict[int, float]:
    return {a: v for (x, a), v in d.items() if x == b}


def ritmo_barrio(s: Series, b: str, t: int) -> float | None:
    """Como `ritmo`, con la misma ventana que la ciudad: si no, no son comparables."""
    k = min(AÑOS_RITMO, t - min(s.ciudad))
    p1, p0 = s.precio.get((b, t)), s.precio.get((b, t - k))
    return float(np.log(p1 / p0) / k) if k >= 1 and p1 and p0 else None


def variables(s: Series, b: str, t: int) -> list[float]:
    """Precio, ritmo, ventas y alquiler/precio de un barrio en t, todo relativo a la ciudad. nan = falta."""
    nan = float("nan")
    p, pc = s.precio.get((b, t)), s.ciudad.get(t)
    x_precio = np.log(p / pc) if p and pc else nan
    rb, rc = ritmo_barrio(s, b, t), ritmo(s.ciudad, t)
    x_ritmo = rb - rc if rb is not None and rc is not None else nan

    def vs_media(serie: dict[int, float]) -> float:
        vals = [v for a, v in serie.items() if a <= t]
        return np.log(serie[t] / np.mean(vals)) if serie.get(t) and vals else nan

    x_ventas = vs_media(de_barrio(s.ventas, b)) - vs_media(s.ciudad_ventas)
    renta = {x: s.alquiler[(x, t)] / s.precio[(x, t)]
             for x in s.barrios if (x, t) in s.alquiler and (x, t) in s.precio}
    x_renta = np.log(renta[b] / np.median(list(renta.values()))) if b in renta else nan
    return [float(x_precio), float(x_ritmo), float(x_ventas), float(x_renta)]


def validos(s: Series, t: int) -> list[str]:
    return [b for b in s.barrios if (b, t) in s.precio and s.ventas.get((b, t), 0) >= MIN_VENTAS]


def entrenar(s: Series, t: int, h: int, retraso: int):
    """Ridge con pares (a, a + h), a + h <= t. None si aún no hay ningún par."""
    xs, ys = [], []
    primero = min(s.ciudad) + 1 + retraso   # las variables necesitan un año anterior
    for a in range(primero, t - h + 1):
        if a not in s.ciudad or a + h not in s.ciudad:
            continue
        conocido = s.hasta(a)
        fin = set(validos(s, a + h))
        subida_ciudad = np.log(s.ciudad[a + h] / s.ciudad[a])
        for b in validos(conocido, a):
            if b in fin:
                xs.append(variables(conocido, b, a - retraso))
                ys.append(np.log(s.precio[(b, a + h)] / s.precio[(b, a)]) - subida_ciudad)
    if not xs:
        return None
    x, y = np.array(xs, dtype=float), np.array(ys, dtype=float)
    hay = ~np.isnan(x)
    n = np.maximum(hay.sum(axis=0), 1)
    media = np.where(hay, x, 0).sum(axis=0) / n
    x = np.where(hay, x, media)             # lo que falta, a la media del entrenamiento
    desv = x.std(axis=0)
    desv[desv < 1e-12] = 1.0
    z = (x - media) / desv
    coef = np.linalg.solve(z.T @ z + ALFA * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return media, desv, coef, float(y.mean())


def estimar(s: Series, t: int, h: int) -> dict[str, dict[str, float]]:
    """Método → barrio → €/m² estimado en t + h. Solo usa datos hasta t."""
    s = s.hasta(t)
    out: dict[str, dict[str, float]] = {}
    bs = validos(s, t)
    out["A"] = {b: s.precio[(b, t)] for b in bs}
    rc = ritmo(s.ciudad, t)
    if rc is None:
        return out
    out["B"] = {b: s.precio[(b, t)] * np.exp(rc * h) for b in bs}
    out["C"] = {}
    for b in bs:
        rb = ritmo_barrio(s, b, t)
        dif = 0.5 * (rb - rc) if rb is not None else 0.0
        out["C"][b] = s.precio[(b, t)] * np.exp((rc + dif) * h)
    for nombre, retraso in (("D", 0), ("Dbis", 1)):
        m = entrenar(s, t, h, retraso)
        if m is None:
            continue
        media, desv, coef, b0 = m
        out[nombre] = {}
        for b in bs:
            x = np.array(variables(s, b, t - retraso))
            z = (np.where(np.isnan(x), media, x) - media) / desv
            out[nombre][b] = s.precio[(b, t)] * np.exp(rc * h + b0 + float(z @ coef))
    return out


# Medidas ------------------------------------------------------------------------

def parejas(est: dict[str, float], real: dict[str, float], base: dict[str, float]) -> float | None:
    """% de parejas en las que se acierta qué barrio sube más. None si el método no ordena."""
    sube_e = {b: np.log(est[b] / base[b]) for b in real}
    if max(sube_e.values()) - min(sube_e.values()) < 1e-9:
        return None
    ok = n = 0
    for a, b in combinations(real, 2):
        dr = np.log(real[a] / base[a]) - np.log(real[b] / base[b])
        de = sube_e[a] - sube_e[b]
        if abs(dr) < 1e-12 or abs(de) < 1e-12:
            continue
        n += 1
        ok += int(dr * de > 0)
    return 100 * ok / n if n else None


def probar(s: Series, h: int) -> dict:
    ultimo = max(s.ciudad)
    todas = {t: estimar(s, t, h) for t in range(min(s.ciudad), ultimo - h + 1)}
    comparables = [t for t, e in todas.items() if all(m in e for m in METODOS)]

    def reales(t: int) -> dict[str, float]:
        fin = set(validos(s, t + h))
        return {b: s.precio[(b, t + h)] for b in validos(s, t) if b in fin}

    def residuos(m: str, t: int) -> list[float]:
        """Errores del método en partidas anteriores cuyo resultado ya se conocía en t."""
        return [float(np.log(real / todas[a][m][b])) for a in todas if a + h <= t and m in todas[a]
                for b, real in reales(a).items()]

    out = {"horizonte": h, "partidas": comparables, "metodos": {}}
    for m in METODOS:
        por_año, cob = {}, []
        for t in comparables:
            real, est = reales(t), todas[t][m]
            base = {b: s.precio[(b, t)] for b in real}
            fila = {
                "barrios": len(real),
                "error_pct": round(100 * float(np.mean([abs(est[b] / real[b] - 1) for b in real])), 2),
                "parejas_pct": parejas(est, real, base),
            }
            if fila["parejas_pct"] is not None:
                fila["parejas_pct"] = round(fila["parejas_pct"], 1)
            res = residuos(m, t)
            if res:
                lo, hi = np.quantile(res, [0.1, 0.9])
                dentro = [lo <= np.log(real[b] / est[b]) <= hi for b in real]
                fila["cobertura_pct"] = round(100 * float(np.mean(dentro)), 1)
                fila["rango_pct"] = [round(100 * float(np.exp(q) - 1), 1) for q in (lo, hi)]
                cob.append(fila["cobertura_pct"])
            por_año[t] = fila
        pj = [f["parejas_pct"] for f in por_año.values() if f["parejas_pct"] is not None]
        out["metodos"][m] = {
            "error_pct": round(float(np.mean([f["error_pct"] for f in por_año.values()])), 2) if por_año else None,
            "parejas_pct": round(float(np.mean(pj)), 1) if pj else None,
            "años_parejas_sobre_50": sum(p > 50 for p in pj),
            "cobertura_pct": round(float(np.mean(cob)), 1) if cob else None,
            "años_cobertura": len(cob),
            "por_año": por_año,
        }
    out["criterios"] = veredicto(out)
    return out


def veredicto(r: dict) -> dict:
    """Los 5 criterios de docs/PROTOCOLO_PRUEBA.md. Se cumplen todos o no se da por bueno."""
    n, m = len(r["partidas"]), r["metodos"]
    if not n:
        return {"1_años": False, "resultado": "evidencia insuficiente"}
    d, bis = m["D"], m["Dbis"]
    mejor = min(m["A"]["error_pct"], m["B"]["error_pct"])
    c = {
        "1_años": n >= 5,
        "2_error": d["error_pct"] <= 0.9 * mejor,
        "3_parejas": (d["parejas_pct"] or 0) >= 60 and d["años_parejas_sobre_50"] >= 2 * n / 3,
        "4_cobertura": d["cobertura_pct"] is not None and 70 <= d["cobertura_pct"] <= 90,
        "5_control": (bis["parejas_pct"] or 0) > 55,
    }
    if not c["1_años"]:
        return {**c, "resultado": "evidencia insuficiente"}
    return {**c, "resultado": "se da por bueno" if all(c.values()) else "no se da por bueno"}


def probar_ciudad(ciudad: dict[int, float]) -> dict:
    """Error de A y B en la serie de una ciudad (para Sabadell no hay barrios)."""
    out = {}
    for h in HORIZONTES:
        e = {"A": [], "B": []}
        for t in range(min(ciudad), max(ciudad) - h + 1):
            corta = {a: v for a, v in ciudad.items() if a <= t}
            r = ritmo(corta, t)
            if r is None:
                continue
            real = ciudad[t + h]
            e["A"].append(abs(corta[t] / real - 1))
            e["B"].append(abs(corta[t] * np.exp(r * h) / real - 1))
        out[h] = {"partidas": len(e["A"]), **{k: round(100 * float(np.mean(v)), 2) for k, v in e.items() if v}}
    return out


# Lectura ------------------------------------------------------------------------

def leer(con) -> tuple[Series, dict[int, float]]:
    def serie(metric: str, donde: str) -> list:
        return con.run(
            "select coalesce(n.code, i.city_code), cast(extract(year from i.period_start) as int), i.value "
            "from indicators i left join neighbourhoods n on n.id = i.neighbourhood_id "
            f"where i.metric = :m and {donde} "
            # Solo años naturales: fuera los 'últimos 12 meses'.
            "and extract(month from i.period_start) = 1 and extract(month from i.period_end) = 12",
            m=metric)

    barri, ciutat = "n.city_code = 'bcn'", "i.city_code = '{}'"
    dic = lambda filas: {(b, a): float(v) for b, a, v in filas}
    un = lambda filas: {a: float(v) for _, a, v in filas}
    s = Series(
        precio=dic(serie("registradors_usat_eur_m2", barri)),
        ventas=dic(serie("registradors_usat_vendes", barri)),
        alquiler=dic(serie("incasol_lloguer_eur_m2", barri)),
        ciudad=un(serie("registradors_usat_eur_m2", ciutat.format("bcn"))),
        ciudad_ventas=un(serie("registradors_usat_vendes", ciutat.format("bcn"))),
    )
    return s, un(serie("registradors_usat_eur_m2", ciutat.format("sbd")))


def main() -> int:
    from db import connect

    con = connect()
    try:
        s, sbd = leer(con)
    finally:
        con.close()
    print(f"BCN: {len(s.barrios)} barrios, {min(s.ciudad)}-{max(s.ciudad)}; Sabadell: {min(sbd)}-{max(sbd)}")
    res = {"barcelona": [probar(s, h) for h in HORIZONTES], "sabadell": probar_ciudad(sbd)}
    for r in res["barcelona"]:
        print(f"\n== {r['horizonte']} año(s); partidas {r['partidas']}")
        for m, x in r["metodos"].items():
            print(f"  {m:5} error {x['error_pct']} %  parejas {x['parejas_pct']} % "
                  f"(>50 % en {x['años_parejas_sobre_50']})  cobertura {x['cobertura_pct']} % ({x['años_cobertura']} años)")
        print("  parejas D por año:", {t: f["parejas_pct"] for t, f in r["metodos"]["D"]["por_año"].items()})
        print("  error B/D por año:", {t: (r["metodos"]["B"]["por_año"][t]["error_pct"], f["error_pct"])
                                       for t, f in r["metodos"]["D"]["por_año"].items()})
        print("  ", r["criterios"])
    print("\nSabadell (solo ciudad):", res["sabadell"])
    SALIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=lambda o: o.item()), encoding="utf-8")
    print(f"Guardado en {SALIDA.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
