import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import "./guia.css";

const ESPERA = 4000; // tiempo máximo para que aparezca lo que hay que resaltar (datos, carga diferida)

/** Recorrido guiado: resalta cada parte de la pantalla con una explicación. No guarda nada. */
export default function Guia({ pasos, onCerrar }) {
  const [i, setI] = useState(0);
  const [caja, setCaja] = useState(null); // posición de lo resaltado, o null si no está
  const [buscando, setBuscando] = useState(true);
  const sentido = useRef(1);
  const tarjeta = useRef(null);
  const titulo = useRef(null);
  const antes = useRef(document.activeElement);
  const paso = pasos[i];
  const ultimo = i === pasos.length - 1;

  const ir = (n) => {
    if (n < 0) return;
    if (n >= pasos.length) return onCerrar();
    sentido.current = n > i ? 1 : -1;
    setI(n);
  };

  // Al cerrar, el foco vuelve a donde estaba o, si ya no existe (se abrió desde Ayuda), al botón «?».
  useEffect(() => () => setTimeout(() => {
    const previo = antes.current;
    const el = previo?.isConnected && previo !== document.body ? previo : document.querySelector(".guia-abrir");
    el?.focus?.();
  }), []);

  // Busca lo que hay que resaltar y lo sigue si la página se mueve.
  useLayoutEffect(() => {
    let el = null;
    let marco = 0;
    let vivo = true;
    const medir = () => {
      cancelAnimationFrame(marco);
      marco = requestAnimationFrame(() => {
        if (!el?.isConnected) return setCaja(null);
        const r = el.getBoundingClientRect();
        setCaja({ top: r.top, left: r.left, width: r.width, height: r.height });
      });
    };
    const inicio = performance.now();
    setBuscando(true);
    const buscar = () => {
      if (!vivo) return;
      el = document.querySelector(paso.sel);
      const visible = el && el.getClientRects().length > 0;
      // Lo opcional (p. ej. el resultado, si aún no se ha comparado) no se espera: o está o se salta.
      if (!visible && !paso.opcional && performance.now() - inicio < ESPERA) return setTimeout(buscar, 150);
      if (!visible && paso.opcional) {
        const n = i + sentido.current;
        return n >= 0 && n < pasos.length ? setI(n) : onCerrar();
      }
      setBuscando(false);
      if (!visible) return setCaja(null);
      const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({ block: "center", inline: "nearest", behavior: suave ? "smooth" : "auto" });
      medir();
      setTimeout(medir, 450); // tras el desplazamiento suave
    };
    buscar();
    window.addEventListener("resize", medir);
    window.addEventListener("scroll", medir, true);
    return () => {
      vivo = false;
      cancelAnimationFrame(marco);
      window.removeEventListener("resize", medir);
      window.removeEventListener("scroll", medir, true);
    };
  }, [i, paso, pasos.length, onCerrar]);

  useEffect(() => {
    if (!buscando) titulo.current?.focus({ preventScroll: true });
  }, [i, buscando]);

  const teclas = (e) => {
    if (e.key === "Escape") onCerrar();
    else if (e.key === "ArrowRight") ir(i + 1);
    else if (e.key === "ArrowLeft") ir(i - 1);
    else if (e.key === "Tab") {
      // El foco no sale de la tarjeta mientras la guía está abierta.
      const f = [...tarjeta.current.querySelectorAll("button")];
      const [a, z] = [f[0], f.at(-1)];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
      else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    }
  };

  const M = 8; // margen alrededor de lo resaltado
  const hueco = caja && {
    top: caja.top - M, left: caja.left - M, width: caja.width + 2 * M, height: caja.height + 2 * M,
  };
  // La tarjeta va debajo si cabe; si no, encima; si no, abajo del todo.
  const alto = window.innerHeight;
  const posicion = !hueco || window.innerWidth < 640 ? "abajo"
    : hueco.top + hueco.height + 240 < alto ? "debajo" : hueco.top > 260 ? "encima" : "abajo";
  const estilo = posicion === "abajo" ? {} : {
    left: Math.min(Math.max(12, hueco.left), window.innerWidth - 392),
    ...(posicion === "debajo" ? { top: hueco.top + hueco.height + 12 } : { bottom: alto - hueco.top + 12 }),
  };

  return createPortal(
    <div className="guia" onKeyDown={teclas}>
      <div className={`guia-hueco${hueco ? "" : " sin"}`} style={hueco ?? undefined} aria-hidden="true" />
      <div ref={tarjeta} className={`guia-tarjeta ${posicion}`} style={estilo}
        role="dialog" aria-modal="true" aria-labelledby="guia-titulo" aria-describedby="guia-texto">
        <p className="guia-contador">Paso {i + 1} de {pasos.length}</p>
        <h2 id="guia-titulo" ref={titulo} tabIndex={-1}>{paso.titulo}</h2>
        <p id="guia-texto">{buscando ? "Cargando…" : paso.texto}</p>
        <div className="guia-puntos" aria-hidden="true">
          {pasos.map((p, n) => <i key={p.sel} className={n === i ? "activo" : ""} />)}
        </div>
        <div className="guia-botones">
          <button type="button" className="guia-salir" onClick={onCerrar}>Salir</button>
          <span>
            {i > 0 && <button type="button" onClick={() => ir(i - 1)}>Anterior</button>}
            <button type="button" className="activo" onClick={() => ir(i + 1)}>{ultimo ? "Terminar" : "Siguiente"}</button>
          </span>
        </div>
      </div>
    </div>,
    document.body,
  );
}
