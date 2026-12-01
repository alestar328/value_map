// Evolución de 3 viviendas tipo de 70 m² con un precio inicial similar (1 página A4).
// Uso: node scripts/evolucion_viviendas.mjs  → data/interim/evolucion_viviendas.html (imprimir a PDF con Chrome)
//
// Regla, fijada antes de ver cuánto subió cada barrio: entre los de Barcelona con todos los años
// (2013-2025), los 3 cuyo €/m² de 2013 está más cerca de la media de la ciudad. No se cambian.
// Comparación: todos los barrios con serie completa y precio de 2013 a ±10 % de esa media.
import fs from "node:fs";
import { pathToFileURL } from "node:url";

const R = new URL("../", import.meta.url);
const leer = (f) => JSON.parse(fs.readFileSync(new URL(f, R), "utf8"));
export const M2 = 70, INICIO = 2013, FIN = 2025, CERCA = 0.1;
const AÑOS = Array.from({ length: FIN - INICIO + 1 }, (_, i) => INICIO + i);

/** La fórmula de evolución de T17 (exploratoria; no está en la herramienta). Solo usa datos hasta t. */
export function estimar(barrio, ciudad, t, h) {
  const g = (ciudad[t] / ciudad[t - 3]) ** (1 / 3) - 1;
  const relacion = [0, 1, 2].reduce((s, k) => s + barrio[t - k] / ciudad[t - k], 0) / 3;
  return ciudad[t] * relacion * (1 + g / 2) ** h;
}

export function calcular() {
  const precios = leer("web/public/data/comparador.json");
  const periodo = leer("web/public/data/periodos.json")[0];
  const nombres = Object.fromEntries(leer(`web/public/data/${periodo}/barrios.geojson`).features
    .filter((f) => f.properties.ciudad === "bcn").map((f) => [f.properties.id, f.properties.barrio]));
  const ciudad = precios.ciudades.bcn.serie;
  const lista = Object.entries(precios.barrios)
    .filter(([, b]) => b.ciudad === "bcn" && AÑOS.every((a) => b.serie[a]))
    .map(([id, { serie }]) => ({
      nombre: nombres[id], serie,
      distancia: Math.abs(serie[INICIO] / ciudad[INICIO] - 1),
      subida: serie[FIN] / serie[INICIO] - 1,
      estimado: estimar(serie, ciudad, 2022, 3),
    }))
    .sort((a, b) => a.distancia - b.distancia);
  const grupo = lista.filter((b) => b.distancia <= CERCA).sort((a, b) => a.subida - b.subida);
  const m = grupo.length >> 1;
  return {
    precios, ciudad, completos: lista.length, casos: lista.slice(0, 3),
    grupo: {
      n: grupo.length, min: grupo[0], max: grupo.at(-1),
      mediana: grupo.length % 2 ? grupo[m].subida : (grupo[m - 1].subida + grupo[m].subida) / 2,
    },
    subidaCiudad: ciudad[FIN] / ciudad[INICIO] - 1,
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const r = calcular();
  const { casos, ciudad, grupo } = r;
  const general = leer("docs/resultados_piso.json").evolucion["3_años"].error_medio;
  if (!casos.every((c) => c.subida > grupo.mediana)) throw new Error("Los resultados han cambiado: revisar los textos.");

  // Estimaciones hechas 3 años antes, con los mismos años de partida que T17 (2018-2022).
  const DESTINOS = [2021, 2022, 2023, 2024, 2025];
  for (const c of casos) {
    c.pruebas = DESTINOS.map((a) => {
      const real = c.serie[a], vm = estimar(c.serie, ciudad, a - 3, 3), igual = c.serie[a - 3];
      return { a, real, vm, dif: vm / real - 1, difIgual: igual / real - 1 };
    });
  }
  const media = (l) => l.reduce((s, v) => s + Math.abs(v), 0) / l.length * 100;
  const todas = casos.flatMap((c) => c.pruebas);
  const errVM = media(todas.map((p) => p.dif)), errIgual = media(todas.map((p) => p.difIgual));
  const bajas = todas.filter((p) => p.dif < 0).length;

  const AZUL = "#1757ac", NARANJA = "#c2570c";
  const eur = (v) => `${(Math.round((v * M2) / 1000) * 1000).toLocaleString("es-ES", { useGrouping: "always" })} €`;
  const mil = (v) => Math.round((v * M2) / 1000);
  const pct = (v) => { const n = Math.round(v * 100); return `${n < 0 ? "−" : n > 0 ? "+" : ""}${Math.abs(n)} %`; };
  const n1 = (v) => v.toLocaleString("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 1, useGrouping: "always" });

  // Un gráfico por vivienda, todos con la misma escala
  const MAX = 450000;
  const grafico = (c) => {
    const [W, H, IZ, DE, AR, AB] = [222, 165, 38, 10, 10, 20];
    const x = (a) => IZ + ((a - INICIO) / (FIN - INICIO)) * (W - IZ - DE);
    const y = (v) => H - AB - (v / MAX) * (H - AR - AB);
    const linea = (l) => l.map(([a, v]) => `${x(a).toFixed(1)},${y(v * M2).toFixed(1)}`).join(" ");
    return `<figure><figcaption><b>${c.nombre}</b></figcaption><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${c.nombre}: precio real y estimación de Value Map">
    ${[0, 200, 400].map((v) => `<line x1="${IZ}" x2="${W - DE}" y1="${y(v * 1000)}" y2="${y(v * 1000)}" stroke="#dfe6ee"/><text x="${IZ - 5}" y="${y(v * 1000) + 3}" text-anchor="end">${v ? `${v} mil` : "0 €"}</text>`).join("")}
    ${[2013, 2017, 2021, 2025].map((a) => `<text x="${x(a)}" y="${H - 5}" text-anchor="${a === FIN ? "end" : "middle"}">${a}</text>`).join("")}
    <polyline points="${linea(AÑOS.map((a) => [a, c.serie[a]]))}" fill="none" stroke="${AZUL}" stroke-width="2" stroke-linejoin="round"/>
    <polyline points="${linea(c.pruebas.map((p) => [p.a, p.vm]))}" fill="none" stroke="${NARANJA}" stroke-width="2" stroke-dasharray="4 3"/>
    ${c.pruebas.map((p) => `<circle cx="${x(p.a)}" cy="${y(p.vm * M2)}" r="4" fill="${NARANJA}" stroke="#fff" stroke-width="1.2"/>`).join("")}
    <circle cx="${x(FIN)}" cy="${y(c.serie[FIN] * M2)}" r="4" fill="${AZUL}" stroke="#fff" stroke-width="1.2"/></svg></figure>`;
  };

  const menor = (a, b, t) => (a < b ? `<b>${t} · menor error</b>` : t);
  const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Tres viviendas: precio real y Value Map</title><style>
@page { size: A4; margin: 0 } * { box-sizing: border-box } body { margin: 0; font: 10pt/1.38 "Segoe UI", system-ui, sans-serif; color: #14202e; -webkit-print-color-adjust: exact; print-color-adjust: exact }
.pag { width: 210mm; height: 296.5mm; padding: 11mm 15mm; position: relative; overflow: hidden }
h1 { font-size: 20pt; line-height: 1.15; letter-spacing: -.02em; margin: 0 0 1mm } h2 { font-size: 12.5pt; margin: 3mm 0 1mm } p { margin: 0 0 1.5mm } .sub, small { color: #566272 }
.aviso { background: #fff4d6; border-radius: 3mm; padding: 2mm 4mm; margin: 2mm 0 3mm }
.graf { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm } figure { margin: 0 } figcaption { font-size: 9.3pt } svg { width: 100%; display: block } svg text { font-size: 9px; fill: #566272 }
.ley { font-size: 9pt; margin: 1mm 0 } .ley i { display: inline-block; width: 7mm; border-top: 2px solid ${AZUL}; vertical-align: middle; margin-right: 1mm } .ley i.e { border-top: 2px dashed ${NARANJA}; margin-left: 5mm }
table { width: 100%; border-collapse: collapse; font-size: 9.2pt; margin: 1mm 0 1.5mm } th, td { padding: 1.1mm 1.5mm; border-bottom: 1px solid #dfe6ee; text-align: right; font-variant-numeric: tabular-nums } th:first-child { text-align: left } thead th { color: #566272; font-size: 8.5pt } tbody th { font-weight: 500 } td { white-space: nowrap } td small { display: block; font-size: 8pt } .vm { background: #fdf2ea }
ul { margin: 0; padding-left: 5mm } li { margin-bottom: .8mm }
footer { position: absolute; left: 15mm; right: 15mm; bottom: 7mm; font-size: 7.6pt; line-height: 1.35; color: #566272; border-top: 1px solid #dfe6ee; padding-top: 1.5mm }
</style></head><body><section class="pag">
  <h1>Tres viviendas: precio real y Value Map</h1>
  <p class="sub">Partieron de un precio similar en ${INICIO} · Barcelona, ${INICIO}-${FIN}</p>
  <p class="aviso"><b>Son viviendas tipo de ${M2} m², no pisos concretos vendidos dos veces.</b> «Real» es ${M2} × el precio medio por m² de
  las ventas del barrio. «Value Map» es una <b>fórmula de prueba que no está en la herramienta</b> y no pasó la prueba general.</p>
  <div class="graf">${casos.map(grafico).join("")}</div>
  <p class="ley"><i></i>Precio medio real <i class="e"></i>Value Map: cada punto se calculó solo con datos de hasta 3 años antes</p>

  <table><thead><tr><th>Vivienda tipo de ${M2} m²</th><th>Real ${INICIO}</th><th>Real 2022</th><th>Real ${FIN}</th><th>Tesis para ${FIN}</th><th>Value Map para ${FIN}</th></tr></thead><tbody>
  ${casos.map((c) => `<tr><th>${c.nombre}</th><td>${eur(c.serie[INICIO])}</td><td>${eur(c.serie[2022])}</td><td><b>${eur(c.serie[FIN])}</b><small>${pct(c.subida)} desde ${INICIO}</small></td><td>No lo calcula</td><td class="vm">${eur(c.estimado)}<small>${pct(c.estimado / c.serie[FIN] - 1)} frente al real</small></td></tr>`).join("")}
  </tbody></table>

  <h2>Real y Value Map, año a año (en miles de €)</h2>
  <table><thead><tr><th>Real → Value Map (calculado 3 años antes)</th>${DESTINOS.map((a) => `<th>${a}</th>`).join("")}</tr></thead><tbody>
  ${casos.map((c) => `<tr><th>${c.nombre}</th>${c.pruebas.map((p) => `<td>${mil(p.real)} → <b>${mil(p.vm)}</b><small>${pct(p.dif)}</small></td>`).join("")}</tr>`).join("")}
  </tbody></table>

  <h2>¿Cuánto falla?</h2>
  <table><thead><tr><th>Error medio a 3 años</th><th>Estas 3 viviendas (${todas.length} estimaciones)</th><th>Prueba general (unos 60 barrios por año)</th></tr></thead><tbody>
  <tr class="vm"><th>Value Map (fórmula de prueba)</th><td>${menor(errVM, errIgual, `${n1(errVM)} %`)}</td><td>${menor(general.value_map, general.sin_cambio, `${n1(general.value_map)} %`)}</td></tr>
  <tr><th>Suponer que el precio no cambia</th><td>${menor(errIgual, errVM, `${n1(errIgual)} %`)}</td><td>${menor(general.sin_cambio, general.value_map, `${n1(general.sin_cambio)} %`)}</td></tr>
  </tbody></table>
  <p>En estas viviendas, Value Map se quedó por debajo del precio real en <b>${bajas} de ${todas.length}</b> estimaciones. <b>Para valorar la
  fórmula, cuenta la prueba general:</b> tres barrios son pocos.</p>

  <h2>Cómo leerlo</h2>
  <ul>
    <li><b>Los barrios no se eligieron por su resultado:</b> de los ${r.completos} con todos los años, son los 3 con el precio de ${INICIO} más cercano a la media
    de la ciudad. Aun así, subieron más que la mediana (${pct(grupo.mediana)}; de ${pct(grupo.min.subida)} a ${pct(grupo.max.subida)}) de los ${grupo.n} con un precio inicial similar (±${CERCA * 100} %).</li>
    <li><b>No mide el error del comparador actual,</b> que no predice precios futuros. Su estimación de hoy parte de la media del barrio: compararla con
    esa misma media no demostraría que acierta.</li>
    <li><b>La prueba es exploratoria:</b> ya conocíamos los datos. No demuestra que acierte en el futuro.</li>
  </ul>
  <footer>Fuente: ${r.precios.fuente}. Vivienda usada; años con ${r.precios.min_ventas} ventas o más en el barrio. Tesis: J. M. Raya Vílchez, Universitat de Barcelona
  (1998-2001). Precios redondeados a miles, sin descontar la inflación ni incluir impuestos, gastos o reformas. No es una tasación, una predicción ni un consejo financiero.</footer>
</section></body></html>`;
  fs.writeFileSync(new URL("data/interim/evolucion_viviendas.html", R), html);
  console.log(JSON.stringify({ errVM, errIgual, bajas, casos: casos.map((c) => [c.nombre, c.pruebas.map((p) => `${p.a}: ${mil(p.real)}→${mil(p.vm)} (${pct(p.dif)}; sin cambio ${pct(p.difIgual)})`)]) }, null, 1));
}
