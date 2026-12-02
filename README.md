# value_map — Índice de calidad y riesgo urbano (BCN + Sabadell)

Nota de 0 a 100 por hexágono H3 (res. 9) con datos abiertos. Plan completo en
`PLAN_INDICE.md`; diario de sesiones en `DEVLOG.md`.

## Entorno

El código se ejecuta en **WSL (Ubuntu 24.04)**: en Windows, el Control
inteligente de aplicaciones bloquea las librerías nativas de `h3`.

```bash
python3 -m venv ~/.venvs/value_map
~/.venvs/value_map/bin/pip install -r requirements.txt
cd /mnt/c/Users/lilia/Desktop/Clientes/value_map
```

La conexión a Supabase se lee de `.env` (`SUPABASE_DB_URL`, ver `.env.example`)
y usa la CA de `certs/prod-ca-2021.crt`.

## T1 · Esquema de datos

Migración: `db/migrations/0001_t1_esquema.sql`. Activa PostGIS (en el esquema
`extensions`) y crea:

| Tabla | Qué guarda |
| --- | --- |
| `cities` | `bcn` y `sbd`, con su código INE |
| `sources` | cada fichero descargado: URL, licencia, atribución, fecha y sha256 |
| `neighbourhoods` | barrios oficiales (MultiPolygon 4326) |
| `zones` | hexágonos H3 res. 9: índice como `text`, ciudad, barrio y polígono |
| `raw_events` | sucesos sueltos: **solo celda H3 y fecha**, nunca punto, dirección u hora |
| `indicators` | valor de una métrica de un bloque en un periodo, por hexágono, barrio o municipio (uno de los tres) |
| `scores` | nota 0–100 por hexágono, mes y bloque (más `total`), con confianza |

- Supabase no ofrece la extensión `h3`: las celdas se calculan en Python.
- Todas las tablas tienen RLS sin políticas: las claves `anon` y
  `authenticated` no ven nada. Las políticas de lectura llegarán con el mapa (T9).

Runner de migraciones:

```bash
~/.venvs/value_map/bin/python scripts/migrate.py            # estado
~/.venvs/value_map/bin/python scripts/migrate.py --dry-run  # ejecuta y deshace
~/.venvs/value_map/bin/python scripts/migrate.py --apply    # aplica
```

Cada migración va en su transacción y queda registrada en
`public.schema_migrations` con su sha256. Una migración ya aplicada no se edita:
se crea otra.

Tests:

```bash
~/.venvs/value_map/bin/python -m pytest
```

`test_t1_esquema.py` ejecuta la migración dentro de una transacción, prueba las
restricciones con datos de ejemplo y hace rollback: no deja nada en la BD.

## T2 · Límites y cuadrícula

```bash
~/.venvs/value_map/bin/python scripts/t2_cuadricula.py          # carga y deshace
~/.venvs/value_map/bin/python scripts/t2_cuadricula.py --apply  # carga y confirma
```

| Ciudad | Fuente | Licencia | Barrios | Hexágonos |
| --- | --- | --- | --- | --- |
| Barcelona | [Open Data BCN, `BarcelonaCiutat_Barris.csv`](https://opendata-ajuntament.barcelona.cat/data/dataset/20170706-districtes-barris) (se descarga solo a `data/raw/bcn_barris/`) | CC BY 4.0 | 73 | 1.163 |
| Sabadell | OpenStreetMap, copiado de `crida_sbd` a `data/raw/sbd_barris_osm/` | ODbL 1.0 | 40 | 442 |

- **Sabadell es provisional.** El Ayuntamiento no publica los barrios: su portal
  (seu-e.cat) solo tiene presupuestos y contratos. Oficialmente son 45 barrios
  y 7 distritos; OSM tiene 40, aunque cubre el municipio entero (37,8 km², sin
  solapes). Se han pedido los oficiales por Transparencia. Cuando lleguen, se
  añade su lector y se vuelve a ejecutar: los barrios de OSM se borran, los
  hexágonos se mantienen y solo cambia su barrio.
- **Qué hexágonos entran:** todos los de res. 9 que tocan algún barrio, así que
  la cuadrícula cubre la ciudad entera, bordes incluidos. Cada hexágono se
  asigna al barrio con el que comparte más superficie (medida en EPSG:25831).
- **Barrios pequeños:** un barrio más pequeño que un hexágono (0,105 km²) puede
  quedarse sin ser "principal" de ninguno. Le pasa a el Raval d'Amàlia
  (0,067 km²). Por eso la nota de un barrio (T8) se calculará con todos los
  hexágonos que lo tocan, ponderados por superficie, y no con
  `zones.neighbourhood_id`.
- **Bordes:** 64 hexágonos en BCN y 35 en Sabadell tienen menos del 10 % dentro
  de la ciudad. Se guardan para que los sucesos del borde tengan celda; T8 debe
  tenerlo en cuenta al calcular percentiles.
- El script es idempotente: actualiza barrios y hexágonos, borra los barrios que
  ya no están en la fuente y nunca borra hexágonos (de ellos cuelgan sucesos y
  notas).

Tests: `tests/test_t2_cuadricula.py` (geometría sintética, datos reales y carga
en BD con rollback).

## T3 · Ruido de Barcelona

```bash
~/.venvs/value_map/bin/python scripts/t3_ruido_bcn.py          # calcula, carga y deshace
~/.venvs/value_map/bin/python scripts/t3_ruido_bcn.py --apply  # calcula, carga y confirma
```

- **Fuente:** [Mapa Estratègic de Soroll 2022, rásters](https://opendata-ajuntament.barcelona.cat/data/dataset/rasters-mapa-estrategic-soroll)
  "Total Lden" y "Total Nit" (CC BY 4.0). Son unos 97 MB cada uno, se
  descargan solos a `data/raw/bcn_soroll/` y tienen dB(A) exactos cada 2 m, en
  EPSG:25831.
- **Desviación del plan:** el plan pedía el mapa por tramo de calle de 2022,
  pero por tramo solo existe el de 2017, en franjas de 5 dB. Se eligió el
  ráster de 2022 porque es más reciente y da valores exactos. Se pondera por
  superficie, no por longitud de tramo.
- **Píxeles usados:** los que tienen el centro dentro del hexágono y valor
  mayor que 0. Los ceros forman franjas en los bordes de los edificios y no son
  niveles de ruido.
- **Métricas** (`indicators`, bloque `ruido`, periodo 2022), para Lden y para Ln:

| Métrica | Qué es |
| --- | --- |
| `lden_db`, `ln_db` | media energética, 10·log10(media(10^(L/10))), que es como se promedia el ruido |
| `lden_pct_sup_65`, `ln_pct_sup_55` | % de superficie por encima de 65 dB (Lden) y 55 dB (Ln); son los objetivos de calidad acústica residenciales del RD 1367/2007 (65 de día, 55 de noche) |
| `lden_cobertura_pct`, `ln_cobertura_pct` | % del hexágono con dato, para la confianza de T8 |

- **Resultado:** 1.159 de los 1.163 hexágonos tienen dato; faltan 4 de
  Collserola, fuera del ráster. La mediana es de 63 dB de Lden y 55 dB de
  noche. Lo más tranquilo es Collserola (unos 20 dB); lo más ruidoso, el nudo
  de la Trinitat y las rondas (unos 79 dB). 125 hexágonos tienen menos del
  50 % de cobertura, casi todos en los bordes.
- Las lecturas de ráster usan `rasterio`, que solo carga en WSL.

Tests: `tests/test_t3_ruido_bcn.py` (rásters sintéticos en memoria, muestra
real de 37 hexágonos del centro y carga en BD con rollback).

## T4 · Accidentes de Barcelona

```bash
~/.venvs/value_map/bin/python scripts/t4_accidentes_bcn.py          # carga y deshace
~/.venvs/value_map/bin/python scripts/t4_accidentes_bcn.py --apply  # carga y confirma
```

- **Fuente:** [Accidents gestionats per la Guàrdia Urbana](https://opendata-ajuntament.barcelona.cat/data/dataset/accidents-gu-bcn)
  (CC BY 4.0), un CSV por año de 2019 a 2025. Se descargan solos a
  `data/raw/bcn_accidents/`. Cada año es una fila en `sources`
  (`bcn_accidents_gub_<año>`).
- **Coordenadas:** `Longitud`/`Latitud` ya vienen en WGS84 y coinciden con la
  UTM ED50 con menos de 8 m de diferencia. Si faltan, se calculan desde la
  UTM ED50 (EPSG:23031). Desde 2023 las columnas X e Y vienen intercambiadas y
  se detecta solo. Hay 42 accidentes sin coordenadas, en 2020 y 2021, y se
  descartan.
- **Un expediente es un accidente.** Hay 26 que salen en varias filas, una por
  cada causa atribuida al peatón, y se cuentan una vez.
- **`raw_events`:** de cada accidente se guarda el expediente, la gravedad
  (`accidente_mortal`, `_grave`, `_leve` o `_sin_victimas`), la fecha y la celda
  H3. Nunca el punto, la calle ni la hora.
- **`indicators`** (bloque `trafico`, un periodo por año): `accidentes`,
  `accidentes_con_victimas` y `accidentes_graves_o_mortales`. Se calculan desde
  `raw_events` para todos los hexágonos de BCN, con 0 donde no hubo accidentes.
- Si se vuelve a descargar un año y el fichero ha cambiado, los sucesos de la
  versión anterior se borran para no contarlos dos veces.
- **Resultado:** entre 6.243 (2020) y 10.027 (2019) accidentes al año, todos
  dentro de los hexágonos de BCN. Los más castigados están en el Eixample
  (unos 400 en 7 años). **427 hexágonos tienen menos de 5 accidentes en 7
  años**: T8 debe aplicar el mínimo estadístico del plan (fusionarlos con sus
  vecinos o usar la nota del barrio).

Tests: `tests/test_t4_accidentes_bcn.py` (coordenadas, gravedad, CSV sintético
con casos raros, el CSV real de 2024 y carga en BD con rollback).

## T5 · Servicios a pie (OpenStreetMap)

```bash
~/.venvs/value_map/bin/python scripts/t5_servicios_osm.py            # calcula, carga y deshace
~/.venvs/value_map/bin/python scripts/t5_servicios_osm.py --apply    # calcula, carga y confirma
~/.venvs/value_map/bin/python scripts/t5_servicios_osm.py --refresh  # vuelve a descargar de Overpass
```

- **Fuente:** OpenStreetMap a través de Overpass (ODbL). Por cada ciudad se
  baja la red peatonal y los servicios, con 1 km de margen alrededor de sus
  hexágonos para contar lo que hay al otro lado del límite municipal. Se guarda
  en `data/raw/osm/` (unos 75 MB) y se reutiliza.
- **Red peatonal:** todas las vías `highway` salvo autopistas, vías rápidas
  (`trunk`, a menos que tengan acera), obras y vías privadas o prohibidas a
  peatones. Solo se usa el componente conexo mayor.
- **Distancia a pie:** del centro del hexágono al nodo de red más cercano, más
  el camino más corto por la red, más el tramo del nodo al servicio. Se
  calcula con un Dijkstra multiorigen por tipo de servicio (`scipy`).
- **Servicios** (`indicators`, bloque `servicios`, periodo = fecha de los datos
  OSM, en metros):

| Métrica | Etiquetas OSM |
| --- | --- |
| `dist_metro_tren_m` | `railway=station/halt/tram_stop`, o `public_transport=station` de tren, metro o tranvía |
| `dist_bus_m` | `highway=bus_stop`, o estación de bus |
| `dist_colegio_m` | `amenity=school` |
| `dist_salud_m` | `amenity=hospital/clinic`, `healthcare=centre/hospital/clinic` |
| `dist_supermercado_m` | `shop=supermarket` |

- **Resultado** (OSM del 27/11/2026): BCN tiene 1.163 hexágonos con las 5
  distancias. Mediana: 228 m al bus, 504 m al colegio, 578 m al súper, 618 m
  al metro o tren y 774 m al centro de salud. Sabadell tiene 442 hexágonos.
  Mediana: 498 m al bus, 1.065 m al colegio, 1.251 m al súper, 1.642 m a salud
  y 1.980 m al tren. Los barrios mejor servidos son el Eixample y el Centre de
  Sabadell; los peor, Collserola, la Zona Franca y los "Rodal" rurales de
  Sabadell.
- **Overpass** es un servicio público y a veces responde 502 cuando está
  cargado. El script reintenta tres veces, esperando 1, 2 y 3 minutos.
- **ODbL:** estos indicadores son una base de datos derivada de OSM. Si se
  publican, hay que atribuir a OSM y compartirlos con la misma licencia; por
  eso conviene mantenerlos como capa separada.

Tests: `tests/test_t5_servicios_osm.py` (clasificación de etiquetas, redes
sintéticas con distancias calculables a mano, 61 hexágonos reales del centro de
cada ciudad y carga en BD con rollback).

## T6 · Criminalidad municipal

```bash
~/.venvs/value_map/bin/python scripts/t6_criminalidad.py          # descarga lo que falte, carga y deshace
~/.venvs/value_map/bin/python scripts/t6_criminalidad.py --apply  # carga y confirma
```

- **Fuente:** [Balance de Criminalidad del Ministerio del Interior](https://estadisticasdecriminalidad.ses.mir.es/publico/portalestadistico/balances.html),
  tabla "Municipios mayores de 20.000 habitantes" de cada trimestre desde 2019.
- **Desviación del plan:** el plan decía extraer los datos de los PDF. El
  propio portal publica las mismas tablas en **PC-Axis** (datos
  estructurados), que es más fiable que leer texto de un PDF. Un test comprueba
  que coinciden con el PDF del primer trimestre de 2026: 37.913 delitos en BCN
  y 2.657 en Sabadell.
- **Descarga:** se guarda en `data/raw/balance_criminalidad/`, con una tabla
  por trimestre (`<año><trimestre>_<fichero>.px`). El servidor corta la
  conexión si se le piden muchas cosas seguidas, así que hay 2 s de pausa entre
  peticiones y reintentos.
- **Qué se guarda** (`indicators`, bloque `seguridad`, con `city_code` en vez
  de hexágono): el **acumulado desde enero hasta el final de cada trimestre**,
  tal como lo publica Interior. El valor de un trimestre suelto es la resta de
  dos acumulados del mismo año. Métricas `delitos_<tipo>`: `total`, `hurtos`,
  `robos_violencia`, `robos_fuerza`, `robos_fuerza_domicilios`,
  `sustraccion_vehiculos`, `trafico_drogas`, `lesiones_rina`,
  `libertad_sexual`, etc.
- **Cambio de metodología:** hasta 2022 T3 hay 15 tipologías (con
  `resto_infracciones`); desde 2022 T4, 19, con `criminalidad_convencional`,
  `cibercriminalidad`, `estafas_informaticas`, `otros_ciberdelitos` y
  `resto_convencional`. El **total es comparable** entre las dos (2021 da lo
  mismo con ambas). Una tipología desconocida hace fallar el script a propósito,
  para revisarla.
- **Revisiones:** cada tabla trae también el año anterior, ya consolidado. Se
  carga en orden cronológico y se queda el dato más reciente. Las correcciones
  son de menos del 1 % normalmente, y del 1,5 al 3,6 % en 2019 y 2020.
- **Erratas de la fuente que se toleran:** "enero--diciembre" con doble guion
  (2024 T4) y tres formatos de municipio ("08187 Sabadell",
  "- Municipio de Sabadell" y "-Municipio de Sabadell").
- **Resultado:** 30 tablas (2019 T1 a 2026 T2) y 1.190 indicadores, con
  periodos de 2018 a 2026. Total anual: Barcelona pasa de 197.934 (2019) a
  169.678 (2025); Sabadell, de 8.528 a 10.635. El 2026 T3 aún no está publicado.
- La tasa por 1.000 habitantes necesita el padrón y queda para T8.

Tests: `tests/test_t6_criminalidad.py` (lector PC-Axis con casos raros,
tipologías de las dos metodologías, formatos de municipio, comparación con el
PDF y carga en BD con rollback).

## T6b · Incidentes de la Guardia Urbana (Barcelona, por barrio)

```bash
python scripts/t6b_incidentes_gub.py            # descarga, carga y deshace
python scripts/t6b_incidentes_gub.py --apply    # carga y confirma
```

Añadido antes de T8 por decisión del usuario: el bloque de seguridad no tenía
ningún dato que variase dentro de la ciudad.

- **Fuente:** Open Data BCN, "Incidents gestionats per la Guàrdia Urbana"
  (`incidents-gestionats-gub`, CC BY 4.0, anual): incidentes por **barrio, mes
  y tipo**. No hay coordenadas: la unidad más fina es el barrio (73). Los
  barrios se casan por código ("1" en 2023, "01" desde 2024).
- **Población:** padrón municipal a 1 de enero de cada año por sección censal
  (`pad_mdbas_sexe`, CC BY 4.0), sumado por barrio.
- **Grupos** (por código de incidente, porque las descripciones cambian):
  - *seguridad:* `patrimonio` (610, 611, 612), `violencia` (670, 671, 510
    peleas, 630 libertad sexual), `drogas` (620), `orden_publico` (511
    vandalismo, 512, 530) y `seguridad_total`;
  - *entorno (civismo):* `convivencia` (400, 401), `espacio_publico` (410
    actividades molestas, 411 venta ambulante), `locales` (420, 421, 513),
    `residuos` (810) y `civismo_total`;
  - *ocupaciones:* `ocupaciones` (520, unas 100 al año).
  - Fuera a propósito: tráfico (ya en T4), asistencia a personas, vigilancia
    policial, avisos técnicos y **violencia doméstica** (pasa en casa y no mide
    el riesgo de la calle).
- **Qué se guarda** (`indicators` con `neighbourhood_id`, periodo anual):
  `gub_<grupo>` (recuento) y `gub_<grupo>_x1000` (por 1.000 habitantes), 0 si
  nada. 1.606 indicadores por año.
- **Solo 2022-2025:** en 2021 cambió el registro (agresiones ×6, "contra la
  propietat" de 58 a 16.000, libertad sexual ×7) y 2020 es el confinamiento.
- **Resultado:** unos 101.000-127.000 incidentes de seguridad y 80.000-89.000
  de civismo al año. Tasa de seguridad 2025: mediana 48 por 1.000 hab.; arriba
  la Barceloneta (387), la Marina del Prat Vermell (309), el Gòtic (268), el
  Born (260) y el Raval (221); abajo les Tres Torres (22) y el Coll (24).
- **Cuidado (para T8):** son incidentes que gestiona la policía, no delitos
  denunciados, y dependen de dónde patrulla más. La tasa por habitante infla
  los barrios con poca gente y mucha actividad (la Marina del Prat Vermell, con
  la Zona Franca, tiene 2.876 habitantes; el centro turístico, mucha población
  flotante).

Tests: `tests/test_t6b_incidentes_gub.py` (formatos de código y barrio,
agrupación, descartes, tasa, ceros, datos reales de 2025 y carga con rollback).

## T7 · Noticias de prensa local

```bash
python scripts/migrate.py --apply          # una vez: tabla news_items (0002)
python scripts/t7_noticias.py              # lee RSS, clasifica, carga y deshace
python scripts/t7_noticias.py --apply      # carga y confirma
python scripts/t7_noticias.py --ver        # además lista cada suceso detectado
```

- **Fuentes (RSS):** betevé, La Vanguardia (Barcelona), Metrópoli Abierta y
  20minutos (Barcelona) para BCN; Diari de Sabadell, iSabadell y Ràdio Sabadell
  para Sabadell. El Periódico rechaza el acceso automático (406). Cada RSS trae
  solo las últimas 10-100 noticias, así que **el histórico se forma ejecutando
  el script a diario**; no hay forma de recuperar el pasado.
- **Clasificador con reglas, sin IA ni coste** (decisión del usuario; la API de
  Claude cuesta dinero). Todo sobre texto sin acentos, en castellano y catalán:
  - *Tipo:* listas de palabras por tipo, de más a menos grave (homicidio,
    agresión sexual, robo con violencia, agresión, robo con fuerza, drogas,
    okupación, vandalismo, hurto, otro). Se mira el titular y, si no dice nada,
    los primeros 300 caracteres de la entradilla. Un titular con juicio,
    sentencia, estadística, "%", campaña, ley, pleno, película, etc. es
    `no_suceso`.
  - *Barrio:* nombres de la tabla `neighbourhoods` sin artículo, sus partes si
    son compuestos ("Santa Caterina", "Galvany") y variantes en castellano
    ("Poble Sec", "Born", "Villa Olímpica"…). Un alias que señala a dos barrios
    se descarta ("Sant Gervasi"); uno contenido en otro más largo no cuenta
    ("Poblenou" en "Vila Olímpica del Poblenou"); los distritos con guion
    (Horta-Guinardó, Sarrià-Sant Gervasi, Sants-Montjuïc) no son barrio. Los que
    son palabras corrientes (Porta, Navas, la Salut, el Centre, el Coll, la
    Concòrdia) solo cuentan con "barri/barrio" delante. Manda el titular: la
    entradilla solo se mira si el titular no da barrio ni otro municipio. Dos
    barrios a la vez → "ciudad"; otro municipio y no el propio → "fuera".
  - *Fecha:* "ayer/ahir/anoche/anit" → día anterior; "el sábado/dissabte"… →
    último día con ese nombre; si no, la de publicación (hora de Madrid).
- **Qué se guarda** (`news_items`): titular, enlace (sin parámetros `utm_*`),
  fecha de publicación, fecha del suceso, tipo, ámbito, barrio y versión del
  clasificador (`reglas/v1`). **Nunca el texto** ni direcciones. Las noticias
  que no son sucesos también se guardan (`no_suceso`) para tener el recuento de
  cobertura.
- **Indicadores** por barrio y mes (`noticias_robos`, `noticias_violencia`,
  `noticias_drogas`, `noticias_vandalismo`, `noticias_otros`,
  `noticias_sucesos` en `seguridad`; `noticias_okupacion` en `ocupaciones`).
  Solo cuentan las noticias con barrio. Se rehacen enteros en cada ejecución.
  **Duplicados:** las noticias del mismo barrio y tipo a 2 días o menos de la
  primera cuentan como un suceso. Cada barrio tiene valor (0 si nada) desde el
  mes de la primera noticia guardada de su ciudad; antes, no hay dato.
- **Prueba con los RSS del 27/11/2026** (217 noticias de unos 10 días): 19
  sucesos, 4 con barrio. De esos 4, 2 bien (agresión sexual en la Sagrada
  Família, destrozos en les Tres Torres), 1 con el tipo mal (un conflicto
  vecinal en les Tres Torres como robo con violencia) y 1 con el barrio mal (un
  robo en el Splau de Cornellà asignado a Sants por la entradilla). **La señal
  es escasa y ruidosa**: por eso pesa como mucho un 20 % del bloque en T8 y
  necesita meses de recogida diaria antes de usarse.
- **Límites conocidos:** la prensa cubre lo llamativo; el mismo suceso con
  tipos distintos en dos medios cuenta dos veces; las calles, estaciones o
  centros comerciales no se traducen a barrio; si cambian los barrios de
  Sabadell, las noticias quedan con ámbito "barrio" sin barrio y hay que
  reclasificarlas.

Tests: `tests/test_t7_noticias.py` (RSS sintético, tipos con falsos positivos
reales, barrios ambiguos y anidados, fechas, que cada barrio real se encuentre
por su nombre, deduplicado y carga en BD con rollback).

**Ejecución diaria.** Tarea "value_map T7 noticias" del Programador de tareas
de Windows: cada día a las 9:00 lanza `wsl -e bash scripts/t7_diario.sh`, que
ejecuta `t7_noticias.py --apply` y deja la salida en
`data/logs/t7_noticias.log`. Si el ordenador estaba apagado a esa hora, se
ejecuta en cuanto se enciende (y el usuario inicia sesión). Para verla o
quitarla: `taskschd.msc`, o en PowerShell
`Get-ScheduledTaskInfo "value_map T7 noticias"` /
`Unregister-ScheduledTask "value_map T7 noticias"`.

## T8 · Cálculo del índice

```bash
python scripts/migrate.py --apply                  # una vez: tabla neighbourhood_scores (0003)
python scripts/t8_indice.py                        # mes actual: calcula y deshace
python scripts/t8_indice.py --apply                # calcula y confirma
python scripts/t8_indice.py --periodo 2026-11 --pesos config/pesos_v1.json
```

- **Fórmula del plan:** cada bloque pasa a percentil (0-100, más alto =
  mejor) **dentro de su ciudad**; la nota total es la media ponderada con los
  pesos de `config/pesos_v1.json` (seguridad 30 %, ruido 20 %, tráfico 15 %,
  servicios 15 %, entorno 10 %, dinámica 10 %, ocupaciones 0 %). Si falta un
  bloque, su peso se reparte entre los demás. Percentil con empates a medias:
  P = 100 · (peores + ½ · iguales) / N.
- **Señales** (solo lo publicado hasta el final del mes que se calcula):

  | Bloque | Nivel | Señal |
  |---|---|---|
  | Seguridad | barrio | Incidentes de seguridad GUB por 1.000 hab., media de los últimos 3 años (T6b). Noticias: como mucho 20 % del bloque y solo con 6 meses de recogida (hoy 1, así que no entran) |
  | Ruido | hexágono | Media de los percentiles de Lden y Ln (T3) |
  | Tráfico | hexágono | Accidentes de los últimos 3 años (T4) |
  | Servicios | hexágono | Media de los percentiles de distancia a pie a los 5 servicios (T5) |
  | Entorno | barrio | Incidentes de civismo GUB por 1.000 hab. (T6b) |
  | Dinámica | — | Sin datos todavía |
  | Ocupaciones | barrio | Ocupaciones ilícitas GUB por 1.000 hab.; se calcula pero pesa 0 (capa experimental) |

  Los datos por barrio pasan al hexágono como media ponderada por la superficie
  que el hexágono tiene en cada barrio.
- **Mínimo estadístico:** un hexágono con menos de 5 accidentes en la ventana
  usa la media de él y sus 6 vecinos, y su confianza de tráfico baja a media.
- **Bordes:** la referencia de los percentiles son los hexágonos con al menos
  la mitad dentro de la ciudad. Los demás se puntúan contra ella con un nivel
  menos de confianza; con menos del 10 % dentro, confianza baja.
- **Confianza:** de la nota total, según la fracción del peso que tiene dato
  (≥ 75 % alta, ≥ 40 % media, si no baja), menos el ajuste por borde. De cada
  bloque: ruido alta con ≥ 50 % de cobertura del ráster; tráfico alta si no se
  suavizó; seguridad y entorno media (dato por barrio, no por calle);
  ocupaciones baja.
- **Nota de barrio** (`neighbourhood_scores`, migración 0003): media de los
  hexágonos que lo tocan, ponderada por la superficie dentro del barrio
  (por eso el Raval d'Amàlia tiene nota). Confianza: la que cubre más
  superficie.
- **Histórico:** recalcular un mes borra y rehace solo ese mes; los demás se
  conservan. `weights_version` guarda la versión de los pesos. Con otros pesos
  (otro cliente), la nota total se puede recalcular a partir de las notas por
  bloque, que no dependen de los pesos.
- **Resultado de noviembre de 2026:**
  - Barcelona: los 1.163 hexágonos con nota (987 alta, 109 media, 67 baja).
    Mejores barrios: la Font d'en Fargues 73, el Coll 72, Sarrià 71, les Tres
    Torres 68. Peores: la Dreta de l'Eixample 26, la Marina del Prat Vermell
    29, el Gòtic 30, el Born 31, el Raval 31, la Barceloneta 34.
  - Sabadell: solo hay servicios, así que su nota es la de servicios con
    confianza baja en los 442 hexágonos. Los "Rodal" (zona rural) salen los
    peores.
- **Límites:** la Marina del Prat Vermell (Zona Franca, 2.876 hab.) sale mal en
  seguridad y entorno por la tasa por habitante. Los barrios OSM de Sabadell se
  solapan un poco (hasta ~1.100 m²): la fracción dentro de la ciudad se recorta
  a 1.

**Ejecución mensual:** `scripts/t8_mensual.sh` (T11 → T8 → T9; log en
`data/logs/t8_indice.log`). Tarea de Windows "value_map T8 indice": día 1 de cada
mes a las 10:00 (después de la de noticias de las 9:00); si el ordenador
estaba apagado, se ejecuta al encenderlo. Calcula el mes en curso con lo
publicado hasta ese momento. Para quitarla:
`Unregister-ScheduledTask "value_map T8 indice"`.

Tests: `tests/test_t8_indice.py` (pesos, percentiles y empates, mínimo
estadístico, reparto por superficie, pesos que faltan, confianza, bordes,
Sabadell por separado, noticias limitadas, nota por barrio y datos reales con
rollback).

## T9 · Capa en el mapa

```bash
python scripts/t9_exportar.py                      # (WSL) exporta el último mes con notas a web/public/data
cd web && npm install && npm run dev               # (Windows) http://localhost:5173
npm run build                                      # web/dist: carpeta estática lista para subir
```

- **Datos:** el mapa no consulta Supabase (decisión del usuario). `t9_exportar.py`
  escribe en `web/public/data/<AAAA-MM>/` los ficheros `barrios.geojson`,
  `hexagonos.geojson` y `meta.json` (pesos, bloques disponibles por ciudad,
  contexto municipal de Interior y atribuciones), y en `periodos.json` la lista
  de meses. La BD sigue cerrada y no hay claves en el navegador. El job mensual
  (`t8_mensual.sh`) exporta después de calcular. Para publicar el mes nuevo hay
  que volver a hacer `npm run build` y subir `web/dist`.
- **App:** React + MapLibre (Vite) en `web/`. Mapa base gris del ICGC; en Lima, OpenFreeMap.
  Arriba se elige España (Barcelona y Sabadell) o Perú (Lima, ver T18).
  - De lejos, barrios; desde zoom 13,5, hexágonos con el contorno del barrio
    encima.
  - Selector de ciudad y de bloque. Los bloques sin datos en esa ciudad salen
    desactivados. Ocupaciones está marcada como experimental (⚗).
  - Al pasar el ratón: nombre, nota y confianza. Al pulsar: ficha con la nota
    total, la explicación de la confianza, una tabla por bloque (peso, nota con
    barra y confianza; al pasar por la fila, qué mide) y el contexto municipal
    de Interior.
  - Aviso de confianza: contorno discontinuo en las zonas con confianza baja,
    etiqueta ⚠ en la ficha y franja fija en Sabadell ("Nota provisional").
- **Escala de color:** divergente rojo, gris y azul en 7 tramos (0-15, 15-30,
  30-42, 42-58, 58-70, 70-85 y 85-100). El gris son las notas intermedias (la nota total y las de barrio son medias, no percentiles). Cada brazo está
  validado como rampa ordinal con el validador de la skill dataviz (monotonía,
  saltos visibles, contraste ≥ 2:1). El color nunca va solo: la nota sale
  siempre en número.
- **MapLibre 6 y Vite:** el worker se sirve aparte (`?url` + `setWorkerUrl`);
  si no, el mapa sale en blanco.
- **Atribuciones:** todas las fuentes de `sources`, salvo los RSS (las noticias
  aún no entran en la nota), más el ICGC. Están en el botón ⓘ del mapa.
- **Tests:** `tests/test_t9_exportar.py` (aplanado, contexto municipal solo con
  años completos, meses disponibles y exportación real). La web se ha
  comprobado en el navegador (barrios, hexágonos, ficha, Sabadell, sin errores
  en la consola).

## T10 · API y ficha PDF

```bash
cd web
npm run dev        # mapa + API en http://localhost:5173 (lee VALUE_MAP_CLAVES de web/.env.local)
npm test           # tests de la API y del PDF (node --test)
```

| Endpoint | Clave | Qué devuelve |
|---|---|---|
| `GET /api/score?lat=&lon=` o `?direccion=` | sí | JSON: nota total y confianza, cada bloque (peso, nota, confianza), barrio, contexto municipal, avisos y atribuciones |
| `GET /api/ficha?lat=&lon=` o `?direccion=` | sí | PDF A4 con la marca de la agencia |
| `POST /api/buscar` `{ q }` | no | Direcciones de Barcelona y Sabadell (solo coordenadas, sin notas) |
| `POST /api/catastro` `{ lat, lon }`, `{ finca }` o `{ inmueble }` | no | Edificios cercanos, viviendas de un edificio y datos de una vivienda (Catastro) |

- **Direcciones fuera de la URL (2026-11-30):** la web llama a la API por POST con JSON, para
  que las direcciones y las referencias no queden en los registros de URL. `buscar` y
  `catastro` solo aceptan POST. `score` y `ficha` aceptan POST y GET, pero con GET los datos
  van en la URL. Las llamadas de la API al ICGC y al Catastro sí los llevan en la suya.
- **Portada (`#inicio`):** `web/src/Inicio.jsx`. La dirección buscada pasa al mapa en
  memoria, no en la URL. Cómo publicar la web: `docs/VERCEL.md`.
- **Modo demo (2026-11-29): la clave es opcional.** Sin clave, o con una que no existe, se
  usa la marca "Value Map". Con `VALUE_MAP_PEDIR_CLAVE=1` se vuelve a exigir: en la tabla,
  "sí" se refiere a ese caso. Decidirlo con el usuario antes de publicar.
- **Clave:** en el encabezado `x-api-key` (o `Authorization: Bearer`), nunca en la URL.
  Las claves están en la variable de entorno `VALUE_MAP_CLAVES` (`{"clave": "id_agencia"}`):
  en local, en `web/.env.local` (fuera del repo; dos claves de prueba ya creadas);
  en Vercel, en *Settings → Environment Variables*. Plantilla: `web/.env.example`.
- **Marca de cada agencia:** `web/datos/agencias.json` (nombre, color, web,
  teléfono, logo PNG/JPG en `web/datos/agencias/` y, si quiere, sus propios
  **pesos**, como prevé el plan; la nota total se recalcula a partir de las
  notas por bloque). Hay dos agencias de demo: `demo` y `demo_familias`.
- **Datos:** `t9_exportar.py` escribe también `web/datos/<mes>/zonas.json` (330 KB),
  que solo leen las funciones del servidor (`vercel.json` → `includeFiles`). No
  está en `public/`, así que no se puede descargar.
- **Dirección → coordenadas:** geocodificador del ICGC (gratuito, CC BY 4.0).
  Solo se aceptan resultados de Barcelona y Sabadell; primero los que tienen
  número de portal.
- **La ficha describe la zona, no el piso:** hexágono de unos 175 m alrededor
  de la dirección, con un minimapa de las zonas de alrededor, la tabla por
  bloque, la nota del barrio, el contexto municipal, el aviso ("no es una
  tasación…") y las fuentes. Fuentes estándar de PDF (WinAnsi): `limpiar()`
  quita los caracteres que no pueden escribir.
- **En el mapa:** buscador de direcciones arriba. Lleva a la zona, pone un
  marcador y abre su ficha. Debajo de la ficha está "Descargar ficha PDF", sin
  clave en modo demo.
- **Comparador (`#comparar`):** dos pisos con ciudad y barrio reales. Los precios salen de
  `scripts/t16_comparador.py` → `web/public/data/comparador.json`. Para actualizarlos:
  T12 y después T16 (todavía no están en el job mensual). Método: `docs/INDICE_PROPIO.md`.
  Con la dirección (opcional), la persona elige el edificio y la vivienda del Catastro, y se
  rellenan los m², la planta y la antigüedad. Si los dos pisos tienen dirección, el índice usa
  las notas de sus hexágonos; si no, las de los barrios. El precio sigue siendo el del barrio
  (en Sabadell, el de la ciudad). Código: `web/api/_lib/catastro.js`, `web/src/catastro.js`
  y `DireccionPiso.jsx`. Detalles y límites: `docs/IMPORTAR_ANUNCIOS.md`.
- **Informe de precios (`#informe`):** PDF de una página con los precios registrados del
  barrio, su evolución y la media de la ciudad. Se crea en el navegador con
  `comparador.json` (T16), sin API. Código: `web/src/informe.js` (datos, avisos y marca),
  `informe_pdf.js` e `Informe.jsx`. La marca es un ejemplo fijo, "Tu inmobiliaria"
  (`MARCA`). No usa la tesis ni las notas de zona. Sin precio actual del barrio (Sabadell
  y 8 barrios de Barcelona), muestra solo la media de la ciudad y lo avisa.
- **En local**, un plugin de Vite (`vite.config.js`) sirve `web/api/*.js` igual
  que Vercel. Cada módulo exporta `GET` o `POST` `(request) → Response`.
- **Pendiente:** probarlo desplegado en Vercel (el formato de funciones
  `GET`/`POST(request)` y `includeFiles` aún no se han probado allí), limitar
  peticiones por clave y registrar el uso por agencia (métrica del plan: fichas
  por agencia y semana).

## T11 · Mercado de la vivienda (fase 1 de la revalorización)

```bash
python scripts/t11_mercado.py            # descarga si falta, carga y deshace
python scripts/t11_mercado.py --apply    # carga y confirma
```

- **Por qué:** es la base del futuro modelo de revalorización (fase 3) y rellena
  el bloque de **dinámica** del índice (10 %), que estaba vacío.
- **Fuentes oficiales; ningún portal inmobiliario:**
  - **Incasòl, fianzas de alquiler** (Generalitat, *Llicència oberta d'ús
    d'informació – Catalunya*): contratos firmados, no precios de oferta.
    Barcelona por barrio (€/mes 2013-2025, €/m² 2014-2025, número de
    contratos) y por municipio (Barcelona y Sabadell, 2005-2025). No se
    publican los ámbitos con menos de 6 contratos.
  - **Notarios** (Open Data BCN, CC BY 4.0): compraventas de vivienda por barrio
    y año (2012-2025; el año en curso no se carga hasta que esté completo).
    Los meses con el dato protegido ("..") se cuentan aparte. Todavía no entran
    en la nota: son para el modelo de la fase 3.
- **Precio de venta:** no se carga aquí; lo carga T12 (Registradores, por barrio en
  Barcelona). En T11, Sabadell solo tiene datos de la ciudad entera.
- **Dinámica en T8** (`"dinamica"` en `config/pesos_v1.json`): crecimiento del
  alquiler por m² entre la media de 2017-19 y la de 2023-25 (medias de 3 años,
  sin el bache de la COVID). Más crecimiento = nota más alta, como pide el plan
  ("si la zona sube"). Un barrio sin 30 contratos en alguno de esos años se
  queda sin dato. Confianza media (dato por barrio). Resultado: 67 de 73
  barrios con dato. Suben más el Poblenou y alrededores; menos, Vallvidrera,
  el Bon Pastor y Canyelles.
- **Límite:** el crecimiento refleja también qué pisos se alquilan. La Bordeta
  sale con +57 % porque en 2022-23 entró mucha vivienda nueva más cara (13 →
  21 €/m²). Como la nota usa percentiles, solo la pone primera, sin deformar el
  resto.
- **En la ficha y el PDF:** el contexto municipal añade el alquiler medio de la
  ciudad y su variación anual.
- Los ficheros del Incasòl se vuelven a bajar si tienen más de 25 días.
- Tests: `tests/test_t11_mercado.py` (hojas del Incasòl de barrios y de
  municipios, notarios con meses protegidos y años incompletos, crecimiento con
  mínimo de contratos, dinámica en el cálculo y carga real con rollback).

### Leyenda "¿Qué mide?" (en el mapa)

Cada botón de bloque explica sus indicadores:
- **Al pasar el ratón:** resumen de una línea.
- **Al pulsarlo:** la tarjeta "¿Qué mide?" del lateral, con los indicadores (fuente, nivel hexágono o barrio, años), cómo se calcula la nota y lo que hay que tener en cuenta.

Detalles:
- Los bloques sin datos en una ciudad (p. ej., dinámica en Sabadell) también se pueden pulsar: se abre la tarjeta con el motivo y el mapa no cambia.
- Textos en `web/src/indicadores.js`: deben coincidir con T8. Los años salen de `meta.ventanas`, que `t9_exportar.py` calcula cada mes con las mismas reglas que T8.
- La tarjeta se pliega sola al abrir la ficha de una zona.

## T12 · Precio de venta (Registradores) y T13 · Prueba con datos pasados

```bash
python scripts/t12_compravenda.py --apply   # sin --apply, carga y deshace
python scripts/t13_prueba.py                # no escribe en la BD; guarda docs/resultados_prueba.json
```

- **T12:** vivienda usada, €/m² construido, precio, superficie y número de ventas.
  Barcelona por barrio y Sabadell como ciudad, 2013-2025, más julio 2025-junio 2026.
  Fuente: Generalitat a partir de los Registradores (citar la fuente y la fecha de
  actualización). Corrige lo dicho en T11: **sí hay precio de venta por barrio**. Al
  publicarse los ficheros de 2027 hay que añadirlos en `ficheros()`. Aún no está en
  la tarea mensual.
- **T13:** aplica `docs/PROTOCOLO_PRUEBA.md`, fijado antes de ver resultados. El
  modelo por barrio **no se da por bueno** (`docs/RESULTADOS_PRUEBA.md`): no mostrar
  qué barrio subirá más ni publicar un porcentaje de acierto del modelo.
- Tests: `tests/test_t12_compravenda.py` y `tests/test_t13_prueba.py` (incluye que
  ningún método ve datos posteriores al año de partida).

## T14 · Datos y T15 · Prueba del modelo v2

```bash
python scripts/t14_datos_v2.py     # descarga a data/raw/v2/ y crea data/interim/panel_v2.json; no usa la BD
python scripts/t15_prueba_v2.py    # sin abrir la reserva; guarda docs/resultados_v2.json
```

- Reglas: `docs/PROTOCOLO_V2.md`. Estudios y datos revisados: `docs/ESTUDIOS.md`.
  Fuentes con licencia y SHA-256: `docs/fuentes_v2.json`.
- **V2 no se da por bueno en ningún plazo** (`docs/RESULTADOS_V2.md`). No entra en el
  mapa, la API, el PDF ni el índice, y no se carga en Supabase.
- **La reserva (103 municipios) sigue cerrada. No mires sus precios en el panel:** son
  la única comprobación con municipios no vistos. `--reserva` solo la abre si V2 pasa
  desarrollo, y una vez. Un modelo nuevo necesita antes un protocolo v3.
- **No repitas T14 sin motivo:** si una fuente revisa sus datos, cambia el panel (su
  SHA-256 está en `docs/resultados_v2.json`).
- Tests: `tests/test_t14_datos_v2.py` y `tests/test_t15_prueba_v2.py`.

## T17 · Prueba con pisos concretos y evolución

```bash
python scripts/t17_prueba_piso.py   # necesita data/raw/idealista18/Barcelona_Sale.rda; no usa la BD
node scripts/t17_informe.mjs        # crea data/interim/comparativa.html; imprimir a PDF con Chrome
```

- Reglas: `docs/PROTOCOLO_PISO.md`. Resultados: `docs/RESULTADOS_PISO.md`. PDF interno:
  `docs/COMPARATIVA_MODELOS.pdf`.
- **Ninguna fórmula nueva se da por buena.** El comparador solo usa el rango de T17 (`RANGO`),
  por decisión del usuario, y la web cita idealista18. No decir «del 80 %»: con los precios de
  los Registradores de 2018 incluyó el 75,5 %. Son precios pedidos en 2018, no ventas. Los datos de prueba ya se han visto: no ajustar la fórmula con ellos y
  decir después que está validada.
- idealista18 (ODbL): revisar la licencia antes de un uso comercial o público. Los pisos no se
  suben a git ni entran en el producto.

### Tres viviendas tipo con un precio inicial similar

`node scripts/evolucion_viviendas.mjs` crea `data/interim/evolucion_viviendas.html` (imprimir a
PDF con Chrome: `docs/EVOLUCION_3_VIVIENDAS.pdf`). Usa medias de barrio, **no reventas de un
mismo piso**. La regla para elegir los barrios está en el script: no cambiarlos según el resultado.

## T18 · Lima

```bash
~/.venvs/value_map/bin/python scripts/t18_lima.py   # en WSL; --refresh vuelve a descargar; no usa la BD
```

Mapa, ficha, PDF y comparador de Lima (43 distritos), solo con servicios de OpenStreetMap. Sin
precios de venta. No entra en el job mensual. Las direcciones se buscan con Photon (komoot).
Datos, límites y catastro: `docs/LIMA.md`.
