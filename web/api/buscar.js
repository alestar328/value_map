// POST /api/buscar { q: texto } → candidatos de dirección en Barcelona y Sabadell (buscador del mapa).
// Público y sin notas: solo devuelve coordenadas, así no expone los datos de pago.
import { geocodificar } from "./_lib/geocodificar.js";
import { json, parametros, respuestaError } from "./_lib/respuesta.js";

export async function POST(request) {
  let q;
  try {
    q = (await parametros(request)).get("q") ?? "";
  } catch (e) {
    return respuestaError(e);
  }
  if (q.length > 200) return json({ error: "Texto demasiado largo" }, 400);
  try {
    return json({ resultados: await geocodificar(q) });
  } catch (e) {
    console.error(e);
    return json({ error: "El geocodificador no responde; prueba en unos minutos." }, 502);
  }
}
