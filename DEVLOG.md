# DEVLOG — Índice de calidad y riesgo urbano (BCN + Sabadell)

Diario de desarrollo: qué se hizo en cada sesión, qué se decidió y dónde retomar.
La entrada más reciente va arriba. Plan completo en `PLAN_INDICE.md`.

---

## 2026-11-27

**Hecho**
- Repo git iniciado (rama `main`). Primer commit `acad1cc`: `PLAN_INDICE.md`, `.gitignore`, `.env.example`.
- `.env` creado con `SUPABASE_DB_URL` (session pooler, eu-west-1). El usuario puso la contraseña. No se versiona.
- Certificado CA de Supabase en `certs/prod-ca-2021.crt` (público, se puede versionar).
- Entorno `.venv` de Windows con `pg8000`, `shapely`, `pyproj`, `python-dotenv` y `pytest`.
- Comprobación de solo lectura de la BD: PostgreSQL 17.12, PostGIS 3.3.7 disponible (sin activar), 0 tablas. No se ha creado nada en Supabase.

**Decisiones**
- Migraciones con un script propio en Python (no la Supabase CLI).
- Barrios de Sabadell: buscar primero los oficiales en OpenDataSBD; si no están, usar los de OSM copiados de `crida_sbd` (ODbL).
- `raw_events` guarda solo la celda H3 y la fecha, nunca el punto exacto ni la calle.
- `test.txt` (copia del prompt inicial) se queda fuera de git.
- **Supabase no ofrece la extensión `h3`**. El índice H3 se guarda como `text` (`'^89[0-9a-f]{13}$'`, res. 9) y la geometría del hexágono en PostGIS.
- Las celdas H3 se calculan en Python dentro de **WSL** (Ubuntu 24.04).

**Problemas encontrados**
- El Control inteligente de aplicaciones de Windows bloquea las DLL de `psycopg-binary` y `h3-py`. `shapely` y `pyproj` sí cargan. Se sustituyó psycopg por `pg8000`; para H3 se usará WSL. No se desactiva el control (no se puede reactivar sin reinstalar Windows).
- El pooler de Supabase usa una CA propia: hay que pasar `certs/prod-ca-2021.crt` en la conexión TLS.

- WSL instalado: Ubuntu 24.04 (WSL2), Python 3.12.3. Hizo falta un segundo `wsl --install -d Ubuntu-24.04` después de reiniciar, y `sudo apt install python3-venv python3-pip`.
- Entorno de Linux en `~/.venvs/value_map` (fuera del repo, en el disco de Linux): `h3` 4.5.1, `pg8000`, `shapely`, `pyproj`, `python-dotenv` y `pytest`. H3 funciona: el centro de BCN da `89394460327ffff` en res. 9.
- La conexión a Supabase desde WSL funciona con `.env` y `certs/prod-ca-2021.crt`.

- T1 escrito, **sin aplicar**: `db/migrations/0001_t1_esquema.sql`, runner `scripts/migrate.py` (estado, `--dry-run`, `--apply`), `scripts/db.py`, tests en `tests/`, `pyproject.toml`, `requirements.txt` y `README.md`. Pasan los 19 tests: 7 del runner sin BD y 12 de integración en una transacción con rollback. El `--dry-run` va bien y la BD sigue con 0 tablas y sin PostGIS.

**Decisiones (T1)**
- PostGIS en el esquema `extensions`, como recomienda Supabase.
- `indicators`: la zona es exactamente una de tres (hexágono, barrio o municipio), con FK reales. No hay columna `zone_level`.
- `scores` guarda cada bloque y la nota `total` por mes, más `weights_version`, para el selector del mapa y para los pesos de cada cliente.
- RLS activado y sin políticas en todas las tablas (nada visible con la clave anon) hasta T9.

**Dónde retomar**
- Ejecutar el código con `wsl ~/.venvs/value_map/bin/python ...`, sobre `/mnt/c/Users/lilia/Desktop/Clientes/value_map`.
- **T1 aplicado en Supabase** con el OK del usuario (`migrate.py --apply`): PostGIS 3.3.7 activo, 7 tablas más `schema_migrations`, todas con RLS. En `cities` están `bcn` y `sbd`, el resto de tablas están vacías, y los 19 tests pasan después de aplicar.
- T2 escrito, **sin cargar**: `scripts/t2_cuadricula.py` y `tests/test_t2_cuadricula.py`, nota en el README. Pasan los 32 tests (12 s). En modo prueba carga 73 barrios y 1.163 hexágonos en BCN, y 40 barrios y 442 hexágonos en Sabadell; la BD sigue vacía.
- Las inserciones se hacen en bloque (`unnest` de arrays). Fila a fila, los tests tardaban 5 minutos.

**Decisiones (T2)**
- BCN: `BarcelonaCiutat_Barris.csv` de Open Data BCN (CC BY 4.0), con la columna `geometria_wgs84`. Los 73 barrios son válidos y suman 101,7 km².
- **Sabadell: el portal oficial (ahora en seu-e.cat, de la AOC) no tiene barrios.** Oficialmente son 45 barrios y 7 distritos (IDESCAT, citado en un TFG de la UAB). El usuario eligió **OSM de `crida_sbd` como provisional (40 barrios, ODbL) y pedir los oficiales por Transparencia**.
- Cuadrícula: todos los hexágonos que tocan algún barrio (`contain="overlap"`); cada uno se asigna al barrio con más superficie compartida.
- El Raval d'Amàlia (0,067 km²) no es barrio principal de ningún hexágono. La nota por barrio de T8 se calculará con los hexágonos que lo tocan, ponderados por superficie.

**Dónde retomar**
- **T2 cargado en Supabase** con el OK del usuario: 2 fuentes, 113 barrios y 1.605 hexágonos (1.163 en BCN y 442 en Sabadell). Todos tienen barrio y ninguna geometría es inválida.
- Tras la carga, 7 tests de T1 fallaron: usaban un hexágono de prueba en plaça de Catalunya, que ya existía en la cuadrícula real. Se movió al mar (41.0, 2.6) y vuelven a pasar los 32 tests.
- T3 escrito, **sin cargar**: `scripts/t3_ruido_bcn.py` y `tests/test_t3_ruido_bcn.py`, nota en el README, y `rasterio` 1.5.2 en el venv de WSL. Pasan los 42 tests. En modo prueba se calculan 1.159 de 1.163 hexágonos (6.954 indicadores) en unos 30 s; la tabla `indicators` sigue vacía.
- Comprobación de los resultados: lo más tranquilo es Collserola (unos 20 dB) y lo más ruidoso el nudo de la Trinitat, la Ronda de Dalt y las autopistas (unos 79 dB). La mediana de BCN es 63 dB de Lden y 55 dB de noche.

**Decisiones (T3)**
- **El plan no cuadraba:** el mapa por tramo de 2022 no existe. Por tramo solo hay MER 2017, en franjas de 5 dB; de 2022 hay rásters (dB exactos cada 2 m) e isófonas. **El usuario eligió el ráster de 2022** (Total Lden y Total Nit).
- Por hexágono: media energética, % de superficie por encima de 65 dB (Lden) y 55 dB (Ln), según los objetivos residenciales del RD 1367/2007, y % de cobertura.
- Los píxeles a 0 se excluyen: son bordes de edificio, no ruido.

**Dónde retomar**
- **T3 cargado en Supabase** con el OK del usuario: 6.954 indicadores de ruido y 2 fuentes nuevas (`bcn_soroll_2022_lden` y `bcn_soroll_2022_ln`). Los 42 tests pasan después de la carga.
- T4 escrito, **sin cargar**: `scripts/t4_accidentes_bcn.py` y `tests/test_t4_accidentes_bcn.py`, nota en el README. Pasan los 58 tests. En modo prueba carga 54.886 accidentes de 2019 a 2025 y 24.423 indicadores (3.489 por año) en unos 15 s; la BD no cambia.
- Comprobación: los hexágonos con más accidentes están en el Eixample (unos 400 en 7 años). 427 hexágonos tienen menos de 5 en 7 años, y T8 tendrá que aplicar el mínimo estadístico.

**Decisiones (T4)**
- El dataset encaja con el plan: hay un CSV por año con coordenadas. Se usan `Longitud`/`Latitud`, que ya están en WGS84, y la UTM ED50 como respaldo, detectando X/Y intercambiadas (pasa desde 2023).
- Un expediente es un accidente: las filas repetidas por causa del peatón se cuentan una vez.
- La gravedad va en `event_type` (mortal, grave, leve, sin víctimas). No se guarda la hora.
- Los indicadores se calculan desde `raw_events`, con 0 explícito en los hexágonos sin accidentes (necesario para los percentiles).
- Hay una fuente por año; si el fichero de un año cambia, se borran los sucesos de la versión anterior.

**Dónde retomar**
- **T4 cargado en Supabase** con el OK del usuario: 54.886 sucesos, 24.423 indicadores de tráfico y 7 fuentes nuevas, una por año. En total la BD tiene 11 fuentes y 31.377 indicadores. Los 58 tests pasan después de la carga.
- T5 a medias, **sin cargar**: `scripts/t5_servicios_osm.py` y `tests/test_t5_servicios_osm.py`, y `scipy` 1.18.1 en el venv de WSL. Se descargan de Overpass la red peatonal y los servicios, con 1 km de margen, y la distancia a pie se calcula por la red con un Dijkstra multiorigen. Pasan los 19 tests sintéticos; los 4 con datos reales esperan a la descarga.
- **Problema:** Overpass (overpass-api.de) devolvió 502 a la consulta grande de la red de BCN. Se rebajó a 300 s / 512 MB y se añadieron reintentos. Se paró el proceso para apagar el equipo, pero justo antes terminó de bajar BCN: `bcn_red.json` (61 MB) y `bcn_pois.json` (3 MB). Falta solo Sabadell; el script reutiliza lo que ya está descargado.

- Se relanzó (sesión de la mañana del 27/11): Sabadell dio 502 dos veces y bajó al tercer intento. Ya está todo descargado (unos 75 MB, OSM del 27/11/2026). En modo prueba se calculan 5.815 indicadores en BCN y 2.210 en Sabadell: todos los hexágonos tienen las 5 distancias. Pasan los 82 tests y la BD no cambia.
- Comprobación: en Sabadell salen las estaciones de Rodalies y de FGC, más las vecinas dentro del margen de 1 km. Los barrios mejor servidos son el Eixample y el Centre de Sabadell; los peor, Collserola, la Zona Franca y los "Rodal" rurales.

**Decisiones (T5)**
- Distancia por la red peatonal de OSM, no en línea recta, con un Dijkstra multiorigen (scipy). Se excluyen autopistas y `trunk` sin acera.
- Margen de 1 km fuera de cada ciudad, para contar servicios al otro lado del límite.
- El periodo es la fecha de los datos OSM; cada nueva descarga crea filas nuevas, así que queda histórico.

**Dónde retomar**
- **T5 cargado en Supabase** con el OK del usuario: 8.025 indicadores de servicios y 2 fuentes nuevas (`osm_servicios_bcn` y `osm_servicios_sbd`). En total la BD tiene 13 fuentes y 39.402 indicadores (ruido 6.954, servicios 8.025, tráfico 24.423). Los 82 tests pasan después de la carga.
- T6 escrito, **sin cargar**: `scripts/t6_criminalidad.py` y `tests/test_t6_criminalidad.py`, nota en el README. Hay 30 tablas trimestrales (2019 T1 a 2026 T2) y 1.190 indicadores. Pasan los 102 tests y la BD no cambia.

**Decisiones (T6)**
- Se usan las tablas **PC-Axis** del portal de Interior en lugar de los PDF: son los mismos datos, pero estructurados. Un test cuadra el PC-Axis con el PDF de 2026 T1.
- Se guarda el **acumulado enero → fin de trimestre** tal como se publica; el trimestre suelto se obtiene restando. Va a nivel de municipio (`city_code`).
- La tabla más reciente gana: cada año se revisa en la publicación siguiente (menos del 1 % normalmente; hasta el 3,6 % en 2020).
- Hay dos metodologías (15 tipologías hasta 2022 T3 y 19 desde 2022 T4), y el total es comparable entre ambas. Una tipología nueva hace fallar el script.
- Erratas de la fuente toleradas: "enero--diciembre" (2024 T4) y "-Municipio de Sabadell" (2021-2023). El servidor corta si se le pide mucho seguido, así que hay pausa de 2 s y reintentos.

**Dónde retomar**
- **T6 cargado en Supabase** con el OK del usuario: 1.190 indicadores de seguridad y 30 fuentes (una por trimestre). La BD queda con 43 fuentes y 40.592 indicadores. Pasan los 102 tests. **Fase 0 (T1-T6) completa.**
- Siguiente: T7, ingesta de noticias (RSS y clasificador LLM).
- **T7 empezado.** RSS que responden hoy: BCN betevé, La Vanguardia (local/barcelona), Metrópoli Abierta, 20minutos Barcelona; SBD Diari de Sabadell, iSabadell, Ràdio Sabadell (El Periódico da 406). Cada feed trae solo las últimas 10-100 noticias: el histórico se forma ejecutando a diario.
- **Decisión del usuario:** clasificador con la API de Claude. Falta que el usuario ponga `ANTHROPIC_API_KEY` en `.env`.
- **T7 escrito y probado, sin cargar:** migración `0002_t7_noticias.sql` (tabla `news_items`, solo metadatos; probada en seco), `scripts/t7_noticias.py` (RSS → Claude Opus 5.5 por lotes de 20, esfuerzo bajo, salida JSON con esquema → validación → `news_items` → indicadores `noticias_*` por barrio y mes, con deduplicado de 2 días), `tests/test_t7_noticias.py`. 121 tests OK. SDK `anthropic` 2.14.0 y `feedparser` 6.0.14 instalados en el venv.
- El usuario preguntó por opciones gratuitas (la API cuesta dinero; mi estimación inicial de "céntimos al mes" era errónea: con Opus 5.5 salían ~15 $/mes). Opciones: reglas, IA local (Ollama) o clasificar en sesiones de Claude Code. **Decisión del usuario: reglas, sin IA.**
- **T7 rehecho con reglas (`reglas/v1`), sin cargar:** tipo por palabras clave ES/CA (titular; entradilla si el titular no dice nada; exclusiones de juicios, estadísticas, "%", campañas…), barrio por nombres y variantes (alias ambiguos descartados, anidados, distritos con guion, palabras corrientes solo con "barri" delante, manda el titular), fecha por "ayer/el sábado". Quitados la API de Claude y la caché; `anthropic` fuera de requirements y de `.env.example`.
- Prueba con los RSS reales (217 noticias, ~10 días): 19 sucesos, 4 con barrio (2 bien, 1 tipo mal, 1 barrio mal). Corregidos los falsos positivos vistos ("se dispara", "tret de sortida", "%", "campanya", "drogarme") y añadidos como tests. 170 tests OK. Migración 0002 probada en seco, **sin aplicar**.
- **T7 CARGADO** (OK del usuario): migración 0002 aplicada; 217 noticias (bcn 172, sbd 45), 5.390 indicadores `noticias_*`. Repetir la carga no duplica nada.
- **Ejecución diaria programada:** tarea de Windows "value_map T7 noticias", 9:00, se recupera si el equipo estaba apagado; lanza `scripts/t7_diario.sh` (log en `data/logs/t7_noticias.log`, ignorado en git). Probada: resultado 0.
- Siguiente: T8 (cálculo del índice). Pendiente del usuario: commit de T7 y pedir los barrios oficiales de Sabadell.
- **T8 empezado: problema de datos.** Seguridad (30 %) no tiene ningún dato que varíe dentro de la ciudad (solo totales municipales de Interior + 10 días de noticias, que el plan limita al 20 % del bloque); Sabadell solo tiene servicios por hexágono; entorno y dinámica no tienen datos. **Decisión del usuario:** antes de T8, cargar los incidentes gestionados por la Guardia Urbana (BCN, `incidents-gestionats-gub`) para dar a seguridad una señal por zona.
- **T6b escrito y probado, sin cargar:** `scripts/t6b_incidentes_gub.py` + tests (8 OK). Incidentes GUB por barrio/mes/tipo (sin coordenadas) agrupados en seguridad (patrimonio, violencia, drogas, orden público), entorno/civismo (convivencia, espacio público, locales, residuos) y ocupaciones; recuento y tasa por 1.000 hab. con el padrón (`pad_mdbas_sexe`). Violencia doméstica fuera a propósito. **Solo 2022-2025**: en 2021 cambió el registro (agresiones ×6). 1.606 indicadores/año. **Cargado** (OK del usuario): 6.424 indicadores 2022-2025.
- **Arreglo T7:** los indicadores de noticias empezaban en febrero de 2026 porque un RSS trajo una noticia antigua; el inicio de la recogida es ahora la primera clasificación (`classified_at`), no la noticia más vieja. Recalculado: 791 indicadores (solo noviembre). Test ajustado.
- **T8 escrito y probado, sin cargar:** `config/pesos_v1.json`, migración `0003_t8_notas_barrio.sql` (`neighbourhood_scores`; en seco OK), `scripts/t8_indice.py`, `scripts/t8_mensual.sh`, `tests/test_t8_indice.py` (19 OK; 197 en total). Percentiles por ciudad con referencia = hexágonos con ≥ 50 % dentro; pesos que faltan se reparten; < 5 accidentes → media con vecinos; barrio → hexágono por superficie; confianza por fracción de peso con dato y borde. Noviembre 2026: BCN 1.163 hex con nota (987 alta); mejores Font d'en Fargues 73, el Coll 72, Sarrià 71; peores Dreta de l'Eixample 26, Marina del Prat Vermell 29, Gòtic 30. SBD solo servicios (confianza baja). Barrios OSM de SBD se solapan hasta ~1.100 m² → fracción dentro recortada a 1. **Cargado** (OK del usuario): migración 0003 aplicada; noviembre 2026 = 9.021 notas de hexágono y 591 de barrio (primer mes del histórico).
- **Cálculo mensual programado:** tarea de Windows "value_map T8 indice", día 1 a las 10:00, se recupera si el equipo estaba apagado; lanza `scripts/t8_mensual.sh` (log `data/logs/t8_indice.log`). Probada: resultado 0; próxima 01/12/2026.
- Siguiente: T9 (capa en el mapa). Pendiente del usuario: commit de T6b-T8, validar la nota con ~20 zonas conocidas, pedir barrios oficiales y datos de ruido/tráfico de Sabadell.
- Pendiente del usuario: pedir al Ayuntamiento de Sabadell, por Transparencia, los límites oficiales de los 45 barrios.

## 2026-11-26

**Hecho**
- Leído `PLAN_INDICE.md` entero.
- Revisado `crida_sbd` (solo lectura). No es un repo git, no tiene Supabase ni `.env`, y usa **Leaflet** (no MapLibre) con teselas del ICGC (topográfico gris). Lo aprovechable es `fuente/barrios.geojson`: 40 barrios de Sabadell, solo con `name`, de OSM, con coordenadas a 5 decimales. **Todavía no se ha copiado nada.**
- Propuestos la estructura de carpetas, el esquema de T1 (`cities`, `sources`, `neighbourhoods`, `zones`, `raw_events`, `indicators`, `scores`) y el plan de T2.
- El usuario creó un proyecto nuevo de Supabase para este índice.

**Decisiones**
- Repo nuevo en esta carpeta, aunque el plan diga "abre el repo del mapa de Sabadell".
- `indicators` lleva `metric` y `zone_level`, para tener varias métricas por bloque y datos a nivel de municipio (T6).
- `sources` registra cada descarga: URL, licencia, atribución, fecha y hash.
