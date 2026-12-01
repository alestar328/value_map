// PDF de la ficha de zona con la marca de la inmobiliaria (T10).
// Describe la ZONA (hexágono de ~175 m), nunca el inmueble: el plan prohíbe notas por portal.
import fs from "node:fs";
import path from "node:path";
import { PDFDocument, StandardFonts, rgb } from "pdf-lib";
import { BLOQUES, QUE_MIDE, colorDe, frasesContexto } from "../../src/escala.js";
import { esClaro, hexRgb, limpiar, partir } from "../../src/pdf_util.js";

export { limpiar };

const A4 = [595.28, 841.89];
const M = 42; // margen
const TINTA = rgb(0.098, 0.098, 0.098);
const GRIS = rgb(0.4, 0.4, 0.4);
const LINEA = rgb(0.905, 0.905, 0.905);
const PISTA = rgb(0.94, 0.94, 0.94);
const CIUDADES = { bcn: "Barcelona", sbd: "Sabadell", lim: "Lima" };
const CONF = { alta: "Alta", media: "Media", baja: "Baja" };
const ORDEN = ["seguridad", "ruido", "trafico", "servicios", "entorno", "dinamica", "ocupaciones"];

function mes(periodo) {
  const [y, m] = periodo.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString("es-ES", { month: "long", year: "numeric", timeZone: "UTC" });
}

function explicaConfianza(c) {
  if (c === "alta") return "Hay datos de la mayoría de bloques para esta zona.";
  if (c === "media") return "Faltan algunos bloques o la zona está en el borde de la ciudad: tómala con cautela.";
  return "Hay pocos datos para esta zona: la nota es solo orientativa.";
}

async function logo(doc, marca, base) {
  if (!marca.logo || !base) return null;
  const f = path.join(base, "agencias", path.basename(marca.logo));
  if (!fs.existsSync(f)) return null;
  const bytes = fs.readFileSync(f);
  return /\.png$/i.test(f) ? doc.embedPng(bytes) : doc.embedJpg(bytes);
}

/**
 * r: resultado de resolver() (respuesta.js). Devuelve los bytes del PDF.
 * `ahora` se puede fijar en los tests.
 */
export async function fichaPdf(r, { base = null, ahora = new Date() } = {}) {
  const doc = await PDFDocument.create();
  const nombreAgencia = limpiar(r.marca.nombre ?? "");
  doc.setTitle(limpiar(`Ficha de zona · ${r.direccion ?? r.zona.barrio?.nombre ?? r.zona.h3}`));
  doc.setAuthor(nombreAgencia);
  doc.setCreator("Value Map");
  const page = doc.addPage(A4);
  const [W, H] = A4;
  const reg = await doc.embedFont(StandardFonts.Helvetica);
  const neg = await doc.embedFont(StandardFonts.HelveticaBold);
  const texto = (s, x, yTop, { f = reg, tam = 10, color = TINTA } = {}) =>
    page.drawText(limpiar(s), { x, y: H - yTop - tam, size: tam, font: f, color });
  const parrafo = (s, x, yTop, ancho, { f = reg, tam = 9, color = TINTA, interlinea = 1.35 } = {}) => {
    const ls = partir(s, f, tam, ancho);
    ls.forEach((l, i) => texto(l, x, yTop + i * tam * interlinea, { f, tam, color }));
    return yTop + ls.length * tam * interlinea;
  };

  // Cabecera con la marca de la agencia.
  const colorMarca = hexRgb(r.marca.color, rgb(0.09, 0.34, 0.67));
  const tintaCab = esClaro(colorMarca) ? TINTA : rgb(1, 1, 1);
  page.drawRectangle({ x: 0, y: H - 76, width: W, height: 76, color: colorMarca });
  let xNombre = M;
  const img = await logo(doc, r.marca, base);
  if (img) {
    const h = 42;
    const w = (img.width / img.height) * h;
    page.drawImage(img, { x: M, y: H - 17 - h, width: w, height: h });
    xNombre = M + w + 12;
  }
  texto(nombreAgencia, xNombre, 22, { f: neg, tam: 16, color: tintaCab });
  const contacto = [r.marca.web, r.marca.telefono].filter(Boolean).join("  ·  ");
  if (contacto) texto(contacto, xNombre, 44, { tam: 9, color: tintaCab });
  const cab = "Ficha de zona";
  texto(cab, W - M - neg.widthOfTextAtSize(cab, 12), 22, { f: neg, tam: 12, color: tintaCab });
  const per = limpiar(`Datos de ${mes(r.periodo)}`);
  texto(per, W - M - reg.widthOfTextAtSize(per, 9), 42, { tam: 9, color: tintaCab });

  // Título: dirección consultada y zona.
  const ciudad = CIUDADES[r.zona.ciudad] ?? r.zona.ciudad;
  const lima = r.zona.ciudad === "lim";
  let y = 98;
  const titulo = r.direccion ?? `Punto ${r.punto.lat.toFixed(5)}, ${r.punto.lon.toFixed(5)}`;
  y = parrafo(titulo, M, y, W - 2 * M, { f: neg, tam: 18, interlinea: 1.2 });
  y = parrafo(
    `${r.zona.barrio?.nombre ? `${r.zona.barrio.nombre} · ` : ""}${ciudad} · zona de unos 175 m alrededor de la dirección`,
    M, y + 4, W - 2 * M, { tam: 10, color: GRIS },
  );

  // Nota total (izquierda) y minimapa (derecha).
  const yBloque = y + 18;
  const total = r.nota?.[0];
  const color = colorDe(total);
  if (color) page.drawRectangle({ x: M, y: H - yBloque - 48, width: 10, height: 40, color: hexRgb(color) });
  const valor = total == null ? "-" : String(Math.round(total));
  texto(valor, M + 18, yBloque, { f: neg, tam: 44 });
  const wValor = neg.widthOfTextAtSize(valor, 44);
  texto("/ 100", M + 24 + wValor, yBloque + 26, { tam: 13, color: GRIS });
  texto("Nota total", M + 18, yBloque + 54, { f: neg, tam: 10 });
  let yIzq = yBloque + 72;
  if (r.nota) {
    texto(`Confianza ${CONF[r.nota[1]].toLowerCase()}`, M, yIzq, { f: neg, tam: 10 });
    yIzq = parrafo(explicaConfianza(r.nota[1]), M, yIzq + 15, 290, { tam: 9, color: GRIS });
  }
  const tb = r.zona.barrio?.notas?.total;
  if (tb) {
    yIzq = parrafo(
      `Nota media del ${lima ? "distrito" : "barrio"} (${r.zona.barrio.nombre}): ${Math.round(tb[0])} / 100.`,
      M, yIzq + 8, 290, { tam: 9 },
    );
  }
  yIzq = parrafo(
    `La nota compara la zona con el resto de ${ciudad}: más alta es mejor, pero un 70 no quiere decir que supere al 70 % de las zonas. ` +
      "No sirve para comparar ciudades.",
    M, yIzq + 8, 290, { tam: 9, color: GRIS },
  );
  if (r.zona.ciudad === "sbd" || lima) {
    yIzq = parrafo(`Nota provisional: en ${ciudad} solo hay datos de servicios.`, M, yIzq + 6, 290,
      { f: neg, tam: 9 });
  }
  const yMapaFin = minimapa(page, r.zona, { x: 360, yTop: yBloque - 4, ancho: W - M - 360, alto: 150, H, reg });
  y = Math.max(yIzq, yMapaFin) + 22;

  // Tabla por bloque.
  const col = { bloque: M, peso: M + 108, barra: M + 146, conf: M + 262, que: M + 316 };
  const anchoQue = W - M - col.que;
  texto("Bloque", col.bloque, y, { f: neg, tam: 9, color: GRIS });
  texto("Peso", col.peso, y, { f: neg, tam: 9, color: GRIS });
  texto("Nota", col.barra, y, { f: neg, tam: 9, color: GRIS });
  texto("Confianza", col.conf, y, { f: neg, tam: 9, color: GRIS });
  texto("Qué mide", col.que, y, { f: neg, tam: 9, color: GRIS });
  y += 16;
  page.drawLine({ start: { x: M, y: H - y }, end: { x: W - M, y: H - y }, thickness: 0.8, color: LINEA });
  for (const b of ORDEN) {
    const n = r.zona.notas[b];
    const peso = b === "ocupaciones" ? 0 : r.pesos[b] ?? 0;
    // Las descripciones citan fuentes de Barcelona: en Lima solo valen para lo que tiene dato.
    const lineasQue = partir(lima && !n ? "Todavía no hay datos de este bloque en Lima." : QUE_MIDE[b], reg, 7.5, anchoQue);
    const alto = Math.max(26, lineasQue.length * 10 + 10);
    const yc = y + 8;
    texto(BLOQUES[b].corto + (BLOQUES[b].experimental ? " (exp.)" : ""), col.bloque, yc, { tam: 9.5 });
    texto(`${Math.round(peso * 100)} %`, col.peso, yc, { tam: 9.5 });
    if (n) {
      const ancho = 80;
      page.drawRectangle({ x: col.barra, y: H - yc - 8, width: ancho, height: 6, color: PISTA });
      page.drawRectangle({ x: col.barra, y: H - yc - 8, width: Math.max(1.5, (ancho * n[0]) / 100), height: 6,
        color: hexRgb(colorDe(n[0])) });
      texto(String(Math.round(n[0])), col.barra + ancho + 6, yc, { f: neg, tam: 9.5 });
      texto(CONF[n[1]], col.conf, yc, { tam: 9.5, color: n[1] === "baja" ? TINTA : GRIS });
    } else {
      texto("sin datos", col.barra, yc, { tam: 9, color: GRIS });
    }
    lineasQue.forEach((l, i) => texto(l, col.que, y + 7 + i * 10, { tam: 7.5, color: GRIS }));
    y += alto;
    page.drawLine({ start: { x: M, y: H - y }, end: { x: W - M, y: H - y }, thickness: 0.5, color: LINEA });
  }
  y = parrafo(
    r.marca.pesos
      ? `Pesos propios de ${nombreAgencia}. Si falta un bloque, su peso se reparte entre los demás.`
      : "Pesos estándar del índice. Si falta un bloque, su peso se reparte entre los demás.",
    M, y + 6, W - 2 * M, { tam: 8, color: GRIS },
  );

  // Contexto municipal (igual para toda la ciudad).
  const frases = frasesContexto(r.meta.contexto_municipal?.[r.zona.ciudad], ciudad);
  if (frases.length) {
    y = parrafo(`Contexto municipal (igual para toda la ciudad): ${frases.join(" ")}`,
      M, y + 10, W - 2 * M, { tam: 8.5 });
  }

  // Pie: aviso y atribuciones, siempre al final de la página.
  const aviso =
    "Esta ficha describe la zona (unos 175 m alrededor de la dirección), no la vivienda. Es orientativa: " +
    "no es una tasación, un informe pericial ni una garantía. Se calcula con datos públicos agregados " +
    "(nunca por portal) y puede contener errores." +
    (lima ? " Los servicios dependen de lo que esté registrado en OpenStreetMap." : " Seguridad y entorno llegan por barrio, no por calle.");
  // El PDF no lleva mapa base: el ICGC no se cita aquí (sí el geocodificador si se usó).
  const atrib = (r.meta.atribuciones ?? []).filter((a) => !a.startsWith("Mapa base"));
  if (r.direccion) atrib.push(lima ? "Geocodificación: Photon (komoot), datos © OpenStreetMap" : "Geocodificación: ICGC, CC BY 4.0");
  const fuentes = `Fuentes: ${atrib.join("; ")}.`;
  const lAviso = partir(aviso, reg, 7, W - 2 * M);
  const lFuentes = partir(fuentes, reg, 6.5, W - 2 * M);
  let yPie = H - 30 - (lAviso.length * 9 + lFuentes.length * 8.5 + 14);
  yPie = Math.max(yPie, y + 14);
  page.drawLine({ start: { x: M, y: H - yPie + 6 }, end: { x: W - M, y: H - yPie + 6 }, thickness: 0.5, color: LINEA });
  lAviso.forEach((l, i) => texto(l, M, yPie + i * 9, { tam: 7, color: GRIS }));
  yPie += lAviso.length * 9 + 2;
  lFuentes.forEach((l, i) => texto(l, M, yPie + i * 8.5, { tam: 6.5, color: GRIS }));
  yPie += lFuentes.length * 8.5 + 2;
  const fecha = ahora.toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Madrid" });
  texto(`Generada el ${fecha} · zona ${r.zona.h3}`, M, yPie, { tam: 6.5, color: GRIS });

  return doc.save();
}

/** Hexágonos de alrededor coloreados por nota total; el de la dirección, remarcado. */
function minimapa(page, zona, { x, yTop, ancho, alto, H, reg }) {
  const lat0 = zona.vecinos.reduce((s, v) => s + v.contorno[0][0], 0) / zona.vecinos.length;
  const k = Math.cos((lat0 * Math.PI) / 180);
  const pts = zona.vecinos.flatMap((v) => v.contorno.map(([la, lo]) => [lo * k, la]));
  const [minX, maxX] = [Math.min(...pts.map((p) => p[0])), Math.max(...pts.map((p) => p[0]))];
  const [minY, maxY] = [Math.min(...pts.map((p) => p[1])), Math.max(...pts.map((p) => p[1]))];
  const esc = Math.min(ancho / (maxX - minX), alto / (maxY - minY));
  const ox = x + (ancho - (maxX - minX) * esc) / 2;
  const oy = yTop + (alto - (maxY - minY) * esc) / 2;
  const proy = ([la, lo]) => [ox + (lo * k - minX) * esc, H - (oy + (maxY - la) * esc)];
  const svg = (contorno) => {
    const p = contorno.map(proy);
    // drawSvgPath usa coordenadas con y hacia abajo relativas al punto (0, H).
    return p.map(([px, py], i) => `${i ? "L" : "M"}${px.toFixed(2)},${(H - py).toFixed(2)}`).join(" ") + " Z";
  };
  for (const v of zona.vecinos) {
    const c = colorDe(v.total);
    page.drawSvgPath(svg(v.contorno), {
      x: 0, y: H,
      color: c ? hexRgb(c) : rgb(0.97, 0.97, 0.97),
      borderColor: rgb(1, 1, 1), borderWidth: 1,
    });
  }
  const centro = zona.vecinos.find((v) => v.h3 === zona.h3);
  page.drawSvgPath(svg(centro.contorno), { x: 0, y: H, borderColor: TINTA, borderWidth: 2.2 });
  const pie = "La zona de la dirección (remarcada) y las de alrededor. Color = nota total.";
  const ls = partir(pie, reg, 7, ancho);
  ls.forEach((l, i) =>
    page.drawText(l, { x, y: H - (yTop + alto + 6) - 7 - i * 9, size: 7, font: reg, color: GRIS }));
  return yTop + alto + 6 + ls.length * 9;
}
