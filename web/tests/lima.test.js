// Tests de Lima (T18): buscador, API, PDF y textos. Ejecutar: cd web && npm test
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { latLngToCell } from "h3-js";
import { fichaPdf } from "../api/_lib/ficha_pdf.js";
import { cargar } from "../api/_lib/datos.js";
import { buscarDireccion, geocodificarLima } from "../api/_lib/geocodificar.js";
import { cuerpoScore, resolver } from "../api/_lib/respuesta.js";
import * as apiCatastro from "../api/catastro.js";
import { BLOQUES } from "../src/escala.js";
import { CIUDADES, PAISES, enlacesCatastroLima, guardarPais, paisGuardado } from "../src/ciudades.js";
import { describirBloque } from "../src/indicadores.js";

const DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "datos");
const LARCO = { lat: -12.1209434, lon: -77.0288737 }; // Av. José Larco 345, Miraflores
const hayDatos = existsSync(path.join(DIR, "lima", "actual.json"));

const photon = (features, urls = []) => async (url) => {
  urls.push(String(url));
  return { ok: true, json: async () => ({ features }) };
};
const f = (properties, [lon, lat]) => ({ geometry: { type: "Point", coordinates: [lon, lat] }, properties });
const enLima = (lat, lon) => (lon > -77.1 ? "lim" : undefined);

test("Lima: avisa si Photon no da el número, no repite y descarta el Callao", async () => {
  const r = await geocodificarLima("larco 345", { ciudadEn: enLima, fetchFn: photon([
    f({ osm_key: "shop", name: "Una tienda", street: "Avenida José Larco", housenumber: "345", locality: "Cocharcas", city: "Miraflores" }, [-77.0289, -12.1209]),
    f({ osm_key: "shop", name: "Otra tienda", street: "Avenida José Larco", housenumber: "345", locality: "Cocharcas", city: "Miraflores" }, [-77.0290, -12.1207]),
    f({ osm_key: "highway", name: "Avenida San Borja Norte", district: "San Borja", city: "San Borja" }, [-76.9914, -12.0954]),
    f({ osm_key: "highway", name: "Avenida Sáenz Peña", city: "Callao" }, [-77.1399, -12.0605]),
  ]) });
  assert.deepEqual(r.map((x) => x.etiqueta), [
    "Avenida José Larco 345, Cocharcas, Miraflores", // sin el nombre del comercio
    "Avenida San Borja Norte, San Borja (un punto de la calle, sin número)",
  ]);
  assert.deepEqual(r.map((x) => [x.ciudad, x.portal]), [["lim", true], ["lim", false]]);
});

test("Lima: cada búsqueda va a un único servicio", async () => {
  const urls = [];
  await buscarDireccion("larco 345", { ciudad: "lim", ciudadEn: enLima, fetchFn: photon([], urls) });
  await buscarDireccion("gracia 50", { ciudadEn: enLima, fetchFn: photon([], urls) });
  assert.deepEqual(urls.map((u) => new URL(u).hostname), ["photon.komoot.io", "eines.icgc.cat"]);
});

test("Lima: los bloques sin datos no citan fuentes de Barcelona", () => {
  const meta = { ventanas: { servicios: "12/2026" } };
  for (const b of Object.keys(BLOQUES)) {
    const d = describirBloque(b, "lim", meta);
    assert.doesNotMatch(JSON.stringify(d), /Guardia Urbana|Incasòl|Barcelona|Sabadell|Rodalies/, b);
    assert.equal(Boolean(d.sinDatos), !["total", "servicios"].includes(b), b);
  }
  assert.match(describirBloque("total", "sbd", meta).resumen, /Sabadell/);
});

test("países: cada ciudad está en uno solo, y se recuerda la última elección válida", () => {
  assert.deepEqual(Object.values(PAISES).flatMap((p) => p.ciudades).sort(), Object.keys(CIUDADES).sort());
  const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
  const poner = (value) => Object.defineProperty(globalThis, "localStorage", { value, configurable: true, writable: true });
  const datos = new Map();
  try {
    poner({ getItem: (k) => datos.get(k) ?? null, setItem: (k, v) => datos.set(k, v) });
    assert.equal(paisGuardado(), "es"); // primera visita
    guardarPais("pe");
    assert.equal(paisGuardado(), "pe");
    guardarPais("toString"); // valor que no es un país
    assert.equal(paisGuardado(), "es");
    poner(undefined); // almacenamiento bloqueado: no debe fallar
    guardarPais("pe");
    assert.equal(paisGuardado(), "es");
  } finally {
    if (original) Object.defineProperty(globalThis, "localStorage", original);
    else delete globalThis.localStorage;
  }
});

test("Lima: los enlaces del catastro dependen del distrito e incluyen el visor nacional", () => {
  assert.equal(enlacesCatastroLima(150122).length, 2);
  assert.equal(enlacesCatastroLima(150142).length, 1);
  for (const id of [150101, 150122, 150130, undefined]) {
    assert.ok(enlacesCatastroLima(id).every((e) => e.url.startsWith("https://") && e.texto));
  }
});

test("Lima con datos reales: zona, avisos, fuentes, PDF y Catastro español", { skip: !hayDatos && "sin exportar" }, async () => {
  const datos = cargar(DIR);
  const peticion = new Request(`http://localhost/api/score?${new URLSearchParams(LARCO)}`);
  const r = await resolver(peticion, { datos, env: {} });
  const c = cuerpoScore(r);
  assert.equal(c.zona.ciudad, "lim");
  assert.equal(c.zona.barrio, "Miraflores");
  assert.equal(c.nota.confianza, "baja");
  assert.equal(c.avisos.length, 2);
  assert.equal(c.periodo, datos.otras.lim.periodo);
  assert.doesNotMatch(c.atribuciones.join(" "), /Barcelona|Generalitat|ICGC/);
  assert.equal(Buffer.from((await fichaPdf(r)).slice(0, 5)).toString(), "%PDF-");

  // Un punto de Lima nunca se envía al Catastro español.
  const original = globalThis.fetch;
  globalThis.fetch = () => { throw new Error("no debería consultar nada"); };
  try {
    const res = await apiCatastro.POST(new Request("http://localhost/api/catastro", {
      method: "POST", body: JSON.stringify(LARCO),
    }));
    assert.equal(res.status, 404);
    assert.match((await res.json()).error, /no cubre Lima/);
  } finally {
    globalThis.fetch = original;
  }
});

test("Lima: el mapa y la API tienen las mismas zonas", { skip: !hayDatos && "sin exportar" }, () => {
  const leer = (p) => JSON.parse(readFileSync(new URL(`../public/data/lima/${p}`, import.meta.url)));
  const [periodo] = leer("periodos.json");
  const geo = leer(`${periodo}/hexagonos.geojson`);
  const datos = cargar(DIR);
  const deLima = Object.values(datos.hex).filter((h) => h.ciudad === "lim");
  assert.equal(geo.features.length, deLima.length);
  assert.equal(leer(`${periodo}/barrios.geojson`).features.length, 43);
  const larco = geo.features.find((x) => x.properties.id === latLngToCell(LARCO.lat, LARCO.lon, 9));
  assert.equal(larco.properties.ubigeo, 150122);
});
