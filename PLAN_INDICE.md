# Índice de Riesgo y Calidad Urbana — Plan MVP Sabadell + Barcelona

Nov 26, 2026 · @Imperator Alejandro Victorious

## Resumen

El MVP es un mapa con una puntuación de 0 a 100 por zona de Sabadell y Barcelona, que combina seguridad, ruido, tráfico y entorno con datos abiertos. Se valida vendiéndolo a 3–5 inmobiliarias y a 1 empresa de alarmas en unos 90 días.

- **Qué es**: un índice de calidad y riesgo urbano por zona (no por portal), con una ficha descargable por dirección.
- **Propuesta de valor**: responde a "¿cómo es vivir aquí?" con datos, antes de comprar, alquilar o abrir un local. Hoy esto se sabe solo de oídas.
- **Alcance del MVP**: Sabadell entero (≈ 220.000 habitantes) y Barcelona por barrios (73 barrios oficiales).
- **Fuera del MVP**: la predicción de revalorización y los mercados de apuestas. Necesitan antes 2–3 años de histórico del índice.
- **Limitación principal**: no hay datos públicos de delitos a nivel de calle en España. La criminalidad oficial llega por municipio (Interior, Mossos) o por distrito (encuesta de Barcelona). El índice tiene que decirlo con claridad en lugar de aparentar más precisión.

## Indicadores y fórmula del índice

El índice suma seis bloques, cada uno pasado a percentil (0–100) dentro de su ciudad. Las ocupaciones arrancan como capa experimental fuera de la nota, hasta tener datos fiables.

| Bloque | Peso | Qué mide | Señales en el MVP | Fiabilidad |
| --- | --- | --- | --- | --- |
| Seguridad | 30 % | Delitos y percepción de inseguridad | Tendencia municipal (Interior, Mossos), incidentes de la Guardia Urbana y encuesta de victimización (BCN), noticias geolocalizadas (como máximo un 20 % del bloque) | Media: falta detalle por calle |
| Ruido | 20 % | Exposición sonora de día y de noche | Mapas estratégicos de ruido (Lden, Ln) por tramo de calle o fachada | Alta |
| Tráfico y siniestralidad | 15 % | Peligro vial e intensidad de tráfico | Accidentes geolocalizados (BCN), intensidad de tráfico | Alta en BCN, media en Sabadell |
| Transporte y servicios | 15 % | Acceso a la vida diaria | Paradas de metro, FGC, Rodalies y bus; colegios, centros de salud, supermercados (OpenStreetMap) | Alta |
| Entorno y civismo | 10 % | Limpieza, incidencias vecinales, zonas verdes | Quejas e incidencias municipales (IRIS en BCN), parques | Media |
| Dinámica del barrio | 10 % | Si la zona sube o baja | Aperturas y cierres de comercios, licencias de obra, variación del precio de alquiler | Media; base para la futura predicción |
| Ocupaciones (experimental) | 0 % | Presión de okupación | Noticias agregadas por barrio; se muestra como capa aparte con advertencia | Baja |

Fórmula de la zona *z*, donde *P* es el percentil del bloque dentro de su ciudad y *w* su peso:

```latex
I_z = \sum_{b} w_b \cdot P_b(z), \qquad \sum_b w_b = 1
```

- **Percentiles por ciudad**: Barcelona y Sabadell no se comparan directamente en el MVP, porque sus fuentes difieren. Un 70 en Sabadell significa "mejor que el 70 % de Sabadell".
- **Pesos ajustables**: cada cliente puede usar los suyos. A una aseguradora le pesa más la seguridad; a una familia, los colegios y el ruido.
- **Siempre con confianza**: cada nota se muestra con un nivel de confianza (alta, media o baja) según las fuentes que haya en esa zona.

## Fuentes de datos por ciudad

Barcelona tiene datos abiertos detallados y con licencia CC BY 4.0. En Sabadell habrá que pedir parte de los datos al Ayuntamiento, empezando por la geometría del mapa de ruido.

| Fuente | Ciudad | Bloque | Granularidad | Frecuencia | Licencia |
| --- | --- | --- | --- | --- | --- |
| [Balance de Criminalidad (Interior)](https://estadisticasdecriminalidad.ses.mir.es/publico/portalestadistico/dam/jcr:523dada1-a242-4222-af4c-834196a627be/Balance%20de%20Criminalidad%20Primer%20Trimestre%202026.pdf) | Ambas | Seguridad | Municipio (más de 20.000 hab.) | Trimestral | Datos públicos |
| [Fets penals, Mossos d'Esquadra](https://idescat.cat/paae/2024/041002) | Ambas | Seguridad | Municipio o área básica policial | Anual o mensual | Datos abiertos Generalitat |
| [Encuesta de Victimización (EVB)](https://ajuntament.barcelona.cat/seguretatiprevencio/sites/default/files/2025-01/24_660_Victimitzacio_inf_BCN.pdf) | BCN | Seguridad (percepción) | Distrito (4.000 entrevistas al año) | Anual | Público |
| [Incidentes gestionados por la Guardia Urbana](https://opendata-ajuntament.barcelona.cat/data/dataset/incidents-gestionats-gub) | BCN | Seguridad, civismo | Por verificar (barrio o coordenadas) | Anual | CC BY 4.0 |
| [Accidentes gestionados por la Guardia Urbana](https://datos.gob.es/ca/catalogo/l01080193-accidentes-gestionados-por-la-guardia-urbana-en-la-ciudad-de-barcelona) | BCN | Tráfico | Punto (coordenadas) | Anual | CC BY 4.0 |
| [Mapa estratégico de ruido por tramo de calle](https://opendata-ajuntament.barcelona.cat/data/en/dataset/tramer-mapa-estrategic-soroll) | BCN | Ruido | Tramo de calle y fachada | Cada 5 años (último 2022) | CC BY 4.0 |
| [Mapa estratégico de ruido, Vallès Occidental I](https://accioclimatica.bibliotecadigital.gencat.cat/handle/20.500.14343/291) | Sabadell | Ruido | Mapa (fase IV, 2023); formato vectorial por confirmar | Cada 5 años | Generalitat |
| [OpenDataSBD](http://opendata.sabadell.cat) | Sabadell | Tráfico, civismo, equipamientos | Variable | Variable | Por verificar dataset a dataset |
| [OpenStreetMap](https://www.openstreetmap.org) | Ambas | Transporte y servicios | Punto | Continua | ODbL (con atribución) |
| Prensa local (RSS de medios) | Ambas | Seguridad, ocupaciones | Calle o barrio, geocodificado | Diaria | Guardar solo titular, enlace, fecha y lugar; nunca el texto |

Preguntas abiertas:

- ¿El dataset de incidentes de la Guardia Urbana trae coordenadas o solo barrio? Decide si Barcelona tiene seguridad por zona o solo por distrito.
- ¿Publica la Policía Local de Sabadell datos por barrio? Se puede pedir por la Ley de Transparencia (plazo legal de 1 mes).
- ¿Facilita la Generalitat el mapa de ruido de Sabadell en formato SHP o GeoPackage?

## Unidad geográfica y riesgos legales

La unidad del MVP es una cuadrícula hexagonal H3 de resolución 9 (hexágonos de unos 0,1 km², unos 175 m de lado), agregada a barrio para mostrarla. Nunca se pinta un portal ni una vivienda concreta.

- **Por qué H3**: cada fuente llega a una escala distinta (punto, tramo, barrio, municipio). Una cuadrícula fija permite cruzarlas y comparar en el tiempo, aunque cambien los límites de los barrios.
- **Mínimo estadístico**: si un hexágono tiene menos de 5 sucesos en el periodo, se fusiona con sus vecinos o se muestra la nota del barrio.

| Riesgo | Por qué importa | Mitigación en el MVP |
| --- | --- | --- |
| RGPD | Un suceso geolocalizado en un portal puede identificar a una víctima o a un vecino | Solo datos agregados; nada de nombres ni direcciones exactas; anonimizar antes de guardar |
| Daño a terceros | Marcar una finca como "okupada" o "peligrosa" puede devaluarla y dar pie a una reclamación (art. 1902 del Código Civil) o a un caso de honor | Sin capas por edificio; ocupaciones solo por barrio y en modo experimental |
| Estigmatización | Un barrio humilde con mala nota puede leerse como discriminatorio | No usar renta, nacionalidad ni origen en la nota; publicar la metodología |
| Sesgo de las noticias | La prensa cubre lo llamativo, no lo frecuente | Noticias como máximo un 20 % del bloque de seguridad; filtrar duplicados |
| Derechos de autor de la prensa | Copiar artículos infringe la propiedad intelectual | Guardar solo metadatos (titular, enlace, fecha, lugar) |
| Licencias de datos | CC BY 4.0 y ODbL exigen atribución; ODbL exige compartir las bases derivadas | Pie de atribución en el mapa y en cada informe; separar la capa OSM |

Antes de vender a aseguradoras o bancos conviene una revisión legal breve. Con tus estudios de Derecho en la UOC puedes preparar el borrador tú mismo.

## Arquitectura técnica

Todo corre sobre el stack que ya usas: scripts en Python o Node para la ETL, Supabase con PostGIS para guardar y React con MapLibre para el mapa.

&#91;embedded content: arquitectura del MVP · 4 etapas, 3 salidas\]

Cada fuente tiene su script independiente. Si una falla, el índice se calcula con las demás y baja la confianza de las zonas afectadas.

## Clientes, modelo de negocio y precios

El primer ingreso vendrá de inmobiliarias locales (suscripción) y de una empresa de alarmas (pago por lead). Todos los precios son hipótesis a validar en las primeras 10 conversaciones.

| Cliente | Qué compra | Modelo | Precio hipótesis | Prioridad |
| --- | --- | --- | --- | --- |
| Inmobiliarias de Sabadell y BCN | Ficha de zona con su marca para cada inmueble, y widget para su web | Suscripción mensual | 49–149 €/mes por oficina | 1 |
| Empresas de alarmas e instaladores | Leads de usuarios que consultan zonas con riesgo de robo alto y piden información | Pago por lead cualificado | A negociar según su coste por lead actual | 1 |
| Compradores e inquilinos | Informe PDF de una dirección (zona, ruido, servicios, tendencia) | Pago único | 9,90–19,90 € por informe | 2 |
| Comercios y franquicias | Comparativa de 3–5 ubicaciones para abrir local | Informe a medida | 150–500 € por estudio | 2 |
| Aseguradoras de hogar | Datos por hexágono vía API para tarificar | Licencia anual | Cuatro o cinco cifras al año; requiere histórico | 3 |
| Bancos, tasadoras y fondos | Histórico del índice y de la dinámica de barrio | Licencia de datos | Requiere 2–3 años de serie | 3 |

- **Gratis para el público**: el mapa por barrio, para atraer tráfico, posicionarse en Google y generar leads para las alarmas. La ficha detallada y la API son de pago.
- **Objetivo a 6 meses**: 10 inmobiliarias de pago y 1 acuerdo de leads. Con 10 oficinas a 99 € serían unos 1.000 €/mes recurrentes, más los leads y los informes sueltos.
- **Sinergia con lo que ya tienes**: el mapa por barrios de Sabadell pone la base, appscomocancha.com da la marca comercial y los contactos con comercios ayudan a vender.

## Roadmap y métricas de validación

El gate clave está en la semana 13: si no hay 3 clientes de pago, se replantea el producto antes de invertir en más ciudades.

&#91;embedded content: roadmap · 4 fases, 3 puertas de decisión\]

Métricas que seguir desde la fase 1:

- **Uso**: fichas generadas por agencia y semana; visitas al mapa público.
- **Calidad**: en cuántas de 20 zonas que conoces bien coincide la nota con la realidad (objetivo: al menos 16).
- **Conversión**: porcentaje de agencias que pasan de la prueba gratis al pago; leads enviados y aceptados por la empresa de alarmas.
- **Histórico**: guardar la nota de cada mes desde el primer día. Es el activo que permitirá predecir la revalorización más adelante.

## Especificación para Claude Code

Abre Claude Code en el repo del mapa de Sabadell, pásale este documento y pide las tareas en este orden. Cada una termina con un script que se puede ejecutar y un test.

- [ ] **T1 · Esquema de datos**: activar PostGIS y la extensión h3 en Supabase. Tablas `zones` (H3 res. 9, ciudad, barrio), `raw_events` (fuente, tipo, fecha, geometría), `indicators` (zona, bloque, periodo, valor) y `scores` (zona, periodo, nota, confianza).
- [ ] **T2 · Límites y cuadrícula**: cargar los límites de los barrios de BCN y Sabadell y generar los hexágonos que los cubren.
- [ ] **T3 · ETL de ruido BCN**: descargar el CSV o GPKG por tramo de calle y asignar Lden y Ln a cada hexágono, ponderando por longitud de tramo.
- [ ] **T4 · ETL de accidentes BCN**: cargar los CSV anuales de la Guardia Urbana (desde 2019), convertir las coordenadas a WGS84 y contar por hexágono.
- [ ] **T5 · ETL de servicios (OSM)**: consulta Overpass de paradas, colegios, centros de salud y supermercados, y distancia a pie al más cercano de cada tipo.
- [ ] **T6 · Criminalidad municipal**: extraer de los PDF del Balance de Criminalidad las filas de Barcelona y Sabadell y guardar la serie trimestral.
- [ ] **T7 · Ingesta de noticias**: RSS de medios locales y un clasificador (LLM) que extraiga tipo de suceso, lugar y fecha. Geocodificar a barrio y guardar solo metadatos.
- [ ] **T8 · Cálculo del índice**: percentiles por ciudad, pesos configurables en un JSON, nota de confianza y job programado mensual.
- [ ] **T9 · Capa en el mapa**: hexágonos coloreados por nota, selector de bloque, ficha al pulsar y aviso de confianza.
- [ ] **T10 · Informe PDF y API**: endpoint `/score?lat=&lon=` y PDF de la ficha con la marca de la inmobiliaria.

Prompt inicial sugerido para Claude Code: *"Lee PLAN\_INDICE.md. Empieza por T1 y T2 en Supabase. No avances a la siguiente tarea sin que el script se ejecute y el test pase."*
