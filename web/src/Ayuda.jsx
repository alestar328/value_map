import { PAISES } from "./ciudades.js";
import { dudas } from "./guia.js";
import "./guia.css";

const TUTORIALES = [
  {
    seccion: "mapa",
    titulo: "Cómo usar el mapa",
    texto: "Buscar una dirección, leer los colores y la leyenda, y abrir la ficha de una zona.",
  },
  {
    seccion: "comparar",
    titulo: "Cómo usar el comparador",
    texto: { es: "Rellenar dos pisos, marcar tus prioridades y leer el resultado.", pe: "Rellenar dos departamentos, elegir la moneda y leer el resultado." },
  },
];

/** Ayuda: recorridos guiados por sección y dudas frecuentes. No guarda nada. */
export default function Ayuda({ pais, onGuia }) {
  return (
    <div className="ayuda-pagina">
      <div className="ayuda-contenido">
        <header>
          <h1>Ayuda</h1>
          <p>
            Recorridos guiados por cada sección y respuestas a las dudas más habituales, para {PAISES[pais].nombre}{" "}
            ({PAISES[pais].lugares}). Vuelve cuando quieras: también puedes abrir la guía con el botón «?» del mapa y
            del comparador.
          </p>
        </header>

        <section aria-labelledby="ayuda-tutoriales">
          <h2 id="ayuda-tutoriales">Recorridos guiados</h2>
          <div className="ayuda-tutoriales">
            {TUTORIALES.map((t) => (
              <article key={t.seccion}>
                <h3>{t.titulo}</h3>
                <p>{t.texto[pais] ?? t.texto}</p>
                <button type="button" className="activo" onClick={() => onGuia(t.seccion)}>Empezar el recorrido</button>
              </article>
            ))}
          </div>
        </section>

        <section aria-labelledby="ayuda-dudas">
          <h2 id="ayuda-dudas">Dudas frecuentes</h2>
          {dudas(pais).map((g) => (
            <div key={g.tema} className="ayuda-tema">
              <h3>{g.tema}</h3>
              {g.dudas.map((d) => (
                <details key={d.p}>
                  <summary>{d.p}</summary>
                  {d.r.map((x) => <p key={x}>{x}</p>)}
                </details>
              ))}
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
