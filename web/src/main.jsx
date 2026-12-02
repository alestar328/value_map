import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "maplibre-gl/dist/maplibre-gl.css";
import "./styles.css";
import "./comparador.css";
import "./inicio.css";
import "./guia.css";
import Raiz from "./Raiz.jsx";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <Raiz />
  </StrictMode>,
);
