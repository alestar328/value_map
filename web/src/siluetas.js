/** Contornos GeoJSON → trazados SVG, con el norte arriba y sin deformar la ciudad. */
export function siluetas(contornos, ancho = 440) {
  const poligonos = (g) => (g.type === "Polygon" ? [g.coordinates] : g.coordinates);
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const f of contornos) {
    for (const [x, y] of poligonos(f.geometry).flat(2)) {
      x0 = Math.min(x0, x); x1 = Math.max(x1, x);
      y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
  }
  // Un grado de longitud mide menos que uno de latitud.
  const k = Math.cos((((y0 + y1) / 2) * Math.PI) / 180);
  const escala = ancho / ((x1 - x0) * k);
  const punto = ([x, y]) => `${((x - x0) * k * escala).toFixed(1)} ${((y1 - y) * escala).toFixed(1)}`;
  return {
    ancho,
    alto: Math.ceil((y1 - y0) * escala),
    zonas: contornos.map((f) => ({
      props: f.properties,
      d: poligonos(f.geometry).flat().map((anillo) => `M${anillo.map(punto).join("L")}Z`).join(""),
    })),
  };
}
