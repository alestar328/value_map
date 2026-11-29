// GET /api/score?lat=&lon=   o   /api/score?direccion=
// Encabezado x-api-key (o Authorization: Bearer …): opcional en modo demo. Responde JSON.
import { cuerpoScore, json, resolver, respuestaError } from "./_lib/respuesta.js";

export async function GET(request) {
  try {
    return json(cuerpoScore(await resolver(request)));
  } catch (e) {
    return respuestaError(e);
  }
}
