// Utilidades comunes de los PDF: ficha de zona (servidor) e informe de precios (navegador).
import { rgb } from "pdf-lib";

const TINTA = rgb(0.098, 0.098, 0.098);

export function hexRgb(h, defecto = TINTA) {
  const m = /^#?([0-9a-f]{6})$/i.exec(h ?? "");
  if (!m) return defecto;
  const n = parseInt(m[1], 16);
  return rgb(((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255);
}

export function esClaro(c) {
  return 0.2126 * c.red + 0.7152 * c.green + 0.0722 * c.blue > 0.6;
}

// Las fuentes estándar de PDF solo codifican WinAnsi (latín-1 y unos pocos signos).
const WINANSI_EXTRA = "‘’“”–—…€•";
export function limpiar(s) {
  return String(s ?? "")
    .replace(/−/g, "-") // signo menos: si se quitara, −4 % saldría como 4 %
    .replace(/≥/g, ">=").replace(/≤/g, "<=")
    .replace(/[⚠⚗]/gu, "")
    .replace(/[^ -~ -ÿ]/gu, (c) => (WINANSI_EXTRA.includes(c) ? c : ""));
}

export function partir(texto, fuente, tam, ancho) {
  const lineas = [];
  for (const parrafo of limpiar(texto).split("\n")) {
    let actual = "";
    for (const palabra of parrafo.split(/\s+/).filter(Boolean)) {
      const prueba = actual ? `${actual} ${palabra}` : palabra;
      if (fuente.widthOfTextAtSize(prueba, tam) <= ancho || !actual) actual = prueba;
      else {
        lineas.push(actual);
        actual = palabra;
      }
    }
    lineas.push(actual);
  }
  return lineas;
}
