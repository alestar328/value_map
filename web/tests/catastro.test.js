// Tests del Catastro en el comparador (sin red). Ejecutar: cd web && npm test
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import * as apiCatastro from "../api/catastro.js";
import { edificiosCerca, finca, inmueble } from "../api/_lib/catastro.js";
import {
  barrioEn, coincide, edadDe, editar, nombreVivienda, ordenar, plantaDe, quitarDireccion, rellenar, ubicar,
} from "../src/catastro.js";
import { PESOS_IGUALES, indice, valorHoy } from "../src/comparador.js";

// Respuestas con la forma del servicio real. Las referencias son inventadas.
const falso = (respuestas) => async (url) => {
  const clave = Object.keys(respuestas).find((k) => String(url).includes(k));
  const r = respuestas[clave];
  return r == null ? { ok: false, status: 503 } : { ok: true, json: async () => r };
};
const RC = (car = "0001") => ({ pc1: "1234567", pc2: "AB1234C", car, cc1: "X", cc2: "Y" });
const dt = (loint, nm = "BARCELONA") => ({ nm, locs: { lous: { lourb: { loint } } } });
const parte = (lcd, m2) => ({ lcd, dfcons: { stl: String(m2) } });
const bico = (lcons, { luso = "Residencial", sfc = "183", loint = { pt: "EN", pu: "01" }, nm } = {}) => ({
  consulta_dnprcResult: { bico: { bi: { idbi: { rc: RC() }, dt: dt(loint, nm), debi: { luso, sfc, ant: "2017" } }, lcons } },
});
const CENTRO = { Consulta_CPMRCResult: { coordenadas: { coord: [{ geo: { xcen: "2.16", ycen: "41.39" } }] } } };

test("el edificio más cercano puede ser de otra calle: solo coincide si lo hacen calle y número", () => {
  const e = (direccion, numero) => ({ direccion, numero });
  const g = "Carrer de Gràcia 38, Sabadell";
  assert.ok(coincide(g, e("CL GRACIA DE 38", "38")));
  assert.ok(coincide("Passeig de Gràcia 50, Barcelona", e("PS GRACIA 50", "50")));
  assert.ok(coincide("Carrer de Sant Antoni 34, Sabadell", e("CL SANT ANTONI DE 34 N2-38", "34")));
  assert.ok(!coincide(g, e("CL SANT ANTONI DE 38", "38"))); // otra calle
  assert.ok(!coincide(g, e("CL GRACIA DE 30", "30"))); // otro número
  assert.ok(!coincide(g, e("PZ GRACIA 38", "38"))); // plaza, no calle
  assert.ok(!coincide(g, e("CL GRACIA DE", null)));
  const orden = ordenar(g, [{ ...e("CL SANT ANTONI DE 40", "40"), distancia: 0 }, { ...e("CL GRACIA DE 38", "38"), distancia: 8 }]);
  assert.deepEqual(orden.map((x) => [x.numero, x.coincide]), [["38", true], ["40", false]]);
});

test("edificios: limpia la dirección y descarta otros municipios", async () => {
  const p = (pc1, ldt, dis) => ({ pc: { pc1, pc2: "AB1234C" }, ldt, dis, dt: { lourb: { dir: { pnp: "5" } } } });
  const r = (lpcd) => ({ Consulta_RCCOOR_DistanciaResult: { coordenadas_distancias: { coordd: [{ lpcd }] } } });
  const cerca = (lpcd) => edificiosCerca(41, 2, { fetchFn: falso({ RCCOOR_Distancia: r(lpcd) }) });
  const out = await cerca([
    p("1234567", "CL MAJOR 5 BARCELONA (BARCELONA)", "9"),
    p("7654321", "CL MAJOR 5 L'HOSPITALET DE LLOBREGAT (BARCELONA)", "1"),
    p("1111111", "CL NOVA 5 SABADELL (BARCELONA)", "2"),
  ]);
  assert.deepEqual(out.map((e) => [e.direccion, e.distancia]), [["CL NOVA 5", 2], ["CL MAJOR 5", 9]]);
  assert.deepEqual(await cerca(undefined), []);
});

test("finca: solo ofrece viviendas y nunca un edificio entero como si fuera un piso", async () => {
  const pedir = (r, centro = CENTRO) => finca("1234567AB1234C", { fetchFn: falso({ DNPRC: r, CPMRC: centro }) });
  const varios = await pedir({ consulta_dnprcResult: { lrcdnp: { rcdnp: [
    { rc: RC("0001"), dt: dt({ pt: "0", pu: "01" }), debi: { luso: "Comercial", sfc: "120" } },
    { rc: RC("0002"), dt: dt({ es: "1", pt: "01", pu: "02" }), debi: { luso: "Residencial", sfc: "90", ant: "1968" } },
  ] } } });
  assert.deepEqual(varios.punto, { lat: 41.39, lon: 2.16 });
  assert.equal(varios.viviendas.length, 1);
  assert.equal(nombreVivienda(varios.viviendas[0]), "Escalera 1 · Planta 01 · Puerta 02 · 90 m² en total");

  const entero = await pedir(bico([parte("VIVIENDA", 150), parte("VIVIENDA", 150)], { sfc: "1925" }));
  assert.deepEqual([entero.viviendas.length, entero.sinDividir], [0, true]);
  assert.equal((await pedir(bico([parte("VIVIENDA", 150)]))).viviendas.length, 1);
  assert.deepEqual((await pedir(bico([], { luso: "Oficinas" }))).viviendas, []);
  assert.equal((await pedir(bico([parte("VIVIENDA", 90)]), null)).punto, null); // sin centro, se puede seguir
  await assert.rejects(pedir(bico([parte("VIVIENDA", 90)], { nm: "TERRASSA" })), { status: 404 });
});

test("vivienda: suma las zonas comunes, pero no el almacén", async () => {
  const pedir = (r) => inmueble("x", { fetchFn: falso({ DNPRC: r }) });
  const v = await pedir(bico([parte("ALMACEN", 14), parte("VIVIENDA", 150), parte("ELEMENTOS COMUNES", 19)]));
  assert.deepEqual([v.m2, v.total, v.desglose], [169, 183, { vivienda: 150, comunes: 19, otros: 14 }]);
  assert.equal((await pedir(bico([]))).m2, null); // sin desglose no se supone nada
  await assert.rejects(pedir(bico([], { luso: "Comercial" })), { status: 404 });
  await assert.rejects(pedir({ consulta_dnprcResult: { lerr: [{ cod: "5" }] } }), { status: 404 });
});

test("si el Catastro falla, se explica qué hacer; y se validan los parámetros", async (t) => {
  t.mock.method(console, "error", () => {});
  await assert.rejects(inmueble("x", { fetchFn: falso({}) }), { status: 502, message: /a mano/ });
  await assert.rejects(inmueble("x", { fetchFn: async () => { throw new Error("timeout"); } }), { status: 502 });
  const estado = async (q) => (await apiCatastro.POST(new Request("http://localhost/api/catastro", {
    method: "POST", body: JSON.stringify(Object.fromEntries(new URLSearchParams(q))),
  }))).status;
  assert.equal(apiCatastro.GET, undefined); // nada en la URL
  assert.equal(await estado(""), 400);
  assert.equal(await estado("finca=../../x"), 400);
  assert.equal(await estado("inmueble=123"), 400);
  assert.equal(await estado("lat=&lon="), 400);
  assert.equal(await estado("lat=40.4168&lon=-3.7038"), 404); // Madrid
});

test("planta y antigüedad: lo que no encaja queda en «No lo sé»", () => {
  for (const [c, esperado] of [["0", "baja"], ["00", "baja"], ["BJ", "baja"], ["01", "primera"], ["02", "segunda"],
    ["03", "alta"], ["11", "alta"], ["AT", "atico"], ["EN", ""], ["PR", ""], ["AL", ""], ["-1", ""], ["+1", ""], [null, ""]]) {
    assert.equal(plantaDe(c), esperado, String(c));
  }
  for (const [año, esperado] of [[1936, "50"], [1976, "31"], [1975, "50"], [1996, "21"], [2006, "11"], [2016, "6"],
    [2021, "1"], [2025, "1"], [2026, ""], [2030, ""], [null, ""], [0, ""]]) {
    assert.equal(edadDe(año, 2026), esperado, String(año));
  }
});

test("barrioEn: puntos conocidos con los contornos reales del mapa", () => {
  const leer = (f) => JSON.parse(readFileSync(new URL(`../public/data/${f}`, import.meta.url), "utf8"));
  const contornos = leer(`${leer("periodos.json")[0]}/barrios.geojson`).features;
  assert.equal(barrioEn({ lat: 41.39199623, lon: 2.16563308 }, contornos).barrio, "la Dreta de l'Eixample");
  assert.equal(barrioEn({ lat: 41.54787491, lon: 2.10707137 }, contornos).ciudad, "sbd");
  assert.equal(barrioEn({ lat: 40.4168, lon: -3.7038 }, contornos), null);
});

const EJEMPLO = { ciudad: "bcn", barrio: "1", precio: "290000", m2: "70", ascensor: "si", planta: "alta", estado: "bueno", edad: "50" };
const LUGAR = { ciudad: "bcn", barrio: 7, zona: { s_ruido: 10 } };
const VIVIENDA = { m2: 169, planta: "EN", año: 2017 };

test("al elegir un edificio se borra el ejemplo, pero no lo que ha escrito la persona", () => {
  const p = ubicar(editar(EJEMPLO, "precio", "350000"), LUGAR);
  assert.deepEqual([p.barrio, p.precio, p.m2, p.ascensor, p.planta, p.estado, p.edad], ["7", "350000", "", "", "", "", ""]);
  assert.deepEqual(p.zona, LUGAR.zona);
  const r = rellenar(p, VIVIENDA, 2026);
  assert.deepEqual([r.m2, r.planta, r.edad, r.precio], ["169", "", "6", "350000"]);
});

test("los datos de una vivienda no pasan a otra, aunque se hayan corregido", () => {
  const p = editar(rellenar(ubicar(EJEMPLO, LUGAR), VIVIENDA, 2026), "m2", "160");
  assert.equal(p.m2, "160");
  for (const q of [quitarDireccion(p), ubicar(p, LUGAR), editar(p, "barrio", "2")]) {
    assert.deepEqual([q.m2, q.planta, q.edad], ["", "", ""]);
  }
  const otro = editar(p, "barrio", "2");
  assert.deepEqual([otro.barrio, otro.zona, otro.version], ["2", null, 1]);
});

test("el índice usa la zona exacta solo si la tienen los dos pisos; el precio sigue siendo el del barrio", () => {
  const barrios = [{ id: 1, s_ruido: 50 }, { id: 2, s_ruido: 50 }];
  const hoy = (eur_m2) => ({ eur_m2, ventas: 99, m2: 70 });
  const precios = { barrios: { 1: { ciudad: "bcn", hoy: hoy(4000) }, 2: { ciudad: "bcn", hoy: hoy(5000) } } };
  const a = { ...EJEMPLO, zona: { s_ruido: 90 } };
  const b = { ...EJEMPLO, barrio: "2", zona: { s_ruido: 10 } };
  const soloRuido = Object.fromEntries(Object.keys(PESOS_IGUALES).map((f) => [f, f === "ruido" ? 3 : 0]));
  const f = (x, y) => indice(x, y, barrios, precios, soloRuido);
  assert.deepEqual([f(a, b).nivel, f(a, b).A, f(a, b).B, f(a, b).mejor], ["zona", 90, 10, "A"]);
  const mixto = f(a, { ...b, zona: null });
  assert.deepEqual([mixto.nivel, mixto.A, mixto.B], ["barrio", 50, 50]);
  assert.equal(f(a, b).notas.A.precio, 100);
  assert.equal(valorHoy(a, precios).central, valorHoy({ ...a, zona: null }, precios).central);
});
