// Tests del comparador de pisos. Ejecutar: cd web && npm test
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  ACIERTO_SUBIDA_PASADA, FACTORES, OPCIONES, PESOS_IGUALES, RANGO, TESIS, ajustes, cambios, compararEvolucion,
  euros, evolucion, indice, miles, notasDe, pct, validar, siSeRepitiera, valorHoy,
} from "../src/comparador.js";

const T17 = JSON.parse(readFileSync(new URL("../../docs/resultados_piso.json", import.meta.url))).pisos;

const leer = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");
const cerca = (a, b, tol = 1e-9) => assert.ok(Math.abs(a - b) < tol, `${a} ≠ ${b}`);

const serie = (inicio, subida) =>
  Object.fromEntries(Array.from({ length: 13 }, (_, i) => [2013 + i, inicio * (1 + subida) ** i]));
const hoy = (eur_m2) => ({ eur_m2, ventas: 100, m2: 70, desde: "2025-07-01", hasta: "2026-06-30" });
const PRECIOS = {
  ciudades: { bcn: { hoy: hoy(5000), serie: serie(2600, 0.05) }, sbd: { hoy: hoy(2400), serie: serie(1400, 0.04) } },
  barrios: {
    1: { ciudad: "bcn", hoy: hoy(4000), serie: serie(2000, 0.06) },
    2: { ciudad: "bcn", hoy: hoy(6000), serie: serie(3000, 0.03) },
    3: { ciudad: "bcn", hoy: null, serie: { 2013: 1000, 2014: 1100 } },
  },
};
const n = (id, ciudad, v) => ({ id, ciudad, barrio: `b${id}`, ...v });
const BARRIOS = [
  n(1, "bcn", { s_seguridad: 80, s_ruido: 60, s_trafico: 50, s_servicios: 40, s_entorno: 70 }),
  n(2, "bcn", { s_seguridad: 20, s_ruido: 60, s_trafico: 50, s_servicios: 90, s_entorno: 30 }),
  n(3, "bcn", { s_seguridad: 50 }),
  n(8, "sbd", { s_servicios: 80 }),
  n(9, "sbd", { s_servicios: 50 }),
];
const piso = (barrio, ciudad = "bcn", mas = {}) =>
  ({ ciudad, barrio: String(barrio), precio: "300000", m2: "70", ascensor: "", planta: "", estado: "", edad: "", ...mas });

test("validar: campos vacíos, texto o valores fuera de rango", () => {
  assert.deepEqual(validar(piso(1)), {});
  for (const precio of ["", " ", "abc", "-5", "0", "99999999"]) assert.ok(validar(piso(1, "bcn", { precio })).precio, precio);
  for (const m2 of ["", "0", "-70", "9999"]) assert.ok(validar(piso(1, "bcn", { m2 })).m2, m2);
});

test("los coeficientes coinciden con la tabla 1.5 (modelo 4) de la tesis", () => {
  const coef = (c) => Object.fromEntries(OPCIONES[c].valores.map((v) => [v.id, v.coef]));
  assert.deepEqual(coef("ascensor"), { si: 0.076, no: 0 });
  assert.deepEqual(coef("planta"), { baja: 0, primera: 0.033, segunda: 0.039, alta: 0.047, atico: 0.057 });
  assert.deepEqual(coef("estado"), { muy_malo: 0, malo: 0.091, normal: 0.169, bueno: 0.233, muy_bueno: 0.27 });
  assert.deepEqual(coef("edad"), { 50: 0, 31: 0.023, 21: 0.063, 11: 0.082, 6: 0.11, 1: 0.147, nuevo: 0.253 });
  assert.deepEqual(TESIS, { superficie: -5.024, aticoConAscensor: 0.032 });
  for (const { valores } of Object.values(OPCIONES)) cerca(valores.reduce((s, v) => s + v.peso, 0), 1, 0.01);
});

test("ajustes: un piso medio no cambia y los efectos son relativos a la media", () => {
  assert.deepEqual(ajustes(piso(1), 70).map((a) => [a.campo, a.log]), [["m2", 0]]);
  const log = (mas, campo) => ajustes(piso(1, "bcn", mas), 70).find((a) => a.campo === campo).log;
  cerca(log({ ascensor: "si" }, "ascensor") - log({ ascensor: "no" }, "ascensor"), 0.076);
  assert.ok(log({ ascensor: "si" }, "ascensor") > 0 && log({ ascensor: "no" }, "ascensor") < 0);
  cerca(log({ planta: "atico", ascensor: "si" }, "planta") - log({ planta: "atico" }, "planta"), 0.032);
  assert.ok(log({ m2: "40" }, "m2") > 0 && log({ m2: "120" }, "m2") < 0); // los pequeños, más caros por m²
  for (const { valores } of Object.values(OPCIONES)) { // la media ponderada de los efectos es 0
    const m = valores.reduce((s, v) => s + v.coef * v.peso, 0) / valores.reduce((s, v) => s + v.peso, 0);
    cerca(valores.reduce((s, v) => s + (v.coef - m) * v.peso, 0), 0);
  }
});

test("valorHoy: precio real del barrio; null sin ventas; Sabadell, sin rango", () => {
  const v = valorHoy(piso(1), PRECIOS);
  cerca(v.central, 280000, 1e-6);
  cerca(v.precioVsCentral, (300 / 280 - 1) * 100, 1e-6);
  // El rango es el elegido en T17, y su acierto no se redondea al alza.
  const { rango_D_log: log, elegido, cobertura_elegido_con_registradores_2018: cobertura } = T17.rango_comparador;
  assert.equal(elegido, "D");
  cerca(Math.log(v.rango[0] / v.central), log[0]);
  cerca(Math.log(v.rango[1] / v.central), log[1]);
  assert.equal(RANGO.acierto, Math.floor(cobertura));
  assert.equal(RANGO.anuncios, T17.comparador_con_registradores_2018.pisos);
  assert.equal(valorHoy(piso(3), PRECIOS), null);
  assert.equal(valorHoy(piso(99), PRECIOS), null);
  const s = valorHoy(piso(8, "sbd"), PRECIOS);
  assert.deepEqual([s.nivel, s.rango], ["ciudad", null]);
  cerca(s.central, 168000, 1e-6);
});

test("evolución: solo periodos reales y con un mínimo de 5", () => {
  const c = cambios({ 2013: 100, 2014: 110, 2016: 121 }, 1);
  assert.deepEqual(c.map((x) => [x.desde, x.hasta]), [[2013, 2014]]); // el hueco de 2015 no se rellena
  const e = evolucion(serie(100, 0.05), 3);
  assert.deepEqual([e.n, e.desde, e.hasta], [10, 2013, 2025]);
  cerca(e.mediana, (1.05 ** 3 - 1) * 100, 1e-6);
  assert.equal(evolucion({ 2013: 1, 2014: 2, 2015: 3 }, 1), null);
});

test("compararEvolucion: mismos periodos, y misma serie si es el mismo barrio o Sabadell", () => {
  const f = (a, b) => compararEvolucion(a, b, PRECIOS, 3);
  assert.deepEqual(f(piso(1), piso(2)), { n: 10, A: 10, B: 0, mas: "A" });
  assert.deepEqual(f(piso(2), piso(1)), { n: 10, A: 0, B: 10, mas: "B" });
  assert.deepEqual(f(piso(1), piso(1)), { misma: true });
  assert.deepEqual(f(piso(8, "sbd"), piso(9, "sbd")), { misma: true });
  assert.equal(f(piso(1), piso(8, "sbd")).mas, "A"); // barrio frente a la media de Sabadell
  assert.equal(f(piso(1), piso(3)), null);
});

test("índice: pesos iguales, pesos del usuario y factores comunes", () => {
  const f = (a, b, pesos = PESOS_IGUALES) => indice(a, b, BARRIOS, PRECIOS, pesos);
  assert.deepEqual(notasDe(piso(1), BARRIOS, PRECIOS).precio, 100); // el más barato con dato
  assert.deepEqual(notasDe(piso(2), BARRIOS, PRECIOS).precio, 0);
  const r = f(piso(1), piso(2));
  assert.equal(r.usados.length, 6);
  cerca(r.A, (80 + 60 + 50 + 40 + 70 + 100) / 6);
  assert.equal(r.mejor, "A");
  const soloServicios = { ...Object.fromEntries(Object.keys(FACTORES).map((k) => [k, 0])), servicios: 5 };
  assert.equal(f(piso(1), piso(2), soloServicios).mejor, "B"); // las prioridades cambian el resultado
  assert.deepEqual(f(piso(1), piso(3)).usados, ["seguridad"]);
  assert.deepEqual(f(piso(8, "sbd"), piso(9, "sbd")).usados, ["servicios"]);
  assert.equal(f(piso(1), piso(8, "sbd")).motivo, "ciudades");
  assert.equal(f(piso(8, "sbd"), piso(9, "sbd"), { ...PESOS_IGUALES, servicios: 0 }).motivo, "pesos");
  assert.equal(f(piso(1), piso(1)).mejor, null);
  // 44,4 y 48,6 se ven como 44 y 49: el resultado tiene que coincidir con lo que se ve.
  const justo = [n(1, "bcn", { s_ruido: 44.4 }), n(2, "bcn", { s_ruido: 48.6 })];
  assert.equal(indice(piso(1), piso(2), justo, { barrios: {} }, PESOS_IGUALES).mejor, "B");
});

test("el índice no usa la subida pasada ni el alquiler", () => {
  assert.deepEqual(Object.keys(FACTORES), ["seguridad", "ruido", "trafico", "servicios", "entorno", "precio"]);
});

test("el acierto que se muestra es el de la prueba T13", () => {
  const r = JSON.parse(readFileSync(new URL("../../docs/resultados_prueba.json", import.meta.url), "utf8"));
  for (const [h, v] of Object.entries(ACIERTO_SUBIDA_PASADA)) {
    assert.equal(r.barcelona.find((x) => x.horizonte === Number(h)).metodos.C.parejas_pct, v);
  }
});

test("los precios exportados usan los mismos barrios que el mapa", () => {
  const precios = JSON.parse(leer("public/data/comparador.json"));
  const [periodo] = JSON.parse(leer("public/data/periodos.json"));
  const mapa = JSON.parse(leer(`public/data/${periodo}/barrios.geojson`)).features.map((f) => f.properties);
  const bcn = mapa.filter((b) => b.ciudad === "bcn").map((b) => String(b.id)).sort();
  assert.deepEqual(Object.keys(precios.barrios).sort(), bcn);
  assert.ok(mapa.some((b) => b.ciudad === "sbd"));
  for (const x of [...Object.values(precios.barrios), ...Object.values(precios.ciudades)]) {
    if (x.hoy) assert.ok(x.hoy.ventas >= precios.min_ventas);
  }
  for (const b of ["Sant Andreu", "la Vila de Gràcia"]) assert.ok(mapa.some((x) => x.barrio === b), b);
});

test("los avisos se ven arriba, junto al resultado y en el método", () => {
  const t = leer("src/Comparador.jsx");
  assert.match(t, /Todavía no hay una predicción validada/);
  assert.match(t, /orientativo, no es una predicción/);
  assert.match(t, /Todavía no hay un modelo validado/);
  assert.match(t, /No indica cuál subirá más/);
});

test("formatos en español", () => {
  assert.equal(euros(5000), "5.000 €");
  assert.equal(miles(291499), "291.000 €");
  assert.equal(pct(11.2), "+11 %");
  assert.equal(pct(-3.6), "−4 %");
  assert.equal(pct(-0.2), "0 %");
});

test("tamaño: fórmula exacta de la tesis (I.17, θ = 1), no la aproximación 1/S", () => {
  const log = (m2) => ajustes({ m2 }, 70).find((a) => a.campo === "m2").log;
  for (const m2 of [15, 50, 90]) {
    assert.ok(Math.abs(log(m2) - -5.024 * (Math.log(m2 / (1 + m2)) - Math.log(70 / 71))) < 1e-12);
  }
  assert.equal(((Math.exp(log(15)) - 1) * 100).toFixed(1), "28.8"); // con 1/S salía 30,1
});

test("precio muy distinto de la estimación: se avisa y no se calcula una ganancia falsa", () => {
  const v = (precio) => valorHoy({ ...piso(8, "sbd"), precio: String(precio) }, PRECIOS); // estimación: 168.000 €
  const e = { min: -10, mediana: 10, max: 20 };
  assert.deepEqual([111000, 113000, 251000, 253000].map((p) => v(p).muyDistinto), [true, false, false, true]);
  assert.equal(siSeRepitiera(v(60000), e), null);
  assert.equal(siSeRepitiera(v(150000), null), null);
  assert.equal(siSeRepitiera(null, e), null);
  // Parte de los 150.000 € que se pagarían, no de los 168.000 € estimados.
  const f = siSeRepitiera(v(150000), e);
  cerca(f.min, 135000, 1e-6);
  cerca(f.mediana, 165000, 1e-6);
  cerca(f.max, 180000, 1e-6);
});
