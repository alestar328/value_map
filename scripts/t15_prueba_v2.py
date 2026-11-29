"""T15 · Prueba del modelo v2 con datos pasados (docs/PROTOCOLO_V2.md).

Uso (desde WSL, después de t14_datos_v2.py):
    python scripts/t15_prueba_v2.py             # sin la reserva; guarda docs/resultados_v2.json
    python scripts/t15_prueba_v2.py --reserva   # UNA sola vez y solo en los plazos que pasen desarrollo

No cambies aquí los parámetros para mejorar el resultado: las reglas se fijaron antes.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from t13_prueba import HORIZONTES, MIN_VENTAS, parejas, ritmo

ROOT = Path(__file__).resolve().parent.parent
PANEL = ROOT / "data" / "interim" / "panel_v2.json"
PROTOCOLO = ROOT / "docs" / "PROTOCOLO_V2.md"
SALIDA = ROOT / "docs" / "resultados_v2.json"
PRIMERO = 2014                 # primer año de partida para aprender
INFLACION = 0.02
RHO = (0.67, 0.26, -0.10, -0.26, -0.28)
PESOS = (1.0, 0.5, 0.25)
CUANTILES = (0.1, 0.5, 0.9)
MIN_TRIM = 40
VENTANA = 40
BASE = ("A", "B", "As", "Ls", "Ns", "V2")
EXTRA = ("V2+G2", "V2+G2+G3")
GRUPOS = {"V2": 1, "V2+G2": 2, "V2+G2+G3": 3}


# Parte 1: España ------------------------------------------------------------------

def trimestre(s: str) -> int:
    a, q = s.split("-Q")
    return int(a) * 4 + int(q) - 1


def nacional(d: dict) -> dict:
    return {k: {trimestre(q): v for q, v in d[k].items()} for k in ("real", "confianza")}


def variables_n(nac: dict, q: int) -> list[float] | None:
    r, c = nac["real"], nac["confianza"]
    ventana = [r.get(i) for i in range(q - VENTANA + 1, q + 1)]
    if q not in c or any(v is None for v in ventana):
        return None
    return [float(np.log(r[q] / r[q - 4])), float(np.log(r[q] / np.mean(ventana))), c[q]]


def cuantil(x: np.ndarray, y: np.ndarray, tau: float) -> np.ndarray:
    """Regresión por cuantiles como problema lineal. `x` ya incluye el término fijo."""
    n, k = x.shape
    coste = np.r_[np.zeros(k), np.full(n, tau), np.full(n, 1 - tau)]
    r = linprog(coste, A_eq=np.hstack([x, np.eye(n), -np.eye(n)]), b_eq=y,
                bounds=[(None, None)] * k + [(0, None)] * (2 * n), method="highs")
    if not r.success:
        raise RuntimeError(r.message)
    return r.x[:k]


def pronostico_n(nac: dict, q: int, h: int) -> list[float] | None:
    """Subida real (log) a h trimestres: cuantiles 10, 50 y 90. Solo usa datos hasta q."""
    nac = {k: {i: v for i, v in d.items() if i <= q} for k, d in nac.items()}
    ahora = variables_n(nac, q)
    pares = [(v, np.log(nac["real"][i + h] / nac["real"][i])) for i in sorted(nac["real"])
             if i + h <= q and i + h in nac["real"] and (v := variables_n(nac, i)) is not None]
    if ahora is None or len(pares) < MIN_TRIM:
        return None
    x, y = np.array([p[0] for p in pares]), np.array([p[1] for p in pares])
    media, desv = x.mean(axis=0), x.std(axis=0)
    desv[desv < 1e-12] = 1.0
    fila = np.r_[1.0, (np.array(ahora) - media) / desv]
    matriz = np.column_stack([np.ones(len(x)), (x - media) / desv])
    return sorted(float(fila @ cuantil(matriz, y, t)) for t in CUANTILES)


def probar_n(nac: dict, h: int) -> dict:
    r = nac["real"]
    filas = []
    for q in sorted(r):
        if q + h not in r or (p := pronostico_n(nac, q, h)) is None:
            continue
        conocidas = [np.log(r[i + h] / r[i]) for i in r if i + h <= q and i + h in r]
        real = np.log(r[q + h] / r[q])
        filas.append({"q": q, "N": abs(p[1] - real), "dentro": p[0] <= real <= p[2],
                      "sin_cambio": abs(real), "ritmo": abs(np.log(r[q] / r[q - 12]) * h / 12 - real),
                      "media": abs(np.mean(conocidas) - real)})
    if not filas:
        return {"horizonte": h, "trimestres": 0, "resultado": "evidencia insuficiente"}
    err = {m: 100 * float(np.mean([f[m] for f in filas])) for m in ("N", "sin_cambio", "ritmo", "media")}
    rival = min(("sin_cambio", "ritmo", "media"), key=err.get)
    tramos = []
    for idx in np.array_split(np.arange(len(filas)), 3):
        if len(idx):
            tramos.append(tuple(100 * float(np.mean([filas[i][m] for i in idx])) for m in ("N", rival)))
    cob = 100 * float(np.mean([f["dentro"] for f in filas]))
    sin_solape = (len(filas) - 1) // h + 1
    c = {"a_periodos": sin_solape >= 5 and h < 20,   # a 5 años, excluido de antemano
         "b_error": err["N"] <= 0.9 * err[rival],
         "c_tramos": sum(n < o for n, o in tramos) >= 2,
         "d_cobertura": 70 <= cob <= 90}

    def fecha(q: int) -> str:
        return f"{q // 4}-T{q % 4 + 1}"

    return {"horizonte": h, "trimestres": len(filas), "desde": fecha(filas[0]["q"]), "hasta": fecha(filas[-1]["q"]),
            "periodos_sin_solape": sin_solape, "error": err, "rival": rival,
            "tramos_N_vs_rival": tramos, "cobertura_pct": cob,
            "criterios": c, "resultado": resultado(c, "a_periodos")}


def resultado(c: dict, suficiente: str) -> str:
    if not c[suficiente]:
        return "evidencia insuficiente"
    return "se da por bueno" if all(c.values()) else "no se da por bueno"


# Parte 2: zonas ---------------------------------------------------------------------

def es_reserva(ine: str) -> bool:
    return hashlib.sha256(ine.encode()).digest()[0] % 2 == 1


def preparar(zonas: dict) -> dict:
    """Los años pasan de texto (JSON) a número."""
    return {z: {c: {int(a): v for a, v in s.items()} for c, s in d.items() if isinstance(s, dict)}
            for z, d in zonas.items()}


def hasta(zonas: dict, t: int) -> dict:
    """Copia con lo que se sabía al cerrar el año t."""
    return {z: {c: {a: v for a, v in s.items() if a <= t} for c, s in d.items()} for z, d in zonas.items()}


def cadena(zonas: dict) -> dict[int, float]:
    """Referencia municipal: subidas anuales encadenadas, ponderadas por el menor nº de ventas."""
    años = sorted({a for z in zonas.values() for a in z.get("eur_m2", {})})
    ref = {años[0]: 1.0}
    for a in años[1:]:
        num = den = 0.0
        for z in zonas.values():
            p, v = z.get("eur_m2", {}), z.get("vendes", {})
            if a in p and a - 1 in p:
                w = min(v.get(a, 0), v.get(a - 1, 0))
                num += w * np.log(p[a] / p[a - 1])
                den += w
        if not den:
            break
        ref[a] = ref[a - 1] * float(np.exp(num / den))
    return ref


def validos(zonas: dict, t: int) -> list[str]:
    return sorted(z for z, d in zonas.items()
                  if t in d.get("eur_m2", {}) and d.get("vendes", {}).get(t, 0) >= MIN_VENTAS)


def suave(z: dict, ref: dict[int, float], t: int) -> float:
    """ln(precio / referencia) suavizado con las ventas de t, t-1 y t-2. nan si falta el de t."""
    p, v = z.get("eur_m2", {}), z.get("vendes", {})
    if t not in p or t not in ref:
        return float("nan")
    num = den = 0.0
    for k, peso in enumerate(PESOS):
        a = t - k
        if a in p and a in ref:
            w = peso * v.get(a, 0)
            num += w * np.log(p[a] / ref[a])
            den += w
    return float(num / den) if den else float("nan")


def variables(z: dict, ref: dict[int, float], t: int, grupos: int) -> list[float]:
    nan = float("nan")

    def vs_media(campo: str) -> float:
        s = z.get(campo, {})
        vals = [v for a, v in s.items() if a <= t and v > 0]
        return float(np.log(s[t] / np.mean(vals))) if s.get(t, 0) > 0 and vals else nan

    k = min(3, t - min(ref))
    actual = suave(z, ref, t)
    renta, precio = z.get("renta", {}).get(t), z.get("eur", {}).get(t)
    x = [actual,
         (actual - suave(z, ref, t - k)) / k if k >= 1 else nan,
         vs_media("vendes"),
         float(np.log(12 * renta / precio)) if renta and precio else nan,
         vs_media("m2")]
    if grupos >= 2:
        pob = z.get("pob", {})
        x += [z.get("peq", {}).get(t, nan), z.get("nuevo", {}).get(t, nan),
              float(np.log(pob[t] / pob[t - 3]) / 3) if pob.get(t) and pob.get(t - 3) else nan]
    if grupos >= 3:
        censos = [a for a in z.get("sin_act", {}) if a < t]
        x.append(z["sin_act"][max(censos)] if censos else nan)
    return x


def medias(x: np.ndarray) -> np.ndarray:
    """Media por columna sin contar lo que falta (0 si falta todo)."""
    hay = ~np.isnan(x)
    return np.where(hay, x, 0).sum(axis=0) / np.maximum(hay.sum(axis=0), 1)


def centrar(x: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Resta la media; lo que falta se queda en la media (0)."""
    return np.where(np.isnan(x), 0.0, x - m)


def entrenar(zonas: dict, ref: dict[int, float], t: int, h: int, grupos: int):
    """Ridge sin término fijo con pares (s, s + h), PRIMERO <= s y s + h <= t. `zonas` llega cortado en t."""
    xs, ys = [], []
    for s in range(PRIMERO, t - h + 1):
        if s not in ref or s + h not in ref:
            continue
        antes, ref_s = hasta(zonas, s), {a: v for a, v in ref.items() if a <= s}
        fin = set(validos(zonas, s + h))
        zs = [z for z in validos(antes, s) if z in fin]
        if not zs:
            continue
        x = np.array([variables(antes[z], ref_s, s, grupos) for z in zs], dtype=float)
        y = np.array([np.log(zonas[z]["eur_m2"][s + h] / ref[s + h]) - suave(antes[z], ref_s, s) for z in zs])
        xs.append(centrar(x, medias(x)))
        ys.append(y - y.mean())
    if not xs:
        return None
    x, y = np.vstack(xs), np.concatenate(ys)
    desv = x.std(axis=0)
    desv[desv < 1e-12] = 1.0
    z = x / desv
    return desv, np.linalg.solve(z.T @ z + len(z) * np.eye(z.shape[1]), z.T @ y)


def estimar(aprende: dict, ref_fija: dict | None, nac: dict, t: int, h: int, metodos,
            objetivo: dict | None = None) -> dict[str, dict[str, float]]:
    """Método → zona → €/m² estimado en t + h. Solo usa datos hasta t.

    Siempre aprende de `aprende`; si se pasa `objetivo` (la reserva), estima esas zonas."""
    aprende = hasta(aprende, t)
    objetivo = aprende if objetivo is None else hasta(objetivo, t)
    ref = {a: v for a, v in ref_fija.items() if a <= t} if ref_fija else cadena(aprende)
    zs = validos(objetivo, t)
    rc = ritmo(ref, t)
    n = pronostico_n(nac, t * 4 + 3, 4 * h)
    out = {"A": {z: objetivo[z]["eur_m2"][t] for z in zs}}
    if rc is None or n is None:
        return out
    s0 = {z: float(ref[t] * np.exp(suave(objetivo[z], ref, t))) for z in zs}
    ultima = np.log(ref[t] / ref[t - 1])
    inercia = sum(INFLACION + RHO[k] * (ultima - INFLACION) for k in range(h))
    out["B"] = {z: float(p * np.exp(rc * h)) for z, p in out["A"].items()}
    out["As"] = s0
    out["Ls"] = {z: float(p * np.exp(inercia)) for z, p in s0.items()}
    out["Ns"] = {z: float(p * np.exp(n[1] + INFLACION * h)) for z, p in s0.items()}
    centro = validos(aprende, t)
    for m in metodos:
        if m not in GRUPOS or (modelo := entrenar(aprende, ref, t, h, GRUPOS[m])) is None:
            continue
        desv, coef = modelo
        mu = medias(np.array([variables(aprende[z], ref, t, GRUPOS[m]) for z in centro], dtype=float))
        x = np.array([variables(objetivo[z], ref, t, GRUPOS[m]) for z in zs], dtype=float)
        ajuste = (centrar(x, mu) / desv) @ coef
        out[m] = {z: out["Ns"][z] * float(np.exp(a)) for z, a in zip(zs, ajuste)}
    return out


def probar(aprende: dict, ref: dict | None, nac: dict, h: int, metodos, objetivo: dict | None = None) -> dict:
    ultimo = max(a for z in aprende.values() for a in z.get("eur_m2", {}))
    años = range(PRIMERO, ultimo - h + 1)
    propias = {t: estimar(aprende, ref, nac, t, h, metodos) for t in años}
    zonas = aprende if objetivo is None else objetivo
    ests = propias if objetivo is None else {t: estimar(aprende, ref, nac, t, h, metodos, objetivo) for t in años}
    comparables = [t for t in años if all(m in ests[t] for m in metodos)]

    def reales(d: dict, t: int) -> dict[str, float]:
        fin = set(validos(d, t + h))
        return {z: d[z]["eur_m2"][t + h] for z in validos(d, t) if z in fin}

    out = {"horizonte": h, "partidas": comparables, "metodos": {}}
    for m in metodos:
        por_año = {}
        for t in comparables:
            real, est = reales(zonas, t), ests[t][m]
            if len(real) < 2:
                raise ValueError(f"{t}: no hay zonas suficientes")
            f = {"zonas": len(real),
                 "error_pct": 100 * float(np.mean([abs(est[z] / r - 1) for z, r in real.items()])),
                 "parejas_pct": parejas(est, real, {z: zonas[z]["eur_m2"][t] for z in real})}
            # Rango del 80 %: errores de desarrollo cuyo resultado ya se conocía en t.
            res = [float(np.log(r / propias[a][m][z])) for a in años if a + h <= t and m in propias[a]
                   for z, r in reales(aprende, a).items()]
            if res:
                lo, hi = np.quantile(res, [0.1, 0.9])
                f["cobertura_pct"] = 100 * float(np.mean([lo <= np.log(r / est[z]) <= hi for z, r in real.items()]))
            por_año[t] = f

        def media(campo: str, filas=por_año) -> float | None:
            v = [f[campo] for f in filas.values() if f.get(campo) is not None]
            return float(np.mean(v)) if v else None

        out["metodos"][m] = {
            **{c: media(c) for c in ("error_pct", "parejas_pct", "cobertura_pct")},
            "años_parejas_sobre_50": sum((f["parejas_pct"] or 0) > 50 for f in por_año.values()),
            "años_cobertura": sum("cobertura_pct" in f for f in por_año.values()), "por_año": por_año}
    out["criterios"] = veredicto(out)
    return out


def veredicto(r: dict) -> dict:
    """Los 4 criterios de V2. Se comparan sin redondear."""
    n, m = len(r["partidas"]), r["metodos"]
    if not n:
        return {"1_años": False, "resultado": "evidencia insuficiente"}
    v = m["V2"]
    rival = min(m[x]["error_pct"] for x in ("A", "B", "As"))
    pj = v["parejas_pct"] or 0
    c = {"1_años": n >= 5,
         "2_error": v["error_pct"] <= 0.9 * rival,
         "3_parejas": pj >= 60 and v["años_parejas_sobre_50"] >= 2 * n / 3
                      and pj >= (m["As"]["parejas_pct"] or 0) + 5,
         "4_cobertura": v["cobertura_pct"] is not None and 70 <= v["cobertura_pct"] <= 90}
    return {**c, "resultado": resultado(c, "1_años")}


# Salida -----------------------------------------------------------------------------

def redondear(o):
    if isinstance(o, dict):
        return {str(k): redondear(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [redondear(v) for v in o]
    if isinstance(o, np.generic):
        o = o.item()
    return round(o, 2) if isinstance(o, float) else o


def mostrar(titulo: str, r: dict) -> None:
    def num(v) -> str:
        return "    –" if v is None else f"{v:5.1f}"

    print(f"\n== {titulo}, {r['horizonte']} año(s); partidas {r['partidas']}")
    for m, x in r["metodos"].items():
        print(f"  {m:9} error {num(x['error_pct'])} %  parejas {num(x['parejas_pct'])} % "
              f"(>50 % en {x['años_parejas_sobre_50']})  cobertura {num(x['cobertura_pct'])} % ({x['años_cobertura']} años)")
    for m in ("A", "B", "As", "V2"):
        print(f"  error {m} por año:", {t: round(f["error_pct"], 1) for t, f in r["metodos"][m]["por_año"].items()})
    print("  ", r["criterios"])


def main() -> int:
    abrir = "--reserva" in sys.argv[1:]
    anterior = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    if "reserva" in anterior:
        print("La reserva ya se abrió: los resultados son definitivos y no se repite la prueba.")
        return 1
    d = json.loads(PANEL.read_text(encoding="utf-8"))
    nac = nacional(d["nacional"])
    bcn = preparar(d["bcn"]["zonas"])
    ref_bcn = {int(a): v for a, v in d["bcn"]["ref"].items()}
    todos = d["mun"]["zonas"]
    dev = preparar({k: z for k, z in todos.items() if not es_reserva(k)})
    print(f"Desarrollo: {len(dev)} municipios; reserva: {len(todos) - len(dev)}")

    res = {"protocolo_sha256": hashlib.sha256(PROTOCOLO.read_bytes()).hexdigest(),
           "panel_sha256": hashlib.sha256(PANEL.read_bytes()).hexdigest(),
           "espana": [probar_n(nac, 4 * h) for h in HORIZONTES],
           "desarrollo": [probar(dev, None, nac, h, BASE) for h in HORIZONTES],
           "barcelona_exploratorio": [probar(bcn, ref_bcn, nac, h, BASE + EXTRA) for h in HORIZONTES]}
    for r in res["espana"]:
        print("\n== España:", redondear(r))
    for clave in ("desarrollo", "barcelona_exploratorio"):
        for r in res[clave]:
            mostrar(clave, r)

    pasan = [r["horizonte"] for r in res["desarrollo"] if r["criterios"]["resultado"] == "se da por bueno"]
    print("\nPlazos que pasan desarrollo:", pasan or "ninguno: la reserva sigue cerrada")
    if abrir and pasan:
        reserva = preparar({k: z for k, z in todos.items() if es_reserva(k)})
        res["reserva"] = [probar(dev, None, nac, h, BASE, reserva) for h in pasan]
        for r in res["reserva"]:
            mostrar("RESERVA", r)
    SALIDA.write_text(json.dumps(redondear(res), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado en {SALIDA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
