# Protocolo del modelo v2 (T14-T15)

Escrito el 2026-11-29, **antes de cruzar las variables nuevas con los precios**. Los
cambios posteriores se anotan al final, con fecha y motivo. Parte de `ESTUDIOS.md`.

**Lo que ya se conoce:** los resultados de T13, los precios de Barcelona (ciudad y
barrios) y la serie de Sabadell, 2013-2025. Por eso **Barcelona solo sirve para
explorar**. De los demás municipios catalanes solo se ha mirado la estructura de los
ficheros (y las primeras filas de alguno al buscar el formato), no sus series. Viven
el mismo ciclo que Barcelona: sirven para comprobar si el método funciona en otros
sitios, **no en otras épocas**. La otra época la aporta la serie de España.

## Qué cambia respecto a la v1 y por qué

| Cambio | Origen |
| --- | --- |
| **Ciclo (N):** modelo de rangos para España con serie larga, que incluye 2008 | Banco de España, DT 2244 |
| **Inercia y reversión (L):** coeficientes publicados, sin ajustar nada | Glaeser y Nathanson, tabla 2 |
| **Precio de partida suavizado** con las ventas de 3 años, para quitar el rebote de T13 | Idea de compartir información (Seattle), simplificada; no es su modelo |
| **Precio frente a alquiler** con importes medios, y cambio de tamaño de los pisos vendidos | Sobrevaloración; efecto de composición |
| **Más sitios para aprender:** municipios catalanes | Más casos, mismo ciclo |
| **Todo relativo a la media de cada año**, sin término fijo, y coeficientes encogidos | Evitar que el modelo aprenda "todo sube" |

## Parte 1: ciclo de España (N)

- Precio real trimestral del BIS (`Q.ES.R.628`, 1971-2026) y confianza del
  consumidor de Eurostat (desde 1986, media del trimestre).
- Variables en el trimestre *q*: subida real de los 4 últimos trimestres; desviación
  del precio real respecto a su media de los últimos 40 trimestres (incluido *q*), en
  logaritmos; y confianza. **La desviación es una aproximación propia:** el Banco de
  España usa ingresos, tipos hipotecarios y efectos fiscales.
- Regresión por cuantiles (10, 50 y 90 %) para 4, 12 y 20 trimestres. No se eligen
  variables. Mínimo 40 trimestres para aprender, y solo pares con resultado ya
  conocido en *q*. Si los cuantiles se cruzan, se ordenan.
- Comparación: sin cambio real; ritmo de los 3 últimos años; y media histórica de las
  subidas a ese plazo conocidas en *q*. Error: diferencia absoluta media en puntos de
  subida real (logaritmos × 100).

Se da por buena en un plazo si: (a) hay al menos **5 periodos sin solaparse**; (b) su
error es **un 10 % menor** que el de la mejor comparación; (c) gana a esa comparación
en al menos **2 de 3 tramos** iguales de fechas; y (d) el rango del 80 % acierta
entre el **70 % y el 90 %**. Se usan datos revisados, no los publicados en cada fecha.
**A 5 años habrá unos 4 periodos sin solaparse: no puede darse por buena.**

## Parte 2: modelo local

**Zonas.** (1) 73 barrios de Barcelona (exploratorio). (2) Municipios con serie en los
ficheros y código INE reconocido, sin Barcelona ni Sabadell. Con el SHA-256 del código
INE: primer byte par = **desarrollo**; impar = **reserva**. Mínimo 30 ventas en *t* y
en *t + h*, como en T13.

**Referencia.** Barcelona: precio oficial de la ciudad. Municipios: cadena de subidas
anuales de los de desarrollo con precio en ambos años, ponderada por el menor número
de ventas de los dos.

**Precio de partida suavizado.** Logaritmo del precio relativo a la referencia en *t*,
*t − 1* y *t − 2*, con pesos 1, 0,5 y 0,25 multiplicados por las ventas.

| Método | Estimación |
| --- | --- |
| A / B | Los de T13: sin cambio / ritmo de 3 años de la referencia |
| As | Precio suavizado, sin cambio |
| Ls | Suavizado + inercia y reversión: 2 % anual + Σρₖ · (última subida anual − 2 %), con ρ = 0,67, 0,26, −0,10, −0,26 y −0,28 para los años 1 a 5 (en logaritmos) |
| Ns | Suavizado + mediana de N + 2 % anual de inflación supuesta |
| **V2 (candidato)** | Ns + ajuste por zona (grupo 1) |
| V2+G2 | V2 + grupo 2 (solo Barcelona) |
| V2+G2+G3 | V2+G2 + grupo 3 (solo Barcelona) |

El 2 % es el objetivo de inflación del BCE, no un valor ajustado. Los ρ son de EE. UU.

- **Grupo 1:** precio relativo suavizado; su cambio anual en hasta 3 años; ventas
  frente a su media hasta *t*; alquiler anual medio / precio medio de venta; y
  superficie media vendida frente a su media hasta *t* (logaritmos, salvo el cambio
  anual, que ya lo es).
- **Grupo 2:** % de viviendas de hasta 60 m², % construidas desde 2001 (sobre las de
  año conocido) y crecimiento anual de la población en 3 años. No se usa el
  crecimiento del número de viviendas: hay saltos de método en el Catastro.
- **Grupo 3:** % de locales vacíos del último censo de un año **anterior** a *t*
  (2014, 2016, 2019, 2022 y 2024).
- **Ajuste:** regresión ridge sin término fijo. Variables y objetivo se restan de su
  media en cada año de partida; las variables se tipifican con el entrenamiento y lo
  que falta queda en la media del año. Penalización = número de filas (con una sola
  variable, reduce su coeficiente a la mitad). Solo pares (*s*, *s + h*) con
  *s + h ≤ t* y *s ≥ 2014*. El objetivo es la subida desde el precio suavizado menos
  la de la referencia.
- **Datos excluidos:** pisos turísticos (una lista única sin fechas de alta ni baja:
  si faltan las licencias que ya no existen, se vería el futuro); ruido, servicios e
  incidentes (T13); renta y nacionalidad; y los precios de 2007-2015, que solo se
  usan para describir la caída, porque sus fuentes no son comparables.

**Medidas.** Las de T13: error medio, parejas y cobertura del 80 % con errores
anteriores ya conocidos. Todos los métodos de un panel usan los mismos años y zonas.

**Se da por bueno V2 en un plazo** si, a la vez, en desarrollo:

1. hay al menos **5 años de partida**;
2. su error es **un 10 % menor** que el del mejor entre A, B y As;
3. acierta de media **al menos el 60 %** de las parejas, más del 50 % en dos tercios
   de los años y **al menos 5 puntos más que As** (As solo acierta por el rebote);
4. la cobertura está entre **el 70 % y el 90 %**.

**A 5 años solo hay 2 años de partida (2019 y 2020): no puede darse por bueno.**

## La reserva

Solo se abre en los plazos en que V2 cumpla los 4 criterios en desarrollo, y **una
sola vez**. El ajuste se aprende solo con desarrollo. Si ahí también cumple los
criterios 2, 3 y 4, se dirá "funciona en municipios no vistos, en el mismo ciclo". Si
no, se publica el fallo. **Si no pasa desarrollo, la reserva sigue cerrada.** El
programa no calcula resultados de la reserva salvo que se pida.

Ls, Ns, V2+G2 y V2+G2+G3 son secundarios: si alguno gana, es una hipótesis para la v3.
No se cambia de candidato tras ver los resultados. Barcelona no confirma nada, salga
como salga: pasar a producto exige además comprobarlo con datos futuros.

## Cambios

- **2026-11-29, antes de ejecutar nada:** en el grupo 3, "% de locales vacíos" pasa a
  ser "**% de locales sin actividad conocida**" (vacíos, sin información o en reforma:
  todo lo que no sea comercio, servicios u otra actividad). Al mirar solo las
  etiquetas se vio que los censos no clasifican igual los locales vacíos: en 2016 y
  2019 hay miles "sin información" y en 2022 ese grupo no existe. Sigue siendo una
  serie poco comparable; por eso solo se comparan barrios dentro del mismo censo.
- **2026-11-29, antes de ejecutar nada (recuento):** en la serie de España a 5 años
  salen 5 periodos sin solaparse (2001-T2 → 2026-T2), no unos 4. **Se mantiene lo
  escrito, que es más exigente: a 5 años no puede darse por buena.**
- **2026-11-29, antes de ejecutar nada (detalles sin concretar; los criterios no
  cambian):** (1) en Ls, la subida prevista para el año *k* es 2 % + ρₖ · (última
  subida anual de la referencia − 2 %), y se suman los años 1 a *h*. (2) N parte del
  4.º trimestre de *t*; su desviación es ln(precio / media de 40 trimestres). (3) El
  cambio del precio suavizado usa la misma ventana en todas las zonas:
  mín(3, *t* − 2013) años. (4) Al estimar, las variables se centran con las zonas de
  aprendizaje válidas en *t*, sin mirar *t + h*. Si se abre la reserva, también se
  centran con desarrollo, y los rangos salen de los errores de desarrollo. (5) La
  media histórica de la parte 1 usa la serie desde 1971.
