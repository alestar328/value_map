# ¿Hay ventas de pisos una a una? (2026-11-29)

**No se ha encontrado ninguna fuente pública descargable con el precio de venta de
cada piso de Barcelona o Sabadell.** La búsqueda no es exhaustiva. La Agència
Tributària de Catalunya (ATC) sí tiene un procedimiento para pedir datos, pero su
modelo para microdatos **excluye cualquier uso que no sea la investigación indicada**.

## Qué se ha revisado

| Fuente | Qué publica | ¿Ventas una a una? |
| --- | --- | --- |
| [Dades Obertes Catalunya](https://analisi.transparenciacatalunya.cat/): los 1.438 elementos que devolvió su catálogo, filtrados por organismo y palabras clave | De la ATC, 6 conjuntos: viviendas vacías (2), tasa turística (3) e ITP de [vehículos y barcos usados](https://analisi.transparenciacatalunya.cat/Hisenda/Impost-sobre-transmissions-patrimonials-i-actes-ju/cwpu-wz7a/about_data). De la DG de Tributs, 2 de sucesiones | **No.** No aparece ninguno del ITP de vivienda |
| [Memorias del ITP, 2014-2018](https://economia.gencat.cat/ca/ambits-actuacio/tributs/publicacions/itp-ajd/) (5 PDF descargados; buscadas palabras clave y leídos fragmentos, no enteros) | Análisis agregado por tarifa y, en lo visto, por comarca. Las de 2014 y 2016 indican que las hizo la Universitat de Barcelona con un contrato de la Generalitat | **No se han visto.** "Barri" y "secció censal" no aparecen en ninguna |
| Open Data BCN: 6 búsquedas en el catálogo | Compraventas notariales (número y superficie) por barrio, precios antiguos agregados y valores catastrales | No se ha encontrado |
| datos.gob.es: 3 búsquedas por título (primera página) | Nada sobre ventas de vivienda una a una | No se ha encontrado |
| Catastro ([mapas de valores](https://www.catastro.hacienda.gob.es/ayuda/leyenda_mapavalores.htm) y [preguntas frecuentes](https://www.catastro.hacienda.gob.es/es-ES/faqs.html), esta última leída en parte) | Valor medio y piso representativo por zona (superficie, calidad, antigüedad y estado). El valor de referencia de un inmueble no está protegido | No consta. Tampoco constan descarga masiva de valores ni permiso comercial. **El valor de referencia no es el precio de venta** |
| [Registradores, datos abiertos](https://opendata.registradores.org/) (solo resumen del buscador) | Ventas y precios por provincia | No consta |
| Notariado (solo prensa y resúmenes) | Medias por zona. Su uso comercial requiere autorización | No consta |
| [Nota del Govern sobre datos tributarios](https://govern.cat/gov/notes-premsa/548843/la-generalitat-obre-les-dades-tributaries-a-la-ciutadania) | La web dio error 403. El buscador la resume como el inicio de la apertura de datos, con la tasa turística | Sin leer. No aparece el ITP de vivienda en el catálogo actual |

## Cómo pedirlos a la ATC: Instrucció 1/2019

[Documento oficial](https://atc.gencat.cat/web/.content/documents/06_doc_normativa_i_criteris_administracio/instruccions-atc/Instruccio-cessio-dades-trib-2019.pdf)
(leído entero, 12 páginas). Sigue enlazado en la
[página de instrucciones de la ATC](https://atc.gencat.cat/ca/agencia/normativa-i-criteris/resolucions-instruccions-atc/instruccions-atc).
**Hay que confirmar que sigue vigente y sin cambios.** El apartado 3.3 regula las
peticiones para estudios e investigación:

| | Datos agregados | Microdatos anonimizados |
| --- | --- | --- |
| Qué son | Totales o medias, sin grupos pequeños | El máximo detalle, con un identificador que se repite para cada **individuo** y serie. **No queda claro si puede identificar la vivienda**, que es lo que hace falta |
| Protección | Según el documento, no están sujetos ni a la normativa de protección de datos ni al carácter reservado de los datos tributarios | Confidencialidad y medidas de seguridad |
| Entrega | La ATC entrega los que tenga. Puede preparar otros a petición si tiene recursos y **no supone un esfuerzo desproporcionado** | La solicitud se valora, la autoriza la dirección y se puede aceptar entera, en parte o denegar con motivos |
| Uso comercial | No se menciona: **hay que preguntarlo por escrito** | **El modelo lo excluye** |

**El modelo de compromiso para microdatos** (anexo II):

- Uso **exclusivo** para la investigación indicada, "excluyendo cualquier otro uso".
- Solo puede tratarlos el equipo de investigación; no se pueden dar a terceros.
- **Prohibido cruzarlos, individuo a individuo, con otra fuente.**
- Al terminar, hay que **borrarlos** y certificarlo.
- No se pueden publicar resultados con menos de 20 observaciones. Con 20-49 hay que
  indicarlo.

El firmante del modelo pertenece a una universidad, centro de investigación o
institución. El apartado 3.3 no dice que una empresa o un particular no pueda pedir
datos. **No se debe suponer que se puede entrenar un modelo con ellos y usarlo en el
producto:** hace falta permiso escrito y revisión jurídica.

**La solicitud debe incluir** los datos de la persona responsable (documento de
identidad incluido), la finalidad, los datos con su detalle y periodo, el tratamiento,
quién accederá y el formato. Se presenta por el registro electrónico de la ATC o con
el formulario de acceso a la información pública. El plazo de 30 días aparece en el
apartado 3.6, sobre acceso a la información pública; **el 3.3 no fija un plazo**. La
presenta el usuario.

## Qué pedir

**A. Tablas agregadas a medida (lo primero, con la finalidad comercial por delante).**
Segunda mano de Barcelona y Sabadell, desde 2007 o antes hasta hoy, si hay datos:

1. Número de ventas y percentiles 10, 25, 50, 75 y 90 del €/m², según el **precio
   declarado** (no la base del impuesto), por año, zona, tramo de superficie y época de
   construcción. Si quedan pocos casos, combinar zonas o tramos en lugar de perder el
   dato.
2. **Pisos vendidos más de una vez**, si se puede identificar la vivienda: número de
   casos y percentiles de la variación del precio, por ciudad, periodo de compra y
   años entre ventas (1, 3 y 5).
3. Un diccionario de los campos y de la limpieza: ventas parciales, entre familiares,
   garajes incluidos, etc.
4. Permiso expreso para **reutilizar las tablas en un producto comercial** y sus
   condiciones.

El punto 1 ayudaría a estimar por tipo de piso y zona. El punto 2 ayudaría a saber
**cuánto varían los resultados entre pisos**, aunque los revendidos no representan a
todos y las reformas afectan al precio. **Los datos agregados no permiten comprobar si
acertamos con un piso concreto.** Para reducir el trabajo, se puede empezar por una
prueba pequeña.

**B. Microdatos, solo con una universidad y para investigar.** Servirían para comprobar
el método. Antes hay que acordar por escrito qué resultados se pueden publicar o usar.
No alimentarían el producto salvo permiso expreso.

**C. Proveedor comercial.** [Gesvalt](https://gesvalt.es/empresas/data-consulting/bases-de-datos/)
ofrece bases de datos por API o descarga e incluye transacciones (solo resumen del
buscador). **No consta que tenga precios de venta de viviendas una a una.** Preguntar
por el origen de los precios (venta, tasación o anuncio), los años, las ventas
repetidas, la cobertura, la licencia para entrenar y usar modelos, y el precio.

## Certificados energéticos (complemento)

El [registro del ICAEN](https://analisi.transparenciacatalunya.cat/d/j6ii-t3w2) tiene
292.635 registros de Barcelona y 33.931 de Sabadell, **de todos los usos y motivos**.
En Catalunya, 691.330 indican compraventa (en catalán y en castellano). Entre sus
campos están la dirección, la planta, la referencia catastral, los metros, el año y la
eficiencia.

- **No tienen precio**, y un certificado para vender no prueba que el piso se vendiera.
- Pueden ayudar a describir el piso, pero **no a validar una predicción de precio**.
- El modelo de la ATC prohíbe cruzarlos individuo a individuo con sus microdatos.
- Solo se han consultado la estructura y los recuentos. La licencia dice "See Terms of
  Use": antes de usarlos, revisar las condiciones y la protección de datos, porque
  incluyen direcciones y referencias catastrales.

## Orden propuesto

1. Preguntar a Jordi Jofre-Monseny si usaron este procedimiento (el estudio es
   **anterior o contemporáneo**: tiene datos de 2009-2017 y se publicó en 2020), si
   podían identificar las viviendas y qué tabla agregada sería viable.
2. Pedir a la ATC una tabla agregada pequeña (A), con la finalidad comercial clara.
3. Pedir información a Gesvalt y otros proveedores (C).
4. Plantear la investigación con una universidad (B) solo si encaja con sus objetivos.

Nada de esto se ha enviado ni solicitado.

## Lo que dice el estudio sobre sus datos (apartado 3.3, releído el 2026-11-29)

- **Ventas (ITP), 2009-2017:** de la "Catalan Tax Authority". Todas las de Barcelona,
  salvo las de 10 millones o más de valor declarado: precio, ubicación exacta, fecha,
  superficie, año de construcción y calidad (escala de 1 a 8).
- **Anuncios (Idealista), 2007-2017:** los activos cada diciembre, con precio o
  alquiler, ubicación exacta, superficie, plantas, habitaciones, ascensor, etc. Son
  precios de oferta. Los agradecimientos citan a la ATC y a Daniel del Pozo y David Rey.
- **Límites del ITP, según los autores:** puede pasar tiempo entre el acuerdo del
  precio y el pago del impuesto, y **hay fraude: se declara menos precio**. Afectaría
  también a nuestro modelo: hay que preguntar cómo lo trataron.
- **No consta en el artículo:** el trámite, las condiciones de uso, la persona de
  contacto en la ATC ni si se podía reconocer la misma vivienda en varias ventas. No
  se ha leído el material complementario.

## Respuesta a un autor del estudio de Airbnb (2026-11-30, borrador sin enviar)

Un autor ha contestado y pregunta por la consulta (no se ha indicado cuál). Texto ajustado a lo
que hay de verdad:

> ¡Sin problema, no es urgente! Te cuento: trabajo en desarrollo de software y estoy creando Value Map, un proyecto para ayudar a quien quiere comprar vivienda a comparar zonas y, si los datos lo permiten, estimar cómo podría cambiar el precio a unos años vista. Está en fase de prototipo y me gustaría que llegara a ser un producto comercial.
>
> De momento cubre Barcelona y Sabadell. Tengo precios medios de compraventa (por barrio en Barcelona y de toda la ciudad en Sabadell) y un mapa con datos de servicios y, en Barcelona, también de ruido, tráfico y seguridad. He probado dos modelos de predicción con precios medios, pero no han superado las pruebas con datos pasados, así que todavía no hago predicciones. Además, con medias no puedo comprobar si una estimación acierta con un piso concreto. Para eso necesitaría ventas piso a piso, sin datos personales.
>
> Por eso me interesó vuestro estudio sobre Airbnb en Barcelona. Vi que usasteis ventas de la Agència Tributària de Catalunya (2009-2017) y anuncios de Idealista. Sé que vuestras condiciones pueden no servir para un uso comercial, y no te pido los datos, solo orientación:
>
> 1. ¿Cómo solicitasteis los datos de la ATC? ¿Fue mediante un convenio o un procedimiento para investigación?
> 2. ¿Se podía saber, de forma anonimizada, si una misma vivienda se había vendido más de una vez?
> 3. ¿Sabes si hay alguna vía para un proyecto como el mío, por ejemplo con datos agregados o colaborando con una universidad?
>
> Cualquier pista me ayudaría mucho. ¡Muchas gracias por tu tiempo!

### Versión corta, a partir del texto del usuario (2026-11-30, sustituye a la anterior; sin enviar)

> ¡Sin problema! No es urgente. Estoy desarrollando una herramienta para ayudar a quien quiera comprar una vivienda. Todavía es un prototipo, aunque me gustaría que llegara a ser un producto comercial.
>
> De momento tengo precios medios de compraventa y un mapa con datos de servicios, ruido, tráfico y criminalidad, aunque estos últimos todavía no los he podido probar en el modelo de predicción. Los modelos que he desarrollado hasta ahora, con precios medios y otros datos, no han superado las pruebas, así que aún no puedo decir que predigan bien. Para comprobar si aciertan con un piso concreto necesitaría ventas "piso a piso", sin datos personales, claro.
>
> Vi en vuestro estudio que usasteis ventas de la Agència Tributària de Catalunya y anuncios de Idealista. ¿Qué trámite tuvisteis que hacer para conseguir los datos de ventas? ¿Y se podía saber, de forma anónima, si una misma vivienda se había vendido más de una vez? ¡Muchas gracias!

Los datos del mapa (ruido, servicios, criminalidad...) **no entraron en los modelos probados**:
no hay datos de suficientes años (ver `PROTOCOLO_PRUEBA.md`). No decir que el modelo se nutre de ellos.

## Qué ha contestado el autor (recibido el 2026-11-30; resumen, sin nombre ni texto literal)

- Los datos de la ATC y de Idealista son **confidenciales**. Firmaron acuerdos de
  confidencialidad y de **no cesión**: no pueden pasarlos, y no hay que pedírselos.
- Los pidieron por correo, con una explicación muy detallada y un **uso no comercial**.
- **ATC, hoy:** según el autor, solo contesta por el formulario de su web o por la web de
  transparencia de la Generalitat.
- **Idealista, hoy:** hay que hablar con Idealista Data, que comercializa los datos. El autor
  **cree** que ya solo da datos agregados (sin confirmar).
- **No ha contestado** si se podía reconocer la misma vivienda en varias ventas.

**Consecuencia:** su vía no sirve tal cual para un producto comercial. Para el producto, datos
agregados con permiso comercial por escrito. Los datos piso a piso, solo con una universidad
y para investigar, salvo permiso expreso. **No presentar el uso como no comercial para
conseguirlos.** Idealista da precios de **oferta**, no de venta: no sustituye a la ATC.

### Borrador para la ATC (sin enviar; por el formulario o el portal de transparencia)

> **Asunto:** Solicitud de datos agregados de compraventas de vivienda (Barcelona y Sabadell)
>
> Buenos días:
>
> Estoy desarrollando Value Map, un prototipo **con posible uso comercial** para ayudar a quien compra vivienda a comparar zonas. Solicito datos **agregados y anónimos** del ITP sobre compraventas de vivienda de segunda mano, en Excel o CSV, desde 2009 o el primer año disponible:
>
> 1. Por año y barrio de Barcelona y Sabadell (o la zona más pequeña posible): número de ventas y mediana y percentiles 25 y 75 del precio declarado por m².
> 2. Si se puede identificar la vivienda de forma interna: por ciudad y con 1, 3 y 5 años entre ventas, número de viviendas vendidas más de una vez y mediana y percentiles 25 y 75 de la variación del precio.
> 3. Lista de campos disponibles y criterios usados (por ejemplo, con las ventas parciales).
>
> No solicito datos personales ni de operaciones individuales. Si algún grupo es demasiado pequeño, se puede agrupar u omitir. Si no es posible prepararlo todo, agradecería la parte disponible; por ejemplo, **solo Sabadell por barrio y los últimos cinco años**.
>
> ¿Se pueden reutilizar estos datos en un producto comercial y para desarrollar y probar un modelo estadístico? ¿Con qué condiciones y cómo hay que citar la fuente? ¿Sigue vigente la Instrucció 1/2019 para este tipo de solicitudes?
>
> Muchas gracias.
>
> [Nombre y apellidos]
> [Documento de identidad y contacto, si el formulario los pide]

### Borrador para Idealista Data (sin enviar)

> **Asunto:** Consulta sobre datos de vivienda para un producto comercial
>
> Buenos días:
>
> Estoy desarrollando Value Map, un prototipo con posible uso comercial para comparar zonas al comprar vivienda en Barcelona y Sabadell. Me gustaría saber:
>
> 1. ¿Qué datos históricos ofrecéis, desde qué año y con qué detalle (barrio, zona o vivienda anónima)?
> 2. ¿Los precios son de oferta o de venta? ¿Cómo tratáis los anuncios repetidos?
> 3. ¿La licencia permite desarrollar y probar un modelo estadístico, usarlo en un producto comercial y mostrar sus resultados? ¿Qué ocurre cuando termina el contrato?
> 4. ¿Qué precio tiene y hay alguna muestra u opción para prototipos?
>
> Muchas gracias.
>
> [Nombre y apellidos]
> [Contacto]

## Datos piso a piso de precios PEDIDOS (2026-11-30)

Se ha encontrado [idealista18](https://github.com/paezha/idealista18) (ODbL): 61.486 registros de
anuncios de Barcelona en 2018. **No son ventas**, así que siguen haciendo falta los datos de la
ATC. Prueba y condiciones: `RESULTADOS_PISO.md`.
