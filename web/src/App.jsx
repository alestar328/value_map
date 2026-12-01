import { Fragment, useEffect, useRef, useState } from "react";
import { AttributionControl, Map as MapLibreMap, Marker, NavigationControl, Popup, setWorkerUrl } from "maplibre-gl";
import { latLngToCell } from "h3-js";
// MapLibre 6 busca su worker junto al bundle y Vite no lo copia: se sirve como fichero aparte.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { BLOQUES, CONFIANZA, PESOS_V1, QUE_MIDE, TRAMOS, colorDe, expresionColor, frasesContexto } from "./escala.js";
import { Buscador, DescargaFicha } from "./Buscador.jsx";
import { cargarMapa } from "./cargar.js";
import { CIUDADES, PAISES, SOLO_SERVICIOS, enlacesCatastroLima } from "./ciudades.js";
import { describirBloque } from "./indicadores.js";

setWorkerUrl(new URL(workerUrl, document.baseURI).href);

const ZOOM_HEX = 13.5; // por debajo, barrios; por encima, hexágonos
const MOVIL = "(max-width: 800px)"; // mismo corte que en styles.css
const CAPAS_RELLENO = ["barrios-relleno", "hex-relleno"];

async function leerJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

function filtroBaja(bloque) {
  return ["==", ["get", `c_${bloque}`], "baja"];
}

/** Mapa de un país. Raiz lo vuelve a montar al cambiar de país (key). */
export default function App({ pais = "es", destino = null, onDestino }) {
  const { ciudades } = PAISES[pais];
  const inicial = ciudades.includes(destino?.ciudad) ? destino.ciudad : ciudades[0];
  const [mapa, setMapa] = useState(null); // { carpeta, meta, estilo }
  const [error, setError] = useState(null);
  const [ciudad, setCiudad] = useState(inicial);
  const [bloque, setBloque] = useState("total");
  const [seleccion, setSeleccion] = useState(null);
  const [consulta, setConsulta] = useState("total"); // bloque cuya leyenda "¿Qué mide?" se ve
  const [leyendaAbierta, setLeyendaAbierta] = useState(true);
  const [vista, setVista] = useState({ centro: CIUDADES[inicial].centro, zoom: CIUDADES[inicial].zoom });
  const [intento, setIntento] = useState(0); // reintentos de la carga inicial
  const [reinicio, setReinicio] = useState(0); // al cambiar de ciudad, el buscador se vacía
  const indicesHex = useRef({}); // carpeta → promesa del índice
  const turno = useRef(0); // descarta una búsqueda si mientras tanto se elige otra cosa
  const lateral = useRef(null);

  const { carpeta } = CIUDADES[ciudad];
  // Al cambiar de país, los datos anteriores no valen mientras se cargan los nuevos.
  const meta = mapa?.carpeta === carpeta ? mapa.meta : null;

  useEffect(() => {
    let vigente = true;
    cargarMapa(carpeta)
      .then((m) => { if (vigente) setMapa(m); })
      .catch((e) => {
        console.error(e);
        if (vigente) setError(true);
      });
    return () => { vigente = false; };
  }, [carpeta, intento]);

  // Al elegir una zona, su ficha queda a la vista. En el móvil va debajo del mapa.
  useEffect(() => {
    if (!seleccion || !lateral.current) return;
    lateral.current.scrollTo({ top: 0 });
    if (window.matchMedia(MOVIL).matches) {
      const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      lateral.current.querySelector(".ficha")?.scrollIntoView({ block: "start", behavior: suave ? "smooth" : "auto" });
    }
  }, [seleccion]);

  const cambiarCiudad = (c) => {
    setCiudad(c);
    setError(null);
    const hay = SOLO_SERVICIOS.has(c) ? ["total", "servicios"] : Object.keys(BLOQUES);
    if (!hay.includes(bloque)) {
      setBloque("total");
      setConsulta("total");
    }
  };
  const elegirCiudad = (c) => {
    turno.current += 1;
    cambiarCiudad(c);
    setSeleccion(null);
    setReinicio((n) => n + 1);
    lateral.current?.scrollTo({ top: 0 });
    setVista({ centro: CIUDADES[c].centro, zoom: CIUDADES[c].zoom });
  };
  // Dirección del buscador: va a su hexágono y abre su ficha.
  const irADireccion = async (d) => {
    const mio = ++turno.current;
    const suya = CIUDADES[d.ciudad].carpeta;
    cambiarCiudad(d.ciudad);
    setVista({ centro: [d.lon, d.lat], zoom: 15, marcador: true });
    setLeyendaAbierta(false); // abierta, tapaba la ficha
    setSeleccion({ tipo: "cargando", direccion: d.etiqueta });
    let indice;
    try {
      indicesHex.current[suya] ??= cargarMapa(suya)
        .then((m) => leerJSON(`${suya}/${m.meta.periodo}/hexagonos.geojson`))
        .then((fc) => new Map(fc.features.map((f) => [f.properties.id, f.properties])));
      indice = await indicesHex.current[suya];
    } catch (e) {
      console.error(e);
      delete indicesHex.current[suya]; // si no, los reintentos repetirían el mismo fallo
      if (mio === turno.current) setSeleccion({ tipo: "error", direccion: d.etiqueta, destino: d });
      return;
    }
    if (mio !== turno.current) return;
    const props = indice.get(latLngToCell(d.lat, d.lon, 9));
    setSeleccion(props
      ? { tipo: "hex", props, punto: { lat: d.lat, lon: d.lon }, direccion: d.etiqueta }
      : { tipo: "fuera", direccion: d.etiqueta });
  };

  // Dirección buscada en la portada: se abre una vez, cuando ya hay datos.
  useEffect(() => {
    if (!meta || !destino) return;
    irADireccion(destino);
    onDestino?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [meta, destino]);

  if (error) {
    return (
      <div className="error" role="alert">
        <p>
          {pais === "pe"
            ? "El mapa de Lima no está disponible en este momento. Inténtalo más tarde o elige España arriba."
            : "No hemos podido cargar el mapa. Comprueba tu conexión e inténtalo de nuevo."}
        </p>
        <button className="activo" onClick={() => { setError(null); setIntento((n) => n + 1); }}>Reintentar</button>
      </div>
    );
  }
  if (!meta) return <div className="cargando" role="status">Cargando el mapa…</div>;

  const disponibles = meta.bloques[ciudad] ?? [];

  return (
    <div className="app">
      <header className="cabecera">
        <div className="titulo">
          <h1>{ciudades.length > 1 ? "Mapa de zonas" : `Mapa de ${CIUDADES[ciudad].nombre}`}</h1>
          <span className="periodo">Calidad urbana · {formatoMes(meta.periodo)}</span>
        </div>
        <Buscador key={reinicio} onElegir={irADireccion} ciudad={ciudad}
          {...(ciudad === "lim" && { ejemplo: "Busca en Lima (calle, número y distrito)" })} />
        {ciudades.length > 1 && (
          <div className="ciudades" role="group" aria-label="Ciudad">
            {ciudades.map((c) => (
              <button key={c} aria-pressed={c === ciudad} className={c === ciudad ? "activo" : ""}
                onClick={() => elegirCiudad(c)}>{CIUDADES[c].nombre}</button>
            ))}
          </div>
        )}
      </header>

      <nav className="bloques" aria-label="Bloque del índice">
        {Object.entries(BLOQUES).map(([b, v]) => {
          const hay = disponibles.includes(b);
          return (
            <button key={b} aria-disabled={!hay} aria-pressed={b === bloque}
              className={[b === bloque ? "activo" : "", hay ? "" : "sin-datos", b === consulta && b !== bloque ? "consultado" : ""].join(" ")}
              title={`${v.nombre}: ${hay ? describirBloque(b, ciudad, meta).resumen : `sin datos en ${CIUDADES[ciudad].nombre}. Pulsa para ver por qué.`}`}
              onClick={() => {
                // Sin datos en esta ciudad: solo se abre su leyenda; el mapa no cambia.
                if (hay) setBloque(b);
                setConsulta(b);
                setLeyendaAbierta(true);
                lateral.current?.scrollTo({ top: 0 });
              }}>
              {v.corto}{v.experimental ? " ⚗" : ""}
            </button>
          );
        })}
      </nav>

      {ciudad === "sbd" && (
        <div className="aviso" role="note">
          <strong>Nota provisional.</strong> En Sabadell solo hay datos de servicios: faltan ruido, tráfico y
          seguridad por zona. Toda la ciudad tiene confianza baja.
        </div>
      )}
      {ciudad === "lim" && (
        <div className="aviso" role="note">
          <strong>Nota provisional.</strong> En Lima solo hay datos de servicios (OpenStreetMap), de confianza baja
          para la nota total. Solo se puntúan zonas urbanizadas; el Callao no está incluido.
        </div>
      )}
      {BLOQUES[bloque].experimental && (
        <div className="aviso" role="note">
          <strong>Capa experimental.</strong> Ocupaciones ilícitas atendidas por la Guardia Urbana, por
          barrio. No entra en la nota total.
        </div>
      )}

      <div className="cuerpo">
        <Mapa key={carpeta} carpeta={carpeta} estilo={mapa.estilo} meta={meta} vista={vista} bloque={bloque} seleccion={seleccion}
          onSeleccion={(sel) => { turno.current += 1; setSeleccion(sel); if (sel) setLeyendaAbierta(false); }} />
        <aside className="lateral" ref={lateral}>
          <Leyenda />
          <QueMide bloque={consulta} ciudad={ciudad} meta={meta} abierta={leyendaAbierta}
            onToggle={setLeyendaAbierta} />
          {seleccion?.tipo === "fuera" && (
            <section className="ficha">
              <h2>{seleccion.direccion}</h2>
              <p>Esta dirección está fuera de la zona cubierta.</p>
            </section>
          )}
          {seleccion?.tipo === "cargando" && (
            <section className="ficha" role="status">
              <h2>{seleccion.direccion}</h2>
              <p>Buscando los datos de esta zona…</p>
            </section>
          )}
          {seleccion?.tipo === "error" && (
            <section className="ficha" role="alert">
              <h2>{seleccion.direccion}</h2>
              <p>No hemos podido cargar los datos de esta zona.</p>
              <button className="activo" onClick={() => irADireccion(seleccion.destino)}>Reintentar</button>
            </section>
          )}
          {seleccion?.props && (
            <>
              <Ficha sel={seleccion} meta={meta} onCerrar={() => setSeleccion(null)} />
              <DescargaFicha sel={seleccion} />
            </>
          )}
          {!seleccion && <Ayuda ciudad={ciudad} />}
        </aside>
      </div>
    </div>
  );
}

function Mapa({ carpeta, estilo, meta, vista, bloque, seleccion, onSeleccion }) {
  const contenedor = useRef(null);
  const mapa = useRef(null);
  const marcador = useRef(null);
  const bloqueRef = useRef(bloque);
  const [listo, setListo] = useState(false);

  useEffect(() => {
    const map = new MapLibreMap({
      container: contenedor.current,
      style: estilo,
      center: vista.centro,
      zoom: vista.zoom,
      attributionControl: false,
    });
    mapa.current = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new AttributionControl({ compact: true, customAttribution: meta.atribuciones }), "bottom-right");

    map.on("load", () => {
      // La lista de fuentes es larga: empieza plegada (botón ⓘ).
      contenedor.current?.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
      const p = `${carpeta}/${meta.periodo}`;
      map.addSource("barrios", { type: "geojson", data: `${p}/barrios.geojson` });
      map.addSource("hexagonos", { type: "geojson", data: `${p}/hexagonos.geojson` });
      const b = bloqueRef.current;
      // Rellenos: barrios de lejos, hexágonos de cerca.
      map.addLayer({ id: "barrios-relleno", type: "fill", source: "barrios", maxzoom: ZOOM_HEX,
        paint: { "fill-color": expresionColor(b), "fill-opacity": 0.75 } });
      map.addLayer({ id: "hex-relleno", type: "fill", source: "hexagonos", minzoom: ZOOM_HEX,
        paint: { "fill-color": expresionColor(b), "fill-opacity": 0.75 } });
      // Separación de 1-2 px entre zonas (color de superficie).
      map.addLayer({ id: "barrios-separacion", type: "line", source: "barrios", maxzoom: ZOOM_HEX,
        paint: { "line-color": "#ffffff", "line-width": 1.5 } });
      map.addLayer({ id: "hex-separacion", type: "line", source: "hexagonos", minzoom: ZOOM_HEX,
        paint: { "line-color": "#ffffff", "line-width": 1 } });
      // Contorno de barrio sobre los hexágonos, para orientarse.
      map.addLayer({ id: "barrios-contorno", type: "line", source: "barrios", minzoom: ZOOM_HEX,
        paint: { "line-color": "#191919", "line-opacity": 0.45, "line-width": 1.2 } });
      // Confianza baja: línea discontinua.
      map.addLayer({ id: "barrios-baja", type: "line", source: "barrios", maxzoom: ZOOM_HEX, filter: filtroBaja(b),
        paint: { "line-color": "#191919", "line-width": 1.2, "line-dasharray": [2, 2] } });
      map.addLayer({ id: "hex-baja", type: "line", source: "hexagonos", minzoom: ZOOM_HEX, filter: filtroBaja(b),
        paint: { "line-color": "#191919", "line-width": 1, "line-dasharray": [2, 2] } });
      // Zona seleccionada.
      map.addLayer({ id: "barrios-sel", type: "line", source: "barrios", filter: ["==", ["get", "id"], -1],
        paint: { "line-color": "#191919", "line-width": 3 } });
      map.addLayer({ id: "hex-sel", type: "line", source: "hexagonos", filter: ["==", ["get", "id"], ""],
        paint: { "line-color": "#191919", "line-width": 3 } });

      const tooltip = new Popup({ closeButton: false, closeOnClick: false, offset: 12, className: "tooltip" });
      for (const capa of CAPAS_RELLENO) {
        map.on("mousemove", capa, (e) => {
          const f = e.features?.[0];
          if (!f) return;
          map.getCanvas().style.cursor = "pointer";
          const pr = f.properties;
          const v = pr[`s_${bloqueRef.current}`];
          const nombre = capa === "hex-relleno" ? `Hexágono · ${pr.barrio ?? "sin barrio"}` : pr.barrio;
          tooltip.setLngLat(e.lngLat).setHTML(
            `<strong>${escapar(nombre)}</strong><br>${BLOQUES[bloqueRef.current].corto}: ` +
            (v == null ? "sin datos" : `<b>${Math.round(v)}</b> · confianza ${pr[`c_${bloqueRef.current}`]}`),
          ).addTo(map);
        });
        map.on("mouseleave", capa, () => { map.getCanvas().style.cursor = ""; tooltip.remove(); });
        map.on("click", capa, (e) => {
          const f = e.features?.[0];
          if (f) onSeleccion({ tipo: capa === "hex-relleno" ? "hex" : "barrio", props: f.properties,
            punto: { lat: e.lngLat.lat, lon: e.lngLat.lng } });
        });
      }
      setListo(true);
    });
    // StrictMode monta dos veces: al desmontar, el mapa deja de estar listo.
    return () => { setListo(false); mapa.current = null; map.remove(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    bloqueRef.current = bloque;
    const map = mapa.current;
    if (!listo || !map) return;
    for (const capa of CAPAS_RELLENO) map.setPaintProperty(capa, "fill-color", expresionColor(bloque));
    map.setFilter("barrios-baja", filtroBaja(bloque));
    map.setFilter("hex-baja", filtroBaja(bloque));
  }, [bloque, listo]);

  useEffect(() => {
    const map = mapa.current;
    if (!listo || !map) return;
    map.flyTo({ center: vista.centro, zoom: vista.zoom, duration: 1200 });
    marcador.current?.remove();
    marcador.current = vista.marcador ? new Marker({ color: "#191919" }).setLngLat(vista.centro).addTo(map) : null;
  }, [vista, listo]);

  useEffect(() => {
    const map = mapa.current;
    if (!listo || !map) return;
    map.setFilter("barrios-sel", ["==", ["get", "id"], seleccion?.tipo === "barrio" ? seleccion.props.id : -1]);
    map.setFilter("hex-sel", ["==", ["get", "id"], seleccion?.tipo === "hex" ? seleccion.props.id : ""]);
  }, [seleccion, listo]);

  return <div ref={contenedor} className="mapa" aria-label="Mapa del índice" />;
}

function QueMide({ bloque, ciudad, meta, abierta, onToggle }) {
  const d = describirBloque(bloque, ciudad, meta);
  const v = BLOQUES[bloque];
  return (
    <details className="que-mide" open={abierta}
      onToggle={(e) => { if (e.currentTarget.open !== abierta) onToggle(e.currentTarget.open); }}>
      <summary>
        <span>¿Qué mide <strong>{v.nombre}</strong>?</span>
        {bloque !== "total" && <span className="peso">peso {PESOS_V1[bloque]} %</span>}
      </summary>
      <p className="resumen">{d.resumen}</p>
      {d.sinDatos && <p className="sin-datos-aviso" role="note">⚠ Sin datos en {CIUDADES[ciudad].nombre}: {d.sinDatos}</p>}
      {d.cobertura && <p className="cobertura">{d.cobertura}</p>}
      {d.indicadores.length > 0 && <h4>{bloque === "total" ? "Bloques y pesos" : "Indicadores"}</h4>}
      <ul className={bloque === "total" ? "indicadores compacto" : "indicadores"}>
        {d.indicadores.map((i) => (
          <li key={i.nombre}>
            <span className="nombre">{i.nombre}</span>
            {i.detalle && <span className="detalle">{i.detalle}</span>}
            {(i.nivel || i.años || i.fuente) && (
              <span className="meta">
                {[i.nivel, i.años].filter(Boolean).join(" · ")}
                {i.fuente && <><br />Fuente: {i.fuente}</>}
              </span>
            )}
          </li>
        ))}
      </ul>
      {d.calculo.length > 0 && <h4>Cómo se calcula</h4>}
      <ul className="lista">{d.calculo.map((c) => <li key={c}>{c}</li>)}</ul>
      {d.limites.length > 0 && (
        <>
          <h4>A tener en cuenta</h4>
          <ul className="lista">{d.limites.map((c) => <li key={c}>{c}</li>)}</ul>
        </>
      )}
    </details>
  );
}

function Leyenda() {
  return (
    <section className="leyenda" aria-label="Leyenda">
      <div className="escala">
        {TRAMOS.map((t) => <span key={t.desde} style={{ background: t.color }} />)}
      </div>
      <div className="marcas">
        {TRAMOS.map((t) => <span key={t.desde}>{t.desde}</span>)}
        <span>100</span>
      </div>
      <div className="extremos"><span>Nota más baja</span><span>Nota más alta</span></div>
      <div className="claves">
        <span><i className="muestra discontinua" /> Confianza baja</span>
        <span><i className="muestra vacia" /> Sin datos</span>
      </div>
    </section>
  );
}

function Ayuda({ ciudad }) {
  return (
    <section className="ayuda">
      <p>
        La nota va de 0 a 100: <strong>cuanto más alta, mejor</strong>. Compara la zona con el resto
        de {CIUDADES[ciudad].nombre}, pero un 70 no quiere decir que supere al 70 % de las zonas. No sirve
        para comparar ciudades.
      </p>
      <p>De lejos se ven los {CIUDADES[ciudad].unidad}s; acércate para ver los hexágonos (unos 350 m de ancho).</p>
      <p>Pulsa una zona para ver su ficha.</p>
    </section>
  );
}

function Ficha({ sel, meta, onCerrar }) {
  const pr = sel.props;
  const nombreCiudad = CIUDADES[pr.ciudad]?.nombre ?? pr.ciudad;
  const total = pr.s_total;
  const ctx = meta.contexto_municipal?.[pr.ciudad];
  const [detalle, setDetalle] = useState(null); // bloque con la explicación abierta
  return (
    <section className="ficha" aria-label="Ficha de la zona">
      <button className="cerrar" onClick={onCerrar} aria-label="Cerrar ficha">×</button>
      <h2>{sel.direccion ?? (sel.tipo === "hex" ? (pr.barrio ?? "Hexágono") : pr.barrio)}</h2>
      <p className="sub">{sel.tipo === "hex" ? `Hexágono ${pr.id} · ` : pr.ciudad === "lim" ? "Distrito · " : "Barrio · "}{nombreCiudad}</p>

      <div className="nota-total">
        <span className="chip" style={{ background: colorDe(total) ?? "transparent" }} />
        <span className="valor">{total == null ? "—" : Math.round(total)}</span>
        <span className="de">/ 100</span>
        <Confianza c={pr.c_total} />
      </div>
      {pr.c_total && <p className={`explica ${pr.c_total}`}>{explicaConfianza(pr.c_total)}</p>}

      <table className="tabla-bloques">
        <thead><tr><th>Bloque</th><th>Peso</th><th>Nota</th><th>Confianza</th></tr></thead>
        <tbody>
          {Object.keys(PESOS_V1).map((b) => {
            const v = pr[`s_${b}`];
            return (
              <Fragment key={b}>
              <tr>
                <td>
                  <button className="ver-detalle" aria-expanded={detalle === b}
                    aria-label={`${BLOQUES[b].nombre}: qué mide`}
                    onClick={() => setDetalle(detalle === b ? null : b)}>
                    {BLOQUES[b].corto}{BLOQUES[b].experimental ? " ⚗" : ""}
                  </button>
                </td>
                <td className="num">{PESOS_V1[b]} %</td>
                <td>
                  {v == null ? <span className="sin">sin datos</span> : (
                    <div className="barra">
                      <span className="pista"><span style={{ width: `${v}%`, background: colorDe(v) }} /></span>
                      <span className="num">{Math.round(v)}</span>
                    </div>
                  )}
                </td>
                <td>{v == null ? "" : <Confianza c={pr[`c_${b}`]} corta />}</td>
              </tr>
              {detalle === b && <tr className="detalle-bloque"><td colSpan={4}>
                {pr.ciudad === "lim" && v == null ? "Todavía no hay datos de este bloque en Lima." : QUE_MIDE[b]}
              </td></tr>}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      <p className="nota-pie">
        Si falta un bloque, su peso se reparte entre los demás. Pulsa el nombre de un bloque para ver qué mide.
      </p>

      {frasesContexto(ctx, nombreCiudad).length > 0 && (
        <div className="contexto">
          <strong>Contexto municipal</strong> (igual para toda la ciudad):
          {frasesContexto(ctx, nombreCiudad).map((f) => <p key={f}>{f}</p>)}
        </div>
      )}

      {pr.ciudad === "lim" && <CatastroLima distrito={pr.barrio} ubigeo={sel.tipo === "barrio" ? pr.id : pr.ubigeo} />}
    </section>
  );
}

function CatastroLima({ distrito, ubigeo }) {
  return (
    <div className="contexto">
      <strong>Catastro{distrito ? ` · ${distrito}` : ""}</strong>
      <p>
        No hemos encontrado en Lima un servicio público como el Catastro español, que permita rellenar los m², la planta
        y el año de una vivienda. Puedes consultar estas páginas oficiales:
      </p>
      <ul className="lista">
        {enlacesCatastroLima(ubigeo).map((e) => (
          <li key={e.url}><a href={e.url} target="_blank" rel="noreferrer">{e.texto}</a></li>
        ))}
      </ul>
      <p>El comparador y el informe de precios todavía no incluyen Lima.</p>
    </div>
  );
}

function Confianza({ c, corta }) {
  if (!c) return null;
  return <span className={`confianza ${c}`}>{c === "baja" ? "⚠ " : ""}{corta ? CONFIANZA[c] : `Confianza ${CONFIANZA[c].toLowerCase()}`}</span>;
}

function explicaConfianza(c) {
  if (c === "alta") return "Hay datos de la mayoría de bloques para esta zona.";
  if (c === "media") return "Faltan algunos bloques o la zona está en el borde de la ciudad: tómala con cautela.";
  return "Hay pocos datos para esta zona: la nota es solo orientativa.";
}

function formatoMes(p) {
  const [y, m] = p.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("es-ES", { month: "long", year: "numeric" });
}

function escapar(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
