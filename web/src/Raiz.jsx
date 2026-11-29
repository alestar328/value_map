import { useEffect, useState } from "react";
import App from "./App.jsx";
import Comparador from "./Comparador.jsx";
import Informe from "./Informe.jsx";

const VISTAS = { "#mapa": "mapa", "#comparar": "comparar", "#informe": "informe" };
const vistaActual = () => VISTAS[window.location.hash] ?? "mapa";

/** Navegación entre el mapa, el comparador de pisos y el informe de precios. */
export default function Raiz() {
  const [vista, setVista] = useState(vistaActual);

  useEffect(() => {
    const alCambiar = () => {
      setVista(vistaActual());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);

  return (
    <div className="raiz">
      <nav className="raiz-nav" aria-label="Secciones">
        <a href="#mapa" aria-current={vista === "mapa" ? "page" : undefined}>Mapa de zonas</a>
        <a href="#comparar" aria-current={vista === "comparar" ? "page" : undefined}>
          Comparar pisos <small>Demo</small>
        </a>
        <a href="#informe" aria-current={vista === "informe" ? "page" : undefined}>Informe de precios</a>
      </nav>
      <div className="raiz-vista">
        {vista === "comparar" ? <Comparador /> : vista === "informe" ? <Informe /> : <App />}
      </div>
    </div>
  );
}
