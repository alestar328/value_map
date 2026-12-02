// Cálculos del comparador de Lima. No estima el valor: no tenemos precios de venta de Lima.
// No usa nada del comparador de España (Registradores, tesis de Barcelona ni Catastro).

// Los dos departamentos van en la misma moneda: no se convierte, porque haría falta el
// tipo de cambio del día.
export const MONEDAS = {
  USD: { texto: "Dólares (US$)", simbolo: "US$", limites: [10000, 5000000] },
  PEN: { texto: "Soles (S/)", simbolo: "S/", limites: [35000, 20000000] },
};
export const LIMITES_M2 = [15, 1000];
/** Ancho aproximado de un hexágono: diferencias menores de distancia pueden no significar nada. */
export const MARGEN_M = 350;
/** Puntos de diferencia para decir que una zona tiene mejor nota. Criterio nuestro, como en España. */
export const MARGEN_NOTA = 5;

export const SERVICIOS = {
  d_metro_tren: "Metro o tren",
  d_bus: "Paradero de bus",
  d_colegio: "Colegio",
  d_salud: "Centro de salud",
  d_supermercado: "Supermercado",
};

export const dinero = (v, moneda) =>
  `${MONEDAS[moneda].simbolo} ${Math.round(v).toLocaleString("es-PE", { useGrouping: "always" })}`;
export const metros = (m) => (m >= 1000
  ? `${(m / 1000).toLocaleString("es-PE", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} km`
  : `${Math.round(m)} m`);

const num = (v) => (String(v).trim() === "" ? NaN : Number(v));

/** Errores de un departamento por campo ({} si está bien). */
export function validar({ precio, m2 }, moneda) {
  const e = {};
  const [p0, p1] = MONEDAS[moneda].limites;
  const [m0, m1] = LIMITES_M2;
  if (!(num(precio) >= p0 && num(precio) <= p1)) {
    e.precio = `Escribe un precio entre ${dinero(p0, moneda)} y ${dinero(p1, moneda)}.`;
  }
  if (!(num(m2) >= m0 && num(m2) <= m1)) e.m2 = `Escribe un área entre ${m0} y ${m1} m².`;
  return e;
}

/** Precio total y por m². `masBarato`: cuál es más barato en cada caso (null si son iguales). */
export function compararPrecio(a, b) {
  const uno = (d) => ({ total: Number(d.precio), m2: Number(d.precio) / Number(d.m2) });
  const [A, B] = [uno(a), uno(b)];
  const menor = (k) => {
    const [x, y] = [Math.round(A[k]), Math.round(B[k])]; // lo que se ve en pantalla
    return x < y ? "A" : y < x ? "B" : null;
  };
  // Cuánto más caro es el m² del caro, en % sobre el barato.
  const pctM2 = (Math.max(A.m2, B.m2) / Math.min(A.m2, B.m2) - 1) * 100;
  return { A, B, masBarato: { total: menor("total"), m2: menor("m2") }, pctM2 };
}

/**
 * Servicios de las dos zonas. nivel "zona": los dos tienen dirección. Si falta una, se usa el
 * distrito en los dos, para no mezclar un hexágono con un distrito entero, y no hay distancias.
 * a, b: { zona: propiedades del hexágono o null, distrito: propiedades del distrito }.
 */
export function compararServicios(a, b) {
  const nivel = a.zona && b.zona ? "zona" : "distrito";
  const [A, B] = [a[nivel], b[nivel]];
  const nota = (p) => p?.s_servicios ?? null;
  const notas = { A: nota(A), B: nota(B) };
  const misma = Boolean(A && B && A.id === B.id);
  const dif = notas.A == null || notas.B == null || misma ? 0 : Math.round(notas.A) - Math.round(notas.B);
  const filas = nivel === "distrito" ? [] : Object.entries(SERVICIOS).map(([clave, texto]) => {
    const [x, y] = [A[clave] ?? null, B[clave] ?? null];
    const cerca = x == null || y == null || Math.abs(x - y) < MARGEN_M ? null : x < y ? "A" : "B";
    return { clave, texto, A: x, B: y, cerca };
  });
  return { nivel, notas, misma, filas, mejor: dif >= MARGEN_NOTA ? "A" : -dif >= MARGEN_NOTA ? "B" : null };
}
