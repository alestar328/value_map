import { latLngToCell } from "h3-js";
import { useEffect, useRef, useState } from "react";
import { Buscador } from "./Buscador.jsx";
import { cargarHexagonos, cargarLima } from "./cargar.js";
import { enlacesCatastroLima } from "./ciudades.js";
import {
  MARGEN_M, MARGEN_NOTA, MONEDAS, compararPrecio, compararServicios, dinero, metros, validar,
} from "./comparadorLima.js";

const IDS = ["A", "B"];
const VACIO = { precio: "", m2: "", zona: null, direccion: null, version: 0 };

/** Comparador de dos departamentos de Lima (cálculos en comparadorLima.js). */
export default function ComparadorLima() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(false);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    let vigente = true;
    cargarLima()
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
        <p>Los datos de Lima no están disponibles en este momento. Inténtalo más tarde o elige España arriba.</p>
        <button className="activo" onClick={() => { setError(false); setIntento((n) => n + 1); }}>Reintentar</button>
      </div>
    );
  }
  if (!datos) return <div className="cargando" role="status">Cargando los datos…</div>;
  return <Formulario datos={datos} />;
}

function Formulario({ datos }) {
  const distritos = datos.contornos.map((f) => f.properties)
    .sort((a, b) => a.barrio.localeCompare(b.barrio, "es"));
  const id = (nombre) => String((distritos.find((d) => d.barrio === nombre) ?? distritos[0]).id);
  const [deptos, setDeptos] = useState(() => ({
    A: { ...VACIO, distrito: id("Miraflores") }, B: { ...VACIO, distrito: id("San Borja") },
  }));
  const [moneda, setMoneda] = useState("USD");
  const [visto, setVisto] = useState(false);
  const [envios, setEnvios] = useState(0);
  const resultado = useRef(null);
  const formulario = useRef(null);

  const errores = { A: validar(deptos.A, moneda), B: validar(deptos.B, moneda) };
  const hayErrores = IDS.some((d) => Object.keys(errores[d]).length > 0);
  const cambiar = (d, cambios) => setDeptos((x) => ({ ...x, [d]: { ...x[d], ...cambios } }));

  // Al pulsar "Comparar": al resultado o, si hay errores, al primer campo que corregir.
  useEffect(() => {
    if (!envios) return;
    const mal = formulario.current?.querySelector('[aria-invalid="true"]');
    if (mal) {
      mal.focus();
      return;
    }
    const suave = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    resultado.current?.focus({ preventScroll: true });
    resultado.current?.scrollIntoView({ block: "start", behavior: suave ? "smooth" : "auto" });
  }, [envios]);

  return (
    <div className="comp">
      <p className="comp-aviso" role="note">
        <strong>Demo.</strong> Compara los precios que escribes y los servicios de cada zona.{" "}
        <strong>No estima cuánto vale un departamento:</strong> no tenemos precios de venta de Lima.
      </p>
      <div className="comp-contenido">
        <header className="comp-intro">
          <h1>Compara dos departamentos en Lima</h1>
          <p>Mira cuál cuesta menos por m² y qué tienes cerca en cada zona.</p>
        </header>

        <form ref={formulario} noValidate
          onSubmit={(e) => { e.preventDefault(); setVisto(true); setEnvios((n) => n + 1); }}>
          <div className="comp-pisos">
            {IDS.map((d) => (
              <Departamento key={d} id={d} depto={deptos[d]} distritos={distritos} moneda={moneda}
                periodo={datos.meta.periodo} errores={visto ? errores[d] : {}} onCambio={(c) => cambiar(d, c)} />
            ))}
          </div>
          <div className="comp-acciones">
            <fieldset className="comp-plazos">
              <legend>¿En qué moneda están los dos precios?</legend>
              {Object.entries(MONEDAS).map(([m, { texto }]) => (
                <label key={m} className={m === moneda ? "activo" : ""}>
                  <input type="radio" name="moneda" checked={m === moneda} onChange={() => setMoneda(m)} />
                  {texto}
                </label>
              ))}
            </fieldset>
            <button type="submit" className="comp-comparar">Comparar departamentos</button>
          </div>
        </form>

        {visto && (
          <section className="comp-resultado" ref={resultado} tabIndex={-1} aria-label="Resultado de la comparación">
            {hayErrores
              ? <h2>Revisa los datos marcados para ver la comparación</h2>
              : <Resultado deptos={deptos} distritos={distritos} moneda={moneda} meta={datos.meta} />}
          </section>
        )}
      </div>
    </div>
  );
}

function Departamento({ id, depto, distritos, moneda, periodo, errores, onCambio }) {
  const [estado, setEstado] = useState(null); // null | "cargando" | mensaje de error
  const turno = useRef(0); // solo vale la respuesta de la última dirección
  useEffect(() => () => { turno.current++; }, []);

  const elegir = async (d) => {
    const t = ++turno.current;
    onCambio({ zona: null, direccion: null });
    setEstado("cargando");
    let zona;
    try {
      zona = (await cargarHexagonos(periodo, "lima")).get(latLngToCell(d.lat, d.lon, 9));
    } catch (e) {
      console.error(e);
    }
    if (t !== turno.current) return;
    if (!zona) {
      setEstado("No hemos podido cargar los datos de esa dirección. Vuelve a buscarla o elige el distrito.");
      return;
    }
    setEstado(null);
    onCambio({ zona, direccion: d, distrito: String(zona.ubigeo) });
  };
  // Cambiar el distrito a mano quita la dirección: podría ser de otro sitio.
  const elegirDistrito = (distrito) => {
    turno.current++;
    setEstado(null);
    onCambio({ distrito, zona: null, direccion: null, version: depto.version + 1 });
  };
  const campo = (nombre) => ({
    id: `${id}-${nombre}`, type: "number", inputMode: "decimal", step: "any", value: depto[nombre],
    onChange: (e) => onCambio({ [nombre]: e.target.value }),
    "aria-invalid": errores[nombre] ? true : undefined,
    "aria-describedby": errores[nombre] ? `${id}-${nombre}-error` : undefined,
  });
  const error = (nombre) => errores[nombre] && (
    <span className="comp-error" id={`${id}-${nombre}-error`}>{errores[nombre]}</span>
  );

  return (
    <fieldset className={`comp-piso piso-${id}`}>
      <legend><i aria-hidden="true">{id}</i> Departamento {id}</legend>
      <div className="comp-direccion">
        <p className="comp-direccion-titulo">Dirección <span>(opcional)</span></p>
        <p className="comp-pista">
          Con las dos direcciones verás las distancias a pie. Enviamos el texto a Photon (komoot) para situarlo;
          Value Map no guarda la dirección.
        </p>
        <Buscador key={depto.version} ciudad="lim" onElegir={elegir}
          etiqueta={`Dirección del departamento ${id}`} ejemplo="Calle, número y distrito" />
        <div role="status" className="comp-direccion-estado">
          {estado === "cargando" && <p className="comp-pista">Buscando los datos de esta zona…</p>}
          {estado && estado !== "cargando" && <p className="comp-ojo">{estado}</p>}
          {depto.direccion && (
            <p className={depto.direccion.portal ? "comp-pista" : "comp-ojo"}>
              <strong>{depto.direccion.etiqueta}.</strong>
              {!depto.direccion.portal && " No es una dirección exacta: el departamento podría estar en otra zona."}
            </p>
          )}
        </div>
      </div>
      <div className="comp-campo ancho">
        <label htmlFor={`${id}-distrito`}>Distrito</label>
        <select id={`${id}-distrito`} value={depto.distrito} onChange={(e) => elegirDistrito(e.target.value)}>
          {distritos.map((d) => <option key={d.id} value={d.id}>{d.barrio}</option>)}
        </select>
      </div>
      <div className="comp-campo">
        <label htmlFor={`${id}-precio`}>Precio que piden ({MONEDAS[moneda].simbolo})</label>
        <input {...campo("precio")} />
        {error("precio")}
      </div>
      <div className="comp-campo">
        <label htmlFor={`${id}-m2`}>Área techada (m²)</label>
        <input {...campo("m2")} />
        {error("m2")}
      </div>
    </fieldset>
  );
}

function Resultado({ deptos, distritos, moneda, meta }) {
  const distrito = (d) => distritos.find((x) => String(x.id) === deptos[d].distrito);
  const precio = compararPrecio(deptos.A, deptos.B);
  const serv = compararServicios(
    { zona: deptos.A.zona, distrito: distrito("A") }, { zona: deptos.B.zona, distrito: distrito("B") },
  );
  const lugar = (d) => (serv.nivel === "zona" ? `Zona del departamento ${d}` : distrito(d).barrio);
  const aproximada = IDS.some((d) => deptos[d].direccion && !deptos[d].direccion.portal);

  return (
    <>
      <p className="comp-sello">Demo · orientativo, no es una tasación</p>
      <h2>Tu comparación</h2>
      <div className="comp-resumen dos">
        <article>
          <h3>Precio por m²</h3>
          <p>
            <strong>
              {precio.masBarato.m2
                ? `El m² del departamento ${precio.masBarato.m2} es más barato`
                : "El m² cuesta lo mismo en los dos"}
            </strong>
          </p>
          {precio.masBarato.m2 && (
            <p>
              El m² del departamento {precio.masBarato.m2 === "A" ? "B" : "A"} cuesta un{" "}
              {precio.pctM2.toLocaleString("es-PE", { maximumFractionDigits: 1 })} % más.
            </p>
          )}
          <p className="comp-ojo">Más barato no quiere decir mejor compra: no tenemos en cuenta el estado, el piso, las vistas ni la cochera.</p>
        </article>
        <article>
          <h3>Servicios cercanos</h3>
          <p><strong>{textoServicios(serv, lugar)}</strong></p>
          <p className="comp-marcador">
            {IDS.map((d) => (
              <span key={d} className={`piso-${d}`}>
                <i aria-hidden="true">{d}</i> {serv.notas[d] == null ? "—" : Math.round(serv.notas[d])}<small>/100</small>
              </span>
            ))}
          </p>
          <p>
            {serv.nivel === "zona"
              ? "Notas del hexágono del mapa donde está cada dirección."
              : "Notas de la parte urbanizada de cada distrito. Con las dos direcciones, usamos las de su zona."}
          </p>
        </article>
      </div>

      <Tabla titulo="Precios" primera="Los que has escrito" filas={[
        { texto: "Precio que piden", ...valores((d) => dinero(precio[d].total, moneda)), gana: precio.masBarato.total },
        { texto: "Precio por m²", ...valores((d) => dinero(precio[d].m2, moneda)), gana: precio.masBarato.m2 },
        { texto: "Área techada", ...valores((d) => `${Number(deptos[d].m2).toLocaleString("es-PE")} m²`) },
      ]} marca="más barato" />

      {serv.filas.length > 0 && (
        <Tabla titulo="Qué hay cerca" primera="Distancia a pie" marca="más cerca"
          filas={serv.filas.map((f) => ({
            texto: f.texto, gana: f.cerca, ...valores((d) => (f[d] == null ? "sin datos" : metros(f[d]))),
          }))}>
          <p className="comp-pista">
            Medimos desde el centro de cada zona (unos {MARGEN_M} m de ancho), no desde la puerta. Solo marcamos «más
            cerca» si hay {MARGEN_M} m o más de diferencia: es un criterio nuestro.
            {aproximada && " Alguna dirección no es exacta: compruébala en el mapa."}
          </p>
        </Tabla>
      )}

      <section className="comp-tarjeta">
        <h3>Catastro</h3>
        <p>
          No hemos encontrado en Lima un servicio público que permita rellenar los m², la planta o el año. Puedes
          consultar estas páginas oficiales:
        </p>
        <ul>
          {[...new Map(IDS.flatMap((d) => enlacesCatastroLima(deptos[d].distrito)).map((e) => [e.url, e])).values()]
            .map((e) => <li key={e.url}><a href={e.url} target="_blank" rel="noreferrer">{e.texto}</a></li>)}
        </ul>
      </section>

      <details className="comp-tarjeta comp-metodo">
        <summary>Cómo lo calculamos y fuentes</summary>
        <ul>
          <li>El precio por m² es el precio que piden entre el área techada. No convertimos monedas.</li>
          <li>La nota compara cada zona solo con el resto de Lima. Para decir que una es mejor pedimos {MARGEN_NOTA} puntos de diferencia: es un criterio nuestro.</li>
          <li>Los servicios dependen de lo que esté registrado en OpenStreetMap (datos de {meta.ventanas.servicios}): pueden faltar paraderos, colegios o tiendas.</li>
          <li>No incluye seguridad, ruido ni la evolución de los precios, y no predice si subirán.</li>
          {meta.atribuciones.map((a) => <li key={a}>{a}</li>)}
          <li>Búsqueda de direcciones: Photon (komoot), con datos de © OpenStreetMap (ODbL)</li>
        </ul>
      </details>
    </>
  );
}

const valores = (f) => Object.fromEntries(IDS.map((d) => [d, f(d)]));

function textoServicios(serv, lugar) {
  if (serv.misma) return `Los dos están en ${serv.nivel === "zona" ? "la misma zona" : "el mismo distrito"}`;
  if (IDS.some((d) => serv.notas[d] == null)) return "No hay datos para comparar las dos zonas";
  return serv.mejor ? `${lugar(serv.mejor)}: mejor nota de servicios` : "Tienen notas de servicios parecidas";
}

function Tabla({ titulo, primera, filas, marca, children }) {
  return (
    <section className="comp-tarjeta">
      <h3>{titulo}</h3>
      <div className="comp-tabla">
        <table>
          <thead>
            <tr>
              <th scope="col">{primera}</th>
              {IDS.map((d) => (
                <th scope="col" key={d}>
                  <span className={`piso-${d}`}><i aria-hidden="true">{d}</i></span>
                  <span className="solo-lector">Departamento {d}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((f) => (
              <tr key={f.texto}>
                <th scope="row">{f.texto}</th>
                {IDS.map((d) => <td key={d}>{f[d]}{f.gana === d && <small className="comp-gana"> {marca}</small>}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {children}
    </section>
  );
}
