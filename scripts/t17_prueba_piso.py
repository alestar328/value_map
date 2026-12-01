"""T17 · Prueba con pisos concretos (2018) y evolución de los precios medios (2013-2025).

Uso (desde WSL):
    python scripts/t17_prueba_piso.py     # guarda docs/resultados_piso.json; no usa la BD

Las reglas están en docs/PROTOCOLO_PISO.md, escrito antes de descargar los datos. No cambies
aquí los parámetros para mejorar el resultado. Necesita data/raw/idealista18/Barcelona_Sale.rda.
Los casos para el PDF se guardan en data/interim/ (fuera de git).
"""

import json
import re
from pathlib import Path

import h3
import numpy as np
from shapely import STRtree, points
from shapely.geometry import shape

from leer_rda import leer_tabla

ROOT = Path(__file__).resolve().parent.parent
RDA = ROOT / "data/raw/idealista18/Barcelona_Sale.rda"
WEB = ROOT / "web/public/data"
SALIDA = ROOT / "docs/resultados_piso.json"
CASOS = ROOT / "data/interim/t17_casos.json"
Z80 = 1.2816
SIGMA = 0.136  # tesis: rango que tenía el comparador cuando se hizo la prueba (B y C)
MIN_APRENDER, MIN_PRUEBA = 30, 20
PEN_BARRIO, PEN_RESTO = 10.0, 1.0
ZONA = ("s_ruido", "s_trafico", "s_servicios")
METODOS = ("A", "B", "C", "D", "E")


# --- Datos ---------------------------------------------------------------------------

def leer_tesis(texto=None):
    """Coeficientes y pesos del comparador (web/src/comparador.js): {campo: {id: (coef, peso)}}."""
    js = texto or (ROOT / "web/src/comparador.js").read_text(encoding="utf-8")
    num = lambda k: float(re.search(rf"\b{k}: (-?[\d.]+)", js).group(1))
    opciones = {}
    for campo in ("ascensor", "planta", "estado", "edad"):
        bloque = re.search(rf"\b{campo}: \{{ texto: .*?valores: \[(.*?)\]", js, re.S).group(1)
        filas = re.findall(r'id: "(\w+)".*?coef: (-?[\d.]+), peso: ([\d.]+)', bloque)
        opciones[campo] = {i: (float(c), float(p)) for i, c, p in filas}
    return {"superficie": num("superficie"), "opciones": opciones}


def tramo_edad(años):
    for limite, nombre in ((50, "50"), (30, "31"), (20, "21"), (10, "11"), (5, "6")):
        if años > limite:
            return nombre
    return "1"


def planta(x):
    if np.isnan(x):
        return ""
    return "baja" if x <= 0 else {1: "primera", 2: "segunda"}.get(int(x), "alta")


def barrio_de(lon, lat, rasgos):
    """Id del barrio de cada punto, o None."""
    arbol = STRtree([shape(f["geometry"]) for f in rasgos])
    salida = [None] * len(lon)
    for p, g in arbol.query(points(lon, lat), predicate="intersects").T:
        salida[p] = salida[p] or str(rasgos[g]["properties"]["id"])
    return np.array(salida, dtype=object)


def preparar(t, rasgos, hexagonos):
    """Filtra y separa según el protocolo. Devuelve (aprender, prueba, recuentos)."""
    precio, m2 = t["PRICE"], t["CONSTRUCTEDAREA"]
    barrio = barrio_de(t["LONGITUDE"], t["LATITUDE"], rasgos)
    filtros = {
        "no_obra_nueva": t["BUILTTYPEID_1"] != 1,
        "limites": (precio >= 20000) & (precio <= 5e6) & (m2 >= 15) & (m2 <= 500),
        "barrio": np.array([b is not None for b in barrio]),
    }
    recuentos = {"registros": len(m2), "pisos": len(set(t["ASSETID"]))}
    ok = np.ones(len(m2), bool)
    for nombre, f in filtros.items():
        ok &= f
        recuentos[f"tras_{nombre}"] = int(ok.sum())
    antes = {a for a, p in zip(t["ASSETID"], t["PERIOD"]) if p < 201812}
    ultimo, nuevos = {}, {}
    for i in np.flatnonzero(ok):
        a, p = t["ASSETID"][i], t["PERIOD"][i]
        if p < 201812:
            if a not in ultimo or p >= t["PERIOD"][ultimo[a]]:
                ultimo[a] = i
        elif a not in antes:
            nuevos[a] = i
    estado = np.where(t["BUILTTYPEID_2"] == 1, "malo", np.where(t["BUILTTYPEID_3"] == 1, "bueno", ""))

    def filas(idx):
        idx = np.array(sorted(idx))
        zona = [hexagonos.get(h3.latlng_to_cell(t["LATITUDE"][i], t["LONGITUDE"][i], 9), {}) for i in idx]
        return {
            "precio": precio[idx], "m2": m2[idx], "barrio": barrio[idx],
            "ascensor": np.array(["si" if x == 1 else "no" for x in t["HASLIFT"][idx]]),
            "planta": np.array([planta(x) for x in t["FLOORCLEAN"][idx]]),
            "estado": estado[idx],
            "edad": np.array([tramo_edad(2018 - x) for x in t["CADCONSTRUCTIONYEAR"][idx]]),
            "zona": np.array([[z.get(k) if z.get(k) is not None else np.nan for k in ZONA] for z in zona], float),
        }

    aprender, prueba = filas(ultimo.values()), filas(nuevos.values())
    ids, n = np.unique(aprender["barrio"].astype(str), return_counts=True)
    validos = set(ids[n >= MIN_APRENDER])
    aprender, prueba = (cortar(x, np.array([b in validos for b in x["barrio"]])) for x in (aprender, prueba))
    recuentos |= {"aprender": len(aprender["m2"]), "prueba": len(prueba["m2"]), "barrios": len(validos)}
    return aprender, prueba, recuentos


def cortar(x, mascara):
    return {k: v[mascara] for k, v in x.items()}


# --- Métodos: todos estiman ln(€/m²) -------------------------------------------------

def efecto_tesis(x, m2_medio, tesis):
    """Los mismos ajustes que ajustes() del comparador, en logaritmo."""
    tam = lambda s: np.log(s / (1 + s))
    log = tesis["superficie"] * (tam(x["m2"]) - tam(m2_medio))
    for campo, op in tesis["opciones"].items():
        c, p = np.array(list(op.values())).T
        media = (c * p).sum() / p.sum()
        log = log + np.array([op[v][0] - media if v in op else 0.0 for v in x[campo]])
    return log


def por_barrio(x, valores):
    b = x["barrio"].astype(str)
    return {k: float(valores[b == k].mean()) for k in np.unique(b)}


def matriz(x, con_zona):
    """Características, con las dos columnas de tamaño al principio y la zona al final."""
    ln = np.log(x["m2"])
    col = [ln, ln**2, x["ascensor"] == "si", (x["ascensor"] == "si") & (x["planta"] == "alta")]
    col += [x["planta"] == v for v in ("", "primera", "segunda", "alta")]
    col += [x["estado"] == v for v in ("", "malo")]
    col += [x["edad"] == v for v in ("31", "21", "11", "6", "1")]
    if con_zona:
        col += list(x["zona"].T)
    return np.column_stack(col).astype(float)


def ajustar(x, con_zona=False):
    """Ridge con penalización distinta para barrios y resto. Devuelve la función que estima."""
    barrios = np.unique(x["barrio"].astype(str))
    X = matriz(x, con_zona)
    numericas = [0, 1] + (list(range(X.shape[1] - len(ZONA), X.shape[1])) if con_zona else [])
    medias, desv = np.zeros(X.shape[1]), np.ones(X.shape[1])
    medias[numericas] = np.nanmean(X[:, numericas], axis=0)
    desv[numericas] = np.nanstd(X[:, numericas], axis=0)

    def diseño(y):
        Z = matriz(y, con_zona)
        Z = (np.where(np.isnan(Z), medias, Z) - medias) / desv
        D = (y["barrio"].astype(str)[:, None] == barrios[None, :]).astype(float)
        return np.hstack([np.ones((len(Z), 1)), D, Z])

    M = diseño(x)
    pen = np.r_[0.0, np.full(len(barrios), PEN_BARRIO), np.full(X.shape[1], PEN_RESTO)]
    beta = np.linalg.solve(M.T @ M + np.diag(pen), M.T @ np.log(x["precio"] / x["m2"]))
    return lambda y: diseño(y) @ beta


def estimar_c(aprender, x, tesis):
    """Value Map actual: media del barrio y ajustes de la tesis (ln €/m²)."""
    media = por_barrio(aprender, aprender["precio"] / aprender["m2"])
    m2_medio = por_barrio(aprender, aprender["m2"])
    de = lambda d: np.array([d[b] for b in x["barrio"].astype(str)])
    return np.log(de(media)) + efecto_tesis(x, de(m2_medio), tesis)


def rango_comparador(aprender, prueba, tesis, rango_d, ln_registradores):
    """Rango del comparador (fórmula C). Regla en «Cambios» del protocolo."""
    real = np.log(prueba["precio"] / prueba["m2"])
    c = estimar_c(aprender, prueba, tesis)
    cubre = lambda est, q, y=real: round(float(((y >= est + q[0]) & (y <= est + q[1])).mean()) * 100, 2)
    parte = np.random.default_rng(0).permutation(len(aprender["m2"])) % 5
    e = np.log(aprender["precio"] / aprender["m2"])
    for k in range(5):
        e[parte == k] -= estimar_c(cortar(aprender, parte != k), cortar(aprender, parte == k), tesis)
    rango_c = tuple(np.percentile(e, [10, 90]))
    usa_d = 75 <= cubre(c, rango_d) <= 85
    elegido = rango_d if usa_d else rango_c
    hay = ~np.isnan(ln_registradores)
    return {
        "rango_D_log": [round(float(v), 4) for v in rango_d], "cobertura_rango_D_con_C": cubre(c, rango_d),
        "rango_C_log": [round(float(v), 4) for v in rango_c], "cobertura_rango_C_con_C": cubre(c, rango_c),
        "elegido": "D" if usa_d else "C",
        "cobertura_elegido_con_registradores_2018": cubre(ln_registradores[hay], elegido, real[hay]),
    }


def errores_validacion(x, con_zona):
    parte = np.random.default_rng(0).permutation(len(x["m2"])) % 5
    real = np.log(x["precio"] / x["m2"])
    e = np.empty(len(real))
    for k in range(5):
        e[parte == k] = real[parte == k] - ajustar(cortar(x, parte != k), con_zona)(cortar(x, parte == k))
    return e


def estimar(aprender, prueba, tesis):
    """{método: (ln €/m² estimado, (límite bajo, límite alto) en logaritmo o None)}."""
    unit = aprender["precio"] / aprender["m2"]
    media, m2_medio = por_barrio(aprender, unit), por_barrio(aprender, aprender["m2"])
    de = lambda d, x: np.array([d[b] for b in x["barrio"].astype(str)])
    nivel = por_barrio(aprender, np.log(unit) - efecto_tesis(aprender, de(m2_medio, aprender), tesis))
    efecto = efecto_tesis(prueba, de(m2_medio, prueba), tesis)
    a = np.log(de(media, prueba))
    rango = (-Z80 * SIGMA, Z80 * SIGMA)
    out = {"A": (a, None), "B": (de(nivel, prueba) + efecto, rango), "C": (a + efecto, rango)}
    for nombre, con_zona in (("D", False), ("E", True)):
        q = np.percentile(errores_validacion(aprender, con_zona), [10, 90])
        out[nombre] = (ajustar(aprender, con_zona)(prueba), tuple(q))
    return out, efecto


# --- Medidas y criterios -------------------------------------------------------------

def medir(ln_real, est, rango):
    r = np.exp(est - ln_real) - 1
    e = np.abs(r)
    m = {"error_medio": e.mean(), "error_mediano": np.median(e), "hasta_10": (e <= 0.1).mean(),
         "hasta_20": (e <= 0.2).mean(), "sesgo": np.median(r)}
    if rango:
        m["cobertura"] = ((ln_real >= est + rango[0]) & (ln_real <= est + rango[1])).mean()
    return {k: round(float(v) * 100, 2) for k, v in m.items()}


def intervalo(dif, barrio, n=1000):
    """IC del 95 % de la diferencia media de error (en puntos), remuestreando barrios enteros."""
    b = barrio.astype(str)
    suma = np.array([[dif[b == k].sum(), (b == k).sum()] for k in np.unique(b)])
    rng = np.random.default_rng(0)
    medias = []
    for _ in range(n):
        s, c = suma[rng.integers(0, len(suma), len(suma))].sum(axis=0)
        medias.append(s / c)
    return [round(float(v) * 100, 2) for v in np.percentile(medias, [2.5, 97.5])]


def decidir(medidas, ic, proporcion):
    otros = min(medidas[m]["error_medio"] for m in "ABC")
    c = {
        "error_5pct_menor": medidas["D"]["error_medio"] <= 0.95 * otros,
        "intervalo_bajo_0": ic[1] < 0,
        "gana_2_de_3_barrios": proporcion >= 2 / 3,
        "cobertura_75_85": 75 <= medidas["D"]["cobertura"] <= 85,
    }
    return {**c, "cumple_todo": all(c.values())}


def prueba_pisos(tabla, rasgos, hexagonos, precios, tesis):
    aprender, prueba, recuentos = preparar(tabla, rasgos, hexagonos)
    est, efecto = estimar(aprender, prueba, tesis)
    real = np.log(prueba["precio"] / prueba["m2"])
    medidas = {m: medir(real, *est[m]) for m in METODOS}
    err = {m: np.abs(np.exp(est[m][0] - real) - 1) for m in METODOS}
    ic_c, ic_e = intervalo(err["D"] - err["C"], prueba["barrio"]), intervalo(err["E"] - err["D"], prueba["barrio"])
    b = prueba["barrio"].astype(str)
    grandes = [k for k in np.unique(b) if (b == k).sum() >= MIN_PRUEBA]
    gana = float(np.mean([err["D"][b == k].mean() < err["C"][b == k].mean() for k in grandes]))

    # Secundario: el comparador tal cual, con el precio de los Registradores de 2018.
    reg = np.array([precios["barrios"].get(k, {}).get("serie", {}).get("2018", np.nan) for k in b], float)
    hay = ~np.isnan(reg)
    rango = est["C"][1]
    secundario = {"pisos": int(hay.sum()), **medir(real[hay], np.log(reg[hay]) + efecto[hay], rango)}

    e, d = medidas["E"]["error_medio"], medidas["D"]["error_medio"]
    resultado = {
        "recuentos": recuentos, "medidas": medidas,
        "D_menos_C_ic95_puntos": ic_c, "barrios_comparados": len(grandes), "D_gana_a_C_en_barrios_pct": round(gana * 100, 1),
        "criterios_D": decidir(medidas, ic_c, gana),
        "zona": {"E_menos_D_ic95_puntos": ic_e, "aporta": bool(e <= 0.98 * d and ic_e[1] < 0)},
        "comparador_con_registradores_2018": secundario,
        "rango_comparador": rango_comparador(aprender, prueba, tesis, est["D"][1], np.log(reg) + efecto),
    }
    nombres = {str(f["properties"]["id"]): f["properties"]["barrio"] for f in rasgos}
    elegidos = np.random.default_rng(2018).choice(len(real), 5, replace=False)
    casos = [{"barrio": nombres[b[i]], **{k: str(prueba[k][i]) for k in ("ascensor", "planta", "estado", "edad")},
              "m2": int(prueba["m2"][i]), "pedido": float(prueba["precio"][i]),
              **{m: float(np.exp(est[m][0][i]) * prueba["m2"][i]) for m in METODOS}} for i in elegidos]
    return resultado, casos


# --- Evolución -----------------------------------------------------------------------

def estimar_evolucion(barrio, ciudad, t, h):
    """(sin cambio, como la ciudad, Value Map). Solo usa datos hasta t."""
    g = (ciudad[t] / ciudad[t - 3]) ** (1 / 3) - 1
    relacion = np.mean([barrio[a] / ciudad[a] for a in (t, t - 1, t - 2)])
    return barrio[t], barrio[t] * (1 + g) ** h, ciudad[t] * relacion * (1 + g / 2) ** h


def prueba_evolucion(precios, nombres):
    serie = lambda x: {int(a): v for a, v in x["serie"].items()}
    ciudad = serie(precios["ciudades"]["bcn"])
    barrios = {k: serie(v) for k, v in precios["barrios"].items() if v["ciudad"] == "bcn"}
    out = {}
    for h, partidas in ((1, range(2016, 2025)), (3, range(2018, 2023))):
        años = {}
        for t in partidas:
            e = [[abs(p / s[t + h] - 1) for p in estimar_evolucion(s, ciudad, t, h)]
                 for s in barrios.values() if all(a in s for a in (t, t - 1, t - 2, t + h))]
            años[t] = {"barrios": len(e), "errores": [round(float(v) * 100, 2) for v in np.mean(e, axis=0)]}
        E = np.array([a["errores"] for a in años.values()])
        m, mejor = E.mean(axis=0), int(np.argmin(E.mean(axis=0)[:2]))
        gana = float((E[:, 2] < E[:, mejor]).mean())
        out[f"{h}_años"] = {
            "error_medio": dict(zip(("sin_cambio", "ciudad", "value_map"), (round(float(v), 2) for v in m))),
            "gana_al_mejor_sencillo_en_años_pct": round(gana * 100, 1),
            "prometedora": bool(m[2] <= 0.9 * m[mejor] and gana >= 2 / 3), "por_año": años,
        }
    completos = sorted((s[2018], k) for k, s in barrios.items() if all(a in s for a in range(2013, 2026)))
    casos = []
    for puesto, pos in (("más barato", 0), ("mediano", len(completos) // 2), ("más caro", -1)):
        s = barrios[completos[pos][1]]
        casos.append({"puesto": puesto, "barrio": nombres[completos[pos][1]],
                      "serie": {a: s[a] * 70 for a in range(2013, 2026)},
                      "para_2025_desde_2022": [float(p) * 70 for p in estimar_evolucion(s, ciudad, 2022, 3)]})
    return out, casos


def main():
    leer = lambda f: json.loads((WEB / f).read_text(encoding="utf-8"))
    periodo = leer("periodos.json")[0]
    rasgos = [f for f in leer(f"{periodo}/barrios.geojson")["features"] if f["properties"]["ciudad"] == "bcn"]
    hexagonos = {f["properties"]["id"]: f["properties"] for f in leer(f"{periodo}/hexagonos.geojson")["features"]}
    precios = leer("comparador.json")
    nombres = {str(f["properties"]["id"]): f["properties"]["barrio"] for f in rasgos}

    pisos, casos = prueba_pisos(leer_tabla(RDA)[1], rasgos, hexagonos, precios, leer_tesis())
    evolucion, casos_evol = prueba_evolucion(precios, nombres)
    SALIDA.write_text(json.dumps({
        "aviso": "Contiene información de idealista18, disponible bajo la Open Database License (ODbL). "
                 "Precios pedidos en 2018, no ventas. La evolución es exploratoria: no valida la fórmula.",
        "pisos": pisos, "evolucion": evolucion,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    CASOS.parent.mkdir(parents=True, exist_ok=True)
    CASOS.write_text(json.dumps({"pisos": casos, "evolucion": casos_evol}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(SALIDA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
