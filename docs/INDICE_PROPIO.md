# Índice Value Map y comparador: qué usamos y de dónde sale

Fecha: 2026-11-29. Código: `web/src/comparador.js`. Precios: `scripts/t16_comparador.py`.

## ¿Hay un índice publicado que podamos copiar?

En lo que hemos buscado, **no hay ninguno que junte nuestras variables por barrio y
prediga precios futuros**. La búsqueda no es exhaustiva. Esto es lo que hay:

| Estudio | Qué hace | Qué usamos | Límites |
| --- | --- | --- | --- |
| [ICVU, DT INE 02/2022](https://www.ine.es/GS_FILES/DocTrabajo/art_doctr022022v2023.pdf) (autores del INE, el Ajuntament de Barcelona y el IERMB/UAB) | Índice de calidad de vida de **ciudades** | Pesos iguales, que el usuario puede cambiar | Los barrios son una posible ampliación. El resultado depende mucho de los pesos. Leído en parte. Nuestro índice no es el suyo |
| [Tesis de J. M. Raya Vílchez, UB](https://diposit.ub.edu/server/api/core/bitstreams/380e4e08-c01c-49fb-8265-4402af045d59/content), tablas 1.4 y 1.5 | Precio por m² en Barcelona según el piso (9.297 tasaciones de TINSA, 1998-2001) | Ajustes por tamaño, ascensor, planta, estado y antigüedad | Son tasaciones, no ventas, y antiguas. No predice. Leídas solo las páginas necesarias. **Ver "Derechos"** |
| [Buonanno, Montolio y Raya-Vílchez](https://ideas.repec.org/a/spr/empeco/v45y2013i1p305-321.html), Barcelona 2004-2006 | Seguridad percibida y valor de la vivienda por distrito | Nada en el cálculo | 1 desviación más de seguridad percibida: +0,57 %. Solo leído el resumen. No es nuestra tasa de incidentes |
| [Poulhès, París, CREST 2017-13](https://crest.science/RePEc/wpstorage/2017-13.pdf) | Precio según el piso y la zona | Nada en el cálculo | Ascensor +2 % y 1.ª planta +5 % frente a la baja; una desviación más de robos en casas, −0,3 %. Es París, y explica precios del momento |
| [De Nadai y Lepri, ocho ciudades italianas](https://arxiv.org/pdf/1808.02547) | Estima el precio **actual** con datos del barrio | Nada en el cálculo | Son precios de oferta. Leído en parte |

**Conclusión:** estos estudios relacionan seguridad, ruido o servicios con el precio de
un momento. Eso no demuestra que un barrio vaya a **subir** más. Por eso separamos tres cosas.

## 1. Índice Value Map (cómo encaja la zona)

- Seis factores: seguridad, ruido, accidentes de tráfico, servicios, convivencia
  (las notas del mapa) y precio de la zona.
- **Precio de la zona:** porcentaje de los demás barrios de Barcelona con dato que son
  más caros. 100 es el más barato. Los empates cuentan la mitad.
- Todos empiezan con peso 3, y el usuario elige de 0 a 5. Índice = media ponderada de
  los factores que tienen **los dos** barrios.
- Un barrio "encaja mejor" con 5 puntos o más de diferencia (con las notas redondeadas
  que se ven). Es un criterio nuestro, no estadístico.
- No se comparan notas de Barcelona con notas de Sabadell: cada una es relativa a su
  ciudad. En Sabadell solo hay servicios.
- **La subida pasada no entra.** En T13, guiarse por ella (método C, 3 años como máximo)
  ordenó bien el 39,5 % de las parejas de barrios a 1 año y el 36,9 % a 3 años: peor que
  el azar (50 %). Tampoco se usa al revés: se ha visto después de mirar los resultados.
- Es distinto de la nota total del mapa, que sigue con los pesos v1.
- **No se ha comprobado que anticipe las subidas de precio.**

## 2. Estimación según la media (no es el valor real del piso)

**El precio principal es el que piden.** La estimación va aparte y solo sirve para
compararlo. Antes se llamaba "Valor orientativo hoy" y parecía el precio actual del piso
(corregido el 2026-11-30).

**Si un precio es más de 1,5 veces el otro** (`DIFERENCIA_MAXIMA`, criterio nuestro, no
estadístico), la página pide revisar los datos, dice que no es señal de ganga ni, por sí
solo, de precio caro, y no muestra la proyección en euros. Ejemplo: Sabadell, 185 m² y
150.000 €; la estimación es de 440.000 €, con la media de toda la ciudad.

`m² × precio medio del barrio × ajustes`

- **Precio medio:** vivienda usada, por m² construido, de los Registradores (vía
  Generalitat), con 30 ventas o más. Ahora: julio de 2025 a junio de 2026. Lo tienen 65
  de los 73 barrios de Barcelona. En los otros 8 no se da valor.
- **Sabadell:** solo hay una media de la ciudad. Se puede elegir el barrio, pero el
  precio y su evolución son los mismos en todos. No se da un rango.
- **Ajustes:** cada efecto de la tesis se mide frente a la mezcla de pisos de su muestra
  de 2001. Ejemplo: con ascensor, +3 %; sin ascensor, −4 %. "No lo sé" no ajusta. La mezcla
  real de cada barrio hoy puede ser distinta.
- **Rango (cambiado el 2026-11-30 por decisión del usuario):** de −22 % a +29 % (−0,2426 y
  +0,2531 en logaritmo). Son los percentiles 10 y 90 de los errores de la fórmula D de T17.
  Con la fórmula del comparador y los precios de los Registradores de 2018, incluyó el
  **75,5 %** de los precios pedidos. **No decir «del 80 %».** No se ha comprobado con ventas ni
  con precios de hoy. El anterior, de la tesis (de −16 % a +19 %), incluyó el 59,4 %.
  Contiene información de idealista18 (ODbL), citada en la web. Ver `RESULTADOS_PISO.md`.

## 3. Evolución pasada (no es una predicción)

- Cambios reales en periodos de 1, 3 y 5 años entre 2013 y 2025: el peor, el central
  (mediana) y el mejor. Hacen falta 5 periodos. Los de 3 y 5 años se solapan.
- "Subió más casi siempre" = en el 80 % o más de los mismos periodos. Describe el pasado.
- Es el precio medio de lo vendido cada año. También cambia si cambia el tipo de pisos.
- La proyección aplica esos cambios al **precio que piden**, no a la estimación: si partiera
  de ella, sumaría la diferencia entre las dos como si fuera una ganancia. **Es un ejercicio,
  no una previsión.** El modelo de T13 no superó la prueba a 1 y 3 años, y a 5 años no
  hay evidencia suficiente.
- La serie empieza después de la gran caída. La página lo avisa con el dato de
  2007-2011 (−30 %, ver `RESULTADOS_V2.md`), que viene de otra fuente.
- Los importes no descuentan la inflación ni incluyen impuestos o gastos.

## Derechos (revisar antes de publicar o cobrar)

- **Tesis:** su aviso solo autoriza la difusión para usos privados de investigación y
  docencia, y prohíbe reproducirla con ánimo de lucro. No copiamos el texto, pero sí
  usamos algunas cifras citando al autor. **No hemos confirmado que eso se pueda hacer
  en un producto comercial:** hay que consultarlo o pedir permiso al autor. Si no se
  puede, se quitan los ajustes y el rango, y queda m² × precio medio.
- **Precios:** hay que citar la fuente y la fecha de actualización (ya salen en la
  página) y no desvirtuar los datos (ver T12).

## Qué lo mejoraría

Ventas piso a piso (Jordi o la ATC) para calcular ajustes y rangos actuales, y
comprobarlos con ventas que el modelo no haya visto.

## La tesis: título y fórmula (2026-11-29)

José María Raya Vílchez, *Ensayos sobre el mercado de la vivienda en España: precios
hedónicos y regímenes de tenencia*, Universitat de Barcelona (director: Jaume García Villar).
En la ficha interior, el título no lleva "en España".

- **Modelo elegido (modelo 4, tabla 1.5):**
  `ln(precio/m²) = 11,497 + zona + año − 5,024 · ln(S / (1 + S)) + 0,076 · ascensor + …`
  (planta, estado, edad, reforma, calefacción y exterior). S = m² construidos. Los precios
  están en pesetas. La parte del tamaño es la ecuación I.17 con θ = 1, comprobada en la imagen
  de la pág. 36 del PDF. Las constantes de zona y de año no nos sirven para hoy.
- **Volver a precio (I.24):** `E(p) = exp(X'β + σ²/2)`, con σ = 0,136 (un +0,9 %). No lo
  aplicamos: partimos de un precio medio actual y solo usamos diferencias. Es una
  aproximación nuestra.
- **Corregido:** el comparador usaba `5,024 / S`, una aproximación; ahora usa la fórmula
  exacta. Frente a un piso de 70 m², el ajuste cambia de +2,91 % a +2,86 % con 50 m², y de
  +30,1 % a +28,8 % con 15 m².
- **Calcula el valor de un momento (1998-2001), no una subida futura.**

## Qué no usamos de la tesis (revisado el 2026-11-29)

Leídos el índice, el modelo, los resultados y la prueba del capítulo I (págs. 31-50 del PDF) y
el modelo, los resultados y las conclusiones del capítulo II (72-88). Las tablas II.2 y II.5
no se leen bien en el PDF: lo que sigue sale del texto. Sin leer: los resultados de la demanda
(1.6), el capítulo III (desigualdad de precios) y la parte II (compra o alquiler, e impuestos).

**Del piso (tabla 1.5, modelo 4). Se pueden añadir:**

| Dato | Efecto en el precio por m² |
| --- | --- |
| Última reforma, frente a hace más de 20 años | 0-5 años +7,6 %; 6-10 años +6,1 %; 11-20 años +3,9 % |
| Calefacción | +2,3 % |
| Exterior, frente a interior | +1,9 % |

Nuestras consultas al Catastro no dan estos datos. Como los demás efectos, son de tasaciones
de 1998-2001, y habría que medirlos frente a la mezcla de la muestra (tabla 1.4).

**De la zona:**
- **89 zonas de precio** (a partir de 248): la localización explica el 35 % de las diferencias
  de precio en 2001. No usamos sus efectos: son antiguos y usamos los precios actuales.
- **Capítulo II (entorno):** el nivel de estudios, como indicador de la renta, explica más del
  80 % de las diferencias entre zonas. Con esa variable, metro, zonas verdes, inseguridad
  percibida y escuelas no son significativos. Sin ella ni la renta, explican poco más del 14 %
  y sus efectos cambian según el modelo. El autor apunta que usar datos por zona, y no por
  vivienda, puede ocultar sus efectos.
- **Inversión pública:** efecto pequeño y significativo en el modelo de niveles, pero no en
  los modelos de cambios.
- **Subida anterior:** en el modelo consistente del autor (variables instrumentales) no es
  significativa. Son solo cuatro años: es compatible con T13, pero no lo demuestra.

**Del método:**
- **Índice ajustado por calidad:** de 1998 a 2001, los precios subieron un 73 % sin ajustar y
  un 79 % comparando pisos parecidos. Nuestros precios medios no llevan este ajuste. Para
  hacerlo hacen falta ventas piso a piso.
- **Su prueba:** con 911 viviendas no usadas para calcular el modelo, el error medio fue del
  9,5 %. Son tasaciones de los mismos años: **no mide el acierto con ventas ni con precios
  futuros, ni el de nuestra fórmula**, que no es su modelo completo.

**Qué hacer:**
1. Resolver los derechos **antes** de depender más de la tesis. Después, añadir reforma,
   exterior y calefacción.
2. Los ingresos y el nivel de estudios de los vecinos no se han probado en T13 ni en T15 (la
   "renta" de esos scripts es el **alquiler**). Se pueden estudiar para el protocolo v3, con
   datos disponibles en cada fecha. Que expliquen el precio de un momento **no** significa que
   anticipen las subidas.
3. **No usarlos en el Índice Value Map:** puntuaría mejor una zona porque sus vecinos tienen
   más ingresos o estudios, y eso no mide su calidad.
