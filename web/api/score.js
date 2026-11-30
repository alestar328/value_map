// POST /api/score { lat, lon } o { direccion }. También GET, con los datos en la URL.
// Encabezado x-api-key (o Authorization: Bearer …): opcional en modo demo. Responde JSON.
import { cuerpoScore, json, resolver, respuestaError } from "./_lib/respuesta.js";

export async function GET(request) {
  try {
    return json(cuerpoScore(await resolver(request)));
  } catch (e) {
    return respuestaError(e);
  }
}

export const POST = GET;
