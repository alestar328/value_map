// Escala divergente de la nota: rojo = baja, gris = intermedia, azul = alta.
// Ni el total ni las notas por barrio son percentiles, sino medias: un 70 no
// significa "mejor que el 70 %" y 50 no es la mediana. No decirlo en los textos.
// Cada brazo está validado como rampa ordinal con scripts/validate_palette.js
// (skill dataviz): monotonía, saltos visibles y contraste >= 2:1 del paso claro.

export const TRAMOS = [
  { desde: 0, hasta: 15, color: "#b3262a" },
  { desde: 15, hasta: 30, color: "#ec4647" },
  { desde: 30, hasta: 42, color: "#f49c9c" },
  { desde: 42, hasta: 58, color: "#efefef" },
  { desde: 58, hasta: 70, color: "#84b9f3" },
  { desde: 70, hasta: 85, color: "#338ced" },
  { desde: 85, hasta: 100, color: "#1757ac" },
];

export function colorDe(nota) {
  if (nota == null) return null;
  return (TRAMOS.find((t) => nota < t.hasta) ?? TRAMOS[TRAMOS.length - 1]).color;
}

/** Expresión de MapLibre: color por tramo, transparente si no hay nota. */
export function expresionColor(bloque) {
  const key = `s_${bloque}`;
  const step = ["step", ["get", key], TRAMOS[0].color];
  for (const t of TRAMOS.slice(1)) step.push(t.desde, t.color);
  return ["case", ["has", key], step, "rgba(0,0,0,0)"];
}

export const BLOQUES = {
  total: { nombre: "Nota total", corto: "Total" },
  seguridad: { nombre: "Seguridad", corto: "Seguridad" },
  ruido: { nombre: "Ruido", corto: "Ruido" },
  trafico: { nombre: "Tráfico y siniestralidad", corto: "Tráfico" },
  servicios: { nombre: "Transporte y servicios", corto: "Servicios" },
  entorno: { nombre: "Entorno y civismo", corto: "Entorno" },
  dinamica: { nombre: "Dinámica del barrio", corto: "Dinámica" },
  ocupaciones: { nombre: "Ocupaciones (experimental)", corto: "Ocupaciones", experimental: true },
};

export const PESOS_V1 = {
  seguridad: 30, ruido: 20, trafico: 15, servicios: 15, entorno: 10, dinamica: 10, ocupaciones: 0,
};

export const CONFIANZA = {
  alta: "Alta",
  media: "Media",
  baja: "Baja",
};

// Qué mide cada bloque y a qué escala llega el dato (para la ficha).
export const QUE_MIDE = {
  seguridad: "Incidentes de seguridad atendidos por la Guardia Urbana por 1.000 habitantes (dato por barrio).",
  ruido: "Nivel de ruido de día y de noche (mapa de ruido 2022).",
  trafico: "Accidentes de tráfico de los últimos 3 años.",
  servicios: "Distancia a pie a transporte, colegio, centro de salud y supermercado (OpenStreetMap).",
  entorno: "Incidentes de convivencia y civismo por 1.000 habitantes (dato por barrio).",
  dinamica: "Si la zona sube: crecimiento del alquiler por m² de los contratos firmados (Incasòl), media 2023-25 frente a 2017-19 (dato por barrio; solo Barcelona).",
  ocupaciones: "Ocupaciones ilícitas por 1.000 habitantes. Capa experimental: no entra en la nota.",
};

const pct = (v) => `${v > 0 ? "+" : ""}${v.toLocaleString("es-ES")} %`;

/** Frases del contexto municipal (igual para toda la ciudad): delitos (Interior) y alquiler (Incasòl). */
export function frasesContexto(ctx, ciudad) {
  if (!ctx) return [];
  const out = [];
  if (ctx.delitos != null) {
    out.push(
      `${ctx.delitos.toLocaleString("es-ES")} infracciones penales en ${ciudad} en ${ctx.año}` +
        (ctx.variacion_pct != null ? ` (${pct(ctx.variacion_pct)} frente a ${ctx.año - 1})` : "") +
        ". Fuente: Ministerio del Interior.",
    );
  }
  const a = ctx.alquiler;
  if (a) {
    out.push(
      `Alquiler medio de los contratos firmados en ${ciudad} en ${a.año}: ` +
        `${a.eur_mes.toLocaleString("es-ES")} €/mes` +
        (a.variacion_pct != null ? ` (${pct(a.variacion_pct)} frente a ${a.año - 1})` : "") +
        ". Fuente: Incasòl.",
    );
  }
  return out;
}
