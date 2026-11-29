# Rellenar los datos del piso (enlaces, Catastro y fotos)

Fecha: 2026-11-29. Es un diagnóstico: **no hay nada programado**. No es asesoramiento legal.

## Leer un enlace de Idealista: no sin su permiso

- En una consulta anterior, Idealista devolvió un error 403. No se ha reintentado, no se ha
  abierto el anuncio que envió el usuario y no se intentará saltar el bloqueo.
- **Condiciones** ([página en inglés](https://www.idealista.com/ayuda/articulos/legal-statement/?lang=en)
  y [versión de 2022](https://st1.idealista.com/ayuda/wp-content/uploads/2022/10/2022-Hasta-24-10-2022-Terminos-y-condiciones.pdf)).
  Solo se han visto extractos en el buscador; falta leer la versión vigente entera. Prohíben
  acceder a la información o copiarla con robots u otros procesos "automáticos o manuales"
  sin permiso por escrito, y saltarse las restricciones de acceso. También hablan de
  guardar contenido y de enlaces directos (*deep-links*).
- Los servicios de scraping de terceros no resuelven el permiso. Que otras webs o
  extensiones lo hagan (p. ej., PisoClaro, ver `COMPETENCIA.md`) no demuestra que esté permitido.
- **API oficial:** según [un artículo de terceros](https://www.cloudspress.com/how-to-scrape-data-from-idealista-permission-api-access-and-an-authorized-workflow/),
  es de búsqueda, se pide acceso y puede que no lo den. No consta el precio, los límites ni
  si permite consultar **un anuncio concreto**. Hay que preguntarlo.
- **Fotocasa, Habitaclia y pisos.com:** no se han encontrado sus cláusulas. No se sabe si
  lo permiten: hay que leer sus condiciones o preguntar antes de leer sus páginas.

## Alternativas

| Opción | Qué rellena | Situación |
| --- | --- | --- |
| **Catastro, por dirección** (recomendada) | m² construidos, año, uso y, según el inmueble, planta y puerta. Con la dirección se puede buscar también el barrio (ICGC, ya en uso) | Servicio oficial, gratuito y sin clave. **Probado** |
| Pegar el texto del anuncio | Precio, m², planta, ascensor, estado | Técnicamente posible. Idealista menciona también los procesos "manuales": **consultarlo antes**. Si se hace, sacar solo los datos, que el usuario los revise, y no guardar el texto |
| Permiso o API de un portal | Según el acuerdo | Hay que pedirlo |
| Anuncios enviados por las inmobiliarias | Todo lo que den, incluidas las fotos | Con contrato. Encaja con la fase de inmobiliarias |

### Catastro: qué se ha comprobado

- [Manual de servicios libres, v2.6](https://www.catastro.hacienda.gob.es/ws/Webservices_Libres.pdf)
  (leído en parte): da el uso, la superficie, la antigüedad y la lista de partes
  construidas con escalera, planta y puerta.
- Prueba con un portal de Barcelona: `Consulta_DNPLOC` dio los 15 inmuebles del edificio y
  `Consulta_DNPRC`, el detalle de uno (un **local**). Los dos traían superficie, año, planta
  y puerta. Si el portal no existe, propone los cercanos. Faltan por probar viviendas y
  Sabadell. No se guarda nada.
- **No da** precio, ascensor ni estado.
- Su superficie puede incluir elementos comunes (en la prueba: 120 m² = 91 + 18 + 11). Puede
  no coincidir con la del anuncio ni con la de los Registradores: el usuario debe verla y
  confirmarla. Tampoco es seguro que el año sirva para la antigüedad si hubo reformas.
- **Muchos anuncios no muestran la dirección exacta.** Sin portal y puerta no se puede
  saber qué inmueble es: el usuario tiene que elegirlo. Nunca se elige solo.
- Antes de publicar: revisar las condiciones de uso y los límites de consultas, y no
  guardar las direcciones que se busquen sin una razón.

## Fotos

- **Sirven para estimar el estado** (cocina, baño, suelos, ventanas, luz) y sustituir el
  "No lo sé". El usuario confirma el resultado. No prueban lo que no se ve: instalaciones,
  humedades, estructura o ruido.
- **Cuánto mejora el precio:** [estudio de Toronto](https://arxiv.org/html/2403.19915v1),
  casas independientes vendidas en 2018-2020. El texto habla de una mejora del 3 %. Es el
  **error cuadrático medio** del mejor modelo (0,0359 frente a 0,0370), no un 3 % del
  precio; otra versión con fotos sale peor (0,0374). Leído en parte, con cifras
  incoherentes sobre la muestra. No son pisos ni es Barcelona.
- Para saber cuánto suman aquí hacen falta **fotos y precio de venta de los mismos pisos**,
  y comprobarlo con ventas que el modelo no haya visto. El precio del anuncio es lo que se
  pide, no lo que se paga. Hasta entonces, las fotos no deben cambiar el valor por su cuenta.
- **Derechos y privacidad:** las fotos de un anuncio pueden tener derechos del fotógrafo,
  la agencia o el portal. Empezar con fotos propias, hechas con permiso en la visita, o con
  las de agencias que den permiso. Evitar caras y documentos, pedir permiso antes de
  mandarlas a un servicio de IA y borrarlas después.
- **Nombre:** usar "valoración orientativa". "Tasación" puede confundirse con la tasación
  oficial, como la de una hipoteca: revisarlo con un abogado.

## Orden propuesto (pendiente del OK del usuario)

1. Autorrelleno con el Catastro en los dos pisos; el usuario escribe el precio.
2. Pedir la API o un permiso a Idealista y preguntar a otros portales. El campo para
   enlaces se añade solo con los portales que lo autoricen. En paralelo, consultar si
   vale pegar el texto.
3. Prototipo de fotos propias → estado sugerido, sin cambiar el valor hasta que el
   usuario lo confirme.
4. Valoración con fotos, solo si supera una prueba con ventas reales.

## Decisión del usuario (2026-11-29, posterior)

Se mantiene el formulario manual y se añade la opción de analizar fotos. Los enlaces y
el autorrelleno con el Catastro quedan aparcados. Esto sustituye al orden propuesto arriba.

## Coste de analizar las fotos con la API de Claude (2026-11-29)

Es una **estimación, sin medir**: 8 fotos por piso a 1280×960 (1.610 tokens cada una),
unos 15.000 tokens de entrada con las instrucciones y 2.000 de salida (incluye el
razonamiento). Caso alto: fotos a resolución máxima, 40.000 de entrada y 6.000 de salida.
Es un supuesto, no un tope. En dólares; impuestos y cambio de moneda aparte.

| Modelo | Entrada / salida (por millón de tokens) | Por piso | 1.000 pisos | Caso alto, por piso |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | 0,10 / 0,50 $ | 0,0025 $ | 2,50 $ | 0,007 $ |
| Sonnet 5.5 | 2 / 10 $ | 0,05 $ | 50 $ | 0,14 $ |
| Opus 5.5 | 4 / 20 $ | 0,10 $ | 100 $ | 0,28 $ |

Los precios de Haiku valen para peticiones de hasta 100.000 tokens de entrada. Falta confirmar
la resolución máxima de cada modelo 5.5 (para el caso alto se usan 4.784 tokens por foto).
Se paga cada análisis, también si se repite. Propuesta: probar los tres con 20 pisos
(unos 3 $; unos 9 $ en el caso alto) y elegir el más barato que coincida lo suficiente con
una persona que conozca esos pisos.
**Antes de publicar:** la API está abierta en modo demo, así que cualquiera podría gastar
nuestro saldo. Hay que poner un límite de gasto y decidir con el usuario cómo limitar el uso.

Datos: por defecto, Anthropic no entrena con lo que se envía por su API y lo borra en un máximo
de 30 días. Hay excepciones: hasta 2 años si se detecta un incumplimiento de sus normas de uso,
además de obligaciones legales, acuerdos propios o comentarios enviados. No se ha comprobado
si los modelos 5.5 tienen reglas especiales de conservación. Fuentes:
[precios](https://platform.claude.com/docs/en/about-claude/pricing.md),
[imágenes](https://platform.claude.com/docs/en/build-with-claude/vision.md) (leída en parte),
[conservación](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data) y
[entrenamiento](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training).

## Última decisión (2026-11-29): sin fotos por ahora

El usuario descarta de momento el análisis de fotos: quien compra ya puede ver el estado del
piso. Se mantiene el formulario manual. El coste y las pruebas quedan solo como referencia.

## Catastro: hecho en el comparador (2026-11-29, pedido por el usuario)

Sustituye a lo dicho arriba sobre dejarlo en espera y sobre lo que faltaba por probar.

1. La persona escribe la dirección (ICGC). 2. Elige el edificio. 3. Si la sabe, elige la
vivienda. Todo se puede corregir o rellenar a mano. Nunca se elige nada automáticamente.

- **El edificio más cercano puede ser el equivocado.** Para Carrer de Gràcia 34 (Sabadell), el
  Catastro da primero Sant Antoni 40. Se marca el que tiene la misma calle y número, pero solo
  es una pista.
- **Edificio sin dividir en pisos** (por ejemplo, Mallorca 298, 1.925 m²): se avisa y no se
  rellenan los datos con los del edificio entero.
- **Metros:** vivienda + zonas comunes, sin trasteros ni garajes (Mallorca 304: 183 en total,
  169 usados). Si no constan zonas comunes, se avisa. Puede no coincidir con el anuncio ni con
  los Registradores.
- **Planta y año:** si el código no es claro (EN, PR…), queda "No lo sé". El año puede no ser
  el de construcción. El Catastro no da precio, ascensor ni estado.
- Al elegir un edificio se borran los valores del ejemplo. Al cambiar de piso, también los
  datos del Catastro anteriores.
- **Más precisión solo en parte:** ruido, accidentes y servicios tienen datos por hexágono.
  Seguridad y convivencia salen de datos por barrio repartidos por superficie. Cerca de un
  límite mezclan barrios: seguridad llega a variar 60 puntos dentro de un barrio, y eso **no**
  quiere decir que una calle sea más segura. El precio no es más preciso.
- **Privacidad:** el texto va al ICGC; la posición y la referencia, al Catastro. El comparador
  no los guarda, pero van en la URL de nuestra API. **Antes de publicar:** evitar que queden en
  los registros del servidor (por ejemplo, con POST y sin registrar los datos), y revisar las
  condiciones y los límites del Catastro.
