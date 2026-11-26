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

**Dónde retomar**
- El usuario está instalando WSL (`wsl --install -d Ubuntu-24.04`, como administrador, y reinicio).
- Después: configurar Python y `.venv` en WSL sobre `/mnt/c/Users/lilia/Desktop/Clientes/value_map`, escribir las migraciones de T1 con su test y **pedir OK antes de aplicarlas**.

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
