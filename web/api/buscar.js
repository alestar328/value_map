// POST /api/buscar { q: texto, ciudad } → candidatos de dirección (buscador del mapa).
// ciudad "lim" busca en Lima; si no, en Barcelona y Sabadell. El texto solo se envía a ese servicio.
// Público y sin notas: solo devuelve coordenadas, así no expone los datos de pago.
import { buscarDireccion } from "./_lib/geocodificar.js";
import { cargar, zonaEn } from "./_lib/datos.js";
import { json, parametros, respuestaError } from "./_lib/respuesta.js";

export async function POST(request) {
  let q;
  let ciudad;
  try {
    const p = await parametros(request);
    q = p.get("q") ?? "";
    ciudad = p.get("ciudad");
  } catch (e) {
    return respuestaError(e);
  }
  if (q.length > 200) return json({ error: "Texto demasiado largo" }, 400);
  try {
    return json({ resultados: await buscarDireccion(q, { ciudad, ciudadEn: (lat, lon) => zonaEn(cargar(), lat, lon, { anillos: 0 })?.ciudad }) });
  } catch (e) {
    console.error(e);
    return json({ error: "El geocodificador no responde; prueba en unos minutos." }, 502);
  }
}
