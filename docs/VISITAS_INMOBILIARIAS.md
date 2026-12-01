# Visitas a inmobiliarias: guía

Objetivo: **aprender si les sirve**, no vender. Para empezar, 5 visitas de unos 15 minutos.

## Antes de ir

- Probar el comparador con dos pisos de la zona. Si el barrio no tiene precio actual
  (8 de Barcelona), usar otro. En Sabadell el precio es la media de la ciudad.
- La web solo funciona en el ordenador del proyecto (`localhost:5173`): llevar el
  portátil con la web abierta y comprobarla antes. El mapa base y el buscador necesitan internet.
- Llevar un PDF de ejemplo de la zona.
- Los ajustes del comparador vienen de una tesis con permiso sin aclarar
  (`INDICE_PROPIO.md`, "Derechos"). **Consultarlo antes de usarlo en visitas comerciales.**
  Mientras tanto, enseñar el mapa y el PDF, que no usan esos ajustes.

## Cómo presentarlo

> "Estoy creando Value Map, una herramienta para que quien compra entienda mejor la zona
> y el precio. Es una demo y busco opiniones de profesionales. ¿Tienes 15 minutos?"

- **Se puede decir:** usa precios registrados y datos públicos; es orientativa; el
  modelo para predecir precios aún no ha pasado la prueba.
- **No decir:** que predice cuánto subirá un piso, que es una tasación, que acierta un
  X % ni que tenemos datos de agencias.

## Preguntas (primero su trabajo, después la demo)

1. ¿Cómo ponéis hoy el precio a un piso? ¿Qué herramientas usáis y cuánto cuestan?
2. ¿Qué preguntan los compradores sobre la zona que os cuesta responder?
3. Cuéntame la última vez que un comprador dudó entre dos zonas. ¿Qué pasó?
4. (Demo, sin explicar) ¿Qué entiendes aquí? ¿Qué harías ahora?
5. ¿Qué dato no te crees? ¿Qué falta?
6. ¿Se lo enseñarías a un cliente? ¿En qué momento? ¿Qué te frenaría?
7. Cuando un propietario pide un precio demasiado alto, ¿qué le enseñas? ¿Te serviría un informe
   con tu marca y los precios de venta registrados en el barrio? ¿Qué tendría que incluir?
8. ¿Lo probarías con 3 casos reales este mes? ¿Quién decide y cuánto pagáis por algo parecido?
9. Si les interesa: ¿podríais compartir ventas cerradas sin datos personales? ¿Qué
   necesitaríais para hacerlo (permiso de la central, contrato…)?

## Qué apuntar

Fecha, tipo de agencia (independiente o franquicia), problema principal, qué entendió sin
ayuda, dudas, herramientas y gasto actual, y **compromiso real**: probar 3 casos, otra
cita, presentarnos a quien decide o hablar de datos. No apuntar datos de sus clientes.

**"Qué interesante" no cuenta como interés.** Propuesta: seguir si al menos 2 de 5 se
comprometen a probarlo y 3 de 5 hablan del mismo problema. Si no, cambiar el enfoque antes
de programar más para agencias. Cinco visitas orientan, pero no demuestran que haya mercado.

## Si ofrecen datos de ventas

No recoger ficheros en la visita. Antes: un acuerdo por escrito sobre el uso (incluido
entrenar y comprobar el modelo, y el uso comercial), sin nombres ni contactos, y comprobar
que pueden cederlos. Lo útil: fecha, **precio final** (no el anunciado), barrio o zona,
m² y de qué tipo, planta, ascensor, estado, año, y precio y fecha del anuncio. Una dirección
exacta junto con el precio puede identificar a alguien. Una agencia solo ve sus propias
ventas: puede no representar a todo el barrio.

## Qué falta para interesar a una agencia (hipótesis, 2026-11-29)

**Hipótesis principal:** ayudar a **hablar del precio con el propietario** puede interesar
más que la nota de la zona. Una nota baja puede dificultar la venta, así que es probable
que la agencia no quiera enseñarla. Hay que preguntarlo, no darlo por hecho.

1. **Informe de precio del barrio con la marca de la agencia** (PDF, sin la tesis):
   €/m² registrado, número de ventas, periodo, evolución desde 2013, comparación con la
   ciudad, fuentes y límites. Hoy el PDF **no tiene precios**. En 8 barrios de Barcelona
   no hay precio actual, y Sabadell solo tiene la media de la ciudad. Es una referencia
   del barrio, no el valor de un piso concreto.
2. **Marca sin tocar código:** nombre, color, logo y contacto. Hoy se configuran a mano
   en un fichero, y sin clave sale la marca "Value Map".
3. **Web publicada** en una dirección propia, con método, privacidad, contacto y revisión
   legal. Antes, decidir el acceso a la API y cómo evitar abusos.
4. **Precios actualizados solos** (T12 y T16 en el job mensual) y con la fecha visible.
5. **Derechos:** aclarar los de la tesis (o quitar los ajustes del comparador) y revisar la
   licencia ODbL de idealista18, de donde sale el rango.
6. **Después de las visitas, si lo piden:** widget para su web, historial de informes,
   conexión con su programa de gestión o ventas propias de la agencia (con acuerdo).

**No ocultar datos negativos en un informe que se presente como completo.** El informe de
precio debe decir que solo trata de precios y no evalúa la calidad de la zona.
Los 49-149 €/mes del plan son una hipótesis sin validar.

## Estado del informe (2026-11-29)

**Hecha la primera versión del punto 1** (`#informe`), con la marca de ejemplo "Tu
inmobiliaria". No usa la tesis, así que en las visitas se pueden enseñar el informe, el
mapa y la ficha de zona, pero **no el comparador**. Antes de cada visita, abrir el informe del barrio de la
agencia, comprobar que tiene precio y fijarse en el número de ventas y en los años sin
datos. Siguen pendientes los puntos 2 a 5; la marca todavía se cambia en el código.
