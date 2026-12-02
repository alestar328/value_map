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
import { enEspañol } from "../src/cargar.js";
import { CIUDADES, PAISES, enlacesCatastroLima, guardarPais, paisGuardado } from "../src/ciudades.js";
import {
  MONEDAS, SERVICIOS, compararPrecio, compararServicios, dinero, metros, validar,
} from "../src/comparadorLima.js";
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

test("mapa base de Lima: rótulos en español, sin tocar los números de carretera", () => {
  const ref = { id: "ref", layout: { "text-field": ["to-string", ["get", "ref"]] } };
  const calle = { id: "calle", layout: { "text-size": 12, "text-field": ["coalesce", ["get", "name_en"], ["get", "name"]] } };
  const { layers } = enEspañol({ version: 8, layers: [{ id: "fondo" }, ref, calle] });
  assert.deepEqual(layers[2].layout, { "text-size": 12, "text-field": ["coalesce", ["get", "name:es"], ["get", "name"]] });
  assert.deepEqual(layers.slice(0, 2), [{ id: "fondo" }, ref]);
});

test("comparador de Lima: precio por m², con los límites de cada moneda", () => {
  const r = compararPrecio({ precio: "200000", m2: "100" }, { precio: "180000", m2: "60" });
  assert.deepEqual([r.A.m2, r.B.m2, r.masBarato], [2000, 3000, { total: "B", m2: "A" }]);
  assert.equal(Math.round(r.pctM2), 50);
  const igual = compararPrecio({ precio: "100000", m2: "50" }, { precio: "100000", m2: "50" });
  assert.deepEqual([igual.masBarato, igual.pctM2], [{ total: null, m2: null }, 0]);

  for (const precio of ["", " ", "abc", "-5", "0"]) assert.ok(validar({ precio, m2: "60" }, "USD").precio, precio);
  for (const m2 of ["", "0", "5000"]) assert.ok(validar({ precio: "100000", m2 }, "USD").m2, m2);
  assert.deepEqual(validar({ precio: "100000", m2: "60" }, "USD"), {});
  assert.ok(validar({ precio: "20000", m2: "60" }, "PEN").precio); // vale en dólares, no en soles
  for (const m of Object.keys(MONEDAS)) assert.ok(dinero(1234, m).startsWith(MONEDAS[m].simbolo));
  assert.deepEqual([metros(640), metros(1500)].map((x) => x.replace(",", ".")), ["640 m", "1.5 km"]);
});

test("comparador de Lima: sin las dos direcciones usa distritos y no inventa distancias", () => {
  const zona = (id, s, d) => ({ id, s_servicios: s, d_bus: d, d_salud: 500 });
  const a = { zona: zona("x", 80, 100), distrito: { id: 1, s_servicios: 50 } };
  const b = { zona: zona("y", 60, 450), distrito: { id: 2, s_servicios: 53 } };
  const r = compararServicios(a, b);
  assert.deepEqual([r.nivel, r.mejor], ["zona", "A"]);
  const fila = (k) => r.filas.find((f) => f.clave === k);
  assert.equal(fila("d_bus").cerca, "A"); // justo 350 m
  assert.equal(fila("d_salud").cerca, null); // misma distancia
  assert.deepEqual([fila("d_colegio").A, fila("d_colegio").cerca], [null, null]); // sin datos
  assert.equal(compararServicios(a, { ...b, zona: zona("y", 60, 449) }).filas.find((f) => f.clave === "d_bus").cerca, null);

  const d = compararServicios(a, { ...b, zona: null });
  assert.deepEqual([d.nivel, d.notas, d.mejor, d.filas], ["distrito", { A: 50, B: 53 }, null, []]);
  assert.equal(compararServicios(a, a).misma, true);
});

test("comparador de Lima: no usa datos ni cálculos de España", () => {
  for (const f of ["comparadorLima.js", "ComparadorLima.jsx"]) {
    const codigo = readFileSync(new URL(`../src/${f}`, import.meta.url), "utf8");
    assert.doesNotMatch(codigo, /from "\.\/(comparador|catastro|DireccionPiso)(\.jsx?)?"|cargarPrecios|€/, f);
  }
});

test("Lima: los hexágonos reales traen distancias para el comparador", { skip: !hayDatos && "sin exportar" }, () => {
  const leer = (f) => JSON.parse(readFileSync(new URL(`../public/data/lima/${f}`, import.meta.url)));
  const { features } = leer(`${leer("periodos.json")[0]}/hexagonos.geojson`);
  for (const k of Object.keys(SERVICIOS)) {
    const con = features.filter((x) => x.properties[k] != null);
    assert.ok(con.length > features.length * 0.9, `${k}: ${con.length} de ${features.length}`);
    assert.ok(con.every((x) => x.properties[k] >= 0));
  }
});
