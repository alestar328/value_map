# Lima: posibles datos desde 1990

Fecha: 2026-11-29. **No hay datos recibidos ni acuerdo.** El usuario ha hablado con un amigo
en Perú sobre el registro de inmuebles de Lima, y es posible que haya datos de algunos
barrios desde 1990. Falta saber quién los tiene, qué contienen y si se pueden usar.

## Para qué servirían

- Probar el **método** con muchos más años, con subidas y bajadas si la serie las recoge,
  y medir mejor los plazos de 3 y 5 años. Barcelona solo tiene precios de 2013 a 2025.
- Si hay **ventas repetidas del mismo inmueble**, medir cuánto cambió su precio entre
  ventas. Hay que separar las reformas, ampliaciones, herencias y ventas parciales.
- Si funciona, Lima podría ser otro mercado.

**No servirían para** predecir Barcelona ni Sabadell con números de Lima. Son mercados,
monedas y leyes distintos: cada ciudad necesita su propia prueba. Tampoco sustituyen las
ventas de aquí. Las notas de calidad de zona no existen para Lima.

## Qué se sabe (solo extractos del buscador)

Las páginas de SUNARP y del BCRP bloquearon la lectura automática (403/418, sin
reintentos), y el enlace al conjunto de datos llevó al catálogo general. Hay que abrirlas a mano.

- [Datos abiertos de SUNARP](https://www.datosabiertos.gob.pe/dataset/sunarp-1-registro-de-propiedad-inmueble):
  incluye "1.5 Compra Venta Predial SID". **No se sabe** si son recuentos o ventas una a
  una, ni si tiene precio, m², distrito, años o licencia.
- [Consulta gratuita de SUNARP](https://www.gob.pe/institucion/sunarp/noticias/1322908-sunarp-permite-acceso-gratis-a-31-millones-de-partidas-registrales-para-conocer-situacion-de-predios-y-vehiculos-que-se-venden):
  31 millones de partidas, con DNI, 30 minutos y sin imprimir. **No sirve para descargar
  datos en masa y no se debe automatizar.** Que se pueda consultar no significa que se
  pueda reutilizar.
- [Precios del BCRP](https://estadisticas.bcrp.gob.pe/estadisticas/series/quarterly/mercado-inmobiliario):
  serie general de 1998-2018 (PD04743PQ, descontinuada) y actual de 2013-2026 (PD37944PQ),
  además de series por distrito. Según fuentes secundarias, son **precios de oferta** de 12
  distritos, no ventas. Pueden dar contexto; no se unen sin revisar el método. Falta
  comprobar sus condiciones de uso.
- [Estudio del BCRP de 2018](https://www.bcrp.gob.pe/docs/Publicaciones/Documentos-de-Trabajo/2018/documento-de-trabajo-006-2018.pdf):
  índice de precios según las características de los pisos. Sin leer.
- **Protección de datos:** Ley 29733 y su
  [reglamento, DS 016-2024-JUS](https://www.gob.pe/institucion/minjus/noticias/1067368-ejecutivo-aprueba-nuevo-reglamento-de-la-ley-de-proteccion-de-datos-personales),
  en vigor desde el 30-03-2025. No se ha confirmado qué exigen para datos del registro ni
  para traerlos a España. Si se tratan datos personales desde aquí, hay que revisar también el RGPD.

## Regla básica

**Solo por una vía oficial o con autorización escrita de quien tenga derecho a cederlos.**
Si el amigo trabaja en el registro o tiene acceso por su trabajo, no debe sacar ni enviar
nada por su cuenta: puede perjudicarle, y el proyecto no podría usarlo. No aceptar nombres,
DNI, números de partida ni copias de documentos, **tampoco como muestra**. Una dirección
exacta con precio y fecha también puede identificar a alguien.

## Qué preguntar primero (sin pedir ficheros)

1. ¿Quién es el responsable de los datos y cómo se piden oficialmente?
2. ¿Es una fila por venta o son totales? ¿Todas las ventas o una muestra?
3. ¿Qué barrios o **distritos** y qué años? ¿Hay huecos o cambios de método?
4. ¿Tienen el **precio de venta** o solo la inscripción? ¿En qué moneda y con qué fecha
   (contrato o inscripción)?
5. ¿Tienen m² (de terreno o construidos), tipo de inmueble, planta, año o estado?
6. ¿Se puede seguir el mismo inmueble con un código anónimo creado por el responsable,
   que no permita volver a la partida?
7. ¿Se pueden usar en un producto **comercial**, para entrenar un modelo, y traer a España?
8. ¿Cuánto cuesta, cada cuánto se actualiza y qué hay que citar?

Si las respuestas encajan, el siguiente paso es ver **solo la lista de columnas** y el
número de ventas por zona y año. La muestra se pide después, con la autorización.

## Cuidado al analizarlos

- **Moneda:** Perú cambió de moneda en 1991 (del inti al nuevo sol) y venía de una
  hiperinflación. Puede haber precios en intis, soles y dólares. Nunca mezclarlos sin
  convertirlos con la fecha correcta y corregir la inflación. Quizá convenga empezar
  después de los primeros años: decidirlo antes de ver resultados.
- Comprobar si los precios declarados son reales, y quitar herencias, donaciones, ventas
  parciales y precios simbólicos con reglas fijadas de antemano.
- Hay que distinguir distrito, urbanización y barrio; los límites pueden haber cambiado.
- **Antes de abrir los precios, escribir el protocolo:** plazos, comparación con cálculos
  sencillos, criterios y años finales reservados. La reserva de municipios catalanes
  sigue cerrada y no tiene relación con esto.

## Solicitud oficial (2026-11-30)

Borrador para la SUNARP, consulta sobre el uso comercial y pasos: `SOLICITUD_SUNARP.md`. Sin
enviar. Pide datos **por distrito y año**, no ventas una a una. Servirían para probar la
evolución por distrito, pero no para seguir el mismo inmueble ni calcular el valor de un piso.
