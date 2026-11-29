// Del Catastro al formulario del comparador. Funciones puras: las consultas las hace
// DireccionPiso.jsx con /api/catastro. La persona elige el edificio y la vivienda.

// ── ¿Es el mismo portal? ────────────────────────────────────────────────────
const TIPOS = { CL: "carrer", PS: "passeig", AV: "avinguda", PZ: "placa", PL: "placa", RD: "ronda", RB: "rambla", PJ: "passatge" };
const TIPOS_TEXTO = new Set([...Object.values(TIPOS), "gran", "travessera", "cami", "carretera"]);
const VACIAS = new Set(["de", "del", "dels", "d", "l", "la", "el", "les", "els", "los", "las", "i", "y"]);

const palabras = (s) =>
  s.normalize("NFD").replace(/[̀-ͯ·]/g, "").toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
const nombreCalle = (ps) => ps.filter((p) => !VACIAS.has(p) && !/^\d+$/.test(p)).sort().join(" ");

/**
 * true si la calle y el número del Catastro ("CL GRACIA DE 38") son los de la dirección
 * buscada ("Carrer de Gràcia 38, Sabadell"). Solo es una pista: el edificio más cercano
 * puede ser de otra calle, así que nunca se elige automáticamente.
 */
export function coincide(etiqueta, { direccion, numero }) {
  if (!numero) return false;
  const buscada = palabras(etiqueta.split(",")[0]);
  if (!buscada.includes(String(Number(numero)))) return false;
  const corte = direccion.lastIndexOf(` ${numero}`);
  if (corte < 0) return false;
  const [tipo, ...calle] = direccion.slice(0, corte).split(" ");
  if (TIPOS[tipo] && TIPOS_TEXTO.has(buscada[0]) && TIPOS[tipo] !== buscada[0]) return false;
  const sinTipo = TIPOS_TEXTO.has(buscada[0]) ? buscada.slice(1) : buscada;
  const nombre = nombreCalle(palabras(calle.join(" ")));
  return nombre !== "" && nombre === nombreCalle(sinTipo);
}

/** Edificios con los que coinciden primero; dentro de cada grupo, por distancia. */
export const ordenar = (etiqueta, edificios) =>
  edificios.map((e) => ({ ...e, coincide: coincide(etiqueta, e) }))
    .sort((a, b) => Number(b.coincide) - Number(a.coincide) || a.distancia - b.distancia);

// ── Del Catastro a las opciones del formulario ──────────────────────────────
/** Planta del formulario, o "" ("No lo sé") si el código no encaja (EN, PR, AL…). */
export function plantaDe(codigo) {
  const c = String(codigo ?? "").toUpperCase();
  if (c === "BJ" || /^0+$/.test(c)) return "baja";
  if (c === "AT") return "atico";
  if (!/^\d+$/.test(c)) return "";
  return { 1: "primera", 2: "segunda" }[Number(c)] ?? "alta";
}

/** Antigüedad del formulario, o "" si no hay año o es de este año (obra nueva). */
export function edadDe(año, hoy = new Date().getFullYear()) {
  const n = hoy - año;
  if (!año || !(n >= 1)) return "";
  return n > 50 ? "50" : n > 30 ? "31" : n > 20 ? "21" : n > 10 ? "11" : n > 5 ? "6" : "1";
}

/** "Escalera 1 · Planta 03 · Puerta 02 · 120 m² en total" */
export function nombreVivienda(v) {
  const partes = [v.escalera && `Escalera ${v.escalera}`, v.planta && `Planta ${v.planta}`, v.puerta && `Puerta ${v.puerta}`];
  return [...partes, v.m2 && `${v.m2} m² en total`].filter(Boolean).join(" · ");
}

// ── Situar el edificio ──────────────────────────────────────────────────────
function enAnillo([x, y], anillo) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
    const [xi, yi] = anillo[i];
    const [xj, yj] = anillo[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}

/** Propiedades del barrio que contiene el punto, o null. */
export function barrioEn({ lat, lon }, contornos) {
  const f = contornos.find(({ geometry: g }) =>
    (g.type === "Polygon" ? [g.coordinates] : g.coordinates)
      .some(([fuera, ...huecos]) => enAnillo([lon, lat], fuera) && !huecos.some((h) => enAnillo([lon, lat], h))));
  return f?.properties ?? null;
}

// ── Cambios en el piso del formulario ───────────────────────────────────────
const DEL_CATASTRO = ["m2", "planta", "edad"];
const DEL_EJEMPLO = ["precio", "ascensor", "estado"];

/** La persona escribe en un campo. Cambiar la ciudad o el barrio quita la dirección. */
export function editar(piso, campo, valor) {
  const out = { ...piso, [campo]: valor, tocados: { ...piso.tocados, [campo]: true } };
  if (campo !== "ciudad" && campo !== "barrio") return out;
  return { ...quitarDireccion(out), version: (piso.version ?? 0) + 1 }; // la versión vacía el buscador
}

/** Quita la dirección y lo que vino de ella, también si se corrigió: era de otro piso. */
export function quitarDireccion(piso) {
  const out = { ...piso, zona: null, deCatastro: false };
  if (piso.deCatastro) {
    out.tocados = { ...piso.tocados };
    for (const c of DEL_CATASTRO) {
      out[c] = "";
      delete out.tocados[c];
    }
  }
  return out;
}

/**
 * Coloca el piso en un edificio. Borra los valores que la persona no ha escrito: los del
 * ejemplo no pueden quedarse en un piso real. `zona`: notas de su hexágono, o null.
 */
export function ubicar(piso, { ciudad, barrio, zona }) {
  const out = { ...quitarDireccion(piso), ciudad, barrio: String(barrio), zona };
  for (const c of [...DEL_CATASTRO, ...DEL_EJEMPLO]) if (!out.tocados?.[c]) out[c] = "";
  return out;
}

/** Rellena lo que da el Catastro de la vivienda elegida. Lo que no da queda vacío. */
export function rellenar(piso, vivienda, hoy) {
  const tocados = { ...piso.tocados };
  for (const c of DEL_CATASTRO) delete tocados[c];
  return {
    ...piso, tocados, deCatastro: true,
    m2: vivienda.m2 ? String(vivienda.m2) : "",
    planta: plantaDe(vivienda.planta),
    edad: edadDe(vivienda.año, hoy),
  };
}
