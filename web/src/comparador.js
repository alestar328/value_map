// Cálculos del comparador de pisos. Fuentes y límites: docs/INDICE_PROPIO.md.
// - Precios reales por barrio: Registradores (public/data/comparador.json, T16).
// - Notas por barrio: las mismas que el mapa (barrios.geojson, T9).
// - Ajustes por características: tesis de J. M. Raya (Universitat de Barcelona).
// Nada de esto es una predicción: ningún modelo ha pasado todavía la prueba.

export const PLAZOS = [1, 3, 5];
export const CIUDADES = { bcn: "Barcelona", sbd: "Sabadell" };
export const LIMITES = { precio: [20000, 5000000], m2: [15, 500] };
export const MIN_PERIODOS = 5;
/**
 * Rango de la estimación, en logaritmo: de −22 % a +29 %. Sale de los errores de la fórmula D
 * de T17 con anuncios de idealista18 (ODbL; Barcelona, 2018). Con la fórmula del comparador y
 * los precios de los Registradores de 2018, incluyó el 75,5 % de 15.973 precios pedidos. No se
 * ha comprobado con ventas ni con precios de hoy. Ver docs/RESULTADOS_PISO.md.
 */
export const RANGO = { bajo: -0.2426, alto: 0.2531, anuncios: 15973, acierto: 75 };
/** Si un precio es más de 1,5 veces el otro, no se comparan. Es un criterio nuestro, no estadístico. */
export const DIFERENCIA_MAXIMA = 1.5;

// Tesis, tabla 1.5, modelo 4: 9.297 viviendas de Barcelona, 1998-2001. Son TASACIONES, no
// ventas, y son antiguas. Efecto sobre el logaritmo del precio por m² construido.
// `peso` = proporción de cada grupo en 2001 (tabla 1.4). El precio medio del barrio ya
// incluye pisos con y sin ascensor, etc.: cada ajuste se mide frente a esa mezcla.
export const TESIS = {
  superficie: -5.024, // ec. I.17 (θ = 1): log(precio/m²) = … − 5,024 · ln(S / (1 + S)): los pequeños son más caros por m²
  aticoConAscensor: 0.032,
};
export const OPCIONES = {
  ascensor: { texto: "Ascensor", valores: [
    { id: "si", texto: "Sí", coef: 0.076, peso: 0.59 },
    { id: "no", texto: "No", coef: 0, peso: 0.41 },
  ] },
  planta: { texto: "Planta", valores: [
    { id: "baja", texto: "Baja", coef: 0, peso: 0.07 },
    { id: "primera", texto: "1.ª", coef: 0.033, peso: 0.147 },
    { id: "segunda", texto: "2.ª", coef: 0.039, peso: 0.18 },
    { id: "alta", texto: "3.ª o más", coef: 0.047, peso: 0.545 },
    { id: "atico", texto: "Ático", coef: 0.057, peso: 0.055 },
  ] },
  estado: { texto: "Estado", valores: [
    { id: "muy_malo", texto: "Muy malo", coef: 0, peso: 0.023 },
    { id: "malo", texto: "Malo", coef: 0.091, peso: 0.068 },
    { id: "normal", texto: "Normal", coef: 0.169, peso: 0.614 },
    { id: "bueno", texto: "Bueno", coef: 0.233, peso: 0.231 },
    { id: "muy_bueno", texto: "Muy bueno", coef: 0.27, peso: 0.061 },
  ] },
  edad: { texto: "Antigüedad", valores: [
    { id: "50", texto: "Más de 50 años", coef: 0, peso: 0.298 },
    { id: "31", texto: "31-50 años", coef: 0.023, peso: 0.294 },
    { id: "21", texto: "21-30 años", coef: 0.063, peso: 0.26 },
    { id: "11", texto: "11-20 años", coef: 0.082, peso: 0.073 },
    { id: "6", texto: "6-10 años", coef: 0.11, peso: 0.013 },
    { id: "1", texto: "1-5 años", coef: 0.147, peso: 0.026 },
    // Obra nueva: cuenta en la media de la muestra, pero el comparador es de segunda mano.
    { id: "nuevo", texto: "Nuevo", coef: 0.253, peso: 0.034, oculto: true },
  ] },
};

// Índice propio: pesos iguales por defecto y ajustables, como el índice de calidad de
// vida urbana del INE y el Ajuntament de Barcelona (DT 02/2022) y el de la OCDE. La subida
// pasada NO entra: en nuestra prueba (T13) ordenó los barrios peor que el azar.
export const FACTORES = {
  seguridad: "Seguridad",
  ruido: "Poco ruido",
  trafico: "Pocos accidentes de tráfico",
  servicios: "Transporte y servicios",
  entorno: "Convivencia y civismo",
  precio: "Precio de la zona",
};
export const PESO_MAX = 5;
export const PESOS_IGUALES = Object.fromEntries(Object.keys(FACTORES).map((f) => [f, 3]));
/** Diferencia mínima para decir que un barrio encaja mejor. Es un criterio nuestro, no estadístico. */
export const DIFERENCIA_CLARA = 5;

// T13, método C: % de parejas de barrios bien ordenadas al guiarse por la subida anterior.
export const ACIERTO_SUBIDA_PASADA = { 1: 39.5, 3: 36.9 };

const media = (valores) =>
  valores.reduce((s, v) => s + v.coef * v.peso, 0) / valores.reduce((s, v) => s + v.peso, 0);

const porTamaño = (s) => Math.log(s / (1 + s));

/** Errores de un piso por campo ({} si está bien). */
export function validar(piso) {
  const e = {};
  const num = (v) => (String(v).trim() === "" ? NaN : Number(v));
  const [p0, p1] = LIMITES.precio;
  const [m0, m1] = LIMITES.m2;
  const p = num(piso.precio);
  const m = num(piso.m2);
  if (!(p >= p0 && p <= p1)) e.precio = `Escribe un precio entre ${euros(p0)} y ${euros(p1)}.`;
  if (!(m >= m0 && m <= m1)) e.m2 = `Escribe una superficie entre ${m0} y ${m1} m².`;
  return e;
}

/** Ajustes en logaritmo frente a un piso medio: [{ campo, texto, log }]. "No lo sé" no ajusta. */
export function ajustes(piso, m2Medio) {
  const out = [];
  if (m2Medio) {
    out.push({ campo: "m2", texto: "Tamaño", log: TESIS.superficie * porTamaño(Number(piso.m2)) - TESIS.superficie * porTamaño(m2Medio) });
  }
  for (const [campo, { texto, valores }] of Object.entries(OPCIONES)) {
    const v = valores.find((x) => x.id === piso[campo]);
    if (!v) continue;
    let log = v.coef - media(valores);
    if (campo === "planta" && v.id === "atico" && piso.ascensor === "si") log += TESIS.aticoConAscensor;
    out.push({ campo, texto, log });
  }
  return out;
}

/** Precios que le tocan a un piso: los de su barrio o, en Sabadell, los de la ciudad. */
export function preciosDe(piso, precios) {
  if (piso.ciudad === "sbd") return { nivel: "ciudad", ...precios.ciudades.sbd };
  return { nivel: "barrio", ...(precios.barrios[String(piso.barrio)] ?? { hoy: null, serie: {} }) };
}

/**
 * Valor orientativo de hoy, o null si el barrio no tiene ventas suficientes.
 * Sin rango en Sabadell: solo hay una media de la ciudad, y el rango mide la variación
 * entre pisos de una misma zona de Barcelona.
 */
export function valorHoy(piso, precios) {
  const { nivel, hoy } = preciosDe(piso, precios);
  if (!hoy) return null;
  const base = Number(piso.m2) * hoy.eur_m2;
  const lista = ajustes(piso, hoy.m2);
  const central = base * Math.exp(lista.reduce((s, a) => s + a.log, 0));
  const precio = Number(piso.precio);
  return {
    nivel, hoy, base, central, precio,
    ajustes: lista.map((a) => ({ ...a, pct: (Math.exp(a.log) - 1) * 100 })),
    rango: nivel === "barrio" ? [central * Math.exp(RANGO.bajo), central * Math.exp(RANGO.alto)] : null,
    precioVsCentral: (precio / central - 1) * 100,
    muyDistinto: Math.max(precio / central, central / precio) > DIFERENCIA_MAXIMA,
  };
}

/**
 * Precio que piden si cambiara lo mismo que la media de la zona en el pasado (no es una predicción).
 * Parte de lo que se pagaría, no de la estimación: así no suma una ganancia inicial que no existe.
 * null si el precio y la estimación son demasiado distintos.
 */
export function siSeRepitiera(v, e) {
  if (!v || !e || v.muyDistinto) return null;
  const con = (p) => v.precio * (1 + p / 100);
  return { min: con(e.min), mediana: con(e.mediana), max: con(e.max) };
}

/** Cambios reales del precio medio en todos los periodos de `años`: [{ desde, hasta, pct }]. */
export function cambios(serie, años) {
  return Object.keys(serie).map(Number).sort((a, b) => a - b)
    .filter((a) => serie[a + años] != null)
    .map((a) => ({ desde: a, hasta: a + años, pct: (serie[a + años] / serie[a] - 1) * 100 }));
}

/** Mínimo, mediana y máximo de esos cambios; null si hay menos de MIN_PERIODOS. */
export function evolucion(serie, años) {
  const c = cambios(serie, años);
  if (c.length < MIN_PERIODOS) return null;
  const v = c.map((x) => x.pct).sort((a, b) => a - b);
  const k = v.length >> 1;
  return {
    n: v.length, min: v[0], max: v.at(-1),
    mediana: v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2,
    desde: c[0].desde, hasta: c.at(-1).hasta,
  };
}

/**
 * ¿Cuál subió más en los mismos periodos? Describe el pasado, no predice.
 * mas: "A" o "B" si subió más en el 80 % de los periodos o más; si no, null.
 */
export function compararEvolucion(a, b, precios, años) {
  if (a.ciudad === b.ciudad && (a.ciudad === "sbd" || String(a.barrio) === String(b.barrio))) {
    return { misma: true };
  }
  const ca = new Map(cambios(preciosDe(a, precios).serie, años).map((x) => [x.desde, x.pct]));
  const comunes = cambios(preciosDe(b, precios).serie, años).filter((x) => ca.has(x.desde));
  if (comunes.length < MIN_PERIODOS) return null;
  const n = comunes.length;
  const A = comunes.filter((x) => ca.get(x.desde) > x.pct).length;
  const B = comunes.filter((x) => ca.get(x.desde) < x.pct).length;
  return { n, A, B, mas: A / n >= 0.8 ? "A" : B / n >= 0.8 ? "B" : null };
}

/** Notas 0-100 de un piso por factor (null si no hay dato): las de su hexágono o las de su barrio. */
export function notasDe(piso, barrios, precios, conZona = false) {
  const p = (conZona ? piso.zona : barrios.find((x) => String(x.id) === String(piso.barrio))) ?? {};
  const out = {};
  for (const f of Object.keys(FACTORES)) out[f] = f === "precio" ? null : p[`s_${f}`] ?? null;
  // Precio de la zona: % de los barrios con dato que son más caros (los iguales cuentan la mitad).
  const mio = piso.ciudad === "bcn" ? precios.barrios[String(piso.barrio)]?.hoy?.eur_m2 : null;
  if (mio) {
    const otros = Object.entries(precios.barrios)
      .filter(([id, x]) => id !== String(piso.barrio) && x.ciudad === "bcn" && x.hoy)
      .map(([, x]) => x.hoy.eur_m2);
    const mas = otros.filter((v) => v > mio).length + otros.filter((v) => v === mio).length / 2;
    out.precio = otros.length ? (100 * mas) / otros.length : null;
  }
  return out;
}

/**
 * Índice Value Map de los dos barrios con los pesos del usuario.
 * Solo usa los factores que tienen los dos. Entre ciudades no se compara: cada nota
 * es relativa a su ciudad. nivel "zona": los dos tienen dirección. Si falta una, se usan
 * las notas del barrio en los dos, para no mezclar una zona pequeña con un barrio entero.
 */
export function indice(a, b, barrios, precios, pesos) {
  const conZona = Boolean(a.zona && b.zona);
  const nivel = conZona ? "zona" : "barrio";
  const notas = { A: notasDe(a, barrios, precios, conZona), B: notasDe(b, barrios, precios, conZona) };
  if (a.ciudad !== b.ciudad) return { motivo: "ciudades", nivel, notas, usados: [] };
  const comunes = Object.keys(FACTORES).filter((f) => notas.A[f] != null && notas.B[f] != null);
  const usados = comunes.filter((f) => pesos[f] > 0);
  if (!usados.length) return { motivo: comunes.length ? "pesos" : "datos", nivel, notas, usados };
  const suma = usados.reduce((s, f) => s + pesos[f], 0);
  const total = (n) => usados.reduce((s, f) => s + pesos[f] * n[f], 0) / suma;
  const [A, B] = [total(notas.A), total(notas.B)];
  const dif = Math.round(A) - Math.round(B); // con las notas que se ven en pantalla
  return { nivel, notas, usados, A, B, mejor: dif >= DIFERENCIA_CLARA ? "A" : -dif >= DIFERENCIA_CLARA ? "B" : null };
}

export const euros = (v) => `${Math.round(v).toLocaleString("es-ES", { useGrouping: "always" })} €`;
/** Importes estimados, redondeados a miles para no aparentar una precisión que no hay. */
export const miles = (v) => euros(Math.round(v / 1000) * 1000);
export const pct = (v) => {
  const r = Math.round(v);
  return `${r > 0 ? "+" : r < 0 ? "−" : ""}${Math.abs(r)} %`;
};
