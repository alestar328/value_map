// Tests del informe de precios. Ejecutar: cd web && npm test
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { PDFDocument } from "pdf-lib";
import { AVISOS, MARCA, datosInforme, fraseCiudad, mesAño } from "../src/informe.js";
import { informePdf } from "../src/informe_pdf.js";
import { limpiar } from "../src/pdf_util.js";

const leer = (f) => readFileSync(new URL(`../${f}`, import.meta.url), "utf8");
const json = (f) => JSON.parse(leer(f));
const hoy = (eur_m2) => ({ eur_m2, ventas: 100, m2: 70, desde: "2025-07-01", hasta: "2026-06-30" });
const PRECIOS = {
  min_ventas: 30, fuente: "Fuente", url: "https://example.com", generado: "2026-11-29T20:00:00+01:00",
  ciudades: {
    bcn: { hoy: hoy(5000), serie: { 2020: 4000, 2021: 4000, 2022: 4200, 2023: 4300, 2024: 4400, 2025: 4800 } },
    sbd: { hoy: hoy(2400), serie: { 2024: 2000, 2025: 2300 } },
  },
  barrios: {
    1: { ciudad: "bcn", hoy: hoy(4000), serie: { 2020: 4000, 2022: 3000, 2024: 3300, 2025: 3168 } },
    2: { ciudad: "bcn", hoy: null, serie: { 2020: 999 } },
  },
};
const barrio = (id, ciudad = "bcn") => ({ id, ciudad, barrio: `Barrio ${id}` });

test("barrio con precio: se compara con la ciudad y los huecos no se rellenan", () => {
  const d = datosInforme(barrio(1), PRECIOS);
  assert.equal(d.nivel, "barrio");
  assert.equal(d.motivo, null);
  assert.equal(fraseCiudad(d), "Un 20 % por debajo de la media de Barcelona");
  assert.deepEqual(d.años.map((a) => a.zona), [4000, null, 3000, null, 3300, 3168]);
  assert.deepEqual(d.cambios.map((c) => [c.desde, c.zona == null ? null : Math.round(c.zona)]),
    [[2024, -4], [2022, 6], [2020, -21]]); // 5 años y "desde el principio" coinciden: una sola fila
});

test("sin precio del barrio o en Sabadell: solo cifras de la ciudad, y se avisa", () => {
  for (const [b, precio, ciudad] of [[barrio(2), 5000, "Barcelona"], [barrio(99), 5000, "Barcelona"], [barrio(8, "sbd"), 2400, "Sabadell"]]) {
    const d = datosInforme(b, PRECIOS);
    assert.deepEqual([d.nivel, d.hoy.eur_m2, d.vsCiudad], ["ciudad", precio, null]);
    assert.ok(d.motivo && d.ambito.includes(ciudad));
    assert.ok(d.años.every((a) => a.zona !== 999 && a.ciudad === null));
  }
});

test("el PDF conserva el signo menos: −4 % no puede salir como 4 %", () => {
  assert.equal(limpiar("−4 %"), "-4 %");
});

test("todos los barrios generan un PDF de una sola página con la marca", async () => {
  const precios = json("public/data/comparador.json");
  const [periodo] = json("public/data/periodos.json");
  const barrios = json(`public/data/${periodo}/barrios.geojson`).features.map((f) => f.properties);
  assert.equal(barrios.length, 113);
  for (const b of barrios) {
    const doc = await PDFDocument.load(await informePdf(datosInforme(b, precios), MARCA));
    assert.equal(doc.getPageCount(), 1, b.barrio);
    assert.equal(doc.getAuthor(), "Tu inmobiliaria");
  }
});

test("los avisos están y el informe no usa la tesis ni las notas de zona", () => {
  const t = AVISOS.join(" ");
  for (const a of [/no el valor de un piso concreto/, /no indica lo que pasará/, /no evalúa la calidad/, /No es una tasación/]) {
    assert.match(t, a);
  }
  for (const f of ["src/informe.js", "src/informe_pdf.js", "src/Informe.jsx"]) {
    assert.doesNotMatch(leer(f), /TESIS|valorHoy|ajustes\(|indice\(|s_total/, f);
  }
  assert.equal(mesAño("2026-06-30"), "junio de 2026");
});
