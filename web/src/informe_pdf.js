// PDF del informe de precios (una página A4). Se genera en el navegador.
import { PDFDocument, StandardFonts, rgb } from "pdf-lib";
import { euros, pct } from "./comparador.js";
import { AVISOS, fraseCiudad, mesAño } from "./informe.js";
import { esClaro, hexRgb, limpiar, partir } from "./pdf_util.js";

const [W, H] = [595.28, 841.89];
const M = 42;
const TINTA = rgb(0.098, 0.098, 0.098);
const GRIS = rgb(0.36, 0.36, 0.36);
const LINEA = rgb(0.88, 0.88, 0.88);
// Par validado con el validador de la skill dataviz (el mismo del comparador).
const ZONA = hexRgb("#1757ac");
const CIUDAD = hexRgb("#c2570c");

const numero = (v) => Math.round(v).toLocaleString("es-ES", { useGrouping: "always" });
const cambio = (v) => (v == null ? "sin datos" : pct(v));

/** d: datosInforme(); marca: { nombre, color }. Devuelve los bytes del PDF. */
export async function informePdf(d, marca, { ahora = new Date() } = {}) {
  const doc = await PDFDocument.create();
  doc.setTitle(limpiar(`Informe de precios · ${d.barrio}, ${d.ciudad}`));
  doc.setAuthor(limpiar(marca.nombre));
  doc.setCreator("Value Map");
  const page = doc.addPage([W, H]);
  const reg = await doc.embedFont(StandardFonts.Helvetica);
  const neg = await doc.embedFont(StandardFonts.HelveticaBold);
  // x es el borde izquierdo, o el derecho o el centro según `al`.
  const texto = (s, x, yTop, { f = reg, tam = 10, color = TINTA, al = "izq" } = {}) => {
    const t = limpiar(s);
    const w = f.widthOfTextAtSize(t, tam);
    page.drawText(t, { x: al === "der" ? x - w : al === "centro" ? x - w / 2 : x, y: H - yTop - tam, size: tam, font: f, color });
  };
  const parrafo = (s, x, yTop, ancho, { f = reg, tam = 10, color = TINTA } = {}) => {
    const ls = partir(s, f, tam, ancho);
    ls.forEach((l, i) => texto(l, x, yTop + i * tam * 1.35, { f, tam, color }));
    return yTop + ls.length * tam * 1.35;
  };
  const linea = (x1, y1, x2, y2, color = LINEA, thickness = 0.7) =>
    page.drawLine({ start: { x: x1, y: H - y1 }, end: { x: x2, y: H - y2 }, thickness, color });

  // Cabecera con la marca
  const fondo = hexRgb(marca.color);
  const tintaCab = esClaro(fondo) ? TINTA : rgb(1, 1, 1);
  page.drawRectangle({ x: 0, y: H - 70, width: W, height: 70, color: fondo });
  texto(marca.nombre, M, 25, { f: neg, tam: 18, color: tintaCab });
  texto("Informe de precios", W - M, 20, { f: neg, tam: 12, color: tintaCab, al: "der" });
  texto(`Datos hasta ${mesAño(d.hoy.hasta)}`, W - M, 38, { tam: 9, color: tintaCab, al: "der" });

  // Barrio y precio actual
  let y = parrafo(d.barrio, M, 90, W - 2 * M, { f: neg, tam: 22 });
  y = parrafo(`${d.ciudad} · Vivienda usada`, M, y + 2, W - 2 * M, { color: GRIS });
  if (d.motivo) {
    y = parrafo(`${d.motivo} Todas las cifras son la media de toda la ciudad de ${d.ciudad}, no del barrio.`,
      M, y + 8, W - 2 * M, { f: neg });
  }
  y += 18;
  texto(d.nivel === "barrio" ? "Precio medio de venta en el barrio" : `Precio medio de venta en ${d.ciudad}`, M, y, { tam: 10, color: GRIS });
  const valor = `${euros(d.hoy.eur_m2)}/m²`;
  texto(valor, M, y + 15, { f: neg, tam: 32 });
  if (d.nivel === "barrio") {
    const x = M + neg.widthOfTextAtSize(limpiar(valor), 32) + 24;
    const fin = parrafo(`${fraseCiudad(d)} (${euros(d.ciudadHoy.eur_m2)}/m²).`, x, y + 19, W - M - x, { f: neg, tam: 11 });
    y = Math.max(y, fin - 52);
  }
  y = parrafo(
    `Entre ${mesAño(d.hoy.desde)} y ${mesAño(d.hoy.hasta)} · ${numero(d.hoy.ventas)} ventas registradas` +
      `${d.hoy.m2 ? ` · tamaño medio: ${numero(d.hoy.m2)} m² construidos` : ""}. El gráfico usa años naturales: por eso su último valor no coincide con este precio.`,
    M, y + 56, W - 2 * M, { tam: 9.5, color: GRIS });

  // Gráfico
  y += 22;
  texto("Precio medio por año natural (€/m² construido)", M, y, { f: neg, tam: 12 });
  y = grafico({ d, page, texto, linea, reg, yTop: y + 20 });

  // Los mismos datos en tabla
  y = tablaAños({ d, texto, linea, yTop: y + 12 });

  // Cambios
  y += 20;
  texto("Cuánto ha cambiado", M, y, { f: neg, tam: 12 });
  y += 22;
  const xs = [M, d.nivel === "barrio" ? 330 : W - M, W - M];
  texto("Periodo", xs[0], y, { f: neg, tam: 9, color: GRIS });
  texto(d.nivel === "barrio" ? "Barrio" : d.ciudad, xs[1], y, { f: neg, tam: 9, color: GRIS, al: "der" });
  if (d.nivel === "barrio") texto(d.ciudad, xs[2], y, { f: neg, tam: 9, color: GRIS, al: "der" });
  y += 14;
  for (const c of d.cambios) {
    linea(M, y, W - M, y);
    const n = c.hasta - c.desde;
    texto(`De ${c.desde} a ${c.hasta} (${n} ${n === 1 ? "año" : "años"})`, xs[0], y + 5);
    texto(cambio(c.zona), xs[1], y + 5, { f: neg, al: "der" });
    if (d.nivel === "barrio") texto(cambio(c.ciudad), xs[2], y + 5, { al: "der" });
    y += 20;
  }
  linea(M, y, W - M, y);

  // Avisos y fuente
  y += 14;
  texto("Cómo leer este informe", M, y, { f: neg, tam: 11 });
  y += 17;
  for (const a of AVISOS) {
    texto("•", M, y, { tam: 8.5 });
    y = parrafo(a, M + 10, y, W - 2 * M - 10, { tam: 8.5 }) + 2;
  }
  const fecha = (f) => f.toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Madrid" });
  y = parrafo(
    `Fuente: ${d.fuente}. Datos hasta ${mesAño(d.hoy.hasta)}, exportados por Value Map el ${fecha(new Date(d.generado))}. ` +
      `Solo se usan periodos con ${d.minVentas} ventas o más; «–» indica que no hay datos suficientes. ` +
      `${d.url} · Informe creado con Value Map el ${fecha(ahora)}.`,
    M, y + 6, W - 2 * M, { tam: 7, color: GRIS });
  if (y > H - 12) throw new Error(`El informe no cabe en una página (${Math.round(y)} pt)`);
  return doc.save();
}

/** Líneas del barrio y de la ciudad (o solo de la ciudad). El eje empieza en 0. */
function grafico({ d, page, texto, linea, reg, yTop }) {
  const series = [{ campo: "zona", nombre: d.nivel === "barrio" ? d.barrio : d.ciudad,
    color: d.nivel === "barrio" ? ZONA : CIUDAD }]; // la ciudad siempre lleva el mismo color
  if (d.nivel === "barrio") series.push({ campo: "ciudad", nombre: d.ciudad, color: CIUDAD });
  if (series.length > 1) {
    let x = M;
    for (const s of series) {
      linea(x, yTop + 5, x + 16, yTop + 5, s.color, 2);
      texto(s.nombre, x + 21, yTop, { tam: 9 });
      x += 21 + reg.widthOfTextAtSize(limpiar(s.nombre), 9) + 20;
    }
    yTop += 20;
  }

  const [x0, x1, alto] = [M + 34, W - M - 38, 140];
  const maximo = Math.max(...d.años.flatMap((a) => [a.zona ?? 0, a.ciudad ?? 0]));
  const paso = maximo > 6000 ? 2000 : maximo > 2500 ? 1000 : 500;
  const tope = Math.ceil(maximo / paso) * paso;
  const px = (i) => x0 + ((x1 - x0) * i) / (d.años.length - 1);
  const py = (v) => yTop + alto * (1 - v / tope);
  for (let v = 0; v <= tope; v += paso) {
    linea(x0, py(v), x1, py(v));
    texto(numero(v), x0 - 6, py(v) - 4, { tam: 8, color: GRIS, al: "der" });
  }

  const finales = [];
  for (const s of series) {
    const p = d.años.map((a, i) => (a[s.campo] == null ? null : [px(i), py(a[s.campo]), a[s.campo]]));
    p.forEach((q, i) => {
      if (!q) return;
      if (p[i - 1]) linea(p[i - 1][0], p[i - 1][1], q[0], q[1], s.color, 2);
      // Un año suelto entre dos huecos no tiene línea: se marca con un punto.
      if (i === p.length - 1 || (!p[i - 1] && !p[i + 1])) {
        page.drawCircle({ x: q[0], y: H - q[1], size: 4, color: s.color, borderColor: rgb(1, 1, 1), borderWidth: 1.5 });
      }
    });
    const fin = p.at(-1);
    if (fin) finales.push({ y: fin[1], valor: fin[2] });
  }
  // Valor final de cada línea, sin que se pisen.
  finales.sort((a, b) => a.y - b.y);
  if (finales.length === 2 && finales[1].y - finales[0].y < 11) {
    const centro = (finales[0].y + finales[1].y) / 2;
    finales[0].y = centro - 5.5;
    finales[1].y = centro + 5.5;
  }
  for (const f of finales) texto(numero(f.valor), x1 + 9, f.y - 4.5, { tam: 9 });
  d.años.forEach((a, i) => texto(String(a.año), px(i), yTop + alto + 5, { tam: 8, color: GRIS, al: "centro" }));
  return yTop + alto + 16;
}

function tablaAños({ d, texto, linea, yTop }) {
  const x0 = M + 62;
  const ancho = (W - M - x0) / d.años.length;
  const filas = [["zona", d.nivel === "barrio" ? "Barrio" : d.ciudad]];
  if (d.nivel === "barrio") filas.push(["ciudad", d.ciudad]);
  texto("€/m²", M, yTop, { tam: 8, color: GRIS });
  d.años.forEach((a, i) => texto(String(a.año), x0 + ancho * (i + 1), yTop, { tam: 8, color: GRIS, al: "der" }));
  let y = yTop + 13;
  for (const [campo, nombre] of filas) {
    linea(M, y, W - M, y);
    texto(nombre, M, y + 4, { tam: 8 });
    d.años.forEach((a, i) =>
      texto(a[campo] == null ? "–" : numero(a[campo]), x0 + ancho * (i + 1), y + 4, { tam: 8, al: "der" }));
    y += 16;
  }
  linea(M, y, W - M, y);
  return y;
}
