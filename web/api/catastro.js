// Datos del Catastro para rellenar el comparador (gratuito, sin clave; no se guarda nada):
//   POST /api/catastro { lat, lon }    edificios cercanos (solo Barcelona y Sabadell)
//   POST /api/catastro { finca }       viviendas de un edificio (referencia de 14 caracteres)
//   POST /api/catastro { inmueble }    datos de una vivienda (20 caracteres)
import { RC_FINCA, RC_INMUEBLE, edificiosCerca, finca, inmueble } from "./_lib/catastro.js";
import { cargar, zonaEn } from "./_lib/datos.js";
import { ErrorApi, json, parametros, respuestaError } from "./_lib/respuesta.js";

export async function POST(request) {
  try {
    const q = await parametros(request);
    if (q.has("inmueble")) {
      if (!RC_INMUEBLE.test(q.get("inmueble"))) throw new ErrorApi(400, "Referencia no válida.");
      return json(await inmueble(q.get("inmueble")));
    }
    if (q.has("finca")) {
      if (!RC_FINCA.test(q.get("finca"))) throw new ErrorApi(400, "Referencia no válida.");
      return json(await finca(q.get("finca")));
    }
    const [lat, lon] = [q.get("lat"), q.get("lon")].map((v) => (v ? Number(v) : NaN));
    if (!(Math.abs(lat) <= 90 && Math.abs(lon) <= 180)) throw new ErrorApi(400, "Indica lat y lon, finca o inmueble.");
    const zona = zonaEn(cargar(), lat, lon, { anillos: 0 });
    if (zona?.ciudad === "lim") {
      throw new ErrorApi(404, "El Catastro español no cubre Lima, y no hemos encontrado un servicio equivalente allí.");
    }
    if (!zona) {
      throw new ErrorApi(404, "Ese punto está fuera de la zona cubierta (Barcelona y Sabadell).");
    }
    return json({ edificios: await edificiosCerca(lat, lon) });
  } catch (e) {
    return respuestaError(e);
  }
}
