# Estudios sobre predicción de precios: qué nos sirve (2026-11-29)

De los 6 de la tabla se han leído en el PDF el resumen y los apartados de datos,
método y resultados que interesan, no el estudio entero. No es una revisión
exhaustiva. **No se ha encontrado ninguno que pruebe a 3-5 años, por barrio y con
datos posteriores, frente a un cálculo sencillo.** Eso no demuestra que no exista.

| Estudio | Qué hace | Qué nos enseña |
| --- | --- | --- |
| [Banco de España, DT 2244](https://www.bde.es/f/webbde/SES/Secciones/Publicaciones/PublicacionesSeriadas/DocumentosTrabajo/22/Files/dt2244e.pdf) (2022) | España, 1987-2021. Estima rangos de subida o bajada hasta 2 años; evalúa con periodos posteriores (desde 2002) y compara los modelos a 1 año. Funciona mejor con subida reciente + sobrevaloración + confianza del consumidor; la sobrevaloración parece la clave | Estimar **rangos** y añadir sobrevaloración y economía. Es nacional, no por barrio. Evalúa la calibración de los rangos; en lo leído no hay una comparación del error con un cálculo sencillo |
| [Glaeser y Nathanson, NBER 21037](https://www.nber.org/system/files/working_papers/w21037/w21037.pdf) (2015) | Inercia a 1-2 años y después reversión (en su modelo empieza hacia los 3 años). Explica la dinámica de los precios; no es una prueba de predicción | Prolongar la subida puede fallar a 3-5 años: **tratar cada plazo por separado**. Encaja con T13, pero no demuestra la causa |
| [Airbnb en Barcelona, JUE 119](https://discovery.ucl.ac.uk/id/eprint/10172148/1/Airbnb_JUE_2020.pdf) (2020) | 221 zonas (AEB). Efecto estimado en el precio de venta: +4,6 % en la zona media y +17 % en el 10 % de zonas con más Airbnb. Es causal, no una predicción | Probar los pisos turísticos. **Usó todas las ventas de segunda mano de 2009-2017** (ITP, Agència Tributària de Catalunya): precio, ubicación, fecha, superficie, año de construcción y calidad. También anuncios cedidos por Idealista |
| [Índice hiperlocal de Seattle, arXiv 1505.01164](https://arxiv.org/pdf/1505.01164) (2015) | Agrupa zonas con evolución parecida. Error medio en ventas: 16,4 % frente a 17,3 % con Case-Shiller. Reparte las ventas al azar (75/25), no por fecha | **Compartir información entre barrios** puede reducir el ruido cuando hay pocas ventas. No demuestra que prediga el futuro |
| [Yelp y gentrificación, NBER 24952](https://www.nber.org/system/files/working_papers/w24952/w24952.pdf) (2018) | EE. UU. por código postal. Cada Starbucks nuevo se asocia a +0,5 % en los precios, y las aperturas suelen ir antes que las subidas; en el modelo del mismo año añade solo 0,002 de R². No es un efecto causal. Documento de trabajo; dos autores han sido consultores de empresas tecnológicas, entre ellas Yelp | Los comercios pueden ser una señal, pero débil. **Que algo esté relacionado no significa que prediga bien** |
| [Quejas 311, arXiv 1611.06660](https://arxiv.org/pdf/1611.06660) (2016) | Nueva York, Chicago y Boston. R² de hasta 0,79-0,90 para el precio relativo de 2015, pero **usa las quejas del propio 2015** y admite que repetir el precio relativo de 2014 daría mejor resultado | Ejemplo de lo que hay que evitar: un R² alto no basta. Las quejas (IRIS) se pueden probar, pero solo con datos anteriores |

**Leídos después, solo en los pasajes que interesan:**

- [Banco de España, DT 1941](https://www.bde.es/f/webbde/SES/Secciones/Publicaciones/PublicacionesSeriadas/DocumentosTrabajo/19/Fich/dt1941e.pdf)
  (50 provincias, 1985-2018). A largo plazo, los precios reales van ligados a la renta
  real por habitante, el paro y la densidad de población; la velocidad con que
  corrigen los desajustes cambia según la provincia. En 2007 estaban por encima de
  ese equilibrio en la mayoría. En lo leído no se ha visto una prueba con datos
  posteriores. **Qué nos enseña:** un desajuste puede tardar en corregirse, y no
  igual en todas partes.
- [arXiv 2103.10875](https://arxiv.org/pdf/2103.10875). Trata de calcular más rápido
  modelos multinivel. Sus datos inmobiliarios son **semisintéticos** (2007-2018, por
  código postal). La idea de unir precios locales e índices nacionales es útil, pero
  **no demuestra que acierte**.

## Datos revisados para la v2 (T14)

Descargados con `t14_datos_v2.py`; la URL, la licencia y el SHA-256 de cada fichero
están en `fuentes_v2.json`. Los de Open Data BCN indican CC BY 4.0.

| Dato | Años | ¿Se usa? Comentario |
| --- | --- | --- |
| Municipios catalanes (Registradores e Incasòl, Generalitat) | 2013-2025 | **Sí.** 207 con serie: 104 de desarrollo y 103 de reserva (cerrada) |
| Precio real de España (BIS) | 1971-2026 | **Sí**, para el ciclo. Falta revisar las condiciones de uso comercial |
| Confianza del consumidor (Eurostat) | 1986-2026 | **Sí**, para el ciclo. Son datos revisados. Falta confirmar las condiciones de uso |
| Viviendas por superficie y por año de construcción | 2009-2026 | **Sí**, en porcentajes. Desde 2018 llega por sección censal y cambian las etiquetas y el total. No se usa el crecimiento del número de viviendas |
| Población | 2009-2026 descargados (hay desde 1997) | **Sí.** Sin nacionalidad |
| Locales comerciales | 2014, 2016, 2019, 2022, 2024 | **Sí, con reservas:** la clasificación cambia (los "sin información" desaparecen en 2022). Solo se comparan barrios dentro del mismo censo |
| Precio de segunda mano 2007-2015 (`h2mave-anualt1b` y `habitatges-2na-ma`) | 2007-2011 y 2009-2015, por barrio y con huecos | **Solo para describir la caída.** El primero es un índice (2008 = 100); el segundo, precio de oferta. No se unen con los Registradores. Falta comprobar los derechos sobre los datos de origen |
| Superficie vendida (notarios) | 2012-2026 | **No.** Ya se usa la superficie media de los Registradores |
| Euríbor y paro | desde 2003 (muestra revisada) | **No** entran en el protocolo: pocas variables, fijadas antes. Además, la serie descargada empieza en 2003 |
| Precio/ingresos (OCDE) | – | **No disponible:** el servicio dio error 500 en los tres intentos |
| Pisos turísticos | una lista única sin fechas de alta ni baja | **No:** si faltan licencias ya cerradas, se vería el futuro |
| Tipo de propietario | 2018-2026 | **No:** serie corta |

**Resultado: V2 no pasa la prueba** (`RESULTADOS_V2.md`). Añadir las variables de los
grupos 2 y 3 casi no cambia el error en la prueba de Barcelona.

**Más municipios.** Los ficheros de la Generalitat traen otros municipios catalanes.
Sirven para aprender y probar en otros lugares, pero viven ciclos muy parecidos: **no
sustituyen a tener más años**.

**Lo más valioso: ventas piso a piso.** El estudio de Airbnb demuestra que esos datos
existen y que se han usado para investigar. No se ha encontrado un trámite para
pedirlos. Los datos tributarios están protegidos y no se sabe si se podrían usar en un
producto comercial. Vía propuesta: preguntar a la Agència Tributària y hablar con una
universidad, con un acuerdo escrito que aclare qué puede usar el producto.

## Cómo probarlo sin engañarnos

1. Los datos 2013-2025 de Barcelona **ya se han visto** en T13. Lo que salga con ellos
   al añadir variables será **exploratorio**: no basta para dar por bueno un modelo.
2. Escribir un protocolo v2 antes de mirar la relación de las variables con el precio:
   pocas variables, cada una con su motivo y añadidas por grupos (precio y vivienda;
   economía; turismo y comercio).
3. Usar solo lo publicado en cada fecha y mantener los cálculos sencillos, el control
   de ruido y los rangos.
4. Reservar sin mirar un grupo de municipios. Los precios de 2007-2015 (si sirven)
   serían una prueba aparte de una caída.
5. Congelar el modelo y guardar estimaciones con fecha. El año 2026 completo, aún sin
   publicar, solo da una **primera comprobación a 1 año**, y únicamente si la
   estimación usa datos hasta 2025 (los de 2026 ya publicados no pueden entrar, y
   parte de 2026 ya se ha visto). Las de 3 y 5 años necesitan ese tiempo. Una sola
   comprobación no basta: se mantiene el mínimo de 5 años de partida.

## Estudios sobre índices y valor actual (2026-11-29)

Los estudios que relacionan el barrio y el piso con el precio **del momento**, y lo que
usamos de ellos, están en `docs/INDICE_PROPIO.md`. Ninguno de los leídos predice subidas.

## Más estudios de predicción (segunda búsqueda, 2026-11-29)

Dos preguntas distintas: **cuánto vale hoy** y **cuánto cambiará**. Separar los datos al azar
solo prueba la primera. Tampoco en esta búsqueda se ha encontrado un estudio que pruebe a
3-5 años, por barrio y con datos posteriores, frente a un cálculo sencillo. No es exhaustiva.

### Cuánto cambiará

| Estudio | Qué hace y qué sale | Qué se ha leído |
| --- | --- | --- |
| [Kohlscheen, *Forecasting House Prices*, arXiv 2509.21460](https://arxiv.org/abs/2509.21460) (2025, v2 de 2026) | 13 **países**, a **1 año**. Calcula con 1988-2014 y prueba con **2015-2019**. El random forest reduce el error típico (RMSE) un 50,3 % frente al modelo que solo usa la subida anterior (AR(1)) y un 44,0 % frente a una regresión con las mismas 10 variables. Pesan más la subida reciente, precio/alquiler y el crédito. Años de prueba en los que no hay una gran caída internacional como la de 2008 (observación nuestra) | Pasajes del PDF, incluida la prueba. No se ha comprobado si sus datos se conocían ya en cada fecha |
| [Rapach y Strauss](https://econpapers.repec.org/RePEc:eee:intfor:v:25:y:2009:i:2:p:351-372) (2009) | **Estados** de EE. UU., 1995-2006. Los modelos suelen funcionar en varios estados del interior y mal en un grupo, sobre todo de la costa, con fuertes subidas | Solo el resumen; plazo sin comprobar |
| [Bork y Møller](https://ideas.repec.org/a/eee/intfor/v31y2015i1p63-78.html) (2015) | 50 estados. Dejan que el modelo y sus coeficientes cambien con el tiempo. Dicen que mejora bastante la predicción | Solo el resumen; sin cifras, plazo ni comparación |
| [Case y Shiller, NBER 3368](https://www.nber.org/papers/w3368) (1990) | Atlanta, Chicago, Dallas y San Francisco. La subida de un año tiende a seguir el siguiente. También ayudan coste de construcción/precio, renta y población. El periodo acaba en 1986 o 1987, según el resumen | Solo los resúmenes; no mencionan una prueba con datos posteriores |
| [Fráncfort, dos etapas](https://doi.org/10.3390/realestate3030008) | Índice de una **ciudad**. Menos error cuadrático que suponer que no hay cambios, solo en 2017-2018 | Solo el resultado del buscador (la web dio 403) |

### Cuánto vale hoy o cuánto se pide hoy

| Estudio | Qué hace y qué sale | Qué se ha leído |
| --- | --- | --- |
| [Baldominos y otros, arXiv 1809.04933](https://arxiv.org/pdf/1809.04933v1.pdf) (2018) | Barrio de Salamanca (Madrid), anuncios de Idealista de más de 1 M€, 2.º semestre de 2017. Mejor error absoluto mediano: 94.850 € (5,71 %); mejor error medio: 338.715 € (16,80 %). Son modelos distintos. Datos mezclados al azar y validación en 5 partes | Pasajes del PDF. Son **precios pedidos**, no ventas |
| [Azqueta-Gavaldón y otros, arXiv 2008.02629](https://arxiv.org/pdf/2008.02629) (2020) | Madrid, 8.121 anuncios de Idealista. Estima **alquileres** (70 % / 30 % al azar) y compara precios de venta y alquiler actuales. No prueba la revalorización. Versión preliminar | Pasajes del PDF |
| [Rico-Juan y Taltavull, Alicante](https://rua.ua.es/dspace/handle/10045/111958) (2021) | Compara aprendizaje automático con modelos hedónicos. El buscador menciona un error menor del 2 %, **sin comprobar**: no citarlo | Solo resultados del buscador |

**Caso real: Zillow Offers (2021).** [Cerró](https://www.inman.com/2021/11/04/zillow-offers-collapse-is-proof-of-the-zestimates-inaccuracy/)
su negocio de compra de casas. Su director dijo que no podían predecir los precios futuros con la
precisión necesaria (prensa, por el buscador). No es un estudio ni demuestra que sea imposible.

Baldominos y Azqueta-Gavaldón usan anuncios de Idealista. Que lo hicieran ellos **no nos da
permiso** (ver `IMPORTAR_ANUNCIOS.md`).

### Qué probar en la v3
1. **Nivel ciudad o país, a 1 año:** subida reciente, precio/alquiler, crédito, tipos, PIB y
   población. Probar un random forest además de un modelo sencillo, con pocas variables.
2. **Después, la diferencia de cada barrio con su ciudad.** Que el modelo de país acierte más
   no significa que lo haga el de barrio. La inercia ayuda entre países y en las ciudades de
   Case y Shiller, pero en T13 la de barrio ordenó peor que el azar (39,5 % a 1 año).
3. **Comparar siempre con un cálculo sencillo, con fechas posteriores y con los datos ya
   publicados en cada fecha.** Cada plazo, por separado. Los datos ya vistos solo sirven para
   explorar, y la reserva sigue cerrada.
