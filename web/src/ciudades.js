// Ciudades del mapa. `carpeta`: dónde están sus datos. Barcelona y Sabadell (T9) comparten
// ficheros; Lima tiene los suyos (T18), que solo se descargan al abrirla.
export const CIUDADES = {
  bcn: { nombre: "Barcelona", centro: [2.165, 41.395], zoom: 11.6, carpeta: "data", unidad: "barrio" },
  sbd: { nombre: "Sabadell", centro: [2.107, 41.549], zoom: 12.4, carpeta: "data", unidad: "barrio" },
  lim: { nombre: "Lima", centro: [-77.03, -12.09], zoom: 10.8, carpeta: "data/lima", unidad: "distrito" },
};

/** Países de la plataforma. La primera ciudad es la que se abre en el mapa. */
export const PAISES = {
  es: { nombre: "España", lugares: "Barcelona y Sabadell", ciudades: ["bcn", "sbd"] },
  pe: { nombre: "Perú", lugares: "Lima", ciudades: ["lim"] },
};

const CLAVE_PAIS = "value-map-pais";

/** Último país elegido en este navegador; si no hay o no se puede leer, España. */
export function paisGuardado() {
  try {
    const p = globalThis.localStorage.getItem(CLAVE_PAIS);
    return Object.hasOwn(PAISES, p) ? p : "es";
  } catch {
    return "es";
  }
}

export function guardarPais(p) {
  try {
    globalThis.localStorage.setItem(CLAVE_PAIS, p);
  } catch { /* sin almacenamiento, la elección dura hasta cerrar la página */ }
}

/** Ciudades donde, por ahora, solo hay notas de servicios. */
export const SOLO_SERVICIOS = new Set(["sbd", "lim"]);

// Catastro en Lima: no hemos encontrado una API pública con los m², la planta y el año de
// cada vivienda. Son enlaces para consultar a mano; no se extrae nada. Ver docs/LIMA.md.
const CATASTRO_DISTRITO = {
  150101: { texto: "Instituto Catastral de Lima: visor del Cercado", url: "https://sit.icl.gob.pe/sit" },
  150122: {
    texto: "Municipalidad de Miraflores: parámetros y visor catastral",
    url: "https://www.miraflores.gob.pe/la-ciudad/licencia-de-edificacion/parametros/",
  },
  150130: {
    texto: "Municipalidad de San Borja: cómo pedir el plano catastral",
    url: "https://www.gob.pe/41286-obtener-plano-catastral-en-la-municipalidad-distrital-de-san-borja",
  },
};
const COFOPRI = { texto: "COFOPRI: visor Geo Llaqta (no cubre todas las zonas)", url: "https://catastro.cofopri.gob.pe/" };

/** Enlaces oficiales para un distrito (ubigeo); siempre incluye el visor nacional. */
export const enlacesCatastroLima = (ubigeo) => [CATASTRO_DISTRITO[ubigeo], COFOPRI].filter(Boolean);
