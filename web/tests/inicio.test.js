import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { siluetas } from "../src/siluetas.js";

test("siluetas: el norte queda arriba, sin deformar, y acepta varios polígonos", () => {
  const cuadro = (x, y) => [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]];
  const s = siluetas([
    { properties: { id: 1 }, geometry: { type: "Polygon", coordinates: cuadro(0, 59.5) } },
    { properties: { id: 2 }, geometry: { type: "MultiPolygon", coordinates: [cuadro(0, 59.5), cuadro(0, 59.5)] } },
  ], 100);
  assert.equal(s.alto, 200); // a 60° de latitud, un grado de longitud mide la mitad
  assert.ok(s.zonas[0].d.startsWith("M0.0 200.0L100.0 200.0L100.0 0.0"));
  assert.equal(s.zonas[1].d.split("M").length - 1, 2);
});

test("siluetas: los 73 barrios reales de Barcelona tienen un trazado válido", () => {
  const leer = (f) => JSON.parse(readFileSync(new URL(`../public/data/${f}`, import.meta.url)));
  const geo = leer(`${leer("periodos.json")[0]}/barrios.geojson`);
  const s = siluetas(geo.features.filter((f) => f.properties.ciudad === "bcn"));
  assert.equal(s.zonas.length, 73);
  assert.ok(s.zonas.every((z) => /^M[\d. LMZ]+Z$/.test(z.d)));
});
