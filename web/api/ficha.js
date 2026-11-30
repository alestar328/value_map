// POST /api/ficha { lat, lon } o { direccion } (la web). También GET, con los datos en la URL.
// Encabezado x-api-key: opcional en modo demo. Devuelve el PDF de la ficha con la marca de la agencia.
import { cargar } from "./_lib/datos.js";
import { fichaPdf } from "./_lib/ficha_pdf.js";
import { resolver, respuestaError } from "./_lib/respuesta.js";

export async function GET(request) {
  try {
    const datos = cargar();
    const r = await resolver(request, { datos });
    const pdf = await fichaPdf(r, { base: datos.base });
    const nombre = `ficha-zona-${r.zona.h3}.pdf`;
    return new Response(pdf, {
      headers: {
        "content-type": "application/pdf",
        "content-disposition": `attachment; filename="${nombre}"`,
        "cache-control": "no-store",
      },
    });
  } catch (e) {
    return respuestaError(e);
  }
}

export const POST = GET;
