// Leyenda "¿Qué mide?": qué indicadores usa cada botón del mapa, de dónde salen,
// a qué escala llegan y cómo se calcula la nota. Debe coincidir con T8
// (scripts/t8_indice.py) y config/pesos_v1.json. Los años salen de meta.ventanas
// (los escribe t9_exportar.py cada mes), así no se quedan viejos.

import { CIUDADES } from "./ciudades.js";

const FUENTES = {
  gub: "Guardia Urbana, incidentes gestionados (Open Data BCN)",
  padro: "Padrón municipal de habitantes (Open Data BCN)",
  soroll: "Mapa Estratégico de Ruido de Barcelona (Open Data BCN)",
  accidentes: "Guardia Urbana, accidentes gestionados (Open Data BCN)",
  osm: "OpenStreetMap",
  incasol: "Incasòl, fianzas de alquiler (Generalitat)",
  prensa: "Medios locales (titulares por RSS)",
};

const NIVEL = { hex: "Por hexágono (~175 m)", barrio: "Por barrio" };

/**
 * Devuelve la descripción de un bloque para una ciudad:
 * { resumen, indicadores: [{ nombre, detalle, fuente, nivel, años }], calculo: [..], limites: [..], sinDatos }
 */
export function describirBloque(bloque, ciudad, meta) {
  const v = meta?.ventanas ?? {};
  const din = v.dinamica;
  const años = (x) => x ?? "—";
  const sbd = ciudad === "sbd";
  const lima = ciudad === "lim";
  const { nombre: nombreCiudad, unidad } = CIUDADES[ciudad];

  const d = {
    total: {
      resumen: `La nota de la zona: media de los bloques, según el peso de cada uno. Cada bloque compara la zona con el resto de ${nombreCiudad}.`,
      indicadores: [
        { nombre: "Seguridad", detalle: "30 %" },
        { nombre: "Ruido", detalle: "20 %" },
        { nombre: "Tráfico y siniestralidad", detalle: "15 %" },
        { nombre: "Transporte y servicios", detalle: "15 %" },
        { nombre: "Entorno y civismo", detalle: "10 %" },
        { nombre: "Dinámica del barrio", detalle: "10 %" },
        { nombre: "Ocupaciones (experimental)", detalle: "0 %: se muestra aparte, no cuenta" },
      ],
      calculo: [
        "Cada bloque va de 0 a 100: cuanto más alta es la nota, mejor está la zona frente al resto de la ciudad.",
        "La nota total es una media de los bloques: un 70 no quiere decir que la zona supere al 70 % de la ciudad.",
        `La nota de un ${unidad} es la media de las zonas que lo forman, según la superficie de cada una.`,
        "Si en una zona falta un bloque, su peso se reparte entre los demás y baja la confianza.",
        "Confianza alta si hay datos de al menos el 75 % del peso; media, del 40 %; si no, baja.",
      ],
      limites: [
        "Las notas de ciudades distintas no se comparan entre sí: cada una tiene su escala.",
        "No usa renta, nacionalidad ni origen de los vecinos.",
        ...(lima ? ["En Lima hoy solo hay datos de servicios: la nota total es la de servicios.",
          "Solo se puntúan zonas con calles residenciales; el contorno muestra todo el distrito, también cerros y desierto.",
          "El Callao es otra provincia y no está en el mapa."] : []),
        ...(sbd ? ["En Sabadell hoy solo hay datos de servicios: la nota total es la de servicios."] : []),
      ],
    },
    seguridad: {
      resumen: "Cuántos incidentes de seguridad atiende la policía en el barrio, en proporción a sus habitantes.",
      indicadores: [
        {
          nombre: "Incidentes de seguridad por 1.000 habitantes",
          detalle: "Robos y daños a la propiedad, agresiones y peleas, delitos sexuales, drogas, vandalismo y orden público. " +
            "La violencia doméstica no se incluye.",
          fuente: `${FUENTES.gub}; ${FUENTES.padro}`,
          nivel: NIVEL.barrio,
          años: `Media de ${años(v.seguridad)}`,
        },
        {
          nombre: "Noticias de sucesos",
          detalle: `Entrarán con un ${Math.round((v.noticias_peso ?? 0.2) * 100)} % del bloque como máximo cuando haya ` +
            `${v.noticias_min_meses ?? 6} meses de recogida. Todavía no cuentan.`,
          fuente: FUENTES.prensa,
          nivel: NIVEL.barrio,
          años: "Desde noviembre de 2026",
        },
      ],
      calculo: ["Menos incidentes por habitante = nota más alta.", "Confianza media: el dato llega por barrio, no por calle."],
      limites: [
        "Son incidentes que gestiona la policía, no delitos juzgados.",
        "En barrios con pocos vecinos y mucha actividad (p. ej., la Marina del Prat Vermell, zona industrial) la tasa por habitante sale alta.",
        "La cifra oficial de delitos (Ministerio del Interior) solo existe por municipio: va en la ficha como contexto y no entra en la nota.",
      ],
    },
    ruido: {
      resumen: "Exposición al ruido de día y de noche.",
      indicadores: [
        { nombre: "Lden", detalle: "Nivel medio de ruido de las 24 h, con más peso para la tarde y la noche (dB).",
          fuente: FUENTES.soroll, nivel: NIVEL.hex, años: años(v.ruido) },
        { nombre: "Ln", detalle: "Nivel medio de ruido de noche (dB).", fuente: FUENTES.soroll, nivel: NIVEL.hex, años: años(v.ruido) },
      ],
      calculo: ["Media de los percentiles de Lden y Ln. Menos ruido = nota más alta.",
        "Confianza alta si el mapa de ruido cubre al menos la mitad del hexágono."],
      limites: ["El mapa de ruido se actualiza cada 5 años."],
    },
    trafico: {
      resumen: "Peligro vial: accidentes de tráfico alrededor.",
      indicadores: [
        { nombre: "Accidentes de tráfico", detalle: "Accidentes con atestado de la Guardia Urbana, por su ubicación.",
          fuente: FUENTES.accidentes, nivel: NIVEL.hex, años: `Suma de ${años(v.trafico)}` },
      ],
      calculo: [
        "Menos accidentes = nota más alta.",
        `Si un hexágono tiene menos de ${v.trafico_minimo_sucesos ?? 5} accidentes, se usa la media con sus 6 vecinos ` +
          "(mínimo estadístico del plan) y la confianza baja a media.",
      ],
      limites: ["Todavía no incluye la intensidad de tráfico (coches por hora)."],
    },
    servicios: {
      resumen: "Acceso a la vida diaria a pie.",
      indicadores: [
        { nombre: lima ? "Metro o tren" : "Metro, tren o Rodalies", detalle: "Distancia a pie a la estación más cercana." },
        { nombre: "Bus", detalle: "Distancia a pie a la parada más cercana." },
        { nombre: "Colegio", detalle: "Distancia a pie al más cercano." },
        { nombre: "Centro de salud", detalle: "Distancia a pie al más cercano." },
        { nombre: "Supermercado", detalle: "Distancia a pie al más cercano." },
      ].map((x) => ({ ...x, fuente: FUENTES.osm, nivel: NIVEL.hex, años: `Datos de ${años(v.servicios)}` })),
      calculo: ["Media de los percentiles de las 5 distancias. Más cerca = nota más alta.",
        "Confianza alta si están las 5; media si falta alguna."],
      limites: ["Mide la distancia, no la calidad del servicio ni la frecuencia del transporte.",
        ...(lima ? ["Depende de lo que esté registrado en OpenStreetMap: pueden faltar paraderos, colegios o tiendas, " +
          "y una nota baja puede deberse a eso.", "El Metropolitano cuenta como bus, si sus estaciones constan así."] : [])],
    },
    entorno: {
      resumen: "Problemas de convivencia y civismo en el barrio, en proporción a sus habitantes.",
      indicadores: [
        {
          nombre: "Incidentes de civismo por 1.000 habitantes",
          detalle: "Convivencia vecinal y molestias, actividades molestas y venta ambulante en la calle, " +
            "problemas en locales y vertidos de residuos.",
          fuente: `${FUENTES.gub}; ${FUENTES.padro}`,
          nivel: NIVEL.barrio,
          años: `Media de ${años(v.entorno)}`,
        },
      ],
      calculo: ["Menos incidentes por habitante = nota más alta.", "Confianza media: el dato llega por barrio."],
      limites: ["Todavía no incluye las quejas ciudadanas (IRIS) ni las zonas verdes."],
    },
    dinamica: {
      resumen: "Si la zona sube o baja: cuánto se ha encarecido el alquiler.",
      indicadores: [
        {
          nombre: "Crecimiento del alquiler por m²",
          detalle: din
            ? `Alquiler medio por m² de los contratos firmados: media de ${din.reciente} frente a la de ${din.base}.`
            : "Alquiler medio por m² de los contratos firmados, comparando dos medias de 3 años.",
          fuente: FUENTES.incasol,
          nivel: NIVEL.barrio,
          años: din ? `${din.base} → ${din.reciente}` : "—",
        },
      ],
      calculo: [
        "Más crecimiento = nota más alta (la zona está más demandada).",
        `Un barrio sin ${v.dinamica_min_contratos ?? 30} contratos en alguno de esos años se queda sin dato.`,
        "Medias de 3 años para no depender de un año raro (2020, COVID).",
      ],
      limites: [
        "Para quien busca alquiler, que suba es malo: cada cliente puede poner este bloque a peso 0.",
        "También refleja qué pisos se alquilan: si entra mucha vivienda nueva, sube (p. ej., la Bordeta).",
        "Todavía no incluye aperturas y cierres de comercios ni licencias de obra.",
      ],
    },
    ocupaciones: {
      resumen: "Capa experimental: ocupaciones ilícitas atendidas por la policía. No cuenta en la nota.",
      indicadores: [
        { nombre: "Ocupaciones ilícitas por 1.000 habitantes", detalle: "Incidentes de ocupación gestionados por la Guardia Urbana.",
          fuente: `${FUENTES.gub}; ${FUENTES.padro}`, nivel: NIVEL.barrio, años: `Media de ${años(v.ocupaciones)}` },
      ],
      calculo: ["Menos ocupaciones por habitante = nota más alta.", "Confianza baja y peso 0."],
      limites: ["Solo por barrio y nunca por edificio, para no señalar fincas concretas."],
    },
  }[bloque];

  // Los demás bloques describen fuentes de Barcelona: en Lima solo se dice que faltan.
  if (lima && bloque !== "total" && bloque !== "servicios") {
    return { resumen: "Este bloque todavía no está disponible en Lima.", indicadores: [], calculo: [], limites: [],
      sinDatos: "no hemos incorporado una fuente con detalle por zona y condiciones de uso claras." };
  }

  // Qué falta en Sabadell (hoy solo hay servicios).
  const faltaSbd = {
    seguridad: "La Policía Local de Sabadell no publica incidentes por barrio (se pueden pedir por Transparencia).",
    ruido: "Falta conseguir el mapa de ruido de Sabadell (Generalitat) en un formato que se pueda cruzar.",
    trafico: "Sabadell no publica los accidentes con su ubicación.",
    entorno: "Sabadell no publica incidentes de civismo por barrio.",
    dinamica: "El Incasòl solo publica el alquiler de Sabadell para toda la ciudad, no por barrio.",
    ocupaciones: "Sabadell no publica este dato por barrio.",
  };
  if (sbd && faltaSbd[bloque]) d.sinDatos = faltaSbd[bloque];
  if (!sbd && bloque === "dinamica" && din) d.cobertura = `${din.barrios} de 73 barrios con dato.`;
  return d;
}
