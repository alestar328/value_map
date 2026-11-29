import { latLngToCell } from "h3-js";
import { useEffect, useRef, useState } from "react";
import { Buscador } from "./Buscador.jsx";
import { cargarHexagonos } from "./cargar.js";
import { barrioEn, nombreVivienda, ordenar } from "./catastro.js";

async function catastro(params) {
  const r = await fetch(`api/catastro?${new URLSearchParams(params)}`);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error ?? "No hemos podido consultar el Catastro. Rellena los datos a mano.");
  return d;
}

/**
 * Dirección → edificio → vivienda (opcional). La persona elige siempre: no se supone
 * cuál es. La dirección no se guarda; solo se usa mientras la página está abierta.
 */
export default function DireccionPiso({ id, datos, onLimpiar, onUbicar, onVivienda }) {
  const [direccion, setDireccion] = useState(null);
  const [edificios, setEdificios] = useState(null);
  const [edificio, setEdificio] = useState("");
  const [finca, setFinca] = useState(null);
  const [ref, setRef] = useState("");
  const [vivienda, setVivienda] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);
  const turno = useRef(0); // solo vale la respuesta de la última elección
  useEffect(() => () => { turno.current++; }, []); // ni tampoco si se vacía el bloque

  const consultar = async (pedir, usar) => {
    const t = ++turno.current;
    setError(null);
    setCargando(true);
    try {
      const d = await pedir();
      if (t === turno.current) usar(d);
    } catch (e) {
      if (t === turno.current) setError(e.message);
    } finally {
      if (t === turno.current) setCargando(false);
    }
  };

  const elegirDireccion = (d) => {
    onLimpiar();
    setDireccion(d);
    setEdificios(null);
    setEdificio("");
    setFinca(null);
    setRef("");
    setVivienda(null);
    consultar(() => catastro({ lat: d.lat, lon: d.lon }), (r) => setEdificios(ordenar(d.etiqueta, r.edificios)));
  };

  const elegirEdificio = (valor) => {
    onLimpiar();
    setEdificio(valor);
    setFinca(null);
    setRef("");
    setVivienda(null);
    if (!valor) {
      turno.current++;
      setCargando(false);
      setError(null);
      return;
    }
    consultar(
      async () => {
        // Si fallan las notas de la zona, se usan las del barrio: no impide seguir.
        const [f, hexagonos] = await Promise.all([
          catastro({ finca: valor }),
          cargarHexagonos(datos.periodo).catch((e) => { console.error(e); return null; }),
        ]);
        const punto = [f.punto, direccion].find((x) => x && barrioEn(x, datos.contornos));
        if (!punto) throw new Error("No hemos podido situar este edificio. Elige el barrio y rellena los datos a mano.");
        const barrio = barrioEn(punto, datos.contornos);
        const zona = hexagonos?.get(latLngToCell(punto.lat, punto.lon, 9));
        return { ...f, barrio, zona: zona?.ciudad === barrio.ciudad ? zona : null };
      },
      (f) => {
        setFinca(f);
        onUbicar({ ciudad: f.barrio.ciudad, barrio: f.barrio.id, zona: f.zona });
      },
    );
  };

  const elegirVivienda = (valor) => {
    setRef(valor);
    setVivienda(null);
    // Vacía lo de la vivienda anterior, sin perder el edificio.
    onUbicar({ ciudad: finca.barrio.ciudad, barrio: finca.barrio.id, zona: finca.zona });
    if (!valor) {
      turno.current++;
      setCargando(false);
      setError(null);
      return;
    }
    consultar(() => catastro({ inmueble: valor }), (v) => {
      setVivienda(v);
      onVivienda(v);
    });
  };

  return (
    <div className="comp-direccion">
      <p className="comp-direccion-titulo">Dirección <span>(opcional)</span></p>
      <p className="comp-pista">
        Usamos el Catastro para rellenar algunos datos. Si no sabes la dirección, rellénalo a mano.
      </p>
      <Buscador onElegir={elegirDireccion} etiqueta={`Dirección del piso ${id}`} ejemplo="Calle, número y ciudad" />

      {edificios?.length === 0 && <p className="comp-pista">El Catastro no encuentra edificios cerca. Rellena los datos a mano.</p>}
      {edificios?.length > 0 && (
        <div className="comp-campo">
          <label htmlFor={`${id}-edificio`}>¿Cuál es el edificio?</label>
          <select id={`${id}-edificio`} value={edificio} onChange={(e) => elegirEdificio(e.target.value)}>
            <option value="">Elige el edificio</option>
            {edificios.map((e) => (
              <option key={e.ref} value={e.ref}>{e.direccion}{e.coincide ? " · coincide con tu dirección" : ""}</option>
            ))}
          </select>
          {!edificio && !edificios.some((e) => e.coincide) && (
            <p className="comp-pista">Ninguno coincide exactamente. Elige uno solo si sabes que es el tuyo.</p>
          )}
        </div>
      )}

      {finca?.viviendas.length > 0 && (
        <div className="comp-campo">
          <label htmlFor={`${id}-vivienda`}>¿Cuál es la vivienda?</label>
          <select id={`${id}-vivienda`} value={ref} onChange={(e) => elegirVivienda(e.target.value)}>
            <option value="">No lo sé / rellenar a mano</option>
            {finca.viviendas.map((v) => <option key={v.ref} value={v.ref}>{nombreVivienda(v) || "Vivienda única"}</option>)}
          </select>
        </div>
      )}

      <div role="status" className="comp-direccion-estado">
        {cargando && <p className="comp-pista">Consultando el Catastro…</p>}
        {finca && (
          <p className="comp-pista">
            <strong>Barrio: {finca.barrio.barrio}.</strong>{" "}
            {finca.zona ? "Tenemos las notas de su zona (su hexágono del mapa)." : "No tenemos notas de su zona: usamos las del barrio."}{" "}
            El precio de referencia sigue siendo el {finca.barrio.ciudad === "sbd" ? "de la ciudad" : "del barrio"}.
          </p>
        )}
        {finca?.sinDividir && (
          <p className="comp-ojo">
            El Catastro tiene este edificio como <strong>un solo inmueble</strong>, así que no da los datos de cada piso. Rellénalos a mano.
          </p>
        )}
        {finca && !finca.sinDividir && !finca.viviendas.length && (
          <p className="comp-ojo">En este edificio no constan viviendas. Comprueba que sea el correcto.</p>
        )}
        {vivienda && <Resumen v={vivienda} />}
      </div>
      {error && <p className="comp-ojo" role="alert">{error}</p>}
    </div>
  );
}

function Resumen({ v }) {
  const { vivienda, comunes, otros } = v.desglose;
  return (
    <div className="comp-ojo">
      <strong>Revisa los datos del Catastro:</strong>
      <ul>
        <li>
          {v.m2
            ? `${v.m2} m²: ${vivienda} de vivienda${comunes ? ` y ${comunes} de zonas comunes` : " (no constan zonas comunes)"}.`
            : "No hay metros desglosados: escríbelos a mano."}
          {v.m2 && otros > 0 ? ` No contamos otros ${otros} m² (por ejemplo, trastero o garaje).` : ""}
          {" "}Pueden no coincidir con los del anuncio.
        </li>
        <li>{v.año ? `Año: ${v.año}. Compruébalo: quizá no sea el de construcción.` : "No consta el año."}</li>
        <li>{v.planta ? `Planta: «${v.planta}». Comprueba la planta elegida abajo.` : "No consta la planta."}</li>
        <li>El Catastro no da el precio, el ascensor ni el estado.</li>
      </ul>
    </div>
  );
}
