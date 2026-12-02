import { Component, Suspense, lazy, useCallback, useEffect, useState } from "react";
import Inicio from "./Inicio.jsx";
import SelectorPais from "./SelectorPais.jsx";
import { guardarPais, paisGuardado } from "./ciudades.js";
import { pasos } from "./guia.js";

// Cada herramienta se descarga al abrirla: así la portada no carga el mapa completo.
const App = lazy(() => import("./App.jsx"));
const Comparador = lazy(() => import("./Comparador.jsx"));
const ComparadorLima = lazy(() => import("./ComparadorLima.jsx"));
const Informe = lazy(() => import("./Informe.jsx"));
const Ayuda = lazy(() => import("./Ayuda.jsx"));
const Guia = lazy(() => import("./Guia.jsx"));

const VISTAS = { "#mapa": "mapa", "#comparar": "comparar", "#informe": "informe", "#ayuda": "ayuda" };
const CON_GUIA = ["mapa", "comparar"];
const vistaActual = () => VISTAS[window.location.hash] ?? "inicio";

/** Navegación entre la portada, el mapa, el comparador de pisos y el informe de precios. */
export default function Raiz() {
  const [vista, setVista] = useState(vistaActual);
  const [pais, setPais] = useState(paisGuardado);
  const [destino, setDestino] = useState(null); // dirección buscada en la portada; nunca va en la URL
  const [guia, setGuia] = useState(null); // recorrido abierto ("mapa" o "comparar"); no se guarda

  useEffect(() => {
    const alCambiar = () => {
      setVista(vistaActual());
      setGuia((g) => (g === vistaActual() ? g : null)); // al cambiar de sección, se cierra
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  const elegirPais = (p) => {
    setPais(p);
    setDestino(null); // una dirección pendiente sería del otro país
    guardarPais(p);
  };
  const abrirGuia = (seccion) => {
    setGuia(seccion);
    window.location.hash = `#${seccion}`;
  };
  const irAlMapa = (d) => {
    setDestino(d);
    window.location.hash = "#mapa";
  };
  const cerrarGuia = useCallback(() => setGuia(null), []);
  const enlace = (v) => ({ href: `#${v}`, "aria-current": vista === v ? "page" : undefined });

  return (
    <div className="raiz">
      <nav className="raiz-nav" aria-label="Secciones">
        <div className="raiz-cabeza">
          <a className="raiz-marca" {...enlace("inicio")} aria-label="Value Map, inicio">
            <svg viewBox="0 0 32 32" aria-hidden="true">
              <path d="M16 2 28 9v14l-12 7L4 23V9Z" fill="#1757ac" />
              <path d="m10 12 6 10 6-10" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Value Map
          </a>
          <SelectorPais pais={pais} onPais={elegirPais} />
        </div>
        <div className="raiz-enlaces">
          <a {...enlace("mapa")}>Mapa</a>
          <a {...enlace("comparar")}>Comparar <small>Demo</small></a>
          <a {...enlace("informe")}>Informe</a>
          <a {...enlace("ayuda")}>Ayuda</a>
        </div>
      </nav>
      {pais === "pe" && vista === "informe" && (
        <p className="pais-aviso" role="note">
          <strong>Aquí solo hay datos de España.</strong> Para Perú, de momento, tienes
          el <a href="#mapa">mapa</a> y el <a href="#comparar">comparador de Lima</a>.
        </p>
      )}
      <main className="raiz-vista">
        <Limite key={vista === "mapa" || vista === "comparar" ? `${vista}-${pais}` : vista}>
          <Suspense fallback={<div className="cargando" role="status">Cargando…</div>}>
            {vista === "inicio" && <Inicio pais={pais} onPais={elegirPais} onDireccion={irAlMapa} />}
            {vista === "mapa" && <App key={pais} pais={pais} destino={destino} onDestino={() => setDestino(null)} />}
            {vista === "comparar" && (pais === "pe" ? <ComparadorLima /> : <Comparador />)}
            {vista === "informe" && <Informe />}
            {vista === "ayuda" && <Ayuda pais={pais} onGuia={abrirGuia} />}
          </Suspense>
        </Limite>
      </main>
      {CON_GUIA.includes(vista) && ( // siempre montado: al cerrar la guía, el foco vuelve aquí
        <button type="button" className="guia-abrir" onClick={() => setGuia(vista)}
          aria-label={`Guía: cómo usar ${vista === "mapa" ? "el mapa" : "el comparador"}`}>
          <b aria-hidden="true">?</b> <span>Cómo se usa</span>
        </button>
      )}
      {guia && guia === vista && (
        <Suspense fallback={null}>
          <Guia key={`${guia}-${pais}`} pasos={pasos(guia, pais)} onCerrar={cerrarGuia} />
        </Suspense>
      )}
    </div>
  );
}

/** Si una pantalla no se puede descargar o falla, se explica en vez de quedar en blanco. */
class Limite extends Component {
  state = { fallo: false };

  static getDerivedStateFromError() {
    return { fallo: true };
  }

  render() {
    if (!this.state.fallo) return this.props.children;
    return (
      <div className="error" role="alert">
        <p>No hemos podido abrir esta pantalla. Comprueba tu conexión y vuelve a cargar la página.</p>
        <button className="activo" onClick={() => window.location.reload()}>Volver a cargar</button>
      </div>
    );
  }
}
