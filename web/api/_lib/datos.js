// Datos privados de la API (T10): web/datos/<AAAA-MM>/zonas.json, escritos por
// scripts/t9_exportar.py, y web/datos/lima/<AAAA-MM>/zonas.json (scripts/t18_lima.py).
// No están en public/: solo los leen estas funciones.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { cellToBoundary, gridDisk, latLngToCell } from "h3-js";

export const RESOLUCION = 9;
export const BLOQUES_NOTA = ["seguridad", "ruido", "trafico", "servicios", "entorno", "dinamica"];

// En Vercel el directorio de trabajo es la raíz del proyecto (web/); en local, también.
function carpetaDatos() {
  const candidatas = [
    process.env.VALUE_MAP_DATOS,
    path.join(process.cwd(), "datos"),
    path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "datos"),
  ].filter(Boolean);
  const ok = candidatas.find((c) => fs.existsSync(path.join(c, "actual.json")));
  if (!ok) throw new Error(`No encuentro los datos de la API (probado: ${candidatas.join(", ")})`);
  return ok;
}

const LIMA = "lima";
let cache = null;

// Huella de los ficheros: si el export mensual (o agencias.json) cambia, se recargan
// sin reiniciar el servidor local. En Vercel cada despliegue empieza de cero.
function huella(base) {
  return [base, path.join(base, LIMA)]
    .flatMap((carpeta) => {
      const actual = path.join(carpeta, "actual.json");
      try {
        const { periodo } = JSON.parse(fs.readFileSync(actual, "utf8"));
        return [actual, path.join(carpeta, periodo, "zonas.json")];
      } catch {
        return [actual];
      }
    })
    .concat(path.join(base, "agencias.json"))
    .map((f) => (fs.existsSync(f) ? `${f}:${fs.statSync(f).mtimeMs}` : f))
    .join("|");
}

/** Carga los datos del último mes (en caché mientras no cambien), o los de `dir` en los tests. */
export function cargar(dir) {
  const base = dir ?? carpetaDatos();
  const h = dir ? null : huella(base);
  if (!dir && cache?.huella === h) return cache;
  const leer = (p) => JSON.parse(fs.readFileSync(path.join(base, p), "utf8"));
  const { periodo } = leer("actual.json");
  const zonas = leer(path.join(periodo, "zonas.json"));
  let agencias = {};
  if (fs.existsSync(path.join(base, "agencias.json"))) agencias = leer("agencias.json");
  const datos = { base, periodo, ...zonas, agencias, huella: h, otras: {} };
  if (fs.existsSync(path.join(base, LIMA, "actual.json"))) {
    const lima = leer(path.join(LIMA, "actual.json"));
    const z = leer(path.join(LIMA, lima.periodo, "zonas.json"));
    // Los id no chocan: los hexágonos son únicos y los distritos usan su ubigeo (150101…).
    datos.hex = { ...datos.hex, ...z.hex };
    datos.barrios = { ...datos.barrios, ...z.barrios };
    datos.otras.lim = { periodo: lima.periodo, meta: z.meta };
  }
  if (!dir) cache = datos;
  return datos;
}

/** Nota de la zona (hexágono H3 de resolución 9) que contiene el punto, o null si está fuera. */
export function zonaEn(datos, lat, lon, { anillos = 2 } = {}) {
  const h3 = latLngToCell(lat, lon, RESOLUCION);
  const hex = datos.hex[h3];
  if (!hex) return null;
  const barrio = hex.barrio != null ? datos.barrios[String(hex.barrio)] : null;
  // Vecinos para el minimapa de la ficha: anillo a anillo, con su nota total.
  const vecinos = gridDisk(h3, anillos).map((v) => ({
    h3: v,
    contorno: cellToBoundary(v), // [[lat, lon], ...]
    total: datos.hex[v]?.notas?.total?.[0] ?? null,
  }));
  return {
    h3,
    ciudad: hex.ciudad,
    notas: hex.notas,
    barrio: barrio ? { id: hex.barrio, nombre: barrio.nombre, notas: barrio.notas } : null,
    vecinos,
  };
}

/**
 * Nota total con los pesos de un cliente (el plan: "cada cliente puede usar los suyos").
 * Las notas por bloque no dependen de los pesos; si falta un bloque, su peso se reparte.
 */
export function totalConPesos(notas, pesos, umbrales = { alta: 0.75, media: 0.4 }) {
  let suma = 0;
  let pesoCon = 0;
  let pesoTodo = 0;
  for (const b of BLOQUES_NOTA) {
    const w = pesos[b] ?? 0;
    pesoTodo += w;
    if (notas[b] && w > 0) {
      suma += w * notas[b][0];
      pesoCon += w;
    }
  }
  if (!pesoCon) return null;
  const fraccion = pesoCon / pesoTodo;
  const confianza = fraccion >= umbrales.alta ? "alta" : fraccion >= umbrales.media ? "media" : "baja";
  return [Math.round((suma / pesoCon) * 10) / 10, confianza];
}
