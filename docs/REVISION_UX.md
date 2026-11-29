# Revisión de la herramienta (2026-11-29)

Revisados el código de la interfaz y la web local. En escritorio (1280 px): portada,
búsqueda de una dirección, ficha y cambio a Sabadell. En móvil (marco de 390 px): solo
la portada. **No se ha probado** en un móvil real, con lector de pantalla, la descarga
del PDF ni con usuarios.

## A. Fallos que hay que corregir

| # | Fallo | Comprobación |
| --- | --- | --- |
| A1 | **Al buscar una dirección no se ve la ficha.** Queda debajo de la leyenda, que sigue abierta | Visto. `irADireccion` no cierra la leyenda; al pulsar en el mapa sí se cierra |
| A2 | **En el móvil no se puede usar el buscador:** mide 25 px de ancho | Medido. La cabecera no se adapta |
| A3 | **La explicación de la nota total es falsa.** Dice que un 70 es "mejor que el 70 % de la ciudad", pero el total es una media de percentiles. En los barrios de Barcelona, un 70 supera al 97 %; en los de Sabadell, al 45 %. La mediana tampoco es 50 (56,6 y 73,2), así que "Peor que la mediana" falla en el total | Calculado con los datos publicados. Revisar también la ficha PDF. En cada bloque, la frase corresponde al método, pero los valores por barrio hay que comprobarlos aparte |
| A4 | Al cambiar de ciudad, el buscador conserva la dirección anterior y el panel no vuelve arriba | Visto |
| A5 | En el móvil, la leyenda y la ficha van debajo del mapa. Al pulsar una zona, la ficha puede quedar fuera de la pantalla | Orden y alturas medidos; **falta probarlo al pulsar** |
| A6 | Para saber qué mide cada bloque en la ficha hay que pasar el ratón: en el móvil no se puede | Código (`title`) |
| A7 | Si falla la carga de datos de una búsqueda, no hay aviso y los intentos siguientes reutilizan el fallo. Si falla la carga inicial, se muestra un error técnico sin botón de reintento | Código (`indiceHex`, `error`); no se ha provocado el fallo |

## B. Para que se entienda y se pueda enseñar

1. **Inicio centrado en la dirección:** una frase clara, un buscador grande y un
   ejemplo. Ahora se abre con el mapa y la explicación técnica.
2. **Resumen antes que la tabla:** lo mejor y lo peor de la zona en una frase, p. ej.
   "Buenos servicios (76); mucho peligro de tráfico (7)". Después, el detalle.
3. **Lenguaje sencillo:** quitar "pesos v1", "Hexágono 89…", "percentil" y "⚗". Los
   detalles van en "Cómo lo calculamos". "Confianza" pasa a explicar qué datos faltan.
4. **"Dinámica: si la zona sube" parece una predicción** y no lo es: mide cuánto subió
   el alquiler. Propuesta: "Evolución del alquiler (2017-19 a 2023-25)". Además, suma
   puntos a la calidad, pero para quien alquila una subida es mala: **decidir si sigue
   en la nota total.** Cambiarlo exige revisar los pesos.
5. **Sabadell:** la nota total solo refleja los servicios. Mostrarla como "Servicios"
   en vez de "Nota total" hasta tener más datos. También hay que cambiarlo en la API y
   el PDF.
6. **PDF:** el comprador ve "Clave de agencia", que no le sirve. Moverlo a una zona
   para agencias y decidir qué recibe el comprador.
7. **Compartir:** un enlace que abra la misma zona, sin la dirección exacta en la URL
   (o solo si la persona lo elige).
8. **Marca y confianza:** nombre, logo, icono, descripción e imagen para LinkedIn,
   además de páginas de método, fuentes, privacidad y contacto. Faltan la marca y la
   revisión legal.
9. **Accesibilidad:** revisar el contraste del texto gris claro, el tamaño de los
   botones y los roles de la lista y las pestañas, y ofrecer una alternativa al mapa
   para teclado. Probarlo con teclado y lector de pantalla.
10. **Antes de publicar:** los GeoJSON contienen las notas de todas las zonas y se
    pueden descargar sin clave. Decidir si es aceptable (decisión ya pendiente: ¿solo
    barrios?). Faltan el límite de uso, los registros y la prueba en Vercel (T10).

## C. Para el futuro "¿cuánto valdrá este piso?"

Se puede diseñar ahora **con datos ficticios**, en una demo aparte, no enlazada y con
un aviso permanente: **"Ejemplo con datos inventados"**. Las cifras no deben
corresponder a direcciones reales. Estas pantallas no se conectan al producto mientras
el modelo no pase la prueba.

1. **Datos del piso:** dirección, metros y precio; después, opcionales: planta,
   ascensor, estado y año. Explicar para qué sirve cada dato, permitir "no lo sé" y
   no pedir datos personales. **Los campos finales dependerán del modelo.**
2. **Resultado:** primero el **rango**, p. ej. "entre X e Y en 3 años", y después el
   valor central. Plazos: solo los que pasen la prueba. Indicar la fecha, si los euros
   descuentan la inflación y que el valor estimado no es una tasación.
3. **Por qué:** separar el valor actual, la evolución de la zona y la diferencia del
   piso. No presentar como causa lo que el modelo no demuestre.
4. **Cuánto acertamos:** con datos que el modelo no haya visto, "de cada 10 casos, N
   quedaron dentro del rango", el error habitual, el número de casos y la comparación
   con el método sencillo. Enlazar a los fallos.
5. **Cuándo no responder:** "No tenemos datos suficientes para este piso" es un
   resultado normal y debe explicar el motivo. Incluir también los estados de carga,
   error, dirección fuera de zona y datos antiguos.
6. **Seguimiento:** guardar cada predicción con su fecha y versión para compararla
   después con lo que ocurra. Si se vincula a un piso o una persona, revisar antes la
   privacidad. Si se ofrecen avisos por correo, pedir permiso.

**Condición para activarlo:** que el modelo pase una prueba **piso a piso** con reglas
escritas antes (error, cobertura y anchura de los rangos, frente a un método sencillo),
tener permiso para usar los datos y hacer la revisión legal. Un buen resultado por
zonas no demuestra que acierte con un piso concreto.

## Orden propuesto

1. **Arreglos (A1-A7)** y pruebas en escritorio y móvil.
2. **Inicio, resumen y textos (B1-B6)**; antes, las decisiones de abajo.
3. **Demo de la predicción con datos inventados (C1-C5).**
4. **Prueba con 5 personas** que busquen piso, sin ayudarlas: buscar una dirección,
   explicar la nota con sus palabras y, en la demo, explicar el rango. Corregir lo que
   no se entienda.
5. **Compartir, marca, accesibilidad y publicación (B7-B10)**; el seguimiento (C6)
   queda para cuando haya un modelo válido.

Para los pasos 1-3 no hace falta pasar ahora a Next.js: React y Vite bastan. Next.js
se verá con la web de presentación, para el SEO.

## Decisiones del usuario

- Nombre de la marca (mientras tanto, uno provisional).
- ¿La evolución del alquiler sigue contando en la nota total?
- ¿Sabadell se muestra como "Servicios" o se oculta hasta tener más datos?
- ¿Qué recibe gratis el comprador y qué será de pago?

## Estado

- **Paso 1 (A1-A7): hecho (2026-11-29).** Comprobado en el navegador: búsqueda en
  escritorio y en móvil (marco de 390 px; el buscador pasa de 25 a 341 px), ficha a la
  vista al buscar y, en móvil, al pulsar un barrio; cambio de ciudad, explicación de
  cada bloque al pulsar, y error con "Reintentar" al buscar (fallo simulado). Textos
  corregidos en la web, la API y el PDF (dos PDF revisados). También: barras grises
  visibles y alineadas, y nombre Value Map. Pruebas web: 12 de 12; la web compila.
  **Sin probar:** el fallo de la carga inicial, un móvil real y un lector de pantalla.
- **Paso 2, pesos: solo simulado, sin aplicar.** `config/pesos_v2.json`: seguridad 33,
  ruido 22, tráfico 17, servicios 17, entorno 11; dinámica y ocupaciones 0. En los
  1.163 hexágonos de Barcelona, la nota cambia 2,5 puntos de media y 7,2 como máximo;
  201 cambian 5 o más; la confianza no cambia. La Dreta de l'Eixample pasa de 30 a 26.
  Sabadell no cambia. Al aplicarlo hay que cambiar a la vez T8 (fichero por defecto),
  `escala.js`, `indicadores.js`, `respuesta.js`, los tests y el README, y exportar con T9.
- **Decisiones:** nombre Value Map; la dinámica sale de la nota; Sabadell también en la
  demo. La demo compara la revalorización entre zonas, con datos inventados.
- **Paso 3, demo "Comparar pisos": primera versión hecha (2026-11-29)**, adelantada a
  petición del usuario. Se abre con `#comparar` desde el menú superior. Código:
  `web/src/demo.js` (cálculo inventado, sin datos reales), `Demo.jsx`, `demo.css` y
  `Raiz.jsx`. Incluye dos pisos (zona ficticia, precio, m², ascensor, planta, estado y
  año), plazos de 1, 3 y 5 años, revalorización con rango del 80 %, valor futuro,
  precio frente al valor de hoy, desglose, zona sin datos y errores. Decide con el
  rango de la **diferencia**, no con el solape. Aviso fijo arriba y junto al resultado;
  **sin cifras de acierto inventadas**. Pruebas web: 19 de 19. Revisada en escritorio y
  en un marco de 390 px. **Sin probar:** móvil real, lector de pantalla y usuarios.
- **Cambio respecto al apartado C:** la demo está enlazada en el menú (con la etiqueta
  "Demo") porque el usuario quería verla en la web. **Antes de publicar la web, decidir
  si se queda enlazada.**
- **Clave de agencia:** el bloque del PDF ya no sale al comprador; solo con `?agencias`
  en la dirección. Eso solo lo oculta: la API sigue comprobando la clave.
- **Actualización (2026-11-29): sustituye a los puntos anteriores sobre la demo y la clave.**
  La demo no pide claves ni oculta el PDF. El comparador usa ciudades y barrios reales,
  precios de los Registradores y un índice con pesos que el usuario puede cambiar
  (`web/src/comparador.js`, `Comparador.jsx`, `comparador.css`; método y límites en
  `docs/INDICE_PROPIO.md`). Enseña la evolución pasada, pero no predice. Pruebas web: 25
  de 25. Revisado en escritorio y en un marco de 390 px (solo el ejemplo). **Antes de
  publicar:** decidir si vuelven las claves y revisar los derechos sobre la tesis.
