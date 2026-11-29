/** Barrios del último mes (los del mapa) y precios registrados (T16). */
export async function cargarPrecios() {
  const leer = async (u) => {
    const r = await fetch(`data/${u}`);
    if (!r.ok) throw new Error(`${u}: ${r.status}`);
    return r.json();
  };
  const [periodos, precios] = await Promise.all([leer("periodos.json"), leer("comparador.json")]);
  const geo = await leer(`${periodos[0]}/barrios.geojson`);
  const barrios = geo.features.map((f) => f.properties)
    .sort((a, b) => a.barrio.localeCompare(b.barrio, "ca", { ignorePunctuation: true }));
  return { barrios, precios, periodo: periodos[0], contornos: geo.features };
}

let hexagonos = null;
/** Notas por hexágono (Map id → notas). Se descargan una vez; si fallan, se reintenta la próxima. */
export function cargarHexagonos(periodo) {
  hexagonos ??= fetch(`data/${periodo}/hexagonos.geojson`)
    .then((r) => {
      if (!r.ok) throw new Error(`hexagonos.geojson: ${r.status}`);
      return r.json();
    })
    .then((g) => new Map(g.features.map((f) => [f.properties.id, f.properties])))
    .catch((e) => {
      hexagonos = null;
      throw e;
    });
  return hexagonos;
}
