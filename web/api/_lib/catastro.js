// Servicios libres del Catastro (datos no protegidos: sin titulares ni valor catastral).
// Manual: https://www.catastro.hacienda.gob.es/ws/Webservices_Libres.pdf
// No se guarda nada. Solo Barcelona y Sabadell.
import { ErrorApi } from "./respuesta.js";

const BASE = "https://ovc.catastro.meh.es/OVCServWeb/OVCWcfCallejero/";
const MUNICIPIO = / (BARCELONA|SABADELL) \(BARCELONA\)$/;
export const RC_FINCA = /^[0-9A-Z]{14}$/;
export const RC_INMUEBLE = /^[0-9A-Z]{20}$/;

const lista = (x) => (x == null ? [] : Array.isArray(x) ? x : [x]);
const num = (x) => {
  const n = Number(x);
  return x != null && x !== "" && Number.isFinite(n) ? n : null;
};

async function pedir(ruta, params, fetchFn) {
  try {
    const r = await fetchFn(`${BASE}${ruta}?${new URLSearchParams(params)}`, {
      headers: { accept: "application/json" }, signal: AbortSignal.timeout(10000),
    });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } catch (e) {
    console.error(`Catastro (${ruta}): ${e.message}`); // sin la dirección ni la referencia
    throw new ErrorApi(502, "El Catastro no responde. Prueba en unos minutos o rellena los datos a mano.");
  }
}

/** Edificios (fincas) cercanos a un punto, del más cercano al más lejano. */
export async function edificiosCerca(lat, lon, { fetchFn = fetch } = {}) {
  const d = await pedir("COVCCoordenadas.svc/json/Consulta_RCCOOR_Distancia",
    { CoorX: lon, CoorY: lat, SRS: "EPSG:4326" }, fetchFn);
  const puntos = lista(d.Consulta_RCCOOR_DistanciaResult?.coordenadas_distancias?.coordd);
  return puntos.flatMap((p) => lista(p.lpcd))
    .filter((e) => MUNICIPIO.test(e.ldt ?? ""))
    .map((e) => ({
      ref: `${e.pc.pc1}${e.pc.pc2}`,
      direccion: e.ldt.replace(MUNICIPIO, "").trim(),
      numero: e.dt?.lourb?.dir?.pnp ?? null,
      distancia: num(e.dis),
    }))
    .filter((e) => RC_FINCA.test(e.ref))
    .sort((a, b) => a.distancia - b.distancia);
}

async function consultaRC(ref, fetchFn) {
  const d = await pedir("COVCCallejero.svc/json/Consulta_DNPRC", { RefCat: ref }, fetchFn);
  const r = d.consulta_dnprcResult;
  if (!r || r.lerr) throw new ErrorApi(404, "El Catastro no encuentra ese inmueble. Rellena los datos a mano.");
  return r;
}

const refDe = (rc) => `${rc.pc1}${rc.pc2}${rc.car}${rc.cc1}${rc.cc2}`;
const interior = (dt) => dt?.locs?.lous?.lourb?.loint ?? {};
const resumen = (rc, dt, debi) => {
  const i = interior(dt);
  return { ref: refDe(rc), escalera: i.es ?? null, planta: i.pt ?? null, puerta: i.pu ?? null,
    m2: num(debi?.sfc), año: num(debi?.ant) };
};
function comprobarMunicipio(dt) {
  if (!["BARCELONA", "SABADELL"].includes(dt?.nm)) {
    throw new ErrorApi(404, "Ese inmueble está fuera de Barcelona y Sabadell.");
  }
}

/**
 * Viviendas de un edificio y su punto central.
 * sinDividir: el Catastro tiene todo el edificio como un solo inmueble. Sus m² y su año son
 * los del edificio entero, así que no se ofrece como si fuera un piso.
 */
export async function finca(ref, { fetchFn = fetch } = {}) {
  const [r, c] = await Promise.all([
    consultaRC(ref, fetchFn),
    pedir("COVCCoordenadas.svc/json/Consulta_CPMRC", { Provincia: "", Municipio: "", SRS: "EPSG:4326", RefCat: ref }, fetchFn)
      .catch(() => null), // sin el centro del edificio, se usa el punto de la dirección
  ]);
  const geo = lista(c?.Consulta_CPMRCResult?.coordenadas?.coord)[0]?.geo;
  const [lat, lon] = [num(geo?.ycen), num(geo?.xcen)];
  const punto = lat != null && lon != null ? { lat, lon } : null;

  if (r.bico) {
    const { bi } = r.bico;
    comprobarMunicipio(bi.dt);
    if (bi.debi?.luso !== "Residencial") return { punto, viviendas: [], sinDividir: false };
    const viviendas = lista(r.bico.lcons).filter((x) => x.lcd === "VIVIENDA").length;
    return viviendas === 1
      ? { punto, viviendas: [resumen(bi.idbi.rc, bi.dt, bi.debi)], sinDividir: false }
      : { punto, viviendas: [], sinDividir: true };
  }
  const todos = lista(r.lrcdnp?.rcdnp);
  if (todos.length) comprobarMunicipio(todos[0].dt);
  return {
    punto,
    viviendas: todos.filter((x) => x.debi?.luso === "Residencial").map((x) => resumen(x.rc, x.dt, x.debi)),
    sinDividir: false,
  };
}

/**
 * Datos de una vivienda. m2 = vivienda + zonas comunes, sin trasteros ni garajes
 * (la tesis usada en los ajustes también cuenta las zonas comunes).
 */
export async function inmueble(ref, { fetchFn = fetch } = {}) {
  const r = await consultaRC(ref, fetchFn);
  const bi = r.bico?.bi;
  if (!bi || bi.debi?.luso !== "Residencial") throw new ErrorApi(404, "Ese inmueble no figura como vivienda en el Catastro.");
  comprobarMunicipio(bi.dt);
  const suma = { vivienda: 0, comunes: 0, otros: 0 };
  for (const x of lista(r.bico.lcons)) {
    const tipo = x.lcd === "VIVIENDA" ? "vivienda" : x.lcd === "ELEMENTOS COMUNES" ? "comunes" : "otros";
    suma[tipo] += num(x.dfcons?.stl) ?? 0;
  }
  const base = resumen(bi.idbi.rc, bi.dt, bi.debi);
  return {
    ...base,
    total: base.m2,
    m2: suma.vivienda > 0 ? suma.vivienda + suma.comunes : null, // sin desglose, que lo ponga la persona
    desglose: suma,
  };
}
