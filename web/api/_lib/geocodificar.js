// Dirección → coordenadas con el geocodificador del ICGC (gratuito, cubre Cataluña).
// Solo se envía el texto de la dirección; nunca datos de la persona que consulta.
const ICGC = "https://eines.icgc.cat/geocodificador/cerca";
export const MUNICIPIOS = { Barcelona: "bcn", Sabadell: "sbd" };

/**
 * Devuelve hasta `max` candidatos dentro de Barcelona o Sabadell:
 * [{ etiqueta, lat, lon, ciudad, portal }]. Los que tienen número de portal van primero.
 */
export async function geocodificar(texto, { max = 5, fetchFn = fetch } = {}) {
  const q = String(texto ?? "").trim();
  if (q.length < 3) return [];
  const url = new URL(ICGC);
  url.searchParams.set("text", q);
  url.searchParams.set("size", "15");
  const r = await fetchFn(url, { headers: { accept: "application/json" }, signal: AbortSignal.timeout(8000) });
  if (!r.ok) throw new Error(`Geocodificador ICGC: ${r.status}`);
  const d = await r.json();
  const out = [];
  for (const f of d.features ?? []) {
    const p = f.properties ?? {};
    const ciudad = MUNICIPIOS[p.municipi];
    if (!ciudad || f.geometry?.type !== "Point") continue;
    const [lon, lat] = f.geometry.coordinates;
    const etiqueta = String(p.etiqueta ?? p.nom ?? "").replace(/ - \[primer portal\]$/, "");
    const nuevo = { etiqueta, lat, lon, ciudad, portal: Boolean(p.portal) };
    const i = out.findIndex((o) => o.etiqueta === etiqueta);
    if (i < 0) out.push(nuevo);
    else if (nuevo.portal && !out[i].portal) out[i] = nuevo; // el que tiene número de portal gana
  }
  out.sort((a, b) => Number(b.portal) - Number(a.portal));
  return out.slice(0, max);
}
