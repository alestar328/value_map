// Tests de T10 (API y ficha PDF). Ejecutar: cd web && npm test
import assert from "node:assert/strict";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { PDFDocument } from "pdf-lib";
import { agenciaDe, claveDe } from "../api/_lib/claves.js";
import { cargar, totalConPesos, zonaEn } from "../api/_lib/datos.js";
import { limpiar, fichaPdf } from "../api/_lib/ficha_pdf.js";
import { geocodificar } from "../api/_lib/geocodificar.js";
import * as apiBuscar from "../api/buscar.js";
import { cuerpoScore, parametros, resolver } from "../api/_lib/respuesta.js";

const DATOS = cargar(path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "datos"));
const ENV = { VALUE_MAP_CLAVES: JSON.stringify({ "clave-buena": "demo", "clave-familias": "demo_familias" }) };
const PG50 = { lat: 41.39199623, lon: 2.16563308 }; // Passeig de Gràcia 50, Barcelona
const SBD = { lat: 41.54787491, lon: 2.10707137 }; // Carrer de Gràcia 34, Sabadell

const peticion = (qs, clave = "clave-buena") =>
  new Request(`http://localhost/api/score?${new URLSearchParams(qs)}`, {
    headers: clave ? { "x-api-key": clave } : {},
  });

// Geocodificador falso con la forma de la respuesta del ICGC.
const icgc = (features) => async () => ({ ok: true, json: async () => ({ features }) });
const punto = (etiqueta, municipi, [lon, lat], portal = "50") => ({
  geometry: { type: "Point", coordinates: [lon, lat] },
  properties: { etiqueta, municipi, portal },
});

test("zonaEn: un punto de Barcelona cae en su hexágono y barrio", () => {
  const z = zonaEn(DATOS, PG50.lat, PG50.lon);
  assert.equal(z.ciudad, "bcn");
  assert.equal(z.barrio.nombre, "la Dreta de l'Eixample");
  assert.ok(z.notas.total[0] >= 0 && z.notas.total[0] <= 100);
  assert.equal(z.vecinos.length, 19); // 1 + 6 + 12 (dos anillos)
  assert.equal(zonaEn(DATOS, 40.4168, -3.7038), null); // Madrid: fuera de cobertura
});

test("totalConPesos reparte el peso de lo que falta y fija la confianza", () => {
  const notas = { seguridad: [100, "media"], ruido: [0, "alta"] };
  const pesos = { seguridad: 0.3, ruido: 0.2, trafico: 0.15, servicios: 0.15, entorno: 0.1, dinamica: 0.1 };
  assert.deepEqual(totalConPesos(notas, pesos), [60, "media"]); // 0,30·100 / 0,50; 50 % del peso
  assert.deepEqual(totalConPesos({ servicios: [80, "alta"] }, pesos), [80, "baja"]);
  assert.equal(totalConPesos({}, pesos), null);
});

test("claves: encabezado x-api-key o Bearer; nunca en la URL", () => {
  assert.equal(claveDe(new Request("http://x", { headers: { "x-api-key": " k1 " } })), "k1");
  assert.equal(claveDe(new Request("http://x", { headers: { authorization: "Bearer k2" } })), "k2");
  assert.equal(claveDe(new Request("http://x/?clave=k3")), null);
  assert.equal(agenciaDe("clave-buena", ENV), "demo");
  assert.equal(agenciaDe("clave-mala", ENV), null);
  assert.equal(agenciaDe(null, ENV), null);
});

test("geocodificar: solo Barcelona y Sabadell, portales primero, sin duplicados", async () => {
  const fetchFn = icgc([
    punto("Carrer de Gràcia 34, Sabadell - [primer portal]", "Sabadell", [2.107, 41.548], null),
    punto("Carrer de Gràcia 34, Sabadell", "Sabadell", [2.107, 41.548]),
    punto("Carrer de Gràcia 34, Terrassa", "Terrassa", [2.01, 41.56]),
    punto("Carrer de Gràcia 34, Sabadell", "Sabadell", [2.107, 41.548]),
  ]);
  const r = await geocodificar("Carrer de Gràcia 34, Sabadell", { fetchFn });
  assert.deepEqual(r.map((x) => [x.etiqueta, x.ciudad, x.portal]), [["Carrer de Gràcia 34, Sabadell", "sbd", true]]);
  assert.deepEqual(await geocodificar("ab", { fetchFn }), []);
});

test("resolver: errores claros (401 sin clave, 400 sin punto, 404 fuera)", async () => {
  const err = async (req) => {
    try {
      await resolver(req, { datos: DATOS, env: { ...ENV, VALUE_MAP_PEDIR_CLAVE: "1" }, fetchFn: icgc([]) });
    } catch (e) {
      return e.status;
    }
    return 200;
  };
  assert.equal(await err(peticion(PG50, null)), 401);
  assert.equal(await err(peticion(PG50, "otra")), 401);
  assert.equal(await err(peticion({})), 400);
  assert.equal(await err(peticion({ lat: "abc", lon: "2" })), 400);
  assert.equal(await err(peticion({ lat: 40.4168, lon: -3.7038 })), 404);
  assert.equal(await err(peticion({ direccion: "Calle inventada 1" })), 404);
  assert.equal(await err(peticion(PG50)), 200);
});

test("modo demo: sin clave o con una que no existe, la API y el PDF funcionan con la marca Value Map", async () => {
  for (const clave of [null, "otra"]) {
    const r = await resolver(peticion(PG50, clave), { datos: DATOS, env: {} });
    assert.equal(r.marca.nombre, "Value Map");
    assert.equal(Buffer.from((await fichaPdf(r)).slice(0, 5)).toString(), "%PDF-");
  }
  // Una clave válida sigue usando la marca y los pesos de su agencia.
  assert.equal((await resolver(peticion(PG50, "clave-familias"), { datos: DATOS, env: ENV })).agencia, "demo_familias");
});

test("score: JSON con nota, bloques, barrio, avisos y atribuciones", async () => {
  const r = await resolver(peticion(PG50), { datos: DATOS, env: ENV });
  const c = cuerpoScore(r);
  assert.equal(c.zona.barrio, "la Dreta de l'Eixample");
  assert.equal(c.nota.valor, DATOS.hex[c.zona.h3].notas.total[0]); // pesos estándar = nota de T8
  assert.equal(c.bloques.seguridad.peso, 0.3);
  assert.ok(c.bloques.dinamica.nota != null && c.bloques.dinamica.confianza === "media"); // T11: alquiler por barrio
  assert.equal(c.bloques.ocupaciones.experimental, true);
  assert.deepEqual(c.avisos, []);
  assert.ok(c.atribuciones.length > 3);

  const s = cuerpoScore(await resolver(peticion(SBD), { datos: DATOS, env: ENV }));
  assert.equal(s.zona.ciudad, "sbd");
  assert.equal(s.nota.confianza, "baja");
  assert.equal(s.avisos.length, 2);
  assert.equal(s.bloques.dinamica.nota, null); // Sabadell: sin alquiler por barrio
});

test("score: una agencia con pesos propios recalcula la nota total", async () => {
  const r = await resolver(peticion(PG50, "clave-familias"), { datos: DATOS, env: ENV });
  const n = r.zona.notas;
  const esperado =
    (0.25 * n.seguridad[0] + 0.25 * n.ruido[0] + 0.15 * n.trafico[0] + 0.25 * n.servicios[0] + 0.1 * n.entorno[0]) / 1.0;
  assert.ok(Math.abs(r.nota[0] - esperado) < 0.06);
  assert.match(cuerpoScore(r).pesos, /personalizados/);
});

test("score por dirección: usa el primer candidato del geocodificador", async () => {
  const fetchFn = icgc([punto("Passeig de Gràcia 50, Barcelona", "Barcelona", [PG50.lon, PG50.lat])]);
  const r = await resolver(peticion({ direccion: "passeig de gracia 50" }), { datos: DATOS, env: ENV, fetchFn });
  assert.equal(r.direccion, "Passeig de Gràcia 50, Barcelona");
  assert.equal(r.zona.barrio.nombre, "la Dreta de l'Eixample");
});

test("limpiar deja solo caracteres que la fuente del PDF puede escribir", () => {
  assert.equal(limpiar("l'Eixample · Gràcia ç ’ ≥ ⚠ 中"), "l'Eixample · Gràcia ç ’ >=  ");
});

test("ficha PDF: una página A4 con la marca, para Barcelona y Sabadell", async () => {
  for (const [p, clave] of [[PG50, "clave-buena"], [SBD, "clave-familias"]]) {
    const r = await resolver(peticion(p, clave), { datos: DATOS, env: ENV });
    r.direccion = "Carrer d'en Prova 1, Barcelona · àèç";
    const bytes = await fichaPdf(r, { base: DATOS.base, ahora: new Date("2026-11-27T10:00:00Z") });
    assert.equal(Buffer.from(bytes.slice(0, 5)).toString(), "%PDF-");
    const doc = await PDFDocument.load(bytes);
    assert.equal(doc.getPageCount(), 1);
    const { width, height } = doc.getPage(0).getSize();
    assert.equal(Math.round(width), 595);
    assert.equal(Math.round(height), 842);
    assert.equal(doc.getAuthor(), r.marca.nombre);
  }
});

test("contexto municipal: delitos y alquiler, y tolera que falte uno", async () => {
  const { frasesContexto } = await import("../src/escala.js");
  const f = frasesContexto({ año: 2025, delitos: 10635, variacion_pct: -0.6,
    alquiler: { año: 2025, eur_mes: 821, variacion_pct: 3.3 } }, "Sabadell");
  assert.equal(f.length, 2);
  assert.match(f[0], /10\.635 infracciones penales en Sabadell en 2025 \(-0,6 % frente a 2024\)/);
  assert.match(f[1], /821 €\/mes \(\+3,3 % frente a 2024\)\. Fuente: Incasòl/);
  assert.equal(frasesContexto({ alquiler: { año: 2025, eur_mes: 800 } }, "X").length, 1);
  assert.deepEqual(frasesContexto(undefined, "X"), []);
});

test("los textos no presentan la nota como percentil (es una media)", async () => {
  const { describirBloque } = await import("../src/indicadores.js");
  const { readFileSync } = await import("node:fs");
  const raiz = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
  const prohibido = /mejor que el 70|Peor que la mediana|50 es una zona típica|"Percentil dentro/;
  for (const f of ["src/App.jsx", "src/indicadores.js", "api/_lib/respuesta.js", "api/_lib/ficha_pdf.js"]) {
    assert.doesNotMatch(readFileSync(path.join(raiz, f), "utf8"), prohibido, f);
  }
  for (const c of ["bcn", "sbd"]) {
    assert.match(describirBloque("total", c, DATOS.meta).calculo.join(" "), /no quiere decir que la zona supere al 70 %/);
  }
  const r = await resolver(peticion(PG50), { datos: DATOS, env: ENV });
  assert.match(cuerpoScore(r).escala, /no un percentil/);
});

test("POST: los datos van en el cuerpo, y un cuerpo no válido o muy largo da 400", async () => {
  const post = (body) => new Request("http://localhost/api/ficha", { method: "POST", body });
  const r = await resolver(post(JSON.stringify(PG50)), { datos: DATOS, env: {} });
  assert.equal(r.zona.ciudad, "bcn");
  for (const mal of ["", "{", "null", "[]", JSON.stringify({ q: "x".repeat(3000) })]) {
    await assert.rejects(parametros(post(mal)), { status: 400 });
  }
  assert.equal((await parametros(post('{"q":"a","x":{}}'))).toString(), "q=a");
  assert.equal(apiBuscar.GET, undefined);
  assert.equal((await apiBuscar.POST(post("{"))).status, 400);
  assert.equal((await apiBuscar.POST(post(JSON.stringify({ q: "x".repeat(201) })))).status, 400);
});
