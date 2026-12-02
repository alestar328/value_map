/** Llama a la API por POST: ni las direcciones ni las referencias del Catastro van en la URL. */
export const pedir = (ruta, datos) => fetch(`api/${ruta}`, {
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify(datos),
});

async function leer(u) {
  const r = await fetch(`data/${u}`);
  if (!r.ok) throw new Error(`${u}: ${r.status}`);
  return r.json();
}

const ICGC = "https://geoserveis.icgc.cat/servei/catalunya/mapa-base/wmts/topografic-gris/MON3857NW/{z}/{x}/{y}.png";
const OPENFREEMAP = "https://tiles.openfreemap.org/styles/positron";
const ESTILO_ICGC = {
  version: 8,
  sources: { icgc: { type: "raster", tiles: [ICGC], tileSize: 256, maxzoom: 18 } },
  layers: [{ id: "base", type: "raster", source: "icgc" }],
};
// Sin mapa base, las zonas y las notas se siguen viendo.
const ESTILO_VACIO = { version: 8, sources: {}, layers: [{ id: "base", type: "background", paint: { "background-color": "#f4f4f2" } }] };

/** OpenFreeMap da prioridad al nombre en inglés («July Boulevard»): usa el español o el local. */
export function enEspañol(estilo) {
  const texto = ["coalesce", ["get", "name:es"], ["get", "name"]];
  return {
    ...estilo,
    layers: estilo.layers.map((c) => (JSON.stringify(c.layout?.["text-field"] ?? "").includes("name_en")
      ? { ...c, layout: { ...c.layout, "text-field": texto } } : c)),
  };
}

/** El ICGC solo cubre Cataluña: en Lima se usa OpenFreeMap (gratuito y sin clave). */
async function estiloDe(carpeta) {
  if (carpeta === "data") return ESTILO_ICGC;
  try {
    const r = await fetch(OPENFREEMAP, { signal: AbortSignal.timeout(8000) });
    if (!r.ok) throw new Error(`OpenFreeMap: ${r.status}`);
    return enEspañol(await r.json());
  } catch (e) {
    console.error(e);
    return ESTILO_VACIO;
  }
}

const mapas = new Map();
/** { carpeta, meta, estilo } de un grupo de ciudades. Se descarga una vez; si falla, se reintenta. */
export function cargarMapa(carpeta) {
  if (!mapas.has(carpeta)) {
    const ruta = carpeta.replace(/^data\/?/, "");
    const en = (f) => (ruta ? `${ruta}/${f}` : f);
    const promesa = Promise.all([
      leer(en("periodos.json")).then(([p]) => leer(en(`${p}/meta.json`))), estiloDe(carpeta),
    ]).then(([meta, estilo]) => ({ carpeta, meta, estilo }));
    mapas.set(carpeta, promesa);
    promesa.catch(() => mapas.delete(carpeta));
  }
  return mapas.get(carpeta);
}

/** Datos del último mes: bloques, contexto y fuentes. */
export async function cargarMeta() {
  const [periodo] = await leer("periodos.json");
  return leer(`${periodo}/meta.json`);
}

/** Portada de Perú: distritos de Lima con sus notas, y sus fuentes. No necesita el mapa base. */
export async function cargarLima() {
  const [periodo] = await leer("lima/periodos.json");
  const [geo, meta] = await Promise.all([leer(`lima/${periodo}/barrios.geojson`), leer(`lima/${periodo}/meta.json`)]);
  return { contornos: geo.features, meta };
}

/** Barrios del último mes (los del mapa) y precios registrados (T16). */
export async function cargarPrecios() {
  const [periodos, precios] = await Promise.all([leer("periodos.json"), leer("comparador.json")]);
  const geo = await leer(`${periodos[0]}/barrios.geojson`);
  const barrios = geo.features.map((f) => f.properties)
    .sort((a, b) => a.barrio.localeCompare(b.barrio, "ca", { ignorePunctuation: true }));
  return { barrios, precios, periodo: periodos[0], contornos: geo.features };
}

const hexagonos = new Map();
/**
 * Notas por hexágono (Map id → notas). Se descargan una vez; si fallan, se reintenta la próxima.
 * `carpeta`: "lima", o nada para Barcelona y Sabadell.
 */
export function cargarHexagonos(periodo, carpeta = "") {
  const ruta = `${carpeta ? `${carpeta}/` : ""}${periodo}/hexagonos.geojson`;
  if (!hexagonos.has(ruta)) {
    hexagonos.set(ruta, leer(ruta)
      .then((g) => new Map(g.features.map((f) => [f.properties.id, f.properties])))
      .catch((e) => {
        hexagonos.delete(ruta);
        throw e;
      }));
  }
  return hexagonos.get(ruta);
}
