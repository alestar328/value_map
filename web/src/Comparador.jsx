import { useEffect, useRef, useState } from "react";
import {
  ACIERTO_SUBIDA_PASADA, CIUDADES, FACTORES, OPCIONES, PESOS_IGUALES, PESO_MAX, PLAZOS, RANGO,
  compararEvolucion, euros, evolucion, indice, miles, pct, preciosDe, siSeRepitiera, validar, valorHoy,
} from "./comparador.js";
import { cargarPrecios } from "./cargar.js";
import { editar, quitarDireccion, rellenar, ubicar } from "./catastro.js";
import DireccionPiso from "./DireccionPiso.jsx";

const PISOS = ["A", "B"];
const años = (n) => `${n} ${n === 1 ? "año" : "años"}`;
const EJEMPLO = {
  A: { ciudad: "bcn", nombre: "Sant Andreu", precio: "290000", m2: "70", ascensor: "si", planta: "alta", estado: "bueno", edad: "50" },
  B: { ciudad: "bcn", nombre: "la Vila de Gràcia", precio: "290000", m2: "55", ascensor: "no", planta: "segunda", estado: "normal", edad: "" },
};

const primero = (barrios, ciudad, nombre) =>
  String((barrios.find((b) => b.ciudad === ciudad && b.barrio === nombre) ?? barrios.find((b) => b.ciudad === ciudad)).id);

/** Comparador de dos pisos con barrios, precios y notas reales (cálculos en comparador.js). */
export default function Comparador() {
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
        <p>No hemos podido cargar los datos. Comprueba tu conexión e inténtalo de nuevo.</p>
        <button className="activo" onClick={() => { setError(false); setIntento((n) => n + 1); }}>Reintentar</button>
      </div>
    );
  }
  if (!datos) return <div className="cargando" role="status">Cargando los datos…</div>;
  return <Formulario datos={datos} />;
}

function Formulario({ datos }) {
  const [pisos, setPisos] = useState(() => Object.fromEntries(PISOS.map((p) => {
    const { nombre, ...resto } = EJEMPLO[p];
    return [p, { ...resto, barrio: primero(datos.barrios, resto.ciudad, nombre) }];
  })));
  const [pesos, setPesos] = useState(PESOS_IGUALES);
  const [plazo, setPlazo] = useState(3);
  const [visto, setVisto] = useState(false); // ya se ha pulsado "Comparar"
  const [envios, setEnvios] = useState(0);
  const resultado = useRef(null);
  const formulario = useRef(null);

  const errores = { A: validar(pisos.A), B: validar(pisos.B) };
  const hayErrores = PISOS.some((p) => Object.keys(errores[p]).length > 0);
  const aplicar = (p, f) => setPisos((x) => ({ ...x, [p]: f(x[p]) }));
  const cambiar = (p, campo, valor) => aplicar(p, (piso) => {
    const nuevo = editar(piso, campo, valor);
    return campo === "ciudad" ? { ...nuevo, barrio: primero(datos.barrios, valor) } : nuevo;
  });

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
        <strong>Demo.</strong> Los precios y las notas de las zonas son reales. La estimación del precio y el índice son
        orientativos. <strong>Todavía no hay una predicción validada.</strong>
      </p>

      <div className="comp-contenido">
        <header className="comp-intro">
          <h1>Compara dos pisos antes de comprar</h1>
          <p>Mira si el precio es razonable, cómo ha evolucionado cada zona y cuál encaja mejor con lo que te importa.</p>
        </header>

        <form ref={formulario} noValidate
          onSubmit={(e) => { e.preventDefault(); setVisto(true); setEnvios((n) => n + 1); }}>
          <div className="comp-pisos">
            {PISOS.map((p) => (
              <FormPiso key={p} id={p} piso={pisos[p]} datos={datos} errores={visto ? errores[p] : {}}
                onCambio={(campo, valor) => cambiar(p, campo, valor)} onAplicar={(f) => aplicar(p, f)} />
            ))}
          </div>
          <Prioridades pesos={pesos} onCambio={setPesos} />
          <div className="comp-acciones">
            <fieldset className="comp-plazos">
              <legend>¿Qué periodo quieres ver?</legend>
              {PLAZOS.map((n) => (
                <label key={n} className={n === plazo ? "activo" : ""}>
                  <input type="radio" name="plazo" checked={n === plazo} onChange={() => setPlazo(n)} />
                  {años(n)}
                </label>
              ))}
            </fieldset>
            <button type="submit" className="comp-comparar">Comparar pisos</button>
          </div>
        </form>

        {visto && (
          <section className="comp-resultado" ref={resultado} tabIndex={-1} aria-label="Resultado de la comparación">
            {hayErrores
              ? <h2>Revisa los datos marcados para ver la comparación</h2>
              : <Resultado pisos={pisos} pesos={pesos} plazo={plazo} datos={datos} />}
          </section>
        )}
      </div>
    </div>
  );
}

function FormPiso({ id, piso, datos, errores, onCambio, onAplicar }) {
  const { barrios } = datos;
  const campo = (nombre) => ({
    id: `${id}-${nombre}`,
    value: piso[nombre],
    onChange: (e) => onCambio(nombre, e.target.value),
    "aria-invalid": errores[nombre] ? true : undefined,
    "aria-describedby": errores[nombre] ? `${id}-${nombre}-error` : undefined,
  });
  const error = (nombre) => errores[nombre] && (
    <span className="comp-error" id={`${id}-${nombre}-error`}>{errores[nombre]}</span>
  );
  return (
    <fieldset className={`comp-piso piso-${id}`}>
      <legend><i aria-hidden="true">{id}</i> Piso {id}</legend>
      <DireccionPiso key={piso.version ?? 0} id={id} datos={datos}
        onLimpiar={() => onAplicar(quitarDireccion)}
        onUbicar={(lugar) => onAplicar((x) => ubicar(x, lugar))}
        onVivienda={(v) => onAplicar((x) => rellenar(x, v))} />
      <div className="comp-campo">
        <label htmlFor={`${id}-ciudad`}>Ciudad</label>
        <select {...campo("ciudad")}>
          {Object.entries(CIUDADES).map(([c, n]) => <option key={c} value={c}>{n}</option>)}
        </select>
      </div>
      <div className="comp-campo">
        <label htmlFor={`${id}-barrio`}>Barrio</label>
        <select {...campo("barrio")}>
          {barrios.filter((b) => b.ciudad === piso.ciudad).map((b) => <option key={b.id} value={b.id}>{b.barrio}</option>)}
        </select>
      </div>
      <div className="comp-campo">
        <label htmlFor={`${id}-precio`}>Precio que piden (€)</label>
        <input type="number" inputMode="numeric" step="any" {...campo("precio")} />
        {error("precio")}
      </div>
      <div className="comp-campo">
        <label htmlFor={`${id}-m2`}>Metros construidos (m²)</label>
        <input type="number" inputMode="numeric" step="any" {...campo("m2")} />
        {error("m2")}
      </div>
      {Object.entries(OPCIONES).map(([nombre, { texto, valores }]) => (
        <div className="comp-campo" key={nombre}>
          <label htmlFor={`${id}-${nombre}`}>{texto}</label>
          <select {...campo(nombre)}>
            <option value="">No lo sé</option>
            {valores.filter((v) => !v.oculto).map((v) => <option key={v.id} value={v.id}>{v.texto}</option>)}
          </select>
        </div>
      ))}
    </fieldset>
  );
}

function Prioridades({ pesos, onCambio }) {
  return (
    <fieldset className="comp-prioridades">
      <legend>¿Qué te importa más de la zona?</legend>
      <p className="comp-pista">De 0 (nada) a {PESO_MAX} (mucho). Al principio, todo cuenta lo mismo.</p>
      <div className="comp-deslizadores">
        {Object.entries(FACTORES).map(([f, texto]) => (
          <label key={f}>
            <span>{f === "precio" ? "Que la zona sea más barata" : texto}</span>
            <output>{pesos[f]}</output>
            <input type="range" min="0" max={PESO_MAX} step="1" value={pesos[f]}
              onChange={(e) => onCambio((x) => ({ ...x, [f]: Number(e.target.value) }))} />
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Resultado({ pisos, pesos, plazo, datos }) {
  const { barrios, precios, periodo } = datos;
  const nombre = (p) => barrios.find((b) => String(b.id) === String(pisos[p].barrio))?.barrio ?? "";
  // Con dirección, las notas son las de su hexágono: dos pisos del mismo barrio pueden tener notas distintas.
  const nombreZona = (p) => (ind.nivel === "zona" ? `La zona del piso ${p}` : nombre(p));
  // Para la evolución, Sabadell solo tiene la media de la ciudad.
  const lugar = (p) => (pisos[p].ciudad === "sbd" ? "Sabadell (media de la ciudad)" : nombre(p));
  const valor = { A: valorHoy(pisos.A, precios), B: valorHoy(pisos.B, precios) };
  const evol = {
    A: evolucion(preciosDe(pisos.A, precios).serie, plazo),
    B: evolucion(preciosDe(pisos.B, precios).serie, plazo),
  };
  const comp = compararEvolucion(pisos.A, pisos.B, precios, plazo);
  const ind = indice(pisos.A, pisos.B, barrios, precios, pesos);

  return (
    <>
      <p className="comp-sello">Demo · orientativo, no es una predicción</p>
      <h2>Tu comparación</h2>
      <div className="comp-resumen">
        <article>
          <h3>Evolución pasada</h3>
          <TextoEvolucion comp={comp} lugar={lugar} plazo={plazo} />
        </article>
        <article>
          <h3>Índice Value Map</h3>
          <TextoIndice ind={ind} nombre={nombreZona} ciudad={pisos.A.ciudad} algunaZona={PISOS.some((p) => pisos[p].zona)} />
        </article>
        <article>
          <h3>Precio que piden</h3>
          {PISOS.map((p) => <p key={p}><strong>Piso {p}:</strong> {textoPrecio(valor[p])}</p>)}
        </article>
      </div>

      {PISOS.some((p) => evol[p]) && <Grafico evol={evol} lugar={lugar} plazo={plazo} />}
      <TablaIndice ind={ind} pesos={pesos} nombre={nombreZona} />

      <div className="comp-pisos">
        {PISOS.map((p) => (
          <Detalle key={p} id={p} lugar={`${nombre(p)} · ${CIUDADES[pisos[p].ciudad]}`}
            v={valor[p]} e={evol[p]} plazo={plazo} />
        ))}
      </div>

      <Metodo precios={precios} periodo={periodo} haySabadell={PISOS.some((p) => pisos[p].ciudad === "sbd")} />
    </>
  );
}

function TextoEvolucion({ comp, lugar, plazo }) {
  if (!comp) return <p><strong>No hay datos suficientes para comparar periodos de {años(plazo)}.</strong></p>;
  if (comp.misma) {
    return <p><strong>Es la misma serie de precios para los dos.</strong> Son del mismo barrio o, en Sabadell, solo hay una media de la ciudad.</p>;
  }
  const acierto = ACIERTO_SUBIDA_PASADA[plazo];
  return (
    <>
      <p>
        <strong>{comp.mas ? `${lugar(comp.mas)} subió más casi siempre` : "Ninguna zona subió más casi siempre"}</strong>
      </p>
      <p>
        Subió más la zona del piso A en {comp.A} de {comp.n} periodos de {años(plazo)}, y la del B en {comp.B}.
        {plazo > 1 && " Los periodos se solapan, así que no son pruebas independientes."}
      </p>
      <p className="comp-ojo">
        <strong>No indica cuál subirá más.</strong>{" "}
        {acierto
          ? `En nuestra prueba con barrios de Barcelona, guiarse por lo que habían subido hasta entonces (3 años como máximo) solo acertó el ${acierto.toLocaleString("es-ES")} % de las parejas: peor que tirar una moneda.`
          : `Todavía no hay años suficientes para probarlo a ${años(plazo)}.`}
      </p>
    </>
  );
}

function TextoIndice({ ind, nombre, ciudad, algunaZona }) {
  if (ind.motivo === "ciudades") {
    return <p><strong>No se pueden comparar las notas de Barcelona y Sabadell.</strong> Cada nota se calcula frente al resto de su ciudad.</p>;
  }
  if (ind.motivo === "pesos") return <p><strong>Da más de 0 a alguna prioridad con datos en los dos barrios.</strong></p>;
  if (ind.motivo === "datos") return <p><strong>No hay datos comunes para comparar estos barrios.</strong></p>;
  return (
    <>
      <p><strong>{ind.mejor ? `${nombre(ind.mejor)} encaja mejor con tus prioridades` : `${ind.nivel === "zona" ? "Las dos zonas" : "Los dos barrios"} encajan de forma parecida`}</strong></p>
      <p className="comp-marcador">
        {PISOS.map((p) => <span key={p} className={`piso-${p}`}><i aria-hidden="true">{p}</i> {Math.round(ind[p])}<small>/100</small></span>)}
      </p>
      <p>
        {ind.nivel === "zona"
          ? "Notas del hexágono del mapa donde está cada edificio. El precio es el del barrio. Seguridad y convivencia salen de datos por barrio: cerca de un límite mezclan barrios vecinos y no distinguen calles."
          : algunaZona
            ? "Notas del barrio. Para usar las de su zona exacta, faltan los datos de la zona del otro piso."
            : "Notas del barrio. Con la dirección de los dos pisos, usamos las de su zona exacta."}
      </p>
      {ciudad === "sbd" && <p>En Sabadell solo hay datos de transporte y servicios.</p>}
      <p className="comp-ojo">Mide cómo encaja la zona contigo, no cuánto subirá el piso.</p>
    </>
  );
}

function textoPrecio(v) {
  if (!v) return "no hay ventas suficientes en el barrio para orientarte.";
  const r = Math.abs(Math.round(v.precioVsCentral));
  const lado = v.precioVsCentral > 0 ? "por encima" : "por debajo";
  if (v.muyDistinto) {
    return `piden ${euros(v.precio)}, muy ${lado} de la estimación (${miles(v.central)}). Antes de compararlos, revisa los datos.`;
  }
  const cerca = r === 0 ? "coincide con la estimación" : `está un ${r} % ${lado} de la estimación`;
  if (!v.rango) return `${cerca}, calculado con la media de toda la ciudad.`;
  const dentro = v.precio >= v.rango[0] && v.precio <= v.rango[1];
  return `${cerca}, ${dentro ? "dentro" : "fuera"} del rango.`;
}

/** Cambios reales de cada zona en los periodos pasados (del menor al mayor, y la mediana). */
function Grafico({ evol, lugar, plazo }) {
  const [activo, setActivo] = useState(null);
  const con = PISOS.filter((p) => evol[p]);
  const valores = con.flatMap((p) => [evol[p].min, evol[p].max]);
  const ancho = Math.max(...valores, 0) - Math.min(...valores, 0);
  const paso = ancho > 80 ? 40 : ancho > 40 ? 20 : 10;
  const min = Math.floor(Math.min(...valores, 0) / paso) * paso;
  const max = Math.max(Math.ceil(Math.max(...valores, 0) / paso) * paso, min + paso);
  const x = (v) => `${((v - min) / (max - min)) * 100}%`;
  const marcas = [];
  for (let v = min; v <= max; v += paso) marcas.push(v);

  return (
    <figure className="comp-grafico">
      <figcaption>
        <strong>Cuánto cambió el precio por m² en periodos de {años(plazo)}</strong>
        <span>
          La barra va del peor al mejor periodo, y el punto es el valor central (mediana). Es el precio medio de
          la zona: no es un piso concreto ni un rango para el futuro.
        </span>
      </figcaption>
      {PISOS.map((p) => {
        const e = evol[p];
        if (!e) {
          return (
            <div className={`comp-fila piso-${p}`} key={p}>
              <span className="comp-fila-nombre">Piso {p}<small>{lugar(p)}</small></span>
              <span className="comp-pista">No hay datos suficientes</span>
            </div>
          );
        }
        const rango = `${pct(e.min)} a ${pct(e.max)}`;
        return (
          <div className={`comp-fila piso-${p}`} key={p}>
            <span className="comp-fila-nombre">Piso {p}<small>{lugar(p)}</small></span>
            <div className="comp-eje-barra">
              {marcas.map((v) => <i key={v} className={v === 0 ? "cero" : ""} style={{ left: x(v) }} />)}
              <div className="comp-barra" role="img" tabIndex={0}
                aria-label={`Piso ${p}, ${lugar(p)}: de ${rango}; mediana, ${pct(e.mediana)}; ${e.n} periodos, ${e.desde}-${e.hasta}`}
                style={{ left: x(e.min), width: `${((e.max - e.min) / (max - min)) * 100}%` }}
                onPointerEnter={() => setActivo(p)} onPointerLeave={() => setActivo(null)}
                onFocus={() => setActivo(p)} onBlur={() => setActivo(null)}>
                <span />
              </div>
              <b className="comp-punto" style={{ left: x(e.mediana) }} />
              {activo === p && (
                <div className="comp-tooltip" aria-hidden="true">
                  <strong>{rango}</strong> {e.n} periodos, {e.desde}-{e.hasta}
                </div>
              )}
            </div>
            <span className="comp-fila-valor"><strong>{rango}</strong> mediana {pct(e.mediana)}</span>
          </div>
        );
      })}
      <div className="comp-fila comp-eje" aria-hidden="true">
        <span />
        <div className="comp-eje-barra">{marcas.map((v) => <span key={v} style={{ left: x(v) }}>{pct(v)}</span>)}</div>
        <span />
      </div>
      <p className="comp-pista">
        Los datos empiezan en 2013, después de la gran caída: por eso casi no hay bajadas. Entre 2007 y 2011,
        la mediana de los barrios de Barcelona cayó un 30 %.
      </p>
    </figure>
  );
}

function TablaIndice({ ind, pesos, nombre }) {
  return (
    <section className="comp-tarjeta">
      <h3>Las zonas, punto por punto</h3>
      <div className="comp-tabla">
        <table>
          <thead>
            <tr>
              <th scope="col">De 0 a 100, más alto es mejor</th>
              {PISOS.map((p) => <th scope="col" key={p}><span className={`piso-${p}`}><i aria-hidden="true">{p}</i></span> {nombre(p)}</th>)}
              <th scope="col">Tu prioridad</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(FACTORES).map(([f, texto]) => (
              <tr key={f}>
                <th scope="row">{texto}{f === "precio" && <small> (más nota = más barata)</small>}</th>
                {PISOS.map((p) => <td key={p}>{ind.notas[p][f] == null ? "sin datos" : Math.round(ind.notas[p][f])}</td>)}
                <td>{pesos[f]}{!ind.usados.includes(f) && <small> no cuenta</small>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="comp-pista">
        El índice solo usa las filas con datos en los dos pisos, si están en la misma ciudad. Para decir que una
        zona o un barrio encaja mejor pedimos 5 puntos de diferencia: es un criterio nuestro, no estadístico.
      </p>
    </section>
  );
}

function Detalle({ id, lugar, v, e, plazo }) {
  const futuro = siSeRepitiera(v, e);
  return (
    <article className={`comp-detalle piso-${id}`}>
      <h3><i aria-hidden="true">{id}</i> Piso {id} <small>{lugar}</small></h3>
      {!v && (
        <>
          <p><strong>No hay un precio fiable para este barrio.</strong></p>
          <p>En los últimos 12 meses publicados hay menos de 30 ventas o falta el precio.</p>
        </>
      )}
      {v && (
        <>
          <p className="comp-etiqueta">Precio que piden</p>
          <p className="comp-valor">{euros(v.precio)}</p>
          {v.muyDistinto && <AvisoDiferencia v={v} />}
          <h4>Estimación según la media {v.nivel === "barrio" ? "del barrio" : "de Sabadell"}</h4>
          <p className="comp-estimacion">{v.rango ? `${miles(v.rango[0])} – ${miles(v.rango[1])}` : miles(v.central)}</p>
          <p className="comp-pista">
            Sirve para comparar el precio que piden. No es el valor real del piso ni lo que te darían al venderlo.{" "}
            {v.rango
              ? `Estimación: ${miles(v.central)}. Rango orientativo: en una prueba con ${RANGO.anuncios.toLocaleString("es-ES")} anuncios de Barcelona de 2018, incluyó el precio pedido el ${RANGO.acierto} % de las veces. No se ha comprobado con ventas ni con precios actuales.`
              : "Sin rango: en Sabadell solo hay una media de toda la ciudad, así que no distingue entre barrios."}
          </p>
          <dl>
            <div>
              <dt>Precio medio {v.nivel === "barrio" ? "del barrio" : "de la ciudad"} <small>{v.hoy.ventas.toLocaleString("es-ES")} ventas</small></dt>
              <dd>{euros(v.hoy.eur_m2)}/m²</dd>
            </div>
            <div><dt>Precio medio × metros</dt><dd>{miles(v.base)}</dd></div>
          </dl>
          <h4>Ajustes frente a un piso medio</h4>
          <dl>
            {v.ajustes.map((a) => <div key={a.campo}><dt>{a.texto}</dt><dd>{pct(a.pct)}</dd></div>)}
          </dl>
          {futuro && (
            <>
              <h4>Si los {euros(v.precio)} cambiaran como la media en {años(plazo)}</h4>
              <dl>
                <div><dt>Peor periodo ({pct(e.min)})</dt><dd>{miles(futuro.min)}</dd></div>
                <div><dt>Periodo central ({pct(e.mediana)})</dt><dd>{miles(futuro.mediana)}</dd></div>
                <div><dt>Mejor periodo ({pct(e.max)})</dt><dd>{miles(futuro.max)}</dd></div>
              </dl>
              <p className="comp-ojo">
                Parte del precio que piden y usa {e.n} periodos pasados. Es un ejercicio, no una predicción: el
                piso puede cambiar de otra forma, y el resultado puede ser peor o mejor.
              </p>
            </>
          )}
          {e && !futuro && (
            <p className="comp-pista">
              No mostramos el ejercicio en euros porque el precio que piden y la estimación son demasiado distintos.
            </p>
          )}
          {!e && <p className="comp-pista">No hay periodos suficientes para ver su evolución en {años(plazo)}.</p>}
        </>
      )}
    </article>
  );
}

/** El precio y la estimación no encajan: no es señal de ganga ni de precio caro. */
function AvisoDiferencia({ v }) {
  const barato = v.precio < v.central;
  return (
    <div className="comp-ojo" role="note">
      <strong>
        Estos dos precios no encajan: piden {euros(v.precio)} y la estimación es de {miles(v.central)}.
      </strong>{" "}
      {barato ? "No significa que sea una ganga." : "No significa, por sí solo, que sea caro."} Comprueba:
      <ul>
        <li>Que el precio esté bien y los metros sean solo los del piso, no los de todo el edificio.</li>
        <li>
          {v.nivel === "barrio"
            ? "Que el barrio sea correcto. Dentro de un mismo barrio, los precios también pueden variar mucho."
            : "La zona: en Sabadell usamos la misma media para toda la ciudad, aunque los precios cambian entre barrios."}
        </li>
        <li>
          {barato
            ? "Si está ocupado o alquilado, necesita una gran reforma, es una subasta o solo se vende una parte o la nuda propiedad."
            : "Si tiene algo que la estimación no recoge, como una terraza grande, vistas o una reforma completa."}
        </li>
      </ul>
    </div>
  );
}

function Metodo({ precios, periodo, haySabadell }) {
  const hasta = new Date(`${precios.ciudades.bcn.hoy.hasta}T12:00:00`)
    .toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" });
  return (
    <section className="comp-tarjeta comp-metodo">
      <h3>De dónde salen los datos</h3>
      <ul>
        <li>
          <strong>Precios:</strong> vivienda usada, por m² construido, hasta el {hasta}.{" "}
          <a href={precios.url} target="_blank" rel="noreferrer">{precios.fuente}</a>. Solo usamos periodos con{" "}
          {precios.min_ventas} ventas o más. Consultado el {new Date(precios.generado).toLocaleDateString("es-ES")}.
        </li>
        <li>
          <strong>Notas de la zona:</strong> las mismas que el <a href="#mapa">mapa</a> ({periodo}), con todas sus
          fuentes en el botón ⓘ.
        </li>
        <li>
          <strong>Datos del inmueble (si pones la dirección):</strong>{" "}
          <a href="https://www.sedecatastro.gob.es/" target="_blank" rel="noreferrer">Dirección General del Catastro</a>.
          El texto de la dirección se envía al ICGC (CC BY 4.0) para situarla, y su posición y el inmueble que elijas, al
          Catastro. El comparador no los guarda.
        </li>
        <li>
          <strong>Ajustes por características:</strong> José María Raya Vílchez,{" "}
          <a href="https://diposit.ub.edu/server/api/core/bitstreams/380e4e08-c01c-49fb-8265-4402af045d59/content"
            target="_blank" rel="noreferrer">tesis de la Universitat de Barcelona</a>, con 9.297 tasaciones de
          Barcelona de 1998-2001. Son antiguas: sirven de orientación.
          {haySabadell && " En Sabadell son aún menos fiables, porque el estudio es solo de Barcelona."}
        </li>
        <li>
          <strong>Rango de la estimación (solo Barcelona):</strong> sale de los errores de una prueba con anuncios de 2018.
          Son precios pedidos, algo modificados por los autores de los datos, no ventas. Contiene información de{" "}
          <a href="https://github.com/paezha/idealista18" target="_blank" rel="noreferrer">idealista18</a>, disponible
          bajo la{" "}
          <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noreferrer">
            Open Database License (ODbL)</a>.
        </li>
        <li>
          <strong>Índice:</strong> los pesos empiezan iguales y los puedes cambiar, como en la{" "}
          <a href="https://www.ine.es/GS_FILES/DocTrabajo/art_doctr022022v2023.pdf" target="_blank" rel="noreferrer">
            propuesta de índice de autores del INE, el Ajuntament de Barcelona y la UAB</a>. Los factores los
          hemos elegido nosotros: no es su índice.
        </li>
      </ul>
      <p>
        <strong>Todavía no hay un modelo validado para predecir el precio futuro.</strong> Los importes no
        descuentan la inflación ni incluyen impuestos o gastos. No es una tasación ni un consejo financiero.
      </p>
    </section>
  );
}
