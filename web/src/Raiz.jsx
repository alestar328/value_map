import { Component, Suspense, lazy, useEffect, useState } from "react";
import Inicio from "./Inicio.jsx";

// Cada herramienta se descarga al abrirla: así la portada no carga el mapa completo.
const App = lazy(() => import("./App.jsx"));
const Comparador = lazy(() => import("./Comparador.jsx"));
const Informe = lazy(() => import("./Informe.jsx"));

const VISTAS = { "#mapa": "mapa", "#comparar": "comparar", "#informe": "informe" };
const vistaActual = () => VISTAS[window.location.hash] ?? "inicio";

/** Navegación entre la portada, el mapa, el comparador de pisos y el informe de precios. */
export default function Raiz() {
  const [vista, setVista] = useState(vistaActual);
  const [destino, setDestino] = useState(null); // dirección buscada en la portada; nunca va en la URL

  useEffect(() => {
    const alCambiar = () => {
      setVista(vistaActual());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  const irAlMapa = (d) => {
    setDestino(d);
    window.location.hash = "#mapa";
  };
  const enlace = (v) => ({ href: `#${v}`, "aria-current": vista === v ? "page" : undefined });

  return (
    <div className="raiz">
      <nav className="raiz-nav" aria-label="Secciones">
        <a className="raiz-marca" {...enlace("inicio")} aria-label="Value Map, inicio">
          <svg viewBox="0 0 32 32" aria-hidden="true">
            <path d="M16 2 28 9v14l-12 7L4 23V9Z" fill="#1757ac" />
            <path d="m10 12 6 10 6-10" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Value Map
        </a>
        <div className="raiz-enlaces">
          <a {...enlace("mapa")}>Mapa</a>
          <a {...enlace("comparar")}>Comparar <small>Demo</small></a>
          <a {...enlace("informe")}>Informe</a>
        </div>
      </nav>
      <main className="raiz-vista">
        <Limite key={vista}>
          <Suspense fallback={<div className="cargando" role="status">Cargando…</div>}>
            {vista === "inicio" && <Inicio onDireccion={irAlMapa} />}
            {vista === "mapa" && <App destino={destino} onDestino={() => setDestino(null)} />}
            {vista === "comparar" && <Comparador />}
            {vista === "informe" && <Informe />}
          </Suspense>
        </Limite>
      </main>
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
