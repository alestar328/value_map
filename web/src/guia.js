// Contenido de la ayuda: recorridos guiados por sección y dudas frecuentes.
// La guía no guarda nada (ni localStorage ni cookies): cada vez empieza de cero.
// Las dudas explican QUÉ hacemos, no CÓMO: sin fórmulas, coeficientes ni umbrales internos.

/** Pasos de cada recorrido. `sel`: lo que se resalta; `opcional`: si no está en pantalla, se salta. */
export function pasos(seccion, pais) {
  const pe = pais === "pe";
  if (seccion === "mapa") {
    return [
      {
        sel: ".cabecera .buscador",
        titulo: "Busca una dirección",
        texto: pe
          ? "Escribe la calle, el número y el distrito. Te llevamos a su zona y abrimos su ficha."
          : "Escribe la calle y el número. Te llevamos a su zona y abrimos su ficha.",
      },
      {
        sel: ".ciudades",
        opcional: true,
        titulo: "Cambia de ciudad",
        texto: "Barcelona y Sabadell tienen datos distintos. Cada nota se compara solo con su propia ciudad.",
      },
      {
        sel: ".bloques",
        titulo: "Elige qué quieres ver",
        texto: pe
          ? "«Total» es la nota de la zona. En Lima, de momento, solo hay datos de servicios: los demás bloques salen en gris."
          : "«Total» es la nota de la zona. Los demás botones muestran cada tema por separado: seguridad, ruido, tráfico, servicios… Los grises no tienen datos en esta ciudad.",
      },
      {
        sel: ".mapa",
        titulo: "Explora el mapa",
        texto: `De lejos ves ${pe ? "los distritos" : "los barrios"}; al acercarte, zonas hexagonales de unos 350 m. Cuanto más azul, mejor nota; cuanto más rojo, peor. Pulsa una zona para ver su ficha.`,
      },
      {
        sel: ".leyenda",
        titulo: "Lee la leyenda",
        texto: "La escala va de 0 a 100. Un borde discontinuo indica confianza baja: hay pocos datos y la nota es solo orientativa.",
      },
      {
        sel: ".que-mide",
        titulo: "¿Qué mide cada bloque?",
        texto: "Ábrelo para ver qué mide el bloque elegido y de dónde salen sus datos.",
      },
      {
        sel: ".lateral",
        titulo: "La ficha de la zona",
        texto: pe
          ? "Al elegir una zona, aquí verás su nota, cada bloque, el PDF de la ficha y enlaces oficiales para consultar el catastro."
          : "Al elegir una zona, aquí verás su nota, cada bloque y el PDF de la ficha para descargar o compartir.",
      },
      {
        sel: ".raiz-cabeza .pais",
        titulo: "España o Perú",
        texto: "Cambia de país cuando quieras. Si tienes dudas, en «Ayuda» las explicamos.",
      },
    ];
  }
  if (pe) {
    return [
      {
        sel: ".comp-aviso",
        titulo: "Qué compara",
        texto: "El precio por m² que piden y los servicios de cada zona. No estima cuánto vale el departamento.",
      },
      {
        sel: ".piso-A",
        titulo: "Datos del departamento A",
        texto: "Elige el distrito y escribe el precio que piden y el área techada. Haz lo mismo con el B.",
      },
      {
        sel: ".piso-A .comp-direccion",
        titulo: "Dirección (opcional)",
        texto: "Si pones la dirección de los dos, verás también la distancia a pie al metro, al bus, a colegios, a centros de salud y a supermercados.",
      },
      {
        sel: ".comp-plazos",
        titulo: "Moneda",
        texto: "Escribe los dos precios en la misma moneda: soles o dólares. No convertimos entre ellas.",
      },
      {
        sel: ".comp-comparar",
        titulo: "Compara",
        texto: "Verás cuál tiene el m² más barato, qué zona tiene mejores servicios y qué hay cerca de cada uno.",
      },
      {
        sel: ".comp-resultado",
        opcional: true,
        titulo: "Tu resultado",
        texto: "Más barato no quiere decir mejor compra: no tenemos en cuenta el estado, el piso, las vistas ni la cochera.",
      },
    ];
  }
  return [
    {
      sel: ".comp-aviso",
      titulo: "Es una demo",
      texto: "Los precios y las notas de las zonas son reales. La estimación y el índice son orientativos, no una predicción.",
    },
    {
      sel: ".piso-A",
      titulo: "Datos del piso A",
      texto: "Elige ciudad y barrio, y escribe el precio que piden y los metros. Si no sabes algo, deja «No lo sé». Haz lo mismo con el B.",
    },
    {
      sel: ".piso-A .comp-direccion",
      titulo: "Dirección (opcional)",
      texto: "Con la dirección, rellenamos los datos que publica el Catastro, como los metros o el año, y usamos las notas de su zona exacta.",
    },
    {
      sel: ".comp-prioridades",
      titulo: "Lo que te importa",
      texto: "Da más o menos peso a cada tema. El índice dirá qué zona encaja mejor contigo.",
    },
    {
      sel: ".comp-plazos",
      titulo: "Periodo",
      texto: "Elige si quieres ver cómo cambiaron los precios en periodos de 1, 3 o 5 años.",
    },
    {
      sel: ".comp-comparar",
      titulo: "Compara",
      texto: "Verás si el precio que piden es razonable frente a la zona, cómo evolucionó cada zona y cuál encaja mejor con tus prioridades.",
    },
    {
      sel: ".comp-resultado",
      opcional: true,
      titulo: "Tu resultado",
      texto: "La evolución describe el pasado: no indica cuál subirá más. Debajo tienes el detalle de cada piso.",
    },
  ];
}

/** Dudas frecuentes por tema: [{ tema, dudas: [{ p, r: [párrafos] }] }]. */
export function dudas(pais) {
  const pe = pais === "pe";
  const zona = pe ? "distrito" : "barrio";
  return [
    {
      tema: "Sobre Value Map",
      dudas: [
        {
          p: "¿Qué es Value Map?",
          r: [
            "Una herramienta para conocer una zona antes de comprar una vivienda: cómo es por temas (servicios, y en España también seguridad, ruido o tráfico) y cómo se compara con otra.",
            "Es un prototipo en fase de demostración.",
          ],
        },
        {
          p: "¿Es una tasación?",
          r: ["No. Describe la zona, no la vivienda, y es orientativo. No sustituye una tasación, un informe pericial ni un consejo financiero."],
        },
        {
          p: "¿Dice cuánto subirá el precio?",
          r: [
            "No. Hemos probado varios modelos para anticipar qué zonas suben más y ninguno ha pasado todavía nuestras pruebas. Por eso no damos predicciones.",
            "Lo que sube en el pasado tampoco sirve de guía: en nuestras pruebas acertó menos que tirar una moneda.",
          ],
        },
      ],
    },
    {
      tema: "La nota de la zona",
      dudas: [
        {
          p: "¿Qué significa la nota de 0 a 100?",
          r: [
            `Compara la zona con el resto de ${pe ? "Lima" : "su ciudad"}: más alta es mejor. Es una media, no un porcentaje: un 70 no quiere decir que supere al 70 % de las zonas.`,
            "No sirve para comparar ciudades entre sí.",
          ],
        },
        {
          p: "¿Qué tiene en cuenta?",
          r: pe
            ? ["En Lima, de momento, solo los servicios a pie: transporte, colegios, salud y supermercados. Por eso la nota es provisional."]
            : ["Seguridad, ruido, tráfico, servicios a pie, convivencia y la dinámica del barrio. Cada tema se puntúa por separado y la nota total los combina con los pesos que ves en la ficha. Si falta uno, su peso se reparte entre los demás."],
        },
        {
          p: "¿Publicáis cómo se calcula?",
          r: ["Explicamos qué medimos y de dónde salen los datos. El detalle del cálculo es propio de Value Map y no lo publicamos."],
        },
        {
          p: "¿Qué es la confianza?",
          r: ["Indica cuántos datos hay detrás de la nota. Con confianza baja (borde discontinuo en el mapa) la nota es solo orientativa."],
        },
        {
          p: "¿Por qué hexágonos?",
          r: [`Así todas las zonas tienen el mismo tamaño (unos 350 m de ancho) y se pueden comparar. De lejos verás el ${zona} entero.`],
        },
        {
          p: "¿Por qué hay zonas o bloques sin datos?",
          r: [
            pe
              ? "En Lima solo puntuamos zonas urbanizadas, y el Callao todavía no está incluido."
              : "No todas las fuentes cubren todas las ciudades: en Sabadell, por ejemplo, solo hay datos de servicios.",
          ],
        },
      ],
    },
    {
      tema: "Datos y fuentes",
      dudas: [
        {
          p: "¿De dónde salen los datos?",
          r: [
            pe
              ? "De OpenStreetMap, un mapa abierto que mantiene una comunidad de voluntarios. Si falta un servicio allí, también falta aquí."
              : "De fuentes públicas y abiertas: administraciones, el Colegio de Registradores (precios de compraventa), el Catastro y OpenStreetMap.",
            "La lista completa, con sus licencias, está en el botón ⓘ del mapa.",
          ],
        },
        {
          p: "¿De qué fecha son?",
          r: ["El mes de los datos aparece debajo del título del mapa. Algunas fuentes se publican con meses de retraso."],
        },
        {
          p: "¿Usáis datos personales?",
          r: ["No. Trabajamos con datos agregados por zona, nunca de una vivienda o un portal concretos. No usamos la renta, la nacionalidad ni el origen de los vecinos."],
        },
      ],
    },
    {
      tema: "El comparador",
      dudas: pe
        ? [
          {
            p: "¿Por qué no estimáis el valor en Lima?",
            r: ["Todavía no tenemos precios de venta de Lima. Comparamos el precio por m² que piden y los servicios de cada zona."],
          },
          {
            p: "¿Cómo medís las distancias?",
            r: ["A pie, por las calles, desde el centro de la zona hasta el servicio más cercano registrado en OpenStreetMap. No desde la puerta: una diferencia pequeña puede no significar nada."],
          },
          {
            p: "¿Por qué hay que usar la misma moneda?",
            r: ["Para no depender del tipo de cambio del día. Escribe los dos precios en soles o los dos en dólares."],
          },
        ]
        : [
          {
            p: "¿Cómo estimáis el precio?",
            r: [
              "Partimos del precio real de compraventa por m² de la zona y lo ajustamos por el tamaño y las características que indiques, con estudios académicos publicados.",
              "Damos un rango porque los pisos de una misma zona varían mucho. En nuestras pruebas recogió en torno al 75 % de los precios; no es una validación. En Sabadell solo hay una media de la ciudad, sin rango.",
            ],
          },
          {
            p: "¿Qué es la evolución pasada?",
            r: ["Cuánto cambió el precio medio de la zona en periodos anteriores. Describe el pasado: no indica cuál subirá más."],
          },
          {
            p: "¿Y el índice Value Map?",
            r: ["Combina las notas de las zonas con las prioridades que marques. Solo dice que una encaja mejor si la diferencia es clara."],
          },
        ],
    },
    {
      tema: "Privacidad",
      dudas: [
        {
          p: "¿Guardáis mi dirección?",
          r: [
            pe
              ? "No. Para situarla, enviamos el texto a Photon (komoot), un buscador de direcciones."
              : "No. Para situarla, enviamos el texto al Instituto Cartogràfic de Catalunya y, en el comparador, consultamos el Catastro.",
          ],
        },
        {
          p: "¿Qué recuerda la web?",
          r: ["Solo el país que elegiste, en tu navegador. Esta guía no guarda nada: cada vez empieza de cero."],
        },
      ],
    },
  ];
}
