// Datos del informe de precios (página #informe y PDF). Solo precios registrados
// (public/data/comparador.json, T16). No usa la tesis ni las notas de zona y no predice.
import { CIUDADES } from "./comparador.js";

/** Marca del informe: de momento, un ejemplo fijo. */
export const MARCA = { nombre: "Tu inmobiliaria", color: "#1f2a37" };

export const PERIODOS = [1, 3, 5];

const variacion = (serie, desde, hasta) =>
  serie[desde] != null && serie[hasta] != null ? (serie[hasta] / serie[desde] - 1) * 100 : null;

/**
 * Datos del informe de un barrio. nivel "barrio": hay precio actual del barrio y se
 * compara con la ciudad. nivel "ciudad": no lo hay (Sabadell, o pocas ventas) y todo
 * el informe usa la media de la ciudad, sin presentarla como si fuera la del barrio.
 */
export function datosInforme(barrio, precios) {
  const c = precios.ciudades[barrio.ciudad];
  const b = barrio.ciudad === "sbd" ? null : precios.barrios[String(barrio.id)];
  const nivel = b?.hoy ? "barrio" : "ciudad";
  const { hoy, serie } = nivel === "barrio" ? b : c;
  const ciudad = CIUDADES[barrio.ciudad];

  const años = Object.keys(c.serie).map(Number).sort((x, y) => x - y);
  const ultimo = años.at(-1);
  const tramos = [...new Set([...PERIODOS.map((n) => ultimo - n), años[0]])].filter((a) => años.includes(a));
  return {
    barrio: barrio.barrio, ciudad, nivel, hoy,
    motivo: nivel === "barrio" ? null
      : barrio.ciudad === "sbd"
        ? "En Sabadell solo hay un precio medio para toda la ciudad."
        : `En los últimos 12 meses publicados, este barrio tiene menos de ${precios.min_ventas} ventas o le falta el precio.`,
    ambito: nivel === "barrio" ? barrio.barrio : `Toda la ciudad de ${ciudad}`,
    ciudadHoy: c.hoy,
    vsCiudad: nivel === "barrio" ? (hoy.eur_m2 / c.hoy.eur_m2 - 1) * 100 : null,
    // Un hueco es un año sin ventas suficientes: no se rellena.
    años: años.map((año) => ({
      año,
      zona: serie[año] ?? null,
      ciudad: nivel === "barrio" ? c.serie[año] ?? null : null,
    })),
    cambios: tramos.map((desde) => ({
      desde, hasta: ultimo,
      zona: variacion(serie, desde, ultimo),
      ciudad: nivel === "barrio" ? variacion(c.serie, desde, ultimo) : null,
    })),
    minVentas: precios.min_ventas, fuente: precios.fuente, url: precios.url, generado: precios.generado,
  };
}

/** "2025-07-01" → "julio de 2025". */
export const mesAño = (iso) =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString("es-ES", { month: "long", year: "numeric", timeZone: "UTC" });

/** Compara el precio del barrio con el de su ciudad, en una frase. */
export function fraseCiudad(d) {
  const r = Math.round(d.vsCiudad);
  return r === 0
    ? `Prácticamente igual que la media de ${d.ciudad}`
    : `Un ${Math.abs(r)} % ${r > 0 ? "por encima" : "por debajo"} de la media de ${d.ciudad}`;
}

export const AVISOS = [
  "Es el precio medio de las viviendas usadas vendidas, no el valor de un piso concreto. El tamaño, el estado, la planta o el ascensor pueden cambiarlo mucho.",
  "La media también cambia según qué pisos se vendan cada año y, con pocas ventas, puede variar mucho. Los precios no descuentan la inflación.",
  "La evolución pasada no indica lo que pasará. Este informe solo trata de precios: no evalúa la calidad de la zona.",
  "No es una tasación.",
];
