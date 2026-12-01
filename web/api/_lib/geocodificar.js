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

// ── Lima: Photon (komoot), con datos de OpenStreetMap ───────────────────────
// Servicio público gratuito: pide un uso moderado y no garantiza que funcione. Su página no
// aclara el uso comercial: revisarlo antes de vender (o instalar uno propio).
// Nominatim no sirve aquí: prohíbe el autocompletado.
const PHOTON = "https://photon.komoot.io/api/";
const CAJA_LIMA = "-77.25,-12.55,-76.60,-11.55"; // oeste, sur, este, norte

function etiquetaLima(p) {
  const sitio = [...new Set([p.locality, p.city ?? p.district].filter(Boolean))].join(", ");
  const unir = (texto) => [texto, sitio].filter(Boolean).join(", ");
  if (p.street && p.housenumber) return { etiqueta: unir(`${p.street} ${p.housenumber}`), portal: true };
  if (!p.name) return null;
  // Photon no conoce muchos números: devuelve un punto cualquiera de la calle, que puede
  // estar en otra zona. Hay que decirlo en la etiqueta, porque también sale en la ficha.
  if (p.osm_key === "highway") return { etiqueta: `${unir(p.name)} (un punto de la calle, sin número)`, portal: false };
  return { etiqueta: unir(p.name), portal: false };
}

/** Como geocodificar(), pero en Lima. `ciudadEn` descarta lo que no está en el mapa (p. ej., el Callao). */
export async function geocodificarLima(texto, { max = 5, fetchFn = fetch, ciudadEn } = {}) {
  const q = String(texto ?? "").trim();
  if (q.length < 3) return [];
  const url = new URL(PHOTON);
  url.search = new URLSearchParams({ q, bbox: CAJA_LIMA, limit: "15" });
  const r = await fetchFn(url, { headers: { accept: "application/json" }, signal: AbortSignal.timeout(8000) });
  if (!r.ok) throw new Error(`Geocodificador Photon: ${r.status}`);
  const d = await r.json();
  const out = [];
  for (const f of d.features ?? []) {
    if (f.geometry?.type !== "Point") continue;
    const [lon, lat] = f.geometry.coordinates;
    const e = etiquetaLima(f.properties ?? {});
    if (!e || ciudadEn(lat, lon) !== "lim" || out.some((o) => o.etiqueta === e.etiqueta)) continue;
    out.push({ ...e, lat, lon, ciudad: "lim" });
  }
  return out.slice(0, max); // en el orden de Photon: un número igual puede ser de otra calle
}

/** Busca solo en la ciudad elegida, así el texto llega a un único servicio. */
export const buscarDireccion = (texto, { ciudad, ciudadEn, ...op } = {}) =>
  ciudad === "lim" ? geocodificarLima(texto, { ...op, ciudadEn }) : geocodificar(texto, op);
