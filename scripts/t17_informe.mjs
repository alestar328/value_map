// T17 · Comparativa en HTML (2 páginas A4) a partir de los resultados de t17_prueba_piso.py.
// Uso: node scripts/t17_informe.mjs  → data/interim/comparativa.html (se imprime a PDF con Chrome)
import fs from "node:fs";

const R = new URL("../", import.meta.url);
const leer = (f) => JSON.parse(fs.readFileSync(new URL(f, R), "utf8"));
const { pisos, evolucion } = leer("docs/resultados_piso.json");
const casos = leer("data/interim/t17_casos.json");

const n1 = (v) => v.toLocaleString("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const n2 = (v) => v.toLocaleString("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const ent = (v) => Math.round(v).toLocaleString("es-ES", { useGrouping: "always" });
const eur = (v) => `${ent(Math.round(v / 1000) * 1000)} €`;
const dif = (a, b) => {
  const r = Math.round((a / b - 1) * 100);
  return `${r > 0 ? "+" : r < 0 ? "−" : ""}${Math.abs(r)} %`;
};
const AZUL = "#1757ac", NARANJA = "#c2570c", GRIS = "#8c99a8";

// --- Gráficos ---
function grafico(c, max) {
  const [w, h, iz, ar, ab] = [222, 150, 36, 12, 20];
  const x = (a) => iz + ((a - 2013) / 12) * (w - iz - 10);
  const y = (v) => h - ab - (v / max) * (h - ar - ab);
  const pts = Object.entries(c.serie).map(([a, v]) => [x(+a), y(v)]);
  const marcas = [0, 200000, 400000].map((v) =>
    `<line x1="${iz}" x2="${w - 10}" y1="${y(v)}" y2="${y(v)}" stroke="#dfe6ee"/><text x="${iz - 5}" y="${y(v) + 3}" text-anchor="end">${v ? `${v / 1000} mil` : "0 €"}</text>`).join("");
  const años = [2013, 2019, 2025].map((a) => `<text x="${x(a)}" y="${h - 5}" text-anchor="middle">${a}</text>`).join("");
  const vm = c.para_2025_desde_2022[2];
  return `<figure><figcaption><b>${c.barrio}</b> <span>${c.puesto}</span></figcaption>
  <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${c.barrio}: evolución real y estimación para 2025">${marcas}${años}
  <polyline points="${pts.map((p) => p.map((v) => v.toFixed(1)).join()).join(" ")}" fill="none" stroke="${AZUL}" stroke-width="2" stroke-linejoin="round"/>
  <line x1="${x(2022)}" y1="${y(c.serie[2022])}" x2="${x(2025)}" y2="${y(vm)}" stroke="${NARANJA}" stroke-width="2" stroke-dasharray="4 3"/>
  <circle cx="${x(2025)}" cy="${y(c.serie[2025])}" r="4" fill="${AZUL}" stroke="#fff" stroke-width="1.5"/>
  <circle cx="${x(2025)}" cy="${y(vm)}" r="4" fill="${NARANJA}" stroke="#fff" stroke-width="1.5"/></svg></figure>`;
}

const NOMBRES = {
  A: ["Media del barrio", "m² × precio medio"], B: ["Tesis, puesta al día", "sus efectos + precios de 2018"],
  C: ["Value Map actual", "media + ajustes de la tesis"], D: ["Value Map nuevo", "ajustes calculados con datos de 2018"],
};
const M = pisos.medidas;
const barras = Object.keys(NOMBRES).map((k) => `<div class="barra ${k === "D" ? "nuevo" : ""}">
  <span><b>${NOMBRES[k][0]}</b><small>${NOMBRES[k][1]}</small></span>
  <i><em style="width:${(M[k].error_medio / 20) * 100}%"></em></i><strong>${n1(M[k].error_medio)} %</strong></div>`).join("");

const maxSerie = 560000;
const ev = [["1 año", evolucion["1_años"]], ["3 años", evolucion["3_años"]]];
const filaEv = (nombre, k) => `<tr class="${k === "value_map" ? "nuevo" : ""}"><th>${nombre}</th>${ev.map(([, e]) => {
  const mejor = Math.min(...Object.values(e.error_medio)) === e.error_medio[k];
  return `<td>${mejor ? "<b>" : ""}${n1(e.error_medio[k])} %${mejor ? " · menor error</b>" : ""}</td>`;
}).join("")}</tr>`;

const planta = { baja: "planta baja", primera: "1.ª planta", segunda: "2.ª planta", alta: "3.ª planta o más", "": "planta sin dato" };
const errorCasos = (k) => casos.pisos.reduce((s, c) => s + Math.abs(c[k] / c.pedido - 1), 0) / casos.pisos.length * 100;
const mejoraC = (1 - M.D.error_medio / M.C.error_medio) * 100;
const mejoraB = (1 - M.D.error_medio / M.B.error_medio) * 100;
const si = (v) => (v ? '<b class="ok">✓ Sí</b>' : '<b class="no">✗ No</b>');
const cr = pisos.criterios_D;
if (cr.cumple_todo || ev.some(([, e]) => e.prometedora) || pisos.zona.aporta) {
  throw new Error("Los resultados han cambiado: hay que volver a escribir las conclusiones del informe.");
}

const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Value Map: comparativa de modelos</title><style>
@page { size: A4; margin: 0 } * { box-sizing: border-box } body { margin: 0; font: 10.5pt/1.4 "Segoe UI", system-ui, sans-serif; color: #14202e; -webkit-print-color-adjust: exact; print-color-adjust: exact }
.pag { width: 210mm; height: 296.5mm; padding: 13mm 15mm 11mm; position: relative; overflow: hidden } .pag + .pag { break-before: page }
h1 { font-size: 21pt; line-height: 1.15; letter-spacing: -.02em; margin: 0 0 2mm } h2 { font-size: 14pt; margin: 5mm 0 1.5mm } p { margin: 0 0 2mm }
.sub, small, figcaption span, .nota { color: #566272 } .nota { font-size: 8.8pt }
.clave { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; margin: 4mm 0 } .clave div { background: #eef4fb; border-radius: 3mm; padding: 3mm 3.5mm; font-size: 9.5pt } .clave b { display: block; font-size: 11pt; margin-bottom: 1mm }
.graf { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm } figure { margin: 0 } figcaption { font-size: 9.5pt } figcaption span { float: right } svg { width: 100%; display: block } svg text { font-size: 9px; fill: #566272 }
.ley { font-size: 9pt; margin: 1mm 0 2mm } .ley i { display: inline-block; width: 7mm; border-top: 2px solid ${AZUL}; vertical-align: middle; margin-right: 1mm } .ley i.e { border-top: 2px dashed ${NARANJA}; margin-left: 5mm }
table { width: 100%; border-collapse: collapse; font-size: 9.3pt; margin: 1.5mm 0 2mm } th, td { padding: 1.45mm 1.5mm; border-bottom: 1px solid #dfe6ee; text-align: right; font-variant-numeric: tabular-nums } th:first-child, td:first-child { text-align: left } thead th { color: #566272; font-size: 8.5pt } tbody th { font-weight: 500 } td small, th small { display: block; font-size: 8pt; font-weight: 400 } tr.nuevo, td.nuevo { background: #fdf2ea }
.barra { display: grid; grid-template-columns: 52mm 1fr 16mm; align-items: center; gap: 3mm; margin: 1.6mm 0; font-size: 9.8pt } .barra small { display: block; font-size: 8.3pt } .barra i { height: 4.5mm } .barra em { display: block; height: 100%; background: ${GRIS}; border-radius: 0 1mm 1mm 0 } .barra.nuevo em { background: ${NARANJA} } .barra strong { text-align: right }
.ok { color: ${AZUL} } .no { color: #a1430a } .final { background: #12366b; color: #fff; border-radius: 3mm; padding: 4mm 5mm; margin-top: 4mm } .final p:last-child { margin: 0 }
footer { position: absolute; left: 15mm; right: 15mm; bottom: 8mm; font-size: 7.6pt; line-height: 1.35; color: #566272; border-top: 1px solid #dfe6ee; padding-top: 1.5mm }
</style></head><body>
<section class="pag">
  <h1>¿Aciertan la tesis y Value Map?</h1>
  <p class="sub">Comparativa con datos reales de Barcelona · 30 de noviembre de 2026 · Uso interno</p>
  <div class="clave">
    <div><b>Precio de un piso</b>La fórmula nueva reduce el error de la actual del ${n1(M.C.error_medio)} % al ${n1(M.D.error_medio)} %. No cumple todas las condiciones: <strong>no la damos por buena</strong>.</div>
    <div><b>Evolución</b>La fórmula nueva <strong>no predice lo bastante bien</strong>. A 3 años, suponer que el precio no cambia tuvo menos error.</div>
    <div><b>Tesis</b>Estima el precio de un piso en 1998-2001. <strong>No calcula la evolución posterior a 2001.</strong></div>
  </div>

  <h2>1. Cómo ha evolucionado el precio</h2>
  <p>Precio de un <b>piso tipo de 70 m²</b>: 70 × precio medio del barrio. Es una media de ventas registradas, <b>no el
  historial de un piso</b>. Son los barrios más barato, mediano y más caro de 2018 con todos los años.</p>
  <div class="graf">${casos.evolucion.map((c) => grafico(c, maxSerie)).join("")}</div>
  <p class="ley"><i></i>Precio medio real <i class="e"></i>Estimación de Value Map hecha con datos hasta 2022</p>
  <table><thead><tr><th>Piso tipo de 70 m²</th><th>Real 2013</th><th>Real 2022</th><th>Real 2025</th><th>Tesis para 2025</th><th>Value Map para 2025</th></tr></thead><tbody>
  ${casos.evolucion.map((c) => `<tr><th>${c.barrio}</th><td>${eur(c.serie[2013])}</td><td>${eur(c.serie[2022])}</td><td><b>${eur(c.serie[2025])}</b></td><td>No lo calcula</td><td class="nuevo">${eur(c.para_2025_desde_2022[2])}<small>${dif(c.para_2025_desde_2022[2], c.serie[2025])} frente al real</small></td></tr>`).join("")}
  </tbody></table>
  <p><b>En todos los barrios con datos</b> (unos 60 cada año), este fue el error medio:</p>
  <table><thead><tr><th>Método</th>${ev.map(([t, e]) => `<th>A ${t} (${Object.keys(e.por_año).length} años de partida)</th>`).join("")}</tr></thead><tbody>
  ${filaEv("Suponer que el precio no cambia", "sin_cambio")}${filaEv("Seguir el ritmo reciente de la ciudad", "ciudad")}${filaEv("Value Map, evolución (nueva)", "value_map")}
  </tbody></table>
  <p class="nota"><b>Fórmula:</b> precio de la ciudad × relación media del barrio con la ciudad (3 años) × (1 + <i>g</i>/2)<sup>años</sup>, donde
  <i>g</i> es la subida media anual de la ciudad en los 3 años anteriores. A 1 año mejora muy poco al mejor método sencillo, menos del 10 % que pedíamos. <b>Es una
  prueba exploratoria:</b> ya conocíamos estos datos y los usamos para plantear la fórmula. No demuestra que funcione en el futuro.</p>
  <div class="final">
    <p><b>Conclusión general:</b> ninguna fórmula nueva pasa la prueba. <b>El comparador mantiene su fórmula, con un rango más amplio</b> (de −22 % a +29 %). Con precios de los Registradores de 2018, incluyó el ${n1(pisos.rango_comparador.cobertura_elegido_con_registradores_2018)} % de los precios pedidos (antes, el ${n1(pisos.comparador_con_registradores_2018.cobertura)} %).</p>
    <p><b>Para validarla</b> hacen falta ventas recientes piso a piso, con permiso de uso, y otra prueba con pisos que el modelo no haya visto.</p>
  </div>
  <footer>Precios medios: Generalitat de Catalunya, Servei d'Estudis i Documentació d'Habitatge, a partir de datos del Col·legi de
  Registradors. Años 2013-2025, vivienda usada, barrios con 30 ventas o más. Precios sin descontar la inflación. No es una tasación ni un consejo financiero.</footer>
</section>

<section class="pag">
  <h2 style="margin-top:0">2. ¿Cuánto se acerca cada fórmula al precio de un piso?</h2>
  <p>Aprendimos con <b>${ent(pisos.recuentos.aprender)} pisos</b> anunciados entre marzo y septiembre de 2018, y probamos con
  <b>${ent(pisos.recuentos.prueba)} pisos distintos</b> que no aparecieron en los datos hasta diciembre. Son <b>precios pedidos, no de venta</b>.</p>
  <p style="margin-bottom:0"><b>Error medio</b> (cuanto más corta la barra, mejor)</p>
  ${barras}
  <p class="nota">Con la fórmula nueva, el ${ent(M.D.hasta_20)} % de los pisos tuvo un error del 20 % o menos (${ent(M.C.hasta_20)} % con la actual).
  «Tesis, puesta al día» usa los efectos de la tesis (tamaño, ascensor, planta, estado y antigüedad) con los precios por barrio de los anuncios de 2018. <b>No es la tesis original.</b></p>

  <h2>Cinco pisos elegidos al azar</h2>
  <table><thead><tr><th>Piso (2018)</th><th>Precio pedido</th><th>Tesis, puesta al día</th><th>Value Map actual</th><th>Value Map nuevo</th></tr></thead><tbody>
  ${casos.pisos.map((c) => `<tr><th>${c.barrio}, ${c.m2} m²<small>${c.ascensor === "si" ? "Con" : "Sin"} ascensor, ${planta[c.planta]}</small></th><td><b>${eur(c.pedido)}</b></td>${["B", "C", "D"].map((k) => `<td class="${k === "D" ? "nuevo" : ""}">${eur(c[k])}<small>${dif(c[k], c.pedido)}</small></td>`).join("")}</tr>`).join("")}
  </tbody></table>
  <p class="nota"><b>Estos cinco salieron mejor que la media:</b> la fórmula nueva falló un ${n1(errorCasos("D"))} % en ellos, frente al
  ${n1(M.D.error_medio)} % en los ${ent(pisos.recuentos.prueba)}. No los hemos cambiado. Para valorar las fórmulas, cuenta el resultado total.</p>

  <h2>¿Damos por buena la fórmula nueva?</h2>
  <table><thead><tr><th>Condición fijada antes de ver los datos</th><th>Resultado</th><th>¿Cumple?</th></tr></thead><tbody>
  <tr><th>Al menos un 5 % menos de error que todas las demás</th><td>${n1(mejoraC)} % menos que la actual, pero solo ${n1(mejoraB)} % menos que la tesis puesta al día</td><td>${si(cr.error_5pct_menor)}</td></tr>
  <tr><th>La mejora frente a la actual no parece casual</th><td>Entre ${n1(-pisos.D_menos_C_ic95_puntos[1])} y ${n1(-pisos.D_menos_C_ic95_puntos[0])} puntos menos (intervalo del 95 %)</td><td>${si(cr.intervalo_bajo_0)}</td></tr>
  <tr><th>Menos error que la actual en 2 de cada 3 barrios</th><td>${n1(pisos.D_gana_a_C_en_barrios_pct)} % de ${pisos.barrios_comparados} barrios</td><td>${si(cr.gana_2_de_3_barrios)}</td></tr>
  <tr><th>Su rango del 80 % acierta entre el 75 % y el 85 %</th><td>${n1(M.D.cobertura)} % (con el rango anterior del comparador, solo ${n1(M.C.cobertura)} %)</td><td>${si(cr.cobertura_75_85)}</td></tr>
  </tbody></table>
  <p><b>¿Ayudan las notas de ruido, tráfico y servicios?</b> En esta prueba, no de forma apreciable: el error pasó del ${n2(M.D.error_medio)} % al
  ${n2(M.E.error_medio)} %. Las notas son de 2022-2026 y los precios, de 2018. No se probó el índice completo.</p>
  <footer>Contiene información de idealista18, disponible bajo la Open Database License (ODbL): github.com/paezha/idealista18. Rey-Blanco, Arbués, López y
  Páez, doi 10.1177/23998083241242844. Sus autores alteraron ligeramente precios y coordenadas. Precios redondeados a miles. Tesis: J. M. Raya Vílchez, Universitat
  de Barcelona (tasaciones de 1998-2001); uso comercial sin confirmar. Reglas: docs/PROTOCOLO_PISO.md. No es una tasación.</footer>
</section></body></html>`;

fs.writeFileSync(new URL("data/interim/comparativa.html", R), html);
console.log("data/interim/comparativa.html creado");
