import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { dudas, pasos } from "../src/guia.js";

const PAISES = ["es", "pe"];
const codigo = (f) => readFileSync(new URL(`../src/${f}`, import.meta.url), "utf8");

test("guía: cada sección y país tiene pasos completos, sin selectores repetidos", () => {
  for (const pais of PAISES) {
    for (const s of ["mapa", "comparar"]) {
      const p = pasos(s, pais);
      assert.ok(p.length >= 5, `${s}/${pais}`);
      assert.ok(p.every((x) => x.sel && x.titulo && x.texto.length > 20), `${s}/${pais}`);
      assert.equal(new Set(p.map((x) => x.sel)).size, p.length, `${s}/${pais}`);
      assert.ok(!p[0].opcional, "el primer paso siempre se ve");
    }
  }
  // Lima no tiene prioridades; España sí.
  assert.ok(!pasos("comparar", "pe").some((x) => x.sel === ".comp-prioridades"));
  assert.ok(pasos("comparar", "es").some((x) => x.sel === ".comp-prioridades"));
});

test("guía: los selectores existen en el código de cada pantalla", () => {
  const fuentes = {
    mapa: ["App.jsx", "Buscador.jsx", "Raiz.jsx", "SelectorPais.jsx"].map(codigo).join("\n"),
    comparar: ["Comparador.jsx", "ComparadorLima.jsx", "DireccionPiso.jsx"].map(codigo).join("\n"),
  };
  for (const pais of PAISES) {
    for (const [s, texto] of Object.entries(fuentes)) {
      for (const { sel } of pasos(s, pais)) {
        for (const clase of sel.match(/\.[\w-]+/g)) {
          const nombre = clase.slice(1).replace(/^piso-A$/, "piso-"); // la clase se forma con el id
          assert.ok(texto.includes(nombre), `${s}/${pais}: ${clase}`);
        }
      }
    }
  }
});

test("dudas: no revelan el método interno ni datos confidenciales", () => {
  for (const pais of PAISES) {
    const texto = JSON.stringify(dudas(pais));
    for (const prohibido of [
      /Raya|tesis|idealista|coeficiente|logaritm|percentil|regresi|fórmula|\bT\d{1,2}\b/i,
      /\d+[.,]\d+ ?%/, // porcentajes con decimales (resultados internos)
      /80 %/, // el rango se describe con el 75 %, nunca con el 80 %
      /Supabase|Overpass|\bH3\b|Vercel/i,
    ]) assert.doesNotMatch(texto, prohibido, pais);
    const temas = dudas(pais);
    assert.ok(temas.length >= 4);
    assert.ok(temas.every((g) => g.dudas.length && g.dudas.every((d) => d.p.endsWith("?") && d.r.length)));
  }
  assert.match(JSON.stringify(dudas("pe")), /Photon/);
  assert.doesNotMatch(JSON.stringify(dudas("pe")), /Registradores|Catastro|Sabadell/);
});

test("guía y ayuda: no guardan nada en el navegador", () => {
  for (const f of ["Guia.jsx", "Ayuda.jsx", "guia.js"]) {
    const sinComentarios = codigo(f).replace(/\/\/.*|\/\*[\s\S]*?\*\//g, "");
    assert.doesNotMatch(sinComentarios, /localStorage|sessionStorage|document\.cookie|indexedDB/, f);
  }
});
