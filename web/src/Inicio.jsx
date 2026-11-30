import { useEffect, useMemo, useState } from "react";
import { Buscador } from "./Buscador.jsx";
import { cargarMeta, cargarPrecios } from "./cargar.js";
import { TRAMOS, colorDe } from "./escala.js";
import { siluetas } from "./siluetas.js";

const numero = (n) => n.toLocaleString("es-ES", { useGrouping: "always" });

const HERRAMIENTAS = [
  {
    href: "#mapa", titulo: "Mapa de zonas", accion: "Explorar el mapa",
    texto: "Mira la nota de cada zona de 0 a 100 y qué hay detrás: servicios y, en Barcelona, también seguridad, ruido y tráfico.",
    icono: <path d="M9 4 3 6.5v13L9 17l6 2.5 6-2.5V4l-6 2.5L9 4Zm0 0v13m6-10.5v13" />,
  },
  {
    href: "#comparar", titulo: "Comparar dos pisos", demo: true, accion: "Comparar pisos",
    texto: "Pon dos pisos lado a lado: lo que piden, una estimación orientativa, la evolución de la zona y lo que más te importa.",
    icono: <path d="M4 20V9l4-3 4 3v11m0 0V5l4-3 4 3v15M3 20h18M8 12v1m0 3v1m8-9v1m0 3v1m0 3v1" />,
  },
  {
    href: "#informe", titulo: "Informe de precios", accion: "Ver un informe",
    texto: "Consulta los precios de venta registrados y cómo han cambiado. También puedes descargarlos en PDF.",
    icono: <path d="M6 3h8l4 4v14H6V3Zm8 0v4h4M9 17v-3m3 3v-6m3 6v-4" />,
  },
];

const PASOS = [
  ["Busca una dirección", "Escribe la calle y el número de un piso de Barcelona o Sabadell."],
  ["Conoce la zona", "Revisa las notas, de dónde salen los datos y cuánto te puedes fiar de ellos."],
  ["Compara antes de visitar", "Pon dos pisos lado a lado y prepara las preguntas para la visita."],
];

const SI = [
  "Reúne datos públicos que suelen estar repartidos en muchas webs.",
  "Muestra las fuentes y avisa cuando hay pocos datos.",
  "Compara el precio que piden con una estimación basada en ventas registradas.",
];
const NO = [
  "No predice cuánto subirá un piso: los dos modelos que hemos probado no han superado las pruebas.",
  "No es una tasación ni un consejo financiero.",
  "En Sabadell, las notas solo incluyen servicios y el precio es una media de toda la ciudad.",
];

/** Portada: buscador, mapa real de Barcelona y qué hace (y qué no) Value Map. */
export default function Inicio({ onDireccion }) {
  const [datos, setDatos] = useState(null);
  const [meta, setMeta] = useState(null);

  // Si algo no carga, la portada funciona igual, sin el mapa, las cifras o la lista de fuentes.
  useEffect(() => {
    let vigente = true;
    cargarPrecios().then((d) => { if (vigente) setDatos(d); }).catch(console.error);
    cargarMeta().then((m) => { if (vigente) setMeta(m); }).catch(console.error);
    return () => { vigente = false; };
  }, []);

  return (
    <div className="ini">
      <section className="ini-portada">
        <div className="ini-ancho ini-portada-rejilla">
          <div>
            <p className="ini-sello">Prototipo · Barcelona y Sabadell</p>
            <h1>Conoce la zona antes de comprar tu piso</h1>
            <p className="ini-entrada">
              Consulta servicios, precios de venta y, en Barcelona, también seguridad, ruido y tráfico. Con datos
              públicos y explicados con claridad.
            </p>
            <Buscador onElegir={onDireccion} etiqueta="Buscar la dirección de un piso"
              ejemplo="Calle, número y ciudad" />
            <p className="ini-privacidad">
              Enviamos el texto al ICGC para situarlo en el mapa. Value Map no guarda la dirección.
            </p>
            <p className="ini-enlaces">
              <a href="#mapa">Explorar el mapa</a>
              <a href="#comparar">Comparar dos pisos</a>
            </p>
          </div>
          {datos && <MiniMapa contornos={datos.contornos} />}
        </div>
      </section>

      {datos && <Cifras datos={datos} />}

      <section className="ini-ancho ini-bloque">
        <h2>Tres formas de decidir con más información</h2>
        <div className="ini-tarjetas">
          {HERRAMIENTAS.map((h) => (
            <a className="ini-tarjeta" href={h.href} key={h.href}>
              <svg viewBox="0 0 24 24" aria-hidden="true">{h.icono}</svg>
              <h3>{h.titulo} {h.demo && <small>Demo</small>}</h3>
              <p>{h.texto}</p>
              <span>{h.accion} <i aria-hidden="true">→</i></span>
            </a>
          ))}
        </div>
      </section>

      <section className="ini-franja">
        <div className="ini-ancho ini-bloque">
          <h2>Cómo funciona</h2>
          <ol className="ini-pasos">
            {PASOS.map(([titulo, texto]) => <li key={titulo}><h3>{titulo}</h3><p>{texto}</p></li>)}
          </ol>
        </div>
      </section>

      <section className="ini-ancho ini-bloque">
        <h2>Qué puede decirte Value Map y qué no</h2>
        <div className="ini-claro">
          <div><h3>Qué hace</h3><ul>{SI.map((t) => <li key={t}>{t}</li>)}</ul></div>
          <div className="no"><h3>Qué no hace</h3><ul>{NO.map((t) => <li key={t}>{t}</li>)}</ul></div>
        </div>
      </section>

      <section className="ini-ancho ini-agencias">
        <div>
          <h2>¿Trabajas en una inmobiliaria?</h2>
          <p>Habla del precio con datos registrados. Descarga un informe de ejemplo y mira cómo podría quedar con tu marca.</p>
        </div>
        <a className="ini-boton" href="#informe">Ver un informe</a>
      </section>

      <footer className="ini-pie">
        <div className="ini-ancho">
          <p><strong>Value Map</strong> · Prototipo. La información es orientativa.</p>
          {(meta || datos) && (
            <details>
              <summary>Fuentes de los datos</summary>
              <ul>
                {datos && (
                  <li>Precios: <a href={datos.precios.url} target="_blank" rel="noreferrer">{datos.precios.fuente}</a></li>
                )}
                {meta?.atribuciones.map((a) => <li key={a}>{a}</li>)}
                <li>Búsqueda de direcciones: ICGC, CC BY 4.0</li>
                <li>Datos de los inmuebles: Dirección General del Catastro</li>
              </ul>
              <p>
                © OpenStreetMap: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">licencia
                y colaboradores</a>.
              </p>
            </details>
          )}
        </div>
      </footer>
    </div>
  );
}

function Cifras({ datos }) {
  const { barrios, precios } = datos;
  const ventas = Object.values(precios.ciudades).reduce((s, c) => s + (c.hoy?.ventas ?? 0), 0);
  const desde = Math.min(...Object.keys(precios.ciudades.bcn.serie).map(Number));
  return (
    <section className="ini-ancho" aria-label="Los datos en cifras">
      <dl className="ini-cifras">
        <div><dt>barrios en el mapa</dt><dd>{numero(barrios.length)}</dd></div>
        <div><dt>ventas de vivienda usada en los últimos 12 meses publicados</dt><dd>{numero(ventas)}</dd></div>
        <div><dt>primer año de la serie de precios</dt><dd>{desde}</dd></div>
      </dl>
    </section>
  );
}

/** Mapa de Barcelona con las notas reales (sin cargar el mapa completo). */
function MiniMapa({ contornos }) {
  const [activo, setActivo] = useState(null);
  const { ancho, alto, zonas } = useMemo(
    () => siluetas(contornos.filter((f) => f.properties.ciudad === "bcn")), [contornos],
  );
  const texto = (p) => `${p.barrio}: ${p.s_total == null ? "sin datos" : `${Math.round(p.s_total)} de 100`}`;
  return (
    <figure className="ini-mapa">
      <figcaption><strong>Nota total por barrio</strong> Barcelona</figcaption>
      <svg viewBox={`0 0 ${ancho} ${alto}`} role="img"
        aria-label="Mapa de los barrios de Barcelona según su nota total. Las notas se pueden consultar en el mapa de zonas."
        onPointerLeave={() => setActivo(null)}>
        {zonas.map(({ props, d }) => (
          <path key={props.id} d={d} fill={colorDe(props.s_total) ?? "#ffffff"}
            className={activo?.id === props.id ? "activo" : undefined}
            onPointerEnter={() => setActivo(props)} onPointerDown={() => setActivo(props)} />
        ))}
      </svg>
      <p className="ini-mapa-dato">{activo ? texto(activo) : "Señala o toca un barrio para ver su nota"}</p>
      <div className="ini-escala" aria-hidden="true">
        <span>0</span>{TRAMOS.map((t) => <i key={t.desde} style={{ background: t.color }} />)}<span>100</span>
      </div>
      <p className="ini-mapa-pista">Más alta = mejor. Compara barrios de Barcelona; no mide si los precios subirán.</p>
    </figure>
  );
}
