import { useId } from "react";
import { PAISES } from "./ciudades.js";

// En SVG y no como emoji: Windows no dibuja los emojis de banderas.
const FRANJAS = {
  es: <><path fill="#c60b1e" d="M0 0h24v16H0z" /><path fill="#ffc400" d="M0 4h24v8H0z" /></>,
  pe: <><path fill="#d91023" d="M0 0h24v16H0z" /><path fill="#ffffff" d="M8 0h8v16H8z" /></>,
};

function Bandera({ pais }) {
  return <svg className="pais-bandera" viewBox="0 0 24 16" aria-hidden="true">{FRANJAS[pais]}</svg>;
}

/**
 * Elegir país. Son botones de opción nativos: se usan con las flechas del teclado.
 * `grande`: tarjetas con las ciudades (portada); si no, versión compacta (barra superior).
 */
export default function SelectorPais({ pais, onPais, grande = false, titulo = "País" }) {
  const grupo = useId();
  return (
    <fieldset className={grande ? "pais pais-grande" : "pais"}>
      <legend className={grande ? undefined : "solo-lector"}>{titulo}</legend>
      {Object.entries(PAISES).map(([p, v]) => (
        <label key={p} className={p === pais ? "elegido" : undefined}>
          <input className="solo-lector" type="radio" name={grupo} value={p} checked={p === pais}
            onChange={() => onPais(p)} />
          <Bandera pais={p} />
          <span className="pais-texto">
            <strong>{v.nombre}</strong>
            {grande && <small>{v.lugares}</small>}
          </span>
          {grande && <span className="pais-marca" aria-hidden="true">{p === pais ? "✓" : ""}</span>}
        </label>
      ))}
    </fieldset>
  );
}
