// Lógica común de /api/score y /api/ficha: valida, autentica, geocodifica y busca la zona.
import { agenciaDe, claveDe, pideClave } from "./claves.js";
import { cargar, totalConPesos, zonaEn } from "./datos.js";
import { buscarDireccion } from "./geocodificar.js";

export const PESOS_BASE = { seguridad: 0.3, ruido: 0.2, trafico: 0.15, servicios: 0.15, entorno: 0.1, dinamica: 0.1 };

export function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...extra },
  });
}

export class ErrorApi extends Error {
  constructor(status, mensaje) {
    super(mensaje);
    this.status = status;
  }
}

const MAX_CUERPO = 2000;

/**
 * Parámetros de la petición. La web los envía por POST (JSON) para que las direcciones y
 * las referencias no queden en la URL ni, por tanto, en los registros de URL del servidor.
 */
export async function parametros(request) {
  if (request.method !== "POST") return new URL(request.url).searchParams;
  const texto = await request.text();
  let d = null;
  try {
    if (texto.length <= MAX_CUERPO) d = JSON.parse(texto);
  } catch { /* se responde 400 */ }
  if (!d || typeof d !== "object" || Array.isArray(d)) throw new ErrorApi(400, "Petición no válida.");
  const validos = Object.entries(d).filter(([, v]) => ["string", "number"].includes(typeof v));
  return new URLSearchParams(validos.map(([k, v]) => [k, String(v)]));
}

/**
 * Resuelve una petición con lat y lon o con direccion (POST, o GET en la URL). En modo demo no hace falta clave; si
 * llega una válida, se usan la marca y los pesos de esa agencia.
 * Devuelve { agencia, marca, punto, direccion, zona, nota, meta }.
 */
export async function resolver(request, { datos = cargar(), env = process.env, fetchFn = fetch } = {}) {
  const agencia = agenciaDe(claveDe(request), env) ?? (pideClave(env) ? null : "Value Map");
  if (!agencia) throw new ErrorApi(401, "Falta la clave de acceso o no es válida (encabezado x-api-key).");
  const marca = datos.agencias[agencia] ?? { nombre: agencia };

  const q = await parametros(request);
  let lat = q.get("lat");
  let lon = q.get("lon");
  let direccion = q.get("direccion")?.trim() || null;
  if (lat != null || lon != null) {
    lat = Number(lat);
    lon = Number(lon);
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
      throw new ErrorApi(400, "lat y lon deben ser números (grados WGS84).");
    }
  } else if (direccion) {
    const ciudad = q.get("ciudad");
    const [c] = await buscarDireccion(direccion, {
      ciudad, max: 1, fetchFn, ciudadEn: (la, lo) => zonaEn(datos, la, lo, { anillos: 0 })?.ciudad,
    });
    if (!c) {
      throw new ErrorApi(404, `No encuentro esa dirección en ${ciudad === "lim" ? "Lima" : "Barcelona ni en Sabadell"}.`);
    }
    ({ lat, lon } = c);
    direccion = c.etiqueta;
  } else {
    throw new ErrorApi(400, "Indica ?lat=&lon= o ?direccion=.");
  }

  const zona = zonaEn(datos, lat, lon);
  if (!zona) throw new ErrorApi(404, "Ese punto está fuera de la zona cubierta (Barcelona, Sabadell y Lima).");

  // Pesos propios de la agencia, si los tiene; si no, la nota de T8 tal cual.
  const nota = marca.pesos ? totalConPesos(zona.notas, marca.pesos) : zona.notas.total ?? null;
  const pesos = marca.pesos ?? PESOS_BASE;
  const { meta, periodo } = datos.otras?.[zona.ciudad] ?? datos; // Lima tiene su propio mes y sus fuentes
  return { agencia, marca, punto: { lat, lon }, direccion, zona, nota, pesos, meta, periodo };
}

/** Cuerpo JSON de /api/score. */
export function cuerpoScore(r) {
  const bloques = {};
  for (const [b, w] of Object.entries(r.pesos)) {
    const n = r.zona.notas[b];
    bloques[b] = { peso: w, nota: n?.[0] ?? null, confianza: n?.[1] ?? null };
  }
  if (r.zona.notas.ocupaciones) {
    bloques.ocupaciones = {
      peso: 0, nota: r.zona.notas.ocupaciones[0], confianza: r.zona.notas.ocupaciones[1], experimental: true,
    };
  }
  const avisos = [];
  if (r.zona.ciudad === "sbd") avisos.push("En Sabadell solo hay datos de servicios: la nota es provisional.");
  if (r.zona.ciudad === "lim") avisos.push("En Lima solo hay datos de servicios (OpenStreetMap): la nota es provisional.");
  if (r.nota?.[1] === "baja") avisos.push("Confianza baja: hay pocos datos para esta zona; la nota es orientativa.");
  return {
    periodo: r.periodo,
    pesos: r.marca.pesos ? `personalizados (${r.agencia})` : r.meta.pesos,
    direccion: r.direccion,
    punto: r.punto,
    zona: {
      tipo: "hexagono_h3_res9",
      h3: r.zona.h3,
      ciudad: r.zona.ciudad,
      barrio: r.zona.barrio?.nombre ?? null,
    },
    nota: r.nota ? { valor: r.nota[0], confianza: r.nota[1] } : null,
    bloques,
    barrio: r.zona.barrio
      ? { nombre: r.zona.barrio.nombre, nota: r.zona.barrio.notas.total?.[0] ?? null,
          confianza: r.zona.barrio.notas.total?.[1] ?? null }
      : null,
    contexto_municipal: r.meta.contexto_municipal?.[r.zona.ciudad] ?? null,
    escala: "De 0 a 100 dentro de la ciudad (más alto = mejor). Es una media, no un percentil: un 70 no equivale a superar al 70 % de las zonas. No sirve para comparar ciudades.",
    avisos,
    atribuciones: r.meta.atribuciones,
  };
}

/** Convierte cualquier error en una respuesta JSON. */
export function respuestaError(e) {
  if (e instanceof ErrorApi) return json({ error: e.message }, e.status);
  console.error(e);
  return json({ error: "Error interno" }, 500);
}
