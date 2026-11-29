import { useEffect, useState } from "react";
import { cargarPrecios } from "./cargar.js";
import { CIUDADES, euros, pct } from "./comparador.js";
import { AVISOS, MARCA, datosInforme, fraseCiudad, mesAño } from "./informe.js";
import "./comparador.css";

/** Informe de precios de un barrio con la marca de la inmobiliaria. */
export default function Informe() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(false);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    let vigente = true;
    cargarPrecios()
      .then((d) => { if (vigente) setDatos(d); })
      .catch((e) => {
        console.error(e);
        if (vigente) setError(true);
      });
    return () => { vigente = false; };
  }, [intento]);

  if (error) {
    return (
      <div className="error" role="alert">
        <p>No hemos podido cargar los precios. Comprueba tu conexión e inténtalo de nuevo.</p>
        <button className="activo" onClick={() => { setError(false); setIntento((n) => n + 1); }}>Reintentar</button>
      </div>
    );
  }
  if (!datos) return <div className="cargando" role="status">Cargando los precios…</div>;
  return <Contenido {...datos} />;
}

function Contenido({ barrios, precios }) {
  const primero = (c) => barrios.find((b) => b.ciudad === c);
  const [elegido, setElegido] = useState(() => barrios.find((b) => b.barrio === "Sant Andreu") ?? primero("bcn"));
  const [estado, setEstado] = useState(null); // null | generando | ok | error
  const d = datosInforme(elegido, precios);
  const elegir = (b) => {
    setElegido(b);
    setEstado(null);
  };

  const descargar = async () => {
    setEstado("generando");
    try {
      const { informePdf } = await import("./informe_pdf.js");
      const url = URL.createObjectURL(new Blob([await informePdf(d, MARCA)], { type: "application/pdf" }));
      const nombre = `${d.barrio}-${d.ciudad}`.replace(/[^\p{L}\p{N}]+/gu, "-").toLowerCase();
      Object.assign(document.createElement("a"), { href: url, download: `informe-precios-${nombre}.pdf` }).click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      setEstado("ok");
    } catch (e) {
      console.error(e);
      setEstado("error");
    }
  };

  return (
    <div className="comp">
      <div className="comp-contenido">
        <header className="comp-intro">
          <h1>Informe de precios del barrio</h1>
          <p>Precios de venta registrados, para hablar del precio con datos. Elige el barrio y descarga el PDF con tu marca.</p>
        </header>

        <div className="inf-selectores">
          <div className="comp-campo">
            <label htmlFor="inf-ciudad">Ciudad</label>
            <select id="inf-ciudad" value={elegido.ciudad} onChange={(e) => elegir(primero(e.target.value))}>
              {Object.entries(CIUDADES).map(([c, n]) => <option key={c} value={c}>{n}</option>)}
            </select>
          </div>
          <div className="comp-campo">
            <label htmlFor="inf-barrio">Barrio</label>
            <select id="inf-barrio" value={elegido.id}
              onChange={(e) => elegir(barrios.find((b) => String(b.id) === e.target.value))}>
              {barrios.filter((b) => b.ciudad === elegido.ciudad).map((b) => <option key={b.id} value={b.id}>{b.barrio}</option>)}
            </select>
          </div>
        </div>

        <article className="inf-hoja">
          <p className="inf-marca" style={{ background: MARCA.color }}>{MARCA.nombre}</p>
          <div className="inf-cuerpo">
            <h2>{d.barrio} <small>{d.ciudad} · Vivienda usada</small></h2>
            {d.motivo && (
              <p className="comp-ojo">
                <strong>{d.motivo}</strong> Todas las cifras son la media de toda la ciudad de {d.ciudad}, no del barrio.
              </p>
            )}
            <p className="comp-etiqueta">
              {d.nivel === "barrio" ? "Precio medio de venta en el barrio" : `Precio medio de venta en ${d.ciudad}`}
            </p>
            <p className="comp-valor">{euros(d.hoy.eur_m2)}/m²</p>
            {d.nivel === "barrio" && <p><strong>{fraseCiudad(d)}</strong> ({euros(d.ciudadHoy.eur_m2)}/m²).</p>}
            <p className="comp-pista">
              Entre {mesAño(d.hoy.desde)} y {mesAño(d.hoy.hasta)} · {d.hoy.ventas.toLocaleString("es-ES", { useGrouping: "always" })} ventas
              registradas. Precio por m² construido.
            </p>

            <div className="comp-tabla">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Cuánto ha cambiado</th>
                    <th scope="col">{d.nivel === "barrio" ? "Barrio" : d.ciudad}</th>
                    {d.nivel === "barrio" && <th scope="col">{d.ciudad}</th>}
                  </tr>
                </thead>
                <tbody>
                  {d.cambios.map((c) => (
                    <tr key={c.desde}>
                      <th scope="row">De {c.desde} a {c.hasta}</th>
                      <td>{c.zona == null ? "sin datos" : pct(c.zona)}</td>
                      {d.nivel === "barrio" && <td>{c.ciudad == null ? "sin datos" : pct(c.ciudad)}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="comp-pista">Los cambios comparan años naturales; el precio de arriba es de los últimos 12 meses publicados. El PDF
              incluye también el gráfico y los precios de cada año.</p>

            <button type="button" className="comp-comparar" disabled={estado === "generando"} onClick={descargar}>
              {estado === "generando" ? "Generando…" : "Descargar informe PDF"}
            </button>
            <p role="status" className="inf-estado">
              {estado === "ok" && "Informe descargado."}
              {estado === "error" && "No se ha podido crear el informe. Inténtalo de nuevo."}
            </p>
          </div>
        </article>

        <section className="comp-tarjeta comp-metodo">
          <h3>Cómo leer este informe</h3>
          <ul>{AVISOS.map((a) => <li key={a}>{a}</li>)}</ul>
          <p>
            Fuente: <a href={d.url} target="_blank" rel="noreferrer">{d.fuente}</a>. Datos hasta {mesAño(d.hoy.hasta)}.
            Solo se usan periodos con {d.minVentas} ventas o más.
          </p>
        </section>
      </div>
    </div>
  );
}
