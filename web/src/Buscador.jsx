import { useEffect, useId, useRef, useState } from "react";
import { pedir } from "./cargar.js";

/** Buscador de direcciones vía /api/buscar: ICGC (Barcelona y Sabadell) o, con ciudad="lim", Photon (Lima). */
export function Buscador({
  onElegir, etiqueta = "Buscar dirección", ejemplo = "Busca una dirección (calle, número y ciudad)", ciudad,
}) {
  const idLista = useId();
  const [texto, setTexto] = useState("");
  const [resultados, setResultados] = useState([]);
  const [estado, setEstado] = useState(null); // null | "buscando" | "nada" | "error"
  const [abierto, setAbierto] = useState(false);
  const [activo, setActivo] = useState(0);
  const peticion = useRef(0);
  const campo = useRef(null);

  useEffect(() => {
    const q = texto.trim();
    if (q.length < 4) {
      setResultados([]);
      setEstado(null);
      return;
    }
    const id = ++peticion.current;
    const t = setTimeout(async () => {
      setEstado("buscando");
      try {
        const r = await pedir("buscar", ciudad ? { q, ciudad } : { q });
        const d = await r.json();
        if (id !== peticion.current) return;
        if (!r.ok) throw new Error(d.error);
        setResultados(d.resultados);
        setActivo(0);
        setEstado(d.resultados.length ? null : "nada");
      } catch {
        if (id === peticion.current) setEstado("error");
      }
    }, ciudad === "lim" ? 700 : 350); // Photon pide un uso moderado
    return () => clearTimeout(t);
  }, [texto, ciudad]);

  const elegir = (d) => {
    setTexto(d.etiqueta);
    setAbierto(false);
    campo.current?.blur(); // en el móvil, cierra el teclado para que se vea la ficha
    onElegir(d);
  };

  return (
    <div className="buscador" role="search">
      <input
        ref={campo}
        type="search"
        value={texto}
        placeholder={ejemplo}
        aria-label={etiqueta}
        aria-expanded={abierto && resultados.length > 0}
        aria-controls={idLista}
        onChange={(e) => { setTexto(e.target.value); setAbierto(true); }}
        onFocus={() => setAbierto(true)}
        onBlur={() => setTimeout(() => setAbierto(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.preventDefault(); // que no envíe el formulario del comparador
          if (!resultados.length) return;
          if (e.key === "ArrowDown") { e.preventDefault(); setActivo((a) => Math.min(a + 1, resultados.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setActivo((a) => Math.max(a - 1, 0)); }
          if (e.key === "Enter") elegir(resultados[activo]);
          if (e.key === "Escape") setAbierto(false);
        }}
      />
      {abierto && (resultados.length > 0 || estado) && (
        <ul id={idLista} className="buscador-lista" role="listbox">
          {resultados.map((d, i) => (
            <li key={d.etiqueta} role="option" aria-selected={i === activo} className={i === activo ? "activo" : ""}
              onMouseDown={(e) => { e.preventDefault(); elegir(d); }}>
              {d.etiqueta}
            </li>
          ))}
          {estado === "buscando" && !resultados.length && <li className="estado">Buscando…</li>}
          {estado === "nada" && <li className="estado">No encuentro esa dirección en {ciudad === "lim" ? "Lima" : "Barcelona ni en Sabadell"}.</li>}
          {estado === "error" && <li className="estado">El buscador no responde; prueba en unos minutos.</li>}
        </ul>
      )}
    </div>
  );
}

/** Descarga del PDF de la ficha (/api/ficha). Sin clave en modo demo (ver api/_lib/claves.js). */
export function DescargaFicha({ sel }) {
  const [estado, setEstado] = useState(null);

  if (sel.tipo !== "hex" || !sel.punto) {
    return (
      <section className="descarga">
        <h3>Ficha en PDF</h3>
        <p>Busca una dirección o acércate al mapa y pulsa un hexágono para descargar su ficha.</p>
      </section>
    );
  }

  const descargar = async () => {
    setEstado("generando");
    const datos = { lat: sel.punto.lat, lon: sel.punto.lon };
    if (sel.direccion) datos.direccion = sel.direccion;
    try {
      const r = await pedir("ficha", datos);
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        setEstado(d.error ?? `Error ${r.status}`);
        return;
      }
      const url = URL.createObjectURL(await r.blob());
      const a = Object.assign(document.createElement("a"), {
        href: url,
        download: `ficha-${(sel.direccion ?? sel.props.id).replace(/[^\p{L}\p{N}]+/gu, "-").toLowerCase()}.pdf`,
      });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      setEstado("ok");
    } catch {
      setEstado("No se ha podido generar la ficha; prueba de nuevo.");
    }
  };

  return (
    <section className="descarga">
      <h3>Ficha en PDF</h3>
      <button className="activo" disabled={estado === "generando"} onClick={descargar}>
        {estado === "generando" ? "Generando…" : "Descargar ficha PDF"}
      </button>
      {estado && !["generando", "ok"].includes(estado) && <p className="error-descarga" role="alert">{estado}</p>}
      {estado === "ok" && <p className="ok-descarga">Ficha descargada.</p>}
    </section>
  );
}
