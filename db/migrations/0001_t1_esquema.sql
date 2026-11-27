-- T1 · Esquema de datos del índice urbano (BCN + Sabadell).
--
-- Supabase no ofrece la extensión h3: el índice H3 (res. 9) se calcula en
-- Python y se guarda como text; la geometría del hexágono va en PostGIS.
-- Todas las tablas llevan RLS activado y sin políticas: solo el rol postgres
-- (los scripts) puede leer y escribir. Las políticas de lectura pública se
-- añadirán cuando exista el mapa (T9).

create extension if not exists postgis with schema extensions;

-- Ciudades del MVP -----------------------------------------------------------
create table cities (
    code     text primary key check (code ~ '^[a-z]{3}$'),
    name     text not null,
    ine_code char(5) not null unique check (ine_code ~ '^[0-9]{5}$')
);

insert into cities (code, name, ine_code) values
    ('bcn', 'Barcelona', '08019'),
    ('sbd', 'Sabadell',  '08187');

-- Fuentes: una fila por fichero descargado -----------------------------------
create table sources (
    id            bigint generated always as identity primary key,
    slug          text not null check (slug ~ '^[a-z0-9_]+$'),
    title         text not null,
    url           text not null,
    license       text not null,
    attribution   text not null,
    downloaded_at timestamptz not null default now(),
    sha256        char(64) not null check (sha256 ~ '^[0-9a-f]{64}$'),
    unique (slug, sha256)
);

-- Barrios oficiales (para agregar y mostrar) ---------------------------------
create table neighbourhoods (
    id        bigint generated always as identity primary key,
    city_code text not null references cities (code),
    code      text not null,
    name      text not null,
    source_id bigint not null references sources (id),
    geom      extensions.geometry(MultiPolygon, 4326) not null
              check (extensions.st_isvalid(geom)),
    unique (city_code, code)
);
create index neighbourhoods_geom_idx on neighbourhoods using gist (geom);

-- Zonas: hexágonos H3 de resolución 9 ----------------------------------------
create table zones (
    h3               text primary key check (h3 ~ '^89[0-9a-f]{13}$'),
    city_code        text not null references cities (code),
    neighbourhood_id bigint references neighbourhoods (id) on delete set null,
    geom             extensions.geometry(Polygon, 4326) not null
);
create index zones_geom_idx on zones using gist (geom);
create index zones_city_idx on zones (city_code);
create index zones_neighbourhood_idx on zones (neighbourhood_id);

-- Sucesos sueltos (accidentes, incidentes, noticias...) ----------------------
-- Por RGPD solo se guarda la celda H3 y la fecha: nunca el punto exacto,
-- la dirección ni la hora.
create table raw_events (
    id          bigint generated always as identity primary key,
    source_id   bigint not null references sources (id) on delete cascade,
    external_id text,
    event_type  text not null check (event_type ~ '^[a-z0-9_]+$'),
    occurred_on date not null,
    h3          text not null references zones (h3) on delete cascade,
    unique (source_id, external_id)
);
create index raw_events_h3_date_idx on raw_events (h3, occurred_on);
create index raw_events_type_date_idx on raw_events (event_type, occurred_on);

-- Indicadores: una métrica de un bloque en un periodo y una zona -------------
-- La zona es un hexágono, un barrio o un municipio (exactamente uno de los
-- tres), porque la criminalidad oficial llega por municipio (T6).
create table indicators (
    id               bigint generated always as identity primary key,
    h3               text references zones (h3) on delete cascade,
    neighbourhood_id bigint references neighbourhoods (id) on delete cascade,
    city_code        text references cities (code),
    block            text not null check (block in (
                         'seguridad', 'ruido', 'trafico', 'servicios',
                         'entorno', 'dinamica', 'ocupaciones')),
    metric           text not null check (metric ~ '^[a-z0-9_]+$'),
    period_start     date not null,
    period_end       date not null,
    value            double precision not null,
    source_id        bigint not null references sources (id),
    check (num_nonnulls(h3, neighbourhood_id, city_code) = 1),
    check (period_end >= period_start),
    unique nulls not distinct
        (h3, neighbourhood_id, city_code, metric, period_start, period_end)
);
create index indicators_h3_idx on indicators (h3) where h3 is not null;
create index indicators_block_period_idx on indicators (block, period_start);

-- Notas: percentil 0-100 por bloque y la nota total, una por mes -------------
-- Se guardan también los bloques para el selector del mapa y para recalcular
-- la nota con los pesos de cada cliente.
create table scores (
    h3              text not null references zones (h3) on delete cascade,
    period          date not null
                    check (period = date_trunc('month', period)::date),
    block           text not null check (block in (
                        'total', 'seguridad', 'ruido', 'trafico', 'servicios',
                        'entorno', 'dinamica', 'ocupaciones')),
    score           numeric(5, 2) not null check (score between 0 and 100),
    confidence      text not null check (confidence in ('alta', 'media', 'baja')),
    weights_version text not null,
    computed_at     timestamptz not null default now(),
    primary key (h3, period, block)
);
create index scores_period_idx on scores (period, block);

-- RLS sin políticas: nada accesible con las claves anon/authenticated --------
alter table cities         enable row level security;
alter table sources        enable row level security;
alter table neighbourhoods enable row level security;
alter table zones          enable row level security;
alter table raw_events     enable row level security;
alter table indicators     enable row level security;
alter table scores         enable row level security;
